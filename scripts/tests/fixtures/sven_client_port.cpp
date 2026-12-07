#include <cassert>
#include <cstring>
#include <vector>
#include <sys/socket.h>
#include <netinet/in.h>
#include <arpa/inet.h>
#include <unistd.h>
using qboolean=int;
enum {NS_CLIENT=0,NS_SERVER=1,INVALID_SOCKET=-1,PORT_ANY=-1,PORT_SERVER=27015,FCVAR_CHANGED=1};
struct {int value=0,flags=0;} net_hostport,net_clientport;
struct {const char *string="localhost";} net_ipname;
int clientNat=0,serverNat=0;
std::vector<int> ports;
#define FBitSet(value,bits) ((value)&(bits))
#define ClearBits(value,bits) ((value)&=~(bits))
#define closesocket close
bool NET_IsSocketValid(int descriptor){return descriptor>=0;}
bool Host_IsDedicated(){return false;}
int Cvar_VariableInteger(const char *name){
    if(!strcmp(name,"cl_nat"))return clientNat;
    assert(!strcmp(name,"sv_nat"));return serverNat;
}
int NET_IPSocket(const char*,int port,int family){
    assert(family==AF_INET);ports.push_back(port);
    int descriptor=socket(AF_INET,SOCK_DGRAM,0);
    assert(descriptor>=0);
    sockaddr_in address={};address.sin_family=AF_INET;
    address.sin_addr.s_addr=htonl(INADDR_LOOPBACK);
    address.sin_port=htons(port==PORT_ANY?0:port);
    if(bind(descriptor,(sockaddr*)&address,sizeof(address))){
        close(descriptor);return INVALID_SOCKET;
    }
    return descriptor;
}
int BoundPort(int descriptor){
    sockaddr_in address={};socklen_t length=sizeof(address);
    assert(!getsockname(descriptor,(sockaddr*)&address,&length));return ntohs(address.sin_port);
}
ACTUAL_OPEN
int main(){
    const int observer=NET_IPSocket("localhost",PORT_ANY,AF_INET);
    timeval timeout={2,0};
    assert(!setsockopt(observer,SOL_SOCKET,SO_RCVTIMEO,&timeout,sizeof(timeout)));
    sockaddr_in destination={};destination.sin_family=AF_INET;
    destination.sin_addr.s_addr=htonl(INADDR_LOOPBACK);
    destination.sin_port=htons(BoundPort(observer));
    int sockets[2]={INVALID_SOCKET,observer};
    int lease=NET_IPSocket("localhost",PORT_ANY,AF_INET);
    const int stable=BoundPort(lease);close(lease);net_clientport.value=stable;
    for(int restart=0;restart<3;restart++){
        ports.clear();NET_OpenIP(false,sockets,"localhost",0,0,AF_INET);
        assert(sockets[NS_CLIENT]>=0&&BoundPort(sockets[NS_CLIENT])==stable);
        assert(ports==std::vector<int>{stable});
        char payload='a',received=0;
        assert(sendto(sockets[NS_CLIENT],&payload,1,0,(sockaddr*)&destination,sizeof(destination))==1);
        sockaddr_in remote={};socklen_t length=sizeof(remote);
        assert(recvfrom(observer,&received,1,0,(sockaddr*)&remote,&length)==1&&received==payload);
        assert(ntohs(remote.sin_port)==stable&&remote.sin_addr.s_addr==htonl(INADDR_LOOPBACK));
        close(sockets[NS_CLIENT]);sockets[NS_CLIENT]=INVALID_SOCKET;
    }
    int blocker=NET_IPSocket("localhost",stable,AF_INET);assert(blocker>=0);
    ports.clear();NET_OpenIP(false,sockets,"localhost",0,0,AF_INET);
    assert((ports==std::vector<int>{stable,PORT_ANY}));
    assert(sockets[NS_CLIENT]>=0&&BoundPort(sockets[NS_CLIENT])!=stable);
    close(blocker);close(sockets[NS_CLIENT]);sockets[NS_CLIENT]=INVALID_SOCKET;
    clientNat=1;ports.clear();NET_OpenIP(false,sockets,"localhost",0,0,AF_INET);
    assert(ports==std::vector<int>{PORT_ANY});
    close(sockets[NS_CLIENT]);sockets[NS_CLIENT]=INVALID_SOCKET;
    ports.clear();NET_OpenIP(false,sockets,"localhost",0,stable,AF_INET);
    assert(ports==std::vector<int>{stable}&&BoundPort(sockets[NS_CLIENT])==stable);
    close(sockets[NS_CLIENT]);sockets[NS_CLIENT]=INVALID_SOCKET;
    clientNat=0;net_clientport.value=0;ports.clear();
    NET_OpenIP(false,sockets,"localhost",0,0,AF_INET);
    assert(ports==std::vector<int>{PORT_ANY});
    close(sockets[NS_CLIENT]);close(observer);
}
