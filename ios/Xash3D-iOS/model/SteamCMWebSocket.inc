@interface SvenCMWebSocket : NSObject <NSURLSessionWebSocketDelegate> {
    NSCondition *_condition;
    NSURLSession *_session;
    NSURLSessionWebSocketTask *_task;
    NSMutableArray<NSData *> *_messages;
    NSUInteger _pendingBytes;
    NSError *_failure;
    BOOL _opened;
}
- (BOOL)openHost:(NSString *)host port:(NSInteger)port error:(NSError **)error;
- (NSData *)receiveUntil:(uint64_t)deadline error:(NSError **)error;
- (BOOL)sendData:(NSData *)data error:(NSError **)error;
- (void)close;
@end

@implementation SvenCMWebSocket
- (instancetype)init {
    if ((self = [super init])) {
        _condition = [[NSCondition alloc] init];
        _messages = [NSMutableArray array];
    }
    return self;
}
- (void)fail:(NSError *)error {
    [_condition lock];
    if (_failure) { [_condition unlock]; return; }
    _failure = error;
    [_messages removeAllObjects]; _pendingBytes = 0;
    [_condition broadcast];
    NSURLSession *session = _session;
    NSURLSessionWebSocketTask *task = _task;
    _session = nil; _task = nil;
    [_condition unlock];
    [task cancelWithCloseCode:NSURLSessionWebSocketCloseCodeGoingAway reason:nil];
    [session invalidateAndCancel];
}
- (void)close {
    [self fail:[NSError errorWithDomain:@"SteamCM" code:-1 userInfo:@{NSLocalizedDescriptionKey:@"Steam WebSocket disconnected"}]];
}
- (BOOL)openHost:(NSString *)host port:(NSInteger)port error:(NSError **)error {
    if (!host.length || port < 1 || port > 65535) {
        [self close];
        if (error) *error = _failure;
        return NO;
    }
    NSURLComponents *url = [[NSURLComponents alloc] init];
    url.scheme = @"wss"; url.host = host; url.port = @(port); url.path = @"/cmsocket/";
    if (!url.URL) {
        [self close];
        if (error) *error = _failure;
        return NO;
    }
    NSURLSessionConfiguration *configuration = NSURLSessionConfiguration.ephemeralSessionConfiguration;
    configuration.timeoutIntervalForRequest = 60;
    NSOperationQueue *callbacks = [[NSOperationQueue alloc] init];
    callbacks.maxConcurrentOperationCount = 1;
    [_condition lock];
    if (_failure) { if (error) *error = _failure; [_condition unlock]; return NO; }
    _session = [NSURLSession sessionWithConfiguration:configuration delegate:self delegateQueue:callbacks];
    _task = [_session webSocketTaskWithURL:url.URL];
    _task.maximumMessageSize = 1000000;
    [_task resume];
    NSDate *timeout = [NSDate dateWithTimeIntervalSinceNow:8];
    while (!_opened && !_failure && [_condition waitUntilDate:timeout]) {}
    BOOL success = _opened && !_failure;
    NSError *failure = _failure;
    [_condition unlock];
    if (!success) {
        failure = failure ?: [NSError errorWithDomain:@"SteamCM" code:-1 userInfo:@{NSLocalizedDescriptionKey:@"Steam WebSocket handshake timed out"}];
        [self fail:failure];
        if (error) *error = failure;
    }
    return success;
}
- (void)receiveNext {
    [_condition lock];
    NSURLSessionWebSocketTask *task = _failure ? nil : _task;
    [_condition unlock];
    if (!task) return;
    __weak SvenCMWebSocket *weakSelf = self;
    [task receiveMessageWithCompletionHandler:^(NSURLSessionWebSocketMessage *message, NSError *error) {
        SvenCMWebSocket *client = weakSelf;
        if (!client) return;
        if (error) { [client fail:error]; return; }
        if (!message || message.type != NSURLSessionWebSocketMessageTypeData) {
            [client fail:[NSError errorWithDomain:@"SteamCM" code:-1 userInfo:@{NSLocalizedDescriptionKey:@"Unexpected Steam WebSocket message"}]];
            return;
        }
        NSData *data = message.data;
        if (!data.length) { [client receiveNext]; return; }
        [client->_condition lock];
        if (client->_failure) { [client->_condition unlock]; return; }
        BOOL overflow = data.length > 1000000 || client->_messages.count >= 64 || data.length > 4000000 - client->_pendingBytes;
        if (!overflow && data.length) {
            [client->_messages addObject:data]; client->_pendingBytes += data.length;
            [client->_condition broadcast];
        }
        [client->_condition unlock];
        if (overflow) {
            [client fail:[NSError errorWithDomain:@"SteamCM" code:-1 userInfo:@{NSLocalizedDescriptionKey:@"Steam WebSocket receive queue limit exceeded"}]];
        } else [client receiveNext];
    }];
}
- (NSData *)receiveUntil:(uint64_t)deadline error:(NSError **)error {
    [_condition lock];
    while (!_messages.count && !_failure) {
        uint64_t now = svensteam::milliseconds();
        if (now >= deadline) break;
        if (deadline == UINT64_MAX) [_condition wait];
        else if (![_condition waitUntilDate:[NSDate dateWithTimeIntervalSinceNow:double(deadline - now) / 1000.0]]) break;
    }
    NSData *data = nil;
    if (!_failure && _messages.count) {
        data = _messages.firstObject; [_messages removeObjectAtIndex:0]; _pendingBytes -= data.length;
    }
    if (!data && error) *error = _failure ?: [NSError errorWithDomain:@"SteamCM" code:-1 userInfo:@{NSLocalizedDescriptionKey:@"Steam WebSocket receive timed out"}];
    [_condition unlock];
    return data;
}
- (BOOL)sendData:(NSData *)data error:(NSError **)error {
    [_condition lock];
    NSURLSessionWebSocketTask *task = _opened && !_failure ? _task : nil;
    [_condition unlock];
    if (!task || data.length > 1000000) {
        if (error) *error = [NSError errorWithDomain:@"SteamCM" code:-1 userInfo:@{NSLocalizedDescriptionKey:@"Steam WebSocket send unavailable"}];
        return NO;
    }
    dispatch_semaphore_t completed = dispatch_semaphore_create(0);
    __block NSError *sendError = nil;
    [task sendMessage:[[NSURLSessionWebSocketMessage alloc] initWithData:data] completionHandler:^(NSError *failure) {
        sendError = failure; dispatch_semaphore_signal(completed);
    }];
    if (dispatch_semaphore_wait(completed, dispatch_time(DISPATCH_TIME_NOW, 8 * NSEC_PER_SEC))) {
        NSError *timeout = [NSError errorWithDomain:@"SteamCM" code:-1 userInfo:@{NSLocalizedDescriptionKey:@"Steam WebSocket send timed out"}];
        [self fail:timeout]; if (error) *error = timeout; return NO;
    }
    if (sendError) { [self fail:sendError]; if (error) *error = sendError; return NO; }
    return YES;
}
- (void)URLSession:(NSURLSession *)session webSocketTask:(NSURLSessionWebSocketTask *)task didOpenWithProtocol:(NSString *)protocol {
    [_condition lock];
    BOOL active = !_failure && task == _task;
    if (active) { _opened = YES; [_condition broadcast]; }
    [_condition unlock];
    if (active) [self receiveNext];
}
- (void)URLSession:(NSURLSession *)session webSocketTask:(NSURLSessionWebSocketTask *)task didCloseWithCode:(NSURLSessionWebSocketCloseCode)code reason:(NSData *)reason {
    [self close];
}
- (void)URLSession:(NSURLSession *)session task:(NSURLSessionTask *)task didCompleteWithError:(NSError *)error {
    if (error) [self fail:error]; else [self close];
}
- (void)URLSession:(NSURLSession *)session task:(NSURLSessionTask *)task willPerformHTTPRedirection:(NSHTTPURLResponse *)response newRequest:(NSURLRequest *)request completionHandler:(void (^)(NSURLRequest *))completionHandler {
    completionHandler(nil);
    [self fail:[NSError errorWithDomain:@"SteamCM" code:-1 userInfo:@{NSLocalizedDescriptionKey:@"Steam WebSocket redirect rejected"}]];
}
@end
