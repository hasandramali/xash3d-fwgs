#import "GameDataDownloader.h"
#import "SteamService.h"
#import <Security/Security.h>
#import <CommonCrypto/CommonDigest.h>
#include "SteamWire.hpp"
#include "SteamContent.hpp"
#include <atomic>
#include <poll.h>
#include <fcntl.h>
#include <ifaddrs.h>
#import <os/log.h>
#import <UIKit/UIKit.h>
#import <UserNotifications/UserNotifications.h>
#define MBEDTLS_ALLOW_PRIVATE_ACCESS
#include <vector>
#include <string>
#include <mutex>
#include <condition_variable>
#include <arpa/inet.h>
#include <sys/socket.h>
#include <netdb.h>
#include <zlib.h>
#define MINIZ_NO_ZLIB_COMPATIBLE_NAMES
#include "miniz.h"
#include <mbedtls/private/aes.h>
#include <mbedtls/private/rsa.h>
#include <mbedtls/pk.h>
#include <mbedtls/md.h>
#include <psa/crypto.h>

extern "C" {
#include "../../../3rdparty/lzma/lzma.h"
}

#pragma mark - Constants

static const int PROTO_MASK = 0x80000000;
static const int TCP_MAGIC = 0x31305456;
static const uint64_t ANON_STEAM_ID = (10ULL << 52) | (1ULL << 56);
static const int CM_PORT = 27017;
static void logToFile(NSString *format, ...);

// Per-depot working CDN host index cache
static NSMutableDictionary *s_workingCdnHost;

static int workingHostIndex(int depotId, NSArray *hosts) {
    static dispatch_once_t onceToken;
    dispatch_once(&onceToken, ^{ s_workingCdnHost = [NSMutableDictionary dictionary]; });
    NSNumber *cached;
    @synchronized (s_workingCdnHost) { cached = s_workingCdnHost[@(depotId)]; }
    int hi = cached ? [cached intValue] : 0;
    int hc = (int)(hosts.count % INT_MAX);
    if (hi < 0 || hi >= hc) hi = 0;
    return hi;
}

static void setWorkingHostIndex(int depotId, int idx) {
    @synchronized (s_workingCdnHost) { s_workingCdnHost[@(depotId)] = @(idx); }
}

static void cleanupTmpFiles(NSString *targetDir) {
    NSFileManager *fm = [NSFileManager defaultManager];
    NSDirectoryEnumerator *en = [fm enumeratorAtPath:targetDir];
    NSString *file;
    while ((file = [en nextObject])) {
        if ([file hasSuffix:@".tmp"]) {
            NSString *path = [targetDir stringByAppendingPathComponent:file];
            [fm removeItemAtPath:path error:nil];
        }
    }
}

static void purgeForeignBinaries(NSString *targetDir) {
    NSFileManager *manager = NSFileManager.defaultManager;
    NSDirectoryEnumerator *entries = [manager enumeratorAtPath:targetDir];
    NSUInteger removed = 0;
    for (NSString *relative in entries) {
        NSString *path = [targetDir stringByAppendingPathComponent:relative];
        NSDictionary *attributes = [manager attributesOfItemAtPath:path error:nil];
        if (![attributes[NSFileType] isEqualToString:NSFileTypeRegular]) continue;
        if (!svensteam::foreignGameBinary(relative.UTF8String ?: "")) continue;
        NSError *error = nil;
        if ([manager removeItemAtPath:path error:&error]) removed++;
        else logToFile(@"[cleanup] Could not remove %@: %@", relative, error.localizedDescription);
    }
    logToFile(@"[cleanup] Removed %lu foreign binaries", (unsigned long)removed);
}

static NSArray *CM_SERVERS() {
    return @[@"162.254.197.40", @"162.254.199.170",
             @"155.133.248.34", @"155.133.248.35", @"155.133.246.43"];
}

static NSString *CMFailureKey(NSString *host, int port) {
    return [NSString stringWithFormat:@"steam_cm_failed:%@:%d", host, port];
}

static BOOL CMHasRecentFailure(NSString *host, int port) {
    NSUserDefaults *defaults = NSUserDefaults.standardUserDefaults;
    NSString *key = CMFailureKey(host, port);
    NSTimeInterval failedAt = [defaults doubleForKey:key];
    if (failedAt <= 0) return NO;
    NSTimeInterval age = NSDate.date.timeIntervalSince1970 - failedAt;
    if (age >= 0 && age < 6 * 60 * 60) return YES;
    [defaults removeObjectForKey:key];
    return NO;
}

static BOOL CMEndpointHasRecentFailure(NSString *endpoint) {
    NSRange separator = [endpoint rangeOfString:@":" options:NSBackwardsSearch];
    if (separator.location == NSNotFound || separator.location == 0) return NO;
    NSString *host = [endpoint substringToIndex:separator.location];
    int port = [[endpoint substringFromIndex:separator.location + 1] intValue];
    return port <= 0 || port > 65535 || CMHasRecentFailure(host, port);
}

// The directory answer changes rarely; asking on every connect cost a round
// trip (up to 5 s) before each download.
static NSArray<NSString *> *gCMDirectoryCache = nil;
static uint64_t gCMDirectoryCachedAt = 0;
static NSArray<NSString *> *gCMWebSocketDirectoryCache = nil;
static uint64_t gCMWebSocketDirectoryCachedAt = 0;

static NSArray<NSString *> *CMDirectoryServersForTransport(BOOL webSocket) {
    @synchronized ([GameDataDownloader class]) {
        NSArray<NSString *> *cached = webSocket ? gCMWebSocketDirectoryCache : gCMDirectoryCache;
        uint64_t cachedAt = webSocket ? gCMWebSocketDirectoryCachedAt : gCMDirectoryCachedAt;
        if (cached.count && svensteam::milliseconds() - cachedAt < 30ull * 60 * 1000) return cached;
    }
    NSArray<NSString *> *directories = webSocket ? @[
        @"https://api.steampowered.com/ISteamDirectory/GetCMListForConnect/v1/?cellid=0&cmtype=websockets&maxcount=20"
    ] : @[
        @"https://api.steampowered.com/ISteamDirectory/GetCMListForConnect/v1/?cellid=0&cmtype=netfilter&maxcount=100",
        @"https://api.steampowered.com/ISteamDirectory/GetCMList/v1/?cellid=0"
    ];
    for (NSUInteger directoryIndex = 0; directoryIndex < directories.count; ++directoryIndex) {
        NSURL *url = [NSURL URLWithString:directories[directoryIndex]];
        NSMutableURLRequest *request = [NSMutableURLRequest requestWithURL:url cachePolicy:NSURLRequestReloadIgnoringLocalCacheData timeoutInterval:5.0];
        [request setValue:@"SvenClient-iOS" forHTTPHeaderField:@"User-Agent"];
        dispatch_semaphore_t semaphore = dispatch_semaphore_create(0);
        __block NSData *responseData = nil;
        __block NSError *requestError = nil;
        NSURLSessionDataTask *task = [NSURLSession.sharedSession dataTaskWithRequest:request completionHandler:^(NSData *data, NSURLResponse *response, NSError *error) {
            if ([response isKindOfClass:NSHTTPURLResponse.class] && ((NSHTTPURLResponse *)response).statusCode == 200)
                responseData = data;
            requestError = error;
            dispatch_semaphore_signal(semaphore);
        }];
        [task resume];
        if (dispatch_semaphore_wait(semaphore, dispatch_time(DISPATCH_TIME_NOW, 5 * NSEC_PER_SEC))) {
            [task cancel];
            continue;
        }
        if (requestError || !responseData) continue;
        id json = [NSJSONSerialization JSONObjectWithData:responseData options:0 error:nil];
        if (![json isKindOfClass:NSDictionary.class]) continue;
        id reply = json[@"response"];
        if (![reply isKindOfClass:NSDictionary.class]) continue;
        id records = reply[@"serverlist"];
        if (![records isKindOfClass:NSArray.class]) continue;
        NSMutableArray<NSString *> *servers = [NSMutableArray array];
        for (id record in records) {
            NSString *endpoint;
            if (directoryIndex == 0) {
                if (![record isKindOfClass:NSDictionary.class] || ![record[@"type"] isEqual:(webSocket ? @"websockets" : @"netfilter")]) continue;
                endpoint = record[@"endpoint"] ?: record[@"endPoint"];
            } else {
                endpoint = record;
            }
            if (![endpoint isKindOfClass:NSString.class]) continue;
            NSRange separator = [endpoint rangeOfString:@":" options:NSBackwardsSearch];
            if (separator.location == NSNotFound || separator.location == 0) continue;
            NSString *host = [endpoint substringToIndex:separator.location];
            NSString *portText = [endpoint substringFromIndex:separator.location + 1];
            if (!portText.length || [portText rangeOfCharacterFromSet:NSCharacterSet.decimalDigitCharacterSet.invertedSet].location != NSNotFound) continue;
            NSInteger port = portText.integerValue;
            if (host.length && port > 0 && port <= 65535 && ![servers containsObject:endpoint]) [servers addObject:endpoint];
        }
        if (servers.count) {
            logToFile(@"Steam Directory returned %lu %@ CM servers", (unsigned long)servers.count, webSocket ? @"WSS" : @"TCP");
            @synchronized ([GameDataDownloader class]) {
                if (webSocket) {
                    gCMWebSocketDirectoryCache = [servers copy]; gCMWebSocketDirectoryCachedAt = svensteam::milliseconds();
                } else {
                    gCMDirectoryCache = [servers copy]; gCMDirectoryCachedAt = svensteam::milliseconds();
                }
            }
            return servers;
        }
    }
    @synchronized ([GameDataDownloader class]) {
        return (webSocket ? gCMWebSocketDirectoryCache : gCMDirectoryCache) ?: @[];
    }
}

static NSArray<NSString *> *CMDirectoryServers() { return CMDirectoryServersForTransport(NO); }
static NSArray<NSString *> *CMWebSocketDirectoryServers() { return CMDirectoryServersForTransport(YES); }

static void CMInvalidateDirectoryCaches() {
    @synchronized ([GameDataDownloader class]) {
        gCMDirectoryCache = nil; gCMDirectoryCachedAt = 0;
        gCMWebSocketDirectoryCache = nil; gCMWebSocketDirectoryCachedAt = 0;
    }
}

static NSString *CMDefaultEndpoint() {
    NSUserDefaults *defaults = NSUserDefaults.standardUserDefaults;
    NSString *endpoint = [defaults stringForKey:@"steam_cm_default_endpoint"];
    if (endpoint.length) return endpoint;
    NSString *lastHost = [defaults stringForKey:@"steam_cm_last_host"];
    NSInteger lastPort = [defaults integerForKey:@"steam_cm_last_port"];
    BOOL hasManualServer = [defaults stringForKey:@"steam_cm_preferred_endpoint"].length > 0;
    if (!hasManualServer && lastHost.length && lastPort > 0 && lastPort <= 65535) {
        endpoint = [NSString stringWithFormat:@"%@:%ld", lastHost, (long)lastPort];
    } else {
        endpoint = CMDirectoryServers().firstObject ?: @"ext1-sea1.steamserver.net:27017";
    }
    [defaults setObject:endpoint forKey:@"steam_cm_default_endpoint"];
    return endpoint;
}

static NSDictionary *HARDCODED_MANIFEST_IDS() {
    return @{@225841: @7100405834093858048ULL,
             @276062: @2096207717681437861ULL};
}

static NSDictionary *GAMES() {
    return @{@"svencoop": @{@"appId":@276060, @"depotIds":@[@225841, @276062], @"displayName":@"Sven Co-op"}};
}

static NSData *steamPublicKey() {
    static const uint8_t k[] = {
        0x30,0x81,0x9D,0x30,0x0D,0x06,0x09,0x2A,0x86,0x48,0x86,0xF7,0x0D,0x01,0x01,0x01,
        0x05,0x00,0x03,0x81,0x8B,0x00,0x30,0x81,0x87,0x02,0x81,0x81,0x00,0xDF,0xEC,0x1A,
        0xD6,0x2C,0x10,0x66,0x2C,0x17,0x35,0x3A,0x14,0xB0,0x7C,0x59,0x11,0x7F,0x9D,0xD3,
        0xD8,0x2B,0x7A,0xE3,0xE0,0x15,0xCD,0x19,0x1E,0x46,0xE8,0x7B,0x87,0x74,0xA2,0x18,
        0x46,0x31,0xA9,0x03,0x14,0x79,0x82,0x8E,0xE9,0x45,0xA2,0x49,0x12,0xA9,0x23,0x68,
        0x73,0x89,0xCF,0x69,0xA1,0xB1,0x61,0x46,0xBD,0xC1,0xBE,0xBF,0xD6,0x01,0x1B,0xD8,
        0x81,0xD4,0xDC,0x90,0xFB,0xFE,0x4F,0x52,0x73,0x66,0xCB,0x95,0x70,0xD7,0xC5,0x8E,
        0xBA,0x1C,0x7A,0x33,0x75,0xA1,0x62,0x34,0x46,0xBB,0x60,0xB7,0x80,0x68,0xFA,0x13,
        0xA7,0x7A,0x8A,0x37,0x4B,0x9E,0xC6,0xF4,0x5D,0x5F,0x3A,0x99,0xF9,0x9E,0xC4,0x3A,
        0xE9,0x63,0xA2,0xBB,0x88,0x19,0x28,0xE0,0xE7,0x14,0xC0,0x42,0x89,0x02,0x01,0x11};
    return [NSData dataWithBytes:k length:sizeof(k)];
}

#pragma mark - Logging

static NSString *_logPath = nil;
static os_log_t _gddLog = nil;

static void ensureOsLog() {
    static dispatch_once_t onceToken;
    dispatch_once(&onceToken, ^{
        _gddLog = os_log_create("com.xash3d.gamedatadownloader", "SteamCDN");
    });
}

static void initLogPath(NSString *docsDir) {
    ensureOsLog();
    os_log(_gddLog, "GameDataDownloader initialized, docsDir=%{public}@", docsDir);
    _logPath = [[docsDir stringByAppendingPathComponent:@"xash_ios.log"] copy];
}

static void logToFile(NSString *format, ...) {
    if (!_logPath) return;
    va_list args;
    va_start(args, format);
    NSString *msg = [[NSString alloc] initWithFormat:format arguments:args];
    va_end(args);
    // Also log to os_log for Console.app visibility
    ensureOsLog();
    os_log(_gddLog, "%{public}@", msg);
    // Write to xash_ios.txt
    NSFileHandle *fh = [NSFileHandle fileHandleForWritingAtPath:_logPath];
    if (!fh) {
        [[NSFileManager defaultManager] createFileAtPath:_logPath contents:nil attributes:nil];
        fh = [NSFileHandle fileHandleForWritingAtPath:_logPath];
    }
    if (fh) {
        [fh seekToEndOfFile];
        NSString *line = [NSString stringWithFormat:@"[%@] %@\n", [NSDateFormatter localizedStringFromDate:[NSDate date] dateStyle:NSDateFormatterNoStyle timeStyle:NSDateFormatterMediumStyle], msg];
        [fh writeData:[line dataUsingEncoding:NSUTF8StringEncoding]];
        [fh closeFile];
    }
}

#pragma mark - Proto helpers

typedef std::vector<uint8_t> bytes;

struct SteamProto {
    static uint64_t readVarint(const uint8_t *d, size_t &p, size_t l) {
        uint64_t v = 0; int s = 0;
        while (p < l) { uint8_t b = d[p++]; v |= (uint64_t)(b & 0x7F) << s; s += 7; if (!(b & 0x80)) return v; }
        return v;
    }
};

static void skipProtoField(const uint8_t *d, size_t &p, size_t l) {
    if (p >= l) return;
    uint64_t tag = SteamProto::readVarint(d, p, l);
    int wt = (int)(tag & 7);
    switch (wt) {
        case 0: SteamProto::readVarint(d, p, l); break;
        case 1: p += 8; break;
        case 2: { uint64_t sl = SteamProto::readVarint(d, p, l); p += (size_t)sl; } break;
        case 5: p += 4; break;
        default: break;
    }
}

static bytes packVarint(int64_t val) {
    bytes buf; uint64_t v = (uint64_t)val;
    while (v >= 0x80) { buf.push_back((uint8_t)(v & 0x7F) | 0x80); v >>= 7; }
    buf.push_back((uint8_t)(v & 0x7F));
    return buf;
}
static bytes packVarint32(int32_t val) {
    bytes buf; uint32_t v = (uint32_t)val;
    while (v >= 0x80u) { buf.push_back((uint8_t)(v & 0x7F) | 0x80); v >>= 7; }
    buf.push_back((uint8_t)(v & 0x7F));
    return buf;
}
static bytes packVarint64(uint64_t val) {
    bytes buf;
    while (val >= 0x80) { buf.push_back((uint8_t)(val & 0x7F) | 0x80); val >>= 7; }
    buf.push_back((uint8_t)(val & 0x7F));
    return buf;
}
static bytes packFixed32(int32_t v) {
    bytes buf(4);
    buf[0] = (uint8_t)(v & 0xFF); buf[1] = (uint8_t)((v>>8)&0xFF);
    buf[2] = (uint8_t)((v>>16)&0xFF); buf[3] = (uint8_t)((v>>24)&0xFF);
    return buf;
}
static bytes packFixed64(uint64_t v) {
    bytes buf(8);
    for (int i = 0; i < 8; i++) { buf[i] = (uint8_t)(v & 0xFF); v >>= 8; }
    return buf;
}
static int32_t readInt32LE(const uint8_t *d, size_t o) {
    return (int32_t)(d[o] | (d[o+1]<<8) | (d[o+2]<<16) | (d[o+3]<<24));
}
static int64_t readInt64LE(const uint8_t *d, size_t o) {
    uint64_t v = (uint64_t)d[o] | ((uint64_t)d[o+1]<<8) | ((uint64_t)d[o+2]<<16) | ((uint64_t)d[o+3]<<24)
               | ((uint64_t)d[o+4]<<32) | ((uint64_t)d[o+5]<<40) | ((uint64_t)d[o+6]<<48) | ((uint64_t)d[o+7]<<56);
    return (int64_t)v;
}
static int32_t adler32_steam(const uint8_t *d, size_t l) {
    uint32_t a = 0, b = 0;
    for (size_t i = 0; i < l; i++) { a = (a + d[i]) % 65521; b = (b + a) % 65521; }
    return (int32_t)(a | (b << 16));
}

static int mbedtls_rand(void *ctx, uint8_t *out, size_t len) {
    arc4random_buf(out, len); return 0;
}

static NSData *hmacSha1(const uint8_t *key, size_t keyLen, const uint8_t *data, size_t dataLen) {
    uint8_t hash[20];
    mbedtls_md_hmac(mbedtls_md_info_from_type(MBEDTLS_MD_SHA1), key, keyLen, data, dataLen, hash);
    return [NSData dataWithBytes:hash length:20];
}

#pragma mark - AES helpers (Steam wire format)

static bytes encryptAES(const uint8_t *sk, const bytes &pt) {
    uint8_t r3[3]; arc4random_buf(r3, 3);
    NSData *hk = [NSData dataWithBytes:sk length:16];
    NSMutableData *hi = [NSMutableData dataWithBytes:r3 length:3];
    [hi appendBytes:pt.data() length:pt.size()];
    NSData *h = hmacSha1((const uint8_t *)hk.bytes, 16, (const uint8_t *)hi.bytes, hi.length);
    const uint8_t *hb = (const uint8_t *)h.bytes;
    uint8_t iv[16]; memcpy(iv, hb, 13); memcpy(iv+13, r3, 3);
    uint8_t ecbIv[16];
    mbedtls_aes_context ae; mbedtls_aes_init(&ae); mbedtls_aes_setkey_enc(&ae, sk, 256);
    mbedtls_aes_crypt_ecb(&ae, MBEDTLS_AES_ENCRYPT, iv, ecbIv); mbedtls_aes_free(&ae);
    size_t bc = pt.size() / 16 + 1, pl = bc * 16;
    bytes pad(pl, 0); memcpy(pad.data(), pt.data(), pt.size());
    uint8_t pv = (uint8_t)(pl - pt.size()); memset(pad.data() + pt.size(), pv, pl - pt.size());
    bytes ct(pl);
    mbedtls_aes_context ac; mbedtls_aes_init(&ac); mbedtls_aes_setkey_enc(&ac, sk, 256);
    uint8_t ci[16]; memcpy(ci, iv, 16);
    mbedtls_aes_crypt_cbc(&ac, MBEDTLS_AES_ENCRYPT, pl, ci, pad.data(), ct.data());
    mbedtls_aes_free(&ac);
    bytes r(16 + ct.size()); memcpy(r.data(), ecbIv, 16); memcpy(r.data()+16, ct.data(), ct.size());
    return r;
}

static bytes decryptAES(const uint8_t *sk, const uint8_t *d, size_t l) {
    if (l < 32 || l % 16) throw std::runtime_error("Invalid encrypted packet length");
    uint8_t iv[16];
    mbedtls_aes_context ae; mbedtls_aes_init(&ae); mbedtls_aes_setkey_dec(&ae, sk, 256);
    mbedtls_aes_crypt_ecb(&ae, MBEDTLS_AES_DECRYPT, d, iv); mbedtls_aes_free(&ae);
    size_t bl = l - 16; bytes pt(bl);
    mbedtls_aes_context ac; mbedtls_aes_init(&ac); mbedtls_aes_setkey_dec(&ac, sk, 256);
    uint8_t ci[16]; memcpy(ci, iv, 16);
    mbedtls_aes_crypt_cbc(&ac, MBEDTLS_AES_DECRYPT, bl, ci, d+16, pt.data());
    mbedtls_aes_free(&ac);
    // PKCS7 unpad FIRST (matching Android Cipher.doFinal behavior)
    size_t ps = bl;
    if (bl > 0) { uint8_t pv = pt[bl-1];
        if (pv > 0 && pv <= 16 && pv <= bl) { bool ok = true;
            for (size_t i = bl - pv; i < bl; i++) if (pt[i] != pv) { ok=false; break; }
            if (ok) ps = bl - pv; } }
    // HMAC verification on UNPADDED data (matching Android)
    uint8_t r3[3]; memcpy(r3, iv+13, 3);
    NSData *hk = [NSData dataWithBytes:sk length:16];
    NSMutableData *hi = [NSMutableData dataWithBytes:r3 length:3];
    [hi appendBytes:pt.data() length:ps];
    NSData *h = hmacSha1((const uint8_t *)hk.bytes, 16, (const uint8_t *)hi.bytes, hi.length);
    if (memcmp((const uint8_t *)h.bytes, iv, 13) != 0) throw std::runtime_error("HMAC fail");
    pt.resize(ps);
    return pt;
}

#pragma mark - RSA OAEP

// Build a DER-encoded PKCS#1 RSAPublicKey from raw modulus + exponent
static NSData *derEncodeRSAPublicKey(const uint8_t *mod, size_t modLen, const uint8_t *exp, size_t expLen) {
    // Each ASN.1 INTEGER: 02 len [bytes]  (add leading 0x00 if high bit set)
    auto prependInt = [](bytes &buf, const uint8_t *val, size_t len) {
        buf.insert(buf.begin(), val, val + len);
        if (buf.size() > 0 && (buf[0] & 0x80)) buf.insert(buf.begin(), 0x00);
        size_t ilen = buf.size();
        if (ilen < 128) { buf.insert(buf.begin(), (uint8_t)ilen); }
        else { bytes lb; size_t t = ilen; while (t) { lb.insert(lb.begin(), (uint8_t)(t & 0xFF)); t >>= 8; }
            lb.insert(lb.begin(), (uint8_t)(0x80 | lb.size())); buf.insert(buf.begin(), lb.begin(), lb.end()); }
        buf.insert(buf.begin(), 0x02);
    };
    bytes expDer, modDer;
    prependInt(expDer, exp, expLen);
    prependInt(modDer, mod, modLen);
    bytes seq;
    seq.insert(seq.end(), modDer.begin(), modDer.end());
    seq.insert(seq.end(), expDer.begin(), expDer.end());
    size_t slen = seq.size();
    if (slen < 128) { seq.insert(seq.begin(), (uint8_t)slen); }
    else { bytes lb; size_t t = slen; while (t) { lb.insert(lb.begin(), (uint8_t)(t & 0xFF)); t >>= 8; }
        lb.insert(lb.begin(), (uint8_t)(0x80 | lb.size())); seq.insert(seq.begin(), lb.begin(), lb.end()); }
    seq.insert(seq.begin(), 0x30);
    return [NSData dataWithBytes:seq.data() length:seq.size()];
}

static NSData *rsaEncryptOAEP(const uint8_t *pk, size_t pl, const uint8_t *d, size_t dl) {
    static dispatch_once_t onceToken;
    dispatch_once(&onceToken, ^{ psa_crypto_init(); });

    mbedtls_pk_context ctx; mbedtls_pk_init(&ctx);
    int r = mbedtls_pk_parse_public_key(&ctx, pk, pl);

    // If DER parsing fails, try custom format: [1-byte expLen][exp][mod]
    if (r != 0 && pl >= 3) {
        size_t expLen = pk[0];
        if (1 + expLen < pl) {
            NSData *derKey = derEncodeRSAPublicKey(pk + 1 + expLen, pl - 1 - expLen, pk + 1, expLen);
            if (derKey) {
                mbedtls_pk_free(&ctx);
                r = mbedtls_pk_parse_public_key(&ctx, (const uint8_t *)derKey.bytes, derKey.length);
            }
        }
    }
    if (r != 0) { mbedtls_pk_free(&ctx); return nil; }

    psa_key_attributes_t attributes = psa_key_attributes_init();
    r = mbedtls_pk_get_psa_attributes(&ctx, PSA_KEY_USAGE_ENCRYPT, &attributes);
    if (r != 0) { mbedtls_pk_free(&ctx); return nil; }
    // mbedtls_pk_get_psa_attributes sets algorithm to PKCS1V15_SIGN;
    // override for OAEP encryption
    psa_set_key_algorithm(&attributes, PSA_ALG_RSA_OAEP(PSA_ALG_SHA_1));
    psa_set_key_usage_flags(&attributes, PSA_KEY_USAGE_ENCRYPT);

    mbedtls_svc_key_id_t key_id = 0;
    r = mbedtls_pk_import_into_psa(&ctx, &attributes, &key_id);
    mbedtls_pk_free(&ctx);
    if (r != 0) return nil;

    size_t kl = (psa_get_key_bits(&attributes) + 7) / 8;
    NSMutableData *res = [NSMutableData dataWithLength:kl];
    size_t olen = 0;
    psa_status_t ps = psa_asymmetric_encrypt(key_id, PSA_ALG_RSA_OAEP(PSA_ALG_SHA_1),
                                              d, dl, NULL, 0,
                                              (uint8_t *)res.mutableBytes, kl, &olen);
    psa_destroy_key(key_id);
    if (ps != PSA_SUCCESS) return nil;
    res.length = olen;
    return res;
}

#pragma mark - Chunk decrypt (depot key)

static NSData *decryptChunk(const uint8_t *dk, size_t kl, const uint8_t *e, size_t el) {
    if (el < 16) return nil;
    uint8_t iv[16];
    mbedtls_aes_context ae; mbedtls_aes_init(&ae); mbedtls_aes_setkey_dec(&ae, dk, (unsigned)kl*8);
    mbedtls_aes_crypt_ecb(&ae, MBEDTLS_AES_DECRYPT, e, iv); mbedtls_aes_free(&ae);
    size_t bl = el - 16;
    NSMutableData *pt = [NSMutableData dataWithLength:bl];
    mbedtls_aes_context ac; mbedtls_aes_init(&ac); mbedtls_aes_setkey_dec(&ac, dk, (unsigned)kl*8);
    uint8_t ci[16]; memcpy(ci, iv, 16);
    mbedtls_aes_crypt_cbc(&ac, MBEDTLS_AES_DECRYPT, bl, ci, e+16, (uint8_t *)pt.mutableBytes);
    mbedtls_aes_free(&ac);
    if (bl > 0) { uint8_t p = ((const uint8_t *)pt.bytes)[bl-1];
        if (p > 0 && p <= 16) { size_t ps = bl - p; bool ok = true;
            for (size_t i = ps; i < bl; i++) if (((const uint8_t *)pt.bytes)[i] != p) { ok=false; break; }
            if (ok) pt.length = ps; } }
    return pt;
}

#pragma mark - Filename decrypt

static NSString *decryptFilename(const uint8_t *e, size_t el, NSData *dk) {
    NSString *raw = [[NSString alloc] initWithBytes:e length:el encoding:NSUTF8StringEncoding];
    if (!raw) return nil;
    NSString *norm = [[[[raw stringByReplacingOccurrencesOfString:@"-" withString:@"+"]
                        stringByReplacingOccurrencesOfString:@"_" withString:@"/"]
                       stringByReplacingOccurrencesOfString:@"\n" withString:@""]
                      stringByReplacingOccurrencesOfString:@" " withString:@""];
    NSData *dec = [[NSData alloc] initWithBase64EncodedString:norm options:NSDataBase64DecodingIgnoreUnknownCharacters];
    if (dec.length < 16) return raw;
    uint8_t iv[16];
    mbedtls_aes_context ae; mbedtls_aes_init(&ae);
    mbedtls_aes_setkey_dec(&ae, (const uint8_t *)dk.bytes, (unsigned)dk.length*8);
    mbedtls_aes_crypt_ecb(&ae, MBEDTLS_AES_DECRYPT, (const uint8_t *)dec.bytes, iv);
    mbedtls_aes_free(&ae);
    size_t bl = dec.length - 16;
    NSMutableData *pt = [NSMutableData dataWithLength:bl];
    mbedtls_aes_context ac; mbedtls_aes_init(&ac);
    mbedtls_aes_setkey_dec(&ac, (const uint8_t *)dk.bytes, (unsigned)dk.length*8);
    uint8_t ci[16]; memcpy(ci, iv, 16);
    mbedtls_aes_crypt_cbc(&ac, MBEDTLS_AES_DECRYPT, bl, ci, (const uint8_t *)dec.bytes+16, (uint8_t *)pt.mutableBytes);
    mbedtls_aes_free(&ac);
    // Strip PKCS7 padding (Android's Cipher PKCS5Padding does this automatically)
    if (bl > 0) {
        uint8_t p = ((const uint8_t *)pt.bytes)[bl-1];
        if (p > 0 && p <= 16) {
            size_t ps = bl - p; bool ok = true;
            for (size_t i = ps; i < bl; i++) if (((const uint8_t *)pt.bytes)[i] != p) { ok=false; break; }
            if (ok) pt.length = ps;
        }
    }
    NSString *r = [[NSString alloc] initWithData:pt encoding:NSUTF8StringEncoding];
    return r ? [r stringByTrimmingCharactersInSet:[NSCharacterSet characterSetWithCharactersInString:@"\0"]] : raw;
}

#pragma mark - Unzip from memory using libzip temp file

static NSData *unzipFirstEntry(NSData *zipData) {
    if (zipData.length < 22) return nil;
    mz_zip_archive zip;
    memset(&zip, 0, sizeof(zip));
    if (!mz_zip_reader_init_mem(&zip, zipData.bytes, zipData.length, 0)) return nil;
    NSData *result = nil;
    mz_uint cnt = mz_zip_reader_get_num_files(&zip);
    if (cnt > 0) {
        mz_zip_archive_file_stat stat;
        if (mz_zip_reader_file_stat(&zip, 0, &stat) && stat.m_uncomp_size > 0) {
            size_t outSize = 0;
            void *data = mz_zip_reader_extract_to_heap(&zip, 0, &outSize, 0);
            if (data) {
                result = [NSData dataWithBytesNoCopy:data length:outSize freeWhenDone:YES];
            }
        }
    }
    mz_zip_reader_end(&zip);
    return result;
}

#pragma mark - GZIP decompression

static NSData *gzipDecompress(NSData *data) {
    if (!data || data.length == 0) return nil;
    z_stream strm; memset(&strm, 0, sizeof(strm));
    strm.next_in = (Bytef *)data.bytes;
    strm.avail_in = (uInt)data.length;
    if (inflateInit2(&strm, 15 + 16) != Z_OK) return nil;
    NSMutableData *res = [NSMutableData dataWithLength:data.length * 4];
    int ret;
    do {
        if (strm.total_out > 16 * 1024 * 1024) { inflateEnd(&strm); return nil; }
        if (res.length < strm.total_out + 65536) res.length = strm.total_out + 65536;
        strm.next_out = (Bytef *)res.mutableBytes + strm.total_out;
        strm.avail_out = (uInt)(res.length - strm.total_out);
        ret = inflate(&strm, Z_FINISH);
    } while (ret == Z_OK || (ret == Z_BUF_ERROR && strm.avail_out == 0));
    inflateEnd(&strm);
    if (ret != Z_STREAM_END) return nil;
    res.length = strm.total_out;
    return res;
}

#pragma mark - Steam CM Client

#include "SteamCMWebSocket.inc"

@interface SteamCMClient : NSObject {
@public
    std::mutex _writeMutex;
    std::atomic<int> _sock;
    std::atomic<bool> _closed;
    uint8_t _sessionKey[32];
    BOOL _encrypted;
    int _currentSessionId;
    uint64_t _currentSteamId;
    void (^_onStatus)(NSString *);
    NSThread *_heartbeatThread;
    int _heartbeatSeconds;
    BOOL _heartbeatRunning;
    int64_t _nextJobId;
    uint64_t _readDeadline;
    int _lastLogonResult;
    NSString *_cmHost;
    int _cmPort;
    NSSet<NSString *> *_excludedEndpoints;
    SvenCMWebSocket *_webSocket;
    BOOL _preferWebSocket;
}
- (instancetype)initWithOnStatus:(void(^)(NSString *))os;
- (BOOL)connectWithError:(NSError **)error;
- (BOOL)anonymousLoginWithError:(NSError **)error;
- (BOOL)negotiateEncryptionWithError:(NSError **)error;
- (BOOL)waitForMessage:(int)expected job:(uint64_t)job timeout:(int)seconds body:(bytes *)body error:(NSError **)error;
- (NSArray *)requestCDNServerListWithError:(NSError **)error;
- (NSData *)getDepotDecryptionKey:(int)appId depotId:(int)depotId error:(NSError **)error;
- (uint64_t)requestManifestRequestCode:(int)depotId appId:(int)appId manifestId:(int64_t)manifestId error:(NSError **)error;
- (void)parseLogonResponseHeader:(NSData *)header;
- (void)disconnect;
@end

@implementation SteamCMClient

- (instancetype)initWithOnStatus:(void(^)(NSString *))os {
    if (self = [super init]) { _closed = false; _sock = -1; _encrypted = NO; _preferWebSocket = YES; _currentSessionId = 0; _currentSteamId = ANON_STEAM_ID; _onStatus = os; _heartbeatSeconds = 9; _heartbeatRunning = NO; _nextJobId = 1; _lastLogonResult = -1; }
    return self;
}
- (void)dealloc { [self stopHeartbeat]; [self disconnect]; }
- (void)status:(NSString *)s { if (_onStatus) _onStatus(s); }

- (BOOL)writeExact:(const uint8_t *)d length:(size_t)l {
    size_t o = 0; while (o < l) { ssize_t n = write(_sock, d+o, l-o); if (n > 0) o += n; else if (n == 0) return NO; else if (errno == EINTR) continue; else { logToFile(@"writeExact failed at %zu/%zu errno=%d", o, l, errno); return NO; } }
    return YES;
}
- (BOOL)readExact:(uint8_t *)d length:(size_t)l {
    size_t offset = 0;
    uint64_t deadline = _readDeadline ? _readDeadline : svensteam::milliseconds() + 15000;
    while (offset < l && !_closed) {
        if (svensteam::milliseconds() >= deadline) {
            logToFile(@"readExact: deadline reached at %zu/%zu", offset, l); return NO;
        }
        int descriptor = _sock;
        if (descriptor < 0) return NO;
        pollfd pending = {descriptor, POLLIN, 0};
        int ready = poll(&pending, 1, 100);
        if (ready < 0) { if (errno == EINTR) continue; return NO; }
        if (!ready) continue;
        if (_closed || descriptor != _sock) return NO;
        ssize_t count = recv(descriptor, d + offset, l - offset, MSG_DONTWAIT);
        if (count > 0) offset += size_t(count);
        else if (count == 0) return NO;
        else if (errno != EINTR && errno != EAGAIN && errno != EWOULDBLOCK) return NO;
    }
    if (offset != l) return NO;
    return YES;
}

- (BOOL)connectWithError:(NSError **)error {
    NSUserDefaults *defaults = NSUserDefaults.standardUserDefaults;
    if (_preferWebSocket) {
        NSMutableArray<NSString *> *endpoints = [NSMutableArray array];
        NSString *last = [defaults stringForKey:@"steam_cm_authenticated_wss_endpoint"];
        if (last.length) [endpoints addObject:last];
        [endpoints addObjectsFromArray:CMWebSocketDirectoryServers()];
        NSMutableArray<NSString *> *available = [NSMutableArray array];
        NSMutableArray<NSString *> *failed = [NSMutableArray array];
        for (NSString *endpoint in [[NSOrderedSet orderedSetWithArray:endpoints] array]) {
            if ([_excludedEndpoints containsObject:endpoint]) continue;
            [(CMEndpointHasRecentFailure(endpoint) ? failed : available) addObject:endpoint];
        }
        [available addObjectsFromArray:failed];
        for (NSUInteger index = 0; index < MIN((NSUInteger)2, available.count) && !_closed; ++index) {
            NSString *endpoint = available[index];
            NSRange separator = [endpoint rangeOfString:@":" options:NSBackwardsSearch];
            if (separator.location == NSNotFound || !separator.location) continue;
            NSString *host = [[endpoint substringToIndex:separator.location] stringByTrimmingCharactersInSet:[NSCharacterSet characterSetWithCharactersInString:@"[]"]];
            NSInteger port = [[endpoint substringFromIndex:separator.location + 1] integerValue];
            SvenCMWebSocket *transport = [[SvenCMWebSocket alloc] init];
            @synchronized (self) {
                if (_closed) return NO;
                _webSocket = transport;
            }
            NSError *failure = nil;
            if ([transport openHost:host port:port error:&failure] && !_closed) {
                _cmHost = [endpoint substringToIndex:separator.location]; _cmPort = (int)port;
                logToFile(@"Connected to Steam CM via WSS %@", endpoint);
                return YES;
            }
            [transport close];
            if (_closed) return NO;
            @synchronized (self) { _webSocket = nil; }
            [defaults setDouble:NSDate.date.timeIntervalSince1970 forKey:CMFailureKey([endpoint substringToIndex:separator.location], (int)port)];
            logToFile(@"Steam CM WSS connect failed %@: %@", endpoint, failure.localizedDescription);
        }
    }
    NSString *preferredEndpoint = [defaults stringForKey:@"steam_cm_preferred_endpoint"];
    NSString *defaultEndpoint = CMDefaultEndpoint();
    NSString *lastHost = [defaults stringForKey:@"steam_cm_last_host"];
    NSInteger lastPort = [defaults integerForKey:@"steam_cm_last_port"];
    NSString *authenticatedEndpoint = [defaults stringForKey:@"steam_cm_authenticated_endpoint"];
    NSMutableSet<NSString *> *attempted = [NSMutableSet set];
    BOOL (^tryEndpoint)(NSString *) = ^BOOL(NSString *endpoint) {
        if ([_excludedEndpoints containsObject:endpoint] || [attempted containsObject:endpoint]) return NO;
        [attempted addObject:endpoint];
        NSRange separator = [endpoint rangeOfString:@":" options:NSBackwardsSearch];
        if (separator.location == NSNotFound || separator.location == 0 || _closed) return NO;
        NSString *host = [endpoint substringToIndex:separator.location];
        NSInteger port = [[endpoint substringFromIndex:separator.location + 1] integerValue];
        if (port <= 0 || port > 65535) return NO;
        addrinfo hints = {}; hints.ai_family = AF_INET; hints.ai_socktype = SOCK_STREAM;
        addrinfo *addresses = nullptr;
        std::string service = std::to_string(port);
        int resolveError = getaddrinfo(host.UTF8String, service.c_str(), &hints, &addresses);
        if (resolveError || !addresses) {
            if (!_closed) {
                [defaults setDouble:NSDate.date.timeIntervalSince1970 forKey:CMFailureKey(host, (int)port)];
                logToFile(@"Steam CM DNS failed %@:%ld (%s)", host, (long)port, gai_strerror(resolveError));
            }
            return NO;
        }
        BOOL connected = NO;
        for (addrinfo *current = addresses; current && !_closed && !connected; current = current->ai_next) {
            int descriptor = socket(current->ai_family, current->ai_socktype, current->ai_protocol);
            if (descriptor < 0) continue;
            int noSignal = 1; setsockopt(descriptor, SOL_SOCKET, SO_NOSIGPIPE, &noSignal, sizeof(noSignal));
            int flags = fcntl(descriptor, F_GETFL, 0);
            if (flags < 0 || fcntl(descriptor, F_SETFL, flags | O_NONBLOCK)) { close(descriptor); continue; }
            _sock = descriptor;
            int result = connect(descriptor, current->ai_addr, (socklen_t)current->ai_addrlen);
            if (result < 0 && errno == EINPROGRESS) {
                uint64_t deadline = svensteam::milliseconds() + 5000;
                while (!_closed && _sock == descriptor && svensteam::milliseconds() < deadline) {
                    pollfd pending = {descriptor, POLLOUT, 0};
                    int polled = poll(&pending, 1, 100);
                    if (polled < 0 && errno == EINTR) continue;
                    if (polled > 0) {
                        int socketError = 0; socklen_t length = sizeof(socketError);
                        result = getsockopt(descriptor, SOL_SOCKET, SO_ERROR, &socketError, &length) == 0 && socketError == 0 ? 0 : -1;
                        break;
                    }
                    if (polled < 0) break;
                }
            }
            if (!_closed && result == 0 && _sock == descriptor && fcntl(descriptor, F_SETFL, flags) == 0) {
                timeval timeout = {15, 0};
                setsockopt(descriptor, SOL_SOCKET, SO_RCVTIMEO, &timeout, sizeof(timeout));
                setsockopt(descriptor, SOL_SOCKET, SO_SNDTIMEO, &timeout, sizeof(timeout));
                [defaults setObject:host forKey:@"steam_cm_last_host"];
                [defaults setInteger:port forKey:@"steam_cm_last_port"];
                _cmHost = host; _cmPort = (int)port;
                [self status:@"Connected to Steam"];
                logToFile(@"Connected to Steam CM %@:%ld", host, (long)port);
                connected = YES;
            } else {
                int expected = descriptor;
                if (_sock.compare_exchange_strong(expected, -1)) close(descriptor);
                if (!_closed) {
                    [defaults setDouble:NSDate.date.timeIntervalSince1970 forKey:CMFailureKey(host, (int)port)];
                    logToFile(@"Steam CM connect failed %@:%ld", host, (long)port);
                }
            }
        }
        freeaddrinfo(addresses);
        return connected;
    };

    NSString *lastEndpoint = lastHost.length && lastPort > 0 && lastPort <= 65535 ?
        [NSString stringWithFormat:@"%@:%ld", lastHost, (long)lastPort] : nil;
    if (preferredEndpoint.length && !CMEndpointHasRecentFailure(preferredEndpoint) && tryEndpoint(preferredEndpoint)) return YES;
    if (_closed) return NO;
    if (authenticatedEndpoint.length && !CMEndpointHasRecentFailure(authenticatedEndpoint) && tryEndpoint(authenticatedEndpoint)) return YES;
    if (_closed) return NO;
    if (!preferredEndpoint.length && !CMEndpointHasRecentFailure(defaultEndpoint) && tryEndpoint(defaultEndpoint)) return YES;
    if (_closed) return NO;
    if (lastEndpoint && !CMHasRecentFailure(lastHost, (int)lastPort) && tryEndpoint(lastEndpoint)) return YES;
    if (_closed) return NO;
    NSMutableArray<NSString *> *endpoints = [NSMutableArray arrayWithArray:CMDirectoryServers()];
    [endpoints addObject:@"ext1-sea1.steamserver.net:27017"];
    for (NSString *host in CM_SERVERS()) [endpoints addObject:[host stringByAppendingFormat:@":%d", CM_PORT]];
    NSMutableArray<NSString *> *available = [NSMutableArray array];
    NSMutableArray<NSString *> *recentlyFailed = [NSMutableArray array];
    for (NSString *endpoint in [[NSOrderedSet orderedSetWithArray:endpoints] array]) {
        if ([_excludedEndpoints containsObject:endpoint] || [attempted containsObject:endpoint]) continue;
        NSRange separator = [endpoint rangeOfString:@":" options:NSBackwardsSearch];
        if (separator.location == NSNotFound || separator.location == 0) continue;
        NSString *host = [endpoint substringToIndex:separator.location];
        NSInteger port = [[endpoint substringFromIndex:separator.location + 1] integerValue];
        if (CMHasRecentFailure(host, (int)port)) [recentlyFailed addObject:endpoint];
        else [available addObject:endpoint];
    }
    [available addObjectsFromArray:recentlyFailed];
    NSUInteger attemptCount = MIN((NSUInteger)12, available.count);
    for (NSUInteger index = 0; index < attemptCount && !_closed; index++) {
        if (tryEndpoint(available[index])) return YES;
    }
    if (error) *error = [NSError errorWithDomain:@"SteamCM" code:-1 userInfo:@{NSLocalizedDescriptionKey:_closed ? @"Steam connection cancelled" : @"[connect] No Steam CM server reachable, try change SteamCM mirror"}];
    return NO;
}

- (void)disconnect {
    _closed = true; [self stopHeartbeat];
    SvenCMWebSocket *webSocket;
    @synchronized (self) { webSocket = _webSocket; }
    [webSocket close];
    int descriptor = _sock.exchange(-1);
    if (descriptor >= 0) { shutdown(descriptor, SHUT_RDWR); close(descriptor); }
}

- (void)sendRaw:(const bytes &)d {
    std::lock_guard<std::mutex> lock(_writeMutex);
    if (_webSocket) {
        NSError *error = nil;
        if (![_webSocket sendData:[NSData dataWithBytes:d.data() length:d.size()] error:&error])
            throw std::runtime_error("Steam WebSocket connection lost while sending data");
        return;
    }
    uint32_t len = (uint32_t)d.size(), magic = TCP_MAGIC;
    uint8_t h[8]; memcpy(h, &len, 4); memcpy(h+4, &magic, 4);
    logToFile(@"sendRaw: len=%u magic=0x%08x", len, magic);
    if (![self writeExact:h length:8] || ![self writeExact:d.data() length:d.size()]) throw std::runtime_error("Steam connection lost while sending data");
}

- (void)sendProtobufMsg:(int)emsg body:(const bytes &)body header:(const bytes &)header {
    logToFile(@"sendProtobufMsg: emsg=%d header=%zu body=%zu encrypted=%d", emsg, header.size(), body.size(), _encrypted);
    bytes p; auto ep = packFixed32(emsg|PROTO_MASK); p.insert(p.end(), ep.begin(), ep.end());
    auto hl = packFixed32((int32_t)header.size()); p.insert(p.end(), hl.begin(), hl.end());
    p.insert(p.end(), header.begin(), header.end()); p.insert(p.end(), body.begin(), body.end());
    logToFile(@"  plain pdu size=%zu", p.size());
    bytes fp = _encrypted ? encryptAES(_sessionKey, p) : p;
    logToFile(@"  wire size=%zu", fp.size());
    [self sendRaw:fp];
}

#pragma mark - Heartbeat

- (void)startHeartbeat:(int)intervalSeconds {
    [self stopHeartbeat];
    intervalSeconds = std::max(3, std::min(60, intervalSeconds));
    _heartbeatSeconds = intervalSeconds;
    _heartbeatRunning = YES;
    __weak SteamCMClient *weakClient = self;
    _heartbeatThread = [[NSThread alloc] initWithBlock:^{
        while (![NSThread currentThread].isCancelled) {
            [NSThread sleepForTimeInterval:intervalSeconds];
            if ([NSThread currentThread].isCancelled) break;
            SteamCMClient *client = weakClient;
            if (!client) break;
            bytes body; auto f = packVarint((1<<3)|0); auto v = packVarint(1);
            body.insert(body.end(),f.begin(),f.end()); body.insert(body.end(),v.begin(),v.end());
            bytes hdr; auto h1 = packVarint((1<<3)|1); auto si = packFixed64(client->_currentSteamId);
            hdr.insert(hdr.end(),h1.begin(),h1.end()); hdr.insert(hdr.end(),si.begin(),si.end());
            auto h2 = packVarint((2<<3)|0); auto se = packVarint32(client->_currentSessionId);
            hdr.insert(hdr.end(),h2.begin(),h2.end()); hdr.insert(hdr.end(),se.begin(),se.end());
            logToFile(@"Sending heartbeat (sessionId=%d steamId=%llu)", client->_currentSessionId, (unsigned long long)client->_currentSteamId);
            try { [client sendProtobufMsg:svensteam::clientHeartbeat body:body header:hdr]; } catch (...) { break; }
        }
    }];
    _heartbeatThread.name = @"SteamCM-Heartbeat";
    [_heartbeatThread start];
}

- (void)stopHeartbeat {
    _heartbeatRunning = NO;
    if (_heartbeatThread) {
        [_heartbeatThread cancel];
        _heartbeatThread = nil;
    }
}

#pragma mark - Multi (emsg=1) message parsing

- (NSArray<NSDictionary *> *)parseMultiMessage:(const bytes &)body {
    using namespace svensteam;
    uint64_t inflatedSize = value(body, 1);
    if (inflatedSize > 16 * 1024 * 1024) throw std::runtime_error("Steam multi-message is too large");
    Buffer contents = blob(body, 2);
    if (inflatedSize) {
        NSData *decoded = gzipDecompress([NSData dataWithBytes:contents.data() length:contents.size()]);
        if (!decoded || decoded.length != inflatedSize) throw std::runtime_error("Invalid compressed Steam multi-message");
        contents.assign((const uint8_t *)decoded.bytes, (const uint8_t *)decoded.bytes + decoded.length);
    }
    NSMutableArray *messages = [NSMutableArray array];
    for (size_t offset = 0; offset < contents.size();) {
        size_t length = size_t(readInteger(contents, offset, 4)); offset += 4;
        if (length < 8 || length > contents.size() - offset) throw std::runtime_error("Invalid Steam sub-message length");
        uint32_t message = uint32_t(readInteger(contents, offset, 4));
        if (!(message & 0x80000000)) { offset += length; continue; }
        size_t headerLength = size_t(readInteger(contents, offset + 4, 4));
        if (headerLength > length - 8) throw std::runtime_error("Invalid Steam sub-message header");
        [messages addObject:@{@"emsg":@(message & 0x7fffffff),
            @"header":[NSData dataWithBytes:contents.data() + offset + 8 length:headerLength],
            @"body":[NSData dataWithBytes:contents.data() + offset + 8 + headerLength length:length - 8 - headerLength]}];
        offset += length;
    }
    return messages;
}

- (BOOL)readMessageWithEmsg:(int*)oe body:(bytes*)ob isProto:(BOOL*)op header:(bytes*)oh error:(NSError**)err {
    bytes payload;
    if (_webSocket) {
        uint64_t deadline = _readDeadline ? _readDeadline : svensteam::milliseconds() + 15000;
        NSData *message = [_webSocket receiveUntil:deadline error:err];
        if (!message) return NO;
        const uint8_t *data = (const uint8_t *)message.bytes;
        payload.assign(data, data + message.length);
    } else {
        uint8_t lb[4]; if (![self readExact:lb length:4]) { logToFile(@"readMessage: failed reading len"); if (err) *err = [NSError errorWithDomain:@"SteamCM" code:-1 userInfo:@{NSLocalizedDescriptionKey:@"Closed reading len"}]; return NO; }
        int32_t pl = readInt32LE(lb, 0);
        logToFile(@"readMessage: packetLen=%d encrypted=%d", pl, _encrypted);
        uint8_t mb[4]; if (![self readExact:mb length:4]) { logToFile(@"readMessage: failed reading magic after len=%d", pl); if (err) *err = [NSError errorWithDomain:@"SteamCM" code:-1 userInfo:@{NSLocalizedDescriptionKey:@"Closed reading magic"}]; return NO; }
        int32_t magic = readInt32LE(mb,0);
        if (magic != TCP_MAGIC) { logToFile(@"readMessage: BAD MAGIC 0x%08x (expected 0x%08x)", magic, TCP_MAGIC); if (err) *err = [NSError errorWithDomain:@"SteamCM" code:-1 userInfo:@{NSLocalizedDescriptionKey:@"Bad magic"}]; return NO; }
        if (pl < 4 || pl > 1000000) { logToFile(@"readMessage: BAD LEN %d", pl); if (err) *err = [NSError errorWithDomain:@"SteamCM" code:-1 userInfo:@{NSLocalizedDescriptionKey:[NSString stringWithFormat:@"Bad len %d",pl]}]; return NO; }
        bytes ep((size_t)pl); if (![self readExact:ep.data() length:(size_t)pl]) { logToFile(@"readMessage: failed reading %d byte payload", pl); if (err) *err = [NSError errorWithDomain:@"SteamCM" code:-1 userInfo:@{NSLocalizedDescriptionKey:@"Closed reading payload"}]; return NO; }
        if (_encrypted) { try { logToFile(@"readMessage: decrypting %zu bytes...", ep.size()); payload = decryptAES(_sessionKey, ep.data(), ep.size()); logToFile(@"readMessage: decrypted to %zu bytes", payload.size()); } catch (...) { logToFile(@"readMessage: DECRYPT FAILED"); if (err) *err = [NSError errorWithDomain:@"SteamCM" code:-1 userInfo:@{NSLocalizedDescriptionKey:@"Decrypt failed"}]; return NO; } }
        else payload = ep;
    }
    if (payload.size() < 8) { logToFile(@"readMessage: payload too small %zu", payload.size()); if (err) *err = [NSError errorWithDomain:@"SteamCM" code:-1 userInfo:@{NSLocalizedDescriptionKey:@"Payload too small"}]; return NO; }
    int re = readInt32LE(payload.data(), 0); BOOL ip = (re & PROTO_MASK) != 0;
    size_t off = 4;
    if (ip) { int hl = readInt32LE(payload.data(), off); off += 4; if (hl < 0 || (size_t)hl > payload.size() - off) return NO; if (oh) oh->assign(payload.begin()+off, payload.begin()+off+hl); off += hl; } else { if (payload.size() < 20) return NO; off += 16; }
    if (oe) *oe = re & 0x7FFFFFFF; if (op) *op = ip;
    if (ob) ob->assign(payload.begin()+off, payload.end());
    logToFile(@"readMessage: body=%zu", ob ? ob->size() : 0);
    return YES;
}

- (BOOL)negotiateEncryptionWithError:(NSError **)error {
    if (_webSocket) { _encrypted = NO; return YES; }
    arc4random_buf(_sessionKey, 32); _encrypted = NO;
    [self status:@"Waiting for encrypt request..."];
    logToFile(@"Waiting for ChannelEncryptRequest...");
    int emsg; bytes body; BOOL isProto;
    if (![self readMessageWithEmsg:&emsg body:&body isProto:&isProto header:nil error:error]) {
        logToFile(@"Failed to read ChannelEncryptRequest");
        return NO;
    }
    logToFile(@"Got msg: emsg=%d isProto=%d bodySize=%zu", emsg, isProto, body.size());

    NSData *pubKey; bytes challenge;
    if (isProto) {
        size_t p = 0;
        skipProtoField(body.data(), p, body.size()); // protocol_version
        skipProtoField(body.data(), p, body.size()); // universe
        uint64_t ftag = SteamProto::readVarint(body.data(), p, body.size());
        int fn = (int)(ftag >> 3);
        int wt = (int)(ftag & 7);
        logToFile(@"Proto field 3: tag=0x%llx fn=%d wt=%d pos=%zu size=%zu", (unsigned long long)ftag, fn, wt, p, body.size());
        if (wt == 2) {
            uint64_t kl = SteamProto::readVarint(body.data(), p, body.size());
            logToFile(@"  -> bytes field, keyLen=%llu", (unsigned long long)kl);
            if (kl > 0 && p + kl <= body.size()) {
                pubKey = [NSData dataWithBytes:body.data()+p length:(NSUInteger)kl];
                p += (size_t)kl;
            }
        } else if (wt == 0) {
            uint64_t kl = SteamProto::readVarint(body.data(), p, body.size());
            logToFile(@"  -> varint field, value=%llu", (unsigned long long)kl);
            if (kl > 0 && p + (size_t)kl <= body.size()) {
                pubKey = [NSData dataWithBytes:body.data()+p length:(NSUInteger)kl];
                p += (size_t)kl;
            }
        }
        logToFile(@"  pubKey size=%lu pos=%zu", (unsigned long)pubKey.length, p);
        // Field 4 = challenge (bytes). Match Android: read ALL remaining bytes
        // (including protobuf tag + length framing) to match server expectations
        if (p < body.size()) {
            challenge.assign(body.begin()+p, body.end());
        }
        logToFile(@"  challenge size=%zu", challenge.size());
    } else {
        pubKey = steamPublicKey();
        size_t off = 8; if (off < body.size()) challenge = bytes(body.begin()+off, body.end());
        logToFile(@"Legacy format: pubKey=%lu challenge=%zu", (unsigned long)pubKey.length, challenge.size());
    }

    NSMutableData *blobToEncrypt = [NSMutableData dataWithBytes:_sessionKey length:32];
    [blobToEncrypt appendBytes:challenge.data() length:challenge.size()];
    logToFile(@"blobToEncrypt size=%lu", (unsigned long)blobToEncrypt.length);

    NSData *eb = rsaEncryptOAEP((const uint8_t *)pubKey.bytes, pubKey.length, (const uint8_t *)blobToEncrypt.bytes, blobToEncrypt.length);
    if (!eb) {
        logToFile(@"RSA encrypt failed with server key, trying hardcoded key");
        pubKey = steamPublicKey();
        eb = rsaEncryptOAEP((const uint8_t *)pubKey.bytes, pubKey.length, (const uint8_t *)blobToEncrypt.bytes, blobToEncrypt.length);
    }
    if (!eb) {
        logToFile(@"RSA encrypt failed with hardcoded key too!");
        if (error) *error = [NSError errorWithDomain:@"SteamCM" code:-1 userInfo:@{NSLocalizedDescriptionKey:@"RSA failed"}];
        return NO;
    }
    logToFile(@"RSA encrypt success, encrypted size=%lu", (unsigned long)eb.length);

    NSData *bc = eb;
    uint32_t crc = (uint32_t)crc32(0, (const uint8_t *)eb.bytes, (uInt)eb.length);
    bytes er; auto r1 = packFixed32(1304); er.insert(er.end(), r1.begin(), r1.end());
    auto r2 = packFixed64(-1); er.insert(er.end(), r2.begin(), r2.end());
    auto r3 = packFixed64(-1); er.insert(er.end(), r3.begin(), r3.end());
    auto b1 = packFixed32(1); er.insert(er.end(), b1.begin(), b1.end());
    auto b2 = packFixed32((int32_t)bc.length); er.insert(er.end(), b2.begin(), b2.end());
    er.insert(er.end(), (const uint8_t *)bc.bytes, (const uint8_t *)bc.bytes+bc.length);
    auto cf = packFixed32((int32_t)crc); er.insert(er.end(), cf.begin(), cf.end());
    auto zf = packFixed32(0); er.insert(er.end(), zf.begin(), zf.end());
    [self sendRaw:er]; [self status:@"Sent encrypt response"];

    if (![self readMessageWithEmsg:&emsg body:&body isProto:&isProto header:nil error:error]) {
        logToFile(@"Failed to read ChannelEncryptResult");
        return NO;
    }
    logToFile(@"ChannelEncryptResult: emsg=%d isProto=%d bodySize=%zu", emsg, isProto, body.size());
    // Parse eresult — handle both proto (varint) and non-proto (LE int32) formats
    int eresult = 0;
    if (isProto && body.size() > 0) {
        size_t ep = 0;
        SteamProto::readVarint(body.data(), ep, body.size()); // skip field tag
        eresult = (int)SteamProto::readVarint(body.data(), ep, body.size());
    } else if (body.size() >= 4) {
        eresult = readInt32LE(body.data(), 0);
    }
    logToFile(@"Encrypt result: %d", eresult);
    if (eresult != 1) { _lastLogonResult = eresult; if (error) *error = [NSError errorWithDomain:@"SteamCM" code:-1 userInfo:@{NSLocalizedDescriptionKey:[NSString stringWithFormat:@"Handshake failed: eresult=%d",eresult]}]; return NO; }
    _encrypted = YES; [self status:@"Connecting Steam..."];
    logToFile(@"Encryption established, sending ClientHello...");

    return YES;
}

- (BOOL)anonymousLoginWithError:(NSError **)error {
    _lastLogonResult = -1;
    if (![self negotiateEncryptionWithError:error]) return NO;
    // Build proto header helper
    auto buildHeader = [&](uint64_t steamId, int sessionId) -> bytes {
        bytes h;
        auto t1 = packVarint((1<<3)|1); auto v1 = packFixed64(steamId);
        h.insert(h.end(), t1.begin(), t1.end()); h.insert(h.end(), v1.begin(), v1.end());
        auto t2 = packVarint((2<<3)|0); auto v2 = packVarint(sessionId);
        h.insert(h.end(), t2.begin(), t2.end()); h.insert(h.end(), v2.begin(), v2.end());
        return h;
    };

    // ClientHello (9805) — MUST include header with steamId like Android does
    bytes hb; auto hf = packVarint((1<<3)|0); hb.insert(hb.end(),hf.begin(),hf.end());
    auto hv = packVarint(65581); hb.insert(hb.end(),hv.begin(),hv.end());
    bytes helloHeader = buildHeader(_currentSteamId, 0);
    logToFile(@"Sending ClientHello (emsg=9805) header=%zu body=%zu", helloHeader.size(), hb.size());
    [self sendProtobufMsg:9805 body:hb header:helloHeader];
    usleep(100000);

    // ClientLogon (5514)
    bytes lb; auto lf = packVarint((1<<3)|0); lb.insert(lb.end(),lf.begin(),lf.end());
    auto lv = packVarint(65581); lb.insert(lb.end(),lv.begin(),lv.end());
    auto lf6 = packVarint((6<<3)|2); bytes lang={'e','n','g','l','i','s','h'};
    auto ll = packVarint((int64_t)lang.size()); lb.insert(lb.end(),lf6.begin(),lf6.end());
    lb.insert(lb.end(),ll.begin(),ll.end()); lb.insert(lb.end(),lang.begin(),lang.end());
    auto lf7 = packVarint((7<<3)|0); auto lv7 = packVarint((int64_t)-500);
    lb.insert(lb.end(),lf7.begin(),lf7.end()); lb.insert(lb.end(),lv7.begin(),lv7.end());
    auto lf30 = packVarint((30<<3)|2); bytes mid={'J','a','v','a','S','t','e','a','m','-','S','e','r','i','a','l','N','u','m','b','e','r'};
    auto ml = packVarint((int64_t)mid.size()); lb.insert(lb.end(),lf30.begin(),lf30.end());
    lb.insert(lb.end(),ml.begin(),ml.end()); lb.insert(lb.end(),mid.begin(),mid.end());
    bytes lh = buildHeader(_currentSteamId, 0);
    logToFile(@"Sending ClientLogon (emsg=5514) header=%zu body=%zu", lh.size(), lb.size());
    [self sendProtobufMsg:5514 body:lb header:lh];

    BOOL ok = NO;
    for (int t = 0; t < 10 && !ok; t++) {
        int emsg = 0;
        BOOL isProto = NO;
        bytes body, hdr;
        if (![self readMessageWithEmsg:&emsg body:&body isProto:&isProto header:&hdr error:nil]) {
            logToFile(@"Login response read failed (try %d)", t);
            usleep(100000); continue;
        }
        logToFile(@"Login response: emsg=%d isProto=%d bodySize=%zu (try %d)", emsg, isProto, body.size(), t);
        if (emsg == 1) {
            NSArray *subs = [self parseMultiMessage:body];
            for (NSDictionary *sub in subs) {
                int se = [sub[@"emsg"] intValue];
                NSData *sd = sub[@"body"];
                NSData *sh = sub[@"header"];
                logToFile(@"  Sub-msg: emsg=%d size=%lu", se, (unsigned long)sd.length);
                if (se == 751) {
                    if (sh) [self parseLogonResponseHeader:sh];
                    const uint8_t *sp = (const uint8_t *)sd.bytes;
                    size_t sl = sd.length, spp = 0;
                    while (spp < sl) {
                        uint64_t tag = SteamProto::readVarint(sp, spp, sl);
                        int fn = (int)(tag>>3), wt = (int)(tag&7);
                        if (fn == 1 && wt == 0) {
                            int lr = (int)SteamProto::readVarint(sp, spp, sl);
                            _lastLogonResult = lr;
                            if (lr == 1) ok = YES;
                        } else if (fn == 3 && wt == 0) {
                            _heartbeatSeconds = (int)SteamProto::readVarint(sp, spp, sl);
                            logToFile(@"  heartbeat_seconds=%d", _heartbeatSeconds);
                        } else {
                            if (wt == 0) SteamProto::readVarint(sp, spp, sl);
                            else if (wt == 1) spp += 8;
                            else if (wt == 2) { uint64_t l = SteamProto::readVarint(sp, spp, sl); spp += (size_t)l; }
                            else if (wt == 5) spp += 4;
                            else spp++;
                        }
                    }
                }
            }
        } else if (emsg == 751) {
            NSData *hdrData = [NSData dataWithBytes:hdr.data() length:hdr.size()];
            [self parseLogonResponseHeader:hdrData];
            size_t sp = 0;
            while (sp < body.size()) {
                uint64_t tag = SteamProto::readVarint(body.data(), sp, body.size());
                int fn = (int)(tag>>3), wt = (int)(tag&7);
                if (fn == 1 && wt == 0) {
                    int lr = (int)SteamProto::readVarint(body.data(), sp, body.size());
                    _lastLogonResult = lr;
                    logToFile(@"  Direct logon: eresult=%d sessionId=%d steamId=%llu", lr, _currentSessionId, (unsigned long long)_currentSteamId);
                    if (lr == 1) ok = YES;
                } else if (fn == 3 && wt == 0) {
                    _heartbeatSeconds = (int)SteamProto::readVarint(body.data(), sp, body.size());
                    logToFile(@"  heartbeat_seconds=%d", _heartbeatSeconds);
                } else {
                    if (wt == 0) SteamProto::readVarint(body.data(), sp, body.size());
                    else if (wt == 1) sp += 8;
                    else if (wt == 2) { uint64_t l = SteamProto::readVarint(body.data(), sp, body.size()); sp += (size_t)l; }
                    else if (wt == 5) sp += 4;
                    else sp++;
                }
            }
        } else if (emsg == 757) {
            logToFile(@"  ServiceMethodResponse (emsg 757) — login rejected");
            break;
        } else {
            logToFile(@"  Unexpected emsg=%d in login loop", emsg);
        }
    }
    if (!ok) { if (error) *error = [NSError errorWithDomain:@"SteamCM" code:-1 userInfo:@{NSLocalizedDescriptionKey:@"Login failed"}]; return NO; }
    [self status:@"Logged in to Steam"];
    logToFile(@"Login success! sessionId=%d steamId=%llu", _currentSessionId, (unsigned long long)_currentSteamId);
    [self startHeartbeat:_heartbeatSeconds];
    return YES;
}

- (void)parseLogonResponseHeader:(NSData *)header {
    const uint8_t *b = (const uint8_t *)header.bytes;
    size_t l = header.length, p = 0;
    while (p < l) {
        uint64_t tag = SteamProto::readVarint(b, p, l);
        int fn = (int)(tag >> 3), wt = (int)(tag & 7);
        if (fn == 1 && wt == 1 && p + 8 <= l) {
            _currentSteamId = (uint64_t)readInt64LE(b, p);
            p += 8;
        } else if (fn == 2) {
            if (wt == 0) _currentSessionId = (int)SteamProto::readVarint(b, p, l);
            else if (wt == 5 && p + 4 <= l) { _currentSessionId = readInt32LE(b, p); p += 4; }
            else { if (wt == 0) SteamProto::readVarint(b, p, l); else if (wt == 1) p += 8; else if (wt == 2) { uint64_t sl = SteamProto::readVarint(b, p, l); p += (size_t)sl; } else if (wt == 5) p += 4; else p++; }
        } else {
            if (wt == 0) SteamProto::readVarint(b, p, l);
            else if (wt == 1) p += 8;
            else if (wt == 2) { uint64_t sl = SteamProto::readVarint(b, p, l); p += (size_t)sl; }
            else if (wt == 5) p += 4;
            else p++;
        }
    }
}

- (BOOL)waitForMessage:(int)expected job:(uint64_t)job timeout:(int)seconds body:(bytes *)response error:(NSError **)error {
    using namespace svensteam;
    _readDeadline = milliseconds() + uint64_t(seconds) * 1000;
    try {
        while (!_closed && milliseconds() < _readDeadline) {
            @autoreleasepool {
                int message = 0; BOOL proto = NO; bytes body, protoHeader;
                if (![self readMessageWithEmsg:&message body:&body isProto:&proto header:&protoHeader error:nil])
                    throw std::runtime_error(_closed ? "Installation cancelled" : "Steam content request timed out or the connection was lost. Please try again.");
                NSArray *packets = message == 1 ? [self parseMultiMessage:body] :
                    @[@{@"emsg":@(message), @"body":[NSData dataWithBytes:body.data() length:body.size()],
                        @"header":[NSData dataWithBytes:protoHeader.data() length:protoHeader.size()]}];
                for (NSDictionary *packet in packets) {
                    int reply = [packet[@"emsg"] intValue];
                    if (reply == 757) throw std::runtime_error("Steam closed the content download session. Please try again.");
                    NSData *encodedHeader = packet[@"header"];
                    Buffer decodedHeader((const uint8_t *)encodedHeader.bytes, (const uint8_t *)encodedHeader.bytes + encodedHeader.length);
                    if (!contentReplyMatches(reply, decodedHeader, expected, job)) continue;
                    int result = int(value(decodedHeader, 13, 1));
                    if (result != 1) throw std::runtime_error("Steam content request failed (result " + std::to_string(result) + ").");
                    NSData *encodedBody = packet[@"body"];
                    response->assign((const uint8_t *)encodedBody.bytes, (const uint8_t *)encodedBody.bytes + encodedBody.length);
                    _readDeadline = 0;
                    return YES;
                }
            }
        }
        throw std::runtime_error(_closed ? "Installation cancelled" : "Steam content request timed out. Please try again.");
    } catch (const std::exception &failure) {
        logToFile(@"[content] request %d job %llu failed: %s", expected, (unsigned long long)job, failure.what());
        if (error) *error = [NSError errorWithDomain:@"SteamCM" code:1 userInfo:@{NSLocalizedDescriptionKey:[NSString stringWithUTF8String:failure.what()]}];
        [self disconnect];
        return NO;
    }
}

- (NSArray *)requestCDNServerListWithError:(NSError **)error {
    using namespace svensteam;
    Buffer request, response; number(request, 2, 20);
    uint64_t job = uint64_t(_nextJobId++);
    [self sendProtobufMsg:151 body:request header:header(_currentSteamId, _currentSessionId, job, "ContentServerDirectory.GetServersForSteamPipe#1")];
    if (![self waitForMessage:147 job:job timeout:30 body:&response error:error]) return nil;
    NSMutableArray *servers = [NSMutableArray array];
    for (const auto &host : contentHosts(response)) [servers addObject:[NSString stringWithUTF8String:host.c_str()]];
    if (!servers.count && error) *error = [NSError errorWithDomain:@"SteamCM" code:1 userInfo:@{NSLocalizedDescriptionKey:@"Steam returned no usable content servers. Please try again."}];
    return servers;
}

- (NSData *)getDepotDecryptionKey:(int)appId depotId:(int)depotId error:(NSError **)error {
    using namespace svensteam;
    Buffer request, response; number(request, 1, depotId); number(request, 2, appId);
    uint64_t job = uint64_t(_nextJobId++);
    [self sendProtobufMsg:5438 body:request header:header(_currentSteamId, _currentSessionId, job)];
    if (![self waitForMessage:5439 job:job timeout:30 body:&response error:error]) return nil;
    Buffer key = depotDecryptionKey(response, unsigned(depotId));
    return [NSData dataWithBytes:key.data() length:key.size()];
}

- (uint64_t)requestManifestRequestCode:(int)depotId appId:(int)appId manifestId:(int64_t)manifestId error:(NSError **)error {
    using namespace svensteam;
    Buffer request, response; number(request, 1, appId); number(request, 2, depotId); number(request, 3, uint64_t(manifestId));
    uint64_t job = uint64_t(_nextJobId++);
    [self sendProtobufMsg:151 body:request header:header(_currentSteamId, _currentSessionId, job, "ContentServerDirectory.GetManifestRequestCode#1")];
    if (![self waitForMessage:147 job:job timeout:30 body:&response error:error]) return 0;
    uint64_t code = value(response, 1);
    if (!code && error) *error = [NSError errorWithDomain:@"SteamCM" code:1 userInfo:@{NSLocalizedDescriptionKey:@"Steam did not authorize the content manifest. Please try again."}];
    return code;
}

@end

#include "SteamService.inc"

#pragma mark - Manifest download & parsing

static NSData *downloadManifestFromCDN(int depotId, int64_t manifestId, uint64_t rc, NSArray *hosts, BOOL(^cancelled)(void)) {
    int hc = (int)(hosts.count % INT_MAX);
    if (!hc) return nil;
    int retryDelay = 500;
    int firstHost = workingHostIndex(depotId, hosts);
    for (int attempt = 0; attempt < MIN(hc * 2, 8); attempt++) {
        if (cancelled()) return nil;
        int hi = firstHost + attempt;
        NSString *host = hosts[hi % hc];
        NSString *path = rc>0 ? [NSString stringWithFormat:@"depot/%d/manifest/%lld/5/%llu",depotId,(long long)manifestId,(unsigned long long)rc]
                               : [NSString stringWithFormat:@"depot/%d/manifest/%lld/5",depotId,(long long)manifestId];
        NSMutableURLRequest *req = [NSMutableURLRequest requestWithURL:[NSURL URLWithString:[NSString stringWithFormat:@"https://%@/%@",host,path]]];
        [req setValue:@"Valve/Steam HTTP Client 1.0" forHTTPHeaderField:@"User-Agent"]; req.timeoutInterval=10;
        dispatch_semaphore_t sem = dispatch_semaphore_create(0); __block NSData *res=nil;
        __block int statusCode = 0;
        NSURLSessionDataTask *task = [NSURLSession.sharedSession dataTaskWithRequest:req completionHandler:^(NSData *d, NSURLResponse *r, NSError *e) {
            if (e) logToFile(@"[cdn-manifest] depot %d host %@ error: %@", depotId, host, e.localizedDescription);
            statusCode = (int)((NSHTTPURLResponse *)r).statusCode;
            if (statusCode == 200 && d.length>0) res = unzipFirstEntry(d);
            dispatch_semaphore_signal(sem);
        }];
        [task resume];
        uint64_t deadline = svensteam::milliseconds() + 30000;
        while (dispatch_semaphore_wait(sem, dispatch_time(DISPATCH_TIME_NOW, 200 * NSEC_PER_MSEC))) {
            if (cancelled() || svensteam::milliseconds() >= deadline) { [task cancel]; return nil; }
        }
        if (cancelled()) return nil;
        if (res) { logToFile(@"[cdn-manifest] depot %d host %@ OK (%d bytes)", depotId, host, (int)res.length); setWorkingHostIndex(depotId, hi % hc); return res; }
        logToFile(@"[cdn-manifest] depot %d host %@ FAILED HTTP %d (try %d)", depotId, host, statusCode, hi);
        for (int waited = 0; waited < retryDelay && !cancelled(); waited += 100) usleep(100000);
        retryDelay = MIN(retryDelay * 1.5, 5000);
    }
    logToFile(@"[cdn-manifest] depot %d ALL HOSTS EXHAUSTED", depotId);
    return nil;
}

static NSArray *parseManifestFiles(NSData *data, NSData *depotKey) {
    using namespace svensteam;
    try {
        Buffer bytes((const uint8_t *)data.bytes, (const uint8_t *)data.bytes + data.length), payload;
        bool encrypted = true;
        for (size_t offset = 0; bytes.size() - offset >= 8;) {
            uint32_t magic = uint32_t(readInteger(bytes, offset, 4)); offset += 4;
            size_t length = size_t(readInteger(bytes, offset, 4)); offset += 4;
            if (length > bytes.size() - offset) return @[];
            Buffer section(bytes.begin() + offset, bytes.begin() + offset + length);
            if (magic == 0x71f617d0) payload = section;
            else if (magic == 0x1f4812be) encrypted = value(section, 4) != 0;
            offset += length;
        }
        NSMutableArray *files = [NSMutableArray array];
        for (const auto &entry : fields(payload)) {
            if (entry.id != 1 || entry.wire != 2) continue;
            auto rawName = blob(entry.bytes, 1); uint64_t size = value(entry.bytes, 2), flags = value(entry.bytes, 3);
            if (size > 64ULL * 1024 * 1024 * 1024 || value(entry.bytes, 7) || !blob(entry.bytes, 7).empty()) continue;
            NSString *path = encrypted ? decryptFilename(rawName.data(), rawName.size(), depotKey) : [[NSString alloc] initWithBytes:rawName.data() length:rawName.size() encoding:NSUTF8StringEncoding];
            path = [path stringByReplacingOccurrencesOfString:@"\\" withString:@"/"];
            if (!path.length) continue;
            NSMutableArray *chunks = [NSMutableArray array];
            for (const auto &chunkField : fields(entry.bytes)) {
                if (chunkField.id != 6 || chunkField.wire != 2) continue;
                auto hash = blob(chunkField.bytes, 1); uint64_t offset = value(chunkField.bytes, 3), length = value(chunkField.bytes, 4);
                if (hash.size() != 20 || offset > size || length > size - offset) throw std::runtime_error("Invalid depot chunk bounds");
                [chunks addObject:@{@"sha1":[NSData dataWithBytes:hash.data() length:hash.size()], @"checksum":@(uint32_t(value(chunkField.bytes, 2))),
                    @"offset":@(offset), @"uncompressedLength":@(length), @"compressedLength":@(value(chunkField.bytes, 5))}];
            }
            auto hash = blob(entry.bytes, 5);
            [files addObject:@{@"path":path, @"size":@(size), @"flags":@(flags), @"chunks":chunks,
                @"sha1":[NSData dataWithBytes:hash.data() length:hash.size()]}];
        }
        return files;
    } catch (const std::exception &error) { logToFile(@"Manifest rejected: %s", error.what()); return @[]; }
}

static NSData *SvenFileHash(NSString *path) {
    FILE *file = fopen(path.fileSystemRepresentation, "rb"); if (!file) return nil;
    CC_SHA1_CTX context; CC_SHA1_Init(&context); uint8_t block[65536]; size_t size;
    while ((size = fread(block, 1, sizeof(block), file))) CC_SHA1_Update(&context, block, (CC_LONG)size);
    BOOL failed = ferror(file); fclose(file); if (failed) return nil;
    uint8_t hash[CC_SHA1_DIGEST_LENGTH]; CC_SHA1_Final(hash, &context);
    return [NSData dataWithBytes:hash length:sizeof(hash)];
}

#pragma mark - Chunk download & file assembly

static NSData *downloadChunkAndDecrypt(int depotId, NSDictionary *chunk, NSData *depotKey, NSArray *hosts, BOOL (^cancelled)(void)) {
    if (!hosts.count || cancelled()) return nil;
    NSData *sha1 = chunk[@"sha1"];
    const uint8_t *sp = (const uint8_t *)sha1.bytes;
    NSMutableString *hex = [NSMutableString string];
    for (NSUInteger i = 0; i < sha1.length; i++) [hex appendFormat:@"%02x", sp[i]];
    int hc = (int)(hosts.count % INT_MAX);
    int retryDelay = 500;
    int firstHost = workingHostIndex(depotId, hosts);
    for (int attempt = 0; attempt < MIN(hc * 2, 8); attempt++) {
        if (cancelled()) return nil;
        int hi = firstHost + attempt;
        NSString *host = hosts[hi % hc];
        NSMutableURLRequest *req = [NSMutableURLRequest requestWithURL:[NSURL URLWithString:[NSString stringWithFormat:@"https://%@/depot/%d/chunk/%@", host, depotId, hex]]];
        [req setValue:@"Valve/Steam HTTP Client 1.0" forHTTPHeaderField:@"User-Agent"]; req.timeoutInterval = 10;
        dispatch_semaphore_t sem = dispatch_semaphore_create(0); __block NSData *res = nil;
        __block NSString *failure = @"Invalid encrypted or compressed chunk";
        NSURLSessionDataTask *task = [NSURLSession.sharedSession dataTaskWithRequest:req completionHandler:^(NSData *d, NSURLResponse *r, NSError *e) {
            NSHTTPURLResponse *http = (NSHTTPURLResponse *)r;
            if (e) failure = e.localizedDescription;
            else if (http.statusCode != 200) failure = [NSString stringWithFormat:@"HTTP %ld", (long)http.statusCode];
            if (http.statusCode == 200 && d.length >= 16) {
                NSData *dec = decryptChunk((const uint8_t *)depotKey.bytes, depotKey.length, (const uint8_t *)d.bytes, d.length);
                if (dec) {
                    const uint8_t *db = (const uint8_t *)dec.bytes; size_t dl = dec.length;
                    if (dl >= 4 && db[0]=='P' && db[1]=='K' && db[2]==0x03 && db[3]==0x04) {
                        res = unzipFirstEntry(dec);
                    } else if (dl >= 17 && db[0]=='V' && db[1]=='Z' && db[2]=='a') {
                        uint8_t *decomp = nil; size_t dsz = 0;
                        if (vzip_decompress(db, dl, &decomp, &dsz) == 0)
                            res = [NSData dataWithBytesNoCopy:decomp length:dsz freeWhenDone:YES];
                    } else {
                        res = dec;
                    }
                    if (res) {
                        int adler = adler32_steam((const uint8_t *)res.bytes, res.length);
                        if (adler != [chunk[@"checksum"] intValue]) { res = nil; failure = @"Chunk checksum mismatch"; }
                    }
                }
            }
            dispatch_semaphore_signal(sem);
        }];
        [task resume];
        uint64_t deadline = svensteam::milliseconds() + 30000;
        BOOL timedOut = NO;
        while (dispatch_semaphore_wait(sem, dispatch_time(DISPATCH_TIME_NOW, 200 * NSEC_PER_MSEC))) {
            if (cancelled()) { [task cancel]; return nil; }
            if (svensteam::milliseconds() >= deadline) { [task cancel]; timedOut = YES; break; }
        }
        if (!timedOut && res) { setWorkingHostIndex(depotId, hi % hc); return res; }
        logToFile(@"[chunk] depot=%d hash=%@ host=%@ attempt=%d failed: %@", depotId, hex, host, attempt + 1, timedOut ? @"Request timed out" : failure);
        for (int waited = 0; waited < retryDelay && !cancelled(); waited += 100) usleep(100000);
        retryDelay = MIN(retryDelay * 1.5, 5000);
    }
    return nil;
}

static BOOL assembleFile(int depotId, NSDictionary *file, NSString *outPath, NSData *depotKey, NSArray *hosts, BOOL (^cancelled)(void)) {
    if (cancelled()) return NO;
    NSFileManager *manager = NSFileManager.defaultManager;
    if ([file[@"flags"] unsignedIntValue] & 64) return [manager createDirectoryAtPath:outPath withIntermediateDirectories:YES attributes:nil error:nil];
    NSData *hash = file[@"sha1"];
    if (hash.length == 20 && [SvenFileHash(outPath) isEqualToData:hash]) return YES;
    [manager createDirectoryAtPath:outPath.stringByDeletingLastPathComponent withIntermediateDirectories:YES attributes:nil error:nil];
    NSString *temporary = [outPath stringByAppendingString:@".tmp"];
    int descriptor = open(temporary.fileSystemRepresentation, O_WRONLY | O_CREAT | O_TRUNC, 0600);
    if (descriptor < 0) { logToFile(@"[file] Cannot create %@: %s", outPath, strerror(errno)); return NO; }
    uint64_t fileSize = [file[@"size"] unsignedLongLongValue];
    if (ftruncate(descriptor, (off_t)fileSize)) { logToFile(@"[file] Cannot allocate %@ (%llu bytes): %s", outPath, (unsigned long long)fileSize, strerror(errno)); close(descriptor); return NO; }
    auto failed = std::make_shared<std::atomic<bool>>(false);
    dispatch_semaphore_t workers = dispatch_semaphore_create(4); dispatch_group_t group = dispatch_group_create();
    for (NSDictionary *chunk in file[@"chunks"]) {
        if (cancelled() || *failed) { *failed = true; break; }
        dispatch_semaphore_wait(workers, DISPATCH_TIME_FOREVER); dispatch_group_enter(group);
        dispatch_async(dispatch_get_global_queue(QOS_CLASS_UTILITY, 0), ^{
            @autoreleasepool {
                if (cancelled() || *failed) *failed = true;
                else {
                    NSData *data = downloadChunkAndDecrypt(depotId, chunk, depotKey, hosts, cancelled);
                    uint64_t offset = [chunk[@"offset"] unsignedLongLongValue];
                    if (!data || data.length != [chunk[@"uncompressedLength"] unsignedLongLongValue] || offset > fileSize || data.length > fileSize - offset) *failed = true;
                    else {
                        size_t written = 0;
                        while (written < data.length && !cancelled()) {
                            ssize_t count = pwrite(descriptor, (const uint8_t *)data.bytes + written, data.length - written, (off_t)(offset + written));
                            if (count < 0 && errno == EINTR) continue;
                            if (count <= 0) { *failed = true; break; } written += size_t(count);
                        }
                        if (cancelled()) *failed = true;
                    }
                }
                dispatch_semaphore_signal(workers); dispatch_group_leave(group);
            }
        });
    }
    dispatch_group_wait(group, DISPATCH_TIME_FOREVER); close(descriptor);
    if (!*failed && hash.length == 20 && ![SvenFileHash(temporary) isEqualToData:hash]) {
        logToFile(@"[file] SHA-1 mismatch: %@", outPath); *failed = true;
    }
    if (!*failed && !cancelled()) {
        if (rename(temporary.fileSystemRepresentation, outPath.fileSystemRepresentation) == 0) return YES;
        logToFile(@"[file] Cannot install %@: %s", outPath, strerror(errno));
    }
    [manager removeItemAtPath:temporary error:nil]; return NO;
}

static BOOL assembleFileWithRetry(int depotId, NSDictionary *file, NSString *outPath, NSData *depotKey, NSArray *hosts, BOOL (^cancelled)(void)) {
    for (int attempt = 1; attempt <= 3 && !cancelled(); attempt++) {
        if (assembleFile(depotId, file, outPath, depotKey, hosts, cancelled)) return YES;
        if (cancelled()) return NO;
        logToFile(@"[file] Attempt %d/3 failed: %@", attempt, outPath);
        if (attempt < 3) for (int waited = 0; waited < attempt * 10 && !cancelled(); waited++) usleep(100000);
    }
    return NO;
}

#pragma mark - GameDataDownloader

@interface GameDataDownloader ()
@property (atomic, readwrite) BOOL installing;
@property (atomic) BOOL cancelled;
@property (atomic, strong) SteamCMClient *activeClient;
@end

@implementation GameDataDownloader {
    NSString *_docsDir;
}

- (instancetype)initWithDocumentsDir:(NSString *)docsDir {
    if (self = [super init]) { _docsDir = [docsDir copy]; initLogPath(_docsDir); }
    [[UNUserNotificationCenter currentNotificationCenter] requestAuthorizationWithOptions:(UNAuthorizationOptionAlert|UNAuthorizationOptionSound) completionHandler:^(BOOL granted, NSError * _Nullable e) {
        if (e) logToFile(@"[notif] auth error: %@", e.localizedDescription);
        else logToFile(@"[notif] auth granted=%d", granted);
    }];
    return self;
}

- (void)cancel { self.cancelled = YES; [self.activeClient disconnect]; }

- (BOOL)hasGameData:(NSString *)gameDir {
    NSString *path = [_docsDir stringByAppendingPathComponent:gameDir];
    NSFileManager *fm = [NSFileManager defaultManager];
    BOOL isDir = NO;
    return [fm fileExistsAtPath:path isDirectory:&isDir] && isDir;
}

- (void)downloadGame:(NSString *)gameDir onProgress:(void(^)(NSString*,float))onProgress completion:(void(^)(NSError*))completion {
    @synchronized (self) {
        if (self.installing) {
            completion([NSError errorWithDomain:@"SvenClient" code:1 userInfo:@{NSLocalizedDescriptionKey:@"A game installation is already running"}]);
            return;
        }
        self.installing = YES; self.cancelled = NO;
    }
    void (^finish)(NSError *) = ^(NSError *error) {
        [self.activeClient disconnect]; self.activeClient = nil;
        dispatch_async(dispatch_get_global_queue(QOS_CLASS_UTILITY, 0), ^{
            cleanupTmpFiles([_docsDir stringByAppendingPathComponent:gameDir]);
            dispatch_async(dispatch_get_main_queue(), ^{ self.installing = NO; completion(error); });
        });
    };

    __block UIBackgroundTaskIdentifier bgTask = UIBackgroundTaskInvalid;
    bgTask = [[UIApplication sharedApplication] beginBackgroundTaskWithName:@"Steam Download" expirationHandler:^{
        [[UIApplication sharedApplication] endBackgroundTask:bgTask];
        bgTask = UIBackgroundTaskInvalid;
        [self cancel];
    }];
    dispatch_async(dispatch_get_global_queue(QOS_CLASS_UTILITY, 0), ^{
        @autoreleasepool { try {
        NSDictionary *info = GAMES()[gameDir];
        if (!info) {
            dispatch_async(dispatch_get_main_queue(), ^{
                finish([NSError errorWithDomain:@"GameDataDownloader" code:-1 userInfo:@{NSLocalizedDescriptionKey:[NSString stringWithFormat:@"Unknown game: %@",gameDir]}]);
                if (bgTask != UIBackgroundTaskInvalid) { [[UIApplication sharedApplication] endBackgroundTask:bgTask]; bgTask = UIBackgroundTaskInvalid; }
            }); return;
        }
        int appId = [info[@"appId"] intValue];
        NSArray *depotIds = info[@"depotIds"];
        NSString *displayName = info[@"displayName"];
        NSString *targetDir = [_docsDir stringByAppendingPathComponent:gameDir];
        cleanupTmpFiles(targetDir);

        SteamCMClient *client = [[SteamCMClient alloc] initWithOnStatus:^(NSString *m) { if (onProgress) onProgress(m, 0); }];
        self.activeClient = client;
        if (self.cancelled) { [client disconnect]; throw std::runtime_error("Installation cancelled"); }

        // Anonymous-logon recovery (mirrors SteamService tokenLogin):
        // one CM answering a transient rejection (20 ServiceUnavailable,
        // 48 TryAnotherCM, dropped connection...) must not fail the whole
        // download. Retire that endpoint (excluded + failure-marked for
        // later runs), flip the transport preference (WSS <-> TCP, WSS
        // first), and retry on a fresh client with backoff. Anonymous
        // logon carries no credentials, so rotating endpoints cannot lock
        // anything; rate-limit (84) is the one code where more CMs cannot
        // help, so stop there.
        NSError *err = nil;
        BOOL loggedIn = NO;
        {
            NSMutableSet<NSString *> *excluded = [NSMutableSet set];
            BOOL preferWebSocket = YES;
            const uint64_t loginDeadline = svensteam::milliseconds() + 120000;
            for (unsigned attempt = 0; attempt < 4 && !loggedIn; ++attempt) {
                if (self.cancelled) { [client disconnect]; throw std::runtime_error("Installation cancelled"); }
                client->_excludedEndpoints = excluded;
                client->_preferWebSocket = preferWebSocket;
                if (onProgress) onProgress(@"Connecting to Steam...", 0);
                logToFile(@"Connecting to Steam CM (attempt %u)...", attempt + 1);
                if (![client connectWithError:&err]) {
                    logToFile(@"Connect failed (attempt %u): %@", attempt + 1, err.localizedDescription ?: @"unknown error");
                    preferWebSocket = !preferWebSocket;
                    if (attempt == 3 || svensteam::milliseconds() >= loginDeadline) break;
                    if (attempt == 2) CMInvalidateDirectoryCaches();
                    [NSThread sleepForTimeInterval:0.5 * (attempt + 1)];
                    client = [[SteamCMClient alloc] initWithOnStatus:^(NSString *m) { if (onProgress) onProgress(m, 0); }];
                    self.activeClient = client;
                    continue;
                }
                NSString *endpoint = [NSString stringWithFormat:@"%@:%d", client->_cmHost, client->_cmPort];
                [excluded addObject:endpoint];
                if (onProgress) onProgress(@"Logging in anonymously...", 0);
                logToFile(@"Logging in anonymously for game %@ (appId=%d) via %@ (attempt %u)", gameDir, appId, endpoint, attempt + 1);
                loggedIn = [client anonymousLoginWithError:&err];
                if (loggedIn) {
                    NSUserDefaults *defaults = NSUserDefaults.standardUserDefaults;
                    [defaults removeObjectForKey:CMFailureKey(client->_cmHost, client->_cmPort)];
                    [defaults setObject:endpoint forKey:(client->_webSocket ? @"steam_cm_authenticated_wss_endpoint" : @"steam_cm_authenticated_endpoint")];
                    break;
                }
                int result = client->_lastLogonResult;
                logToFile(@"Anonymous logon failed at %@ eresult=%d; trying another CM", endpoint, result);
                BOOL nextPreferWebSocket = client->_webSocket == nil;
                if (client->_cmHost.length)
                    [NSUserDefaults.standardUserDefaults setDouble:NSDate.date.timeIntervalSince1970 forKey:CMFailureKey(client->_cmHost, client->_cmPort)];
                [client disconnect];
                if (result == 84) break; // ER_RATE_LIMIT_EXCEEDED: same client IP on every CM
                if (attempt == 3 || svensteam::milliseconds() >= loginDeadline) break;
                if (attempt == 2) CMInvalidateDirectoryCaches();
                [NSThread sleepForTimeInterval:0.5 * (attempt + 1)];
                preferWebSocket = nextPreferWebSocket;
                client = [[SteamCMClient alloc] initWithOnStatus:^(NSString *m) { if (onProgress) onProgress(m, 0); }];
                self.activeClient = client;
            }
        }
        if (!loggedIn) {
            if (!err) err = [NSError errorWithDomain:@"SteamCM" code:-1 userInfo:@{NSLocalizedDescriptionKey:@"Steam login failed"}];
            logToFile(@"Login failed: %@", err.localizedDescription);
            [client disconnect];
            dispatch_async(dispatch_get_main_queue(), ^{ finish(err); if (bgTask != UIBackgroundTaskInvalid) { [[UIApplication sharedApplication] endBackgroundTask:bgTask]; bgTask = UIBackgroundTaskInvalid; } });
            return;
        }

        logToFile(@"[content] Anonymous depot access; skipping account-only free-license request");

        if (onProgress) onProgress(@"Getting CDN servers...", 0);
        logToFile(@"Requesting CDN server list...");
        NSArray *cdnHosts = [client requestCDNServerListWithError:&err];
        if (!cdnHosts.count) {
            if (!err) err = [NSError errorWithDomain:@"SvenClient" code:1 userInfo:@{NSLocalizedDescriptionKey:@"No Steam content server is reachable."}];
            logToFile(@"CDN servers failed: %@", err.localizedDescription);
            [client disconnect];
            dispatch_async(dispatch_get_main_queue(), ^{ finish(err); if (bgTask != UIBackgroundTaskInvalid) { [[UIApplication sharedApplication] endBackgroundTask:bgTask]; bgTask = UIBackgroundTaskInvalid; } });
            return;
        }
        logToFile(@"Got %lu CDN hosts", (unsigned long)cdnHosts.count);

        NSMutableArray *depotSetups = [NSMutableArray array];
        for (NSNumber *did in depotIds) {
            int depotId = [did intValue];
            NSNumber *mid = HARDCODED_MANIFEST_IDS()[did];
            if (!mid || [mid unsignedLongLongValue] == 0) { logToFile(@"[setup] No manifest ID for depot %d", depotId); continue; }
            logToFile(@"[setup] Getting depot key for depot %d...", depotId);
            NSData *dk = [client getDepotDecryptionKey:appId depotId:depotId error:&err];
            if (!dk) throw std::runtime_error(err.localizedDescription.UTF8String ?: "Could not obtain the depot key");
            logToFile(@"[setup] Got depot key: %lu bytes", (unsigned long)dk.length);
            logToFile(@"[setup] Requesting manifest request code for depot %d...", depotId);
            uint64_t rc = [client requestManifestRequestCode:depotId appId:appId manifestId:(int64_t)[mid unsignedLongLongValue] error:&err];
            if (rc == 0) throw std::runtime_error(err.localizedDescription.UTF8String ?: "Could not obtain the manifest request code");
            logToFile(@"[setup] Got manifest request code: %llu for depot %d", (unsigned long long)rc, depotId);
            [depotSetups addObject:@{@"depotId":@(depotId), @"depotKey":dk, @"requestCode":@((unsigned long long)rc)}];
        }
        [client disconnect];
        logToFile(@"[setup] depotSetups count: %lu", (unsigned long)depotSetups.count);

        if (depotSetups.count == 0) {
            dispatch_async(dispatch_get_main_queue(), ^{
                finish([NSError errorWithDomain:@"GameDataDownloader" code:-1 userInfo:@{NSLocalizedDescriptionKey:@"Could not set up any depots"}]);
                if (bgTask != UIBackgroundTaskInvalid) { [[UIApplication sharedApplication] endBackgroundTask:bgTask]; bgTask = UIBackgroundTaskInvalid; }
            }); return;
        }

        __block int64_t totalFiles = 0;
        NSMutableArray *allFiles = [NSMutableArray array];
        for (NSDictionary *ds in depotSetups) {
            int depotId = [ds[@"depotId"] intValue];
            int64_t mid = (int64_t)[HARDCODED_MANIFEST_IDS()[@(depotId)] unsignedLongLongValue];
            uint64_t rc = [ds[@"requestCode"] unsignedLongLongValue];
            if (onProgress) onProgress([NSString stringWithFormat:@"Downloading manifest for depot %d...", depotId], 0);
            logToFile(@"[manifest] Downloading manifest for depot %d manifestId=%lld rc=%llu", depotId, (long long)mid, (unsigned long long)rc);
            NSData *manifestBytes = downloadManifestFromCDN(depotId, mid, rc, cdnHosts, ^BOOL{ return self.cancelled; });
            if (!manifestBytes) throw std::runtime_error(self.cancelled ? "Installation cancelled" : "Could not download the Steam content manifest. Please try again.");
            logToFile(@"[manifest] Got manifest: %lu bytes", (unsigned long)manifestBytes.length);
            NSArray *files = parseManifestFiles(manifestBytes, ds[@"depotKey"]);
            logToFile(@"[manifest] parseManifestFiles returned %lu files", (unsigned long)files.count);
            for (NSDictionary *f in files) {
                NSString *path = [f[@"path"] stringByReplacingOccurrencesOfString:@"\\" withString:@"/"];
                BOOL isSvenContent = [path hasPrefix:@"svencoop/"] ||
                    [path hasPrefix:@"svencoop_event_spooky/"] || [path hasPrefix:@"svencoop_event_xmas/"] ||
                    [path hasPrefix:@"svencoop_event_anniv/"] || [path hasPrefix:@"svencoop_event_april/"];
                if (!isSvenContent || path.isAbsolutePath || [path.pathComponents containsObject:@".."] ||
                    svensteam::foreignGameBinary(path.UTF8String ?: "")) continue;
                NSMutableDictionary *normalized = [f mutableCopy]; normalized[@"path"] = path;
                [allFiles addObject:@{@"depotId":@(depotId), @"file":normalized, @"depotKey":ds[@"depotKey"]}];
            }
            totalFiles = allFiles.count;
        }

        if (allFiles.count == 0) {
            logToFile(@"[download] No files found in manifest(s)");
            dispatch_async(dispatch_get_main_queue(), ^{
                finish([NSError errorWithDomain:@"GameDataDownloader" code:-1 userInfo:@{NSLocalizedDescriptionKey:@"No files found"}]);
                if (bgTask != UIBackgroundTaskInvalid) { [[UIApplication sharedApplication] endBackgroundTask:bgTask]; bgTask = UIBackgroundTaskInvalid; }
            }); return;
        }

        [[NSFileManager defaultManager] createDirectoryAtPath:targetDir withIntermediateDirectories:YES attributes:nil error:nil];

        __block int64_t completed = 0;
        __block BOOL anyFailed = NO;
        NSMutableArray<NSString *> *failedFiles = [NSMutableArray array];
        dispatch_semaphore_t sem = dispatch_semaphore_create(3);
        dispatch_group_t grp = dispatch_group_create();

        for (NSDictionary *entry in allFiles) {
            if (self.cancelled) { anyFailed = YES; break; }
            dispatch_semaphore_wait(sem, DISPATCH_TIME_FOREVER);
            dispatch_group_enter(grp);
            dispatch_async(dispatch_get_global_queue(QOS_CLASS_UTILITY, 0), ^{
                int depotId = [entry[@"depotId"] intValue];
                NSDictionary *mf = entry[@"file"];
                NSData *depotKey = entry[@"depotKey"];
                NSString *relPath = mf[@"path"];
                NSString *contentRoot = targetDir;
                BOOL isEventContent = NO;
                for (NSString *eventDir in @[@"svencoop_event_spooky", @"svencoop_event_xmas", @"svencoop_event_anniv", @"svencoop_event_april"]) {
                    NSString *prefix = [eventDir stringByAppendingString:@"/"];
                    if ([relPath hasPrefix:prefix]) {
                        contentRoot = [_docsDir stringByAppendingPathComponent:eventDir];
                        relPath = [relPath substringFromIndex:prefix.length];
                        isEventContent = YES;
                        break;
                    }
                }
                if (!isEventContent && [relPath hasPrefix:[NSString stringWithFormat:@"%@/", gameDir]])
                    relPath = [relPath substringFromIndex:gameDir.length + 1];
                NSString *outPath = [contentRoot stringByAppendingPathComponent:relPath];
                BOOL success = assembleFileWithRetry(depotId, mf, outPath, depotKey, cdnHosts, ^BOOL{ return self.cancelled; });
                @synchronized (self) { if (!success) { anyFailed = YES; [failedFiles addObject:relPath]; } }
                @synchronized (self) { completed++;
                    if (onProgress) dispatch_async(dispatch_get_main_queue(), ^{
                        onProgress([NSString stringWithFormat:@"Downloading %@... (%lld/%lld)",displayName,completed,totalFiles], (float)completed/(float)totalFiles);
                    });
                }
                dispatch_semaphore_signal(sem); dispatch_group_leave(grp);
            });
        }
        dispatch_group_wait(grp, DISPATCH_TIME_FOREVER);

        if (!self.cancelled) purgeForeignBinaries(targetDir);
        if (!self.cancelled && failedFiles.count) logToFile(@"[download] %lu files failed; first: %@", (unsigned long)failedFiles.count, failedFiles.firstObject);

        dispatch_async(dispatch_get_main_queue(), ^{
            NSString *msg = self.cancelled ? @"Installation cancelled. Completed files are kept." : anyFailed ? [NSString stringWithFormat:@"%lu files could not be installed (first: %@). Tap Install game to retry; verified files will be kept.", (unsigned long)failedFiles.count, failedFiles.firstObject ?: @"unknown"] : [NSString stringWithFormat:@"%@ downloaded successfully",displayName];
            if (anyFailed || self.cancelled)
                finish([NSError errorWithDomain:@"GameDataDownloader" code:-1 userInfo:@{NSLocalizedDescriptionKey:msg}]);
            else
                finish(nil);
            // Local notification on completion
            logToFile(@"[notif] sending: %@", msg);
            UNUserNotificationCenter *center = [UNUserNotificationCenter currentNotificationCenter];
            [center getNotificationSettingsWithCompletionHandler:^(UNNotificationSettings *settings) {
                if (settings.authorizationStatus == UNAuthorizationStatusAuthorized || settings.authorizationStatus == UNAuthorizationStatusProvisional) {
                    UNMutableNotificationContent *nc = [[UNMutableNotificationContent alloc] init];
                    nc.title = @"SvenClient Download Complete";
                    nc.body = msg;
                    nc.sound = [UNNotificationSound defaultSound];
                    UNNotificationRequest *req = [UNNotificationRequest requestWithIdentifier:@"XashDownloadDone" content:nc trigger:nil];
                    [center addNotificationRequest:req withCompletionHandler:nil];
                } else {
                    logToFile(@"[notif] skipped: not authorized (status=%ld)", (long)settings.authorizationStatus);
                }
            }];
            if (bgTask != UIBackgroundTaskInvalid) { [[UIApplication sharedApplication] endBackgroundTask:bgTask]; bgTask = UIBackgroundTaskInvalid; logToFile(@"[bg] ended background task"); }
        });
        } catch (const std::exception &failure) {
            NSString *message = [NSString stringWithUTF8String:failure.what()] ?: @"Installation failed";
            dispatch_async(dispatch_get_main_queue(), ^{
                finish([NSError errorWithDomain:@"SvenClient" code:1 userInfo:@{NSLocalizedDescriptionKey:message}]);
                if (bgTask != UIBackgroundTaskInvalid) { [[UIApplication sharedApplication] endBackgroundTask:bgTask]; bgTask = UIBackgroundTaskInvalid; }
            });
        } }
    });
}

@end
