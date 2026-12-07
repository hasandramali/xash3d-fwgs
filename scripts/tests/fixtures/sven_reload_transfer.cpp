#include <cassert>
#include <climits>
#include <algorithm>
#include <initializer_list>
#include <cmath>
#include <limits>
#define BOOL int
#define TRUE 1
#define MAX_AMMO_SLOTS 32
#define FALSE 0
#define Q_min std::min
struct Globals {float time=100;} globals,*gpGlobals=&globals;
float UTIL_WeaponTimeBase(){return CLIENT_WEAPONS?0:gpGlobals->time;}
struct CBasePlayer {
    int m_rgAmmo[MAX_AMMO_SLOTS]={},tabulations=0;
    float m_flNextAttack=0;
    void TabulateAmmo(){tabulations++;}
};
struct CBasePlayerWeapon {
    CBasePlayer *m_pPlayer=nullptr;
    struct Vars {int body=0;} variables,*pev=&variables;
    int m_iClip=0,m_iPrimaryAmmoType=1,m_fInReload=0,limit=32;
    int animations=0,lastAnimation=-1,lastBody=-1;
    float m_flTimeWeaponIdle=0;
    int TransferReloadAmmo(int,int &,int);
    BOOL StartReload(int,int,float,int,int,int);
    BOOL DefaultReload(int,int,float,int=0);
    BOOL UseDecrement(){return FALSE;}
    void SendWeaponAnim(int animation,int,int body){animations++;lastAnimation=animation;lastBody=body;}
    int iMaxClip(){return limit;}
    void CompleteFrame(){ACTUAL_RELOAD_COMPLETION}
};
ACTUAL_TRANSFER
ACTUAL_START
int main(){
    CBasePlayer owner;CBasePlayerWeapon weapon;weapon.m_pPlayer=&owner;
    for(int right=0;right<=32;right++)for(int left=0;left<=32;left++)
        for(int reserve:{0,1,16,31,32,33,63,64,65,250})for(bool leftFirst:{false,true}){
            int clips[2]={right,left};owner.m_rgAmmo[1]=reserve;
            int first=leftFirst?1:0,second=1-first;
            int firstExpected=std::min(32-clips[first],reserve);
            assert(weapon.TransferReloadAmmo(32,clips[first],1)==firstExpected);
            assert(owner.m_rgAmmo[1]==reserve-firstExpected);
            assert(clips[second]==(second==0?right:left));
            int secondExpected=std::min(32-clips[second],owner.m_rgAmmo[1]);
            assert(weapon.TransferReloadAmmo(32,clips[second],1)==secondExpected);
            assert(clips[0]+clips[1]+owner.m_rgAmmo[1]==right+left+reserve);
            assert(clips[0]>=0 && clips[0]<=32 && clips[1]>=0 && clips[1]<=32 && owner.m_rgAmmo[1]>=0);
        }
    for(int maximum:{INT_MIN,-1,0,1,32,INT_MAX})for(int clip:{INT_MIN,-1,0,1,31,32,33,INT_MAX})
        for(int reserve:{INT_MIN,-1,0,1,32,INT_MAX})for(int index:{-1,0,1,31,32,INT_MAX}){
            int stored=clip;owner.m_rgAmmo[1]=reserve;
            int expected=maximum>0 && clip>=0 && clip<maximum && index==1 && reserve>0?
                         std::min(maximum-clip,reserve):0;
            int transferred=weapon.TransferReloadAmmo(maximum,stored,index);
            assert(transferred==expected && stored==clip+expected && owner.m_rgAmmo[1]==reserve-expected);
            assert((long long)stored+owner.m_rgAmmo[1]==(long long)clip+reserve);
        }
    weapon.m_pPlayer=nullptr;int clip=0;assert(weapon.TransferReloadAmmo(32,clip,1)==0 && clip==0);
    weapon.m_pPlayer=&owner;
    for(int index:{-1,1,32}){
        owner.m_rgAmmo[1]=20;weapon.m_iClip=0;weapon.m_iPrimaryAmmoType=index;weapon.m_fInReload=1;
        owner.m_flNextAttack=UTIL_WeaponTimeBase()+1;int before=owner.tabulations;
        weapon.CompleteFrame();assert(weapon.m_fInReload && owner.tabulations==before);
        owner.m_flNextAttack=UTIL_WeaponTimeBase();weapon.CompleteFrame();
        assert(!weapon.m_fInReload && owner.tabulations==before+1);
        assert(weapon.m_iClip==(index==1?20:0) && owner.m_rgAmmo[1]==(index==1?0:20));
        weapon.CompleteFrame();assert(owner.tabulations==before+1);
    }
    for(int maximum:{INT_MIN,-1,0,1,32,INT_MAX})for(int stored:{INT_MIN,-1,0,1,31,32,33,INT_MAX})
        for(int reserve:{INT_MIN,-1,0,1,32,INT_MAX})for(int index:{-1,0,1,31,32,INT_MAX}){
            owner.m_rgAmmo[1]=reserve;owner.m_flNextAttack=91;
            weapon.m_fInReload=0;weapon.m_flTimeWeaponIdle=92;weapon.pev->body=4;
            int before=weapon.animations;
            bool expected=maximum>0 && stored>=0 && stored<maximum && index==1 && reserve>0;
            assert(bool(weapon.StartReload(maximum,11,1.8f,3,stored,index))==expected);
            assert(weapon.animations==before+(expected?1:0) && weapon.m_fInReload==expected);
            assert(owner.m_rgAmmo[1]==reserve);
            assert(owner.m_flNextAttack==(expected?UTIL_WeaponTimeBase()+1.8f:91));
            assert(weapon.m_flTimeWeaponIdle==(expected?UTIL_WeaponTimeBase()+3:92));
            assert(weapon.pev->body==(expected?3:4));
            if(expected)assert(weapon.lastAnimation==11 && weapon.lastBody==3);
        }
    owner.m_rgAmmo[1]=64;weapon.m_iClip=32;weapon.m_iPrimaryAmmoType=1;
    assert(!weapon.DefaultReload(32,3,2.5f));
    assert(weapon.StartReload(32,11,1.8f,2,0,1));
    assert(weapon.m_iClip==32 && owner.m_rgAmmo[1]==64);
    weapon.m_iClip=0;assert(weapon.DefaultReload(32,3,2.5f));
    assert(weapon.lastAnimation==3 && weapon.pev->body==0);
    for(float delay:{-1.0f,std::numeric_limits<float>::infinity(),std::numeric_limits<float>::quiet_NaN()}){
        int before=weapon.animations;assert(!weapon.StartReload(32,10,delay,0,0,1));assert(weapon.animations==before);
    }
    weapon.m_pPlayer=nullptr;assert(!weapon.DefaultReload(32,3,2.5f));
    weapon.m_pPlayer=&owner;
    globals.time=std::numeric_limits<float>::infinity();
    assert(bool(weapon.DefaultReload(32,3,2.5f))==bool(CLIENT_WEAPONS));
}
