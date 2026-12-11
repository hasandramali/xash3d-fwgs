#include <cassert>
#include <cstring>
#include <strings.h>
#define DLLEXPORT
#define stricmp strcasecmp
#define FALSE 0
#define TRUE 1
enum { MAX_HUD_WEAPONS = 256, MAX_AMMO_TYPES = 256, MAX_WEAPON_SLOTS = 10 };
enum { WEAPON_FLAGS_DUALWIELD = 32, WEAPON_STATE_DUALWIELD = 1, WEAPON_FLAGS_SELECTONEMPTY = 1 };
typedef int AMMO;
typedef int HSPRITE;
typedef int qboolean;
struct wrect_t {};
struct WEAPON
{
    int iId, iSlot, iSlotPos, iGridPos, iClip, iClip2, iAmmoType, iAmmo2Type, iMax1, iFlags, iState;
    bool bStockSlot;
};
struct weapon_data_t { int m_iId, m_iClip; };
ACTUAL_RESOURCE
WeaponsResource gWR;
WEAPON *gpActiveSel, *gpLastSel;
int g_bSvenLocalWeapons;
void WeaponsResource::LoadWeaponSprites(WEAPON *) {}
ACTUAL_SLOTS
ACTUAL_METHODS
void CheckUnique(WEAPON *weapon)
{
    int matches = 0;
    for (int row = 0; row < MAX_WEAPON_SLOTS; ++row)
        for (int position = 0; position < MAX_WEAPON_POSITIONS; ++position)
            matches += gWR.GetWeaponSlot(row, position) == weapon;
    assert(matches == 1 && weapon->iGridPos >= 0);
}
void CheckSelectable(WEAPON *weapon)
{
    CheckUnique(weapon);
    WEAPON *entry = gWR.GetFirstPos(weapon->iSlot);
    for (int visited = 0; entry && visited < MAX_WEAPON_POSITIONS; ++visited)
    {
        if (entry == weapon)
            return;
        entry = gWR.GetNextActivePos(weapon->iSlot, WeaponsResource::GridPos(entry));
    }
    assert(false);
}
int main()
{
    gWR.Init();
    weapon_data_t records[MAX_HUD_WEAPONS] = {};
    WEAPON medkit = {};
    medkit.iId = 18;
    medkit.iMax1 = -1;
    medkit.bStockSlot = GetStockWeaponSlot("weapon_medkit", &medkit.iSlot, &medkit.iSlotPos);
    assert(medkit.iSlot == 0 && medkit.iSlotPos == 2);
    WEAPON custom = {};
    custom.iId = 112;
    custom.iSlot = 0;
    custom.iSlotPos = 2;
    custom.iMax1 = -1;
    gWR.AddWeapon(&medkit);
    gWR.AddWeapon(&custom);
    records[18].m_iId = 18;
    records[112].m_iId = 112;
    for (int refresh = 0; refresh < 100; ++refresh)
    {
        if (refresh % 2 == 0)
        {
            gWR.AddWeapon(&medkit);
            gWR.AddWeapon(&custom);
        }
        HUD_SvenWeaponData(records, MAX_HUD_WEAPONS);
        CheckSelectable(gWR.GetWeapon(18));
        CheckSelectable(gWR.GetWeapon(112));
    }
    WEAPON secondCustom = custom;
    secondCustom.iId = 113;
    gWR.AddWeapon(&secondCustom);
    records[113].m_iId = 113;
    HUD_SvenWeaponData(records, MAX_HUD_WEAPONS);
    CheckSelectable(gWR.GetWeapon(113));
    CheckSelectable(gWR.GetWeapon(112));
    gpActiveSel = gpLastSel = gWR.GetWeapon(112);
    records[112].m_iId = 0;
    HUD_SvenWeaponData(records, MAX_HUD_WEAPONS);
    assert(gWR.GetWeapon(112)->iGridPos == -1 && !gpActiveSel && !gpLastSel);
    CheckSelectable(gWR.GetWeapon(113));
    records[112].m_iId = 112;
    HUD_SvenWeaponData(records, MAX_HUD_WEAPONS);
    CheckSelectable(gWR.GetWeapon(112));
    custom.iSlot = 3;
    custom.iSlotPos = 4;
    gWR.AddWeapon(&custom);
    HUD_SvenWeaponData(records, MAX_HUD_WEAPONS);
    CheckSelectable(gWR.GetWeapon(112));
    assert(gWR.GetWeaponSlot(3, 4) == gWR.GetWeapon(112));
    std::memset(records, 0, sizeof(records));
    HUD_SvenWeaponData(records, MAX_HUD_WEAPONS);
    assert(gWR.GetWeapon(18)->iGridPos == -1 && gWR.GetWeapon(112)->iGridPos == -1);
    assert(gWR.GetWeapon(113)->iGridPos == -1);
    gWR.Reset();
    custom.iSlot = medkit.iSlot;
    custom.iSlotPos = medkit.iSlotPos;
    gWR.AddWeapon(&medkit);
    gWR.AddWeapon(&custom);
    gWR.PickupWeapon(gWR.GetWeapon(112));
    gWR.PickupWeapon(gWR.GetWeapon(18));
    CheckSelectable(gWR.GetWeapon(18));
    CheckSelectable(gWR.GetWeapon(112));
    gWR.Init();
    for (int id = 1; id <= MAX_WEAPON_POSITIONS + 1; ++id)
    {
        WEAPON entry = {};
        entry.iId = id;
        entry.iMax1 = -1;
        gWR.AddWeapon(&entry);
        gWR.PickupWeapon(gWR.GetWeapon(id));
        if (id <= MAX_WEAPON_POSITIONS)
            CheckSelectable(gWR.GetWeapon(id));
        else
            assert(gWR.GetWeapon(id)->iGridPos == -1);
    }
    gWR.DropWeapon(gWR.GetWeapon(1));
    gWR.PickupWeapon(gWR.GetWeapon(MAX_WEAPON_POSITIONS + 1));
    CheckSelectable(gWR.GetWeapon(MAX_WEAPON_POSITIONS + 1));
    return 0;
}
