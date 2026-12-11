#include <cassert>
#include <initializer_list>
#include <vector>
#include "weaponinfo.h"
#define BOOL int
#define TRUE 1
const int FLAGS_PREDICTED=1;
int dry=0;
bool underwater=false;
std::vector<int> animations;
struct Player {float m_flNextAttack=0;unsigned random_seed=17;} owner;
float UTIL_SharedRandomLong(unsigned,int,int){return 0;}
unsigned short PRECACHE_EVENT(int,const char*){return 1;}
struct CSvenWeapon {
    Player *m_pPlayer=&owner;
    int m_iClip=30;
    float m_flNextPrimaryAttack=0,m_flNextSecondaryAttack=0,m_flTimeWeaponIdle=0;
    virtual int Id()=0;
    virtual int ClipSize(){return -1;}
    void Precache(){}
    void ItemPostFrame(){}
    void ResetEmptySound(){}
    BOOL DefaultDeploy(const char*,const char*,int,const char*){return TRUE;}
    BOOL DefaultReload(int,int,float){return TRUE;}
    static float Now(){return 0;}
    void SendWeaponAnim(int value){animations.push_back(value);}
    bool Underwater(){return underwater;}
    void DryFire(float){dry++;}
    void PlayClCheck(int,float){}
    void SetAttackDelay(float delay){m_flNextPrimaryAttack=m_flNextSecondaryAttack=delay;}
    void SetIdleDelay(float,float){}
    void Shoot(int,int,int){}
    int Cone(float,float,float){return 0;}
    void Playback(int,unsigned short,float,float,int,int,int,int){}
};
ACTUAL_M16
int main(){
    {
        CSvenM16 weapon;animations.clear();dry=0;
        for(int repeat=0;repeat<10;repeat++)weapon.SecondaryAttack();
        assert(animations.empty()&&dry==10);
    }
    for(int reserve:{1,2,10}){
        CSvenM16 weapon;weapon_data_t data={};data.iuser3=reserve;data.fuser1=8;
        weapon.Decode(&data);animations.clear();dry=0;
        for(int grenade=0;grenade<reserve;grenade++){
            weapon.SecondaryAttack();assert(animations.back()==8);
            weapon.Encode(&data);assert(data.iuser3==reserve-grenade-1&&data.fuser1==0);
            weapon.SecondaryAttack();assert(animations.back()==7);
            weapon.Encode(&data);assert(data.fuser1==8);
        }
        auto count=animations.size();
        for(int repeat=0;repeat<10;repeat++)weapon.SecondaryAttack();
        assert(animations.size()==count&&dry==10);
    }
    {
        CSvenM16 weapon;weapon_data_t data={};data.iuser3=1;data.fuser1=8;
        weapon.Decode(&data);animations.clear();dry=0;underwater=true;
        weapon.SecondaryAttack();assert(animations.empty()&&dry==1);
    }
}
