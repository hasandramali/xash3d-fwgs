#include "sven_badges.h"
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <openssl/evp.h>
#include <openssl/sha.h>

static unsigned char message[SVEN_BADGE_MAX_MESSAGE];
static const char context[] = "1\nFixture server\n123456\nstadium4\nfixture";

static void Long( size_t offset, uint32_t value )
{
	for( size_t byte = 0; byte < 4; ++byte ) message[offset + byte] = value >> (byte * 8);
}

static int Make( const char *text )
{
	unsigned char key[32], iv[32], tag[12];
	int length = (int)strlen( text ), written = 0, tail = 0;
	EVP_CIPHER_CTX *cipher = EVP_CIPHER_CTX_new();
	assert( cipher );
	SHA256( (const unsigned char *)context, strlen( context ), key );
	SHA256( (const unsigned char *)text, length, iv );
	assert( EVP_EncryptInit_ex( cipher, EVP_aes_256_gcm(), NULL, NULL, NULL ) );
	assert( EVP_CIPHER_CTX_ctrl( cipher, EVP_CTRL_GCM_SET_IVLEN, 32, NULL ) );
	assert( EVP_EncryptInit_ex( cipher, NULL, NULL, key, iv ) );
	assert( EVP_EncryptUpdate( cipher, message + 44, &written, (const unsigned char *)text, length ) );
	assert( EVP_EncryptFinal_ex( cipher, message + 44 + written, &tail ) );
	assert( written + tail == length );
	assert( EVP_CIPHER_CTX_ctrl( cipher, EVP_CTRL_GCM_GET_TAG, 12, tag ) );
	EVP_CIPHER_CTX_free( cipher );
	memcpy( message + 44 + length, tag, 12 );
	Long( 0, length ); Long( 4, 32 );
	memcpy( message + 8, iv, 32 ); Long( 40, length + 12 );
	Long( 56 + length, 32 );
	SHA256( message + 44, length + 12, message + 60 + length );
	return length + 92;
}

int main( void )
{
	const sven_badge_api_t *api = SvenBadge_GetAPI();
	assert( api && api->version == 1 && api->size == sizeof( *api ) );
	sven_badge_record_t record = { 99, 99 };
	char text[512];
	for( int player = 1; player <= 32; ++player )
	{
		for( int role = -1; role <= 6; ++role )
		{
			snprintf( text, sizeof( text ), "%d\nSTEAM_0:1:123\n\"Player name\"\n\"Description\"\n%d", player, role );
			const int length = Make( text );
			assert( api->decode( context, message, length, &record ) );
			assert( record.player == player && record.role == role );
		}
	}
	const int length = Make( "7 STEAM_0:1:123 \"Player\" \"Role\" 3" );
	for( int truncated = 0; truncated < length; ++truncated )
		assert( !api->decode( context, message, truncated, &record ) );
	assert( !api->decode( "wrong context", message, length, &record ) );
	message[44] ^= 1;
	assert( !api->decode( context, message, length, &record ) );
	SHA256( message + 44, length - 80, message + length - 32 );
	assert( !api->decode( context, message, length, &record ) );
	assert( !api->decode( NULL, message, length, &record ) );
	assert( !api->decode( context, NULL, length, &record ) );
	assert( !api->decode( context, message, length, NULL ) );
	assert( !api->decode( context, message, -1, &record ) );
	assert( !api->decode( context, message, SVEN_BADGE_MAX_MESSAGE + 1, &record ) );
	const char *invalid[] = {
		"0 token \"Name\" \"Role\" 1", "33 token \"Name\" \"Role\" 1",
		"7 token \"Name\" \"Role\" 7", "7 token \"Name\" \"Role\" -2",
		"7 token \"Name\" \"Role\" 2 trailing", "7 token \"Name\" \"Role",
		"999999999999 token \"Name\" \"Role\" 1", "7 token \"Name\" \"Role\"",
		"7 token \"Name\" \"Role\" 1000000000"
	};
	for( size_t index = 0; index < sizeof( invalid ) / sizeof( invalid[0] ); ++index )
	{
		int size = Make( invalid[index] );
		record.player = record.role = 99;
		assert( !api->decode( context, message, size, &record ) );
		assert( record.player == 99 && record.role == 99 );
	}
	int size = Make( "7 token \"Name\" \"Role\" 1" );
	Long( 0, UINT32_MAX ); assert( !api->decode( context, message, size, &record ) );
	size = Make( "7 token \"Name\" \"Role\" 1" );
	Long( 4, UINT32_MAX ); assert( !api->decode( context, message, size, &record ) );
	uint32_t random = 17;
	for( int iteration = 0; iteration < 10000; ++iteration )
	{
		int count = iteration % sizeof( message );
		for( int offset = 0; offset < count; ++offset )
		{
			random = random * 1664525u + 1013904223u;
			message[offset] = random >> 24;
		}
		assert( !api->decode( context, message, count, &record ) );
	}
	puts( "Badges: real bundled GCM/SHA256 vs OpenSSL, roles, corruption, bounds and malformed input passed." );
}
