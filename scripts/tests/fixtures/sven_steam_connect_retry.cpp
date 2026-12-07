#include <cassert>
#include <cstdarg>
#include <cstdio>
#include <cstdint>
#include <cinttypes>
#include <cstring>
#include <vector>
#include <string>
using byte=unsigned char;
using qboolean=int;
constexpr int ca_disconnected=0,ca_connecting=1,ca_connected=2;
constexpr int PROTO_CURRENT=0,PROTO_GOLDSRC=1,NS_CLIENT=0,MAX_QPATH=64,MAX_INFO_STRING=256;
constexpr int NET_HEADER_OUTOFBANDPACKET=-1,PROTOCOL_GOLDSRC_VERSION=48;
#define C2S_CONNECT "connect"
#define S_ERROR ""
#define S_WARN ""
#define Q_snprintf snprintf
#define Q_strcmp strcmp
struct netadr_t {int host=0,port=0;};
struct {
    int state=ca_connecting,net_protocol=PROTO_GOLDSRC;
    uint64_t server_steamid=123456;
    qboolean vac2_secure=1;
    qboolean broker_wait=0;
    char userinfo[256]="\\name\\player";
} cls;
struct GameInfo {char gamefolder[64]="svencoop";} gameinfo,*GI=&gameinfo;
struct {float value=0;} cl_goldsrc_debug;
struct sizebuf_t {
    byte *data=nullptr;size_t capacity=0,bits=0;bool overflow=false;
};
double clockValue=100;
int selectedApp=0,sends=0,keyGenerations=0;
netadr_t lastAddress;
std::vector<byte> lastPacket;
double Platform_DoubleTime(){return clockValue;}
bool NET_CompareAdr(netadr_t left,netadr_t right){return left.host==right.host&&left.port==right.port;}
const char *NET_AdrToString(netadr_t){return "server";}
int Cvar_VariableInteger(const char *name){assert(!strcmp(name,"cl_steam_appid"));return selectedApp;}
void NET_SendPacket(int socket,size_t length,const void *data,netadr_t address){
    assert(socket==NS_CLIENT);sends++;lastAddress=address;
    lastPacket.assign((const byte*)data,(const byte*)data+length);
}
void Q_strncpy(char *destination,const char *source,size_t capacity){
    snprintf(destination,capacity,"%s",source);
}
void Con_Printf(const char*,...){}
void Con_DPrintf(const char*,...){}
void CL_DumpHex(const char*,const void*,size_t){}
void Info_SetValueForKey(char *info,const char *key,const char *value,size_t capacity){
    std::string result=std::string(info)+"\\"+key+"\\"+value;
    assert(result.size()<capacity);strcpy(info,result.c_str());
}
void Info_SetValueForKeyf(char *info,const char *key,size_t capacity,const char *format,...){
    char buffer[64];va_list arguments;va_start(arguments,format);
    vsnprintf(buffer,sizeof(buffer),format,arguments);va_end(arguments);
    Info_SetValueForKey(info,key,buffer,capacity);
}
void CL_GetCDKey(char *info,size_t capacity){
    char key[64];snprintf(key,sizeof(key),"key-%d",++keyGenerations);
    Info_SetValueForKey(info,"cdkey",key,capacity);
}
void MSG_Init(sizebuf_t *message,const char*,byte *data,size_t capacity){
    message->data=data;message->capacity=capacity;message->bits=0;message->overflow=false;
}
void MSG_WriteBytes(sizebuf_t *message,const void *data,size_t length){
    if(message->bits/8+length>message->capacity){message->overflow=true;return;}
    memcpy(message->data+message->bits/8,data,length);message->bits+=length*8;
}
void MSG_WriteLong(sizebuf_t *message,int value){
    byte bytes[4];for(int index=0;index<4;index++)bytes[index]=(uint32_t)value>>(index*8);
    MSG_WriteBytes(message,bytes,4);
}
void MSG_WriteStringf(sizebuf_t *message,const char *format,...){
    char buffer[1024];va_list arguments;va_start(arguments,format);
    vsnprintf(buffer,sizeof(buffer),format,arguments);va_end(arguments);
    MSG_WriteBytes(message,buffer,strlen(buffer)+1);
}
void MSG_SeekToBit(sizebuf_t *message,int offset,int mode){assert(mode==SEEK_CUR);message->bits+=offset;}
size_t MSG_GetNumBytesWritten(sizebuf_t *message){return message->bits/8;}
void *MSG_GetData(sizebuf_t *message){return message->data;}
bool MSG_CheckOverflow(sizebuf_t *message){return message->overflow;}
const char *MSG_GetName(sizebuf_t*){return "test";}
void CL_WriteSteamTicket(sizebuf_t *message){const byte data[4]={1,2,3,4};MSG_WriteBytes(message,data,4);}
ACTUAL_CONNECT
enum sbrk_state_t { SBRK_STATE_IDLE,SBRK_STATE_CONNECTING,SBRK_STATE_CONNECTED,SBRK_STATE_GAMESHUTDOWN };
#define SBRK_MAX_FRAME_SIZE 4096
#define SBRK_TICKET_RESPONSE_TIMEOUT 15.0
enum {NA_IP=1,NA_STEAM_P2P=2};
int NET_NetadrType(netadr_t*){return NA_IP;}
int SteamBroker_GetGoldSrcAppId(){return selectedApp?selectedApp:225840;}
int brokerSends=0;
bool failBrokerSend=false;
bool SteamBroker_SendFrame(const char*,int){brokerSends++;return !failBrokerSend;}
void SteamBroker_DumpHex(const char*,const uint8_t*,size_t){}
ACTUAL_PENDING
int main(){
    const netadr_t server={101,27022},other={102,27022},otherPort={101,27015};
    const byte ticket[]={0,1,2,3,0xff,0x80};
    assert(!CL_ResendGoldSrcConnectPacket(server,42)&&!sends);
    CL_SendGoldSrcConnectPacket(server,42,ticket,sizeof(ticket));
    const auto original=lastPacket;
    assert(sends==1&&keyGenerations==1&&goldsrc_connect_packet.size==original.size());
    assert(!memcmp(original.data()+original.size()-sizeof(ticket),ticket,sizeof(ticket)));
    for(int retry=0;retry<5;retry++){
        clockValue+=6;
        assert(CL_ResendGoldSrcConnectPacket(server,42));
        assert(lastPacket==original&&keyGenerations==1);
    }
    assert(sends==6);
    assert(!CL_ResendGoldSrcConnectPacket(other,42));
    assert(!CL_ResendGoldSrcConnectPacket(otherPort,42));
    assert(!CL_ResendGoldSrcConnectPacket(server,43));
    cls.server_steamid++;assert(!CL_ResendGoldSrcConnectPacket(server,42));cls.server_steamid--;
    cls.vac2_secure=0;assert(!CL_ResendGoldSrcConnectPacket(server,42));cls.vac2_secure=1;
    selectedApp=10;assert(!CL_ResendGoldSrcConnectPacket(server,42));selectedApp=0;
    strcpy(cls.userinfo,"\\name\\different");
    assert(!CL_ResendGoldSrcConnectPacket(server,42));strcpy(cls.userinfo,"\\name\\player");
    strcpy(GI->gamefolder,"valve");
    assert(!CL_ResendGoldSrcConnectPacket(server,42));strcpy(GI->gamefolder,"svencoop");
    cls.state=ca_disconnected;assert(!CL_ResendGoldSrcConnectPacket(server,42));
    cls.state=ca_connected;assert(!CL_ResendGoldSrcConnectPacket(server,42));cls.state=ca_connecting;
    cls.net_protocol=PROTO_CURRENT;assert(!CL_ResendGoldSrcConnectPacket(server,42));
    cls.net_protocol=PROTO_GOLDSRC;
    clockValue=160;assert(!CL_ResendGoldSrcConnectPacket(server,42));
    clockValue=100;CL_ClearGoldSrcConnectPacket();
    const byte zero[sizeof(goldsrc_connect_packet)]={};
    assert(!memcmp(&goldsrc_connect_packet,zero,sizeof(zero)));
    assert(!CL_ResendGoldSrcConnectPacket(server,42));
    CL_SendGoldSrcConnectPacket(other,99,ticket,sizeof(ticket));
    assert(CL_ResendGoldSrcConnectPacket(other,99)&&!CL_ResendGoldSrcConnectPacket(server,42));
    CL_SendGoldSrcConnectPacket(server,42,nullptr,0);
    assert(!CL_ResendGoldSrcConnectPacket(server,42));
    std::vector<byte> oversized(2048,42);const int before=sends;
    CL_SendGoldSrcConnectPacket(server,42,oversized.data(),oversized.size());
    assert(sends==before&&!goldsrc_connect_packet.size);
    clockValue=100;broker.state=SBRK_STATE_CONNECTED;
    assert(SteamBroker_InitiateGameConnection(server,42)&&brokerSends==1);
    const uint32_t firstRequest=broker.ticket_request_id;
    clockValue=106;
    assert(SteamBroker_InitiateGameConnection(server,42)&&brokerSends==1);
    assert(broker.ticket_request_id==firstRequest&&broker.ticket_timeout==115);
    clockValue=114;
    assert(SteamBroker_InitiateGameConnection(server,42)&&brokerSends==1);
    clockValue=115;
    assert(SteamBroker_InitiateGameConnection(server,42)&&brokerSends==2);
    assert(broker.ticket_request_id!=firstRequest);
    assert(SteamBroker_InitiateGameConnection(other,42)&&brokerSends==3);
    assert(SteamBroker_InitiateGameConnection(other,43)&&brokerSends==4);
    cls.server_steamid++;
    assert(SteamBroker_InitiateGameConnection(other,43)&&brokerSends==5);
    cls.vac2_secure=0;
    assert(SteamBroker_InitiateGameConnection(other,43)&&brokerSends==6);
    selectedApp=10;
    assert(SteamBroker_InitiateGameConnection(other,43)&&brokerSends==7);
    failBrokerSend=true;
    assert(!SteamBroker_InitiateGameConnection(server,43)&&brokerSends==8);
    assert(!broker.ticket_timeout);
    failBrokerSend=false;
    assert(SteamBroker_InitiateGameConnection(server,43)&&brokerSends==9);
    cls.broker_wait=1;SteamBroker_CancelTicket();
    assert(!cls.broker_wait&&!broker.ticket_request_id&&!broker.ticket_timeout);
    assert(!broker.ticket_server_steamid&&!broker.ticket_appid&&!broker.ticket_secure);
    assert(!broker.serveradr.host&&!broker.serveradr.port);
    assert(SteamBroker_InitiateGameConnection(server,43)&&brokerSends==10);
    broker.state=SBRK_STATE_IDLE;
    assert(!SteamBroker_InitiateGameConnection(server,43)&&brokerSends==10);
}
