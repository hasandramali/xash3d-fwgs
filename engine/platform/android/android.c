/*
android_nosdl.c - android backend
Copyright (C) 2016-2019 mittorn

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.
*/
#include "platform/platform.h"
#include "input.h"
#include "client.h"
#include "sound.h"
#include "errno.h"
#include <pthread.h>
#include <sys/prctl.h>

#include <android/log.h>
#include <jni.h>
#include "platform/unicode.h"
#if XASH_SDL
#include <SDL.h>
#endif // XASH_SDL

struct jnimethods_s
{
	JNIEnv *env;
	jobject activity;
	jclass actcls;
	jmethodID loadAndroidID;
	jmethodID getAndroidID;
	jmethodID saveAndroidID;
	jmethodID getWindowInsets;
	jmethodID renderUnicodeText;
} jni;

void Android_Init( void )
{
	memset( &jni, 0, sizeof( jni ));

#if XASH_SDL
	jni.env = (JNIEnv *)SDL_AndroidGetJNIEnv();
	jni.activity = (jobject)SDL_AndroidGetActivity();
	jni.actcls = (*jni.env)->GetObjectClass( jni.env, jni.activity );
	jni.loadAndroidID = (*jni.env)->GetMethodID( jni.env, jni.actcls, "loadAndroidID", "()Ljava/lang/String;" );
	jni.getAndroidID = (*jni.env)->GetMethodID( jni.env, jni.actcls, "getAndroidID", "()Ljava/lang/String;" );
	jni.saveAndroidID = (*jni.env)->GetMethodID( jni.env, jni.actcls, "saveAndroidID", "(Ljava/lang/String;)V" );
	jni.getWindowInsets = (*jni.env)->GetMethodID( jni.env, jni.actcls, "getWindowInsets", "()[F" );
	// Fork launchers may lack newer methods (e.g. getWindowInsets). A failed
	// lookup leaves a NoSuchMethodError pending which would abort the *next*
	// JNI call (SIGABRT in ART), so it must be cleared here.
	if( (*jni.env)->ExceptionCheck( jni.env ))
		(*jni.env)->ExceptionClear( jni.env );
	jni.renderUnicodeText = (*jni.env)->GetMethodID( jni.env, jni.actcls, "renderUnicodeText", "([BIZ)[I" );
	if( (*jni.env)->ExceptionCheck( jni.env ))
		(*jni.env)->ExceptionClear( jni.env );
#endif // !XASH_SDL
}

qboolean Platform_RenderUTF8Text( const char *text, int height, qboolean rasterize, platform_text_t *output )
{
	if( !jni.env || !jni.activity || !jni.renderUnicodeText || !text || !output ) return false;
	size_t length = Q_strlen( text );
	if( !length || length > UNICODE_TEXT_MAX_BYTES || height < 4 || height > UNICODE_TEXT_MAX_HEIGHT ) return false;
	JNIEnv *env = jni.env;
	jbyteArray input = (*env)->NewByteArray( env, length );
	jintArray result = NULL;
	qboolean success = false;
	if( !input || (*env)->ExceptionCheck( env )) goto done;
	(*env)->SetByteArrayRegion( env, input, 0, length, (const jbyte *)text );
	if( (*env)->ExceptionCheck( env )) goto done;
	result = (jintArray)(*env)->CallObjectMethod( env, jni.activity, jni.renderUnicodeText, input, height, rasterize );
	if( !result || (*env)->ExceptionCheck( env ) || (*env)->GetArrayLength( env, result ) < 3 ) goto done;
	jint metrics[3];
	(*env)->GetIntArrayRegion( env, result, 0, 3, metrics );
	if( (*env)->ExceptionCheck( env ) || metrics[0] < 1 || metrics[0] > 65536 ||
		metrics[1] < 1 || metrics[1] > UNICODE_TEXT_MAX_HEIGHT || metrics[2] < 0 || metrics[2] > 65536 ) goto done;
	if( rasterize )
	{
		if( metrics[0] > UNICODE_TEXT_MAX_WIDTH || (*env)->GetArrayLength( env, result ) != 3 + metrics[0] * metrics[1] ) goto done;
		size_t pixels = (size_t)metrics[0] * metrics[1];
		output->pixels = Mem_Malloc( host.mempool, pixels * 4 );
		(*env)->GetIntArrayRegion( env, result, 3, pixels, (jint *)output->pixels );
		if( (*env)->ExceptionCheck( env )) { Mem_Free( output->pixels ); output->pixels = NULL; goto done; }
		for( size_t index = 0; index < pixels; ++index )
		{
			uint32_t argb;
			memcpy( &argb, output->pixels + index * 4, sizeof( argb ));
			output->pixels[index * 4] = output->pixels[index * 4 + 1] = output->pixels[index * 4 + 2] = 255;
			output->pixels[index * 4 + 3] = argb >> 24;
		}
	}
	output->width = metrics[0]; output->height = metrics[1]; output->advance = metrics[2];
	success = true;
done:
	if( (*env)->ExceptionCheck( env )) (*env)->ExceptionClear( env );
	if( result ) (*env)->DeleteLocalRef( env, result );
	if( input ) (*env)->DeleteLocalRef( env, input );
	return success;
}

qboolean Android_PrepareVoiceCapture( int samplerate, int frames )
{
	if( !jni.env || !jni.activity || !jni.actcls ) return false;
	jmethodID method = (*jni.env)->GetMethodID( jni.env, jni.actcls, "prepareVoiceCapture", "(II)Z" );
	if( (*jni.env)->ExceptionCheck( jni.env ))
	{
		(*jni.env)->ExceptionClear( jni.env );
		return false;
	}
	if( !method ) return false;
	jboolean result = (*jni.env)->CallBooleanMethod( jni.env, jni.activity, method, samplerate, frames );
	if( (*jni.env)->ExceptionCheck( jni.env ))
	{
		(*jni.env)->ExceptionClear( jni.env );
		return false;
	}
	return result == JNI_TRUE;
}

void Android_ReleaseVoiceCapture( void )
{
	if( !jni.env || !jni.activity || !jni.actcls ) return;
	jmethodID method = (*jni.env)->GetMethodID( jni.env, jni.actcls, "releaseVoiceCapture", "()V" );
	if( (*jni.env)->ExceptionCheck( jni.env ))
	{
		(*jni.env)->ExceptionClear( jni.env );
		return;
	}
	if( method ) (*jni.env)->CallVoidMethod( jni.env, jni.activity, method );
	if( (*jni.env)->ExceptionCheck( jni.env )) (*jni.env)->ExceptionClear( jni.env );
}

/*
========================
Android_GetNativeObject
========================
*/

void *Android_GetNativeObject( const char *name )
{
	if( !strcasecmp( name, "JNIEnv" ) )
	{
		return (void *)jni.env;
	}
	else if( !strcasecmp( name, "ActivityClass" ) )
	{
		return (void *)jni.actcls;
	}

	return NULL;
}

/*
========================
Android_GetAndroidID
========================
*/
const char *Android_GetAndroidID( void )
{
	static char id[32];

	if( !COM_StringEmpty( id ))
		return id;

	jstring resultJNIStr = (*jni.env)->CallObjectMethod( jni.env, jni.activity, jni.getAndroidID );
	const char *resultCStr = (*jni.env)->GetStringUTFChars( jni.env, resultJNIStr, NULL );
	Q_strncpy( id, resultCStr, sizeof( id ) );
	(*jni.env)->ReleaseStringUTFChars( jni.env, resultJNIStr, resultCStr );
	(*jni.env)->DeleteLocalRef( jni.env, resultJNIStr );

	return id;
}

/*
========================
Android_LoadID
========================
*/
const char *Android_LoadID( void )
{
	static char id[32];
	jstring resultJNIStr = (*jni.env)->CallObjectMethod( jni.env, jni.activity, jni.loadAndroidID );
	const char *resultCStr = (*jni.env)->GetStringUTFChars( jni.env, resultJNIStr, NULL );
	Q_strncpy( id, resultCStr, sizeof( id ) );
	(*jni.env)->ReleaseStringUTFChars( jni.env, resultJNIStr, resultCStr );
	(*jni.env)->DeleteLocalRef( jni.env, resultJNIStr );

	return id;
}

/*
========================
Android_SaveID
========================
*/
void Android_SaveID( const char *id )
{
	jstring JStr = (*jni.env)->NewStringUTF( jni.env, id );
	(*jni.env)->CallVoidMethod( jni.env, jni.activity, jni.saveAndroidID, JStr );
	(*jni.env)->DeleteLocalRef( jni.env, JStr );
}

/*
========================
Android_ShellExecute
========================
*/
void Platform_ShellExecute( const char *path, const char *parms )
{
#if XASH_SDL
	SDL_OpenURL( path );
#endif // XASH_SDL
}

/*
========================
Android_GetWindowInsets
========================
*/
void Android_GetWindowInsets( float insets[4] )
{
	jfloatArray result;

	insets[0] = insets[1] = insets[2] = insets[3] = 0.0f;

	if( !jni.env || !jni.activity || !jni.getWindowInsets )
		return; // launcher without getWindowInsets(): no safe-area info

	result = (*jni.env)->CallObjectMethod( jni.env, jni.activity, jni.getWindowInsets );
	if( !result || (*jni.env)->ExceptionCheck( jni.env ))
	{
		if( (*jni.env)->ExceptionCheck( jni.env ))
			(*jni.env)->ExceptionClear( jni.env );
		return;
	}

	if( (*jni.env)->GetArrayLength( jni.env, result ) >= 4 )
		(*jni.env)->GetFloatArrayRegion( jni.env, result, 0, 4, insets );
	(*jni.env)->DeleteLocalRef( jni.env, result );
}
