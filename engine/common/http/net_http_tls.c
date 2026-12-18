/*
net_http_tls.c - TLS backend for the built-in HTTP client (mbedTLS)
Copyright (C) 2026 Xash3D FWGS contributors

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.
*/

#include "common.h"
#include "net_ws_private.h"
#include "net_http_tls.h"

#if XASH_MBEDTLS

#include <psa/crypto.h>
#include <mbedtls/ssl.h>
#include <mbedtls/x509_crt.h>
#include <mbedtls/debug.h>
#include <mbedtls/error.h>

#if !XASH_WIN32
#include <pthread.h>
#endif

extern poolhandle_t http_mempool;

static CVAR_DEFINE_AUTO( http_tls_cafile, "cacert.pem", FCVAR_PRIVILEGED, "path to CA bundle (PEM) used to verify HTTPS servers" );
static CVAR_DEFINE_AUTO( http_tls_insecure, "0", FCVAR_PRIVILEGED, "skip HTTPS certificate verification (debug only)" );
static CVAR_DEFINE_AUTO( http_tls_verbose, "0", FCVAR_PRIVILEGED, "mbedTLS debug verbosity (0=off, 1=error, 2=state, 3=info, 4=trace)" );

// FIXME: implement certificate pinning
typedef int (*pin_verify_fn_t)( void *cert, int depth, uint32_t *flags );

enum
{
	TLS_INIT_NONE = 0,
	TLS_INIT_RUNNING,
	TLS_INIT_READY, // crypto ready on worker thread, CA not loaded yet (must finish on main thread)
	TLS_INIT_DONE,
	TLS_INIT_FAILED,
};

static struct
{
	qboolean inited;
	qboolean crypto_inited;
	qboolean crypto_failed;
	qboolean has_ca;
	mbedtls_x509_crt cacert;
	pin_verify_fn_t pin_verify; // reserved
#if !XASH_WIN32
	pthread_mutex_t init_mutex;
	qboolean mutex_created;
	int init_state; // TLS_INIT_*
	int crypto_status;
	double init_took;
	qboolean error_reported;
	qboolean shutting_down;
#endif
} g_tls;

struct tlsctx_s
{
	mbedtls_ssl_context ssl;
	mbedtls_ssl_config conf;
	int socket; // not owned; caller closes
};

static const uint16_t sven_fastdl_groups[] = {
	MBEDTLS_SSL_IANA_TLS_GROUP_SECP521R1,
	MBEDTLS_SSL_IANA_TLS_GROUP_SECP384R1,
	MBEDTLS_SSL_IANA_TLS_GROUP_SECP256R1,
	0
};

static const int sven_fastdl_ciphers[] = {
	0x1302, 0x1303, 0x1301,
	0xC02B, 0xC02F, 0xC02C, 0xC030,
	0xC0AE, 0xC0AC, 0xC023, 0xC027, 0xC009, 0xC013,
	0xC0AF, 0xC0AD, 0xC024, 0xC028, 0xC00A, 0xC014,
	0x009C, 0xC0A0, 0xC09C, 0x003C, 0x002F,
	0x009D, 0xC0A1, 0xC09D, 0x003D, 0x0035,
	0x0041, 0x0084, 0x00FF,
	0
};

static const uint16_t sven_fastdl_sig_algs[] = {
	0x0403, 0x0503, 0x0603, 0x0807, 0x0808, 0x0809, 0x080A, 0x080B,
	0x0804, 0x0805, 0x0806, 0x0401, 0x0501, 0x0601, 0x0303, 0x0203,
	0x0301, 0x0201, 0x0302, 0x0202, 0x0402, 0x0502, 0x0602,
	0
};

static const char *const sven_fastdl_alpn[] = { "http/1.1", NULL };

static void HTTP_TlsLogDebug( void *ctx, int level, const char *file, int line, const char *str )
{
	Con_Printf( "TLS[%d] %s:%d %s", level, COM_FileWithoutPath( file ), line, str );
}

static void HTTP_TlsLogErr( const char *what, int ret )
{
	char msg[128];
	mbedtls_strerror( ret, msg, sizeof( msg ));
	Con_Printf( S_ERROR "TLS %s failed: %s (-0x%04x)\n", what, msg, (unsigned int)-ret );
}

static int HTTP_TlsBioSend( void *ctx, const unsigned char *buf, size_t len )
{
	int fd = *(int *)ctx;
	int n = send( fd, buf, len, 0 );

	if( n >= 0 )
		return n;

	int err = WSAGetLastError();
	if( err == WSAEWOULDBLOCK || err == WSAEINPROGRESS )
		return MBEDTLS_ERR_SSL_WANT_WRITE;

	return MBEDTLS_ERR_SSL_INTERNAL_ERROR;
}

static int HTTP_TlsBioRecv( void *ctx, unsigned char *buf, size_t len )
{
	int fd = *(int *)ctx;
	int n = recv( fd, buf, len, 0 );

	if( n > 0 )
		return n;

	if( n == 0 )
		return MBEDTLS_ERR_SSL_PEER_CLOSE_NOTIFY;

	int err = WSAGetLastError();
	if( err == WSAEWOULDBLOCK || err == WSAEINPROGRESS )
		return MBEDTLS_ERR_SSL_WANT_READ;

	return MBEDTLS_ERR_SSL_INTERNAL_ERROR;
}

static qboolean HTTP_TlsLoadCA( void )
{
	const char *path = http_tls_cafile.string;
	fs_offset_t len = 0;
	byte *data = FS_LoadFile( path, &len, false );

	if( !data || len <= 0 )
	{
		Con_Printf( S_WARN "TLS: CA bundle '%s' not found; HTTPS verification will fail\n", path );
		Mem_Free( data );
		return false;
	}

	int ret = mbedtls_x509_crt_parse( &g_tls.cacert, data, len + 1 );
	Mem_Free( data );

	if( ret < 0 )
	{
		HTTP_TlsLogErr( "x509_crt_parse", ret );
		return false;
	}

	if( ret > 0 )
		Con_Reportf( S_WARN "TLS: %d certificate(s) in '%s' failed to parse\n", ret, path );

	return true;
}

// PSA crypto init only. psa_crypto_init() can block for tens of seconds
// while gathering entropy on Unisoc-class devices, so on async platforms
// this runs on a worker thread and the caller must not log from there:
// status/timing are handed back through g_tls and reported on the main
// thread by HTTP_TlsInitPending().
static psa_status_t HTTP_TlsCryptoInit( void )
{
	if( g_tls.crypto_inited )
		return PSA_SUCCESS;

	return psa_crypto_init();
}

// CA loading/finish must stay on the main thread: it goes through the
// engine filesystem and cvar registration, neither of which is used
// from the init worker.
static void HTTP_TlsFinishInit( void )
{
	if( g_tls.inited )
		return;

	Cvar_RegisterVariable( &http_tls_cafile );
	Cvar_RegisterVariable( &http_tls_insecure );
	Cvar_RegisterVariable( &http_tls_verbose );

	mbedtls_x509_crt_init( &g_tls.cacert );
	g_tls.has_ca = HTTP_TlsLoadCA();
	g_tls.pin_verify = NULL;
	g_tls.inited = true;
}

// Synchronous crypto init + finish, used where no worker thread is
// available (Win32, thread-creation failure). Returns true on success.
static qboolean HTTP_TlsInitSync( void )
{
	double t0 = Platform_DoubleTime();
	psa_status_t pstatus = HTTP_TlsCryptoInit();

	Con_DPrintf( "TLS: lazy crypto init took %.1f seconds\n", Platform_DoubleTime() - t0 );

	if( pstatus != PSA_SUCCESS )
	{
		Con_Printf( S_ERROR "TLS psa_crypto_init failed (status %d)\n", (int)pstatus );
		g_tls.crypto_failed = true;
		return false;
	}

	g_tls.crypto_inited = true;
	HTTP_TlsFinishInit();
	return true;
}

#if !XASH_WIN32
static void *HTTP_TlsInitThread( void *unused )
{
	double t0 = Platform_DoubleTime();
	psa_status_t pstatus;
	qboolean shutting_down;

	(void)unused;
	pstatus = HTTP_TlsCryptoInit();

	pthread_mutex_lock( &g_tls.init_mutex );
	g_tls.init_took = Platform_DoubleTime() - t0;
	g_tls.crypto_status = (int)pstatus;
	if( pstatus == PSA_SUCCESS )
		g_tls.crypto_inited = true;
	shutting_down = g_tls.shutting_down;
	if( !shutting_down )
		g_tls.init_state = ( pstatus == PSA_SUCCESS ) ? TLS_INIT_READY : TLS_INIT_FAILED;
	pthread_mutex_unlock( &g_tls.init_mutex );

	if( shutting_down )
	{
		// HTTP_TlsShutdown gave up waiting for us: free the crypto
		// context here and reset so a later re-init can start clean.
		if( g_tls.crypto_inited )
			mbedtls_psa_crypto_free();

		pthread_mutex_lock( &g_tls.init_mutex );
		g_tls.crypto_inited = false;
		g_tls.shutting_down = false;
		g_tls.init_state = TLS_INIT_NONE;
		pthread_mutex_unlock( &g_tls.init_mutex );
	}

	return NULL;
}
#endif

qboolean HTTP_TlsInitPending( void )
{
#if XASH_WIN32
	// Keep the historical behavior on Windows: initialize inline.
	if( g_tls.inited || g_tls.crypto_failed )
		return false;
	if( !g_tls.crypto_inited )
		HTTP_TlsInitSync();
	return false;
#else
	int state;
	pthread_t thread;

	if( !g_tls.mutex_created )
	{
		pthread_mutex_init( &g_tls.init_mutex, NULL );
		g_tls.mutex_created = true;
	}

	pthread_mutex_lock( &g_tls.init_mutex );
	state = g_tls.init_state;
	pthread_mutex_unlock( &g_tls.init_mutex );

	if( state == TLS_INIT_DONE || g_tls.inited )
		return false;

	if( state == TLS_INIT_RUNNING )
		return true;

	if( state == TLS_INIT_READY )
	{
		double took;

		pthread_mutex_lock( &g_tls.init_mutex );
		took = g_tls.init_took;
		pthread_mutex_unlock( &g_tls.init_mutex );

		HTTP_TlsFinishInit();
		Con_DPrintf( "TLS: lazy crypto init took %.1f seconds\n", took );

		pthread_mutex_lock( &g_tls.init_mutex );
		g_tls.init_state = TLS_INIT_DONE;
		pthread_mutex_unlock( &g_tls.init_mutex );
		return false;
	}

	if( state == TLS_INIT_FAILED )
	{
		int status = 0;
		double took = 0.0;
		qboolean report = false;

		pthread_mutex_lock( &g_tls.init_mutex );
		if( !g_tls.error_reported )
		{
			g_tls.error_reported = true;
			report = true;
			status = g_tls.crypto_status;
			took = g_tls.init_took;
		}
		pthread_mutex_unlock( &g_tls.init_mutex );

		if( report )
		{
			Con_Printf( S_ERROR "TLS psa_crypto_init failed (status %d)\n", status );
			Con_DPrintf( "TLS: lazy crypto init took %.1f seconds\n", took );
		}
		return false;
	}

	// TLS_INIT_NONE: start the worker. Healthy devices finish within a
	// frame or two; entropy-starved ones keep running in the background
	// while the main thread keeps rendering and polling other sources.
	pthread_mutex_lock( &g_tls.init_mutex );
	g_tls.init_state = TLS_INIT_RUNNING;
	g_tls.error_reported = false;
	pthread_mutex_unlock( &g_tls.init_mutex );

	if( pthread_create( &thread, NULL, HTTP_TlsInitThread, NULL ) == 0 )
	{
		pthread_detach( thread );
		return true;
	}

	// No worker available: fall back to the old inline init. It already
	// logged timing/failure, so mark the error as reported.
	Con_Printf( S_WARN "TLS: failed to create crypto init thread, initializing inline\n" );
	{
		qboolean ok = HTTP_TlsInitSync();

		pthread_mutex_lock( &g_tls.init_mutex );
		g_tls.init_state = ok ? TLS_INIT_DONE : TLS_INIT_FAILED;
		g_tls.error_reported = true;
		pthread_mutex_unlock( &g_tls.init_mutex );
	}
	return false;
#endif
}

void HTTP_TlsInit( void )
{
	// Async platforms may return before init completes; callers that
	// need the result must poll HTTP_TlsInitPending().
	(void)HTTP_TlsInitPending();
}

void HTTP_TlsShutdown( void )
{
#if !XASH_WIN32
	if( g_tls.mutex_created )
	{
		int state;

		pthread_mutex_lock( &g_tls.init_mutex );
		state = g_tls.init_state;
		if( state == TLS_INIT_RUNNING )
			g_tls.shutting_down = true;
		pthread_mutex_unlock( &g_tls.init_mutex );

		if( state == TLS_INIT_RUNNING )
			return; // worker frees the crypto context when it completes
	}
#endif

	if( g_tls.inited )
		mbedtls_x509_crt_free( &g_tls.cacert );
	if( g_tls.crypto_inited )
		mbedtls_psa_crypto_free();

	g_tls.inited = false;
	g_tls.crypto_inited = false;
	g_tls.crypto_failed = false;
	g_tls.has_ca = false;

#if !XASH_WIN32
	if( g_tls.mutex_created )
	{
		pthread_mutex_lock( &g_tls.init_mutex );
		g_tls.init_state = TLS_INIT_NONE;
		g_tls.shutting_down = false;
		g_tls.error_reported = false;
		pthread_mutex_unlock( &g_tls.init_mutex );
	}
#endif
}

qboolean HTTP_TlsAvailable( void )
{
	// Capability, not init state: this TU only exists when XASH_MBEDTLS
	// is compiled in, so HTTPS is always servable here. The PSA seed
	// itself still initializes lazily on first HTTPS use (see
	// HTTP_TlsNew) so boot never blocks on entropy. Reporting inited
	// here instead would reject every https:// fastdl URL at parse time
	// (HTTP_ParseURL) and wedge signon with "no servers to download".
	return true;
}

tlsctx_t *HTTP_TlsNew( int socket, const char *hostname, qboolean sven_fastdl )
{
	if( !g_tls.inited )
	{
		// Never block the calling thread here: psa_crypto_init() can
		// stall for tens of seconds on entropy-starved devices. The
		// HTTP state machine polls HTTP_TlsInitPending() first and
		// retries next frame until the background init completes.
		if( HTTP_TlsInitPending() || !g_tls.inited )
			return NULL;
	}

	tlsctx_t *ctx = Mem_Calloc( http_mempool, sizeof( *ctx ));
	ctx->socket = socket;

	mbedtls_ssl_init( &ctx->ssl );
	mbedtls_ssl_config_init( &ctx->conf );

	int ret = mbedtls_ssl_config_defaults( &ctx->conf, MBEDTLS_SSL_IS_CLIENT, MBEDTLS_SSL_TRANSPORT_STREAM, MBEDTLS_SSL_PRESET_DEFAULT );
	if( ret != 0 )
	{
		HTTP_TlsLogErr( "ssl_config_defaults", ret );
		HTTP_TlsFree( ctx );
		return NULL;
	}

	int authmode = MBEDTLS_SSL_VERIFY_REQUIRED;
	if( http_tls_insecure.value != 0 || !g_tls.has_ca )
	{
		if( !g_tls.has_ca )
			Con_Printf( S_WARN "TLS: no CA bundle loaded, peer cert will not be verified\n" );
		else
			Con_Printf( S_WARN "TLS: http_tls_insecure is set, peer cert will not be verified\n" );

		authmode = MBEDTLS_SSL_VERIFY_NONE;
	}

	mbedtls_ssl_conf_authmode( &ctx->conf, authmode );
	mbedtls_ssl_conf_ca_chain( &ctx->conf, &g_tls.cacert, NULL );
	if( sven_fastdl )
	{
		mbedtls_ssl_conf_groups( &ctx->conf, sven_fastdl_groups );
		mbedtls_ssl_conf_ciphersuites( &ctx->conf, sven_fastdl_ciphers );
		mbedtls_ssl_conf_sig_algs( &ctx->conf, sven_fastdl_sig_algs );
		mbedtls_ssl_conf_sven_clienthello( &ctx->conf, 1 );
		mbedtls_ssl_conf_session_tickets( &ctx->conf, MBEDTLS_SSL_SESSION_TICKETS_ENABLED );
		mbedtls_ssl_conf_encrypt_then_mac( &ctx->conf, MBEDTLS_SSL_ETM_ENABLED );

		ret = mbedtls_ssl_conf_alpn_protocols( &ctx->conf, sven_fastdl_alpn );
		if( ret != 0 )
		{
			HTTP_TlsLogErr( "alpn configuration", ret );
			HTTP_TlsFree( ctx );
			return NULL;
		}
	}
	mbedtls_ssl_conf_dbg( &ctx->conf, HTTP_TlsLogDebug, NULL );
	mbedtls_debug_set_threshold( http_tls_verbose.value );

	ret = mbedtls_ssl_setup( &ctx->ssl, &ctx->conf );
	if( ret != 0 )
	{
		HTTP_TlsLogErr( "ssl_setup", ret );
		HTTP_TlsFree( ctx );
		return NULL;
	}

	ret = mbedtls_ssl_set_hostname( &ctx->ssl, ( hostname && *hostname ) ? hostname : NULL );
	if( ret != 0 )
	{
		HTTP_TlsLogErr( "ssl_set_hostname", ret );
		HTTP_TlsFree( ctx );
		return NULL;
	}

	mbedtls_ssl_set_bio( &ctx->ssl, &ctx->socket, HTTP_TlsBioSend, HTTP_TlsBioRecv, NULL );

	return ctx;
}

void HTTP_TlsFree( tlsctx_t *ctx )
{
	if( !ctx )
		return;

	mbedtls_ssl_free( &ctx->ssl );
	mbedtls_ssl_config_free( &ctx->conf );
	Mem_Free( ctx );
}

int HTTP_TlsHandshake( tlsctx_t *ctx )
{
	int ret = mbedtls_ssl_handshake( &ctx->ssl );

	if( ret == 0 )
		return HTTP_TLS_OK;

	if( ret == MBEDTLS_ERR_SSL_WANT_READ || ret == MBEDTLS_ERR_SSL_WANT_WRITE ||
		ret == MBEDTLS_ERR_SSL_RECEIVED_NEW_SESSION_TICKET )
		return HTTP_TLS_WANT;

	HTTP_TlsLogErr( "handshake", ret );
	return HTTP_TLS_ERROR;
}

int HTTP_TlsSend( tlsctx_t *ctx, const void *buf, int len )
{
	int ret = mbedtls_ssl_write( &ctx->ssl, (const unsigned char *)buf, (size_t)len );

	if( ret >= 0 )
		return ret;

	if( ret == MBEDTLS_ERR_SSL_WANT_READ || ret == MBEDTLS_ERR_SSL_WANT_WRITE ||
		ret == MBEDTLS_ERR_SSL_RECEIVED_NEW_SESSION_TICKET )
		return HTTP_TLS_WANT;

	HTTP_TlsLogErr( "send", ret );
	return HTTP_TLS_ERROR;
}

int HTTP_TlsRecv( tlsctx_t *ctx, void *buf, int len )
{
	int ret = mbedtls_ssl_read( &ctx->ssl, (unsigned char *)buf, (size_t)len );

	if( ret > 0 )
		return ret;

	if( ret == MBEDTLS_ERR_SSL_PEER_CLOSE_NOTIFY )
		return 0;

	if( ret == MBEDTLS_ERR_SSL_WANT_READ || ret == MBEDTLS_ERR_SSL_WANT_WRITE ||
		ret == MBEDTLS_ERR_SSL_RECEIVED_NEW_SESSION_TICKET )
		return HTTP_TLS_WANT;

	HTTP_TlsLogErr( "recv", ret );
	return HTTP_TLS_ERROR;
}

#endif // XASH_MBEDTLS
