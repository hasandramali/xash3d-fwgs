#ifndef SVEN_BADGES_H
#define SVEN_BADGES_H

#define SVEN_BADGE_API_NAME "SvenBadgeDecoder001"
#define SVEN_BADGE_MAX_MESSAGE 2048
#define SVEN_BADGE_MAX_TEXT 512
#define SVEN_BADGE_MAX_CONTEXT 512

typedef struct sven_badge_record_s
{
	int player;
	int role;
} sven_badge_record_t;

typedef struct sven_badge_api_s
{
	unsigned int size;
	int version;
	int (*decode)( const char *context, const void *message, int length, sven_badge_record_t *record );
} sven_badge_api_t;

const sven_badge_api_t *SvenBadge_GetAPI( void );

#endif
