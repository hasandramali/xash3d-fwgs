/*
cl_game.c - client dll interaction
Copyright (C) 2008 Uncle Mike

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.
*/

#if XASH_SDL == 2
#include <SDL.h> // SDL_GetWindowPosition
#elif XASH_SDL == 3
#include <SDL3/SDL.h> // SDL_GetWindowPosition
#endif // XASH_SDL

#include "common.h"
#include "client.h"
#include "const.h"
#include "triangleapi.h"
#include "r_studioint.h"
#include "mod_local.h"
#include "r_efx.h"
#include "demo_api.h"
#include "ivoicetweak.h"
#include "pm_local.h"
#include "cl_tent.h"
#include "input.h"
#include "shake.h"
#include "sprite.h"
#include "library.h"
#include "vgui_draw.h"
#include "sound.h"		// SND_STOP_LOOPING
#include "platform/platform.h"

#define MAX_LINELENGTH	80
#define TEXT_MSGNAME	"TextMessage"

// how SDL2 appears in dependency lists of Valve's game libraries
#if XASH_WIN32
#define CLIENT_SDL2_LIBRARY "SDL2.dll"
#elif XASH_APPLE
#define CLIENT_SDL2_LIBRARY "libSDL2-2.0.0.dylib"
#else
#define CLIENT_SDL2_LIBRARY "libSDL2-2.0.so.0"
#endif

static char cl_textbuffer[MAX_TEXTCHANNELS][2048];
client_textmessage_t cl_textmessage[MAX_TEXTCHANNELS] =
{
{ .pName = "TextMessage0", .pMessage = cl_textbuffer[0] },
{ .pName = "TextMessage1", .pMessage = cl_textbuffer[1] },
{ .pName = "TextMessage2", .pMessage = cl_textbuffer[2] },
{ .pName = "TextMessage3", .pMessage = cl_textbuffer[3] },
{ .pName = "TextMessage4", .pMessage = cl_textbuffer[4] },
{ .pName = "TextMessage5", .pMessage = cl_textbuffer[5] },
{ .pName = "TextMessage6", .pMessage = cl_textbuffer[6] },
{ .pName = "TextMessage7", .pMessage = cl_textbuffer[7] },
};

#define CL_WEAPONLISTFIX_DEFAULT_SLOTS 6

// Fixed inventory rows for stock weapons (requested): these always land on
// the listed row (0-based) instead of round-robin. Unknown weapons keep the
// round-robin behavior below. Matched by class name, case-insensitive; ids
// vary per server/mod so names are the stable key.
typedef struct { const char *name; int row; } weaponlistfix_fixedslot_t;
static const weaponlistfix_fixedslot_t CL_WEAPONLISTFIX_FIXED_SLOTS[] =
{
	{ "weapon_crowbar", 0 }, { "weapon_pipewrench", 0 }, { "weapon_medkit", 0 },
	{ "weapon_knife", 0 }, { "weapon_grapple", 0 },
	{ "weapon_9mmhandgun", 1 }, { "weapon_357", 1 }, { "weapon_eagle", 1 },
	{ "weapon_uzi", 1 },
	{ "weapon_9mmAR", 2 }, { "weapon_shotgun", 2 }, { "weapon_crossbow", 2 },
	{ "weapon_m16", 2 },
	{ "weapon_rpg", 3 }, { "weapon_gauss", 3 }, { "weapon_egon", 3 },
	{ "weapon_hornetgun", 3 },
	{ "weapon_handgrenade", 4 }, { "weapon_satchel", 4 }, { "weapon_tripmine", 4 },
	{ "weapon_snark", 4 },
	{ "weapon_sniperrifle", 5 }, { "weapon_m249", 5 }, { "weapon_sporelauncher", 5 },
	{ "weapon_displacer", 5 },
};

// Fixed row lookup: row = table row, pos = order among same-row fixed
// entries (keeps slot_pos distinct so nav cycling/sorting stay defined).
static qboolean CL_WeaponListFix_FixedRow( const char *name, int *row, int *pos )
{
	int count = sizeof( CL_WEAPONLISTFIX_FIXED_SLOTS ) / sizeof( CL_WEAPONLISTFIX_FIXED_SLOTS[0] );
	int found = -1, p = 0, i;

	if( COM_StringEmpty( name ))
		return false;
	for( i = 0; i < count; i++ )
	{
		if( !Q_stricmp( CL_WEAPONLISTFIX_FIXED_SLOTS[i].name, name ))
		{
			found = i;
			break;
		}
	}
	if( found < 0 )
		return false;
	for( i = 0; i < found; i++ )
	{
		if( CL_WEAPONLISTFIX_FIXED_SLOTS[i].row == CL_WEAPONLISTFIX_FIXED_SLOTS[found].row )
			p++;
	}
	if( row ) *row = CL_WEAPONLISTFIX_FIXED_SLOTS[found].row;
	if( pos ) *pos = p;
	return true;
}
#define CL_WEAPONLISTFIX_MENU_LIFETIME 1.5f
#define CL_WEAPONLISTFIX_PENDING_TIMEOUT 3.0f
#define CL_WEAPONLISTFIX_ATTACK_REMOVAL_WINDOW 1.0f
#define CL_WEAPONLISTFIX_DROP_TIMEOUT 1.0f
#define CL_WEAPONLISTFIX_DROP_COOLDOWN 0.5
#define CL_WEAPONLISTFIX_SELECTONEMPTY BIT( 0 )
#define CL_WEAPONLISTFIX_EXHAUSTIBLE BIT( 4 )
#define CL_WEAPONLISTFIX_HIDEHUD_WEAPONS BIT( 0 )
#define CL_WEAPONLISTFIX_HIDEHUD_ALL BIT( 2 )

cl_weaponlistfix_t cl_weaponlistfix_state;

static int CL_WeaponListFix_CompareWeapons( const void *a, const void *b );
static cl_weaponlistfix_weapon_t *CL_WeaponListFix_GetWeapon( int id );
static qboolean CL_WeaponListFix_HasWeapon( const cl_weaponlistfix_weapon_t *weapon );

static const dllfunc_t cdll_exports[] =
{
{ "Initialize", (void **)&clgame.dllFuncs.pfnInitialize },
{ "HUD_VidInit", (void **)&clgame.dllFuncs.pfnVidInit },
{ "HUD_Init", (void **)&clgame.dllFuncs.pfnInit },
{ "HUD_Shutdown", (void **)&clgame.dllFuncs.pfnShutdown },
{ "HUD_Redraw", (void **)&clgame.dllFuncs.pfnRedraw },
{ "HUD_UpdateClientData", (void **)&clgame.dllFuncs.pfnUpdateClientData },
{ "HUD_Reset", (void **)&clgame.dllFuncs.pfnReset },
{ "HUD_PlayerMove", (void **)&clgame.dllFuncs.pfnPlayerMove },
{ "HUD_PlayerMoveInit", (void **)&clgame.dllFuncs.pfnPlayerMoveInit },
{ "HUD_PlayerMoveTexture", (void **)&clgame.dllFuncs.pfnPlayerMoveTexture },
{ "HUD_ConnectionlessPacket", (void **)&clgame.dllFuncs.pfnConnectionlessPacket },
{ "HUD_GetHullBounds", (void **)&clgame.dllFuncs.pfnGetHullBounds },
{ "HUD_Frame", (void **)&clgame.dllFuncs.pfnFrame },
{ "HUD_PostRunCmd", (void **)&clgame.dllFuncs.pfnPostRunCmd },
{ "HUD_Key_Event", (void **)&clgame.dllFuncs.pfnKey_Event },
{ "HUD_AddEntity", (void **)&clgame.dllFuncs.pfnAddEntity },
{ "HUD_CreateEntities", (void **)&clgame.dllFuncs.pfnCreateEntities },
{ "HUD_StudioEvent", (void **)&clgame.dllFuncs.pfnStudioEvent },
{ "HUD_TxferLocalOverrides", (void **)&clgame.dllFuncs.pfnTxferLocalOverrides },
{ "HUD_ProcessPlayerState", (void **)&clgame.dllFuncs.pfnProcessPlayerState },
{ "HUD_TxferPredictionData", (void **)&clgame.dllFuncs.pfnTxferPredictionData },
{ "HUD_TempEntUpdate", (void **)&clgame.dllFuncs.pfnTempEntUpdate },
{ "HUD_DrawNormalTriangles", (void **)&clgame.dllFuncs.pfnDrawNormalTriangles },
{ "HUD_DrawTransparentTriangles", (void **)&clgame.dllFuncs.pfnDrawTransparentTriangles },
{ "HUD_GetUserEntity", (void **)&clgame.dllFuncs.pfnGetUserEntity },
{ "Demo_ReadBuffer", (void **)&clgame.dllFuncs.pfnDemo_ReadBuffer },
{ "CAM_Think", (void **)&clgame.dllFuncs.CAM_Think },
{ "CL_IsThirdPerson", (void **)&clgame.dllFuncs.CL_IsThirdPerson },
{ "CL_CameraOffset", (void **)&clgame.dllFuncs.CL_CameraOffset },	// unused callback. Now camera code is completely moved to the user area
{ "CL_CreateMove", (void **)&clgame.dllFuncs.CL_CreateMove },
{ "IN_ActivateMouse", (void **)&clgame.dllFuncs.IN_ActivateMouse },
{ "IN_DeactivateMouse", (void **)&clgame.dllFuncs.IN_DeactivateMouse },
{ "IN_MouseEvent", (void **)&clgame.dllFuncs.IN_MouseEvent },
{ "IN_Accumulate", (void **)&clgame.dllFuncs.IN_Accumulate },
{ "IN_ClearStates", (void **)&clgame.dllFuncs.IN_ClearStates },
{ "V_CalcRefdef", (void **)&clgame.dllFuncs.pfnCalcRefdef },
{ "KB_Find", (void **)&clgame.dllFuncs.KB_Find },
};

// optional exports
static const dllfunc_t cdll_new_exports[] = 	// allowed only in SDK 2.3 and higher
{
{ "HUD_GetStudioModelInterface", (void **)&clgame.dllFuncs.pfnGetStudioModelInterface },
{ "HUD_DirectorMessage", (void **)&clgame.dllFuncs.pfnDirectorMessage },
{ "HUD_VoiceStatus", (void **)&clgame.dllFuncs.pfnVoiceStatus },
{ "HUD_ChatInputPosition", (void **)&clgame.dllFuncs.pfnChatInputPosition },
{ "HUD_GetRenderInterface", (void **)&clgame.dllFuncs.pfnGetRenderInterface },	// Xash3D ext
{ "HUD_ClipMoveToEntity", (void **)&clgame.dllFuncs.pfnClipMoveToEntity },	// Xash3D ext
{ "HUD_SvenWeaponData", (void **)&clgame.dllFuncs.pfnSvenWeaponData },	// Sven cl_lw 1 inventory
{ "HUD_ResetWeaponPrediction", (void **)&clgame.dllFuncs.pfnResetWeaponPrediction },
{ "IN_ClientTouchEvent", (void **)&clgame.dllFuncs.pfnTouchEvent}, // Xash3D FWGS ext
{ "IN_ClientMoveEvent", (void **)&clgame.dllFuncs.pfnMoveEvent}, // Xash3D FWGS ext
{ "IN_ClientLookEvent", (void **)&clgame.dllFuncs.pfnLookEvent}, // Xash3D FWGS ext
{ "HUD_GetSoundInterface", (void **)&clgame.dllFuncs.pfnGetSoundInterface },	// Xash3D FWGS ext
{ "Voice_StartChannel", (void **)&clgame.dllFuncs.pfnVoice_StartChannel }, // Xash3D FWGS ext
};

static void pfnSPR_DrawHoles( int frame, int x, int y, const wrect_t *prc );
static void GAME_EXPORT CL_FillRGBABlend( int x, int y, int w, int h, int r, int g, int b, int a );

typedef struct
{
	const byte *data;
	int size;
	int pos;
} cl_weaponlistfix_msg_t;

static void CL_WeaponListFix_MsgInit( cl_weaponlistfix_msg_t *msg, const void *data, int size )
{
	msg->data = data;
	msg->size = size;
	msg->pos = 0;
}

static int CL_WeaponListFix_ReadByte( cl_weaponlistfix_msg_t *msg )
{
	if( msg->pos >= msg->size )
		return 0;
	return msg->data[msg->pos++];
}

static int CL_WeaponListFix_ReadChar( cl_weaponlistfix_msg_t *msg )
{
	return (signed char)CL_WeaponListFix_ReadByte( msg );
}

static int CL_WeaponListFix_ReadShort( cl_weaponlistfix_msg_t *msg )
{
	unsigned int val;

	if( msg->pos + 2 > msg->size )
		return 0;

	val = (unsigned int)msg->data[msg->pos];
	val |= (unsigned int)msg->data[msg->pos + 1] << 8;
	msg->pos += 2;

	return (short)val;
}

static int CL_WeaponListFix_ReadLong( cl_weaponlistfix_msg_t *msg )
{
	unsigned int val;

	if( msg->pos + 4 > msg->size )
		return 0;

	val = (unsigned int)msg->data[msg->pos];
	val |= (unsigned int)msg->data[msg->pos + 1] << 8;
	val |= (unsigned int)msg->data[msg->pos + 2] << 16;
	val |= (unsigned int)msg->data[msg->pos + 3] << 24;
	msg->pos += 4;

	return (int)val;
}

static const char *CL_WeaponListFix_ReadString( cl_weaponlistfix_msg_t *msg, char *buffer, size_t size )
{
	size_t i = 0;

	if( !size )
		return buffer;

	while( msg->pos < msg->size )
	{
		char c = msg->data[msg->pos++];

		if( !c )
			break;
		if( i + 1 < size )
			buffer[i++] = c;
	}

	buffer[i] = '\0';
	return buffer;
}

static int CL_WeaponListFix_GetRealSlotRange( void )
{
	int i, max_slot = 0;

	for( i = 0; i < cl_weaponlistfix_state.count; i++ )
	{
		cl_weaponlistfix_weapon_t *weapon = CL_WeaponListFix_GetWeapon( cl_weaponlistfix_state.order[i] );
		if( weapon && weapon->slot > max_slot )
			max_slot = weapon->slot;
	}

	return max_slot + 1;
}

static int CL_WeaponListFix_TopFixedRow( void )
{
	int top = -1, i;

	// Highest fixed row among OWNED weapons; only those need visible rows.
	for( i = 0; i < cl_weaponlistfix_state.count; i++ )
	{
		cl_weaponlistfix_weapon_t *weapon = CL_WeaponListFix_GetWeapon( cl_weaponlistfix_state.order[i] );
		int row, pos;

		if( !weapon || !CL_WeaponListFix_HasWeapon( weapon ))
			continue;
		if( CL_WeaponListFix_FixedRow( weapon->name, &row, &pos ) && row > top )
			top = row;
	}
	return top;
}

static int CL_WeaponListFix_GetSlotCount( void )
{
	int real_range = CL_WeaponListFix_GetRealSlotRange();
	int count;

	if( real_range <= 0 )
		count = CL_WEAPONLISTFIX_DEFAULT_SLOTS;
	// Sven Co-op's WeaponList uses a tall 9-row layout; squeeze it (and any
	// other over-tall layout) into the compact 6-row HUD.
	else if( real_range > CL_WEAPONLISTFIX_DEFAULT_SLOTS )
		count = CL_WEAPONLISTFIX_DEFAULT_SLOTS;
	else count = real_range;

	// Fixed rows live on rows 0..5: never hide a row that owns weapons
	// (matters on modded servers whose wire slots sit below our rows).
	if( CL_WeaponListFix_TopFixedRow() + 1 > count )
		count = CL_WeaponListFix_TopFixedRow() + 1;

	return count;
}

static qboolean CL_WeaponListFix_GetLayout( const cl_weaponlistfix_weapon_t *weapon, int *slot, int *slot_pos )
{
	int slot_count;

	if( !weapon || !weapon->valid || weapon->order_index < 0 )
		return false;

	// Fixed rows for stock weapons first; everything else keeps the
	// round-robin distribution below.
	{
		int fixed_row, fixed_pos;

		if( CL_WeaponListFix_FixedRow( weapon->name, &fixed_row, &fixed_pos ))
		{
			if( slot ) *slot = fixed_row;
			if( slot_pos ) *slot_pos = fixed_pos;
			return true;
		}
	}

	// Distribute round-robin by arrival order (like upstream master), NOT by
	// server slot: Sven's tall 0..9 layout has gaps (no weapons at 4,6,7,8),
	// so slot-following left rows 4&5 empty. Round-robin fills every row
	// whenever enough weapons exist.
	slot_count = CL_WeaponListFix_GetSlotCount();

	if( slot )
		*slot = weapon->order_index % slot_count;
	if( slot_pos )
		*slot_pos = weapon->order_index / slot_count;

	return true;
}

// Last pickup rows for the client HUD notifier ("[3] weapon_famas").
// The client snapshots rows on pickup (with a lazy draw fallback), so the
// engine (the layout authority) publishes id->row pairs here on every
// pickup: "id:row id:row ..." (newest last, capped). Rows are looked up
// by weapon id, which survives WeaponList renames (auto weapon_<id> ->
// real class name). Stale on slot-count redistribution, but fixed-table
// weapons (the common case) never move, and new pickups refresh the rest.
#define WL_PICKUP_ROWS_MAX 4
static int wl_pickup_hist_ids[WL_PICKUP_ROWS_MAX];
static int wl_pickup_hist_rows[WL_PICKUP_ROWS_MAX];
static int wl_pickup_hist_count = 0;

static void CL_WeaponListFix_ClearPickupRows( void )
{
	wl_pickup_hist_count = 0;
	Cvar_Set( "wl_pickup_rows", "" );
}

static void CL_WeaponListFix_NotePickupRow( int id )
{
	cl_weaponlistfix_weapon_t *weapon = CL_WeaponListFix_GetWeapon( id );
	int row, pos, i;
	char buf[64];

	if( !weapon || !CL_WeaponListFix_GetLayout( weapon, &row, &pos ))
		return;
	if( row < 0 )
		row = 0;
	if( row >= CL_WEAPONLISTFIX_DEFAULT_SLOTS )
		row = CL_WEAPONLISTFIX_DEFAULT_SLOTS - 1;

	for( i = 0; i < wl_pickup_hist_count; i++ )
	{
		if( wl_pickup_hist_ids[i] == id )
			break;
	}
	if( i < wl_pickup_hist_count )
	{
		memmove( wl_pickup_hist_ids + i, wl_pickup_hist_ids + i + 1,
			( wl_pickup_hist_count - i - 1 ) * sizeof( wl_pickup_hist_ids[0] ));
		memmove( wl_pickup_hist_rows + i, wl_pickup_hist_rows + i + 1,
			( wl_pickup_hist_count - i - 1 ) * sizeof( wl_pickup_hist_rows[0] ));
		i = wl_pickup_hist_count - 1;
	}
	else
	{
		if( wl_pickup_hist_count >= WL_PICKUP_ROWS_MAX )
		{
			memmove( wl_pickup_hist_ids, wl_pickup_hist_ids + 1, sizeof( wl_pickup_hist_ids ) - sizeof( wl_pickup_hist_ids[0] ));
			memmove( wl_pickup_hist_rows, wl_pickup_hist_rows + 1, sizeof( wl_pickup_hist_rows ) - sizeof( wl_pickup_hist_rows[0] ));
			i = WL_PICKUP_ROWS_MAX - 1;
		}
		else i = wl_pickup_hist_count++;
	}
	wl_pickup_hist_ids[i] = id;
	wl_pickup_hist_rows[i] = row;

	buf[0] = 0;
	for( i = 0; i < wl_pickup_hist_count; i++ )
		Q_snprintf( buf + Q_strlen( buf ), sizeof( buf ) - Q_strlen( buf ), "%s%d:%d", i ? " " : "", wl_pickup_hist_ids[i], wl_pickup_hist_rows[i] );
	Cvar_Set( "wl_pickup_rows", buf );
}

static qboolean CL_WeaponListFix_IsUsefulWeapon( const char *name, int id )
{
	if( id <= 0 || id >= CL_WEAPONLISTFIX_MAX_WEAPONS )
		return false;
	if( COM_StringEmpty( name ))
		return false;
	if( !Q_stricmp( name, "weapon_suit" ))
		return false;
	return true;
}

static cl_weaponlistfix_weapon_t *CL_WeaponListFix_GetWeapon( int id )
{
	if( id < 0 || id >= CL_WEAPONLISTFIX_MAX_WEAPONS )
		return NULL;
	if( !cl_weaponlistfix_state.weapons[id].valid )
		return NULL;
	return &cl_weaponlistfix_state.weapons[id];
}

static qboolean CL_WeaponListFix_HasWeapon( const cl_weaponlistfix_weapon_t *weapon )
{
	if( !weapon || !weapon->valid )
		return false;
	if( cl_weaponlistfix_state.drop_pending == weapon->id )
		return false;
	if( cl_weaponlistfix_state.active_weapon == weapon->id )
		return true;
	// Sven Co-op's server.dll never fills clientdata.weapons (binary-verified:
	// zero writes in ReHLDS_Sven — the field stays 0 on the wire), so the
	// bitmask below is always empty on Sven and only the active weapon showed
	// in the inventory. owned_hint (set by CurWeapon/WeapPickup) is the
	// authoritative Sven ownership signal for every id.
	if( weapon->owned_hint )
		return true;
	return false;
}

static void CL_WeaponListFix_AddUnknownWeapon( int id )
{
	cl_weaponlistfix_weapon_t *weapon;
	char name[64];

	if( id <= 0 || id >= CL_WEAPONLISTFIX_MAX_WEAPONS )
		return;
	if( cl_weaponlistfix_state.weapons[id].valid )
		return;
	if( cl_weaponlistfix_state.count >= CL_WEAPONLISTFIX_MAX_WEAPONS )
		return;

	// Generate weapon name based on ID
	Q_snprintf( name, sizeof( name ), "weapon_%d", id );

	weapon = &cl_weaponlistfix_state.weapons[id];
	weapon->valid = true;
	weapon->id = id;
	weapon->slot = -1;
	weapon->slot_pos = -1;
	weapon->ammo1 = -1;
	weapon->max1 = -1;
	weapon->ammo2 = -1;
	weapon->max2 = -1;
	weapon->flags = 0;
	weapon->owned_hint = false;
	weapon->clip = 0;
	weapon->order_index = cl_weaponlistfix_state.count;
	cl_weaponlistfix_state.order[cl_weaponlistfix_state.count++] = id;
	Q_strncpy( weapon->name, name, sizeof( weapon->name ));

	// sort weapons by slot and pos for better navigation
	qsort( cl_weaponlistfix_state.order, cl_weaponlistfix_state.count, sizeof( int ), CL_WeaponListFix_CompareWeapons );
}

static void CL_WeaponListFix_ForgetWeapon( int id )
{
	cl_weaponlistfix_weapon_t *weapon = CL_WeaponListFix_GetWeapon( id );
	if( !weapon )
		return;
	weapon->owned_hint = false;
	weapon->removed_hint = true;
	weapon->exhausted_hint = false;
	weapon->ammo_confirmed = false;
	weapon->ammo_recoverable = false;
	if( cl_weaponlistfix_state.drop_pending == id )
	{
		cl_weaponlistfix_state.drop_pending = 0;
		cl_weaponlistfix_state.drop_pending_active = false;
	}
	if( cl_weaponlistfix_state.attack_pending == id )
		cl_weaponlistfix_state.attack_pending = 0;
	if( cl_weaponlistfix_state.retire_pending == id )
		cl_weaponlistfix_state.retire_pending = 0;
	if( cl_weaponlistfix_state.active_weapon == id )
		cl_weaponlistfix_state.active_weapon = -1;
	if( cl_weaponlistfix_state.selected_weapon == id )
		cl_weaponlistfix_state.selected_weapon = -1;
	if( cl_weaponlistfix_state.select_pending == id )
		cl_weaponlistfix_state.select_pending = 0;
}

static void CL_WeaponListFix_ConfirmDrop( int id )
{
	int pending = cl_weaponlistfix_state.drop_pending;
	if( !pending || pending == id )
		return;
	cl_weaponlistfix_state.drop_pending = 0;
	cl_weaponlistfix_state.drop_pending_active = false;
	cl_weaponlistfix_state.drop_command_time = cl.time;
	if( Cvar_VariableInteger( "cl_goldsrc_debug" ) >= 1 )
		Con_DPrintf( "CL_WeaponListFix: drop transition id=%d next=%d\n", pending, id );
	cl_weaponlistfix_weapon_t *weapon = CL_WeaponListFix_GetWeapon( pending );
	CL_WeaponListFix_ForgetWeapon( pending );
	if( weapon )
		weapon->ammo_recoverable = ( weapon->flags & CL_WEAPONLISTFIX_EXHAUSTIBLE ) != 0;
}

static void CL_WeaponListFix_ConfirmAlternateAction( int id )
{
	int pending = cl_weaponlistfix_state.alt_pending;
	float elapsed = cl.time - cl_weaponlistfix_state.alt_pending_time;
	if( !pending )
		return;
	if( cl_weaponlistfix_state.weapondata_valid || elapsed < 0
		|| elapsed > CL_WEAPONLISTFIX_PENDING_TIMEOUT )
		cl_weaponlistfix_state.alt_pending = 0;
	else if( id != pending )
	{
		CL_WeaponListFix_ForgetWeapon( pending );
		cl_weaponlistfix_state.alt_pending = 0;
	}
}

static void CL_WeaponListFix_ConfirmRetirement( int id )
{
	int pending = cl_weaponlistfix_state.attack_pending;
	float elapsed = cl.time - cl_weaponlistfix_state.attack_pending_time;
	if( pending && id != pending )
	{
		if( !cl_weaponlistfix_state.weapondata_valid && elapsed >= 0
			&& elapsed <= CL_WEAPONLISTFIX_PENDING_TIMEOUT )
		{
			cl_weaponlistfix_state.retire_pending = pending;
			cl_weaponlistfix_state.retire_pending_time = cl.time;
		}
		cl_weaponlistfix_state.attack_pending = 0;
	}
	if( id != cl_weaponlistfix_state.active_weapon )
		cl_weaponlistfix_state.attack_block_until = 0;
}

static void CL_WeaponListFix_CancelRetirement( void )
{
	cl_weaponlistfix_state.attack_pending = 0;
	cl_weaponlistfix_state.retire_pending = 0;
	cl_weaponlistfix_state.attack_block_until = cl.time + CL_WEAPONLISTFIX_PENDING_TIMEOUT;
}

static qboolean CL_WeaponListFix_KnownEmpty( const cl_weaponlistfix_weapon_t *weapon )
{
	if( weapon->clip > 0 || weapon->ammo > 0 || weapon->ammo1 < 0
		|| weapon->ammo1 >= ARRAYSIZE( cl_weaponlistfix_state.ammo_counts )
		|| !cl_weaponlistfix_state.ammo_valid[weapon->ammo1]
		|| cl_weaponlistfix_state.ammo_counts[weapon->ammo1] != 0 )
		return false;
	return weapon->ammo2 < 0 || ( weapon->ammo2 < ARRAYSIZE( cl_weaponlistfix_state.ammo_counts )
		&& cl_weaponlistfix_state.ammo_valid[weapon->ammo2]
		&& cl_weaponlistfix_state.ammo_counts[weapon->ammo2] == 0 );
}

static void CL_WeaponListFix_PruneExhaustedWeapons( void )
{
	if( cl_weaponlistfix_state.weapondata_valid )
		return;
	for( int id = 1; id < CL_WEAPONLISTFIX_MAX_WEAPONS; id++ )
	{
		cl_weaponlistfix_weapon_t *weapon = CL_WeaponListFix_GetWeapon( id );
		if( !weapon || !weapon->owned_hint || !weapon->exhausted_hint
			|| !( weapon->flags & CL_WEAPONLISTFIX_EXHAUSTIBLE )
			|| !CL_WeaponListFix_KnownEmpty( weapon ))
			continue;
		if( ( weapon->flags & CL_WEAPONLISTFIX_SELECTONEMPTY )
			&& ( cl_weaponlistfix_state.retire_pending != id
			|| cl.time < cl_weaponlistfix_state.retire_pending_time
			|| cl.time - cl_weaponlistfix_state.retire_pending_time > 1.0f ))
			continue;
		CL_WeaponListFix_ForgetWeapon( id );
		weapon->ammo_recoverable = true;
	}
}

static void CL_WeaponListFix_PickupWeapon( cl_weaponlistfix_weapon_t *weapon );

static void CL_WeaponListFix_RecoverAmmoWeapon( int ammo )
{
	cl_weaponlistfix_weapon_t *candidate = NULL;
	if( cl_weaponlistfix_state.weapondata_valid )
		return;
	for( int id = 1; id < CL_WEAPONLISTFIX_MAX_WEAPONS; id++ )
	{
		cl_weaponlistfix_weapon_t *weapon = CL_WeaponListFix_GetWeapon( id );
		if( !weapon || ( weapon->ammo1 != ammo && weapon->ammo2 != ammo ))
			continue;
		qboolean pending = cl_weaponlistfix_state.drop_pending == id;
		if( candidate || !weapon->ammo_recoverable || ( !pending && ( !weapon->removed_hint
			|| weapon->owned_hint )) || !( weapon->flags & CL_WEAPONLISTFIX_EXHAUSTIBLE )
			|| weapon->ammo1 != ammo || weapon->ammo2 >= 0 || weapon->clip > 0 )
			return;
		candidate = weapon;
	}
	if( candidate )
	{
		CL_WeaponListFix_PickupWeapon( candidate );
		candidate->ammo_confirmed = true;
		CL_WeaponListFix_NotePickupRow( candidate->id );
	}
}

static void CL_WeaponListFix_ClearOwnership( void )
{
	for( int id = 1; id < CL_WEAPONLISTFIX_MAX_WEAPONS; id++ )
		CL_WeaponListFix_ForgetWeapon( id );
	cl_weaponlistfix_state.active_weapon = -1;
	cl_weaponlistfix_state.selected_weapon = -1;
	cl_weaponlistfix_state.select_pending = 0;
	cl_weaponlistfix_state.alt_pending = 0;
	cl_weaponlistfix_state.attack_pending = 0;
	cl_weaponlistfix_state.retire_pending = 0;
	cl_weaponlistfix_state.attack_block_until = 0;
	cl_weaponlistfix_state.drop_pending = 0;
	cl_weaponlistfix_state.pending_name[0] = '\0';
	cl_weaponlistfix_state.expire_time = 0;
	cl_weaponlistfix_state.strip_pending = false;
	cl_weaponlistfix_state.strip_pending_time = 0;
	cl_weaponlistfix_state.zero_ammo_count = 0;
	cl_weaponlistfix_state.no_active_reset = false;
}

static void CL_WeaponListFix_UpdateAmmo( int ammo, int count )
{
	qboolean depleted = cl_weaponlistfix_state.ammo_valid[ammo]
		&& cl_weaponlistfix_state.ammo_counts[ammo] > 0 && count == 0;
	qboolean replenished = count > 0 && ( !cl_weaponlistfix_state.ammo_valid[ammo]
		|| count > cl_weaponlistfix_state.ammo_counts[ammo] );
	cl_weaponlistfix_state.ammo_counts[ammo] = count;
	cl_weaponlistfix_state.ammo_valid[ammo] = true;
	if( replenished )
		CL_WeaponListFix_RecoverAmmoWeapon( ammo );
	for( int id = 1; id < CL_WEAPONLISTFIX_MAX_WEAPONS; id++ )
	{
		cl_weaponlistfix_weapon_t *weapon = CL_WeaponListFix_GetWeapon( id );
		if( !weapon || !weapon->owned_hint || ( weapon->ammo1 != ammo && weapon->ammo2 != ammo ))
			continue;
		if( count == 0 && ( weapon->ammo_confirmed || depleted ))
			weapon->exhausted_hint = true;
		else if( count > 0 )
		{
			weapon->ammo_confirmed = true;
			weapon->exhausted_hint = false;
		}
	}
	if( count > 0 )
	{
		cl_weaponlistfix_state.zero_ammo_count = 0;
		cl_weaponlistfix_state.strip_pending = false;
	}
	else if( depleted )
	{
		if( !cl_weaponlistfix_state.zero_ammo_count || cl.time < cl_weaponlistfix_state.zero_ammo_time
			|| cl.time - cl_weaponlistfix_state.zero_ammo_time > 1.0f )
		{
			cl_weaponlistfix_state.zero_ammo_count = 1;
			cl_weaponlistfix_state.zero_ammo_first = ammo;
			cl_weaponlistfix_state.zero_ammo_time = cl.time;
		}
		else if( ammo != cl_weaponlistfix_state.zero_ammo_first )
			cl_weaponlistfix_state.zero_ammo_count = 2;
	}
	if( depleted && cl_weaponlistfix_state.zero_ammo_count >= 2 )
	{
		cl_weaponlistfix_state.strip_pending = true;
		cl_weaponlistfix_state.strip_pending_time = cl.time;
		if( !cl_weaponlistfix_state.weapondata_valid && cl_weaponlistfix_state.active_weapon < 1
			&& cl_weaponlistfix_state.no_active_reset
			&& cl.time >= cl_weaponlistfix_state.no_active_time
			&& cl.time - cl_weaponlistfix_state.no_active_time <= 1.0f )
			CL_WeaponListFix_ClearOwnership();
	}
	CL_WeaponListFix_PruneExhaustedWeapons();
}

static void CL_WeaponListFix_NoActiveWeapon( int state, int id, int clip, int ammo )
{
	const int previous_id = cl_weaponlistfix_state.active_weapon;
	const cl_weaponlistfix_weapon_t *previous = CL_WeaponListFix_GetWeapon( previous_id );
	const float attack_age = cl.time - cl_weaponlistfix_state.last_attack_time;
	const qboolean recent_attack = cl_weaponlistfix_state.last_attack_time > 0
		&& attack_age >= 0 && attack_age <= CL_WEAPONLISTFIX_ATTACK_REMOVAL_WINDOW;
	const qboolean action_pending = cl_weaponlistfix_state.drop_pending
		|| cl_weaponlistfix_state.alt_pending || cl_weaponlistfix_state.retire_pending
		|| cl_weaponlistfix_state.attack_pending;
	// The server sends this once, when its active item goes away for good: a
	// strip, a removal or a retirement with no replacement. Normal switches
	// install the next item first. Without weapon_data it is the only strip
	// signal when the player held few or no ammo types.
	const qboolean item_gone = id == -1 && state == 0 && clip == 0 && ammo == 0
		&& !cl_weaponlistfix_state.weapondata_valid && previous && previous->valid
		&& !action_pending && !( previous->flags & CL_WEAPONLISTFIX_EXHAUSTIBLE );

	CL_WeaponListFix_ConfirmDrop( id );
	CL_WeaponListFix_ConfirmRetirement( id );
	CL_WeaponListFix_ConfirmAlternateAction( id );
	cl_weaponlistfix_state.active_weapon = -1;
	cl_weaponlistfix_state.no_active_reset = id == -1 && state == 0 && clip == 0 && ammo == 0;
	cl_weaponlistfix_state.no_active_time = cl.time;
	if( id == -1 && state == 0 && clip == 0 && ammo == 0
		&& cl_weaponlistfix_state.strip_pending && !cl_weaponlistfix_state.weapondata_valid
		&& cl.time >= cl_weaponlistfix_state.strip_pending_time
		&& cl.time - cl_weaponlistfix_state.strip_pending_time <= 1.0f )
		CL_WeaponListFix_ClearOwnership();
	else if( item_gone && recent_attack )
		CL_WeaponListFix_ForgetWeapon( previous_id ); // consumed by its own attack, e.g. a thrown knife
	else if( item_gone )
		CL_WeaponListFix_ClearOwnership();
	CL_WeaponListFix_PruneExhaustedWeapons();
}

static void CL_WeaponListFix_PickupWeapon( cl_weaponlistfix_weapon_t *weapon )
{
	if( cl_weaponlistfix_state.attack_pending == weapon->id )
		cl_weaponlistfix_state.attack_pending = 0;
	if( cl_weaponlistfix_state.retire_pending == weapon->id )
		cl_weaponlistfix_state.retire_pending = 0;
	weapon->removed_hint = false;
	weapon->owned_hint = true;
	weapon->exhausted_hint = false;
	weapon->ammo_confirmed = false;
	weapon->ammo_recoverable = false;
	weapon->clip = weapon->ammo = -1;
	cl_weaponlistfix_state.strip_pending = false;
	cl_weaponlistfix_state.zero_ammo_count = 0;
	cl_weaponlistfix_state.no_active_reset = false;
	if( cl_weaponlistfix_state.alt_pending == weapon->id )
		cl_weaponlistfix_state.alt_pending = 0;
	if( cl_weaponlistfix_state.drop_pending == weapon->id )
		cl_weaponlistfix_state.drop_pending = 0;
}

static void CL_WeaponListFix_ObserveWeaponAmmo( cl_weaponlistfix_weapon_t *weapon, int clip, int ammo )
{
	if( ( weapon->ammo > 0 || weapon->clip > 0 ) && clip <= 0 && ammo == 0 )
		weapon->exhausted_hint = true;
	else if( clip > 0 || ammo > 0 )
	{
		weapon->ammo_confirmed = true;
		weapon->exhausted_hint = false;
	}
	weapon->clip = clip;
	weapon->ammo = ammo;
}

void CL_WeaponListFix_UpdateWeaponData( const weapon_data_t *weapons, int count )
{
	if( !weapons || count != CL_WEAPONLISTFIX_MAX_WEAPONS )
		return;

	for( int id = 1; id < count; id++ )
	{
		if( weapons[id].m_iId == id )
		{
			cl_weaponlistfix_state.weapondata_valid = true;
			break;
		}
	}
	if( !cl_weaponlistfix_state.weapondata_valid )
		return;

	for( int id = 1; id < count; id++ )
	{
		qboolean owned = weapons[id].m_iId == id;
		if( owned )
			CL_WeaponListFix_AddUnknownWeapon( id );
		cl_weaponlistfix_weapon_t *weapon = CL_WeaponListFix_GetWeapon( id );
		if( !weapon )
			continue;

		if( cl_weaponlistfix_state.drop_pending == id )
			cl_weaponlistfix_state.drop_pending = 0;
		weapon->owned_hint = owned;
		if( owned )
		{
			weapon->removed_hint = false;
			weapon->clip = weapons[id].m_iClip;
		}
		else
			CL_WeaponListFix_ForgetWeapon( id );
	}
}

// a "real" class name is anything but the automatic weapon_<id> fallback.
// NOTE: all-digit suffixes can still be real (Sven's weapon_357 revolver):
// provenance (real_name flag) wins over the digit heuristic.
static qboolean CL_WeaponListFix_HasRealName( const cl_weaponlistfix_weapon_t *weapon )
{
	const char *p;

	if( !weapon || !weapon->valid || COM_StringEmpty( weapon->name ))
		return false;

	if( weapon->real_name )
		return true;

	p = weapon->name;
	if( !Q_strncmp( p, "weapon_", 7 ))
	{
		p += 7;
		if( !*p )
			return false;
		while( *p )
		{
			if( *p < '0' || *p > '9' )
				return true;
			p++;
		}
		return false; // all digits: e.g. weapon_31 fallback
	}

	return true;
}

static void CL_WeaponListFix_SendWeaponCmd( const char *name )
{
	char str[80];

	if( cls.demoplayback || cls.state < ca_connected || cls.state > ca_active )
		return;
	if( COM_StringEmpty( name ))
		return;

	// mirror cmd.Cmd_ForwardToServer: send weapon_<class> as a client command
	Q_snprintf( str, sizeof( str ), "%s\n", name );
	MSG_BeginClientCmd( &cls.netchan.message, clc_stringcmd );
	MSG_WriteString( &cls.netchan.message, str );
}

// register (or update) a weapon with a real class name, e.g. weapon_crowbar
static cl_weaponlistfix_weapon_t *CL_WeaponListFix_AddNamedWeapon( int id, const char *name )
{
	cl_weaponlistfix_weapon_t *weapon;

	if( id <= 0 || id >= CL_WEAPONLISTFIX_MAX_WEAPONS )
		return NULL;
	if( COM_StringEmpty( name ))
		return NULL;

	weapon = &cl_weaponlistfix_state.weapons[id];

	if( !weapon->valid )
	{
		if( cl_weaponlistfix_state.count >= CL_WEAPONLISTFIX_MAX_WEAPONS )
			return NULL;

		weapon->valid = true;
		weapon->id = id;
		weapon->slot = -1;
		weapon->slot_pos = -1;
		weapon->ammo1 = -1;
		weapon->max1 = -1;
		weapon->ammo2 = -1;
		weapon->max2 = -1;
		weapon->flags = 0;
		weapon->owned_hint = true;
		weapon->clip = 0;
		weapon->ammo = 0;
		weapon->order_index = cl_weaponlistfix_state.count;
		cl_weaponlistfix_state.order[cl_weaponlistfix_state.count++] = id;

		// sort weapons by slot and pos for better navigation
		qsort( cl_weaponlistfix_state.order, cl_weaponlistfix_state.count, sizeof( int ), CL_WeaponListFix_CompareWeapons );
	}

	Q_strncpy( weapon->name, name, sizeof( weapon->name ));
	weapon->real_name = true; // caller-supplied class name (server/console), safe to send back

	return weapon;
}

static void CL_WeaponListFix_ScanForUnknownWeapons( void )
{
	int i;

	if( !cl_weaponlistfix.value )
		return;

	// Scan cl.local.weapons bitmask for weapons we don't know about
	for( i = 0; i < 32; i++ )
	{
		if( FBitSet( cl.local.weapons, BIT( i )))
		{
			if( !cl_weaponlistfix_state.weapons[i].valid )
			{
				CL_WeaponListFix_AddUnknownWeapon( i );
			}
		}
	}
}

static cl_weaponlistfix_weapon_t *CL_WeaponListFix_FindRelative( int current_id, int direction )
{
	int i, start = 0;

	if( cl_weaponlistfix_state.count <= 0 || direction == 0 )
		return NULL;

	if( current_id > 0 )
	{
		for( i = 0; i < cl_weaponlistfix_state.count; i++ )
		{
			if( cl_weaponlistfix_state.order[i] == current_id )
			{
				start = i;
				break;
			}
		}
	}

	for( i = 1; i <= cl_weaponlistfix_state.count; i++ )
	{
		int idx = ( start + ( direction > 0 ? i : -i ) + cl_weaponlistfix_state.count ) % cl_weaponlistfix_state.count;
		cl_weaponlistfix_weapon_t *weapon = CL_WeaponListFix_GetWeapon( cl_weaponlistfix_state.order[idx] );

		if( !CL_WeaponListFix_HasWeapon( weapon ))
			continue;
		return weapon;
	}

	return NULL;
}

// pick the weapon to switch to when a slot key is pressed, mirroring the
// vanilla behaviour: first owned weapon of the bucket, or the next one when
// a weapon of the same bucket is already active
static cl_weaponlistfix_weapon_t *CL_WeaponListFix_PickWeaponInSlot( int slot )
{
	int i, n = 0, active = -1;
	int current = cl_weaponlistfix_state.active_weapon;
	int owned[CL_WEAPONLISTFIX_MAX_WEAPONS];

	if( cl_weaponlistfix_state.count <= 0 || slot < 0 )
		return NULL;
	if( cl_weaponlistfix_state.expire_time > cl.time || cl_weaponlistfix_state.selected_weapon != current )
	{
		int selected_slot;
		cl_weaponlistfix_weapon_t *selected = CL_WeaponListFix_GetWeapon( cl_weaponlistfix_state.selected_weapon );
		if( CL_WeaponListFix_HasWeapon( selected ) && CL_WeaponListFix_GetLayout( selected, &selected_slot, NULL ) && selected_slot == slot )
			current = selected->id;
	}

	for( i = 0; i < cl_weaponlistfix_state.count; i++ )
	{
		int weapon_slot;
		cl_weaponlistfix_weapon_t *weapon = CL_WeaponListFix_GetWeapon( cl_weaponlistfix_state.order[i] );

		if( !weapon || !CL_WeaponListFix_GetLayout( weapon, &weapon_slot, NULL ) || weapon_slot != slot )
			continue;
		if( !CL_WeaponListFix_HasWeapon( weapon ))
			continue;

		owned[n++] = weapon->id;
		if( weapon->id == current )
			active = n - 1;
	}

	if( n <= 0 )
		return NULL;

	// pressing the key again cycles to the next owned weapon of the bucket
	if( active >= 0 && n > 1 )
		return CL_WeaponListFix_GetWeapon( owned[( active + 1 ) % n] );

	return CL_WeaponListFix_GetWeapon( owned[0] );
}

qboolean CL_WeaponListFix_PrepareDrop( const char *name, char *command, size_t command_size )
{
	if( !command || !command_size )
		return true;
	command[0] = '\0';
	if( !cl_weaponlistfix.value || cls.state != ca_active || cls.demoplayback )
		return false;
	if( cl_weaponlistfix_state.drop_command_valid && cl.time >= cl_weaponlistfix_state.drop_command_time
		&& cl.time - cl_weaponlistfix_state.drop_command_time <= CL_WEAPONLISTFIX_DROP_COOLDOWN )
		return true;
	if( cl_weaponlistfix_state.drop_pending && cl.time >= cl_weaponlistfix_state.drop_pending_time
		&& cl.time - cl_weaponlistfix_state.drop_pending_time <= CL_WEAPONLISTFIX_DROP_TIMEOUT )
		return true;

	cl_weaponlistfix_weapon_t *weapon = NULL;
	if( name && name[0] )
	{
		for( int id = 1; id < CL_WEAPONLISTFIX_MAX_WEAPONS; id++ )
		{
			cl_weaponlistfix_weapon_t *candidate = CL_WeaponListFix_GetWeapon( id );
			if( candidate && CL_WeaponListFix_HasRealName( candidate ) && !Q_stricmp( candidate->name, name ))
			{
				weapon = candidate;
				break;
			}
		}
	}
	else
		weapon = CL_WeaponListFix_GetWeapon( cl_weaponlistfix_state.active_weapon );

	cl_weaponlistfix_state.drop_command_valid = true;
	cl_weaponlistfix_state.drop_command_time = cl.time;
	if( !weapon || !weapon->owned_hint || !CL_WeaponListFix_HasRealName( weapon )
		|| strpbrk( weapon->name, "\";\r\n\\" ))
		return false;
	int length = Q_snprintf( command, command_size, "drop \"%s\"\n", weapon->name );
	if( length < 0 || (size_t)length >= command_size )
		return true;
	weapon->ammo_recoverable = ( weapon->flags & CL_WEAPONLISTFIX_EXHAUSTIBLE ) != 0;
	weapon->exhausted_hint = false;
	weapon->ammo_confirmed = false;
	cl_weaponlistfix_state.drop_pending = weapon->id;
	cl_weaponlistfix_state.drop_pending_time = cl.time;
	cl_weaponlistfix_state.drop_pending_active = false;
	if( Cvar_VariableInteger( "cl_goldsrc_debug" ) >= 1 )
		Con_DPrintf( "CL_WeaponListFix: drop pending id=%d name=%s active=%d\n",
			weapon->id, weapon->name, cl_weaponlistfix_state.active_weapon );
	return false;
}

#if XASH_ENGINE_TESTS
#include "tests.h"

static qboolean CL_WeaponListFix_TestDispatchDrop( void )
{
	char command[96];
	CL_WeaponListFix_DispatchCommand( "drop" );
	return CL_WeaponListFix_PrepareDrop( NULL, command, sizeof( command ));
}

static void CL_WeaponListFix_TestDrop( void )
{
	cl.time += CL_WEAPONLISTFIX_DROP_TIMEOUT + 0.01;
	CL_WeaponListFix_TestDispatchDrop();
}

void Test_RunWeaponListFix( void )
{
	cl_weaponlistfix_t saved = cl_weaponlistfix_state;
	double savedTime = cl.time;
	const char *names[] = { "weapon_handgrenade", "weapon_satchel", "weapon_tripmine", "weapon_knife" };
	memset( &cl_weaponlistfix_state, 0, sizeof( cl_weaponlistfix_state ));
	cl_weaponlistfix_state.count = ARRAYSIZE( names );
	for( int index = 0; index < ARRAYSIZE( names ); index++ )
	{
		int id = index + 1;
		cl_weaponlistfix_weapon_t *weapon = &cl_weaponlistfix_state.weapons[id];
		weapon->id = id;
		weapon->valid = weapon->owned_hint = true;
		weapon->order_index = index;
		weapon->slot = 4;
		Q_strncpy( weapon->name, names[index], sizeof( weapon->name ));
		cl_weaponlistfix_state.order[index] = id;
	}
	cl.time = 10;
	cl_weaponlistfix_state.active_weapon = 1;
	cl_weaponlistfix_state.selected_weapon = 2;
	cl_weaponlistfix_state.expire_time = 12;
	cl_weaponlistfix_state.weapons[2].clip = cl_weaponlistfix_state.weapons[2].ammo = 0;
	TASSERT_EQp( CL_WeaponListFix_PickWeaponInSlot( 4 ), &cl_weaponlistfix_state.weapons[3] );
	cl_weaponlistfix_state.selected_weapon = 3;
	TASSERT_EQp( CL_WeaponListFix_PickWeaponInSlot( 4 ), &cl_weaponlistfix_state.weapons[1] );
	TASSERT_EQp( CL_WeaponListFix_PickWeaponInSlot( 0 ), &cl_weaponlistfix_state.weapons[4] );
	cl_weaponlistfix_state.selected_weapon = 4;
	TASSERT_EQp( CL_WeaponListFix_PickWeaponInSlot( 4 ), &cl_weaponlistfix_state.weapons[2] );
	cl_weaponlistfix_state.selected_weapon = 2;
	cl.time = 12;
	TASSERT_EQp( CL_WeaponListFix_PickWeaponInSlot( 4 ), &cl_weaponlistfix_state.weapons[3] );
	cl_weaponlistfix_state.selected_weapon = 1;
	TASSERT_EQp( CL_WeaponListFix_PickWeaponInSlot( 4 ), &cl_weaponlistfix_state.weapons[2] );
	cl_weaponlistfix_state.selected_weapon = 2;
	cl.time = 10;
	cl_weaponlistfix_state.weapons[2].owned_hint = false;
	TASSERT_EQp( CL_WeaponListFix_PickWeaponInSlot( 4 ), &cl_weaponlistfix_state.weapons[3] );
	TASSERT( !CL_WeaponListFix_PickWeaponInSlot( 5 ));
	cl_weaponlistfix_state.count = 0;
	TASSERT( !CL_WeaponListFix_PickWeaponInSlot( 4 ));
	memset( &cl_weaponlistfix_state, 0, sizeof( cl_weaponlistfix_state ));
	cl_weaponlistfix_weapon_t *exhaustible = &cl_weaponlistfix_state.weapons[28];
	exhaustible->id = 28;
	exhaustible->valid = exhaustible->owned_hint = true;
	exhaustible->flags = CL_WEAPONLISTFIX_EXHAUSTIBLE;
	exhaustible->clip = -1;
	exhaustible->ammo1 = 7;
	exhaustible->ammo2 = -1;
	cl_weaponlistfix_state.active_weapon = 28;
	cl_weaponlistfix_state.selected_weapon = 28;
	cl_weaponlistfix_state.select_pending = 28;
	cl_weaponlistfix_state.ammo_valid[7] = true;
	CL_WeaponListFix_PruneExhaustedWeapons();
	TASSERT( exhaustible->owned_hint );
	cl_weaponlistfix_state.active_weapon = 1;
	CL_WeaponListFix_UpdateAmmo( 7, 1 );
	CL_WeaponListFix_PruneExhaustedWeapons();
	TASSERT( exhaustible->owned_hint );
	CL_WeaponListFix_UpdateAmmo( 7, 0 );
	TASSERT( !exhaustible->owned_hint && exhaustible->removed_hint );
	TASSERT_EQi( cl_weaponlistfix_state.selected_weapon, -1 );
	TASSERT_EQi( cl_weaponlistfix_state.select_pending, 0 );
	exhaustible->owned_hint = true;
	exhaustible->removed_hint = false;
	exhaustible->flags = CL_WEAPONLISTFIX_SELECTONEMPTY;
	CL_WeaponListFix_PruneExhaustedWeapons();
	TASSERT( exhaustible->owned_hint );
	exhaustible->flags = CL_WEAPONLISTFIX_EXHAUSTIBLE;
	cl_weaponlistfix_state.weapondata_valid = true;
	CL_WeaponListFix_PruneExhaustedWeapons();
	TASSERT( exhaustible->owned_hint );
	cl_weaponlistfix_state.weapondata_valid = false;
	cl_weaponlistfix_state.drop_pending = 28;
	CL_WeaponListFix_PickupWeapon( exhaustible );
	TASSERT_EQi( cl_weaponlistfix_state.drop_pending, 0 );
	CL_WeaponListFix_UpdateAmmo( 7, 0 );
	CL_WeaponListFix_PruneExhaustedWeapons();
	TASSERT( exhaustible->owned_hint && !exhaustible->exhausted_hint );
	CL_WeaponListFix_ObserveWeaponAmmo( exhaustible, 0, 0 );
	CL_WeaponListFix_PruneExhaustedWeapons();
	TASSERT( exhaustible->owned_hint && !exhaustible->exhausted_hint );
	CL_WeaponListFix_UpdateAmmo( 7, 4 );
	CL_WeaponListFix_UpdateAmmo( 7, 0 );
	TASSERT( !exhaustible->owned_hint );
	CL_WeaponListFix_PickupWeapon( exhaustible );
	cl_weaponlistfix_state.active_weapon = 28;
	CL_WeaponListFix_UpdateAmmo( 7, 2 );
	CL_WeaponListFix_UpdateAmmo( 7, 0 );
	TASSERT( !exhaustible->owned_hint );
	CL_WeaponListFix_NoActiveWeapon( 0, -1, 0, 0 );
	TASSERT( !exhaustible->owned_hint );
	CL_WeaponListFix_PickupWeapon( exhaustible );
	cl_weaponlistfix_state.alt_pending = 28;
	cl_weaponlistfix_state.alt_pending_time = cl.time;
	CL_WeaponListFix_NoActiveWeapon( 0, -1, 0, 0 );
	TASSERT( !exhaustible->owned_hint && !cl_weaponlistfix_state.alt_pending );
	CL_WeaponListFix_PickupWeapon( exhaustible );
	CL_WeaponListFix_NoActiveWeapon( 0, -1, 0, 0 );
	TASSERT( exhaustible->owned_hint );
	cl_weaponlistfix_weapon_t *retained = &cl_weaponlistfix_state.weapons[200];
	retained->id = 200;
	retained->valid = retained->owned_hint = true;
	retained->ammo1 = retained->ammo2 = -1;
	CL_WeaponListFix_UpdateAmmo( 7, 3 );
	CL_WeaponListFix_UpdateAmmo( 8, 2 );
	for( int ammo = 0; ammo < 64; ammo++ )
		CL_WeaponListFix_UpdateAmmo( ammo, 0 );
	TASSERT( !exhaustible->owned_hint );
	TASSERT( !retained->owned_hint );
	CL_WeaponListFix_PickupWeapon( exhaustible );
	cl_weaponlistfix_state.active_weapon = 28;
	CL_WeaponListFix_UpdateAmmo( 7, 3 );
	CL_WeaponListFix_UpdateAmmo( 8, 2 );
	for( int ammo = 0; ammo < 64; ammo++ )
		CL_WeaponListFix_UpdateAmmo( ammo, 0 );
	TASSERT( !exhaustible->owned_hint && cl_weaponlistfix_state.strip_pending );
	CL_WeaponListFix_NoActiveWeapon( 0, -1, 0, 0 );
	TASSERT( !exhaustible->owned_hint && !cl_weaponlistfix_state.strip_pending );
	CL_WeaponListFix_PickupWeapon( exhaustible );
	retained->owned_hint = true;
	cl_weaponlistfix_state.active_weapon = 28;
	CL_WeaponListFix_UpdateAmmo( 7, 3 );
	CL_WeaponListFix_UpdateAmmo( 8, 2 );
	for( int ammo = 0; ammo < 64; ammo++ )
		CL_WeaponListFix_UpdateAmmo( ammo, 0 );
	byte noActiveStandard[3] = { 0, 0, 0 };
	CL_WeaponListFix_OnUserMessage( "CurWeapon", sizeof( noActiveStandard ), noActiveStandard );
	TASSERT( !exhaustible->owned_hint && !retained->owned_hint );
	CL_WeaponListFix_PickupWeapon( exhaustible );
	cl_weaponlistfix_state.active_weapon = 28;
	CL_WeaponListFix_UpdateAmmo( 7, 3 );
	CL_WeaponListFix_UpdateAmmo( 8, 2 );
	for( int ammo = 0; ammo < 64; ammo++ )
		CL_WeaponListFix_UpdateAmmo( ammo, 0 );
	cl.time += 2;
	retained->owned_hint = true;
	CL_WeaponListFix_NoActiveWeapon( 0, -1, 0, 0 );
	TASSERT( retained->owned_hint );
	// Unsolicited loss of a plain active weapon is a strip, even with no ammo to zero.
	CL_WeaponListFix_PickupWeapon( exhaustible );
	retained->owned_hint = true;
	cl_weaponlistfix_state.active_weapon = 200;
	cl_weaponlistfix_state.last_attack_time = 0;
	CL_WeaponListFix_NoActiveWeapon( 0, -1, 0, 0 );
	TASSERT( !exhaustible->owned_hint && !retained->owned_hint );
	// A weapon removed by its own attack leaves the others alone.
	CL_WeaponListFix_PickupWeapon( exhaustible );
	retained->owned_hint = true;
	cl_weaponlistfix_state.active_weapon = 200;
	cl_weaponlistfix_state.last_attack_time = cl.time;
	CL_WeaponListFix_NoActiveWeapon( 0, -1, 0, 0 );
	TASSERT( exhaustible->owned_hint && !retained->owned_hint );
	retained->owned_hint = true;
	cl_weaponlistfix_state.last_attack_time = 0;
	CL_WeaponListFix_PickupWeapon( exhaustible );
	CL_WeaponListFix_ObserveWeaponAmmo( exhaustible, 0, 3 );
	CL_WeaponListFix_ObserveWeaponAmmo( exhaustible, 0, 0 );
	CL_WeaponListFix_PruneExhaustedWeapons();
	TASSERT( !exhaustible->owned_hint );
	CL_WeaponListFix_PickupWeapon( exhaustible );
	CL_WeaponListFix_UpdateAmmo( 7, 3 );
	CL_WeaponListFix_UpdateAmmo( 7, 0 );
	TASSERT( !exhaustible->owned_hint );
	CL_WeaponListFix_PickupWeapon( exhaustible );
	CL_WeaponListFix_UpdateAmmo( 7, 3 );
	CL_WeaponListFix_ObserveWeaponAmmo( exhaustible, 2, 0 );
	CL_WeaponListFix_UpdateAmmo( 7, 0 );
	TASSERT( exhaustible->owned_hint );
	exhaustible->ammo2 = 8;
	CL_WeaponListFix_UpdateAmmo( 8, 1 );
	CL_WeaponListFix_ObserveWeaponAmmo( exhaustible, 0, 0 );
	CL_WeaponListFix_PruneExhaustedWeapons();
	TASSERT( exhaustible->owned_hint );
	CL_WeaponListFix_UpdateAmmo( 8, 0 );
	TASSERT( !exhaustible->owned_hint );
	weapon_data_t authoritative[CL_WEAPONLISTFIX_MAX_WEAPONS];
	memset( authoritative, 0, sizeof( authoritative ));
	retained->owned_hint = true;
	CL_WeaponListFix_UpdateWeaponData( authoritative, ARRAYSIZE( authoritative ));
	TASSERT( retained->owned_hint && !cl_weaponlistfix_state.weapondata_valid );
	authoritative[200].m_iId = 200;
	CL_WeaponListFix_UpdateWeaponData( authoritative, ARRAYSIZE( authoritative ));
	TASSERT( retained->owned_hint && cl_weaponlistfix_state.weapondata_valid );
	authoritative[200].m_iId = 0;
	CL_WeaponListFix_UpdateWeaponData( authoritative, ARRAYSIZE( authoritative ));
	TASSERT( !retained->owned_hint );
	connstate_t savedConnection = cls.state;
	float savedMode = cl_weaponlistfix.value;
	memset( &cl_weaponlistfix_state, 0, sizeof( cl_weaponlistfix_state ));
	cls.state = ca_active;
	cl_weaponlistfix.value = 2;
	byte definition[64] = "weapon_test_throwable";
	const byte fields[] = { 7, 10, 0, 0, 0, 255, 255, 255, 255, 255, 4, 0, 250, 0, 24 };
	int nameSize = sizeof( "weapon_test_throwable" );
	memcpy( definition + nameSize, fields, sizeof( fields ));
	CL_WeaponListFix_OnUserMessage( "WeaponList", nameSize + sizeof( fields ), definition );
	byte pickup[] = { 250, 0 };
	byte ammoUpdate[] = { 7, 3, 0, 0, 0 };
	byte current[] = { 1, 250, 0, 255, 255, 255, 255, 0, 0, 0, 0 };
	CL_WeaponListFix_OnUserMessage( "WeapPickup", sizeof( pickup ), pickup );
	CL_WeaponListFix_OnUserMessage( "AmmoX", sizeof( ammoUpdate ), ammoUpdate );
	CL_WeaponListFix_OnUserMessage( "CurWeapon", sizeof( current ), current );
	cl_weaponlistfix_weapon_t *throwable = &cl_weaponlistfix_state.weapons[250];
	TASSERT( CL_WeaponListFix_HasWeapon( throwable ));
	CL_WeaponListFix_TestDrop();
	TASSERT( !CL_WeaponListFix_HasWeapon( throwable ));
	ammoUpdate[1] = 0;
	CL_WeaponListFix_OnUserMessage( "AmmoX", sizeof( ammoUpdate ), ammoUpdate );
	ammoUpdate[1] = 3;
	CL_WeaponListFix_OnUserMessage( "AmmoPickup", sizeof( ammoUpdate ), ammoUpdate );
	TASSERT( CL_WeaponListFix_HasWeapon( throwable ));
	TASSERT_EQi( cl_weaponlistfix_state.drop_pending, 0 );
	CL_WeaponListFix_OnUserMessage( "AmmoX", sizeof( ammoUpdate ), ammoUpdate );
	current[0] = 0;
	CL_WeaponListFix_OnUserMessage( "CurWeapon", sizeof( current ), current );
	TASSERT( CL_WeaponListFix_HasWeapon( throwable ));
	int pickupRow;
	TASSERT( CL_WeaponListFix_GetLayout( throwable, &pickupRow, NULL ));
	TASSERT_EQp( CL_WeaponListFix_PickWeaponInSlot( pickupRow ), throwable );
	current[0] = 1;
	CL_WeaponListFix_OnUserMessage( "CurWeapon", sizeof( current ), current );
	TASSERT_EQi( cl_weaponlistfix_state.active_weapon, 250 );
	CL_WeaponListFix_TestDrop();
	CL_WeaponListFix_OnUserMessage( "AmmoX", sizeof( ammoUpdate ), ammoUpdate );
	TASSERT( !CL_WeaponListFix_HasWeapon( throwable ));
	CL_WeaponListFix_OnUserMessage( "AmmoPickup", sizeof( ammoUpdate ), ammoUpdate );
	TASSERT( CL_WeaponListFix_HasWeapon( throwable ));
	CL_WeaponListFix_OnUserMessage( "CurWeapon", sizeof( current ), current );
	CL_WeaponListFix_TestDrop();
	ammoUpdate[1] = 0;
	CL_WeaponListFix_OnUserMessage( "AmmoX", sizeof( ammoUpdate ), ammoUpdate );
	ammoUpdate[1] = 1;
	CL_WeaponListFix_OnUserMessage( "AmmoX", sizeof( ammoUpdate ), ammoUpdate );
	TASSERT( CL_WeaponListFix_HasWeapon( throwable ));
	TASSERT_EQi( cl_weaponlistfix_state.drop_pending, 0 );
	CL_WeaponListFix_OnUserMessage( "CurWeapon", sizeof( current ), current );
	byte noWeapon[] = { 0, 255, 255, 0, 0, 0, 0, 0, 0, 0, 0 };
	CL_WeaponListFix_OnUserMessage( "CurWeapon", sizeof( noWeapon ), noWeapon );
	ammoUpdate[1] = 0;
	CL_WeaponListFix_OnUserMessage( "AmmoX", sizeof( ammoUpdate ), ammoUpdate );
	TASSERT( !CL_WeaponListFix_HasWeapon( throwable ) && throwable->ammo_recoverable );
	ammoUpdate[1] = 2;
	CL_WeaponListFix_OnUserMessage( "AmmoX", sizeof( ammoUpdate ), ammoUpdate );
	TASSERT( CL_WeaponListFix_HasWeapon( throwable ));
	CL_WeaponListFix_OnUserMessage( "CurWeapon", sizeof( current ), current );
	CL_WeaponListFix_TestDrop();
	ammoUpdate[1] = 0;
	CL_WeaponListFix_OnUserMessage( "AmmoPickup", sizeof( ammoUpdate ), ammoUpdate );
	CL_WeaponListFix_OnUserMessage( "AmmoPickup", 1, ammoUpdate );
	CL_WeaponListFix_OnUserMessage( "AmmoPickup", 5, NULL );
	TASSERT( !CL_WeaponListFix_HasWeapon( throwable ));
	byte largePickup[] = { 7, 0, 1, 0, 0 };
	CL_WeaponListFix_OnUserMessage( "AmmoPickup", sizeof( largePickup ), largePickup );
	TASSERT( CL_WeaponListFix_HasWeapon( throwable ));
	CL_WeaponListFix_ClearOwnership();
	CL_WeaponListFix_OnUserMessage( "AmmoPickup", sizeof( largePickup ), largePickup );
	TASSERT( !CL_WeaponListFix_HasWeapon( throwable ));
	CL_WeaponListFix_OnUserMessage( "WeapPickup", sizeof( pickup ), pickup );
	TASSERT( CL_WeaponListFix_HasWeapon( throwable ));
	CL_WeaponListFix_OnUserMessage( "CurWeapon", sizeof( current ), current );
	throwable->flags = 0;
	CL_WeaponListFix_TestDrop();
	CL_WeaponListFix_OnUserMessage( "AmmoPickup", sizeof( largePickup ), largePickup );
	TASSERT( !CL_WeaponListFix_HasWeapon( throwable ));
	CL_WeaponListFix_OnUserMessage( "WeapPickup", sizeof( pickup ), pickup );
	TASSERT( CL_WeaponListFix_HasWeapon( throwable ));
	throwable->flags = 24;
	cl_weaponlistfix_state.weapons[251] = *throwable;
	cl_weaponlistfix_state.weapons[251].id = 251;
	cl_weaponlistfix_state.weapons[251].owned_hint = false;
	CL_WeaponListFix_OnUserMessage( "CurWeapon", sizeof( current ), current );
	CL_WeaponListFix_TestDrop();
	CL_WeaponListFix_OnUserMessage( "AmmoPickup", sizeof( largePickup ), largePickup );
	TASSERT( !CL_WeaponListFix_HasWeapon( throwable ));
	TASSERT( !CL_WeaponListFix_HasWeapon( &cl_weaponlistfix_state.weapons[251] ));
	CL_WeaponListFix_OnUserMessage( "WeapPickup", sizeof( pickup ), pickup );
	TASSERT( CL_WeaponListFix_HasWeapon( throwable ));
	CL_WeaponListFix_OnUserMessage( "CurWeapon", sizeof( current ), current );
	cl_weaponlistfix_state.weapons[251].valid = false;
	CL_WeaponListFix_TestDrop();
	cl_weaponlistfix_state.weapondata_valid = true;
	CL_WeaponListFix_OnUserMessage( "AmmoPickup", sizeof( largePickup ), largePickup );
	TASSERT( !CL_WeaponListFix_HasWeapon( throwable ));
	cl_weaponlistfix_state.weapondata_valid = false;
	CL_WeaponListFix_OnResetHUD();
	throwable->flags = CL_WEAPONLISTFIX_EXHAUSTIBLE | BIT( 3 );
	ammoUpdate[1] = 1;
	CL_WeaponListFix_OnUserMessage( "AmmoX", sizeof( ammoUpdate ), ammoUpdate );
	CL_WeaponListFix_OnUserMessage( "WeapPickup", sizeof( pickup ), pickup );
	CL_WeaponListFix_OnUserMessage( "CurWeapon", sizeof( current ), current );
	ammoUpdate[1] = 0;
	CL_WeaponListFix_OnUserMessage( "AmmoX", sizeof( ammoUpdate ), ammoUpdate );
	TASSERT( !CL_WeaponListFix_HasWeapon( throwable ));
	CL_WeaponListFix_OnUserMessage( "CurWeapon", sizeof( current ), current );
	TASSERT( !CL_WeaponListFix_HasWeapon( throwable ));
	CL_WeaponListFix_OnResetHUD();
	throwable->flags |= CL_WEAPONLISTFIX_SELECTONEMPTY;
	CL_WeaponListFix_OnUserMessage( "WeapPickup", sizeof( pickup ), pickup );
	ammoUpdate[1] = 1;
	CL_WeaponListFix_OnUserMessage( "AmmoX", sizeof( ammoUpdate ), ammoUpdate );
	CL_WeaponListFix_OnUserMessage( "CurWeapon", sizeof( current ), current );
	usercmd_t attack = { .buttons = IN_ATTACK };
	CL_WeaponListFix_AppendMove( &attack );
	ammoUpdate[1] = 0;
	CL_WeaponListFix_OnUserMessage( "AmmoX", sizeof( ammoUpdate ), ammoUpdate );
	TASSERT( CL_WeaponListFix_HasWeapon( throwable ));
	CL_WeaponListFix_DispatchCommand( "weapon_test_other" );
	CL_WeaponListFix_AppendMove( &attack );
	byte otherWeapon[] = { 1, 1, 0, 255, 255, 255, 255, 0, 0, 0, 0 };
	CL_WeaponListFix_OnUserMessage( "CurWeapon", sizeof( otherWeapon ), otherWeapon );
	TASSERT( CL_WeaponListFix_HasWeapon( throwable ));
	CL_WeaponListFix_OnUserMessage( "CurWeapon", sizeof( current ), current );
	CL_WeaponListFix_AppendMove( &attack );
	CL_WeaponListFix_OnUserMessage( "CurWeapon", sizeof( noWeapon ), noWeapon );
	TASSERT( !CL_WeaponListFix_HasWeapon( throwable ));
	ammoUpdate[1] = 1;
	CL_WeaponListFix_OnUserMessage( "AmmoPickup", sizeof( ammoUpdate ), ammoUpdate );
	CL_WeaponListFix_OnUserMessage( "AmmoX", sizeof( ammoUpdate ), ammoUpdate );
	CL_WeaponListFix_OnUserMessage( "CurWeapon", sizeof( current ), current );
	CL_WeaponListFix_AppendMove( &attack );
	CL_WeaponListFix_OnUserMessage( "CurWeapon", sizeof( otherWeapon ), otherWeapon );
	ammoUpdate[1] = 0;
	CL_WeaponListFix_OnUserMessage( "AmmoX", sizeof( ammoUpdate ), ammoUpdate );
	TASSERT( !CL_WeaponListFix_HasWeapon( throwable ));
	CL_WeaponListFix_OnUserMessage( "WeapPickup", sizeof( pickup ), pickup );
	ammoUpdate[1] = 1;
	CL_WeaponListFix_OnUserMessage( "AmmoX", sizeof( ammoUpdate ), ammoUpdate );
	CL_WeaponListFix_OnUserMessage( "CurWeapon", sizeof( current ), current );
	CL_WeaponListFix_AppendMove( &attack );
	ammoUpdate[1] = 0;
	CL_WeaponListFix_OnUserMessage( "AmmoX", sizeof( ammoUpdate ), ammoUpdate );
	cl.time += CL_WEAPONLISTFIX_PENDING_TIMEOUT + 1;
	CL_WeaponListFix_OnUserMessage( "CurWeapon", sizeof( otherWeapon ), otherWeapon );
	TASSERT( CL_WeaponListFix_HasWeapon( throwable ));
	CL_WeaponListFix_OnUserMessage( "CurWeapon", sizeof( current ), current );
	CL_WeaponListFix_AppendMove( &attack );
	usercmd_t manual = { .buttons = IN_ATTACK, .weaponselect = 1 };
	CL_WeaponListFix_AppendMove( &manual );
	CL_WeaponListFix_AppendMove( &attack );
	CL_WeaponListFix_OnUserMessage( "CurWeapon", sizeof( otherWeapon ), otherWeapon );
	TASSERT( CL_WeaponListFix_HasWeapon( throwable ));
	CL_WeaponListFix_OnUserMessage( "CurWeapon", sizeof( current ), current );
	CL_WeaponListFix_AppendMove( &attack );
	CL_WeaponListFix_OnResetHUD();
	TASSERT( !cl_weaponlistfix_state.attack_pending && !cl_weaponlistfix_state.retire_pending );
	throwable->flags &= ~CL_WEAPONLISTFIX_SELECTONEMPTY;
	CL_WeaponListFix_OnUserMessage( "WeapPickup", sizeof( pickup ), pickup );
	ammoUpdate[1] = 1;
	CL_WeaponListFix_OnUserMessage( "AmmoX", sizeof( ammoUpdate ), ammoUpdate );
	current[7] = 1;
	CL_WeaponListFix_OnUserMessage( "CurWeapon", sizeof( current ), current );
	ammoUpdate[1] = 0;
	CL_WeaponListFix_OnUserMessage( "AmmoX", sizeof( ammoUpdate ), ammoUpdate );
	TASSERT( CL_WeaponListFix_HasWeapon( throwable ));
	current[7] = 0;
	CL_WeaponListFix_OnUserMessage( "CurWeapon", sizeof( current ), current );
	TASSERT( !CL_WeaponListFix_HasWeapon( throwable ));
	CL_WeaponListFix_OnResetHUD();
	throwable->flags = 0;
	byte longPickup[] = { 250, 0, 0, 0 };
	CL_WeaponListFix_OnUserMessage( "WeapPickup", sizeof( longPickup ), longPickup );
	TASSERT( CL_WeaponListFix_HasWeapon( throwable ));
	TASSERT( CL_WeaponListFix_GetLayout( throwable, &pickupRow, NULL ));
	TASSERT_EQp( CL_WeaponListFix_PickWeaponInSlot( pickupRow ), throwable );
	CL_WeaponListFix_OnUserMessage( "CurWeapon", sizeof( current ), current );
	CL_WeaponListFix_TestDrop();
	TASSERT( !CL_WeaponListFix_HasWeapon( throwable ));
	CL_WeaponListFix_OnUserMessage( "WeapPickup", sizeof( longPickup ), longPickup );
	TASSERT( CL_WeaponListFix_HasWeapon( throwable ) && !cl_weaponlistfix_state.drop_pending );
	CL_WeaponListFix_ForgetWeapon( 250 );
	for( int size = 0; size <= sizeof( longPickup ); size++ )
	{
		if( size == 2 || size == 4 )
			continue;
		CL_WeaponListFix_OnUserMessage( "WeapPickup", size, longPickup );
		TASSERT( !CL_WeaponListFix_HasWeapon( throwable ));
	}
	CL_WeaponListFix_OnUserMessage( "WeapPickup", sizeof( longPickup ), NULL );
	TASSERT( !CL_WeaponListFix_HasWeapon( throwable ));
	longPickup[2] = 1;
	CL_WeaponListFix_OnUserMessage( "WeapPickup", sizeof( longPickup ), longPickup );
	TASSERT( !CL_WeaponListFix_HasWeapon( throwable ));
	memset( longPickup, 255, sizeof( longPickup ));
	CL_WeaponListFix_OnUserMessage( "WeapPickup", sizeof( longPickup ), longPickup );
	TASSERT( !CL_WeaponListFix_HasWeapon( throwable ));
	memset( longPickup, 0, sizeof( longPickup ));
	longPickup[0] = 249;
	CL_WeaponListFix_OnUserMessage( "WeapPickup", sizeof( longPickup ), longPickup );
	TASSERT( CL_WeaponListFix_HasWeapon( &cl_weaponlistfix_state.weapons[249] ));
	usercmd_t idle = { 0 };
	current[0] = 1;
	for( int cycle = 0; cycle < 32; cycle++ )
	{
		cl.time = 100 + cycle * 2;
		CL_WeaponListFix_OnUserMessage( "WeapPickup", sizeof( pickup ), pickup );
		CL_WeaponListFix_OnUserMessage( "CurWeapon", sizeof( current ), current );
		CL_WeaponListFix_TestDrop();
		CL_WeaponListFix_TestDispatchDrop();
		CL_WeaponListFix_OnUserMessage( "CurWeapon", sizeof( current ), current );
		TASSERT( !CL_WeaponListFix_HasWeapon( throwable ));
		cl.time += CL_WEAPONLISTFIX_DROP_TIMEOUT + 0.01;
		CL_WeaponListFix_AppendMove( &idle );
		TASSERT( CL_WeaponListFix_HasWeapon( throwable ));
		TASSERT_EQi( cl_weaponlistfix_state.active_weapon, 250 );
		TASSERT_EQi( cl_weaponlistfix_state.drop_pending, 0 );
		TASSERT( CL_WeaponListFix_GetLayout( throwable, &pickupRow, NULL ));
		TASSERT_EQp( CL_WeaponListFix_PickWeaponInSlot( pickupRow ), throwable );
	}
	CL_WeaponListFix_TestDrop();
	CL_WeaponListFix_OnUserMessage( "CurWeapon", sizeof( current ), current );
	CL_WeaponListFix_OnUserMessage( "CurWeapon", sizeof( noWeapon ), noWeapon );
	cl.time += CL_WEAPONLISTFIX_DROP_TIMEOUT + 0.01;
	CL_WeaponListFix_AppendMove( &idle );
	TASSERT( !CL_WeaponListFix_HasWeapon( throwable ));
	CL_WeaponListFix_OnUserMessage( "WeapPickup", sizeof( pickup ), pickup );
	CL_WeaponListFix_OnUserMessage( "CurWeapon", sizeof( current ), current );
	CL_WeaponListFix_TestDrop();
	CL_WeaponListFix_OnUserMessage( "CurWeapon", sizeof( current ), current );
	CL_WeaponListFix_OnUserMessage( "CurWeapon", sizeof( otherWeapon ), otherWeapon );
	cl.time += CL_WEAPONLISTFIX_DROP_TIMEOUT + 0.01;
	CL_WeaponListFix_AppendMove( &idle );
	TASSERT( !CL_WeaponListFix_HasWeapon( throwable ));
	CL_WeaponListFix_OnUserMessage( "WeapPickup", sizeof( pickup ), pickup );
	CL_WeaponListFix_OnUserMessage( "CurWeapon", sizeof( current ), current );
	CL_WeaponListFix_TestDrop();
	cl.time += CL_WEAPONLISTFIX_DROP_TIMEOUT + 0.01;
	CL_WeaponListFix_AppendMove( &idle );
	TASSERT( CL_WeaponListFix_HasWeapon( throwable ));
	CL_WeaponListFix_OnUserMessage( "WeapPickup", sizeof( pickup ), pickup );
	CL_WeaponListFix_OnUserMessage( "CurWeapon", sizeof( current ), current );
	CL_WeaponListFix_TestDrop();
	CL_WeaponListFix_OnUserMessage( "CurWeapon", sizeof( current ), current );
	CL_WeaponListFix_OnUserMessage( "WeapPickup", sizeof( pickup ), pickup );
	CL_WeaponListFix_OnUserMessage( "CurWeapon", sizeof( current ), current );
	cl.time += CL_WEAPONLISTFIX_DROP_TIMEOUT + 0.01;
	CL_WeaponListFix_AppendMove( &idle );
	TASSERT( CL_WeaponListFix_HasWeapon( throwable ));
	CL_WeaponListFix_TestDrop();
	CL_WeaponListFix_OnUserMessage( "CurWeapon", sizeof( current ), current );
	cl_weaponlistfix_state.weapondata_valid = true;
	memset( authoritative, 0, sizeof( authoritative ));
	CL_WeaponListFix_UpdateWeaponData( authoritative, ARRAYSIZE( authoritative ));
	cl.time += CL_WEAPONLISTFIX_DROP_TIMEOUT + 0.01;
	CL_WeaponListFix_AppendMove( &idle );
	TASSERT( !CL_WeaponListFix_HasWeapon( throwable ));
	cl_weaponlistfix_state.weapondata_valid = false;
	CL_WeaponListFix_OnUserMessage( "WeapPickup", sizeof( pickup ), pickup );
	CL_WeaponListFix_OnUserMessage( "CurWeapon", sizeof( current ), current );
	CL_WeaponListFix_TestDrop();
	CL_WeaponListFix_OnUserMessage( "CurWeapon", sizeof( current ), current );
	cl.time -= 10;
	CL_WeaponListFix_AppendMove( &idle );
	TASSERT( CL_WeaponListFix_HasWeapon( throwable ));
	TASSERT_EQi( cl_weaponlistfix_state.drop_pending, 0 );
	byte rifleCurrent[] = { 1, 249, 0, 30, 0, 0, 0, 0, 0, 0, 0 };
	byte riflePickup[] = { 249, 0 };
	cl_weaponlistfix_weapon_t *rifle = CL_WeaponListFix_AddNamedWeapon( 249, "weapon_9mmAR" );
	for( int cycle = 0; cycle < 32; cycle++ )
	{
		cl.time = 300 + cycle * 2;
		CL_WeaponListFix_OnUserMessage( "WeapPickup", sizeof( pickup ), pickup );
		CL_WeaponListFix_OnUserMessage( "WeapPickup", sizeof( riflePickup ), riflePickup );
		CL_WeaponListFix_OnUserMessage( "CurWeapon", sizeof( current ), current );
		TASSERT( !CL_WeaponListFix_TestDispatchDrop());
		TASSERT( !CL_WeaponListFix_HasWeapon( throwable ));
		TASSERT( CL_WeaponListFix_TestDispatchDrop());
		CL_WeaponListFix_OnUserMessage( "CurWeapon", sizeof( rifleCurrent ), rifleCurrent );
		cl.time += 0.1;
		for( int spam = 0; spam < 16; spam++ )
			TASSERT( CL_WeaponListFix_TestDispatchDrop());
		TASSERT( CL_WeaponListFix_HasWeapon( rifle ));
		TASSERT_EQi( cl_weaponlistfix_state.active_weapon, 249 );
		TASSERT_EQi( cl_weaponlistfix_state.drop_pending, 0 );
		cl.time = 300 + cycle * 2 + CL_WEAPONLISTFIX_DROP_COOLDOWN;
		TASSERT( CL_WeaponListFix_TestDispatchDrop());
		TASSERT( CL_WeaponListFix_HasWeapon( rifle ));
		cl.time += 0.01;
		TASSERT( !CL_WeaponListFix_TestDispatchDrop());
		TASSERT( !CL_WeaponListFix_HasWeapon( rifle ));
		CL_WeaponListFix_OnUserMessage( "WeapPickup", sizeof( riflePickup ), riflePickup );
		CL_WeaponListFix_OnUserMessage( "CurWeapon", sizeof( rifleCurrent ), rifleCurrent );
		TASSERT( CL_WeaponListFix_TestDispatchDrop());
		TASSERT( CL_WeaponListFix_HasWeapon( rifle ));
		TASSERT( CL_WeaponListFix_GetLayout( rifle, &pickupRow, NULL ));
		TASSERT_EQp( CL_WeaponListFix_PickWeaponInSlot( pickupRow ), rifle );
	}
	cl_weaponlistfix_weapon_t *shotgun = CL_WeaponListFix_AddNamedWeapon( 247, "weapon_shotgun" );
	cl_weaponlistfix_weapon_t *crowbar = CL_WeaponListFix_AddNamedWeapon( 248, "weapon_crowbar" );
	byte shotgunCurrent[] = { 1, 247, 0, 8, 0, 0, 0, 255, 255, 255, 255 };
	byte crowbarCurrent[] = { 1, 248, 0, 255, 255, 255, 255, 255, 255, 255, 255 };
	char dropCommand[96];
	for( int cycle = 0; cycle < 32; cycle++ )
	{
		cl.time = 500 + cycle * 4;
		CL_WeaponListFix_PickupWeapon( shotgun );
		CL_WeaponListFix_PickupWeapon( crowbar );
		CL_WeaponListFix_OnUserMessage( "CurWeapon", sizeof( shotgunCurrent ), shotgunCurrent );
		TASSERT( !CL_WeaponListFix_DispatchCommand( "drop" ));
		TASSERT( CL_WeaponListFix_HasWeapon( shotgun ));
		TASSERT( !CL_WeaponListFix_PrepareDrop( NULL, dropCommand, sizeof( dropCommand )));
		TASSERT_STR( dropCommand, "drop \"weapon_shotgun\"\n" );
		TASSERT( shotgun->owned_hint && !CL_WeaponListFix_HasWeapon( shotgun ));
		CL_WeaponListFix_OnUserMessage( "CurWeapon", sizeof( crowbarCurrent ), crowbarCurrent );
		TASSERT( !CL_WeaponListFix_HasWeapon( shotgun ));
		TASSERT( CL_WeaponListFix_HasWeapon( crowbar ));
		cl.time += CL_WEAPONLISTFIX_DROP_COOLDOWN + 0.01;
		TASSERT( !CL_WeaponListFix_PrepareDrop( NULL, dropCommand, sizeof( dropCommand )));
		TASSERT_STR( dropCommand, "drop \"weapon_crowbar\"\n" );
		TASSERT( crowbar->owned_hint && !CL_WeaponListFix_HasWeapon( crowbar ));
		crowbarCurrent[0] = 0;
		CL_WeaponListFix_OnUserMessage( "CurWeapon", sizeof( crowbarCurrent ), crowbarCurrent );
		crowbarCurrent[0] = 1;
		cl.time += CL_WEAPONLISTFIX_DROP_TIMEOUT + 0.01;
		CL_WeaponListFix_AppendMove( &idle );
		TASSERT( CL_WeaponListFix_HasWeapon( crowbar ));
		TASSERT( CL_WeaponListFix_GetLayout( crowbar, &pickupRow, NULL ));
		TASSERT_EQp( CL_WeaponListFix_PickWeaponInSlot( pickupRow ), crowbar );
		CL_WeaponListFix_PickupWeapon( shotgun );
		TASSERT( !CL_WeaponListFix_PrepareDrop( "weapon_shotgun", dropCommand, sizeof( dropCommand )));
		TASSERT_STR( dropCommand, "drop \"weapon_shotgun\"\n" );
		TASSERT_EQi( cl_weaponlistfix_state.drop_pending, 247 );
		TASSERT( CL_WeaponListFix_HasWeapon( crowbar ));
		CL_WeaponListFix_PickupWeapon( shotgun );
		CL_WeaponListFix_OnUserMessage( "CurWeapon", sizeof( crowbarCurrent ), crowbarCurrent );
		TASSERT( CL_WeaponListFix_HasWeapon( shotgun ));
		TASSERT( CL_WeaponListFix_HasWeapon( crowbar ));
	}
	cl.time += CL_WEAPONLISTFIX_DROP_TIMEOUT + 0.01;
	TASSERT( !CL_WeaponListFix_PrepareDrop( "weapon_missing", dropCommand, sizeof( dropCommand )));
	TASSERT( !dropCommand[0] && CL_WeaponListFix_HasWeapon( crowbar ));
	TASSERT( CL_WeaponListFix_PrepareDrop( NULL, NULL, 0 ));
	CL_WeaponListFix_ClearPickupRows();
	for( int id = 245; id <= 248; id++ )
	{
		CL_WeaponListFix_AddUnknownWeapon( id );
		CL_WeaponListFix_NotePickupRow( id );
	}
	CL_WeaponListFix_NotePickupRow( 245 );
	TASSERT_EQi( wl_pickup_hist_ids[WL_PICKUP_ROWS_MAX - 1], 245 );
	CL_WeaponListFix_NotePickupRow( 249 );
	TASSERT_EQi( wl_pickup_hist_ids[0], 247 );
	TASSERT_EQi( wl_pickup_hist_ids[WL_PICKUP_ROWS_MAX - 2], 245 );
	TASSERT_EQi( wl_pickup_hist_ids[WL_PICKUP_ROWS_MAX - 1], 249 );
	cl_weaponlistfix.value = savedMode;
	cls.state = savedConnection;
	cl_weaponlistfix_state = saved;
	cl.time = savedTime;
}
#endif

static void CL_WeaponListFix_ShowMenu( const cl_weaponlistfix_weapon_t *weapon )
{
	if( !weapon )
		return;

	cl_weaponlistfix_state.selected_weapon = weapon->id;
	CL_WeaponListFix_GetLayout( weapon, &cl_weaponlistfix_state.display_slot, NULL );
	cl_weaponlistfix_state.expire_time = cl.time + CL_WEAPONLISTFIX_MENU_LIFETIME;
}

static void CL_WeaponListFix_SelectWeapon( cl_weaponlistfix_weapon_t *weapon )
{
	cl_weaponlistfix_state.alt_pending = 0;
	CL_WeaponListFix_CancelRetirement();
	if( !weapon || COM_StringEmpty( weapon->name ))
		return;

	CL_WeaponListFix_ShowMenu( weapon );

	// Primary channel: Sven Co-op consumes usercmd.weaponselect, so stash the
	// pending id and let CL_WeaponListFix_AppendMove write it into the usercmd
	// during CL_CreateMove.
	if( weapon->id > 0 && weapon->id <= 255 )
	{
		cl_weaponlistfix_state.select_pending = weapon->id;

		// Mirror the selection through the weapon_<class> string command too:
		// the Sven server switches on it (console weapon_crowbar is user-verified).
		// The automatic weapon_<id> fallbacks are never sent, the server would
		// reject them.
		if( CL_WeaponListFix_HasRealName( weapon ))
			CL_WeaponListFix_SendWeaponCmd( weapon->name );
	}
}

void CL_WeaponListFix_AppendMove( usercmd_t *cmd )
{
	if( !cmd )
		return;
	if( cl_weaponlistfix_state.drop_pending && ( cl.time < cl_weaponlistfix_state.drop_pending_time
		|| cl.time - cl_weaponlistfix_state.drop_pending_time > CL_WEAPONLISTFIX_DROP_TIMEOUT ))
	{
		if( Cvar_VariableInteger( "cl_goldsrc_debug" ) >= 1 )
			Con_DPrintf( "CL_WeaponListFix: unresolved drop expired id=%d\n", cl_weaponlistfix_state.drop_pending );
		cl_weaponlistfix_state.drop_pending = 0;
		cl_weaponlistfix_state.drop_pending_active = false;
	}
	if( cmd->weaponselect || cl_weaponlistfix_state.select_pending )
		CL_WeaponListFix_CancelRetirement();
	cl_weaponlistfix_weapon_t *weapon = CL_WeaponListFix_GetWeapon( cl_weaponlistfix_state.active_weapon );
	if( cmd->buttons & ( IN_ATTACK | IN_ATTACK2 | IN_ALT1 ))
		cl_weaponlistfix_state.last_attack_time = cl.time;
	if( cl_weaponlistfix.value && cls.state == ca_active && !cl_weaponlistfix_state.weapondata_valid
		&& weapon && CL_WeaponListFix_HasWeapon( weapon ) && ( weapon->flags & CL_WEAPONLISTFIX_EXHAUSTIBLE )
		&& ( weapon->flags & CL_WEAPONLISTFIX_SELECTONEMPTY )
		&& cl.time >= cl_weaponlistfix_state.attack_block_until
		&& !cmd->weaponselect && !cl_weaponlistfix_state.select_pending
		&& ( cmd->buttons & ( IN_ATTACK | IN_ATTACK2 )))
	{
		cl_weaponlistfix_state.attack_pending = weapon->id;
		cl_weaponlistfix_state.attack_pending_time = cl.time;
	}
	if( cl_weaponlistfix_state.select_pending > 0 )
	{
		cmd->weaponselect = (byte)cl_weaponlistfix_state.select_pending;
		cl_weaponlistfix_state.select_pending = 0;
	}
}

void CL_WeaponListFix_Reset( void )
{
	int i;

	memset( &cl_weaponlistfix_state, 0, sizeof( cl_weaponlistfix_state ));

	for( i = 0; i < CL_WEAPONLISTFIX_MAX_WEAPONS; i++ )
		cl_weaponlistfix_state.weapons[i].order_index = -1;

	cl_weaponlistfix_state.active_weapon = -1;
	cl_weaponlistfix_state.drop_pending = 0;
	cl_weaponlistfix_state.drop_pending_time = 0;
	cl_weaponlistfix_state.selected_weapon = -1;
	cl_weaponlistfix_state.select_pending = 0;
	cl_weaponlistfix_state.display_slot = -1;
	cl_weaponlistfix_state.menu_valid_slots = 0;

	// Fresh session: stale id->row pairs would mislabel new weapons.
	CL_WeaponListFix_ClearPickupRows();

	// Scan for unknown weapons after reset (e.g., on map change or connection)
	if( cl_weaponlistfix.value )
		CL_WeaponListFix_ScanForUnknownWeapons();
}

qboolean CL_WeaponListFix_DispatchCommand( const char *cmd_name )
{
	cl_weaponlistfix_weapon_t *weapon = NULL;

	if( !cl_weaponlistfix.value )
		return false;
	if( COM_StringEmpty( cmd_name ))
		return false;
	if( cls.state < ca_connected )
		return false;

	if( !Q_stricmp( cmd_name, "+alt1" ))
	{
		weapon = CL_WeaponListFix_GetWeapon( cl_weaponlistfix_state.active_weapon );
		cl_weaponlistfix_state.alt_pending = 0;
		if( cls.state == ca_active && !cl_weaponlistfix_state.weapondata_valid
			&& weapon && weapon->real_name && CL_WeaponListFix_HasWeapon( weapon )
			&& weapon->ammo1 < 0 && weapon->ammo2 < 0 && weapon->clip <= 0 )
		{
			cl_weaponlistfix_state.alt_pending = weapon->id;
			cl_weaponlistfix_state.alt_pending_time = cl.time;
		}
		return false;
	}
	if( !Q_strncmp( cmd_name, "weapon_", 7 ) || !Q_strncmp( cmd_name, "slot", 4 )
		|| !Q_stricmp( cmd_name, "invnext" ) || !Q_stricmp( cmd_name, "invprev" )
		|| !Q_stricmp( cmd_name, "lastinv" ) || !Q_stricmp( cmd_name, "drop" ))
	{
		cl_weaponlistfix_state.alt_pending = 0;
		CL_WeaponListFix_CancelRetirement();
	}

	// slot1..slot9 are swallowed ONLY in the aggressive cl_weaponlistfix 2 mode.
	// In mode 1 the keys stay on the vanilla path so server-side menus
	// (Sven vote/buy selections) keep working; only the cycling keys
	// (invnext/invprev) stay on the engine inventory in both modes.

	// remember a console weapon_<classname> switch: the server recognises it
	// (user-verified) and will answer with CurWeapon for that weapon. Cache the
	// class name so CurWeapon can bind it to the real id instead of the
	// automatic weapon_<id> fallback. Don't swallow the command: it has to
	// keep travelling to the server to perform the actual switch.
	if( !Q_strncmp( cmd_name, "weapon_", 7 ))
	{
		Q_strncpy( cl_weaponlistfix_state.pending_name, cmd_name, sizeof( cl_weaponlistfix_state.pending_name ));
		cl_weaponlistfix_state.pending_time = cl.time;
		return false;
	}

	if( !Q_stricmp( cmd_name, "drop" ))
		return false;

	if( cmd_name[0] == 's' && cmd_name[1] == 'l' && cmd_name[2] == 'o' &&
	    cmd_name[3] == 't' && cmd_name[4] >= '1' && cmd_name[4] <= '9' && cmd_name[5] == '\0' )
	{
		// Slot keys address the VISIBLE inventory rows 1:1:
		// slotN cycles the weapons shown in row N-1. Rows are filled
		// round-robin by arrival order (GetLayout), so every row fills up
		// instead of following Sven's gappy tall layout. Rows beyond the
		// visible count stay empty -> vanilla path.
		int row = cmd_name[4] - '1';

		// Server ShowMenu selections stay on the client HUD path. With no
		// matching server-menu slot, mode 2 routes the key to WeaponListFix.
		if( cl_weaponlistfix_state.menu_valid_slots & BIT( row ))
		{
			cl_weaponlistfix_state.menu_valid_slots = 0;
			return false;
		}

		if( cl_weaponlistfix.value < 2.0f )
			return false;

		weapon = CL_WeaponListFix_PickWeaponInSlot( row );
		if( !weapon )
			return false; // empty bucket: keep the vanilla path alive

		if( Cvar_VariableInteger( "cl_goldsrc_debug" ) >= 1 )
			Con_DPrintf( "CL_WeaponListFix: slotkey=%s row=%d -> id=%d %s\n",
			cmd_name, row, weapon->id, weapon->name );

		CL_WeaponListFix_SelectWeapon( weapon );
		return true;
	}

	if( !Q_stricmp( cmd_name, "invnext" ))
	{
		int current = cl_weaponlistfix_state.selected_weapon > 0 ? cl_weaponlistfix_state.selected_weapon : cl_weaponlistfix_state.active_weapon;
		weapon = CL_WeaponListFix_FindRelative( current, 1 );
		if( weapon )
			CL_WeaponListFix_SelectWeapon( weapon );
		return true;
	}

	if( !Q_stricmp( cmd_name, "invprev" ))
	{
		int current = cl_weaponlistfix_state.selected_weapon > 0 ? cl_weaponlistfix_state.selected_weapon : cl_weaponlistfix_state.active_weapon;
		weapon = CL_WeaponListFix_FindRelative( current, -1 );
		if( weapon )
			CL_WeaponListFix_SelectWeapon( weapon );
		return true;
	}

	return false;
}

static qboolean CL_WeaponListFix_IsFixed( const char *name )
{
	int row, pos;

	return CL_WeaponListFix_FixedRow( name, &row, &pos );
}

static int CL_WeaponListFix_CompareWeapons( const void *a, const void *b )
{
	int id1 = *(const int *)a;
	int id2 = *(const int *)b;
	cl_weaponlistfix_weapon_t *w1 = &cl_weaponlistfix_state.weapons[id1];
	cl_weaponlistfix_weapon_t *w2 = &cl_weaponlistfix_state.weapons[id2];
	int slot1, pos1, slot2, pos2;
	qboolean fixed1, fixed2;

	CL_WeaponListFix_GetLayout( w1, &slot1, &pos1 );
	CL_WeaponListFix_GetLayout( w2, &slot2, &pos2 );

	if( slot1 != slot2 )
		return slot1 - slot2;
	if( pos1 != pos2 )
		return pos1 - pos2;
	// Same cell (a round-robin weapon can land on a fixed weapon's
	// coordinates): fixed-table weapons always come first, so e.g.
	// weapon_crowbar is unconditionally first in slot 1. Final tiebreak
	// is arrival order: fully deterministic, no qsort coin flips.
	fixed1 = CL_WeaponListFix_IsFixed( w1->name );
	fixed2 = CL_WeaponListFix_IsFixed( w2->name );
	if( fixed1 != fixed2 )
		return fixed2 - fixed1;
	return w1->order_index - w2->order_index;
}

void CL_WeaponListFix_OnUserMessage( const char *pszName, int iSize, void *pbuf )
{
	if( Q_stricmp( pszName, "AmmoX" ))
		cl_weaponlistfix_state.zero_ammo_count = 0;
	if( !Q_stricmp( pszName, "AmmoPickup" ))
	{
		cl_weaponlistfix_msg_t msg;
		if( !pbuf || iSize != 5 )
			return;
		CL_WeaponListFix_MsgInit( &msg, pbuf, iSize );
		int ammo = CL_WeaponListFix_ReadByte( &msg );
		if( CL_WeaponListFix_ReadLong( &msg ) > 0 )
			CL_WeaponListFix_RecoverAmmoWeapon( ammo );
		return;
	}
	if( !Q_stricmp( pszName, "AmmoX" ))
	{
		cl_weaponlistfix_msg_t msg;
		if( !pbuf || iSize != 5 )
			return;
		CL_WeaponListFix_MsgInit( &msg, pbuf, iSize );
		int ammo = CL_WeaponListFix_ReadByte( &msg );
		CL_WeaponListFix_UpdateAmmo( ammo, CL_WeaponListFix_ReadLong( &msg ));
		return;
	}
	if( !Q_stricmp( pszName, "ShowMenu" ))
	{
		cl_weaponlistfix_msg_t msg;
		CL_WeaponListFix_MsgInit( &msg, pbuf, iSize );
		cl_weaponlistfix_state.menu_valid_slots = CL_WeaponListFix_ReadShort( &msg );
		return;
	}

	if( !Q_stricmp( pszName, "WeaponList" ))
	{
		cl_weaponlistfix_msg_t msg;
		char name[64];
		cl_weaponlistfix_weapon_t *weapon;
		int ammo1, max1, ammo2, max2, flags, slot, slot_pos;
		int id;

		CL_WeaponListFix_MsgInit( &msg, pbuf, iSize );
		CL_WeaponListFix_ReadString( &msg, name, sizeof( name ));

		// Sven Co-op server (server.dll:0x10202560, binary-verified) writes
		// WeaponList as STRING + BYTE(ammo1 idx) + LONG(ammo1 max) + BYTE(ammo2 idx)
		// + LONG(ammo2 max) + BYTE(slot) + BYTE(pos) + SHORT(id) + BYTE(flags),
		// which matches client.dll's reader (0x100046A0). The previous LONG+LONG
		// read drifted the whole message, so real weapon names never reached the
		// ids CurWeapon reports and the menu showed auto-generated weapon_<id>
		// fallbacks (e.g. weapon_30) instead of weapon_crowbar.
		ammo1 = CL_WeaponListFix_ReadChar( &msg );
		max1 = CL_WeaponListFix_ReadLong( &msg );
		ammo2 = CL_WeaponListFix_ReadChar( &msg );
		max2 = CL_WeaponListFix_ReadLong( &msg );
		slot = CL_WeaponListFix_ReadByte( &msg ); // weapon slot (Sven sends real slot here)
		slot_pos = CL_WeaponListFix_ReadByte( &msg ); // slot position
		id = CL_WeaponListFix_ReadShort( &msg );
		flags = CL_WeaponListFix_ReadByte( &msg );

		if( !CL_WeaponListFix_IsUsefulWeapon( name, id ))
			return;

		weapon = &cl_weaponlistfix_state.weapons[id];

		if( !weapon->valid )
		{
			if( cl_weaponlistfix_state.count >= CL_WEAPONLISTFIX_MAX_WEAPONS )
				return;

			weapon->order_index = cl_weaponlistfix_state.count;
			weapon->slot = -1;
			weapon->slot_pos = -1;
			cl_weaponlistfix_state.order[cl_weaponlistfix_state.count++] = id;
		}

		weapon->valid = true;
		weapon->id = id;
		weapon->slot = slot;
		weapon->slot_pos = slot_pos;
		weapon->ammo1 = ammo1;
		weapon->max1 = ( max1 == 255 ) ? -1 : max1;
		weapon->ammo2 = ammo2;
		weapon->max2 = ( max2 == 255 ) ? -1 : max2;
		weapon->flags = flags;
		Q_strncpy( weapon->name, name, sizeof( weapon->name ));
		weapon->real_name = true; // server-provided class name, safe to send back
		if( Cvar_VariableInteger( "cl_goldsrc_debug" ) >= 1 )
			Con_DPrintf( "CL_WeaponListFix: WeaponList %s id=%d slot=%d pos=%d\n", name, id, slot, slot_pos );

		// sort weapons by slot and pos for better navigation
		qsort( cl_weaponlistfix_state.order, cl_weaponlistfix_state.count, sizeof( int ), CL_WeaponListFix_CompareWeapons );
		return;
	}

	if( !Q_stricmp( pszName, "CurWeapon" ))
	{
		cl_weaponlistfix_msg_t msg;
		int state;
		int id;
		int clip;
		int ammo;
		cl_weaponlistfix_weapon_t *weapon;
		if( !pbuf || ( iSize != 3 && iSize != 11 ))
			return;

		CL_WeaponListFix_MsgInit( &msg, pbuf, iSize );
		state = CL_WeaponListFix_ReadByte( &msg );
		if( iSize == 3 )
		{
			id = CL_WeaponListFix_ReadByte( &msg );
			clip = CL_WeaponListFix_ReadChar( &msg );
			ammo = -1;
			if( id == 0 )
				id = -1;
		}
		else
		{
			id = CL_WeaponListFix_ReadShort( &msg );
			clip = CL_WeaponListFix_ReadLong( &msg );
			ammo = CL_WeaponListFix_ReadLong( &msg );
		}

		// server sends 255 instead of -1 for infinite clip/ammo
		if( clip == 0xFF )
			clip = -1;
		if( ammo == 0xFF )
			ammo = -1;

		if( id < 1 )
		{
			CL_WeaponListFix_NoActiveWeapon( state, id, clip, ammo );
			return;
		}

		// Auto-detect unknown weapons
		CL_WeaponListFix_ScanForUnknownWeapons();

		weapon = CL_WeaponListFix_GetWeapon( id );
		if( !weapon )
		{
			// unknown weapon: if a console weapon_<name> switch was observed
			// right before this CurWeapon, register it under that class name;
			// otherwise let the auto-scan fall back to weapon_<id>
			if( ( state & 1 ) && id != cl_weaponlistfix_state.active_weapon
				&& cl_weaponlistfix_state.pending_name[0] &&
			    cl.time - cl_weaponlistfix_state.pending_time <= CL_WEAPONLISTFIX_PENDING_TIMEOUT )
			{
				weapon = CL_WeaponListFix_AddNamedWeapon( id, cl_weaponlistfix_state.pending_name );
				cl_weaponlistfix_state.pending_name[0] = '\0';
			}
			else
			{
				CL_WeaponListFix_AddUnknownWeapon( id );
				weapon = CL_WeaponListFix_GetWeapon( id );
			}
		}

		if( !weapon )
			return;

		// a console weapon_<name> switch put the real class name on this id;
		// the automatic weapon_<id> fallback gets replaced so the inventory
		// shows weapon_crowbar instead of weapon_31
		if( ( state & 1 ) && cl_weaponlistfix_state.pending_name[0] )
		{
			if( cl.time - cl_weaponlistfix_state.pending_time > CL_WEAPONLISTFIX_PENDING_TIMEOUT )
			{
				cl_weaponlistfix_state.pending_name[0] = '\0';
			}
			else if( id != cl_weaponlistfix_state.active_weapon )
			{
				if( !CL_WeaponListFix_HasRealName( weapon ))
				{
					Q_strncpy( weapon->name, cl_weaponlistfix_state.pending_name, sizeof( weapon->name ));
					weapon->real_name = true; // console-observed switch, server answers it
				}
				cl_weaponlistfix_state.pending_name[0] = '\0';
			}
		}

		CL_WeaponListFix_ObserveWeaponAmmo( weapon, clip, ammo );
		if( !cl_weaponlistfix_state.weapondata_valid && weapon->removed_hint
			&& weapon->ammo_recoverable && ( weapon->flags & CL_WEAPONLISTFIX_EXHAUSTIBLE )
			&& !( weapon->flags & CL_WEAPONLISTFIX_SELECTONEMPTY )
			&& CL_WeaponListFix_KnownEmpty( weapon ))
			return;
		if( state & 1 ) CL_WeaponListFix_ConfirmRetirement( id );
		if( state & 1 ) weapon->removed_hint = false;
		weapon->owned_hint = !weapon->removed_hint;

		if( ( state & 1 ) )
		{
			cl_weaponlistfix_state.strip_pending = false;
			cl_weaponlistfix_state.no_active_reset = false;
			qboolean suppress_drop = ( cl_weaponlistfix_state.drop_pending == id &&
				cl.time - cl_weaponlistfix_state.drop_pending_time <= CL_WEAPONLISTFIX_DROP_TIMEOUT );
			if( suppress_drop )
			{
				cl_weaponlistfix_state.drop_pending_active = true;
				weapon->owned_hint = true;
				weapon->removed_hint = false;
			}
			else
			{
				if( cl_weaponlistfix_state.active_weapon != id )
					cl_weaponlistfix_state.selected_weapon = id;
				cl_weaponlistfix_state.active_weapon = id;
				CL_WeaponListFix_ConfirmDrop( id );
			}
		}

		if( state & 1 ) CL_WeaponListFix_ConfirmAlternateAction( id );
		CL_WeaponListFix_PruneExhaustedWeapons();
		return;
	}

	if( !Q_stricmp( pszName, "WeapPickup" ))
	{
		cl_weaponlistfix_msg_t msg;
		int id;
		cl_weaponlistfix_weapon_t *weapon;

		if( !pbuf || ( iSize != 2 && iSize != 4 ))
			return;
		CL_WeaponListFix_MsgInit( &msg, pbuf, iSize );
		id = iSize == 4 ? CL_WeaponListFix_ReadLong( &msg ) : CL_WeaponListFix_ReadShort( &msg );
		if( id <= 0 || id >= CL_WEAPONLISTFIX_MAX_WEAPONS )
			return;

		// Auto-detect unknown weapons
		CL_WeaponListFix_ScanForUnknownWeapons();

		weapon = CL_WeaponListFix_GetWeapon( id );

		// A pickup is ownership proof even for ids never seen in WeaponList/
		// CurWeapon/CustWeapon (e.g. custom weapons granted mid-map). Register
		// them instead of dropping the message, otherwise they stay invisible
		// until first wielded.
		if( !weapon && id > 0 && id < CL_WEAPONLISTFIX_MAX_WEAPONS )
		{
			CL_WeaponListFix_AddUnknownWeapon( id );
			weapon = CL_WeaponListFix_GetWeapon( id );
		}

		if( weapon )
		{
			CL_WeaponListFix_PickupWeapon( weapon );
			CL_WeaponListFix_NotePickupRow( id );
		}
		return;
	}

	if( !Q_stricmp( pszName, "CustWeapon" ))
	{
		cl_weaponlistfix_msg_t msg;
		int id;
		char sprdir[64];
		cl_weaponlistfix_weapon_t *weapon;

		CL_WeaponListFix_MsgInit( &msg, pbuf, iSize );
		id = CL_WeaponListFix_ReadShort( &msg );
		CL_WeaponListFix_ReadString( &msg, sprdir, sizeof( sprdir ));

		if( id <= 0 || id >= CL_WEAPONLISTFIX_MAX_WEAPONS )
			return;

		// Stock client.dll (MsgFunc_CustWeapon 0x100047d0) stores this string
		// at WEAPON+0x1b5 and LoadWeaponSprites builds "sprites/<dir>/<w>.txt"
		// from it: it is a SPRITE SUBDIRECTORY (e.g. custom map weapons under
		// "hunger/weapons"), never a class name. Storing it as weapon->name
		// used to paint "hunger/weapons" into the inventory and send that path
		// back as the select command, which the server ignores — customs could
		// never be switched. Keep identity (WeaponList/CurWeapon name) intact
		// and record only the sprite dir.
		weapon = CL_WeaponListFix_GetWeapon( id );
		if( !weapon )
		{
			CL_WeaponListFix_AddUnknownWeapon( id );
			weapon = CL_WeaponListFix_GetWeapon( id );
		}
		if( weapon )
			Q_strncpy( weapon->sprdir, sprdir, sizeof( weapon->sprdir ));
		return;
	}

	if( !Q_stricmp( pszName, "HideWeapon" ))
	{
		cl_weaponlistfix_msg_t msg;

		CL_WeaponListFix_MsgInit( &msg, pbuf, iSize );
		cl_weaponlistfix_state.hidehud_bits = CL_WeaponListFix_ReadByte( &msg );
	}


	if( !Q_stricmp( pszName, "ResetHUD" ))
	{
		CL_WeaponListFix_OnResetHUD();
		return;
	}
}

/*
====================
CL_WeaponListFix_OnResetHUD

Sven (re)spawn signal (svc 78). Death/strip leaves stale ownership behind:
without a reset the dead player's weapons stay selectable forever. Mirror the
real client (inventory cleared on HUD reset): forget ownership + selection but
KEEP the static WeaponList defs (names/slots) — fresh InvAdd/CurWeapon/
WeapPickup grants re-arm owned_hint right after spawn.
====================
*/
void CL_WeaponListFix_OnResetHUD( void )
{
	int i;

	if( !cl_weaponlistfix.value )
		return;

	for( i = 0; i < CL_WEAPONLISTFIX_MAX_WEAPONS; i++ )
	{
		cl_weaponlistfix_state.weapons[i].owned_hint = false;
		cl_weaponlistfix_state.weapons[i].removed_hint = false;
		cl_weaponlistfix_state.weapons[i].exhausted_hint = false;
		cl_weaponlistfix_state.weapons[i].ammo_confirmed = false;
		cl_weaponlistfix_state.weapons[i].ammo_recoverable = false;
	}
	cl_weaponlistfix_state.alt_pending = 0;
	cl_weaponlistfix_state.zero_ammo_count = 0;
	cl_weaponlistfix_state.attack_pending = 0;
	cl_weaponlistfix_state.retire_pending = 0;
	cl_weaponlistfix_state.attack_block_until = 0;
	cl_weaponlistfix_state.strip_pending = false;
	cl_weaponlistfix_state.strip_pending_time = 0;
	cl_weaponlistfix_state.no_active_reset = false;
	cl_weaponlistfix_state.no_active_time = 0;
	memset( cl_weaponlistfix_state.ammo_valid, 0, sizeof( cl_weaponlistfix_state.ammo_valid ));
	cl_weaponlistfix_state.active_weapon = -1;
	cl_weaponlistfix_state.drop_pending = 0;
	cl_weaponlistfix_state.drop_pending_time = 0;
	cl_weaponlistfix_state.drop_command_valid = false;
	cl_weaponlistfix_state.drop_command_time = 0;
	cl_weaponlistfix_state.selected_weapon = -1;
	cl_weaponlistfix_state.select_pending = 0;
}



/*
====================
CL_CreatePlaylist

Create a default valve playlist
====================
*/
static void CL_CreatePlaylist( const char *filename )
{
	file_t	*f;

	f = FS_Open( filename, "w", false );
	if( !f )
	{
		Con_Printf( S_ERROR "%s: can't open %s for write\n", __func__, filename );
		return;
	}

	// make standard cdaudio playlist
	FS_Print( f, "blank\n" );		// #1
	FS_Print( f, "Half-Life01.mp3\n" );	// #2
	FS_Print( f, "Prospero01.mp3\n" );	// #3
	FS_Print( f, "Half-Life12.mp3\n" );	// #4
	FS_Print( f, "Half-Life07.mp3\n" );	// #5
	FS_Print( f, "Half-Life10.mp3\n" );	// #6
	FS_Print( f, "Suspense01.mp3\n" );	// #7
	FS_Print( f, "Suspense03.mp3\n" );	// #8
	FS_Print( f, "Half-Life09.mp3\n" );	// #9
	FS_Print( f, "Half-Life02.mp3\n" );	// #10
	FS_Print( f, "Half-Life13.mp3\n" );	// #11
	FS_Print( f, "Half-Life04.mp3\n" );	// #12
	FS_Print( f, "Half-Life15.mp3\n" );	// #13
	FS_Print( f, "Half-Life14.mp3\n" );	// #14
	FS_Print( f, "Half-Life16.mp3\n" );	// #15
	FS_Print( f, "Suspense02.mp3\n" );	// #16
	FS_Print( f, "Half-Life03.mp3\n" );	// #17
	FS_Print( f, "Half-Life08.mp3\n" );	// #18
	FS_Print( f, "Prospero02.mp3\n" );	// #19
	FS_Print( f, "Half-Life05.mp3\n" );	// #20
	FS_Print( f, "Prospero04.mp3\n" );	// #21
	FS_Print( f, "Half-Life11.mp3\n" );	// #22
	FS_Print( f, "Half-Life06.mp3\n" );	// #23
	FS_Print( f, "Prospero03.mp3\n" );	// #24
	FS_Print( f, "Half-Life17.mp3\n" );	// #25
	FS_Print( f, "Prospero05.mp3\n" );	// #26
	FS_Print( f, "Suspense05.mp3\n" );	// #27
	FS_Print( f, "Suspense07.mp3\n" );	// #28
	FS_Close( f );
}

/*
====================
CL_InitCDAudio

Initialize CD playlist
====================
*/
static void CL_InitCDAudio( const char *filename )
{
	string	token;
	int	c = 0;

	if( !FS_FileExists( filename, false ))
	{
		// create a default playlist
		CL_CreatePlaylist( filename );
	}

	byte *afile = FS_LoadFile( filename, NULL, false );
	if( !afile ) return;

	char *pfile = (char *)afile;

	// format: trackname\n [num]
	while(( pfile = COM_ParseFile( pfile, token, sizeof( token ))) != NULL )
	{
		if( !Q_stricmp( token, "blank" ))
		{
			clgame.cdtracks[c][0] = '\0';
		}
		else if( token[0] == '/' ) // allow custom path
		{
			Q_strncpy( clgame.cdtracks[c], &token[1], sizeof( clgame.cdtracks[c] ));
		}
		else
		{
			Q_snprintf( clgame.cdtracks[c], sizeof( clgame.cdtracks[c] ),
				"media/%s", token );
		}

		if( ++c > MAX_CDTRACKS - 1 )
		{
			Con_Reportf( S_WARN "%s: too many tracks %i in %s\n", __func__, MAX_CDTRACKS, filename );
			break;
		}
	}

	Mem_Free( afile );
}

/*
=============
CL_AdjustXPos

adjust text by x pos
=============
*/
static int CL_AdjustXPos( float x, int width, int totalWidth )
{
	int	xPos;

	if( x == -1 )
	{
		xPos = ( clgame.scrInfo.iWidth - width ) * 0.5f;
	}
	else
	{
		if ( x < 0 )
			xPos = (1.0f + x) * clgame.scrInfo.iWidth - totalWidth;	// Alight right
		else // align left
			xPos = x * clgame.scrInfo.iWidth;
	}

	if( xPos + width > clgame.scrInfo.iWidth )
		xPos = clgame.scrInfo.iWidth - width;
	else if( xPos < 0 )
		xPos = 0;

	return xPos;
}

/*
=============
CL_AdjustYPos

adjust text by y pos
=============
*/
static int CL_AdjustYPos( float y, int height )
{
	int	yPos;

	if( y == -1 ) // centered?
	{
		yPos = ( clgame.scrInfo.iHeight - height ) * 0.5f;
	}
	else
	{
		// Alight bottom?
		if( y < 0 )
			yPos = (1.0f + y) * clgame.scrInfo.iHeight - height; // Alight bottom
		else // align top
			yPos = y * clgame.scrInfo.iHeight;
	}

	if( yPos + height > clgame.scrInfo.iHeight )
		yPos = clgame.scrInfo.iHeight - height;
	else if( yPos < 0 )
		yPos = 0;

	return yPos;
}

/*
=============
CL_CenterPrint

print centerscreen message
=============
*/
void CL_CenterPrint( const char *text, float y )
{
	cl_font_t *font = Con_GetCurFont();

	if( COM_StringEmptyOrNULL( text ))
	{
		clgame.centerPrint.time = 0.0f;
		clgame.centerPrint.message[0] = '\0';
		return;
	}
	if( !font || !font->valid )
		return;

	clgame.centerPrint.totalWidth = 0;
	clgame.centerPrint.time = cl.time;
	Q_strncpy( clgame.centerPrint.message, text, sizeof( clgame.centerPrint.message ));

	CL_DrawStringLen( font,
		clgame.centerPrint.message,
		&clgame.centerPrint.totalWidth,
		&clgame.centerPrint.totalHeight,
		FONT_DRAW_HUD | FONT_DRAW_UTF8 );

	if( font->charHeight )
		clgame.centerPrint.lines = clgame.centerPrint.totalHeight / font->charHeight;
	else clgame.centerPrint.lines = 1;

	clgame.centerPrint.y = CL_AdjustYPos( y, clgame.centerPrint.totalHeight );
}

/*
====================
SPR_AdjustSize

draw hudsprite routine
====================
*/
void SPR_AdjustSize( float *x, float *y, float *w, float *h )
{
	if( refState.width == clgame.scrInfo.iWidth && refState.height == clgame.scrInfo.iHeight )
		return;

	// scale for screen sizes
	float xscale = refState.width / (float)clgame.scrInfo.iWidth;
	float yscale = refState.height / (float)clgame.scrInfo.iHeight;

	*x *= xscale;
	*y *= yscale;
	*w *= xscale;
	*h *= yscale;
}

/*
====================
SayText_AdjustSize

scale saytext independent of hud_scale, using hud_saytext_scale
====================
*/
void SayText_AdjustSize( float *x, float *y, float *w, float *h )
{
	float scale = hud_saytext_scale.value;

	if( scale == 0.0f || scale == 1.0f )
		return; // scaling disabled

	// same virtual resolution semantics as hud_scale
	if( scale >= 320.0f )
		scale = refState.width / scale;

	*x *= scale;
	*y *= scale;
	*w *= scale;
	*h *= scale;
}

static void SPR_AdjustTexCoords( int texnum, float width, float height, float *s1, float *t1, float *s2, float *t2 )
{
	const qboolean filtering = REF_GET_PARM( PARM_TEX_FILTERING, texnum );
	const int xremainder = refState.width % clgame.scrInfo.iWidth;
	const int yremainder = refState.height % clgame.scrInfo.iHeight;

	if(( filtering || xremainder ) && refState.width != clgame.scrInfo.iWidth )
	{
		// align to texel if scaling
		*s1 += 0.5f;
		*s2 -= 0.5f;
	}

	if(( filtering || yremainder ) && refState.height != clgame.scrInfo.iHeight )
	{
		// align to texel if scaling
		*t1 += 0.5f;
		*t2 -= 0.5f;
	}

	*s1 /= width;
	*t1 /= height;
	*s2 /= width;
	*t2 /= height;
}

/*
====================
SPR_DrawGeneric

draw hudsprite routine
====================
*/
// Submission counts distinguish HUD logic from a renderer visibility problem.
// Sample only while cl_goldsrc_debug is enabled; never query GPU state here.
static qboolean hud_trace_drawing;
static unsigned hud_trace_sprites, hud_trace_invalid, hud_trace_black;

static void SPR_DrawGeneric( int frame, float x, float y, float width, float height, const wrect_t *prc )
{
	float	s1, s2, t1, t2;

	if( width == -1 && height == -1 )
	{
		int	w, h;

		// assume we get sizes from image
		R_GetSpriteParms( &w, &h, NULL, frame, clgame.ds.pSprite );

		width = w;
		height = h;
	}

	int texnum = R_GetSpriteTexture( clgame.ds.pSprite, frame );
	if( texnum <= 0 || width <= 0 || height <= 0 )
		return;

	if( prc )
	{
		wrect_t	rc = *prc;

		// Sigh! some stupid modmakers set wrong rectangles in hud.txt
		if( rc.left <= 0 || rc.left >= width ) rc.left = 0;
		if( rc.top <= 0 || rc.top >= height ) rc.top = 0;
		if( rc.right <= 0 || rc.right > width ) rc.right = width;
		if( rc.bottom <= 0 || rc.bottom > height ) rc.bottom = height;

		s1 = rc.left;
		t1 = rc.top;
		s2 = rc.right;
		t2 = rc.bottom;

		// calc user-defined rectangle
		SPR_AdjustTexCoords( texnum, width, height, &s1, &t1, &s2, &t2 );
		width = rc.right - rc.left;
		height = rc.bottom - rc.top;
	}
	else
	{
		s1 = t1 = 0.0f;
		s2 = t2 = 1.0f;
	}

	// pass scissor test if supposed
	if( !CL_Scissor( &clgame.ds.scissor, &x, &y, &width, &height, &s1, &t1, &s2, &t2 ))
		return;

	// scale for screen sizes
	SPR_AdjustSize( &x, &y, &width, &height );
	ref.dllFuncs.Color4ub( clgame.ds.spriteColor[0], clgame.ds.spriteColor[1], clgame.ds.spriteColor[2], clgame.ds.spriteColor[3] );
	if( hud_trace_drawing )
	{
		hud_trace_sprites++;
		if( !texnum ) hud_trace_invalid++;
		if( !(clgame.ds.spriteColor[0] | clgame.ds.spriteColor[1] | clgame.ds.spriteColor[2]) )
			hud_trace_black++;
	}
	ref.dllFuncs.R_DrawStretchPic( x, y, width, height, s1, t1, s2, t2, texnum );
}

/*
=============
CL_DrawCenterPrint

called each frame
=============
*/
void CL_DrawCenterPrint( void )
{
	cl_font_t *font = Con_GetCurFont();
	byte	line[MAX_LINELENGTH];
	int	charHeight;

	if( !clgame.centerPrint.time )
		return;

	if(( cl.time - clgame.centerPrint.time ) >= scr_centertime.value )
	{
		// time expired
		clgame.centerPrint.time = 0.0f;
		return;
	}

	int y = clgame.centerPrint.y; // start y
	byte *colorDefault = g_color_table[7];
	char *pText = clgame.centerPrint.message;

	CL_DrawCharacterLen( font, 0, NULL, &charHeight );
	CL_SetFontRendermode( font );
	CL_SetFontColor( font, colorDefault );
	for( int i = 0; i < clgame.centerPrint.lines; i++ )
	{
		int lineLength = 0;
		int width = 0;

		while( *pText && *pText != '\n' && lineLength < MAX_LINELENGTH )
		{
			int number = Con_UtfProcessChar(( byte ) * pText );
			pText++;
			if( number == 0 )
				continue;

			line[lineLength] = number;
			int charWidth;
			CL_DrawCharacterLen( font, number, &charWidth, NULL );
			width += charWidth;
			lineLength++;
		}

		if( lineLength == MAX_LINELENGTH )
			lineLength--;

		pText++; // Skip LineFeed
		line[lineLength] = 0;

		int x = CL_AdjustXPos( -1, width, clgame.centerPrint.totalWidth );

		for( int j = 0; j < lineLength; j++ )
		{
			if( x >= 0 && y >= 0 && x <= refState.width )
				x += CL_DrawCharacter( x, y, line[j], NULL, font, FONT_DRAW_HUD | FONT_DRAW_NORENDERMODE | FONT_DRAW_NOCOLOR );
		}
		y += charHeight;
	}
}

static int V_FadeAlpha( screenfade_t *sf )
{
	int alpha;

	if( cl.time > sf->fadeReset && cl.time > sf->fadeEnd )
	{
		if( !FBitSet( sf->fadeFlags, FFADE_STAYOUT ))
			return 0;
	}

	if( FBitSet( sf->fadeFlags, FFADE_STAYOUT ))
	{
		alpha = sf->fadealpha;
		if( FBitSet( sf->fadeFlags, FFADE_OUT ) && sf->fadeTotalEnd > cl.time )
		{
			alpha += sf->fadeSpeed * ( sf->fadeTotalEnd - cl.time );
		}
		else
		{
			sf->fadeEnd = cl.time + 0.1;
		}
	}
	else
	{
		alpha = sf->fadeSpeed * ( sf->fadeEnd - cl.time );
		if( FBitSet( sf->fadeFlags, FFADE_OUT ))
		{
			alpha += sf->fadealpha;
		}
	}
	alpha = bound( 0, alpha, sf->fadealpha );

	return alpha;
}

/*
=============
CL_DrawScreenFade

fill screen with specfied color
can be modulated
=============
*/
static void CL_DrawScreenFade( void )
{
	screenfade_t	*sf = &clgame.fade;
	int alpha = V_FadeAlpha( sf );

	if( !alpha )
		return;

	if( !FBitSet( sf->fadeFlags, FFADE_MODULATE ))
	{
		ref.dllFuncs.GL_SetRenderMode( kRenderTransTexture );
		ref.dllFuncs.Color4ub( sf->fader, sf->fadeg, sf->fadeb, alpha );
	}
	else if( Host_IsQuakeCompatible( ))
	{
		// Quake Wrapper and Quake Remake use FFADE_MODULATE for item pickups
		// so hack the check here
		ref.dllFuncs.GL_SetRenderMode( kRenderTransAdd );
		ref.dllFuncs.Color4ub( sf->fader, sf->fadeg, sf->fadeb, alpha );
	}
	else
	{
		ref.dllFuncs.GL_SetRenderMode( kRenderScreenFadeModulate );

		ref.dllFuncs.Color4ub(
			(uint16_t)( sf->fader * alpha + ( 255 - alpha ) * 255 ) >> 8,
			(uint16_t)( sf->fadeg * alpha + ( 255 - alpha ) * 255 ) >> 8,
			(uint16_t)( sf->fadeb * alpha + ( 255 - alpha ) * 255 ) >> 8,
			255 );
	}

	ref.dllFuncs.R_DrawStretchPic( 0, 0, refState.width, refState.height, 0, 0, 1, 1,
		R_GetBuiltinTexture( REF_WHITE_TEXTURE ));
	ref.dllFuncs.Color4ub( 255, 255, 255, 255 );
}

/*
====================
CL_InitTitles

parse all messages that declared in titles.txt
and hold them into permament memory pool
====================
*/
static void CL_InitTitles( const char *filename )
{
	// clear out any old data that's sitting around.
	Mem_Free( clgame.titles );

	clgame.titles = NULL;
	clgame.numTitles = 0;

	fs_offset_t fileSize = 0;
	char *pMemFile = (char *)FS_LoadFile( filename, &fileSize, false );
	if( !pMemFile )
		return;

	clgame.titles = CL_TextMessageParse( clgame.mempool, pMemFile, fileSize, &clgame.numTitles );
	Mem_Free( pMemFile );
}

/*
====================
CL_HudMessage

Template to show hud messages
====================
*/
void CL_HudMessage( const char *pMessage )
{
	if( COM_StringEmptyOrNULL( pMessage ))
		return;

	if( Cvar_VariableInteger( "cl_goldsrc_debug" ) >= 1 )
		Con_Printf( "HUDMSG-DISPATCH: HudText payload=\"%s\"\n", pMessage );

	CL_DispatchUserMessage( "HudText", Q_strlen( pMessage ) + 1, (void *)pMessage );
}

/*
====================
CL_ParseTextMessage

Parse TE_TEXTMESSAGE
====================
*/
void CL_ParseTextMessage( sizebuf_t *msg )
{
	static int		msgindex = 0;

	// read channel ( 0 - auto)
	int channel = MSG_ReadByte( msg );

	if( channel <= 0 || channel > ( MAX_TEXTCHANNELS - 1 ))
	{
		channel = msgindex;
		msgindex = (msgindex + 1) & (MAX_TEXTCHANNELS - 1);
	}

	// grab message channel
	client_textmessage_t *text = &cl_textmessage[channel];

	text->x = (float)(MSG_ReadShort( msg ) / 8192.0f);
	text->y = (float)(MSG_ReadShort( msg ) / 8192.0f);
	text->effect = MSG_ReadByte( msg );
	text->r1 = MSG_ReadByte( msg );
	text->g1 = MSG_ReadByte( msg );
	text->b1 = MSG_ReadByte( msg );
	text->a1 = MSG_ReadByte( msg );
	text->r2 = MSG_ReadByte( msg );
	text->g2 = MSG_ReadByte( msg );
	text->b2 = MSG_ReadByte( msg );
	text->a2 = MSG_ReadByte( msg );
	text->fadein = (float)(MSG_ReadWord( msg ) / 256.0f );
	text->fadeout = (float)(MSG_ReadWord( msg ) / 256.0f );
	text->holdtime = (float)(MSG_ReadWord( msg ) / 256.0f );

	if( text->effect == 2 )
		text->fxtime = (float)(MSG_ReadWord( msg ) / 256.0f );
	else text->fxtime = 0.0f;

	// to prevent grab too long messages
	Q_strncpy( (char *)text->pMessage, MSG_ReadString( msg ), 2048 );

	if( Cvar_VariableInteger( "cl_goldsrc_debug" ) >= 1 )
		Con_Printf( "TEXTMSG: ch=%d x=%.3f y=%.3f effect=%d color1=%d,%d,%d,%d color2=%d,%d,%d,%d "
			"fadein=%.2f fadeout=%.2f hold=%.2f fxtime=%.2f name=\"%s\" msg=\"%s\"\n",
			channel, text->x, text->y, text->effect,
			text->r1, text->g1, text->b1, text->a1,
			text->r2, text->g2, text->b2, text->a2,
			text->fadein, text->fadeout, text->holdtime, text->fxtime,
			text->pName, (const char *)text->pMessage );

	CL_HudMessage( text->pName );
}

/*
====================
CL_GetMaxlients

Render callback for studio models
====================
*/
int GAME_EXPORT CL_GetMaxClients( void )
{
	return cl.maxclients;
}

/*
====================
CL_SoundFromIndex

return soundname from index
====================
*/
static const char *CL_SoundFromIndex( int index )
{
	// make sure what we in-bounds
	index = bound( 0, index, MAX_SOUNDS - 1 );
	int hSound = cl.sound_index[index];

	if( !hSound )
	{
		Con_DPrintf( S_ERROR "%s: invalid sound index %i\n", __func__, index );
		return NULL;
	}

	sfx_t *sfx = S_GetSfxByHandle( hSound );
	if( !sfx )
	{
		Con_DPrintf( S_ERROR "%s: bad sfx for index %i\n", __func__, index );
		return NULL;
	}

	return sfx->name;
}

/*
================
CL_EnableScissor

enable scissor test
================
*/
void CL_EnableScissor( scissor_state_t *scissor, int x, int y, int width, int height )
{
	scissor->x = x;
	scissor->y = y;
	scissor->width = width;
	scissor->height = height;
	scissor->test = true;
}

/*
================
CL_DisableScissor

disable scissor test
================
*/
void CL_DisableScissor( scissor_state_t *scissor )
{
	scissor->test = false;
}

/*
================
CL_Scissor

perform common scissor test
================
*/
qboolean CL_Scissor( const scissor_state_t *scissor, float *x, float *y, float *width, float *height, float *u0, float *v0, float *u1, float *v1 )
{
	if( !scissor->test )
		return true;

	// clip sub rect to sprite
	if( *width == 0 || *height == 0 )
		return false;

	if( *x + *width <= scissor->x )
		return false;
	if( *x >= scissor->x + scissor->width )
		return false;
	if( *y + *height <= scissor->y )
		return false;
	if( *y >= scissor->y + scissor->height )
		return false;

	float dudx = (*u1 - *u0) / *width;
	float dvdy = (*v1 - *v0) / *height;

	if( *x < scissor->x )
	{
		*u0 += (scissor->x - *x) * dudx;
		*width -= scissor->x - *x;
		*x = scissor->x;
	}

	if( *x + *width > scissor->x + scissor->width )
	{
		*u1 -= (*x + *width - (scissor->x + scissor->width)) * dudx;
		*width = scissor->x + scissor->width - *x;
	}

	if( *y < scissor->y )
	{
		*v0 += (scissor->y - *y) * dvdy;
		*height -= scissor->y - *y;
		*y = scissor->y;
	}

	if( *y + *height > scissor->y + scissor->height )
	{
		*v1 -= (*y + *height - (scissor->y + scissor->height)) * dvdy;
		*height = scissor->y + scissor->height - *y;
	}
	return true;
}

/*
=========
SPR_EnableScissor

=========
*/
static void GAME_EXPORT SPR_EnableScissor( int x, int y, int width, int height )
{
	// check bounds
	x = bound( 0, x, clgame.scrInfo.iWidth );
	y = bound( 0, y, clgame.scrInfo.iHeight );
	width = bound( 0, width, clgame.scrInfo.iWidth - x );
	height = bound( 0, height, clgame.scrInfo.iHeight - y );

	CL_EnableScissor( &clgame.ds.scissor, x, y, width, height );
}

/*
=========
SPR_DisableScissor

=========
*/
static void GAME_EXPORT SPR_DisableScissor( void )
{
	CL_DisableScissor( &clgame.ds.scissor );
}

/*
====================
CL_DrawCrosshair

Render crosshair
====================
*/
static void CL_DrawCrosshairDot( void )
{
	if( cl_crosshair.value != 2.0f || cl.background || cl.intermission || refState.width <= 0 || refState.height <= 0
		|| clgame.scrInfo.iWidth <= 0 || clgame.scrInfo.iHeight <= 0 )
		return;

	int x = ( clgame.viewport[0] + clgame.viewport[2] / 2 ) * (float)clgame.scrInfo.iWidth / refState.width;
	int y = ( clgame.viewport[1] + clgame.viewport[3] / 2 ) * (float)clgame.scrInfo.iHeight / refState.height;
	CL_FillRGBABlend( x - 1, y - 1, 3, 3, 0, 0, 0, 160 );
	CL_FillRGBABlend( x, y, 1, 1, 255, 255, 255, 255 );
}

static void CL_DrawCrosshair( void )
{
	int	x, y, width, height;
	float xscale, yscale;

	if( !clgame.ds.pCrosshair || !cl_crosshair.value )
		return;

	// any camera on or client is died
	if( cl.local.health <= 0 || cl.viewentity != ( cl.playernum + 1 ))
		return;

	// get crosshair dimension
	width = clgame.ds.rcCrosshair.right - clgame.ds.rcCrosshair.left;
	height = clgame.ds.rcCrosshair.bottom - clgame.ds.rcCrosshair.top;

	x = clgame.viewport[0] + ( clgame.viewport[2] >> 1 );
	y = clgame.viewport[1] + ( clgame.viewport[3] >> 1 );

	// g-cont - cl.crosshairangle is the autoaim angle.
	// if we're not using autoaim, just draw in the middle of the screen
	if( !VectorIsNull( cl.crosshairangle ))
	{
		vec3_t	angles;
		vec3_t	forward;
		vec3_t	point, screen;

		VectorAdd( refState.viewangles, cl.crosshairangle, angles );
		AngleVectors( angles, forward, NULL, NULL );
		VectorAdd( refState.vieworg, forward, point );
		ref.dllFuncs.WorldToScreen( point, screen );

		x += ( clgame.viewport[2] >> 1 ) * screen[0] + 0.5f;
		y += ( clgame.viewport[3] >> 1 ) * screen[1] + 0.5f;
	}

	// back to logical sizes
	xscale = (float)clgame.scrInfo.iWidth / refState.width;
	yscale = (float)clgame.scrInfo.iHeight / refState.height;

	x *= xscale;
	y *= yscale;

	// move at center the screen
	x -= 0.5f * width;
	y -= 0.5f * height;

	clgame.ds.pSprite = clgame.ds.pCrosshair;
	Vector4Copy( clgame.ds.rgbaCrosshair, clgame.ds.spriteColor );

	pfnSPR_DrawHoles( 0, x, y, &clgame.ds.rcCrosshair );
}

/*
=============
CL_DrawLoading

draw loading progress bar
=============
*/
static void CL_DrawLoadingOrPaused( int tex )
{
	float	x, y, width, height;
	int iWidth, iHeight;

	R_GetTextureParms( &iWidth, &iHeight, tex );
	x = ( clgame.scrInfo.iWidth - iWidth ) / 2.0f;
	y = ( clgame.scrInfo.iHeight - iHeight ) / 2.0f;
	width = iWidth;
	height = iHeight;

	SPR_AdjustSize( &x, &y, &width, &height );
	ref.dllFuncs.Color4ub( 255, 255, 255, 255 );
	ref.dllFuncs.GL_SetRenderMode( kRenderTransTexture );
	ref.dllFuncs.R_DrawStretchPic( x, y, width, height, 0, 0, 1, 1, tex );
}

static void CL_WeaponListFix_DrawLabel( int x, int y, const char *text, const rgba_t color )
{
	CL_DrawString( x, y, text, color, &cls.creditsFont, FONT_DRAW_UTF8 | FONT_DRAW_HUD );
}

static qboolean CL_WeaponListFix_SlotHasWeapon( int slot )
{
	int i;

	for( i = 0; i < cl_weaponlistfix_state.count; i++ )
	{
		int weapon_slot;
		cl_weaponlistfix_weapon_t *weapon = CL_WeaponListFix_GetWeapon( cl_weaponlistfix_state.order[i] );

		if( !weapon || !CL_WeaponListFix_GetLayout( weapon, &weapon_slot, NULL ) || weapon_slot != slot )
			continue;

		if( CL_WeaponListFix_HasWeapon( weapon ))
			return true;
	}

	return false;
}

void CL_WeaponListFix_Draw( void )
{
	rgba_t color = { 255, 255, 255, 255 };
	rgba_t dim = { 210, 210, 210, 255 };
	rgba_t light_blue = { 100, 160, 255, 255 };
	rgba_t light_grey = { 180, 180, 180, 255 };
	int slot, width, height, x, y;
	int line_height = cls.creditsFont.charHeight + 4;
	int margin_x = 12;
	int margin_y = 24;
	int slot_count = CL_WeaponListFix_GetSlotCount();
	int selected_slot = cl_weaponlistfix_state.display_slot;
	cl_weaponlistfix_weapon_t *selected_weapon;
	float remaining, alpha_scale = 1.0f;

	if( !cl_weaponlistfix.value )
		return;
	if( cl_weaponlistfix_state.expire_time <= cl.time )
		return;
	if( FBitSet( cl_weaponlistfix_state.hidehud_bits, CL_WEAPONLISTFIX_HIDEHUD_WEAPONS|CL_WEAPONLISTFIX_HIDEHUD_ALL ))
		return;
	if( !cls.creditsFont.valid )
		return;

	// fade effect
	remaining = cl_weaponlistfix_state.expire_time - cl.time;
	if( remaining < 0.5f )
		alpha_scale = remaining / 0.5f;

	color[3] = (byte)( color[3] * alpha_scale );
	dim[3] = (byte)( dim[3] * alpha_scale );
	light_blue[3] = (byte)( light_blue[3] * alpha_scale );
	light_grey[3] = (byte)( light_grey[3] * alpha_scale );

	selected_weapon = CL_WeaponListFix_GetWeapon( cl_weaponlistfix_state.selected_weapon );
	if( selected_slot < 0 && selected_weapon )
		CL_WeaponListFix_GetLayout( selected_weapon, &selected_slot, NULL );
	if( selected_slot < 0 || selected_slot >= slot_count )
		selected_slot = 0;

	for( slot = 0; slot < slot_count; slot++ )
	{
		char label[32];
		rgba_t *slot_color;
		qboolean has_weapon = CL_WeaponListFix_SlotHasWeapon( slot );

		Q_snprintf( label, sizeof( label ), "[%d] SLOT", slot + 1 );
		CL_DrawStringLen( &cls.creditsFont, label, &width, &height, FONT_DRAW_UTF8 | FONT_DRAW_HUD );

		x = margin_x;
		y = margin_y + slot * line_height;

		CL_FillRGBABlend( x - 6, y - 2, width + 12, line_height, 0, 0, 0, (int)(( slot == selected_slot ? 165 : 77 ) * alpha_scale ));

		if( has_weapon )
			slot_color = &light_blue;
		else
			slot_color = &dim;

		CL_WeaponListFix_DrawLabel( x, y, label, *slot_color );
	}

	y = margin_y + selected_slot * line_height;
	x = margin_x + 120;

	for( slot = 0; slot < cl_weaponlistfix_state.count; slot++ )
	{
		int weapon_slot;
		cl_weaponlistfix_weapon_t *weapon = CL_WeaponListFix_GetWeapon( cl_weaponlistfix_state.order[slot] );

		if( !weapon || !CL_WeaponListFix_GetLayout( weapon, &weapon_slot, NULL ) || weapon_slot != selected_slot )
			continue;
		if( !CL_WeaponListFix_HasWeapon( weapon ))
			continue;

		CL_DrawStringLen( &cls.creditsFont, weapon->name, &width, &height, FONT_DRAW_UTF8 | FONT_DRAW_HUD );

		if( cl_weaponlistfix_state.selected_weapon == weapon->id || cl_weaponlistfix_state.active_weapon == weapon->id )
		{
			CL_FillRGBABlend( x - 6, y - 2, width + 12, line_height, 0, 0, 0, (int)( 165 * alpha_scale ));
			CL_WeaponListFix_DrawLabel( x, y, weapon->name, light_grey );
		}
		else
		{
			CL_WeaponListFix_DrawLabel( x, y, weapon->name, light_blue );
		}

		y += line_height;
	}
}

void CL_DrawHUD( int state )
{
	if( state == CL_ACTIVE && !cl.video_prepped )
		state = CL_LOADING;

	if( state == CL_ACTIVE && cl.paused )
		state = CL_PAUSED;

	hud_trace_drawing = (state == CL_ACTIVE || state == CL_PAUSED)
		&& Cvar_VariableInteger( "cl_goldsrc_debug" ) >= 1;
	hud_trace_sprites = hud_trace_invalid = hud_trace_black = 0;

	switch( state )
	{
	case CL_ACTIVE:
		CL_DrawScreenFade ();
		CL_DrawCrosshair ();
		clgame.dllFuncs.pfnRedraw( cl.time, cl.intermission );
		CL_WeaponListFix_Draw();
		CL_DrawCrosshairDot();
		CL_DrawCenterPrint ();
		break;
	case CL_PAUSED:
		CL_DrawScreenFade ();
		CL_DrawCrosshair ();
		clgame.dllFuncs.pfnRedraw( cl.time, cl.intermission );
		CL_WeaponListFix_Draw();
		CL_DrawCrosshairDot();
		CL_DrawCenterPrint ();
		if( showpause.value )
		{
			if( !cls.pauseIcon )
				cls.pauseIcon = SCR_LoadPauseIcon();
			CL_DrawLoadingOrPaused( Q_max( 0, cls.pauseIcon ));
		}
		break;
	case CL_LOADING:
		CL_DrawLoadingOrPaused( cls.loadingBar );
		break;
	case CL_CHANGELEVEL:
		if( cls.draw_changelevel )
		{
			CL_DrawLoadingOrPaused( cls.loadingBar );
			cls.draw_changelevel = false;
		}
		break;
	}
	if( hud_trace_drawing )
	{
		static double nextReport;
		static unsigned minSprites = ~0u, maxSprites, invalid, black;
		minSprites = Q_min( minSprites, hud_trace_sprites );
		maxSprites = Q_max( maxSprites, hud_trace_sprites );
		invalid += hud_trace_invalid;
		black += hud_trace_black;
		if( host.realtime >= nextReport )
		{
			Con_Printf( "HUD-SUBMIT: sprites=%u..%u invalid=%u black=%u weapons=0x%08x time=%.3f\n",
				minSprites, maxSprites, invalid, black, (unsigned)cl.local.weapons, cl.time );
			nextReport = host.realtime + 1.0;
			minSprites = ~0u; maxSprites = invalid = black = 0;
		}
	}
	hud_trace_drawing = false;
}

static qboolean svenLegacyMessages;

void CL_ResetSvenMessageProfile( void )
{
	svenLegacyMessages = false;
}

void CL_SetSvenServerBanner( const char *text )
{
	static const char prefix[] = "Sven Co-op 5.";
	int minor = 0, digits = 0;
	if( !text )
		return;
	while( *text == '\r' || *text == '\n' )
		++text;
	if( Q_strncmp( text, prefix, sizeof( prefix ) - 1 ))
		return;
	text += sizeof( prefix ) - 1;
	while( *text >= '0' && *text <= '9' && digits < 2 )
	{
		minor = minor * 10 + *text++ - '0';
		++digits;
	}
	if( !digits || ( *text && *text != '\r' && *text != '\n' && *text != ' ' ))
		return;
	if( minor == 25 || minor >= 26 )
		svenLegacyMessages = minor == 25;
}

int CL_SvenUserMessageSize( const char *name, int size )
{
	if( svenLegacyMessages )
	{
		if( !Q_strcmp( name, "HideHUD" ))
			return 1;
		if( !Q_strcmp( name, "ScoreInfo" ))
			return 22;
	}
	return size;
}

static const struct { const char *name; int number; int size; } svenUsrMsgs[] =
{
	{ "SelAmmo", 64, 4 }, { "CurWeapon", 65, -1 },
	{ "Geiger", 66, 1 }, { "Flashlight", 67, 2 }, { "FlashBat", 68, 1 },
	{ "Health", 69, 4 }, { "Damage", 70, 18 }, { "Battery", 71, 2 },
	{ "Train", 72, 1 }, { "HudText", 73, -1 }, { "SayText", 74, -1 },
	{ "TextMsg", 75, -1 }, { "WeaponList", 76, -1 }, { "CustWeapon", 77, -1 },
	{ "ResetHUD", 78, 1 }, { "InitHUD", 79, -1 }, { "CdAudio", 80, 1 },
	{ "GameTitle", 81, 1 }, { "DeathMsg", 82, -1 }, { "ScoreInfo", 83, 20 },
	{ "TeamInfo", 84, -1 }, { "TeamScore", 85, -1 }, { "GameMode", 86, 1 },
	{ "MOTD", 87, -1 }, { "AmmoPickup", 88, 5 }, { "WeapPickup", 89, -1 },
	{ "ItemPickup", 90, -1 }, { "HideHUD", 91, 2 }, { "SetFOV", 92, 1 },
	{ "ShowMenu", 93, -1 }, { "ScreenShake", 94, 6 }, { "ScreenFade", 95, 10 },
	{ "AmmoX", 96, 5 }, { "Gib", 97, -1 }, { "Spectator", 98, 2 },
	{ "TE_CUSTOM", 99, -1 }, { "Speaksent", 100, -1 }, { "TimeEnd", 101, 4 },
	{ "MapList", 102, -1 }, { "CbElec", 103, 1 }, { "EndVote", 104, 0 },
	{ "VoteMenu", 105, -1 }, { "NextMap", 106, -1 }, { "StartSound", 107, -1 },
	{ "SoundList", 108, -1 }, { "ToxicCloud", 109, -1 }, { "ShkFlash", 110, 13 },
	{ "CreateBlood", 111, 14 }, { "GargSplash", 112, 12 }, { "SporeTrail", 113, 3 },
	{ "TracerDecal", 114, -1 }, { "SRDetonate", 115, 13 }, { "SRPrimed", 116, 5 },
	{ "SRPrimedOff", 117, 1 }, { "RampSprite", 118, -1 }, { "ShieldRic", 119, 12 },
	{ "Playlist", 120, -1 }, { "VGUIMenu", 121, 1 }, { "ServerName", 122, -1 },
	{ "TeamNames", 123, -1 }, { "ServerVer", 124, -1 }, { "ServerBuild", 125, -1 },
	{ "WeatherFX", 126, 68 }, { "CameraMouse", 127, -1 }, { "Fog", 128, 24 },
	{ "PrtlUpdt", 129, -1 }, { "ASScriptName", 130, -1 }, { "PrintKB", 131, -1 },
	{ "InvAdd", 132, -1 }, { "InvRemove", 133, 5 },
	{ "Concuss", 134, 12 }, { "ViewMode", 135, 1 }, { "Flamethwr", 136, -1 },
	{ "ClassicMode", 137, 1 }, { "WeaponSpr", 138, -1 },
	{ "ToggleElem", 139, 2 }, { "CustSpr", 140, -1 },
	{ "NumDisplay", 141, -1 }, { "UpdateNum", 142, 5 },
	{ "TimeDisplay", 143, -1 }, { "UpdateTime", 144, 9 },
	{ "VModelPos", 145, -1 }, { "ChangeSky", 146, -1 },
	{ "ClServerInfo", 147, -1 }, { "ClExtrasInfo", 148, -1 },
	{ "VoiceMask", 149, 8 },
};

void CL_RestoreSvenUserMessages( void )
{
	for( int index = 0; index < MAX_USER_MESSAGES; index++ )
		clgame.msg[index].number = 0;
	for( int index = 0; index < ARRAYSIZE( svenUsrMsgs ); index++ )
		CL_LinkUserMessage( (char *)svenUsrMsgs[index].name, svenUsrMsgs[index].number,
			CL_SvenUserMessageSize( svenUsrMsgs[index].name, svenUsrMsgs[index].size ));
}

#if XASH_ENGINE_TESTS
static int CL_TestSvenMessageHook( const char *name, int size, void *data )
{
	return 1;
}

void Test_RunSvenUserMessages( void )
{
	cl_user_message_t saved[MAX_USER_MESSAGES];
	memcpy( saved, clgame.msg, sizeof( saved ));
	memset( clgame.msg, 0, sizeof( clgame.msg ));
	CL_LinkUserMessage( "InitHUD", 74, 0 );
	CL_LinkUserMessage( "SayText", 73, -1 );
	CL_LinkUserMessage( "StartSound", 200, -1 );
	CL_LinkUserMessage( "InvAdd", 201, -1 );
	CL_LinkUserMessage( "LocalOnly", 202, 2 );
	clgame.msg[3].func = CL_TestSvenMessageHook;
	for( int pass = 0; pass < 2; pass++ )
	{
		CL_RestoreSvenUserMessages();
		TASSERT_EQi( clgame.msg[0].number, 79 );
		TASSERT_EQi( clgame.msg[0].size, -1 );
		TASSERT_EQi( clgame.msg[1].number, 74 );
		TASSERT_EQi( clgame.msg[2].number, 107 );
		TASSERT_EQi( clgame.msg[3].number, 132 );
		TASSERT( clgame.msg[3].func == CL_TestSvenMessageHook );
		TASSERT_EQi( clgame.msg[4].number, 0 );
		for( int index = 0; index < ARRAYSIZE( svenUsrMsgs ); index++ )
		{
			int matches = 0;
			for( int slot = 0; slot < MAX_USER_MESSAGES; slot++ )
				if( clgame.msg[slot].number == svenUsrMsgs[index].number ) matches++;
			TASSERT_EQi( matches, 1 );
		}
	}
	memcpy( clgame.msg, saved, sizeof( saved ));
}
#endif

static void CL_ClearUserMessage( char *pszName, int svc_num )
{
	for( int i = 0; i < MAX_USER_MESSAGES && clgame.msg[i].name[0]; i++ )
		if( ( clgame.msg[i].number == svc_num ) && Q_stricmp( clgame.msg[i].name, pszName ) )
			clgame.msg[i].number = 0;
}

void CL_LinkUserMessage( char *pszName, const int svc_num, int iSize )
{
	int	i;

	if( !pszName || !*pszName )
		Host_Error( "%s: bad message name\n", __func__ );

	if( svc_num <= svc_lastmsg )
		Host_Error( "%s: tried to hook a system message \"%s\"\n", __func__, svc_strings[svc_num] );

	// see if already hooked
	for( i = 0; i < MAX_USER_MESSAGES && clgame.msg[i].name[0]; i++ )
	{
		// NOTE: no check for DispatchFunc, check only name
		if( !Q_stricmp( clgame.msg[i].name, pszName ))
		{
			clgame.msg[i].number = svc_num;
			clgame.msg[i].size = iSize;
			CL_ClearUserMessage( pszName, svc_num );
			return;
		}
	}

	if( i == MAX_USER_MESSAGES )
	{
		Host_Error( "%s: MAX_USER_MESSAGES hit!\n", __func__ );
		return;
	}

	// register new message without DispatchFunc, so we should parse it properly
	Q_strncpy( clgame.msg[i].name, pszName, sizeof( clgame.msg[i].name ));
	clgame.msg[i].number = svc_num;
	clgame.msg[i].size = iSize;
	CL_ClearUserMessage( pszName, svc_num );
}

void CL_ClearWorld( void )
{
	if( clgame.entities ) // check if we have entities, legacy protocol support kinda breaks this logic
	{
		cl_entity_t *worldmodel = clgame.entities;

		worldmodel->curstate.modelindex = 1;	// world model
		worldmodel->curstate.solid = SOLID_BSP;
		worldmodel->curstate.movetype = MOVETYPE_PUSH;
		worldmodel->model = cl.worldmodel;
		worldmodel->index = 0;
	}

	world.max_recursion = 0;

	clgame.ds.cullMode = TRI_FRONT;
	clgame.numStatics = 0;
}

void CL_InitEdicts( int maxclients )
{
	Assert( clgame.entities == NULL );

	if( !clgame.mempool ) return; // Host_Error without client
#if XASH_LOW_MEMORY != 2
	CL_UPDATE_BACKUP = ( maxclients <= 1 ) ? SINGLEPLAYER_BACKUP : MULTIPLAYER_BACKUP;
#endif
	cls.num_client_entities = CL_UPDATE_BACKUP * NUM_PACKET_ENTITIES;
	cls.packet_entities = Mem_Realloc( clgame.mempool, cls.packet_entities, sizeof( entity_state_t ) * cls.num_client_entities );
	clgame.entities = Mem_Calloc( clgame.mempool, sizeof( cl_entity_t ) * clgame.maxEntities );
	clgame.static_entities = NULL; // will be initialized later
	clgame.numStatics = 0;

	if(( clgame.maxRemapInfos - 1 ) != clgame.maxEntities )
	{
		CL_ClearAllRemaps (); // purge old remap info
		clgame.maxRemapInfos = clgame.maxEntities + 1;
		clgame.remap_info = (remap_info_t **)Mem_Calloc( clgame.mempool, sizeof( remap_info_t* ) * clgame.maxRemapInfos );
	}

	ref.dllFuncs.R_ProcessEntData( true, clgame.entities, clgame.maxEntities );
}

void CL_FreeEdicts( void )
{
	ref.dllFuncs.R_ProcessEntData( false, NULL, 0 );

	if( clgame.entities )
		Mem_Free( clgame.entities );
	clgame.entities = NULL;

	if( clgame.static_entities )
		Mem_Free( clgame.static_entities );
	clgame.static_entities = NULL;

	if( cls.packet_entities )
		Z_Free( cls.packet_entities );

	cls.packet_entities = NULL;
	cls.num_client_entities = 0;
	cls.next_client_entities = 0;
	clgame.numStatics = 0;
}

void CL_ClearEdicts( void )
{
	if( clgame.entities != NULL )
		return;

	// in case we stopped with error
	clgame.maxEntities = 2;
	CL_InitEdicts( cl.maxclients );
}

/*
==================
CL_ClearSpriteTextures

free studio cache on change level
==================
*/
void CL_ClearSpriteTextures( void )
{
	for( int i = 1; i < MAX_CLIENT_SPRITES; i++ )
	{
		if( clgame.sprites[i].needload == NL_UNREFERENCED )
			continue;

		clgame.sprites[i].needload = NL_FREE_UNUSED;
	}
}

// it's a Valve default value for LoadMapSprite (probably must be power of two)
#define MAPSPRITE_SIZE	128

/*
====================
Mod_LoadMapSprite

Loading a bitmap image as sprite with multiple frames
as pieces of input image
====================
*/
static void Mod_LoadMapSprite( model_t *mod, const void *buffer, size_t size, qboolean *loaded )
{
	rgbdata_t *pix, temp = { 0 };
	char texname[128];
	int i, w, h;
	int xl, yl;
	int numframes;
	msprite_t *psprite;
	char poolname[MAX_VA_STRING];

	if( loaded ) *loaded = false;
	Q_snprintf( texname, sizeof( texname ), "#%s", mod->name );
	Image_SetForceFlags( IL_OVERVIEW );
	pix = FS_LoadImage( texname, buffer, size );
	Image_ClearForceFlags();
	if( !pix ) return; // bad image or something else

	mod->type = mod_sprite;

	if( pix->width % MAPSPRITE_SIZE )
		w = pix->width - ( pix->width % MAPSPRITE_SIZE );
	else w = pix->width;

	if( pix->height % MAPSPRITE_SIZE )
		h = pix->height - ( pix->height % MAPSPRITE_SIZE );
	else h = pix->height;

	if( w < MAPSPRITE_SIZE ) w = MAPSPRITE_SIZE;
	if( h < MAPSPRITE_SIZE ) h = MAPSPRITE_SIZE;

	// resample image if needed
	Image_Process( &pix, w, h, IMAGE_FORCE_RGBA|IMAGE_RESAMPLE, 0.0f );

	w = h = MAPSPRITE_SIZE;

	// check range
	if( w > pix->width ) w = pix->width;
	if( h > pix->height ) h = pix->height;

	// determine how many frames we needs
	numframes = (pix->width * pix->height) / (w * h);
	Q_snprintf( poolname, sizeof( poolname ), "^2%s^7", mod->name );
	mod->mempool = Mem_AllocPool( poolname );
	psprite = Mem_Calloc( mod->mempool, sizeof( msprite_t ) + ( numframes - 1 ) * sizeof( psprite->frames ));
	mod->cache.data = psprite;	// make link to extradata

	psprite->type = SPR_FWD_PARALLEL_ORIENTED;
	psprite->texFormat = SPR_ALPHTEST;
	psprite->numframes = mod->numframes = numframes;
	psprite->radius = sqrt(((w >> 1) * (w >> 1)) + ((h >> 1) * (h >> 1)));

	mod->mins[0] = mod->mins[1] = -w / 2;
	mod->maxs[0] = mod->maxs[1] = w / 2;
	mod->mins[2] = -h / 2;
	mod->maxs[2] = h / 2;

	// create a temporary pic
	temp.width = w;
	temp.height = h;
	temp.type = pix->type;
	temp.flags = pix->flags;
	temp.size = w * h * PFDesc[temp.type].bpp;
	temp.buffer = Mem_Malloc( mod->mempool, temp.size );
	temp.palette = NULL;

	// chop the image and upload into video memory
	for( i = xl = yl = 0; i < numframes; i++ )
	{
		mspriteframe_t *pspriteframe;
		int xh = xl + w, yh = yl + h, x, y, j;
		int linedelta = ( pix->width - w ) * 4;
		byte *src = pix->buffer + ( yl * pix->width + xl ) * 4;
		byte *dst = temp.buffer;

		// cut block from source
		for( y = yl; y < yh; y++ )
		{
			for( x = xl; x < xh; x++ )
				for( j = 0; j < 4; j++ )
					*dst++ = *src++;
			src += linedelta;
		}

		// build uinque frame name
		Q_snprintf( texname, sizeof( texname ), "#MAP/%s_%i%i.spr", mod->name, i / 10, i % 10 );

		psprite->frames[i].frameptr = Mem_Calloc( mod->mempool, sizeof( mspriteframe_t ));
		pspriteframe = psprite->frames[i].frameptr;
		pspriteframe->width = w;
		pspriteframe->height = h;
		pspriteframe->up = ( h >> 1 );
		pspriteframe->left = -( w >> 1 );
		pspriteframe->down = ( h >> 1 ) - h;
		pspriteframe->right = w + -( w >> 1 );
		pspriteframe->gl_texturenum = GL_LoadTextureInternal( texname, &temp, TF_IMAGE );

		xl += w;
		if( xl >= pix->width )
		{
			xl = 0;
			yl += h;
		}
	}

	FS_FreeImage( pix );
	Mem_Free( temp.buffer );
	if( loaded ) *loaded = true;
}

/*
=============
CL_LoadHudSprite

upload sprite frames
=============
*/
static qboolean CL_LoadHudSprite( const char *szSpriteName, model_t *m_pSprite, uint type, uint texFlags )
{
	qboolean	loaded;

	Assert( m_pSprite != NULL );

	Q_strncpy( m_pSprite->name, szSpriteName, sizeof( m_pSprite->name ));

	// it's hud sprite, make difference names to prevent free shared textures
	if( type == SPR_CLIENT || type == SPR_HUDSPRITE )
		SetBits( m_pSprite->flags, MODEL_CLIENT );

	m_pSprite->numtexinfo = texFlags; // store texFlags for renderer into numtexinfo

	if( !FS_FileExists( szSpriteName, false ) )
	{
		if( cls.state != ca_active && cl.maxclients > 1 )
		{
			// trying to download sprite from server
			CL_AddClientResource( szSpriteName, t_model );
			m_pSprite->needload = NL_NEEDS_LOADED;
			return true;
		}
		else
		{
			Con_Reportf( S_ERROR "Could not load HUD sprite %s\n", szSpriteName );
			Mod_FreeModel( m_pSprite );
			return false;
		}
	}

	fs_offset_t size;
	byte *buf = FS_LoadFile( szSpriteName, &size, false );
	if( buf == NULL )
		return false;

	if( type == SPR_MAPSPRITE )
		Mod_LoadMapSprite( m_pSprite, buf, size, &loaded );
	else
	{
		Mod_LoadSpriteModel( m_pSprite, buf, size, &loaded );
		ref.dllFuncs.Mod_ProcessRenderData( m_pSprite, true, buf, size );
	}

	Mem_Free( buf );

	if( !loaded )
	{
		Mod_FreeModel( m_pSprite );
		return false;
	}

	m_pSprite->needload = NL_PRESENT;

	return true;
}

/*
=============
CL_LoadSpriteModel

some sprite models is exist only at client: HUD sprites,
tent sprites or overview images
=============
*/
static model_t *CL_LoadSpriteModel( const char *filename, uint type, uint texFlags )
{
	char	name[MAX_QPATH];
	model_t	*mod;
	int	i;

	if( COM_StringEmptyOrNULL( filename ))
	{
		Con_Reportf( S_ERROR "%s: bad name!\n", __func__ );
		return NULL;
	}

	Q_strncpy( name, filename, sizeof( name ));
	COM_FixSlashes( name );

	for( i = 0, mod = clgame.sprites; i < MAX_CLIENT_SPRITES; i++, mod++ )
	{
		if( !Q_stricmp( mod->name, name ))
		{
			if( mod->needload == NL_NEEDS_LOADED || !mod->cache.data )
			{
				if( CL_LoadHudSprite( name, mod, type, texFlags ))
					return mod;
				return NULL;
			}

			// prolonge registration
			mod->needload = NL_PRESENT;
			return mod;
		}
	}

	// find a free model slot spot
	// use low indices only for HUD sprites
	// for GoldSrc bug compatibility
	int start = type == SPR_HUDSPRITE ? 0 : MAX_CLIENT_SPRITES / 2;

	for( i = 0, mod = &clgame.sprites[start]; i < MAX_CLIENT_SPRITES / 2; i++, mod++ )
	{
		if( mod->needload == NL_UNREFERENCED )
			break; // this is a valid spot
	}

	if( i == MAX_CLIENT_SPRITES / 2 )
	{
		Con_Printf( S_ERROR "MAX_CLIENT_SPRITES limit exceeded (%d)\n", MAX_CLIENT_SPRITES / 2 );
		return NULL;
	}

	// load new map sprite
	if( CL_LoadHudSprite( name, mod, type, texFlags ))
		return mod;
	return NULL;
}

/*
=============
CL_LoadClientSprite

load sprites for temp ents
=============
*/
model_t *CL_LoadClientSprite( const char *filename )
{
	return CL_LoadSpriteModel( filename, SPR_CLIENT, 0 );
}

void CL_FallbackClientSprite( const char *filename )
{
	model_t *mod;
	char name[MAX_QPATH];
	int i;

	if( COM_StringEmptyOrNULL( filename ))
		return;

	Q_strncpy( name, filename, sizeof( name ));
	COM_FixSlashes( name );

	for( i = 0, mod = clgame.sprites; i < MAX_CLIENT_SPRITES; i++, mod++ )
	{
		if( Q_stricmp( mod->name, name ) || mod->needload != NL_NEEDS_LOADED )
			continue;

		if( CL_LoadHudSprite( "models/error.spr", mod, SPR_CLIENT, mod->numtexinfo ))
			Q_strncpy( mod->name, name, sizeof( mod->name ));
		return;
	}
}

/*
===============================================================================
	CGame Builtin Functions

===============================================================================
*/
/*
=========
pfnSPR_LoadExt

=========
*/
HSPRITE pfnSPR_LoadExt( const char *szPicName, uint texFlags )
{
	model_t *spr = CL_LoadSpriteModel( szPicName, SPR_CLIENT, texFlags );

	if( spr == NULL || !spr->cache.data )
		return 0;

	return (spr - clgame.sprites) + 1; // return index
}

/*
=========
pfnSPR_Load

function exported for support GoldSrc Monitor utility
=========
*/
HSPRITE EXPORT pfnSPR_Load( const char *szPicName );
HSPRITE EXPORT pfnSPR_Load( const char *szPicName )
{
	model_t *spr = CL_LoadSpriteModel( szPicName, SPR_HUDSPRITE, 0 );

	if( spr == NULL || !spr->cache.data )
		return 0;

	return (spr - clgame.sprites) + 1; // return index
}

/*
=============
CL_GetSpritePointer

=============
*/
static const model_t *CL_GetSpritePointer( HSPRITE hSprite )
{
	int index = hSprite - 1;

	if( index < 0 || index >= MAX_CLIENT_SPRITES )
		return NULL; // bad image

	model_t *mod = &clgame.sprites[index];

	if( mod->needload == NL_NEEDS_LOADED )
	{
		int type = FBitSet( mod->flags, MODEL_CLIENT ) ? SPR_HUDSPRITE : SPR_MAPSPRITE;

		if( CL_LoadHudSprite( mod->name, mod, type, mod->numtexinfo ))
			return mod;
	}

	if( mod->mempool )
	{
		mod->needload = NL_PRESENT;
		return mod;
	}

	return NULL;
}

/*
=========
pfnSPR_Frames

function exported for support GoldSrc Monitor utility
=========
*/
int EXPORT pfnSPR_Frames( HSPRITE hPic );
int EXPORT pfnSPR_Frames( HSPRITE hPic )
{
	int	numFrames = 0;

	R_GetSpriteParms( NULL, NULL, &numFrames, 0, CL_GetSpritePointer( hPic ));

	return numFrames;
}

/*
=========
pfnSPR_Height

=========
*/
static int GAME_EXPORT pfnSPR_Height( HSPRITE hPic, int frame )
{
	int	sprHeight = 0;

	R_GetSpriteParms( NULL, &sprHeight, NULL, frame, CL_GetSpritePointer( hPic ));

	return sprHeight;
}

/*
=========
pfnSPR_Width

=========
*/
static int GAME_EXPORT pfnSPR_Width( HSPRITE hPic, int frame )
{
	int	sprWidth = 0;

	R_GetSpriteParms( &sprWidth, NULL, NULL, frame, CL_GetSpritePointer( hPic ));

	return sprWidth;
}

/*
=========
pfnSPR_Set

=========
*/
static void GAME_EXPORT pfnSPR_Set( HSPRITE hPic, int r, int g, int b )
{
	const model_t *sprite = CL_GetSpritePointer( hPic );

	// a1ba: do not alter the state if invalid HSPRITE was passed
	if( !sprite )
		return;

	clgame.ds.pSprite = sprite;
	clgame.ds.spriteColor[0] = bound( 0, r, 255 );
	clgame.ds.spriteColor[1] = bound( 0, g, 255 );
	clgame.ds.spriteColor[2] = bound( 0, b, 255 );
	clgame.ds.spriteColor[3] = 255;
}

/*
=========
pfnSPR_Draw

=========
*/
static void GAME_EXPORT pfnSPR_Draw( int frame, int x, int y, const wrect_t *prc )
{
	ref.dllFuncs.GL_SetRenderMode( kRenderTransAlpha );
	SPR_DrawGeneric( frame, x, y, -1, -1, prc );
}

/*
=========
pfnSPR_DrawHoles

=========
*/
static void GAME_EXPORT pfnSPR_DrawHoles( int frame, int x, int y, const wrect_t *prc )
{
#if 1 // REFTODO
	ref.dllFuncs.GL_SetRenderMode( kRenderTransColor );
#else
	pglEnable( GL_ALPHA_TEST );
	pglBlendFunc( GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA );
	pglEnable( GL_BLEND );
#endif
	SPR_DrawGeneric( frame, x, y, -1, -1, prc );

#if 1
	ref.dllFuncs.GL_SetRenderMode( kRenderNormal );
#else
	pglDisable( GL_ALPHA_TEST );
	pglDisable( GL_BLEND );
#endif
}

/*
=========
pfnSPR_DrawAdditive

=========
*/
static void GAME_EXPORT pfnSPR_DrawAdditive( int frame, int x, int y, const wrect_t *prc )
{
#if 1 // REFTODO
	ref.dllFuncs.GL_SetRenderMode( kRenderTransAdd );
#else
	pglEnable( GL_BLEND );
	pglBlendFunc( GL_ONE, GL_ONE );
#endif

	SPR_DrawGeneric( frame, x, y, -1, -1, prc );

#if 1 // REFTODO
	ref.dllFuncs.GL_SetRenderMode( kRenderNormal );
#else
	pglDisable( GL_BLEND );
#endif
}

/*
=========
SPR_GetList

for parsing half-life scripts - hud.txt etc
=========
*/
static client_sprite_t *SPR_GetList( char *psz, int *piCount )
{
	cached_spritelist_t	*pEntry = &clgame.sprlist[0];
	int		slot, index, numSprites = 0;
	byte *afile;
	char *pfile;
	string		token;

	if( piCount ) *piCount = 0;

	// see if already in list
	// NOTE: client.dll is cache hud.txt but reparse weapon lists again and again
	// obviously there a memory leak by-design. Cache the sprite lists to prevent it
	for( slot = 0; slot < MAX_CLIENT_SPRITES && pEntry->szListName[0]; slot++ )
	{
		pEntry = &clgame.sprlist[slot];

		if( !Q_stricmp( pEntry->szListName, psz ))
		{
			if( piCount ) *piCount = pEntry->count;
			return pEntry->pList;
		}
	}

	if( slot == MAX_CLIENT_SPRITES )
	{
		Con_Printf( S_ERROR "%s: overflow cache!\n", __func__ );
		return NULL;
	}

	if( !clgame.itemspath[0] )	// typically it's sprites\*.txt
		COM_ExtractFilePath( psz, clgame.itemspath );

	afile = FS_LoadFile( psz, NULL, false );
	if( !afile ) return NULL;

	pfile = (char *)afile;
	pfile = COM_ParseFile( pfile, token, sizeof( token ));
	numSprites = Q_atoi( token );

	Q_strncpy( pEntry->szListName, psz, sizeof( pEntry->szListName ));

	// name, res, pic, x, y, w, h
	pEntry->pList = Mem_Calloc( cls.mempool, sizeof( client_sprite_t ) * numSprites );

	for( index = 0; index < numSprites; index++ )
	{
		if(( pfile = COM_ParseFile( pfile, token, sizeof( token ))) == NULL )
			break;

		Q_strncpy( pEntry->pList[index].szName, token, sizeof( pEntry->pList[0].szName ));

		// read resolution
		pfile = COM_ParseFile( pfile, token, sizeof( token ));
		pEntry->pList[index].iRes = Q_atoi( token );

		// read spritename
		pfile = COM_ParseFile( pfile, token, sizeof( token ));
		Q_strncpy( pEntry->pList[index].szSprite, token, sizeof( pEntry->pList[0].szSprite ));

		// parse rectangle
		pfile = COM_ParseFile( pfile, token, sizeof( token ));
		pEntry->pList[index].rc.left = Q_atoi( token );

		pfile = COM_ParseFile( pfile, token, sizeof( token ));
		pEntry->pList[index].rc.top = Q_atoi( token );

		pfile = COM_ParseFile( pfile, token, sizeof( token ));
		pEntry->pList[index].rc.right = pEntry->pList[index].rc.left + Q_atoi( token );

		pfile = COM_ParseFile( pfile, token, sizeof( token ));
		pEntry->pList[index].rc.bottom = pEntry->pList[index].rc.top + Q_atoi( token );

		pEntry->count++;
	}

	if( index < numSprites )
		Con_DPrintf( S_WARN "unexpected end of %s (%i should be %i)\n", psz, numSprites, index );
	if( piCount ) *piCount = pEntry->count;
	Mem_Free( afile );

	return pEntry->pList;
}

/*
=============
CL_FillRGBA

=============
*/
static void GAME_EXPORT CL_FillRGBA( int x, int y, int w, int h, int r, int g, int b, int a )
{
	float x_ = x, y_ = y, w_ = w, h_ = h;

	r = bound( 0, r, 255 );
	g = bound( 0, g, 255 );
	b = bound( 0, b, 255 );
	a = bound( 0, a, 255 );

	SPR_AdjustSize( &x_, &y_, &w_, &h_ );

	ref.dllFuncs.FillRGBA( kRenderTransAdd, x_, y_, w_, h_, r, g, b, a );
}

/*
=============
pfnGetScreenInfo

get actual screen info
=============
*/
int GAME_EXPORT CL_GetScreenInfo( SCREENINFO *pscrinfo )
{
	qboolean apply_scale_factor = false; // we don't want floating point inaccuracies
	float scale_factor = hud_scale.value;

	if( FBitSet( hud_textscale.flags, FCVAR_CHANGED ))
	{
		CL_FreeFont( &cls.creditsFont );
		SCR_LoadCreditsFont();

		ClearBits( hud_textscale.flags, FCVAR_CHANGED );
	}

	// setup screen info
	clgame.scrInfo.iSize = sizeof( clgame.scrInfo );
	clgame.scrInfo.iFlags = SCRINFO_SCREENFLASH;

	if( hud_scale.value >= 320.0f && hud_scale.value >= hud_scale_minimal_width.value )
	{
		scale_factor = refState.width / hud_scale.value;
		apply_scale_factor = scale_factor > 1.0f;
	}
	else if( scale_factor && scale_factor != 1.0f )
	{
		float scaled_width = (float)refState.width / scale_factor;
		if( scaled_width >= hud_scale_minimal_width.value )
			apply_scale_factor = true;
	}

	if( apply_scale_factor )
	{
		clgame.scrInfo.iWidth = (float)refState.width / scale_factor;
		clgame.scrInfo.iHeight = (float)refState.height / scale_factor;
		SetBits( clgame.scrInfo.iFlags, SCRINFO_STRETCHED );
	}
	else
	{
		clgame.scrInfo.iWidth = refState.width;
		clgame.scrInfo.iHeight = refState.height;
		ClearBits( clgame.scrInfo.iFlags, SCRINFO_STRETCHED );
	}

	if( !pscrinfo ) return 0;

	if( pscrinfo->iSize != clgame.scrInfo.iSize )
		clgame.scrInfo.iSize = pscrinfo->iSize;

	// copy screeninfo out
	memcpy( pscrinfo, &clgame.scrInfo, clgame.scrInfo.iSize );

	return 1;
}

/*
=============
pfnSetCrosshair

setup crosshair
=============
*/
static void GAME_EXPORT pfnSetCrosshair( HSPRITE hspr, wrect_t rc, int r, int g, int b )
{
	clgame.ds.rgbaCrosshair[0] = (byte)r;
	clgame.ds.rgbaCrosshair[1] = (byte)g;
	clgame.ds.rgbaCrosshair[2] = (byte)b;
	clgame.ds.rgbaCrosshair[3] = (byte)0xFF;
	clgame.ds.pCrosshair = CL_GetSpritePointer( hspr );
	clgame.ds.rcCrosshair = rc;
}


/*
=============
pfnCvar_RegisterVariable

=============
*/
static cvar_t *GAME_EXPORT pfnCvar_RegisterClientVariable( const char *szName, const char *szValue, int flags )
{
	// a1ba: try to mitigate outdated client.dll vulnerabilities
	if( !Q_stricmp( szName, "motdfile" )
		|| !Q_stricmp( szName, "sensitivity" ))
		flags |= FCVAR_PRIVILEGED;

	return (cvar_t *)Cvar_Get( szName, szValue, flags|FCVAR_CLIENTDLL, Cvar_BuildAutoDescription( szName, flags|FCVAR_CLIENTDLL ));
}

static int GAME_EXPORT Cmd_AddClientCommand( const char *cmd_name, xcommand_t function )
{
	int flags = CMD_CLIENTDLL;

	// a1ba: try to mitigate outdated client.dll vulnerabilities
	if( !Q_stricmp( cmd_name, "motd_write" ))
		flags |= CMD_PRIVILEGED;

	return Cmd_AddCommandEx( cmd_name, function, "client command", flags, __func__ );
}

/*
=============
pfnHookUserMsg

=============
*/
static int GAME_EXPORT pfnHookUserMsg( const char *pszName, pfnUserMsgHook pfn )
{
	int	i;

	// ignore blank names or invalid callbacks
	if( !pszName || !*pszName || !pfn )
		return 0;

	for( i = 0; i < MAX_USER_MESSAGES && clgame.msg[i].name[0]; i++ )
	{
		// see if already hooked
		if( !Q_stricmp( clgame.msg[i].name, pszName ))
		{
			// the message may have been pre-registered by the server or the
			// Sven message restore table with no handler attached yet;
			// install the hook instead of silently dropping it
			if( !clgame.msg[i].func )
				clgame.msg[i].func = pfn;
			return 1;
		}
	}

	if( i == MAX_USER_MESSAGES )
	{
		Host_Error( "%s: MAX_USER_MESSAGES hit!\n", __func__ );
		return 0;
	}

	for( int index = 0; index < ARRAYSIZE( svenUsrMsgs ); index++ )
	{
		if( !Q_stricmp( svenUsrMsgs[index].name, pszName ))
		{
			clgame.msg[i].number = svenUsrMsgs[index].number;
			clgame.msg[i].size = svenUsrMsgs[index].size;
			break;
		}
	}
	// hook new message
	Q_strncpy( clgame.msg[i].name, pszName, sizeof( clgame.msg[i].name ));
	clgame.msg[i].func = pfn;

	return 1;
}

/*
=============
pfnServerCmd

=============
*/
static int GAME_EXPORT pfnServerCmd( const char *szCmdString )
{
	if( COM_StringEmptyOrNULL( szCmdString ))
		return 0;

	// just like the client typed "cmd xxxxx" at the console
	MSG_BeginClientCmd( &cls.netchan.message, clc_stringcmd );
	MSG_WriteString( &cls.netchan.message, szCmdString );

	return 1;
}

/*
=============
pfnClientCmd

=============
*/
static int GAME_EXPORT pfnClientCmd( const char *szCmdString )
{
	if( COM_StringEmptyOrNULL( szCmdString ))
		return 0;

	if( cls.initialized )
	{
		Cbuf_AddText( szCmdString );
		Cbuf_AddText( "\n" );
	}
	else
	{
		// will exec later
		Q_strncat( host.deferred_cmd, szCmdString, sizeof( host.deferred_cmd ));
		Q_strncat( host.deferred_cmd, "\n", sizeof( host.deferred_cmd ));
	}

	return 1;
}

/*
=============
pfnFilteredClientCmd
=============
*/
static int GAME_EXPORT pfnFilteredClientCmd( const char *szCmdString )
{
	if( COM_StringEmptyOrNULL( szCmdString ))
		return 0;

	// a1ba:
	// there should be stufftext validator, that checks
	// hardcoded commands and disallows them before passing to
	// filtered buffer, returning 0
	// I've replaced it by hooking potentially exploitable
	// commands and variables(motd_write, motdfile, etc) in client interfaces

	Cbuf_AddFilteredText( szCmdString );
	Cbuf_AddFilteredText( "\n" );

	return 1;
}

/*
=============
pfnGetPlayerInfo

=============
*/
static void GAME_EXPORT pfnGetPlayerInfo( int ent_num, hud_player_info_t *pinfo )
{
	ent_num -= 1; // player list if offset by 1 from ents

	if( ent_num >= cl.maxclients || ent_num < 0 || !cl.players[ent_num].name[0] )
	{
		pinfo->name = NULL;
		pinfo->thisplayer = false;
		return;
	}

	player_info_t *player = &cl.players[ent_num];
	pinfo->thisplayer = ( ent_num == cl.playernum ) ? true : false;
	pinfo->name = player->name;
	pinfo->model = player->model;
	pinfo->spectator = player->spectator;
	pinfo->ping = player->ping;
	pinfo->packetloss = player->packet_loss;
	pinfo->topcolor = player->topcolor;
	pinfo->bottomcolor = player->bottomcolor;
}

/*
=============
pfnPlaySoundByName

=============
*/
static void GAME_EXPORT pfnPlaySoundByName( const char *szSound, float volume )
{
	int hSound = S_RegisterSound( szSound );
	S_StartSound( NULL, cl.viewentity, CHAN_ITEM, hSound, volume, ATTN_NORM, PITCH_NORM, SND_STOP_LOOPING );
}

/*
=============
pfnPlaySoundByIndex

=============
*/
static void GAME_EXPORT pfnPlaySoundByIndex( int iSound, float volume )
{
	// make sure what we in-bounds
	iSound = bound( 0, iSound, MAX_SOUNDS - 1 );
	int hSound = cl.sound_index[iSound];
	if( !hSound ) return;

	S_StartSound( NULL, cl.viewentity, CHAN_ITEM, hSound, volume, ATTN_NORM, PITCH_NORM, SND_STOP_LOOPING );
}

/*
=============
pfnTextMessageGet

returns specified message from titles.txt
=============
*/
client_textmessage_t *CL_TextMessageGet( const char *pName )
{
	int	i;

	// first check internal messages
	if( Q_strlen( pName ) == sizeof( TEXT_MSGNAME ) // including the digit
		&& !Q_strncmp( pName, TEXT_MSGNAME, sizeof( TEXT_MSGNAME ) - 1 ))
	{
		i = pName[sizeof( TEXT_MSGNAME ) - 1] - '0';

		if( i >= 0 && i < MAX_TEXTCHANNELS )
			return cl_textmessage + i;
	}

	// find desired message
	for( i = 0; i < clgame.numTitles; i++ )
	{
		if( !Q_stricmp( pName, clgame.titles[i].pName ))
			return clgame.titles + i;
	}
	return NULL; // found nothing
}

/*
=============
pfnDrawCharacter

returns drawed chachter width (in real screen pixels)
=============
*/
static int GAME_EXPORT pfnDrawCharacter( int x, int y, int number, int r, int g, int b )
{
	rgba_t color = { r, g, b, 255 };
	int flags = FONT_DRAW_HUD;

	if( hud_utf8.value )
		flags |= FONT_DRAW_UTF8;

	return CL_DrawCharacter( x, y, number, color, &cls.creditsFont, flags );
}

/*
=============
pfnDrawConsoleString

drawing string like a console string
=============
*/
int GAME_EXPORT pfnDrawConsoleString( int x, int y, char *string )
{
	cl_font_t *font = Con_GetFont( con_fontsize.value );
	rgba_t color;
	Vector4Copy( clgame.ds.textColor, color );
	Vector4Set( clgame.ds.textColor, 255, 255, 255, 255 );

	return x + CL_DrawString( x, y, string, color, font, FONT_DRAW_UTF8 | FONT_DRAW_SAYTEXT );
}

/*
=============
pfnDrawSetTextColor

set color for anything
=============
*/
void GAME_EXPORT pfnDrawSetTextColor( float r, float g, float b )
{
	// bound color and convert to byte
	clgame.ds.textColor[0] = (byte)bound( 0, r * 255, 255 );
	clgame.ds.textColor[1] = (byte)bound( 0, g * 255, 255 );
	clgame.ds.textColor[2] = (byte)bound( 0, b * 255, 255 );
	clgame.ds.textColor[3] = (byte)0xFF;
}

/*
=============
pfnDrawConsoleStringLen

compute string length in screen pixels
=============
*/
void GAME_EXPORT pfnDrawConsoleStringLen( const char *pText, int *length, int *height )
{
	cl_font_t *font = Con_GetFont( con_fontsize.value );

	if( height ) *height = font->charHeight;
	CL_DrawStringLen( font, pText, length, NULL, FONT_DRAW_UTF8 | FONT_DRAW_SAYTEXT );
}

/*
=============
pfnConsolePrint

prints directly into console (can skip notify)
=============
*/
static void GAME_EXPORT pfnConsolePrint( const char *string )
{
	if( COM_StringEmptyOrNULL( string ))
		return;

	// WON GoldSrc behavior
	if( string[0] != 1 )
		Con_Printf( "%s", string );
	else
		Con_NPrintf( 0, "%s", string + 1 );
}

/*
=============
pfnCenterPrint

holds and fade message at center of screen
like trigger_multiple message in q1
=============
*/
static void GAME_EXPORT pfnCenterPrint( const char *string )
{
	CL_CenterPrint( string, 0.25f );
}

/*
=========
GetWindowCenterX

=========
*/
static int GAME_EXPORT pfnGetWindowCenterX( void )
{
	int x = 0;

#if XASH_WIN32
	if( m_ignore.value )
	{
		POINT pos;
		GetCursorPos( &pos );
		return pos.x;
	}
#endif

#if XASH_SDL >= 2
	SDL_GetWindowPosition( host.hWnd, &x, NULL );
#endif

	return host.window_center_x + x;
}

/*
=========
GetWindowCenterY

=========
*/
static int GAME_EXPORT pfnGetWindowCenterY( void )
{
	int y = 0;

#if XASH_WIN32
	if( m_ignore.value )
	{
		POINT pos;
		GetCursorPos( &pos );
		return pos.y;
	}
#endif

#if XASH_SDL >= 2
	SDL_GetWindowPosition( host.hWnd, NULL, &y );
#endif

	return host.window_center_y + y;
}

/*
=============
pfnGetViewAngles

return interpolated angles from previous frame
=============
*/
static void GAME_EXPORT pfnGetViewAngles( float *angles )
{
	if( angles ) VectorCopy( cl.viewangles, angles );
}

/*
=============
pfnSetViewAngles

return interpolated angles from previous frame
=============
*/
static void GAME_EXPORT pfnSetViewAngles( float *angles )
{
	if( angles ) VectorCopy( angles, cl.viewangles );
}

/*
=============
pfnPhysInfo_ValueForKey

=============
*/
static const char* GAME_EXPORT pfnPhysInfo_ValueForKey( const char *key )
{
	return Info_ValueForKey( cls.physinfo, key );
}

/*
=============
pfnServerInfo_ValueForKey

=============
*/
static const char* GAME_EXPORT pfnServerInfo_ValueForKey( const char *key )
{
	return Info_ValueForKey( cl.serverinfo, key );
}

/*
=============
pfnGetClientMaxspeed

value that come from server
=============
*/
static float GAME_EXPORT pfnGetClientMaxspeed( void )
{
	return cl.local.maxspeed;
}

/*
=============
pfnIsNoClipping

=============
*/
static int GAME_EXPORT pfnIsNoClipping( void )
{
	return ( cl.frames[cl.parsecountmod].playerstate[cl.playernum].movetype == MOVETYPE_NOCLIP );
}

/*
=============
pfnGetViewModel

=============
*/
static cl_entity_t *GAME_EXPORT CL_GetViewModel( void )
{
	return &clgame.viewent;
}

/*
=============
pfnGetClientTime

=============
*/
static float GAME_EXPORT pfnGetClientTime( void )
{
	return cl.time;
}

/*
=============
pfnCalcShake

=============
*/
static void GAME_EXPORT pfnCalcShake( void )
{
	screen_shake_t *const shake = &clgame.shake;

	if( cl.time >= shake->time || cl.time < shake->starttime - 0.1
		|| shake->amplitude <= 0 || shake->frequency <= 0 || shake->duration <= 0 )
	{
		// reset shake
		if( shake->time != 0 )
		{
			shake->time = 0;
			shake->applied_angle = 0;
			VectorClear( shake->applied_offset );
			Mobile_StopVibration();
		}
		shake->amplitude = 0;

		return;
	}

	if( cl.time < shake->starttime )
		return;
	double sample_time = shake->starttime + floor( ( cl.time - shake->starttime + 0.000001 ) * 30.0 ) / 30.0;
	if( sample_time <= shake->last_update + 0.000001 )
		return;
	double steps = Q_max( 1.0, floor( ( sample_time - shake->last_update ) * 30.0 + 0.5 ));
	float damping = Q_max( 0.0f, 1.0f - 1.0f / ( 30.0f * shake->frequency * shake->duration ));
	shake->amplitude *= pow( damping, steps - 1.0 );
	shake->last_update = sample_time;

	if( sample_time >= shake->next_shake )
	{
		// get next shake time based on frequency over duration
		shake->next_shake = (float)sample_time + shake->frequency / shake->duration;

		// randomize each shake
		for( int i = 0; i < 3; i++ )
			shake->offset[i] = COM_RandomFloat( -shake->amplitude, shake->amplitude );
		shake->angle = COM_RandomFloat( -shake->amplitude * 0.25f, shake->amplitude * 0.25f );
	}

	// get initial fraction and frequency values over the duration
	float fraction = ((float)sample_time - shake->time ) / shake->duration;
	float freq = fraction != 0.0f ? ( shake->frequency / fraction ) * shake->frequency : 0.0f;

	// keep motors running slightly past the frame so they stop by themselves if the shake is never updated again
	Mobile_ShakeVibrate( shake->amplitude * fraction * fraction, shake->frequency, 100.0f );

	// quickly approach zero but apply time over sine wave
	fraction *= fraction * sin( sample_time * freq );

	// apply shake offset
	for( int i = 0; i < 3; i++ )
		shake->applied_offset[i] = shake->offset[i] * fraction;

	// apply roll angle
	shake->applied_angle = shake->angle * fraction;

	// decrease amplitude, but slower on longer shakes or higher frequency
	shake->amplitude *= damping;
}

/*
=============
pfnApplyShake

=============
*/
static void GAME_EXPORT pfnApplyShake( float *origin, float *angles, float factor )
{
	if( origin )
		VectorMA( origin, factor, clgame.shake.applied_offset, origin );

	if( angles )
		angles[ROLL] += clgame.shake.applied_angle * factor;
}

/*
=============
pfnIsSpectateOnly

=============
*/
static int GAME_EXPORT pfnIsSpectateOnly( void )
{
	return (cls.spectator != 0);
}

/*
=============
pfnPointContents

=============
*/
int GAME_EXPORT PM_CL_PointContents( const float *p, int *truecontents )
{
	return PM_PointContentsPmove( clgame.pmove, p, truecontents );
}

pmtrace_t *PM_CL_TraceLine( float *start, float *end, int flags, int usehull, int ignore_pe )
{
	return PM_TraceLine( clgame.pmove, start, end, flags, usehull, ignore_pe );
}

static void GAME_EXPORT pfnPlaySoundByNameAtLocation( char *szSound, float volume, float *origin )
{
	int hSound = S_RegisterSound( szSound );
	S_StartSound( origin, cl.viewentity, CHAN_AUTO, hSound, volume, ATTN_NORM, PITCH_NORM, 0 );
}

/*
=============
pfnPrecacheEvent

=============
*/
static word GAME_EXPORT pfnPrecacheEvent( int type, const char* psz )
{
	return CL_EventIndex( psz );
}

/*
=============
pfnHookEvent

=============
*/
static void GAME_EXPORT pfnHookEvent( const char *filename, pfnEventHook pfn )
{
	char		name[64];
	cl_user_event_t	*ev;
	int		i;

	// ignore blank names
	if( !filename || !*filename )
		return;

	Q_strncpy( name, filename, sizeof( name ));
	COM_FixSlashes( name );

	// find an empty slot
	for( i = 0; i < MAX_EVENTS; i++ )
	{
		ev = clgame.events[i];
		if( !ev ) break;

		if( !Q_stricmp( name, ev->name ) && ev->func != NULL )
		{
			Con_Reportf( S_WARN "%s: %s already hooked!\n", __func__, name );
			return;
		}
	}

	CL_RegisterEvent( i, name, pfn );
}

/*
=============
pfnKillEvent

=============
*/
static void GAME_EXPORT pfnKillEvents( int entnum, const char *eventname )
{
	word eventIndex = CL_EventIndex( eventname );

	if( eventIndex >= MAX_EVENTS )
		return;

	if( entnum < 0 || entnum >= clgame.maxEntities )
		return;

	event_state_t *es = &cl.events;

	// find all events with specified index and kill it
	for( int i = 0; i < MAX_EVENT_QUEUE; i++ )
	{
		event_info_t *ei = &es->ei[i];

		if( ei->index == eventIndex && ei->entity_index == entnum )
		{
			CL_ResetEvent( ei );
			break;
		}
	}
}

/*
=============
pfnPlaySound

=============
*/
static void GAME_EXPORT pfnPlaySound( int ent, float *org, int chan, const char *samp, float vol, float attn, int flags, int pitch )
{
	S_StartSound( org, ent, chan, S_RegisterSound( samp ), vol, attn, pitch, flags );
}

/*
=============
CL_FindModelIndex

=============
*/
static int GAME_EXPORT CL_FindModelIndex( const char *m )
{
	char filepath[MAX_QPATH];

	if( COM_StringEmptyOrNULL( m ))
		return 0;

	Q_strncpy( filepath, m, sizeof( filepath ));
	COM_FixSlashes( filepath );

	for( int i = 0; i < cl.nummodels; i++ )
	{
		if( !cl.models[i+1] )
			continue;

		if( !Q_stricmp( cl.models[i+1]->name, filepath ))
			return i+1;
	}

	return 0;
}

/*
=============
pfnIsLocal

=============
*/
static int GAME_EXPORT pfnIsLocal( int playernum )
{
	if( playernum == cl.playernum )
		return true;
	return false;
}

/*
=============
pfnLocalPlayerDucking

=============
*/
static int GAME_EXPORT pfnLocalPlayerDucking( void )
{
	return (cl.local.usehull == 1) ? true : false;
}

/*
=============
pfnLocalPlayerViewheight

=============
*/
static void GAME_EXPORT pfnLocalPlayerViewheight( float *view_ofs )
{
	if( view_ofs ) VectorCopy( cl.viewheight, view_ofs );
}

/*
=============
pfnLocalPlayerBounds

=============
*/
static void GAME_EXPORT pfnLocalPlayerBounds( int hull, float *mins, float *maxs )
{
	if( hull >= 0 && hull < 4 )
	{
		if( mins ) VectorCopy( host.player_mins[hull], mins );
		if( maxs ) VectorCopy( host.player_maxs[hull], maxs );
	}
}

/*
=============
pfnIndexFromTrace

=============
*/
static int GAME_EXPORT pfnIndexFromTrace( struct pmtrace_s *pTrace )
{
	// Velaron: pTrace->ent < clgame.pmove->numphysent breaks compatibility with mods that call the function after CL_PopPMStates
	if( pTrace->ent >= 0 && pTrace->ent < ARRAYSIZE( clgame.pmove->physents ))
	{
		// return cl.entities number
		return clgame.pmove->physents[pTrace->ent].info;
	}

	return -1;
}

/*
=============
pfnGetPhysent

=============
*/
physent_t *pfnGetPhysent( int idx )
{
	if( idx >= 0 && idx < clgame.pmove->numphysent )
	{
		// return physent
		return &clgame.pmove->physents[idx];
	}
	return NULL;
}

/*
=============
pfnGetVisent

=============
*/
static physent_t *pfnGetVisent( int idx )
{
	if( idx >= 0 && idx < clgame.pmove->numvisent )
	{
		// return physent
		return &clgame.pmove->visents[idx];
	}
	return NULL;
}

static int GAME_EXPORT CL_TestLine( const vec3_t start, const vec3_t end, int flags )
{
	return PM_TestLineExt( clgame.pmove, clgame.pmove->physents, clgame.pmove->numphysent, start, end, flags );
}

/*
=============
CL_PushTraceBounds

=============
*/
static void GAME_EXPORT CL_PushTraceBounds( int hullnum, const float *mins, const float *maxs )
{
	if( !host.trace_bounds_pushed )
	{
		memcpy( host.player_mins_backup, host.player_mins, sizeof( host.player_mins_backup ));
		memcpy( host.player_maxs_backup, host.player_maxs, sizeof( host.player_maxs_backup ));

		host.trace_bounds_pushed = true;
	}

	hullnum = bound( 0, hullnum, 3 );
	VectorCopy( mins, host.player_mins[hullnum] );
	VectorCopy( maxs, host.player_maxs[hullnum] );
}

/*
=============
CL_PopTraceBounds

=============
*/
static void GAME_EXPORT CL_PopTraceBounds( void )
{
	if( !host.trace_bounds_pushed )
	{
		Con_Reportf( S_ERROR "%s called without push!\n", __func__ );
		return;
	}

	host.trace_bounds_pushed = false;
	memcpy( host.player_mins, host.player_mins_backup, sizeof( host.player_mins ));
	memcpy( host.player_maxs, host.player_maxs_backup, sizeof( host.player_maxs ));
}

/*
=============
pfnSetTraceHull

=============
*/
static void GAME_EXPORT CL_SetTraceHull( int hull )
{
	clgame.pmove->usehull = bound( 0, hull, 3 );
}

/*
=============
pfnPlayerTrace

=============
*/
static void GAME_EXPORT CL_PlayerTrace( float *start, float *end, int traceFlags, int ignore_pe, pmtrace_t *tr )
{
	if( !tr ) return;
	*tr = PM_PlayerTraceExt( clgame.pmove, start, end, traceFlags, clgame.pmove->numphysent, clgame.pmove->physents, ignore_pe, NULL );
}

/*
=============
pfnPlayerTraceExt

=============
*/
static void GAME_EXPORT CL_PlayerTraceExt( float *start, float *end, int traceFlags, int (*pfnIgnore)( physent_t *pe ), pmtrace_t *tr )
{
	if( !tr ) return;
	*tr = PM_PlayerTraceExt( clgame.pmove, start, end, traceFlags, clgame.pmove->numphysent, clgame.pmove->physents, -1, pfnIgnore );
}

/*
=============
CL_TraceTexture

=============
*/
const char * GAME_EXPORT PM_CL_TraceTexture( int ground, float *vstart, float *vend )
{
	return PM_TraceTexture( clgame.pmove, ground, vstart, vend );
}

/*
=============
pfnTraceSurface

=============
*/
struct msurface_s *pfnTraceSurface( int ground, float *vstart, float *vend )
{
	return PM_TraceSurfacePmove( clgame.pmove, ground, vstart, vend );
}

/*
=============
pfnGetMovevars

=============
*/
static movevars_t *pfnGetMoveVars( void )
{
	return &clgame.movevars;
}

/*
=============
pfnStopAllSounds

=============
*/
static void GAME_EXPORT pfnStopAllSounds( int ent, int entchannel )
{
	S_StopSound( ent, entchannel, NULL );
}

/*
=============
CL_LoadModel

=============
*/
model_t *CL_LoadModel( const char *modelname, int *index )
{
	int	i;

	if( index ) *index = -1;

	if(( i = CL_FindModelIndex( modelname )) == 0 )
		return NULL;

	if( index ) *index = i;

	return CL_ModelHandle( i );
}

static int GAME_EXPORT CL_AddEntity( int entityType, cl_entity_t *pEnt )
{
	if( !pEnt ) return false;

	// clear effects for all temp entities
	if( !pEnt->index ) pEnt->curstate.effects = 0;

	// let the render reject entity without model
	return CL_AddVisibleEntity( pEnt, entityType );
}

/*
=============
pfnGetGameDirectory

=============
*/
static const char *pfnGetGameDirectory( void )
{
	static char	szGetGameDir[MAX_SYSPATH];

	Q_strncpy( szGetGameDir, GI->gamefolder, sizeof( szGetGameDir ));
	return szGetGameDir;
}

/*
=============
pfnGetLevelName

=============
*/
static const char *pfnGetLevelName( void )
{
	static char	mapname[64];

	// a1ba: don't return maps/.bsp if no map is loaded yet
	// in GoldSrc this is handled by cl.levelname field but we don't have it
	// so emulate this behavior here
	if( cls.state >= ca_connected && !COM_StringEmpty( clgame.mapname ))
		Q_snprintf( mapname, sizeof( mapname ), "maps/%s.bsp", clgame.mapname );
	else mapname[0] = '\0'; // not in game

	return mapname;
}

/*
=============
pfnGetScreenFade

=============
*/
static void GAME_EXPORT pfnGetScreenFade( struct screenfade_s *fade )
{
	if( fade ) *fade = clgame.fade;
}

/*
=============
pfnSetScreenFade

=============
*/
static void GAME_EXPORT pfnSetScreenFade( struct screenfade_s *fade )
{
	if( fade ) clgame.fade = *fade;
}

/*
=============
pfnLoadMapSprite

=============
*/
static model_t *pfnLoadMapSprite( const char *filename )
{
	model_t *mod = Mod_FindName( filename, false );

	if( CL_LoadHudSprite( filename, mod, SPR_MAPSPRITE, 0 ))
		return mod;

	return NULL;
}

/*
=============
COM_AddAppDirectoryToSearchPath

=============
*/
static void GAME_EXPORT COM_AddAppDirectoryToSearchPath( const char *pszBaseDir, const char *appName )
{
	FS_AddGameHierarchy( pszBaseDir, FS_NOWRITE_PATH );
}


/*
===========
COM_ExpandFilename

Finds the file in the search path, copies over the name with the full path name.
This doesn't search in the pak file.
===========
*/
static int GAME_EXPORT COM_ExpandFilename( const char *fileName, char *nameOutBuffer, int nameOutBufferSize )
{
	char		result[MAX_SYSPATH];

	if( COM_StringEmptyOrNULL( fileName ) || !nameOutBuffer || nameOutBufferSize <= 0 )
		return 0;

	// filename examples:
	// media\sierra.avi - D:\Xash3D\valve\media\sierra.avi
	// models\barney.mdl - D:\Xash3D\bshift\models\barney.mdl
	if( g_fsapi.GetFullDiskPath( result, sizeof( result ), fileName, false ))
	{
		// check for enough room
		if( Q_strlen( result ) > nameOutBufferSize )
			return 0;

		Q_strncpy( nameOutBuffer, result, nameOutBufferSize );
		return 1;
	}
	return 0;
}

/*
=============
PlayerInfo_ValueForKey

=============
*/
static const char *PlayerInfo_ValueForKey( int playerNum, const char *key )
{
	// find the player
	if(( playerNum > cl.maxclients ) || ( playerNum < 1 ))
		return NULL;

	if( !cl.players[playerNum-1].name[0] )
		return NULL;

	return Info_ValueForKey( cl.players[playerNum-1].userinfo, key );
}

/*
=============
PlayerInfo_SetValueForKey

=============
*/
static void GAME_EXPORT PlayerInfo_SetValueForKey( const char *key, const char *value )
{
	if( !Q_strcmp( Info_ValueForKey( cls.userinfo, key ), value ))
		return; // no changes ?

	convar_t *var = Cvar_FindVar( key );

	if( var && FBitSet( var->flags, FCVAR_USERINFO ))
	{
		Cvar_DirectSet( var, value );
	}
	else if( Info_SetValueForStarKey( cls.userinfo, key, value, sizeof( cls.userinfo )))
	{
		// time to update server copy of userinfo
		CL_UpdateInfo( key, value );
	}
}

/*
=============
pfnGetPlayerUniqueID

=============
*/
static qboolean GAME_EXPORT pfnGetPlayerUniqueID( int iPlayer, char playerID[16] )
{
	if( iPlayer < 1 || iPlayer > cl.maxclients )
		return false;

	// make sure there is a player here..
	if( !cl.players[iPlayer-1].userinfo[0] || !cl.players[iPlayer-1].name[0] )
		return false;

	memcpy( playerID, cl.players[iPlayer-1].hashedcdkey, 16 );
	return true;
}

/*
=============
pfnGetTrackerIDForPlayer

obsolete, unused
=============
*/
static int GAME_EXPORT pfnGetTrackerIDForPlayer( int playerSlot )
{
	return 0;
}

/*
=============
pfnGetPlayerForTrackerID

obsolete, unused
=============
*/
static int GAME_EXPORT pfnGetPlayerForTrackerID( int trackerID )
{
	return 0;
}

/*
=============
pfnServerCmdUnreliable

=============
*/
static int GAME_EXPORT pfnServerCmdUnreliable( char *szCmdString )
{
	if( COM_StringEmptyOrNULL( szCmdString ))
		return 0;

	MSG_BeginClientCmd( &cls.datagram, clc_stringcmd );
	MSG_WriteString( &cls.datagram, szCmdString );

	return 1;
}

/*
=============
pfnGetMousePos

=============
*/
static void GAME_EXPORT pfnGetMousePos( struct tagPOINT *ppt )
{
	if( !ppt )
		return;

	int x, y;
	Platform_GetMousePos( &x, &y );

	ppt->x = x;
	ppt->y = y;
}

/*
=============
pfnSetMouseEnable

legacy of dinput code
=============
*/
static void GAME_EXPORT pfnSetMouseEnable( qboolean fEnable )
{
}


/*
=============
pfnGetServerTime

=============
*/
static float GAME_EXPORT pfnGetClientOldTime( void )
{
	return cl.oldtime;
}

/*
=============
pfnGetGravity

=============
*/
static float GAME_EXPORT pfnGetGravity( void )
{
	return clgame.movevars.gravity;
}

/*
=============
pfnEnableTexSort

TODO: implement
=============
*/
static void GAME_EXPORT pfnEnableTexSort( int enable )
{
}

/*
=============
pfnSetLightmapColor

TODO: implement
=============
*/
static void GAME_EXPORT pfnSetLightmapColor( float red, float green, float blue )
{
}

/*
=============
pfnSetLightmapScale

TODO: implement
=============
*/
static void GAME_EXPORT pfnSetLightmapScale( float scale )
{
}

/*
=============
pfnSPR_DrawGeneric

=============
*/
static void GAME_EXPORT pfnSPR_DrawGeneric( int frame, int x, int y, const wrect_t *prc, int blendsrc, int blenddst, int width, int height )
{
#if 0 // REFTODO:
	pglEnable( GL_BLEND );
	pglBlendFunc( blendsrc, blenddst ); // g-cont. are params is valid?
#endif
	SPR_DrawGeneric( frame, x, y, width, height, prc );
}

/*
=============
LocalPlayerInfo_ValueForKey

=============
*/
static const char *GAME_EXPORT LocalPlayerInfo_ValueForKey( const char* key )
{
	return Info_ValueForKey( cls.userinfo, key );
}

/*
=============
pfnVGUI2DrawCharacter

=============
*/
static int GAME_EXPORT pfnVGUI2DrawCharacter( int x, int y, int number, unsigned int font )
{
	return pfnDrawCharacter( x, y, number, 255, 255, 255 );
}

/*
=============
pfnVGUI2DrawCharacterAdditive

=============
*/
static int GAME_EXPORT pfnVGUI2DrawCharacterAdditive( int x, int y, int ch, int r, int g, int b, unsigned int font )
{
	return pfnDrawCharacter( x, y, ch, r, g, b );
}

/*
=============
pfnDrawString

=============
*/
static int GAME_EXPORT pfnDrawString( int x, int y, const char *str, int r, int g, int b )
{
	rgba_t color = { r, g, b, 255 };
	int flags = FONT_DRAW_HUD | FONT_DRAW_NOLF;

	if( hud_utf8.value )
		SetBits( flags, FONT_DRAW_UTF8 );

	return CL_DrawString( x, y, str, color, &cls.creditsFont, flags );
}

/*
=============
pfnDrawStringReverse

=============
*/
static int GAME_EXPORT pfnDrawStringReverse( int x, int y, const char *str, int r, int g, int b )
{
	rgba_t color = { r, g, b, 255 };
	int flags = FONT_DRAW_HUD | FONT_DRAW_NOLF;

	if( hud_utf8.value )
		SetBits( flags, FONT_DRAW_UTF8 );

	int width;
	CL_DrawStringLen( &cls.creditsFont, str, &width, NULL, flags );

	x -= width;

	return CL_DrawString( x, y, str, color, &cls.creditsFont, flags );
}

/*
=============
GetCareerGameInterface

=============
*/
static void *GAME_EXPORT GetCareerGameInterface( void )
{
	Msg( "^1Career GameInterface called!\n" );
	return NULL;
}

/*
=============
pfnPlaySoundVoiceByName

=============
*/
static void GAME_EXPORT pfnPlaySoundVoiceByName( char *filename, float volume, int pitch )
{
	int hSound = S_RegisterSound( filename );

	S_StartSound( NULL, cl.viewentity, CHAN_NETWORKVOICE_END + 1, hSound, volume, 1.0, pitch, SND_STOP_LOOPING );
}

/*
=============
pfnMP3_InitStream

=============
*/
static void GAME_EXPORT pfnMP3_InitStream( char *filename, int looping )
{
	if( !filename )
	{
		S_StopBackgroundTrack();
		return;
	}

	if( looping )
	{
		S_StartBackgroundTrack( filename, filename, 0, false );
	}
	else
	{
		S_StartBackgroundTrack( filename, NULL, 0, false );
	}
}

/*
=============
pfnPlaySoundByNameAtPitch

=============
*/
static void GAME_EXPORT pfnPlaySoundByNameAtPitch( char *filename, float volume, int pitch )
{
	int hSound = S_RegisterSound( filename );
	S_StartSound( NULL, cl.viewentity, CHAN_ITEM, hSound, volume, 1.0, pitch, SND_STOP_LOOPING );
}

/*
=============
pfnFillRGBABlend

=============
*/
static void GAME_EXPORT CL_FillRGBABlend( int x, int y, int w, int h, int r, int g, int b, int a )
{
	float x_ = x, y_ = y, w_ = w, h_ = h;

	r = bound( 0, r, 255 );
	g = bound( 0, g, 255 );
	b = bound( 0, b, 255 );
	a = bound( 0, a, 255 );

	SPR_AdjustSize( &x_, &y_, &w_, &h_ );

	ref.dllFuncs.FillRGBA( kRenderTransTexture, x_, y_, w_, h_, r, g, b, a );
}

/*
=============
pfnGetAppID

=============
*/
static int GAME_EXPORT pfnGetAppID( void )
{
	return 70; // Half-Life AppID
}

/*
=============
pfnVguiWrap2_GetMouseDelta

TODO: implement
=============
*/
static void GAME_EXPORT pfnVguiWrap2_GetMouseDelta( int *x, int *y )
{
}

/*
=============
pfnParseFile

handle colon separately
=============
*/
static char *pfnParseFile( char *data, char *token )
{
	// GoldSrc uses 1024 byte tokens
	return COM_ParseFileSafe( data, token, 1024, PFILE_HANDLECOLON, NULL, NULL );
}

/*
=================
TriAPI implementation

=================
*/
/*
=================
TriRenderMode
=================
*/
void TriRenderMode( int mode )
{
	clgame.ds.renderMode = mode;
	ref.dllFuncs.TriRenderMode( mode );
}

/*
=================
TriColor4f
=================
*/
void TriColor4f( float r, float g, float b, float a )
{
	if( clgame.ds.renderMode == kRenderTransAlpha )
		ref.dllFuncs.Color4ub( r * 255.9f, g * 255.9f, b * 255.9f, a * 255.0f );
	else ref.dllFuncs.Color4f( r * a, g * a, b * a, 1.0 );

	clgame.ds.triRGBA[0] = r;
	clgame.ds.triRGBA[1] = g;
	clgame.ds.triRGBA[2] = b;
	clgame.ds.triRGBA[3] = a;
}

/*
=============
TriColor4ub
=============
*/
void TriColor4ub( byte r, byte g, byte b, byte a )
{
	clgame.ds.triRGBA[0] = r * (1.0f / 255.0f);
	clgame.ds.triRGBA[1] = g * (1.0f / 255.0f);
	clgame.ds.triRGBA[2] = b * (1.0f / 255.0f);
	clgame.ds.triRGBA[3] = a * (1.0f / 255.0f);

	ref.dllFuncs.Color4f( clgame.ds.triRGBA[0], clgame.ds.triRGBA[1], clgame.ds.triRGBA[2], 1.0f );
}

/*
=============
TriBrightness
=============
*/
void TriBrightness( float brightness )
{
	float r = clgame.ds.triRGBA[0] * clgame.ds.triRGBA[3] * brightness;
	float g = clgame.ds.triRGBA[1] * clgame.ds.triRGBA[3] * brightness;
	float b = clgame.ds.triRGBA[2] * clgame.ds.triRGBA[3] * brightness;

	ref.dllFuncs.Color4f( r, g, b, 1.0f );
}

/*
=============
TriCullFace
=============
*/
void TriCullFace( TRICULLSTYLE style )
{
	clgame.ds.cullMode = style;
	ref.dllFuncs.CullFace( style );
}

/*
=============
TriWorldToScreen
convert world coordinates (x,y,z) into screen (x, y)
=============
*/
int TriWorldToScreen( const float *world, float *screen )
{
	return ref.dllFuncs.WorldToScreen( world, screen );
}

/*
=============
TriBoxInPVS

check box in pvs (absmin, absmax)
=============
*/
int TriBoxInPVS( float *mins, float *maxs )
{
	return Mod_BoxVisible( mins, maxs, ref.dllFuncs.Mod_GetCurrentVis( ));
}

/*
=============
TriLightAtPoint
NOTE: dlights are ignored
=============
*/
void TriLightAtPoint( float *pos, float *value )
{
	if( !pos || !value ) return;

	colorVec vLightColor = ref.dllFuncs.R_LightPoint( pos );

	value[0] = vLightColor.r;
	value[1] = vLightColor.g;
	value[2] = vLightColor.b;
}

/*
=============
TriColor4fRendermode
Heavy legacy of Quake...
=============
*/
void TriColor4fRendermode( float r, float g, float b, float a, int rendermode )
{
	if( rendermode == kRenderTransAlpha )
	{
		clgame.ds.triRGBA[3] = a / 255.0f;
		ref.dllFuncs.Color4f( r, g, b, a );
	}
	else ref.dllFuncs.Color4f( r * a, g * a, b * a, 1.0f );
}


/*
=============
TriSpriteTexture

bind current texture
=============
*/
int TriSpriteTexture( model_t *pSpriteModel, int frame )
{
	int gl_texturenum = R_GetSpriteTexture( pSpriteModel, frame );

	if( gl_texturenum <= 0 )
		return 0;

	ref.dllFuncs.GL_Bind( XASH_TEXTURE0, gl_texturenum );

	return 1;
}

/*
=================
DemoApi implementation

=================
*/
/*
=================
Demo_IsTimeDemo

=================
*/
static int GAME_EXPORT Demo_IsTimeDemo( void )
{
	return cls.timedemo;
}

/*
=================
NetworkApi implementation

=================
*/
/*
=================
NetAPI_InitNetworking

=================
*/
static void GAME_EXPORT NetAPI_InitNetworking( void )
{
	NET_Config( true, false ); // allow remote
}

/*
=================
NetAPI_InitNetworking

=================
*/
static void GAME_EXPORT NetAPI_Status( net_status_t *status )
{
	qboolean	connected = false;
	int	packet_loss = 0;

	Assert( status != NULL );

	if( cls.state > ca_disconnected && cls.state != ca_cinematic )
		connected = true;

	if( cls.state == ca_active )
		packet_loss = bound( 0, (int)cls.packet_loss, 100 );

	status->connected = connected;
	status->connection_time = (connected) ? (host.realtime - cls.netchan.connect_time) : 0.0;
	status->latency = (connected) ? cl.frames[cl.parsecountmod].latency : 0.0;
	status->remote_address = cls.netchan.remote_address;
	status->packet_loss = packet_loss;
	NET_GetLocalAddress( &status->local_address, NULL ); // NetAPI doesn't know about IPv6
	status->rate = rate.value;
}

/*
=================
NetAPI_SendRequest

=================
*/
static void GAME_EXPORT NetAPI_SendRequest( int context, int request, int flags, double timeout, netadr_t *remote_address, net_api_response_func_t response )
{
	if( !response )
	{
		Con_DPrintf( S_ERROR "%s: no callback specified for request with context %i!\n", __func__, context );
		return;
	}

	// FIXME: call pfnFunc and tell client.dll about errors?

	if( NET_NetadrType( remote_address ) == NA_IPX || NET_NetadrType( remote_address ) == NA_BROADCAST_IPX )
		return; // IPX no longer support

	switch( request )
	{
	case NETAPI_REQUEST_SERVERLIST:
		return; // no support for server list requests
	case NETAPI_REQUEST_PING:
	case NETAPI_REQUEST_RULES:
	case NETAPI_REQUEST_PLAYERS:
	case NETAPI_REQUEST_DETAILS:
		break;
	default:
		Con_Printf( S_ERROR "%s: unknown request type %d, context %i\n", __func__, request, context );
		return;
	}

	// find a free request
	net_request_t *nr = NULL, *oldest_nr = NULL;
	int i;
	double max_timeout = 0;
	for( i = 0; i < ARRAYSIZE( clgame.net_requests ); i++ )
	{
		nr = &clgame.net_requests[i];

		if(( host.realtime - nr->timesend ) > max_timeout )
		{
			max_timeout = host.realtime - nr->timesend;
			oldest_nr = nr;
		}

		if( !nr->pfnFunc )
			break;
	}

	if( i == ARRAYSIZE( clgame.net_requests ))
	{
		// no free requests? use oldest
		nr = oldest_nr;
	}

	if( !nr )
	{
		Con_Printf( S_ERROR "%s: no free requests\n", __func__ );
		return;
	}

	// clear slot
	memset( nr, 0, sizeof( *nr ));

	// create a new request
	nr->timesend = host.realtime;
	nr->timeout = nr->timesend + timeout;
	nr->pfnFunc = response;
	nr->resp.context = context;
	nr->resp.type = request;
	nr->resp.remote_address = *remote_address;
	nr->flags = flags;
	nr->challenge = -1;

	if( !CL_NetRequestSend( nr ))
		Con_Printf( S_ERROR "%s: failed to send net request for type %d with context %i\n", __func__, request, context );
}

/*
=================
NetAPI_CancelRequest

=================
*/
static void GAME_EXPORT NetAPI_CancelRequest( int context )
{
	// find a specified request
	for( int i = 0; i < ARRAYSIZE( clgame.net_requests ); i++ )
	{
		net_request_t *nr = &clgame.net_requests[i];

		if( clgame.net_requests[i].resp.context == context )
		{
			if( nr->pfnFunc )
			{
				SetBits( nr->resp.error, NET_ERROR_TIMEOUT );
				nr->resp.ping = host.realtime - nr->timesend;
				nr->pfnFunc( &nr->resp );
			}

			memset( &clgame.net_requests[i], 0, sizeof( net_request_t ));
			break;
		}
	}
}

/*
=================
NetAPI_CancelAllRequests

=================
*/
void GAME_EXPORT NetAPI_CancelAllRequests( void )
{
	// tell the user about cancel
	for( int i = 0; i < ARRAYSIZE( clgame.net_requests ); i++ )
	{
		net_request_t *nr = &clgame.net_requests[i];
		if( !nr->pfnFunc ) continue;	// not used
		SetBits( nr->resp.error, NET_ERROR_TIMEOUT );
		nr->resp.ping = host.realtime - nr->timesend;
		nr->pfnFunc( &nr->resp );
	}

	memset( clgame.net_requests, 0, sizeof( clgame.net_requests ));
}

/*
=================
NetAPI_AdrToString

=================
*/
static const char *NetAPI_AdrToString( netadr_t *a )
{
	return NET_AdrToString( *a );
}

/*
=================
NetAPI_CompareAdr

=================
*/
static int GAME_EXPORT NetAPI_CompareAdr( netadr_t *a, netadr_t *b )
{
	return NET_CompareAdr( *a, *b );
}

/*
=================
NetAPI_RemoveKey

=================
*/
static void GAME_EXPORT NetAPI_RemoveKey( char *s, const char *key )
{
	Info_RemoveKey( s, key );
}

/*
=================
NetAPI_SetValueForKey

=================
*/
static void GAME_EXPORT NetAPI_SetValueForKey( char *s, const char *key, const char *value, int maxsize )
{
	if( key[0] == '*' ) return;
	Info_SetValueForStarKey( s, key, value, maxsize );
}


/*
=================
IVoiceTweak implementation

TODO: implement
=================
*/
/*
=================
Voice_StartVoiceTweakMode

=================
*/
static int GAME_EXPORT Voice_StartVoiceTweakMode( void )
{
	return 0;
}

/*
=================
Voice_EndVoiceTweakMode

=================
*/
static void GAME_EXPORT Voice_EndVoiceTweakMode( void )
{
}

/*
=================
Voice_SetControlFloat

=================
*/
static void GAME_EXPORT Voice_SetControlFloat( VoiceTweakControl iControl, float value )
{
}

/*
=================
Voice_GetControlFloat

=================
*/
static float GAME_EXPORT Voice_GetControlFloat( VoiceTweakControl iControl )
{
	return 1.0f;
}

static void GAME_EXPORT VGui_ViewportPaintBackground( int extents[4] )
{
	// stub
}

static cvar_t* GAME_EXPORT CL_CvarGetPointer( const char *szVarName )
{
	cvar_t *result = (cvar_t *)Cvar_FindVar( szVarName );

	if( !result )
		Con_DPrintf( S_WARN "%s: client tried to get non-existent cvar \"%s\"\n", __func__, szVarName );
	
	return result;
}

// shared between client and server
triangleapi_t gTriApi;

static efx_api_t gEfxApi =
{
	R_AllocParticle,
	R_BlobExplosion,
	R_Blood,
	R_BloodSprite,
	R_BloodStream,
	R_BreakModel,
	R_Bubbles,
	R_BubbleTrail,
	R_BulletImpactParticles,
	R_EntityParticles,
	R_Explosion,
	R_FizzEffect,
	R_FireField,
	R_FlickerParticles,
	R_FunnelSprite,
	R_Implosion,
	R_LargeFunnel,
	R_LavaSplash,
	R_MultiGunshot,
	R_MuzzleFlash,
	R_ParticleBox,
	R_ParticleBurst,
	R_ParticleExplosion,
	R_ParticleExplosion2,
	R_ParticleLine,
	R_PlayerSprites,
	R_Projectile,
	R_RicochetSound,
	R_RicochetSprite,
	R_RocketFlare,
	R_RocketTrail,
	R_RunParticleEffect,
	R_ShowLine,
	R_SparkEffect,
	R_SparkShower,
	R_SparkStreaks,
	R_Spray,
	R_Sprite_Explode,
	R_Sprite_Smoke,
	R_Sprite_Spray,
	R_Sprite_Trail,
	R_Sprite_WallPuff,
	R_StreakSplash,
	R_TracerEffect,
	R_UserTracerParticle,
	R_TracerParticles,
	R_TeleportSplash,
	R_TempSphereModel,
	R_TempModel,
	R_DefaultSprite,
	R_TempSprite,
	CL_DecalIndex,
	CL_DecalIndexFromName,
	CL_DecalShoot,
	R_AttachTentToPlayer,
	R_KillAttachedTents,
	R_BeamCirclePoints,
	R_BeamEntPoint,
	R_BeamEnts,
	R_BeamFollow,
	R_BeamKill,
	R_BeamLightning,
	R_BeamPoints,
	R_BeamRing,
	CL_AllocDlight,
	CL_AllocElight,
	CL_TempEntAlloc,
	CL_TempEntAllocNoModel,
	CL_TempEntAllocHigh,
	CL_TempEntAllocCustom,
	R_GetPackedColor,
	R_LookupColor,
	CL_DecalRemoveAll,
	CL_FireCustomDecal,
};

static event_api_t gEventApi =
{
	EVENT_API_VERSION,
	pfnPlaySound,
	S_StopSound,
	CL_FindModelIndex,
	pfnIsLocal,
	pfnLocalPlayerDucking,
	pfnLocalPlayerViewheight,
	pfnLocalPlayerBounds,
	pfnIndexFromTrace,
	pfnGetPhysent,
	CL_SetUpPlayerPrediction,
	CL_PushPMStates,
	CL_PopPMStates,
	CL_SetSolidPlayers,
	CL_SetTraceHull,
	CL_PlayerTrace,
	CL_ClientWeaponAnim,
	pfnPrecacheEvent,
	CL_PlaybackEvent,
	PM_CL_TraceTexture,
	pfnStopAllSounds,
	pfnKillEvents,
	CL_PlayerTraceExt,		// Xash3D added
	CL_SoundFromIndex,
	pfnTraceSurface,
	pfnGetMoveVars,
	CL_VisTraceLine,
	pfnGetVisent,
	CL_TestLine,
	CL_PushTraceBounds,
	CL_PopTraceBounds,
};

static demo_api_t gDemoApi =
{
	(void *)CL_IsRecordDemo,
	(void *)CL_IsPlaybackDemo,
	Demo_IsTimeDemo,
	CL_WriteDemoUserMessage,
};

net_api_t gNetApi =
{
	NetAPI_InitNetworking,
	NetAPI_Status,
	NetAPI_SendRequest,
	NetAPI_CancelRequest,
	NetAPI_CancelAllRequests,
	NetAPI_AdrToString,
	NetAPI_CompareAdr,
	(void *)NET_StringToAdr,
	Info_ValueForKey,
	NetAPI_RemoveKey,
	NetAPI_SetValueForKey,
};

static IVoiceTweak gVoiceApi =
{
	Voice_StartVoiceTweakMode,
	Voice_EndVoiceTweakMode,
	Voice_SetControlFloat,
	Voice_GetControlFloat,
};

// engine callbacks
static cl_enginefunc_t gEngfuncs =
{
	pfnSPR_Load,
	pfnSPR_Frames,
	pfnSPR_Height,
	pfnSPR_Width,
	pfnSPR_Set,
	pfnSPR_Draw,
	pfnSPR_DrawHoles,
	pfnSPR_DrawAdditive,
	SPR_EnableScissor,
	SPR_DisableScissor,
	SPR_GetList,
	CL_FillRGBA,
	CL_GetScreenInfo,
	pfnSetCrosshair,
	pfnCvar_RegisterClientVariable,
	Cvar_VariableValue,
	Cvar_VariableString,
	Cmd_AddClientCommand,
	pfnHookUserMsg,
	pfnServerCmd,
	pfnClientCmd,
	pfnGetPlayerInfo,
	pfnPlaySoundByName,
	pfnPlaySoundByIndex,
	AngleVectors,
	CL_TextMessageGet,
	pfnDrawCharacter,
	pfnDrawConsoleString,
	pfnDrawSetTextColor,
	pfnDrawConsoleStringLen,
	pfnConsolePrint,
	pfnCenterPrint,
	pfnGetWindowCenterX,
	pfnGetWindowCenterY,
	pfnGetViewAngles,
	pfnSetViewAngles,
	CL_GetMaxClients,
	Cvar_SetValue,
	Cmd_Argc,
	Cmd_Argv,
	Con_Printf,
	Con_DPrintf,
	Con_NPrintf,
	Con_NXPrintf,
	pfnPhysInfo_ValueForKey,
	pfnServerInfo_ValueForKey,
	pfnGetClientMaxspeed,
	COM_CheckParm,
	Key_Event,
	Platform_GetMousePos,
	pfnIsNoClipping,
	CL_GetLocalPlayer,
	CL_GetViewModel,
	CL_GetEntityByIndex,
	pfnGetClientTime,
	pfnCalcShake,
	pfnApplyShake,
	PM_CL_PointContents,
	CL_WaterEntity,
	PM_CL_TraceLine,
	CL_LoadModel,
	CL_AddEntity,
	CL_GetSpritePointer,
	pfnPlaySoundByNameAtLocation,
	pfnPrecacheEvent,
	CL_PlaybackEvent,
	CL_ClientWeaponAnim,
	COM_RandomFloat,
	COM_RandomLong,
	pfnHookEvent,
	Con_Visible,
	pfnGetGameDirectory,
	CL_CvarGetPointer,
	Key_LookupBinding,
	pfnGetLevelName,
	pfnGetScreenFade,
	pfnSetScreenFade,
	VGui_GetPanel,
	VGui_ViewportPaintBackground,
	COM_LoadFile,
	pfnParseFile,
	COM_FreeFile,
	&gTriApi,
	&gEfxApi,
	&gEventApi,
	&gDemoApi,
	&gNetApi,
	&gVoiceApi,
	pfnIsSpectateOnly,
	pfnLoadMapSprite,
	COM_AddAppDirectoryToSearchPath,
	COM_ExpandFilename,
	PlayerInfo_ValueForKey,
	PlayerInfo_SetValueForKey,
	pfnGetPlayerUniqueID,
	pfnGetTrackerIDForPlayer,
	pfnGetPlayerForTrackerID,
	pfnServerCmdUnreliable,
	pfnGetMousePos,
	Platform_SetMousePos,
	pfnSetMouseEnable,
	Cvar_GetList,
	(void*)Cmd_GetFirstFunctionHandle,
	(void*)Cmd_GetNextFunctionHandle,
	(void*)Cmd_GetName,
	pfnGetClientOldTime,
	pfnGetGravity,
	CL_ModelHandle,
	pfnEnableTexSort,
	pfnSetLightmapColor,
	pfnSetLightmapScale,
	pfnSequenceGet,
	pfnSPR_DrawGeneric,
	pfnSequencePickSentence,
	pfnDrawString,
	pfnDrawStringReverse,
	LocalPlayerInfo_ValueForKey,
	pfnVGUI2DrawCharacter,
	pfnVGUI2DrawCharacterAdditive,
	Sound_GetApproxWavePlayLen,
	GetCareerGameInterface,
	Cvar_Set,
	pfnIsCareerMatch,
	pfnPlaySoundVoiceByName,
	pfnMP3_InitStream,
	Sys_DoubleTime,
	pfnProcessTutorMessageDecayBuffer,
	pfnConstructTutorMessageDecayBuffer,
	pfnResetTutorMessageDecayData,
	pfnPlaySoundByNameAtPitch,
	CL_FillRGBABlend,
	pfnGetAppID,
	Cmd_AliasGetList,
	pfnVguiWrap2_GetMouseDelta,
	pfnFilteredClientCmd
};

void CL_UnloadProgs( void )
{
	if( !clgame.hInstance ) return;

	CL_FreeEdicts();
	CL_FreeTempEnts();
	CL_FreeViewBeams();
	CL_FreeParticles();
	CL_ClearAllRemaps();
	Mod_ClearUserData();

	// NOTE: HLFX 0.5 has strange bug: hanging on exit if no map was loaded
	if( Q_stricmp( GI->gamefolder, "hlfx" ) || GI->version != 0.5f )
		clgame.dllFuncs.pfnShutdown();

	// if vgui_support API was provided by the client library, it must be
	// shut down before the library is unloaded, regardless of what gameinfo says
	if( VGui_IsProvidedByClientDll( ))
		VGui_Shutdown();

	Cvar_DirectFullSet( &cl_background, "0", FCVAR_READ_ONLY );
	Cvar_FullSet( "host_clientloaded", "0", FCVAR_READ_ONLY );

	Cvar_Unlink( FCVAR_CLIENTDLL );
	Cmd_Unlink( CMD_CLIENTDLL );

	COM_FreeLibrary( clgame.hInstance );
	Mem_FreePool( &cls.mempool );
	Mem_FreePool( &clgame.mempool );
	memset( &clgame, 0, sizeof( clgame ));
}

static model_t *pfnStudio_Mod_ForName( const char *name, int crash )
{
	return Mod_ForName( name, crash, false );
}

static void *pfnStudio_Mod_Extradata( model_t *mod )
{
	return Mod_StudioExtradata( mod );
}

static void pfnStudio_GetAliasScale( float *x, float *y )
{
	if( x ) *x = 1.0f;
	if( y ) *y = 1.0f;
}

static float ***pfnStudio_GetAliasTransform( void )
{
	return NULL;
}

static model_t *pfnStudio_GetChromeSprite( void )
{
	return cl_sprite_shell;
}

static int pfnStudio_IsHardware( void )
{
	return 1;
}

static engine_studio_api_t gStudioAPI =
{
	.Mem_Calloc              = Mod_Calloc,
	.Cache_Check             = Mod_CacheCheck,
	.LoadCacheFile           = Mod_LoadCacheFile,
	.Mod_ForName             = pfnStudio_Mod_ForName,
	.Mod_Extradata           = pfnStudio_Mod_Extradata,
	.GetModelByIndex         = CL_ModelHandle,
	.GetCvar                 = CL_CvarGetPointer,
	.GetChromeSprite         = pfnStudio_GetChromeSprite,
	.GetAliasScale           = pfnStudio_GetAliasScale,
	.StudioGetAliasTransform = pfnStudio_GetAliasTransform,
	.GetViewEntity           = CL_GetViewModel,
	.IsHardware              = pfnStudio_IsHardware,
};

static void CL_InitStudioAPI( void )
{
	static r_studio_interface_t gDefaultStudioDraw;

	if( !ref.dllFuncs.R_StudioFillAPI( &gStudioAPI, &gDefaultStudioDraw ))
		return;

	r_studio_interface_t *pStudioDraw = &gDefaultStudioDraw;

	if( clgame.dllFuncs.pfnGetStudioModelInterface )
		clgame.dllFuncs.pfnGetStudioModelInterface( STUDIO_INTERFACE_VERSION, &pStudioDraw, &gStudioAPI );

	ref.dllFuncs.R_StudioSetDrawInterface( pStudioDraw );
}

#if XASH_SDL == 3
typedef struct
{
	uint8_t major;
	uint8_t minor;
	uint8_t patch;
} sdl2_version_t;

typedef void (*pfnSDL2_GetVersion_t)( sdl2_version_t *ver );

// TODO: drop this once we ship an SDL2 shim that forwards into SDL3
static void CL_CheckLoadedSDL2( const char *name )
{
	pfnSDL2_GetVersion_t pfnGetVersion = COM_GetProcAddressFromDependency( clgame.hInstance, CLIENT_SDL2_LIBRARY, "SDL_GetVersion" );
	sdl2_version_t ver = { 0 };

	if( !pfnGetVersion )
		Sys_Error( "%s depends on " CLIENT_SDL2_LIBRARY " but the engine can't tell which SDL2 got loaded next to its SDL3.\nRun an SDL2 build of the engine to play this game.", name );

	pfnGetVersion( &ver );

	// sdl2-compat deliberately reports a patch level far above any real SDL2 release so applications can tell it apart
	if( ver.patch < 50 )
		Sys_Error( "%s loaded SDL2 %u.%u.%u next to the engine's SDL3, two SDL major versions can't share a process.\nRun an SDL2 build of the engine to play this game.", name, ver.major, ver.minor, ver.patch );

	Con_Printf( S_WARN "%s runs through sdl2-compat %u.%u.%u. This setup is unsupported and prone to bugs, use an SDL2 build of the engine if something misbehaves.\n", name, ver.major, ver.minor, ver.patch );
}
#endif // XASH_SDL == 3

qboolean CL_LoadProgs( const char *name )
{
	static playermove_t		gpMove;
	CL_EXPORT_FUNCS	GetClientAPI; // single export
	qboolean valid_single_export = false;
	qboolean missed_exports = false;
	qboolean try_internal_vgui_support = GI->internal_vgui_support;
#if XASH_ANDROID || XASH_IOS
	// The Sven mobile client statically links FreeVGUI and exports its API.
	// Do not probe vgui.so before loading that client, even with old gameinfo.
	if( !Q_stricmp( GI->gamefolder, "svencoop" ))
		try_internal_vgui_support = true;
#endif

	if( clgame.hInstance ) CL_UnloadProgs();

#if ( XASH_WIN32 && !XASH_64BIT ) || XASH_SDL == 3
	const qboolean uses_sdl2 = COM_CheckLibraryDirectDependency( name, CLIENT_SDL2_LIBRARY, false );
#endif

	// a1ba: we need to check if client.dll has direct dependency on SDL2
	// and if so, disable relative mouse mode
#if XASH_WIN32 && !XASH_64BIT
	clgame.client_dll_uses_sdl = uses_sdl2;
	Con_Printf( S_NOTE "%s uses %s for mouse input\n", name, uses_sdl2 ? "SDL2" : "Windows API" );
#endif

	// initialize PlayerMove
	clgame.pmove = &gpMove;

	cls.mempool = Mem_AllocPool( "Client Static Pool" );
	clgame.mempool = Mem_AllocPool( "Client Edicts Zone" );
	clgame.entities = NULL;

	// NOTE: important stuff!
	// vgui must startup BEFORE loading client.dll to avoid get error ERROR_NOACESS during LoadLibrary
	if( !try_internal_vgui_support && VGui_LoadProgs( NULL ))
		VGui_Startup( NULL, refState.width, refState.height );
	else
		try_internal_vgui_support = true; // we failed to load vgui_support, but let's probe client.dll for support anyway

	clgame.hInstance = COM_LoadLibrary( name, false, false );

	if( !clgame.hInstance )
	{
#if XASH_SDL == 3
		if( uses_sdl2 )
			COM_PushLibraryError( "The client library needs " CLIENT_SDL2_LIBRARY " which this SDL3 build of the engine doesn't ship. Install sdl2-compat or run an SDL2 build of the engine." );
#endif
		return false;
	}

#if XASH_SDL == 3
	if( uses_sdl2 )
		CL_CheckLoadedSDL2( name );
#endif

	// delayed vgui initialization for internal support
	if( try_internal_vgui_support && VGui_LoadProgs( clgame.hInstance ))
		VGui_Startup( NULL, refState.width, refState.height );

	// clear exports
	ClearExports( cdll_exports, ARRAYSIZE( cdll_exports ));

	// trying to get single export
	if(( GetClientAPI = COM_GetProcAddress( clgame.hInstance, "GetClientAPI" )) != NULL )
	{
		Con_Reportf( "%s: found single callback export\n", __func__ );

		// trying to fill interface now
		GetClientAPI( &clgame.dllFuncs );
	}
	else if(( GetClientAPI = COM_GetProcAddress( clgame.hInstance, "F" )) != NULL )
	{
		Con_Reportf( "%s: found single callback export (secured client dlls)\n", __func__ );

		// trying to fill interface now
		CL_GetSecuredClientAPI( GetClientAPI );
	}

	if( GetClientAPI != NULL ) // check critical functions again
		valid_single_export = ValidateExports( cdll_exports, ARRAYSIZE( cdll_exports ));

	for( int i = 0; i < ARRAYSIZE( cdll_exports ); i++ )
	{
		if( *(cdll_exports[i].func) != NULL )
			continue; // already got through 'F' or 'GetClientAPI'

		// functions are cleared before all the extensions are evaluated
		if(( *(cdll_exports[i].func) = (void *)COM_GetProcAddress( clgame.hInstance, cdll_exports[i].name )) == NULL )
		{
			Con_Reportf( S_ERROR "%s: failed to get address of %s proc\n", __func__, cdll_exports[i].name );

			// print all not found exports at once, for debug
			missed_exports = true;
		}
	}

	if( missed_exports )
	{
		if( clgame.dllFuncs.pfnInit && clgame.dllFuncs.pfnRedraw && clgame.dllFuncs.pfnReset && clgame.dllFuncs.pfnUpdateClientData && clgame.dllFuncs.pfnVidInit && clgame.dllFuncs.pfnInitialize )
			COM_PushLibraryError( "missing essential exports; outdated DLL!!!" );
		else
			COM_PushLibraryError( "missing essential exports" );

		COM_FreeLibrary( clgame.hInstance );
		clgame.hInstance = NULL;
		return false;
	}

	// it may be loaded through 'GetClientAPI' so we don't need to clear them
	if( !valid_single_export )
		ClearExports( cdll_new_exports, ARRAYSIZE( cdll_new_exports ));

	for( int i = 0; i < ARRAYSIZE( cdll_new_exports ); i++ )
	{
		if( *(cdll_new_exports[i].func) != NULL )
			continue; // already gott through 'F' or 'GetClientAPI'

		// functions are cleared before all the extensions are evaluated
		// NOTE: new exports can be missed without stop the engine
		if(( *(cdll_new_exports[i].func) = (void *)COM_GetProcAddress( clgame.hInstance, cdll_new_exports[i].name )) == NULL )
			Con_Reportf( S_WARN "%s: failed to get address of %s proc\n", __func__, cdll_new_exports[i].name );
	}

	if( !clgame.dllFuncs.pfnInitialize( &gEngfuncs, CLDLL_INTERFACE_VERSION ))
	{
		COM_PushLibraryError( "can't init client API" );
		COM_FreeLibrary( clgame.hInstance );
		Con_Reportf( "%s: can't init client API\n", __func__ );
		clgame.hInstance = NULL;
		return false;
	}

	// let the support library know about the client library
	VGui_Startup( clgame.hInstance, refState.width, refState.height );

	Cvar_FullSet( "host_clientloaded", "1", FCVAR_READ_ONLY );

	clgame.maxRemapInfos = 0; // will be alloc on first call CL_InitEdicts();
	clgame.maxEntities = 2; // world + localclient (have valid entities not in game)

	CL_InitCDAudio( "media/cdaudio.txt" );
	CL_InitTitles( "titles.txt" );
	CL_InitParticles( );
	CL_InitViewBeams( );
	CL_InitTempEnts( );

	if( !R_InitRenderAPI( ))	// Xash3D extension
		Con_Reportf( S_WARN "%s: couldn't get render API\n", __func__ );

	if( !Mobile_Init( )) // Xash3D FWGS extension: mobile interface
		Con_Reportf( S_WARN "%s: couldn't get mobility API\n", __func__ );

	CL_InitEdicts( cl.maxclients );		// initailize local player and world
	CL_InitClientMove();	// initialize pm_shared

	// initialize game
	clgame.dllFuncs.pfnInit();

	CL_InitStudioAPI();
	S_InitSoundAPI();

	return true;
}
