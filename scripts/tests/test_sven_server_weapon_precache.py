from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import SOURCE, function


@unittest.skipUnless(shutil.which("clang++"), "clang++ required for precache fixture")
class WeaponPrecache(unittest.TestCase):
    def test_metadata_bounds_and_callback_lifetime(self):
        fixture = r'''
#include <assert.h>
#include <stddef.h>
#include <functional>
#include <memory>
#include <string>
#include <vector>
#define MAX_WEAPONS 64
#define BOOL int
#define FALSE 0
#define FL_KILLME 1
#define at_console 0
#define at_aiconsole 1
struct CBaseEntity;
struct edict_t { bool free=false; int serialnumber=1; CBaseEntity *privateData=nullptr; };
struct Vars { edict_t *owner; int flags=0; };
static std::vector<std::unique_ptr<edict_t>> edicts;
static std::function<void(const char *)> hook;
struct ItemInfo { int iId=1; const char *pszAmmo1="9mm",*pszAmmo2="grenades"; };
static int selectedId=1,removed=0,warnings=0;
static std::vector<std::string> ammo;
static edict_t *created=nullptr;
struct CBaseEntity {
    edict_t *entity;
    Vars vars; Vars *pev=&vars;
    CBaseEntity() {
        edicts.emplace_back(new edict_t); entity=edicts.back().get();
        entity->privateData=this; vars.owner=entity;
    }
    virtual ~CBaseEntity() { entity->privateData=nullptr; entity->free=true; entity->serialnumber++; }
    virtual void Precache() { if(hook) hook("precache"); }
    static CBaseEntity *Instance(Vars *vars) { return vars->owner->privateData; }
};
struct CBasePlayerItem : CBaseEntity {
    static ItemInfo ItemInfoArray[MAX_WEAPONS];
    int GetItemInfo(ItemInfo *info) { info->iId=selectedId; if(hook) hook("info"); return 1; }
};
ItemInfo CBasePlayerItem::ItemInfoArray[MAX_WEAPONS];
static void AddAmmoNameToAmmoRegistry(const char *name) { ammo.emplace_back(name); }
static void ALERT(int,const char *,...) { warnings++; }
static const char *ALLOC_STRING(const char *value) { return value; }
static edict_t *Create(const char *) { auto item=new CBasePlayerItem; created=item->entity; return created; }
static bool UTIL_IsValidEntity(edict_t *entity) {
    return entity && !entity->free && entity->privateData && !(entity->privateData->pev->flags&FL_KILLME);
}
#define CREATE_NAMED_ENTITY Create
#define FNullEnt(entity) (!(entity))
#define VARS(entity) ((entity)->privateData->pev)
#define ENT(vars) ((vars)->owner)
#define GET_PRIVATE(entity) ((entity) ? (entity)->privateData : nullptr)
static void REMOVE_ENTITY(edict_t *entity) { removed++; delete entity->privateData; }
'''
        header = (SOURCE / "dlls/cbase.h").read_text()
        base = (SOURCE / "dlls/cbase.cpp").read_text()
        start = header.index("class EHANDLE\n")
        fixture += header[start:header.index("\n};", start) + 3] + "\n"
        for signature in ("edict_t *EHANDLE::Get(", "edict_t *EHANDLE::Set(",
                          "EHANDLE::operator CBaseEntity *()", "CBaseEntity *EHANDLE::operator = (",
                          "EHANDLE::operator int ()", "CBaseEntity * EHANDLE::operator -> ()"):
            fixture += function(base, signature) + "\n"
        fixture += function((SOURCE / "dlls/weapons.cpp").read_text(), "void UTIL_PrecacheOtherWeapon(")
        fixture += r'''
int main() {
    UTIL_PrecacheOtherWeapon(nullptr); UTIL_PrecacheOtherWeapon(""); assert(!created);
    UTIL_PrecacheOtherWeapon("weapon_fixture"); assert(removed==1 && ammo.size()==2);
    assert(CBasePlayerItem::ItemInfoArray[1].iId==1);
    ammo.clear();
    for(int id: {-1,0,MAX_WEAPONS,2147483647}) {
        selectedId=id; UTIL_PrecacheOtherWeapon("weapon_fixture");
    }
    assert(removed==5 && ammo.empty() && warnings==4);
    selectedId=2;
    for(const char *stage: {"precache","info"}) {
        hook=[&](const char *name) { if(std::string(name)==stage) delete created->privateData; };
        UTIL_PrecacheOtherWeapon("weapon_fixture");
        assert(created->free && removed==5 && ammo.empty());
    }
    hook=nullptr;
}
'''
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "precache.cpp"
            binary = Path(directory) / "precache"
            source.write_text(fixture)
            subprocess.run(["clang++", "-std=c++14", "-fsanitize=address,undefined",
                            "-fno-sanitize-recover=all", str(source), "-o", str(binary)], check=True)
            subprocess.run([str(binary)], check=True)
