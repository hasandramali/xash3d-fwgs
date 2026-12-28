#include "common.h"
#include "client.h"
#include "platform/unicode.h"

#define UNICODE_CACHE_ENTRIES 64
#define UNICODE_CACHE_BUDGET ( 4 * 1024 * 1024 )

static CVAR_DEFINE_AUTO( con_unicode, "1", FCVAR_ARCHIVE, "use mobile system fonts for Unicode console and chat text" );

typedef struct unicode_run_s
{
	char text[UNICODE_TEXT_MAX_BYTES + 1];
	int pixelHeight;
	platform_text_t image;
	int texture;
	size_t cost;
	double used;
} unicode_run_t;

static unicode_run_t unicodeRuns[UNICODE_CACHE_ENTRIES];
static size_t unicodeBytes;

void CL_UnicodeInit( void )
{
	Cvar_RegisterVariable( &con_unicode );
}

static void CL_FreeUnicodeRun( unicode_run_t *run )
{
	if( run->texture ) ref.dllFuncs.GL_FreeTexture( run->texture );
	unicodeBytes -= run->cost;
	memset( run, 0, sizeof( *run ));
}

void CL_UnicodeClear( void )
{
	for( int index = 0; index < UNICODE_CACHE_ENTRIES; ++index )
		CL_FreeUnicodeRun( &unicodeRuns[index] );
}

static qboolean CL_UnicodeString( const char *text )
{
	qboolean extended = false;
	const byte *cursor = (const byte *)text;
	if( !text || Q_strlen( text ) > UNICODE_TEXT_MAX_BYTES ) return false;
	while( *cursor )
	{
		uint32_t codepoint;
		int following;
		if( *cursor < 0x80 ) { ++cursor; continue; }
		extended = true;
		if( *cursor >= 0xc2 && *cursor <= 0xdf ) { following = 1; codepoint = *cursor & 31; }
		else if( *cursor >= 0xe0 && *cursor <= 0xef ) { following = 2; codepoint = *cursor & 15; }
		else if( *cursor >= 0xf0 && *cursor <= 0xf4 ) { following = 3; codepoint = *cursor & 7; }
		else return false;
		++cursor;
		for( int index = 0; index < following; ++index )
		{
			if( *cursor < 0x80 || *cursor > 0xbf ) return false;
			codepoint = ( codepoint << 6 ) | ( *cursor++ & 63 );
		}
		if(( following == 2 && codepoint < 0x800 ) || ( following == 3 && codepoint < 0x10000 ) ||
			codepoint > 0x10ffff || ( codepoint >= 0xd800 && codepoint <= 0xdfff )) return false;
	}
	return extended;
}

static unicode_run_t *CL_UnicodeRun( const char *text, int height, qboolean draw )
{
	unicode_run_t *run = NULL;
	for( int index = 0; index < UNICODE_CACHE_ENTRIES; ++index )
	{
		unicode_run_t *candidate = &unicodeRuns[index];
		if( candidate->pixelHeight == height && !Q_strcmp( candidate->text, text ))
		{
			run = candidate;
			break;
		}
	}
	if( !run )
	{
		platform_text_t measured = { 0 };
		if( !Platform_RenderUTF8Text( text, height, false, &measured )) return NULL;
		for( int index = 0; index < UNICODE_CACHE_ENTRIES; ++index )
		{
			unicode_run_t *candidate = &unicodeRuns[index];
			if( !run || !candidate->pixelHeight || candidate->used < run->used ) run = candidate;
			if( !candidate->pixelHeight ) break;
		}
		CL_FreeUnicodeRun( run );
		Q_strncpy( run->text, text, sizeof( run->text ));
		run->pixelHeight = height;
		run->image = measured;
	}
	if( draw && !run->texture )
	{
		platform_text_t rendered = { 0 };
		if( !Platform_RenderUTF8Text( text, height, true, &rendered )) return NULL;
		if( !rendered.pixels || rendered.width < 1 || rendered.width > UNICODE_TEXT_MAX_WIDTH ||
			rendered.height < 1 || rendered.height > UNICODE_TEXT_MAX_HEIGHT )
		{
			if( rendered.pixels ) Mem_Free( rendered.pixels );
			return NULL;
		}
		int textureWidth = 1, textureHeight = 1;
		while( textureWidth < rendered.width ) textureWidth *= 2;
		while( textureHeight < rendered.height ) textureHeight *= 2;
		size_t cost = (size_t)textureWidth * textureHeight * 4;
		while( unicodeBytes + cost > UNICODE_CACHE_BUDGET )
		{
			unicode_run_t *oldest = NULL;
			for( int index = 0; index < UNICODE_CACHE_ENTRIES; ++index )
			{
				unicode_run_t *candidate = &unicodeRuns[index];
				if( candidate != run && candidate->cost && ( !oldest || candidate->used < oldest->used )) oldest = candidate;
			}
			if( !oldest ) { Mem_Free( rendered.pixels ); return NULL; }
			CL_FreeUnicodeRun( oldest );
		}
		rgbdata_t image = { 0 };
		image.width = rendered.width;
		image.height = rendered.height;
		image.depth = 1;
		image.type = PF_RGBA_32;
		image.flags = IMAGE_HAS_ALPHA;
		image.size = (size_t)rendered.width * rendered.height * 4;
		image.buffer = rendered.pixels;
		char name[64];
		Q_snprintf( name, sizeof( name ), "#unicode/run%u", (unsigned)( run - unicodeRuns ));
		run->texture = ref.dllFuncs.GL_LoadTextureFromBuffer( name, &image, TF_IMAGE, false );
		Mem_Free( rendered.pixels );
		if( !run->texture ) return NULL;
		rendered.pixels = NULL;
		run->image = rendered;
		run->cost = cost;
		unicodeBytes += cost;
	}
	run->used = host.realtime;
	return run;
}

qboolean CL_UnicodeText( cl_font_t *font, const char *text, float x, float y,
	const rgba_t color, int flags, qboolean draw, int *width, int *height )
{
	if( !font || !font->valid || font->charHeight <= 0 || !con_unicode.value || !cls.accept_utf8 ||
		!FBitSet( flags, FONT_DRAW_UTF8 ) || !CL_UnicodeString( text )) return false;
	int pixelHeight = bound( 4, font->charHeight, UNICODE_TEXT_MAX_HEIGHT );
	float scale = (float)font->charHeight / pixelHeight;
	int advance = 0, maximum = 0, lines = 1;
	const char *cursor = text;
	while( *cursor )
	{
		if( IsColorString( cursor )) { cursor += 2; continue; }
		if( *cursor == '\n' || *cursor == '\t' || (byte)*cursor < 32 ) { ++cursor; continue; }
		char chunk[UNICODE_TEXT_MAX_BYTES + 1];
		int length = 0;
		while( cursor[length] && (byte)cursor[length] >= 32 && !IsColorString( cursor + length )) ++length;
		memcpy( chunk, cursor, length ); chunk[length] = 0;
		if( !CL_UnicodeRun( chunk, pixelHeight, draw )) return false;
		cursor += length;
	}
	if( draw ) CL_SetFontColor( font, color );
	cursor = text;
	while( *cursor )
	{
		if( IsColorString( cursor ))
		{
			if( draw && !FBitSet( flags, FONT_DRAW_FORCECOL )) CL_SetFontColor( font, g_color_table[ColorIndex( cursor[1] )] );
			cursor += 2; continue;
		}
		if( *cursor == '\n' )
		{
			++cursor;
			if( !*cursor ) break;
			if( !FBitSet( flags, FONT_DRAW_NOLF )) { advance = 0; y += font->charHeight; ++lines; }
			if( draw && FBitSet( flags, FONT_DRAW_RESETCOLORONLF )) CL_SetFontColor( font, color );
			continue;
		}
		if( *cursor == '\t' ) { advance += font->charWidths['0'] * 6; ++cursor; continue; }
		if( (byte)*cursor < 32 ) { ++cursor; continue; }
		char chunk[UNICODE_TEXT_MAX_BYTES + 1];
		int length = 0;
		while( cursor[length] && (byte)cursor[length] >= 32 && !IsColorString( cursor + length )) ++length;
		memcpy( chunk, cursor, length ); chunk[length] = 0;
		unicode_run_t *run = CL_UnicodeRun( chunk, pixelHeight, draw );
		if( !run ) return false;
		if( draw )
		{
			float drawX = x + advance, drawY = y, drawWidth = run->image.width * scale, drawHeight = run->image.height * scale;
			if( FBitSet( flags, FONT_DRAW_HUD )) SPR_AdjustSize( &drawX, &drawY, &drawWidth, &drawHeight );
			else if( FBitSet( flags, FONT_DRAW_SAYTEXT )) SayText_AdjustSize( &drawX, &drawY, &drawWidth, &drawHeight );
			ref.dllFuncs.GL_SetRenderMode( kRenderTransTexture );
			ref.dllFuncs.R_DrawStretchPic( drawX, drawY, drawWidth, drawHeight, 0, 0, 1, 1, run->texture );
		}
		advance += Q_rint( run->image.advance * scale );
		maximum = Q_max( maximum, advance );
		cursor += length;
	}
	if( width ) *width = draw ? advance : maximum;
	if( height ) *height = lines * font->charHeight;
	return true;
}
