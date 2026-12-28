#ifndef SVEN_TEXT_API_H
#define SVEN_TEXT_API_H

#define SVEN_TEXT_INTERFACE "SvenText001"
#define SVEN_TEXT_MEASURE 0
#define SVEN_TEXT_HUD 1
#define SVEN_TEXT_VGUI 2

typedef struct sven_text_api_s
{
	unsigned int size;
	unsigned int version;
	int (*text)( const char *text, int xpos, int ypos, int height, const unsigned char *color,
		const int *clip, int mode, int *width, int *tall );
} sven_text_api_t;

#endif
