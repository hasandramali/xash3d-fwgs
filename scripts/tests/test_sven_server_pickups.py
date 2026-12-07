import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import SOURCE, SNAPSHOT, function


class Pickups(unittest.TestCase):
    def test_reference_vital_item_contract(self):
        data = json.loads(SNAPSHOT.read_text())
        contract = data["vital_item_contract"]
        self.assertEqual(contract["cap_key"], "healthcap")
        self.assertEqual(contract["health_touch"], "0x101c7530")
        self.assertEqual(contract["battery_touch"], "0x101c7720")
        key = "\n".join(data["wire_writers"]["VitalItemKeyValue"]["instructions"])
        self.assertIn("movl\t%eax, 0x150(%edi)", key)
        health = "\n".join(data["wire_writers"]["HealthKitTouch"]["instructions"])
        self.assertIn("movss\t0x160(%eax), %xmm0", health)
        self.assertIn("movl\t0x150(%esi), %edx", health)
        native = "\n".join(data["wire_writers"]["EntityTakeHealth"]["instructions"])
        self.assertIn("movl\t0x18(%esp), %ecx", native)
        self.assertIn("minss\t%xmm2, %xmm0", native)
        self.assertIn("movss\t%xmm0, 0x160(%eax)", native)
        source = (SOURCE / "dlls/healthkit.cpp").read_text()
        pickup = function(source, "BOOL CHealthKit::MyTouch(")
        self.assertNotIn("Respawn()", pickup)
        self.assertNotIn("UTIL_Remove", pickup)

    @unittest.skipUnless(shutil.which("clang++"), "clang++ required for pickup fixture")
    def test_actual_lifecycle_caps_save_and_models(self):
        items = (SOURCE / "dlls/items.cpp").read_text()
        base = (SOURCE / "dlls/cbase.cpp").read_text()
        header = (SOURCE / "dlls/cbase.h").read_text()
        util = (SOURCE / "dlls/util.cpp").read_text()
        fixture = r'''
#include <cassert>
#include <climits>
#include <cerrno>
#include <cctype>
#include <cstdlib>
#include <cstring>
#include <cstddef>
#include <functional>
#include <map>
#include <memory>
#include <string>
#include <vector>
#define BOOL int
#define TRUE 1
#define FALSE 0
#define FL_KILLME 1073741824
#define EF_NODRAW 128
#define EF_MUZZLEFLASH 2
#define USE_TOGGLE 3
#define GR_ITEM_RESPAWN_YES 5
#define FIELD_INTEGER 1
#define at_aiconsole 0
#define EXPORT
#define FStrEq(first,second) (!strcmp(first,second))
#define STRING(value) (value)
struct CBaseEntity;
struct CItem;
struct CBasePlayer;
struct Vector { float x=0,y=0,z=0; };
struct edict_t;
struct Vars {
    edict_t *owner=nullptr;
    int flags=0,effects=0;
    float nextthink=0;
    Vector origin;
    const char *model=nullptr;
};
struct edict_t { bool free=false; int serialnumber=1; CBaseEntity *pvPrivateData=nullptr; Vars v; };
static std::vector<std::unique_ptr<edict_t>> slots;
static edict_t *AllocateSlot() {
    slots.emplace_back(new edict_t); auto *slot=slots.back().get(); slot->v.owner=slot; return slot;
}
struct TYPEDESCRIPTION { size_t offset; };
#define DEFINE_FIELD(type,field,kind) {offsetof(type,field)}
static int savedCap=0;
struct CSave {
    int WriteFields(const char *,void *object,TYPEDESCRIPTION *fields,int count) {
        assert(count==1); memcpy(&savedCap,(char *)object+fields[0].offset,sizeof(int)); return 1;
    }
};
struct CRestore {
    int ReadFields(const char *,void *object,TYPEDESCRIPTION *fields,int count) {
        assert(count==1); memcpy((char *)object+fields[0].offset,&savedCap,sizeof(int)); return 1;
    }
};
#define IMPLEMENT_SAVERESTORE(type,parent) \
int type::Save(CSave &save) { return parent::Save(save) && save.WriteFields(#type,this,m_SaveData,1); } \
int type::Restore(CRestore &restore) { return parent::Restore(restore) && restore.ReadFields(#type,this,m_SaveData,1); }
struct KeyValueData { const char *szKeyName,*szValue; int fHandled=0; };
static std::map<std::string,int> events;
static std::function<void(const char *,CBaseEntity *)> hook;
static void Record(const char *event,CBaseEntity *entity) { events[event]++; if(hook) hook(event,entity); }
struct CBaseEntity {
    Vars *pev;
    bool touch=true,think=false,saveOK=true;
    CBaseEntity() { auto *slot=AllocateSlot(); pev=&slot->v; slot->pvPrivateData=this; }
    virtual ~CBaseEntity() {
        auto *slot=pev->owner;
        if(slot->pvPrivateData==this) { slot->pvPrivateData=nullptr; slot->free=true; slot->serialnumber++; }
    }
    virtual BOOL IsPlayer() { return FALSE; }
    virtual int Save(CSave &) { return saveOK; }
    virtual int Restore(CRestore &) { return saveOK; }
    virtual void KeyValue(KeyValueData *key) { key->fHandled=FALSE; }
    template<typename Callback> void SetTouch(Callback callback) { touch=static_cast<bool>(callback); }
    void SetTouch(int value) { assert(!value); touch=false; }
    template<typename Callback> void SetThink(Callback callback) { think=static_cast<bool>(callback); }
    void SetThink(int value) { assert(!value); think=false; }
    void SUB_UseTargets(CBaseEntity *,int,float) { Record("targets",this); }
};
struct CBasePlayer : CBaseEntity {
    BOOL IsPlayer() override { Record("isplayer",this); return TRUE; }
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
        fixture += function(util, "BOOL UTIL_ParseInteger(") + "\n"
        fixture += r'''
#include "items.h"
static void UTIL_Remove(CBaseEntity *entity) { assert(!(entity->pev->flags&FL_KILLME)); entity->pev->flags|=FL_KILLME; Record("remove",entity); }
static void UTIL_SetOrigin(Vars *pev,Vector spot) { pev->origin=spot; Record("origin",pev->owner->pvPrivateData); }
static void Sound(CBaseEntity *entity) { Record("sound",entity); }
#define EMIT_SOUND_DYN(...) Sound(this)
static void ALERT(int,const char *,...) { events["warning"]++; }
struct cvar_t { float value=0; } classicCvar;
static bool hasClassic=false;
#define CVAR_GET_POINTER(name) (hasClassic ? &classicCvar : nullptr)
static int gEvilImpulse101=0;
struct Rules {
    bool allow=true,respawn=true;
    BOOL CanHaveItem(CBasePlayer *,CItem *item) { Record("allow",item); return allow; }
    void PlayerGotItem(CBasePlayer *,CItem *item) { Record("got",item); }
    int ItemShouldRespawn(CItem *item) { Record("policy",item); return respawn ? GR_ITEM_RESPAWN_YES : 6; }
    Vector VecItemRespawnSpot(CItem *item) { Record("spot",item); return {4,5,6}; }
    float FlItemRespawnTime(CItem *item) { Record("time",item); return 42; }
} rules;
static auto g_pGameRules=&rules;
struct TestItem : CItem {
    BOOL accepted=TRUE;
    BOOL MyTouch(CBasePlayer *) override { BOOL result=accepted; Record("grant",this); return result; }
};
struct TestVital : CItemVital {
    using CItemVital::PickupModel;
    using CItemVital::m_iHealthCap;
};
'''
        start = items.index("TYPEDESCRIPTION CItemVital::m_SaveData[]")
        fixture += items[start:items.index("\nIMPLEMENT_SAVERESTORE", start)]
        fixture += "\nIMPLEMENT_SAVERESTORE(CItemVital,CItem)\n"
        for signature in ("int CItem::Restore(", "void CItemVital::KeyValue(",
                          "const char *CItemVital::PickupModel(", "void CItem::ItemTouch(",
                          "CBaseEntity* CItem::Respawn(", "void CItem::Materialize("):
            fixture += function(items, signature) + "\n"
        fixture += r'''
int main(int argc,char **argv) {
    assert(argc>=2); std::string mode=argv[1];
    auto *item=new TestItem; auto *player=new CBasePlayer;
    if(mode=="normal") {
        item->ItemTouch(nullptr); CBaseEntity npc; item->ItemTouch(&npc); assert(!events["grant"]);
        item->ItemTouch(player); assert(events["grant"]==1 && events["targets"]==1 && events["got"]==1);
        assert(!item->touch && item->think && item->pev->nextthink==42 && item->pev->origin.x==4);
        item->ItemTouch(player); assert(events["grant"]==1);
        item->Materialize(); assert(item->touch && !item->think && !(item->pev->effects&EF_NODRAW));
        rules.respawn=false; item->ItemTouch(player); assert(events["grant"]==2 && events["remove"]==1);
    } else if(mode=="reject") {
        rules.allow=false; item->ItemTouch(player); item->ItemTouch(player); assert(events["allow"]==2 && !events["grant"]);
        rules.allow=true; item->accepted=FALSE; item->ItemTouch(player); item->ItemTouch(player);
        assert(events["grant"]==2 && !events["targets"]); gEvilImpulse101=1; item->ItemTouch(player); assert(events["remove"]==1);
    } else if(mode=="restore") {
        TestVital vital; KeyValueData key{"healthcap","250",0}; vital.KeyValue(&key);
        assert(key.fHandled && vital.m_iHealthCap==250);
        for(const char *value : {"10oops","2147483648",""}) {
            key.szValue=value; vital.KeyValue(&key); assert(key.fHandled && vital.m_iHealthCap==250);
        }
        key.szValue="-1"; vital.KeyValue(&key); assert(vital.m_iHealthCap==-1);
        CSave save; CRestore restore; assert(vital.Save(save)); vital.m_iHealthCap=0;
        assert(vital.Restore(restore) && vital.m_iHealthCap==-1);
        vital.saveOK=false; assert(!vital.Save(save) && !vital.Restore(restore));
        key.szKeyName="unknown"; vital.KeyValue(&key); assert(!key.fHandled);
        vital.KeyValue(nullptr); key.szKeyName=nullptr; vital.KeyValue(&key); assert(!key.fHandled);
        key.szKeyName="healthcap"; key.szValue=nullptr; vital.KeyValue(&key); assert(!key.fHandled);
        assert(!strcmp(vital.PickupModel("modern","classic"),"modern"));
        hasClassic=true; classicCvar.value=1; assert(!strcmp(vital.PickupModel("modern","classic"),"classic"));
        classicCvar.value=2; assert(!strcmp(vital.PickupModel("modern","classic"),"modern"));
        vital.pev->model="models/custom.mdl"; assert(!strcmp(vital.PickupModel("modern","classic"),"models/custom.mdl"));
        item->ItemTouch(player); assert(events["grant"]==1); assert(item->Restore(restore));
        item->ItemTouch(player); assert(events["grant"]==2);
    } else {
        assert(argc==5); std::string phase=argv[2],subject=argv[3]; int action=atoi(argv[4]); bool hit=false;
        hook=[&](const char *event,CBaseEntity *) {
            if(hit || phase!=event) return; hit=true;
            if(mode=="reentry") { item->ItemTouch(player); return; }
            CBaseEntity *victim=subject=="item" ? (CBaseEntity *)item : player;
            if(action==0) { if(subject=="item") { delete item; item=nullptr; } else { delete player; player=nullptr; } }
            if(action==1) victim->pev->owner->free=true;
            if(action==2) victim->pev->owner->serialnumber++;
            if(action==3) victim->pev->owner->pvPrivateData=nullptr;
            if(action==4) victim->pev->flags|=FL_KILLME;
        };
        item->ItemTouch(player);
        if(phase=="sound" && item) item->Materialize();
        assert(hit);
        if(mode=="reentry") assert(events["grant"]==1);
    }
    hook=nullptr; delete item; delete player;
}
'''
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "pickups.cpp"
            binary = Path(directory) / "pickups"
            source.write_text(fixture)
            subprocess.run(["clang++", "-std=c++14", "-Wno-invalid-offsetof",
                            "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-I", str(SOURCE / "dlls"),
                            str(source), "-o", str(binary)], check=True)
            for mode in ("normal", "reject", "restore"):
                with self.subTest(mode=mode):
                    subprocess.run([str(binary), mode], check=True)
            phases = ("isplayer", "allow", "grant", "targets", "got", "policy", "spot", "origin", "time", "sound")
            for phase in phases:
                with self.subTest(reentry=phase):
                    subprocess.run([str(binary), "reentry", phase, "item", "0"], check=True)
                for subject in ("item", "player"):
                    for action in range(5):
                        with self.subTest(phase=phase, subject=subject, action=action):
                            subprocess.run([str(binary), "lifetime", phase, subject, str(action)], check=True)
