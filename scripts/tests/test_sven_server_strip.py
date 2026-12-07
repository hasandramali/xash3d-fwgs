import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import SOURCE, SNAPSHOT, function


@unittest.skipUnless(shutil.which("clang++"), "clang++ required for strip fixture")
class StripLifecycle(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        player = (SOURCE / "dlls/player.cpp").read_text()
        header = (SOURCE / "dlls/cbase.h").read_text()
        base = (SOURCE / "dlls/cbase.cpp").read_text()
        util = (SOURCE / "dlls/util.cpp").read_text()
        fixture = r'''
#include <assert.h>
#include <stdint.h>
#include <string.h>
#include <stdlib.h>
#include <errno.h>
#include <limits.h>
#include <ctype.h>
#include <stddef.h>
#include <functional>
#include <memory>
#include <string>
#include <vector>
#include <algorithm>
#define Q_min(first,second) std::min(first,second)
#define BOOL int
#define TRUE 1
#define FALSE 0
#define MAX_ITEM_TYPES 6
#define MAX_AMMO_SLOTS 32
#define FL_KILLME 1073741824
#define EF_DIMLIGHT 4
#define WEAPON_SUIT 31
#define WEAPON_ALLWEAPONS (~(1u<<WEAPON_SUIT))
#define TRAIN_NEW 192
#define USE_OFF 0
#define at_aiconsole 0
#define SF_STRIP_REMOVE_SUIT 1
#define FIELD_INTEGER 0
#define FIELD_STRING 0
#define DEFINE_FIELD(type,field,kind) {__builtin_offsetof(type,field),sizeof(((type *)0)->field)}
#define ARRAYSIZE(value) (sizeof(value)/sizeof((value)[0]))
#define FStrEq(first,second) (!strcmp(first,second))
typedef int string_t;
struct TYPEDESCRIPTION { size_t offset,size; };
typedef int USE_TYPE;
static std::vector<std::string> strings;
static int Intern(const char *text) { strings.emplace_back(text); return (int)strings.size(); }
#define ALLOC_STRING(value) Intern(value)
#define STRING(value) ((value) ? strings[(value)-1].c_str() : "")
struct KeyValueData { const char *szKeyName,*szValue; int fHandled=0; };
static std::vector<std::vector<unsigned char>> saved;
struct CSave {
    int result=1;
    int WriteFields(const char *name,void *object,TYPEDESCRIPTION *fields,int count) {
        assert(!strcmp(name,"CStripWeapons") && count==3); saved.clear();
        for(int index=0;index<count;index++) {
            auto bytes=static_cast<unsigned char *>(object)+fields[index].offset;
            saved.emplace_back(bytes,bytes+fields[index].size);
        }
        return result;
    }
};
struct CRestore {
    int result=1;
    int ReadFields(const char *name,void *object,TYPEDESCRIPTION *fields,int count) {
        assert(!strcmp(name,"CStripWeapons") && count==(int)saved.size());
        if(!result) return 0;
        for(int index=0;index<count;index++)
            memcpy(static_cast<unsigned char *>(object)+fields[index].offset,saved[index].data(),fields[index].size);
        return 1;
    }
};
#define ClearBits(value,bits) ((value)&=~(bits))
struct CBaseEntity;
struct CBasePlayer;
struct CBasePlayerItem;
struct edict_t;
struct entvars_t {
    edict_t *owner=nullptr;
    int flags=0,effects=EF_DIMLIGHT,viewmodel=3,weaponmodel=4,spawnflags=0,classname=0;
    float nextthink=10;
    uint32_t weapons=(1u<<WEAPON_SUIT)|15;
};
struct edict_t { int serialnumber=1; bool free=false; CBaseEntity *pvPrivateData=nullptr; entvars_t v; };
static std::vector<std::unique_ptr<edict_t>> slots;
static edict_t *AllocateSlot() {
    slots.emplace_back(new edict_t); edict_t *slot=slots.back().get(); slot->v.owner=slot; return slot;
}
static std::vector<std::string> events;
static std::vector<CBasePlayerItem *> dropped;
static std::function<void(const char *,CBaseEntity *)> hook;
static int warnings=0;
static void Record(const char *event,CBaseEntity *entity) {
    events.emplace_back(event); if(hook) hook(event,entity);
}
struct CBaseEntity {
    entvars_t *pev;
    CBaseEntity(edict_t *slot=nullptr) {
        if(!slot) slot=AllocateSlot();
        pev=&slot->v; slot->free=false; slot->pvPrivateData=this;
    }
    virtual ~CBaseEntity() {
        edict_t *slot=pev->owner;
        if(slot->pvPrivateData==this) { slot->pvPrivateData=nullptr; slot->free=true; slot->serialnumber++; }
    }
    virtual BOOL IsPlayer() { return FALSE; }
    static CBaseEntity *Instance(edict_t *slot) { return slot ? slot->pvPrivateData : nullptr; }
    virtual void Use(CBaseEntity *,CBaseEntity *,int type,float value) {
        assert(type==USE_OFF && value==0); Record("tank",this);
    }
};
struct CPointEntity : CBaseEntity {
    void KeyValue(KeyValueData *key) { key->fHandled=FALSE; }
    int Save(CSave &) { return 1; }
    int Restore(CRestore &) { return 1; }
};
#define ENT(variables) ((variables)->owner)
#define GET_PRIVATE(entity) ((entity) ? (entity)->pvPrivateData : nullptr)
'''
        start = header.index("class EHANDLE\n")
        fixture += header[start:header.index("\n};", start) + 3] + "\n"
        for signature in ("edict_t *EHANDLE::Get(", "edict_t *EHANDLE::Set(",
                          "EHANDLE::operator CBaseEntity *()", "CBaseEntity *EHANDLE::operator = (",
                          "EHANDLE::operator int ()", "CBaseEntity * EHANDLE::operator -> ()"):
            fixture += function(base, signature) + "\n"
        fixture += function(util, "BOOL UTIL_IsValidEntity(") + "\n"
        fixture += r'''
struct CBasePlayer : CBaseEntity {
    CBasePlayerItem *m_pActiveItem=nullptr,*m_pLastItem=nullptr;
    CBasePlayerItem *m_rgpPlayerItems[MAX_ITEM_TYPES]={};
    EHANDLE m_pTank;
    int m_iTrain=7,m_rgAmmo[MAX_AMMO_SLOTS];
    CBasePlayer() { m_pTank=nullptr; for(int &ammo:m_rgAmmo) ammo=27; }
    BOOL IsPlayer() override { return TRUE; }
    void ResetAutoaim() { Record("reset",this); }
    void UpdateClientData() { Record("update",this); }
    void RemoveAllItems(BOOL);
    int RemovePlayerItem(CBasePlayerItem *,bool);
};
struct CBasePlayerItem : CBaseEntity {
    CBasePlayerItem *m_pNext=nullptr;
    CBasePlayer *owner=nullptr,*m_pPlayer=nullptr;
    int slot=0,m_iId=1;
    bool thinkCleared=false,killed=false;
    CBasePlayerItem(edict_t *slot=nullptr) : CBaseEntity(slot) {}
    virtual void Holster() { Record("holster",this); }
    virtual int iItemSlot() { int value=slot; Record("slot",this); return value; }
    void SetThink(void *) { thinkCleared=true; }
    void Kill() { killed=true; Record("kill",this); }
    void DestroyItem();
    virtual void Drop() {
        assert(!owner || owner->m_pActiveItem==nullptr);
        dropped.push_back(this); Record("drop",this);
    }
};
static struct { int maxEntities=64,maxClients=3; } globals;
static auto gpGlobals=&globals;
static struct { float value=1; } satchelfix;
static void DeactivateSatchels(CBasePlayer *player) { Record("satchel",player); }
static void UTIL_ClearCurrentWeapon(entvars_t *variables) {
    assert(!variables->viewmodel && !variables->weaponmodel);
    Record("clear",variables->owner->pvPrivateData);
}
static void ALERT(int,const char *,...) { warnings++; }
static struct { bool deathmatch=true; BOOL IsDeathmatch() { return deathmatch; } } rules;
static auto g_pGameRules=&rules;
static CBaseEntity *players[4];
static CBaseEntity *UTIL_PlayerByIndex(int index) {
    assert(index>=1 && index<=3); return players[index];
}
'''
        fixture += function(util, "BOOL UTIL_ParseInteger(") + "\n"
        fixture += function(player, "void CBasePlayer::RemoveAllItems(") + "\n"
        fixture += function(player, "static CBasePlayerItem **FindPlayerItemLink(") + "\n"
        fixture += function(player, "int CBasePlayer::RemovePlayerItem(") + "\n"
        fixture += function((SOURCE / "dlls/weapons.cpp").read_text(), "void CBasePlayerItem::DestroyItem(") + "\n"
        start = player.index("enum { MAX_STRIP_TOKENS")
        fixture += player[start:player.index("class CStripWeapons :", start)] + "\n"
        start = player.index("class CStripWeapons :")
        fixture += player[start:player.index("\n};", start) + 3] + "\n"
        start = player.index("TYPEDESCRIPTION CStripWeapons::m_SaveData[]")
        fixture += player[start:player.index("\n};", start) + 3] + "\n"
        save = (SOURCE / "dlls/saverestore.h").read_text()
        start = save.index("#define IMPLEMENT_SAVERESTORE(")
        fixture += save[start:save.index("\n\n", start)] + "\n"
        fixture += "IMPLEMENT_SAVERESTORE(CStripWeapons,CPointEntity)\n"
        for signature in ("void CStripWeapons::KeyValue(", "void CStripWeapons::StripPlayer(", "void CStripWeapons::Use("):
            fixture += function(player, signature) + "\n"
        fixture += r'''
static void Key(CStripWeapons &strip,const char *name,const char *value) {
    KeyValueData key{name,value,0}; strip.KeyValue(&key); assert(key.fHandled);
}
static int Count(const char *name) { int count=0; for(auto &event:events) if(event==name) count++; return count; }
static void Equip(CBasePlayer &player,CBasePlayerItem &first,CBasePlayerItem &second,CBasePlayerItem &third) {
    player.m_pActiveItem=&first; player.m_pLastItem=&second;
    player.m_rgpPlayerItems[0]=&first; first.m_pNext=&second;
    player.m_rgpPlayerItems[2]=&third;
    first.owner=second.owner=third.owner=&player;
    first.m_pPlayer=second.m_pPlayer=third.m_pPlayer=&player;
    first.slot=second.slot=0; third.slot=2;
    first.m_iId=1; second.m_iId=2; third.m_iId=3;
    first.pev->classname=Intern("weapon_alpha"); second.pev->classname=Intern("weapon_beta"); third.pev->classname=Intern("weapon_gamma");
}
static void Clean(const CBasePlayer &player,bool suit) {
    assert(!player.m_pActiveItem && !player.m_pLastItem && player.m_iTrain==TRAIN_NEW);
    for(auto item:player.m_rgpPlayerItems) assert(!item);
    for(int ammo:player.m_rgAmmo) assert(!ammo);
    assert(player.pev->weapons==(suit ? 1u<<WEAPON_SUIT : 0u));
    assert(bool(player.pev->effects&EF_DIMLIGHT)==suit);
    assert(!player.pev->viewmodel && !player.pev->weaponmodel);
}
int main(int argc,char **argv) {
    assert(argc==2); std::string which=argv[1];
    if(which.rfind("select_",0)==0 || which.rfind("remove_",0)==0) {
        CBasePlayer player; CBasePlayerItem first,second,third;
        Equip(player,first,second,third); CStripWeapons strip{};
        if(which=="select_include") {
            Key(strip,"weapons_list","weapon_alpha;unknown;weapon_gamma");
            strip.Use(&player,nullptr,0,0);
            assert(player.m_rgpPlayerItems[0]==&second && !player.m_rgpPlayerItems[2]);
            assert(first.killed && third.killed && !second.killed && !player.m_pActiveItem);
            assert(!first.m_pPlayer && !first.m_pNext && player.pev->weapons==((1u<<WEAPON_SUIT)|5u));
            assert(Count("clear")==1 && Count("update")==1);
        } else if(which=="select_exclude") {
            Key(strip,"weapons_list","weapon_beta"); Key(strip,"weapons_list_mode","1");
            strip.Use(&player,nullptr,0,0);
            assert(player.m_rgpPlayerItems[0]==&second && !player.m_rgpPlayerItems[2] && !second.killed);
            assert(first.killed && third.killed && Count("kill")==2);
        } else if(which=="select_duplicates") {
            second.pev->classname=first.pev->classname; second.m_iId=first.m_iId;
            Key(strip,"weapons_list","weapon_alpha"); strip.Use(&player,nullptr,0,0);
            assert(first.killed && !second.killed && (player.pev->weapons&(1u<<1)));
            strip.Use(&player,nullptr,0,0); assert(second.killed && !(player.pev->weapons&(1u<<1)));
        } else if(which=="select_repeated_tokens") {
            second.pev->classname=first.pev->classname; second.m_iId=first.m_iId;
            Key(strip,"weapons_list","weapon_alpha;weapon_alpha"); strip.Use(&player,nullptr,0,0);
            assert(first.killed && second.killed && !third.killed && !(player.pev->weapons&(1u<<1)));
        } else if(which=="select_high_ids") {
            first.m_iId=32; second.m_iId=63; third.m_iId=-1;
            Key(strip,"weapons_list",";"); Key(strip,"weapons_list_mode","1");
            strip.Use(&player,nullptr,0,0);
            assert(Count("kill")==3 && player.pev->weapons==((1u<<WEAPON_SUIT)|15u));
        } else if(which=="select_keep_active") {
            Key(strip,"weapons_list","weapon_alpha"); Key(strip,"weapons_list_mode","1");
            strip.Use(&player,nullptr,0,0);
            assert(!first.killed && second.killed && third.killed && player.m_pActiveItem==&first);
            assert(!Count("reset") && !Count("holster") && !Count("clear"));
        } else if(which=="select_tokens") {
            Key(strip,"weapons_list",";; weapon_alpha;WEAPON_ALPHA;weapon_*;;");
            strip.Use(&player,nullptr,0,0); assert(!Count("kill"));
            Key(strip,"weapons_list",";;weapon_beta;;"); strip.Use(&player,nullptr,0,0);
            assert(!first.killed && second.killed && player.m_pActiveItem==&first && !Count("clear"));
            WeaponStripToken tokens[MAX_STRIP_TOKENS];
            std::string longName(128,'x'); string_t list=Intern(longName.c_str());
            assert(ParseWeaponStripTokens(list,tokens)==1 && tokens[0].length==127);
            std::string prefix(127,'x'); assert(WeaponStripMatches(list,tokens,1,prefix.c_str()));
            assert(!WeaponStripMatches(list,tokens,1,longName.c_str()));
            std::string many; for(int index=0;index<257;index++) many+="weapon_alpha;";
            list=Intern(many.c_str()); assert(ParseWeaponStripTokens(list,tokens)==256);
        } else if(which=="select_invalid_mode") {
            Key(strip,"weapons_list",";;;"); Key(strip,"weapons_list_mode","-2");
            strip.Use(&player,nullptr,0,0); assert(events.empty());
            Key(strip,"weapons_list_mode","0"); strip.Use(&player,nullptr,0,0); assert(events.empty());
            Key(strip,"weapons_list_mode","1"); strip.pev->spawnflags=1; strip.Use(&player,nullptr,0,0);
            assert(Count("kill")==3 && player.m_iTrain==7 && (player.pev->weapons&(1u<<WEAPON_SUIT)));
        } else if(which=="select_callbacks") {
            Key(strip,"weapons_list","weapon_alpha");
            hook=[&](const char *name,CBaseEntity *) {
                if(!strcmp(name,"holster")) { player.m_pActiveItem=&second; player.pev->viewmodel=17; player.pev->weaponmodel=18; }
            };
            strip.Use(&player,nullptr,0,0); hook=nullptr;
            assert(first.killed && player.m_pActiveItem==&second && player.pev->viewmodel==17 && !Count("clear"));
        } else if(which=="select_entity_deleted") {
            CStripWeapons *transient=new CStripWeapons{}; Key(*transient,"weapons_list","weapon_alpha;weapon_beta");
            hook=[&](const char *name,CBaseEntity *) { if(!strcmp(name,"holster")) { delete transient; transient=nullptr; } };
            transient->Use(&player,nullptr,0,0); hook=nullptr;
            assert(!transient && first.killed && !second.killed && !Count("update"));
        } else if(which=="select_player_deleted") {
            CBasePlayer *transient=new CBasePlayer; Equip(*transient,first,second,third);
            Key(strip,"weapons_list","weapon_alpha;weapon_beta");
            hook=[&](const char *name,CBaseEntity *) { if(!strcmp(name,"reset")) { delete transient; transient=nullptr; } };
            strip.Use(transient,nullptr,0,0); hook=nullptr;
            assert(!transient && !Count("kill") && !Count("update"));
        } else if(which=="select_kill_player_deleted") {
            CBasePlayer *transient=new CBasePlayer; Equip(*transient,first,second,third);
            Key(strip,"weapons_list","weapon_alpha;weapon_beta");
            hook=[&](const char *name,CBaseEntity *) { if(!strcmp(name,"kill")) { delete transient; transient=nullptr; } };
            strip.Use(transient,nullptr,0,0); hook=nullptr;
            assert(!transient && first.killed && !second.killed && !Count("update"));
        } else if(which=="remove_invalid_slots") {
            for(int slot: {-1,MAX_ITEM_TYPES,INT_MAX}) {
                first.slot=slot; assert(!player.RemovePlayerItem(&first,true));
            }
            CBasePlayerItem foreign; assert(!player.RemovePlayerItem(&foreign,true));
            assert(!player.RemovePlayerItem(nullptr,true) && !first.thinkCleared && !Count("reset"));
        } else if(which=="remove_callback_delete") {
            CBasePlayerItem *transient=new CBasePlayerItem; transient->m_pPlayer=&player;
            player.m_pActiveItem=transient; player.m_rgpPlayerItems[0]=transient;
            hook=[&](const char *name,CBaseEntity *) {
                if(!strcmp(name,"reset")) { player.m_pActiveItem=nullptr; player.m_rgpPlayerItems[0]=nullptr; delete transient; transient=nullptr; }
            };
            transient->DestroyItem(); hook=nullptr; assert(!transient && !Count("kill"));
        } else if(which=="remove_slot_delete") {
            CBasePlayerItem *transient=new CBasePlayerItem;
            player.m_pActiveItem=transient; player.m_rgpPlayerItems[0]=transient;
            hook=[&](const char *name,CBaseEntity *) {
                if(!strcmp(name,"slot")) { player.m_pActiveItem=nullptr; player.m_rgpPlayerItems[0]=nullptr; delete transient; transient=nullptr; }
            };
            assert(!player.RemovePlayerItem(transient,true)); hook=nullptr;
            assert(!transient && !Count("reset") && !Count("kill"));
        } else if(which=="remove_cycle") {
            first.m_pNext=&first; CBasePlayerItem foreign;
            assert(!player.RemovePlayerItem(&foreign,true) && !foreign.thinkCleared);
            Key(strip,"weapons_list","missing"); strip.Use(&player,nullptr,0,0); assert(!Count("kill"));
        } else assert(false);
        if(which.rfind("select_",0)==0) {
            for(int ammo:player.m_rgAmmo) assert(ammo==27);
            assert(player.m_iTrain==7 && (player.pev->effects&EF_DIMLIGHT));
        }
    } else if(which.rfind("entity_",0)==0) {
        CBasePlayer first,second; CBaseEntity npc;
        players[1]=&first; players[2]=&second; players[3]=&npc;
        CStripWeapons strip{};
        std::vector<CBaseEntity *> cleared;
        hook=[&](const char *name,CBaseEntity *entity) { if(!strcmp(name,"clear")) cleared.push_back(entity); };
        if(which=="entity_single") {
            strip.Use(&second,nullptr,0,9); assert(cleared.size()==1 && cleared[0]==&second); Clean(second,true);
            strip.Use(&npc,nullptr,0,0); strip.Use(nullptr,nullptr,0,0); assert(cleared.size()==1);
        } else if(which=="entity_all") {
            Key(strip,"m_iAffected","1");
            hook=[&](const char *name,CBaseEntity *entity) {
                if(!strcmp(name,"clear")) { cleared.push_back(entity); Key(strip,"m_iAffected","2"); }
            };
            strip.Use(&second,nullptr,0,0); assert(cleared.size()==2 && cleared[0]==&first && cleared[1]==&second);
        } else if(which=="entity_except") {
            Key(strip,"m_iAffected","2"); strip.Use(&first,nullptr,0,0);
            assert(cleared.size()==1 && cleared[0]==&second && first.m_iTrain==7);
            cleared.clear(); strip.Use(nullptr,nullptr,0,0); assert(cleared.size()==2);
        } else if(which=="entity_fallback") {
            rules.deathmatch=false; strip.Use(&npc,nullptr,0,0);
            assert(cleared.size()==1 && cleared[0]==&first);
            players[1]=&npc; strip.Use(nullptr,nullptr,0,0); assert(cleared.size()==1);
        } else if(which=="entity_flags") {
            strip.pev->spawnflags=SF_STRIP_REMOVE_SUIT; strip.Use(&first,nullptr,0,0); Clean(first,false);
            strip.pev->spawnflags=2; strip.Use(&second,nullptr,0,0); Clean(second,true);
        } else if(which=="entity_keys") {
            Key(strip,"m_iAffected","1");
            Key(strip,"m_iAffected","999999999999999999999999"); Key(strip,"m_iAffected","2abc");
            strip.Use(&first,nullptr,0,0); assert(cleared.size()==2);
            Key(strip,"m_iAffected","-9"); cleared.clear();
            strip.Use(&second,nullptr,0,0); assert(cleared.size()==1 && cleared[0]==&second);
            KeyValueData unknown{"M_IAFFECTED","1",0}; strip.KeyValue(&unknown); assert(!unknown.fHandled);
        } else if(which=="entity_removed") {
            CStripWeapons *transient=new CStripWeapons{}; Key(*transient,"m_iAffected","1");
            hook=[&](const char *name,CBaseEntity *) {
                if(!strcmp(name,"clear")) { delete transient; transient=nullptr; }
            };
            transient->Use(&first,nullptr,0,0); assert(!transient && Count("clear")==1 && second.m_iTrain==7);
        } else if(which=="entity_save") {
            Key(strip,"m_iAffected","1"); Key(strip,"weapons_list","weapon_example"); Key(strip,"weapons_list_mode","2");
            CSave save; CRestore restore; assert(strip.Save(save) && saved.size()==3);
            int mode=0; memcpy(&mode,saved[2].data(),sizeof(mode)); assert(mode==2);
            Key(strip,"m_iAffected","0"); Key(strip,"weapons_list",""); Key(strip,"weapons_list_mode","0");
            assert(strip.Restore(restore)); strip.Use(&first,nullptr,0,0); assert(events.empty());
            Key(strip,"weapons_list",""); strip.Use(&first,nullptr,0,0); assert(cleared.size()==2);
            save.result=0; assert(!strip.Save(save)); restore.result=0; assert(!strip.Restore(restore));
        } else if(which=="entity_missing_name") {
            Key(strip,"weapons_list","weapon_example;weapon_other"); Key(strip,"weapons_list_mode","1");
            strip.Use(&first,nullptr,0,0); assert(events.empty() && !warnings && first.m_iTrain==7);
            Key(strip,"weapons_list",""); strip.Use(&first,nullptr,0,0); assert(cleared.size()==1);
        } else assert(false);
        hook=nullptr;
    } else if(which=="normal_keep" || which=="normal_remove") {
        CBasePlayer player; CBasePlayerItem first,second,third; CBaseEntity tank;
        Equip(player,first,second,third); player.m_pTank=&tank;
        bool keep=which=="normal_keep"; player.RemoveAllItems(!keep); Clean(player,keep);
        assert(dropped.size()==3 && dropped[0]==&first && dropped[1]==&second && dropped[2]==&third);
        assert((events==std::vector<std::string>{"reset","holster","tank","drop","drop","drop","satchel","update","clear"}));
    } else if(which=="initial_invalid") {
        CBasePlayer player;
        player.pev->flags|=FL_KILLME; player.RemoveAllItems(TRUE); player.pev->flags=0;
        ENT(player.pev)->free=true; player.RemoveAllItems(TRUE); ENT(player.pev)->free=false;
        ENT(player.pev)->pvPrivateData=nullptr; player.RemoveAllItems(TRUE); ENT(player.pev)->pvPrivateData=&player;
        assert(events.empty());
    } else if(which.rfind("player_",0)==0) {
        std::string stage=which.substr(7);
        CBasePlayer *player=new CBasePlayer; CBasePlayerItem first,second,third; CBaseEntity tank;
        Equip(*player,first,second,third); player->m_pTank=&tank;
        hook=[&](const char *name,CBaseEntity *) { if(stage==name) { delete player; player=nullptr; } };
        player->RemoveAllItems(TRUE); assert(!player && !events.empty() && events.back()==stage);
        hook=nullptr;
    } else if(which=="active_deleted") {
        CBasePlayer player; CBasePlayerItem *active=new CBasePlayerItem;
        player.m_pActiveItem=active; player.m_rgpPlayerItems[0]=active;
        hook=[&](const char *name,CBaseEntity *) {
            if(!strcmp(name,"reset")) { player.m_rgpPlayerItems[0]=nullptr; delete active; active=nullptr; }
        };
        player.RemoveAllItems(TRUE); hook=nullptr; assert(!active && !Count("holster") && dropped.empty()); Clean(player,false);
    } else if(which=="drop_deleted") {
        CBasePlayer player; CBasePlayerItem *first=new CBasePlayerItem; CBasePlayerItem second,third;
        Equip(player,*first,second,third);
        hook=[&](const char *name,CBaseEntity *entity) {
            if(!strcmp(name,"drop") && entity==first) { delete first; first=nullptr; }
        };
        player.RemoveAllItems(TRUE); hook=nullptr; assert(!first && dropped.size()==3); Clean(player,false);
    } else if(which=="pending_deleted" || which=="pending_reused") {
        CBasePlayer player; CBasePlayerItem first,third; CBasePlayerItem *second=new CBasePlayerItem,*replacement=nullptr;
        Equip(player,first,*second,third);
        hook=[&](const char *name,CBaseEntity *entity) {
            if(!strcmp(name,"drop") && entity==&first) {
                edict_t *slot=ENT(second->pev); delete second; second=nullptr;
                if(which=="pending_reused") replacement=new CBasePlayerItem(slot);
            }
        };
        player.RemoveAllItems(TRUE); hook=nullptr;
        assert(!second && dropped.size()==2 && dropped[0]==&first && dropped[1]==&third); Clean(player,false);
        if(replacement) assert(!ENT(replacement->pev)->free);
        delete replacement;
    } else if(which=="nested") {
        CBasePlayer player; CBasePlayerItem first,second,third; Equip(player,first,second,third);
        bool nested=false;
        hook=[&](const char *name,CBaseEntity *) {
            if(!strcmp(name,"drop") && !nested) { nested=true; player.RemoveAllItems(TRUE); }
        };
        player.RemoveAllItems(TRUE); hook=nullptr; Clean(player,false);
        assert(nested && dropped.size()==3 && Count("clear")==2);
    } else if(which=="cycle") {
        CBasePlayer player; CBasePlayerItem item;
        player.m_rgpPlayerItems[0]=&item; item.m_pNext=&item; item.owner=&player;
        player.RemoveAllItems(TRUE); assert(dropped.size()==64 && warnings==1); Clean(player,false);
    } else assert(false);
}
'''
        cls.directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.directory.cleanup)
        source = Path(cls.directory.name) / "strip.cpp"
        cls.binary = Path(cls.directory.name) / "strip"
        source.write_text(fixture)
        subprocess.run(["clang++", "-std=c++14", "-Wno-invalid-offsetof", "-fsanitize=address,undefined",
                        "-fno-sanitize-recover=all", str(source), "-o", str(cls.binary)], check=True)

    def run_case(self, case):
        subprocess.run([str(self.binary), case], check=True)

    def test_normal_keep(self): self.run_case("normal_keep")
    def test_normal_remove(self): self.run_case("normal_remove")
    def test_initial_invalid(self): self.run_case("initial_invalid")
    def test_player_reset(self): self.run_case("player_reset")
    def test_player_holster(self): self.run_case("player_holster")
    def test_player_tank(self): self.run_case("player_tank")
    def test_player_drop(self): self.run_case("player_drop")
    def test_player_satchel(self): self.run_case("player_satchel")
    def test_player_update(self): self.run_case("player_update")
    def test_active_deleted(self): self.run_case("active_deleted")
    def test_drop_deleted(self): self.run_case("drop_deleted")
    def test_pending_deleted(self): self.run_case("pending_deleted")
    def test_pending_reused(self): self.run_case("pending_reused")
    def test_nested(self): self.run_case("nested")
    def test_cycle(self): self.run_case("cycle")
    def test_entity_single(self): self.run_case("entity_single")
    def test_entity_all(self): self.run_case("entity_all")
    def test_entity_except(self): self.run_case("entity_except")
    def test_entity_fallback(self): self.run_case("entity_fallback")
    def test_entity_flags(self): self.run_case("entity_flags")
    def test_entity_keys(self): self.run_case("entity_keys")
    def test_entity_removed(self): self.run_case("entity_removed")
    def test_entity_missing_name(self): self.run_case("entity_missing_name")
    def test_entity_save(self): self.run_case("entity_save")
    def test_select_include(self): self.run_case("select_include")
    def test_select_exclude(self): self.run_case("select_exclude")
    def test_select_duplicates(self): self.run_case("select_duplicates")
    def test_select_repeated_tokens(self): self.run_case("select_repeated_tokens")
    def test_select_high_ids(self): self.run_case("select_high_ids")
    def test_select_keep_active(self): self.run_case("select_keep_active")
    def test_select_kill_player_deleted(self): self.run_case("select_kill_player_deleted")
    def test_select_tokens(self): self.run_case("select_tokens")
    def test_select_invalid_mode(self): self.run_case("select_invalid_mode")
    def test_select_callbacks(self): self.run_case("select_callbacks")
    def test_select_entity_deleted(self): self.run_case("select_entity_deleted")
    def test_select_player_deleted(self): self.run_case("select_player_deleted")
    def test_remove_invalid_slots(self): self.run_case("remove_invalid_slots")
    def test_remove_callback_delete(self): self.run_case("remove_callback_delete")
    def test_remove_slot_delete(self): self.run_case("remove_slot_delete")
    def test_remove_cycle(self): self.run_case("remove_cycle")


class StripReference(unittest.TestCase):
    def test_selective_limits_and_remove_entry(self):
        data = json.loads(SNAPSHOT.read_text())
        contract = data["strip_contract"]
        self.assertEqual(contract["list_modes"], {"include": 0, "exclude": 1})
        self.assertEqual(contract["list_capacity"], 256)
        self.assertEqual(contract["list_name_capacity"], 128)
        self.assertEqual(contract["remove_player_item"], "0x10200800")
        selective = "\n".join(data["wire_writers"]["StripSelective"]["instructions"])
        self.assertIn("pushl\t$0x80", selective)
        self.assertIn("cmpl\t$0x100, %edi", selective)
        self.assertIn("calll\t0x100d8920", selective)
        self.assertIn("calll\t0x1026c0c0", selective)
        self.assertIn("calll\t0x1011c410", selective)
        self.assertIn("calll\t0x10201410", selective)
        self.assertIn("calll\t*0x94(%edx)", selective)
        remove = "\n".join(data["wire_writers"]["RemovePlayerItem"]["instructions"])
        self.assertIn("calll\t0x102044f0", remove)
        self.assertIn("calll\t*0x1f0(%eax)", remove)
        self.assertIn("movl\t0x220(%eax), %eax", remove)

    def test_strip_factory_keys_modes_and_full_strip_call(self):
        data = json.loads(SNAPSHOT.read_text())
        contract = data["strip_contract"]
        self.assertEqual(contract["factory"], "0x1021ddf0")
        self.assertEqual(contract["entrypoints"]["Use"], "0x1021da10")
        self.assertEqual(contract["keyvalues"], ["m_iAffected", "weapons_list", "weapons_list_mode"])
        self.assertEqual(contract["list_separator"], ";")
        self.assertEqual(contract["native_drop"], "0x102a8f40")
        self.assertAlmostEqual(contract["drop_delay"], 0.1)
        use = "\n".join(data["wire_writers"]["StripUse"]["instructions"])
        self.assertIn("subl\t$0x1, %eax", use)
        self.assertIn("cmpl\t%ebx, %eax", use)
        call = "\n".join(data["wire_writers"]["StripAllItems"]["instructions"])
        self.assertIn("andb\t$0x1, %dl", call)
        self.assertIn("calll\t0x101fc210", call)
        strip = "\n".join(data["wire_writers"]["RemoveAllItems"]["instructions"])
        self.assertIn("movl\t$0xa, %ebp", strip)
        self.assertIn("calll\t*0x1ac(%eax)", strip)
        self.assertIn("cmpl\t0x1b0(%esi), %eax", strip)
        drop = "\n".join(data["wire_writers"]["NativeItemDrop"]["instructions"])
        self.assertIn("movl\t$0x10250ff0, 0x40(%ecx)", drop)
