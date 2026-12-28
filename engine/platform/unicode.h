#ifndef PLATFORM_UNICODE_H
#define PLATFORM_UNICODE_H

#define UNICODE_TEXT_MAX_BYTES 1024
#define UNICODE_TEXT_MAX_WIDTH 4096
#define UNICODE_TEXT_MAX_HEIGHT 128

typedef struct platform_text_s
{
	int width, height, advance;
	byte *pixels;
} platform_text_t;

#if XASH_ANDROID || XASH_IOS
qboolean Platform_RenderUTF8Text( const char *text, int height, qboolean rasterize, platform_text_t *output );
#else
static inline qboolean Platform_RenderUTF8Text( const char *text, int height, qboolean rasterize, platform_text_t *output )
{
	return false;
}
#endif

#endif
