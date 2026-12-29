#include "common.h"
#include "client.h"
#include "platform/unicode.h"
#include "sven_text_api.h"
#include <stdlib.h>

#define UNICODE_CACHE_ENTRIES 256
#define UNICODE_CACHE_BUDGET ( 4 * 1024 * 1024 )
#define UNICODE_OUTLINE_ALPHA 194

static CVAR_DEFINE_AUTO( con_unicode, "1", FCVAR_ARCHIVE, "use mobile system fonts for Unicode console and chat text" );
static CVAR_DEFINE_AUTO( con_devicefont, "0", FCVAR_ARCHIVE, "use mobile system fonts for ASCII text as well" );
static int deviceFontOverride = -1;

qboolean CL_UseDeviceFont( void )
{
	return deviceFontOverride >= 0 ? deviceFontOverride != 0 : con_devicefont.value != 0;
}

typedef struct unicode_run_s
{
	char text[UNICODE_TEXT_MAX_BYTES + 1];
	int pixelHeight;
	qboolean additive;
	qboolean hudBrightness;
	platform_text_t image;
	int texture;
	int paddingX, paddingY;
	float textureU, textureV;
	float outlineV;
	size_t cost;
	double used;
} unicode_run_t;

static unicode_run_t unicodeRuns[UNICODE_CACHE_ENTRIES];
static size_t unicodeBytes;

void CL_UnicodeInit( void )
{
	Cvar_RegisterVariable( &con_unicode );
	Cvar_RegisterVariable( &con_devicefont );
	const char *setting = getenv( "XASH3D_DEVICE_FONT" );
	deviceFontOverride = setting ? !Q_strcmp( setting, "1" ) : -1;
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
	return extended || CL_UseDeviceFont();
}

static void CL_OutlineUnicodeImage( platform_text_t *image, int *paddingX, int *paddingY )
{
	*paddingX = image->width + 2 <= UNICODE_TEXT_MAX_WIDTH ? 1 : 0;
	*paddingY = 1;
	int width = image->width + *paddingX * 2;
	int height = image->height + *paddingY * 2;
	byte *outlined = Mem_Calloc( host.mempool, (size_t)width * height * 4 );
	for( int row = 0; row < image->height; ++row )
	{
		for( int column = 0; column < image->width; ++column )
		{
			unsigned int alpha = image->pixels[((size_t)row * image->width + column ) * 4 + 3];
			if( !alpha ) continue;
			alpha = ( alpha * UNICODE_OUTLINE_ALPHA + 127 ) / 255;
			for( int offsetY = -1; offsetY <= 1; ++offsetY )
			{
				for( int offsetX = -1; offsetX <= 1; ++offsetX )
				{
					int targetX = column + *paddingX + offsetX;
					if( targetX < 0 || targetX >= width ) continue;
					size_t target = ((size_t)( row + *paddingY + offsetY ) * width + targetX ) * 4 + 3;
					outlined[target] = Q_max( outlined[target], alpha );
				}
			}
		}
	}
	for( int row = 0; row < image->height; ++row )
	{
		for( int column = 0; column < image->width; ++column )
		{
			unsigned int foreground = image->pixels[((size_t)row * image->width + column ) * 4 + 3];
			if( !foreground ) continue;
			byte *pixel = outlined + ((size_t)( row + *paddingY ) * width + column + *paddingX ) * 4;
			pixel[0] = pixel[1] = pixel[2] = 255;
			pixel[3] = foreground;
		}
	}
	Mem_Free( image->pixels );
	image->pixels = outlined;
	image->width = width;
	image->height = height;
}

static unicode_run_t *CL_UnicodeRun( const char *text, int height, qboolean draw, qboolean additive, qboolean hudBrightness )
{
	unicode_run_t *run = NULL;
	for( int index = 0; index < UNICODE_CACHE_ENTRIES; ++index )
	{
		unicode_run_t *candidate = &unicodeRuns[index];
		if( candidate->pixelHeight == height && candidate->additive == additive &&
			candidate->hudBrightness == hudBrightness && !Q_strcmp( candidate->text, text ))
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
			if( !run || !candidate->pixelHeight || ( !candidate->texture && run->texture ) ||
				(( !!candidate->texture == !!run->texture ) && candidate->used < run->used )) run = candidate;
			if( !candidate->pixelHeight ) break;
		}
		CL_FreeUnicodeRun( run );
		Q_strncpy( run->text, text, sizeof( run->text ));
		run->pixelHeight = height;
		run->additive = additive;
		run->hudBrightness = hudBrightness;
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
		CL_OutlineUnicodeImage( &rendered, &run->paddingX, &run->paddingY );
		if( hudBrightness )
		{
			for( size_t index = 0; index < (size_t)rendered.width * rendered.height; ++index )
			{
				byte *pixel = rendered.pixels + index * 4;
				if( pixel[0] )
				{
					unsigned int alpha = pixel[3];
					pixel[3] = alpha + ( alpha * ( 255 - alpha ) + 510 ) / 1020;
				}
			}
		}
		int textureWidth = 1, textureHeight = 1;
		while( textureWidth < rendered.width ) textureWidth *= 2;
		while( textureHeight < rendered.height ) textureHeight *= 2;
		if( additive && textureHeight == rendered.height ) textureHeight *= 2;
		size_t cost = (size_t)textureWidth * textureHeight * 4;
		int outlineRow = 0;
		if( additive && cost <= UNICODE_CACHE_BUDGET / 2 )
		{
			outlineRow = textureHeight;
			textureHeight *= 2;
			cost *= 2;
		}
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
		image.width = textureWidth;
		image.height = textureHeight;
		image.depth = 1;
		image.type = PF_RGBA_32;
		image.flags = IMAGE_HAS_COLOR | IMAGE_HAS_ALPHA;
		image.size = cost;
		if( textureWidth == rendered.width && textureHeight == rendered.height )
			image.buffer = rendered.pixels;
		else
		{
			image.buffer = Mem_Calloc( host.mempool, cost );
			for( int row = 0; row < rendered.height; ++row )
			{
				memcpy( image.buffer + (size_t)row * textureWidth * 4,
					rendered.pixels + (size_t)row * rendered.width * 4, (size_t)rendered.width * 4 );
				if( outlineRow )
				{
					for( int column = 0; column < rendered.width; ++column )
					{
						const byte *pixel = rendered.pixels + ((size_t)row * rendered.width + column ) * 4;
						if( !pixel[0] )
							image.buffer[((size_t)( row + outlineRow ) * textureWidth + column ) * 4 + 3] = pixel[3];
					}
				}
			}
			Mem_Free( rendered.pixels );
		}
		rendered.pixels = NULL;
		char name[64];
		Q_snprintf( name, sizeof( name ), "#unicode/run%u", (unsigned)( run - unicodeRuns ));
		run->texture = ref.dllFuncs.GL_LoadTextureFromBuffer( name, &image, TF_IMAGE, false );
		Mem_Free( image.buffer );
		if( !run->texture ) return NULL;
		run->image = rendered;
		run->textureU = (float)rendered.width / textureWidth;
		run->textureV = (float)rendered.height / textureHeight;
		run->outlineV = (float)outlineRow / textureHeight;
		run->cost = cost;
		unicodeBytes += cost;
	}
	run->used = host.realtime;
	return run;
}

static void CL_UnicodeRenderMode( cl_font_t *font, int flags )
{
	if( FBitSet( flags, FONT_DRAW_NORENDERMODE )) return;
	if( FBitSet( flags, FONT_DRAW_VGUI ) || !font->rendermode )
		ref.dllFuncs.GL_SetRenderMode( kRenderTransTexture );
	else CL_SetFontRendermode( font );
}

static qboolean CL_UnicodeAdditive( cl_font_t *font, int flags )
{
	return !FBitSet( flags, FONT_DRAW_VGUI ) && font->rendermode && (int)font->rendermode->value == 0;
}

static void CL_DrawUnicodeRun( unicode_run_t *run, float xpos, float ypos, float width, float height,
	float s1, float t1, float s2, float t2 )
{
	if( run->outlineV )
	{
		rgba_t color;
		CL_GetFontColor( color );
		int intensity = Q_max( color[0], Q_max( color[1], color[2] ));
		int alpha = ( color[3] * intensity + 127 ) / 255;
		if( alpha )
		{
			ref.dllFuncs.GL_SetRenderMode( kRenderTransTexture );
			ref.dllFuncs.Color4ub( 0, 0, 0, alpha );
			ref.dllFuncs.R_DrawStretchPic( xpos, ypos, width, height, s1, t1 + run->outlineV,
				s2, t2 + run->outlineV, run->texture );
			ref.dllFuncs.GL_SetRenderMode( kRenderTransAdd );
			ref.dllFuncs.Color4ub( color[0], color[1], color[2], color[3] );
		}
	}
	ref.dllFuncs.R_DrawStretchPic( xpos, ypos, width, height, s1, t1, s2, t2, run->texture );
}

static qboolean CL_UnicodeTextClipped( cl_font_t *font, const char *text, float x, float y,
	const rgba_t color, int flags, qboolean draw, int *width, int *height, const int *clip )
{
	qboolean deviceFont = CL_UseDeviceFont();
	if( !font || !font->valid || font->charHeight <= 0 || ( !con_unicode.value && !deviceFont ) || !cls.accept_utf8 ||
		( !FBitSet( flags, FONT_DRAW_UTF8 ) && !deviceFont ) || !CL_UnicodeString( text )) return false;
	int pixelHeight = bound( 4, font->charHeight, UNICODE_TEXT_MAX_HEIGHT );
	qboolean additive = CL_UnicodeAdditive( font, flags );
	qboolean hudBrightness = deviceFont && FBitSet( flags, FONT_DRAW_HUD );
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
		if( !CL_UnicodeRun( chunk, pixelHeight, draw, additive, hudBrightness )) return false;
		cursor += length;
	}
	if( draw )
	{
		CL_UnicodeRenderMode( font, flags );
		CL_SetFontColor( font, color );
	}
	cursor = text;
	while( *cursor )
	{
		if( IsColorString( cursor ))
		{
			if( draw && !FBitSet( flags, FONT_DRAW_FORCECOL ))
			{
				rgba_t runColor;
				memcpy( runColor, g_color_table[ColorIndex( cursor[1] )], 3 );
				runColor[3] = color[3];
				CL_SetFontColor( font, runColor );
			}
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
		unicode_run_t *run = CL_UnicodeRun( chunk, pixelHeight, draw, additive, hudBrightness );
		if( !run ) return false;
		if( draw )
		{
			float drawX = x + advance - run->paddingX * scale, drawY = y - run->paddingY * scale;
			float drawWidth = run->image.width * scale, drawHeight = run->image.height * scale;
			float left = drawX, top = drawY, right = drawX + drawWidth, bottom = drawY + drawHeight;
			if( clip )
			{
				left = Q_max( left, clip[0] ); top = Q_max( top, clip[1] );
				right = Q_min( right, clip[2] ); bottom = Q_min( bottom, clip[3] );
			}
			float s1 = ( left - drawX ) / drawWidth * run->textureU, t1 = ( top - drawY ) / drawHeight * run->textureV;
			float s2 = ( right - drawX ) / drawWidth * run->textureU, t2 = ( bottom - drawY ) / drawHeight * run->textureV;
			drawX = left; drawY = top; drawWidth = right - left; drawHeight = bottom - top;
			if( FBitSet( flags, FONT_DRAW_VGUI )) VGui_AdjustUnicodeQuad( &drawX, &drawY, &drawWidth, &drawHeight );
			else if( FBitSet( flags, FONT_DRAW_HUD )) SPR_AdjustSize( &drawX, &drawY, &drawWidth, &drawHeight );
			else if( FBitSet( flags, FONT_DRAW_SAYTEXT )) SayText_AdjustSize( &drawX, &drawY, &drawWidth, &drawHeight );
			if( drawWidth > 0 && drawHeight > 0 )
				CL_DrawUnicodeRun( run, drawX, drawY, drawWidth, drawHeight, s1, t1, s2, t2 );
		}
		advance += Q_rint( run->image.advance * scale );
		maximum = Q_max( maximum, advance );
		cursor += length;
	}
	if( width ) *width = draw ? advance : maximum;
	if( height ) *height = lines * font->charHeight;
	return true;
}

qboolean CL_UnicodeCharacter( cl_font_t *font, float xpos, float ypos, int number, const rgba_t color, int flags )
{
	if( !CL_UseDeviceFont() || !font || !font->valid || font->charHeight <= 0 || number < 33 || number > 126 ) return false;
	char glyph[2] = { (char)number, 0 };
	unicode_run_t *run = CL_UnicodeRun( glyph, bound( 4, font->charHeight, UNICODE_TEXT_MAX_HEIGHT ), true,
		CL_UnicodeAdditive( font, flags ), !!FBitSet( flags, FONT_DRAW_HUD ));
	if( !run ) return false;
	float width = font->charWidths[number], height = font->charHeight;
	float paddingWidth = run->paddingX * width / ( run->image.width - 2 * run->paddingX );
	float paddingHeight = run->paddingY * height / ( run->image.height - 2 * run->paddingY );
	xpos -= paddingWidth; ypos -= paddingHeight;
	width += 2 * paddingWidth; height += 2 * paddingHeight;
	if( FBitSet( flags, FONT_DRAW_HUD )) SPR_AdjustSize( &xpos, &ypos, &width, &height );
	else if( FBitSet( flags, FONT_DRAW_SAYTEXT )) SayText_AdjustSize( &xpos, &ypos, &width, &height );
	if( !FBitSet( flags, FONT_DRAW_NOCOLOR )) CL_SetFontColor( font, color );
	CL_UnicodeRenderMode( font, flags );
	CL_DrawUnicodeRun( run, xpos, ypos, width, height, 0, 0, run->textureU, run->textureV );
	return true;
}

qboolean CL_UnicodeText( cl_font_t *font, const char *text, float x, float y,
	const rgba_t color, int flags, qboolean draw, int *width, int *height )
{
	return CL_UnicodeTextClipped( font, text, x, y, color, flags, draw, width, height, NULL );
}

static int CL_NativeText( const char *text, int xpos, int ypos, int height, const unsigned char *color,
	const int *clip, int mode, int *width, int *tall )
{
	if( height < 4 || height > 128 || mode < SVEN_TEXT_MEASURE || mode > SVEN_TEXT_VGUI ) return false;
	if( !text ) return false;
	char line[UNICODE_TEXT_MAX_BYTES + 1];
	const char *newline = Q_strchr( text, '\n' );
	if( newline )
	{
		if( mode == SVEN_TEXT_VGUI || newline - text > UNICODE_TEXT_MAX_BYTES ) return false;
		memcpy( line, text, newline - text );
		line[newline - text] = 0;
		text = line;
	}
	cl_font_t font = { 0 };
	font.valid = true;
	font.charHeight = height;
	font.charWidths['0'] = height / 2;
	int flags = FONT_DRAW_UTF8 | FONT_DRAW_NOLF;
	if( mode == SVEN_TEXT_HUD )
	{
		flags |= FONT_DRAW_HUD;
		font.rendermode = &hud_fontrender;
	}
	if( mode == SVEN_TEXT_VGUI ) flags |= FONT_DRAW_VGUI;
	const byte white[4] = { 255, 255, 255, 255 };
	return CL_UnicodeTextClipped( &font, text, xpos, ypos, color ? color : white, flags,
		mode != SVEN_TEXT_MEASURE, width, tall, clip );
}

void *CL_GetUnicodeAPI( void )
{
	static const sven_text_api_t api = { sizeof( api ), 1, CL_NativeText };
	return (void *)&api;
}
