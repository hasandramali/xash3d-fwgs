#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>
#include "activity.h"
#define BOOL int
#define TRUE 1
#define FALSE 0
#define FL_FROZEN 4096
#define FL_DUCKING 16384
#define FL_ONGROUND 512
#define EF_NOINTERP 32
#define FBitSet(value,mask) ((value)&(mask))
ACTUAL_PLAYER_ANIM
struct Vector {
    float x=0,y=0,z=0;
    float Length2D()const{return std::sqrt(x*x+y*y);}
};
struct Vars {Vector velocity;int flags=FL_ONGROUND,waterlevel=0,sequence=20,gaitsequence=0,effects=2;float frame=77;};
class CBasePlayer {
public:
    Vars vars,*pev=&vars;
    Activity m_Activity=ACT_WALK,m_IdealActivity=ACT_WALK;
    char m_szAnimExtention[32]="onehanded";
    BOOL m_fSequenceLoops=TRUE,m_fSequenceFinished=FALSE;
    void *m_pActiveItem=this;
    bool alive=true,missing=false;
    int resets=0;
    std::vector<std::string> lookups;
    int LookupSequence(const char *label){
        lookups.emplace_back(label);
        if(lookups.back().find("reload_")!=std::string::npos){
            if(missing)return -1;
            return lookups.back().find("crouch_")==0?11:10;
        }
        if(lookups.back()=="ref_shoot_onehanded")return 12;
        if(lookups.back()=="crouch_shoot_onehanded")return 13;
        if(lookups.back()=="deep_idle")return 1;
        return lookups.back().find("crouch_")==0?21:20;
    }
    int LookupActivity(Activity activity){return 100+(int)activity;}
    Activity GetDeathActivity(){return ACT_DIESIMPLE;}
    BOOL IsAlive(){return alive;}
    void ResetSequenceInfo(){resets++;m_fSequenceFinished=FALSE;m_fSequenceLoops=m_Activity==ACT_WALK;}
    void SetAnimation(PLAYER_ANIM);
};
ACTUAL_METHOD
int main(){
    static_assert(PLAYER_ATTACK1==5 && PLAYER_RELOAD==6,"append-only player animation ids");
    static_assert(ACT_RELOAD==32 && ACT_HOVER==50,"native activity semantics");
    for(bool duck:{false,true})for(float speed:{0.0f,10.0f,250.0f}){
        CBasePlayer player;player.pev->flags|=duck?FL_DUCKING:0;player.pev->velocity.x=speed;
        player.SetAnimation(PLAYER_RELOAD);
        assert(player.m_Activity==ACT_RELOAD && player.m_IdealActivity==ACT_RELOAD);
        assert(player.lookups[0]==(duck?"crouch_reload_onehanded":"ref_reload_onehanded"));
        assert(player.pev->sequence==(duck?11:10) && player.pev->frame==0 && player.resets==1);
        assert(player.pev->effects==(2|EF_NOINTERP));
        player.pev->frame=127;
        player.SetAnimation(PLAYER_WALK);
        assert(player.m_Activity==ACT_RELOAD && player.pev->sequence==(duck?11:10));
        assert(player.pev->frame==127 && player.resets==1);
        const int expectedGait=duck?(speed?ACT_CROUCH:ACT_CROUCHIDLE):speed>220?ACT_RUN:speed?ACT_WALK:-1;
        assert(player.pev->gaitsequence==(expectedGait<0?1:100+expectedGait));
        player.m_fSequenceFinished=TRUE;player.SetAnimation(PLAYER_WALK);
        assert(player.m_Activity==ACT_WALK && player.pev->sequence==(duck?21:20));
        assert(player.resets==2 && player.pev->frame==0);
    }
    for(Activity activity:{ACT_HOVER,ACT_SWIM,ACT_HOP,ACT_LEAP,ACT_DIESIMPLE}){
        CBasePlayer player;player.m_Activity=activity;player.SetAnimation(PLAYER_RELOAD);
        assert(player.m_IdealActivity==activity && player.m_Activity==activity && !player.resets);
        assert(player.lookups.empty());
    }
    for(bool active:{false,true}){
        CBasePlayer player;player.alive=active;player.m_pActiveItem=active?nullptr:&player;
        player.SetAnimation(PLAYER_RELOAD);assert(!player.resets && player.lookups.empty());
    }
    {
        CBasePlayer player;player.missing=true;player.SetAnimation(PLAYER_RELOAD);
        assert(player.pev->sequence==0 && player.resets==1);
    }
    {
        CBasePlayer player;std::memset(player.m_szAnimExtention,'x',sizeof(player.m_szAnimExtention));
        player.SetAnimation(PLAYER_RELOAD);
        assert(player.lookups[0]=="ref_reload_"+std::string(32,'x'));
    }
    {
        CBasePlayer player;player.pev->flags|=FL_FROZEN;player.SetAnimation(PLAYER_RELOAD);
        assert(player.m_Activity!=ACT_RELOAD && player.lookups[0].find("reload_")==std::string::npos);
    }
    {
        CBasePlayer player;player.SetAnimation(PLAYER_ATTACK1);assert(player.pev->sequence==12);
        player.pev->frame=99;player.SetAnimation(PLAYER_WALK);
        assert(player.m_Activity==ACT_RANGE_ATTACK1 && player.pev->sequence==12 && player.pev->frame==99);
        player.m_fSequenceFinished=TRUE;player.SetAnimation(PLAYER_WALK);
        assert(player.m_Activity==ACT_WALK && player.pev->sequence==20);
    }
}
