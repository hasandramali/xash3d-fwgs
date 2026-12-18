#import <Foundation/Foundation.h>
#include <chrono>
#include <cstdint>
#include <stdexcept>

namespace svensteam {
static uint64_t milliseconds() {
    return uint64_t(std::chrono::duration_cast<std::chrono::milliseconds>(
        std::chrono::steady_clock::now().time_since_epoch()).count());
}
}
#include "../../../ios/Xash3D-iOS/model/SteamCMWebSocket.inc"

@interface ControlledCMTask : NSObject
@property (copy) void (^pending)(NSURLSessionWebSocketMessage *, NSError *);
@property (strong) NSData *sent;
@property BOOL cancelled;
- (void)deliver:(NSData *)data;
@end
@implementation ControlledCMTask
- (void)receiveMessageWithCompletionHandler:(void (^)(NSURLSessionWebSocketMessage *, NSError *))handler {
    self.pending = handler;
}
- (void)sendMessage:(NSURLSessionWebSocketMessage *)message completionHandler:(void (^)(NSError *))handler {
    self.sent = message.data; handler(nil);
}
- (void)cancelWithCloseCode:(NSURLSessionWebSocketCloseCode)code reason:(NSData *)reason {
    self.cancelled = YES;
}
- (void)deliver:(NSData *)data {
    void (^handler)(NSURLSessionWebSocketMessage *, NSError *) = self.pending;
    self.pending = nil;
    if (handler) handler([[NSURLSessionWebSocketMessage alloc] initWithData:data], nil);
}
@end

static void require(bool condition) {
    if (!condition) throw std::runtime_error("iOS Steam WebSocket assertion failed");
}
static SvenCMWebSocket *opened(ControlledCMTask *task) {
    SvenCMWebSocket *transport = [[SvenCMWebSocket alloc] init];
    [transport setValue:task forKey:@"_task"];
    [transport URLSession:nil webSocketTask:(NSURLSessionWebSocketTask *)task didOpenWithProtocol:nil];
    return transport;
}
int main() {
    @autoreleasepool {
        ControlledCMTask *task = [[ControlledCMTask alloc] init];
        SvenCMWebSocket *transport = opened(task);
        const uint8_t bytes[] = {0x87, 0x15, 0x00, 0x80, 0, 0, 0, 0};
        NSData *pdu = [NSData dataWithBytes:bytes length:sizeof(bytes)];
        require([transport sendData:pdu error:nil] && [task.sent isEqualToData:pdu]);
        [task deliver:NSData.data];
        [task deliver:pdu];
        require([[transport receiveUntil:svensteam::milliseconds() + 100 error:nil] isEqualToData:pdu]);
        [transport close];
        require(task.cancelled && ![transport receiveUntil:UINT64_MAX error:nil]);
        for (unsigned mode = 0; mode < 3; ++mode) {
            ControlledCMTask *socket = [[ControlledCMTask alloc] init];
            SvenCMWebSocket *client = opened(socket);
            NSData *chunk = [NSMutableData dataWithLength:mode == 0 ? 1000001 : mode == 1 ? 1 : 1000000];
            unsigned count = mode == 0 ? 1 : mode == 1 ? 65 : 5;
            for (unsigned index = 0; index < count; ++index) [socket deliver:chunk];
            require(socket.cancelled && ![client receiveUntil:UINT64_MAX error:nil]);
        }
        ControlledCMTask *waitingTask = [[ControlledCMTask alloc] init];
        SvenCMWebSocket *waiting = opened(waitingTask);
        dispatch_group_t readers = dispatch_group_create();
        dispatch_group_async(readers, dispatch_get_global_queue(QOS_CLASS_DEFAULT, 0), ^{
            require(![waiting receiveUntil:UINT64_MAX error:nil]);
        });
        [waiting close];
        require(dispatch_group_wait(readers, dispatch_time(DISPATCH_TIME_NOW, NSEC_PER_SEC)) == 0);
        [waiting URLSession:nil webSocketTask:(NSURLSessionWebSocketTask *)waitingTask didOpenWithProtocol:nil];
        require(waitingTask.cancelled);
    }
    return 0;
}
