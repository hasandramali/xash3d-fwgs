import shutil
import subprocess
import tempfile
from pathlib import Path
import unittest

from test_sven_server_foundations import SOURCE, function


class GiveItem(unittest.TestCase):
    @unittest.skipUnless(shutil.which("clang++"), "clang++ required for item factory fixture")
    def test_actual_give_item_factory_and_callback_lifetime(self):
        player = (SOURCE / "dlls/player.cpp").read_text()
        base = (SOURCE / "dlls/cbase.cpp").read_text()
        header = (SOURCE / "dlls/cbase.h").read_text()
        util = (SOURCE / "dlls/util.cpp").read_text()
        fixture = r'''
#include <assert.h>
#include <string.h>
#include <functional>
#include <memory>
#include <string>
#include <vector>
#define BOOL int
#define TRUE 1
#define FALSE 0
#define FL_KILLME 1073741824
#define SF_NORESPAWN 1073741824
#define at_console 0
struct CBaseEntity;
struct edict_t;
struct Vector { float x=0,y=0,z=0; };
struct entvars_t { edict_t *owner=nullptr; Vector origin; int flags=0,spawnflags=0; };
struct edict_t {
    bool free=false; int serialnumber=1; void *pvPrivateData=nullptr; entvars_t v;
};
static std::vector<std::unique_ptr<edict_t>> slots;
static edict_t *AllocateSlot() {
    slots.emplace_back(new edict_t); edict_t *slot=slots.back().get(); slot->v.owner=slot; return slot;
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
};
struct CBasePlayer : CBaseEntity { void GiveNamedItem(const char *); };
#define ENT(variables) ((variables)->owner)
#define VARS(entity) (&(entity)->v)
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
static std::vector<std::unique_ptr<CBaseEntity>> items;
static std::vector<std::string> names;
static std::vector<edict_t *> touched;
static std::function<void(edict_t *)> createHook,touchHook;
static std::function<int(edict_t *)> spawnHook;
static CBasePlayer *receiver=nullptr;
static edict_t *lastCreated=nullptr;
static int creates=0,spawns=0,removes=0,warnings=0;
static bool failCreate=false;
static int Intern(const char *name) { names.emplace_back(name); return (int)names.size(); }
static void Remove(edict_t *slot) {
    assert(slot && !slot->free); removes++;
    for(auto &item : items) {
        if(item.get()==slot->pvPrivateData) { item.reset(); return; }
    }
    slot->pvPrivateData=nullptr; slot->free=true; slot->serialnumber++;
}
static edict_t *Create(int name) {
    assert(name>0 && name<=(int)names.size() && !names[name-1].empty()); creates++;
    if(failCreate) return nullptr;
    items.emplace_back(new CBaseEntity); edict_t *slot=ENT(items.back()->pev); lastCreated=slot;
    if(createHook) createHook(slot);
    return slot;
}
static int DispatchSpawn(edict_t *slot) {
    assert(slot && !slot->free && slot->pvPrivateData); spawns++;
    assert(slot->v.spawnflags&SF_NORESPAWN);
    assert(slot->v.origin.x==receiver->pev->origin.x && slot->v.origin.y==receiver->pev->origin.y);
    return spawnHook ? spawnHook(slot) : 0;
}
static void DispatchTouch(edict_t *slot,edict_t *player) {
    assert(UTIL_IsValidEntity(slot) && slot->pvPrivateData);
    assert(UTIL_IsValidEntity(player) && player->pvPrivateData==receiver);
    touched.push_back(slot); if(touchHook) touchHook(slot);
}
static bool FNullEnt(edict_t *slot) { return !slot; }
static void ALERT(int,const char *,...) { warnings++; }
#define MAKE_STRING(name) Intern(name)
#define CREATE_NAMED_ENTITY(name) Create(name)
#define REMOVE_ENTITY(entity) Remove(entity)
'''
        fixture += function(player, "void CBasePlayer::GiveNamedItem(") + "\n"
        fixture += r'''
int main(int argc,char **argv) {
    assert(argc==2); std::string which=argv[1];
    receiver=new CBasePlayer; receiver->pev->origin={10,20,30};
    if(which=="normal") {
        receiver->GiveNamedItem("weapon_example");
        assert(creates==1 && spawns==1 && touched.size()==1 && removes==0 && warnings==0);
    } else if(which=="empty") {
        receiver->GiveNamedItem(nullptr); receiver->GiveNamedItem("");
        assert(!creates && !spawns && names.empty());
    } else if(which=="allocation_failed") {
        failCreate=true; receiver->GiveNamedItem("unknown_example");
        assert(creates==1 && !spawns && touched.empty() && warnings==1 && !removes);
    } else if(which=="initial_receiver_invalid") {
        edict_t *slot=ENT(receiver->pev);
        slot->free=true; receiver->GiveNamedItem("weapon_example"); slot->free=false;
        slot->v.flags|=FL_KILLME; receiver->GiveNamedItem("weapon_example"); slot->v.flags=0;
        slot->pvPrivateData=nullptr; receiver->GiveNamedItem("weapon_example"); slot->pvPrivateData=receiver;
        assert(!creates && !spawns && touched.empty());
    } else if(which=="create_receiver_deleted") {
        createHook=[](edict_t *) { delete receiver; receiver=nullptr; };
        receiver->GiveNamedItem("weapon_example");
        assert(!receiver && !spawns && touched.empty() && removes==1 && lastCreated->free);
    } else if(which=="create_freed") {
        createHook=[](edict_t *slot) { Remove(slot); };
        receiver->GiveNamedItem("weapon_example"); assert(!spawns && touched.empty() && removes==1);
    } else if(which=="spawn_rejected") {
        spawnHook=[](edict_t *) { return -1; };
        receiver->GiveNamedItem("weapon_example");
        assert(spawns==1 && touched.empty() && removes==1 && lastCreated->free);
    } else if(which=="spawn_positive") {
        spawnHook=[](edict_t *) { return 1; };
        receiver->GiveNamedItem("weapon_example"); assert(touched.size()==1 && !removes);
    } else if(which=="spawn_deleted") {
        spawnHook=[](edict_t *slot) { Remove(slot); return 0; };
        receiver->GiveNamedItem("weapon_example"); assert(touched.empty() && removes==1);
    } else if(which=="spawn_recycled") {
        spawnHook=[](edict_t *slot) {
            Remove(slot); items.emplace_back(new CBaseEntity(slot)); return 0;
        };
        receiver->GiveNamedItem("weapon_example");
        assert(touched.empty() && removes==1 && !lastCreated->free && lastCreated->pvPrivateData);
    } else if(which=="spawn_item_invalid") {
        spawnHook=[](edict_t *slot) { slot->v.flags|=FL_KILLME; return 0; };
        receiver->GiveNamedItem("weapon_example"); assert(touched.empty() && removes==1);
        spawnHook=[](edict_t *slot) { slot->pvPrivateData=nullptr; return 0; };
        receiver->GiveNamedItem("weapon_example"); assert(touched.empty() && removes==2);
    } else if(which=="spawn_receiver_deleted") {
        spawnHook=[](edict_t *) { delete receiver; receiver=nullptr; return 0; };
        receiver->GiveNamedItem("weapon_example"); assert(!receiver && touched.empty() && removes==1);
    } else if(which=="spawn_receiver_invalid") {
        edict_t *playerSlot=ENT(receiver->pev);
        for(int kind=0;kind<5;kind++) {
            spawnHook=[&](edict_t *) {
                if(kind==0) playerSlot->free=true;
                if(kind==1) playerSlot->serialnumber++;
                if(kind==2) playerSlot->pvPrivateData=nullptr;
                if(kind==3) playerSlot->v.flags|=FL_KILLME;
                if(kind==4) playerSlot->pvPrivateData=items.back().get();
                return 0;
            };
            receiver->GiveNamedItem("weapon_example");
            assert(touched.empty() && removes==kind+1);
            playerSlot->free=false; playerSlot->pvPrivateData=receiver; playerSlot->v.flags=0;
        }
    } else if(which=="touch_deletion") {
        touchHook=[](edict_t *slot) { Remove(slot); delete receiver; receiver=nullptr; };
        receiver->GiveNamedItem("weapon_example"); assert(!receiver && touched.size()==1 && removes==1);
    } else if(which=="nested_give") {
        bool nested=false;
        spawnHook=[&](edict_t *) {
            if(!nested) { nested=true; receiver->GiveNamedItem("weapon_nested_example"); }
            return 0;
        };
        receiver->GiveNamedItem("weapon_example");
        assert(creates==2 && spawns==2 && touched.size()==2 && touched[0]!=touched[1] && !removes);
    } else assert(false);
    delete receiver; receiver=nullptr;
}
'''
        cases = ("normal", "empty", "allocation_failed", "initial_receiver_invalid",
                 "create_receiver_deleted", "create_freed", "spawn_rejected", "spawn_positive",
                 "spawn_deleted", "spawn_recycled", "spawn_item_invalid", "spawn_receiver_deleted",
                 "spawn_receiver_invalid", "touch_deletion", "nested_give")
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "give_item.cpp"
            binary = Path(directory) / "give_item"
            source.write_text(fixture)
            subprocess.run(["clang++", "-std=c++14", "-fsanitize=address,undefined",
                            "-fno-sanitize-recover=all", str(source), "-o", str(binary)], check=True)
            for case in cases:
                with self.subTest(case=case):
                    subprocess.run([str(binary), case], check=True)
