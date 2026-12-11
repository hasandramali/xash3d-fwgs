#include "sven_badges.h"
#include <stdint.h>
#include <string.h>

#ifdef XASH_MBEDTLS
#define MBEDTLS_DECLARE_PRIVATE_IDENTIFIERS
#include <mbedtls/private/gcm.h>
#include <mbedtls/private/sha256.h>

static int SvenBadge_ReadLong( const unsigned char **cursor, const unsigned char *end, uint32_t *value )
{
	const unsigned char *bytes = *cursor;
	if( end - bytes < 4 )
		return 0;
	*value = (uint32_t)bytes[0] | (uint32_t)bytes[1] << 8 |
		(uint32_t)bytes[2] << 16 | (uint32_t)bytes[3] << 24;
	*cursor += 4;
	return 1;
}

static int SvenBadge_Equal( const unsigned char *first, const unsigned char *second, size_t length )
{
	unsigned int difference = 0;
	for( size_t index = 0; index < length; ++index )
		difference |= first[index] ^ second[index];
	return difference == 0;
}

static void SvenBadge_Wipe( void *memory, size_t length )
{
	volatile unsigned char *bytes = memory;
	while( length-- )
		*bytes++ = 0;
}

static void SvenBadge_Space( const char **cursor )
{
	while( **cursor == ' ' || **cursor == '\t' || **cursor == '\r' || **cursor == '\n' )
		++*cursor;
}

static int SvenBadge_Integer( const char **cursor, int minimum, int maximum, int *result )
{
	int negative = 0, value = 0, digits = 0;
	SvenBadge_Space( cursor );
	if( **cursor == '-' || **cursor == '+' )
		negative = *(*cursor)++ == '-';
	while( **cursor >= '0' && **cursor <= '9' )
	{
		if( ++digits > 3 )
			return 0;
		value = value * 10 + *(*cursor)++ - '0';
	}
	if( !digits )
		return 0;
	if( negative )
		value = -value;
	if( value < minimum || value > maximum )
		return 0;
	*result = value;
	return 1;
}

static int SvenBadge_Field( const char **cursor, int quoted, size_t maximum )
{
	size_t length = 0;
	SvenBadge_Space( cursor );
	if( quoted && *(*cursor)++ != '"' )
		return 0;
	while( **cursor && (quoted ? **cursor != '"' :
		**cursor != ' ' && **cursor != '\t' && **cursor != '\r' && **cursor != '\n') )
	{
		if( ++length > maximum || (unsigned char)**cursor < 32 )
			return 0;
		++*cursor;
	}
	if( !length || (quoted && *(*cursor)++ != '"') )
		return 0;
	return 1;
}

static int SvenBadge_ParseText( const char *text, sven_badge_record_t *result )
{
	sven_badge_record_t record;
	if( !SvenBadge_Integer( &text, 1, 32, &record.player ) ||
		!SvenBadge_Field( &text, 0, 128 ) || !SvenBadge_Field( &text, 1, 32 ) ||
		!SvenBadge_Field( &text, 1, 128 ) || !SvenBadge_Integer( &text, -1, 6, &record.role ) )
		return 0;
	SvenBadge_Space( &text );
	if( *text )
		return 0;
	*result = record;
	return 1;
}

static int SvenBadge_Decode( const char *context, const void *message, int length, sven_badge_record_t *record )
{
	const unsigned char *cursor = message, *end, *ciphertext, *iv, *digest;
	uint32_t plainLength, cipherLength, ivLength, digestLength;
	size_t contextLength = 0;
	unsigned char key[32], calculated[32], plaintext[SVEN_BADGE_MAX_TEXT + 1];
	mbedtls_gcm_context cipher;
	int result = 0;
	if( !context || !message || !record || length < 4 || length > SVEN_BADGE_MAX_MESSAGE )
		return 0;
	while( contextLength < SVEN_BADGE_MAX_CONTEXT && context[contextLength] )
		++contextLength;
	if( !contextLength || contextLength == SVEN_BADGE_MAX_CONTEXT )
		return 0;
	end = cursor + length;
	if( !SvenBadge_ReadLong( &cursor, end, &plainLength ) ||
		plainLength == 0 || plainLength > SVEN_BADGE_MAX_TEXT ||
		!SvenBadge_ReadLong( &cursor, end, &ivLength ) || ivLength != 32 || end - cursor < 32 )
		return 0;
	iv = cursor;
	cursor += 32;
	if( !SvenBadge_ReadLong( &cursor, end, &cipherLength ) ||
		cipherLength != plainLength + 12 || cipherLength > (size_t)(end - cursor) )
		return 0;
	ciphertext = cursor;
	cursor += cipherLength;
	if( !SvenBadge_ReadLong( &cursor, end, &digestLength ) || digestLength != 32 || end - cursor != 32 )
		return 0;
	digest = cursor;
	if( mbedtls_sha256( ciphertext, cipherLength, calculated, 0 ) != 0 ||
		!SvenBadge_Equal( digest, calculated, sizeof( calculated ) ) ||
		mbedtls_sha256( (const unsigned char *)context, contextLength, key, 0 ) != 0 )
		return 0;
	mbedtls_gcm_init( &cipher );
	if( mbedtls_gcm_setkey( &cipher, MBEDTLS_CIPHER_ID_AES, key, 256 ) == 0 &&
		mbedtls_gcm_auth_decrypt( &cipher, plainLength, iv, 32, NULL, 0,
		ciphertext + plainLength, 12, ciphertext, plaintext ) == 0 )
	{
		const unsigned char *terminator;
		plaintext[plainLength] = 0;
		terminator = memchr( plaintext, 0, plainLength );
		if( !terminator || terminator == plaintext + plainLength - 1 )
			result = SvenBadge_ParseText( (const char *)plaintext, record );
	}
	mbedtls_gcm_free( &cipher );
	SvenBadge_Wipe( key, sizeof( key ) );
	SvenBadge_Wipe( plaintext, sizeof( plaintext ) );
	return result;
}
#endif

const sven_badge_api_t *SvenBadge_GetAPI( void )
{
#ifdef XASH_MBEDTLS
	static const sven_badge_api_t api = { sizeof( sven_badge_api_t ), 1, SvenBadge_Decode };
	return &api;
#else
	return NULL;
#endif
}
