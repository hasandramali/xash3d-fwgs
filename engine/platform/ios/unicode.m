#import <CoreText/CoreText.h>
#import <UIKit/UIKit.h>
#include "platform/platform.h"
#include "platform/unicode.h"

qboolean Platform_RenderUTF8Text( const char *text, int height, qboolean rasterize, platform_text_t *output )
{
	if( !text || !output || !*text || strlen( text ) > UNICODE_TEXT_MAX_BYTES ||
		height < 4 || height > UNICODE_TEXT_MAX_HEIGHT ) return false;
	@autoreleasepool
	{
		NSString *string = [[[NSString alloc] initWithUTF8String:text] autorelease];
		if( !string ) return false;
		UIFont *font = [UIFont systemFontOfSize:height * 0.75];
		font = [font fontWithSize:font.pointSize * height / MAX( 1.0, font.lineHeight )];
		NSDictionary *attributes = @{
			NSFontAttributeName:font, NSForegroundColorAttributeName:[UIColor whiteColor]
		};
		NSAttributedString *attributed = [[[NSAttributedString alloc] initWithString:string attributes:attributes] autorelease];
		CTLineRef line = CTLineCreateWithAttributedString( (__bridge CFAttributedStringRef)attributed );
		if( !line ) return false;
		CGFloat ascent = 0, descent = 0;
		double width = CTLineGetTypographicBounds( line, &ascent, &descent, NULL );
		if( !isfinite( width ) || width < 0 || width > 65532 ) { CFRelease( line ); return false; }
		output->advance = (int)ceil( width );
		output->width = MAX( 1, output->advance + 2 );
		output->height = height;
		if( !rasterize ) { CFRelease( line ); return true; }
		if( output->width > UNICODE_TEXT_MAX_WIDTH ) { CFRelease( line ); return false; }
		size_t bytes = (size_t)output->width * height * 4;
		output->pixels = Mem_Calloc( host.mempool, bytes );
		CGColorSpaceRef colors = CGColorSpaceCreateDeviceRGB();
		CGContextRef context = colors ? CGBitmapContextCreate( output->pixels, output->width,
			height, 8, output->width * 4, colors, kCGBitmapByteOrder32Big | (CGBitmapInfo)kCGImageAlphaPremultipliedLast ) : NULL;
		if( colors ) CGColorSpaceRelease( colors );
		if( !context ) { Mem_Free( output->pixels ); output->pixels = NULL; CFRelease( line ); return false; }
		CGContextSetTextMatrix( context, CGAffineTransformIdentity );
		CGContextSetTextPosition( context, 0, descent + MAX( 0, ( height - ascent - descent ) / 2 ));
		CTLineDraw( line, context );
		CGContextRelease( context );
		CFRelease( line );
		for( int row = 0; row < height / 2; ++row )
		{
			byte *top = output->pixels + (size_t)row * output->width * 4;
			byte *bottom = output->pixels + (size_t)( height - row - 1 ) * output->width * 4;
			for( int column = 0; column < output->width * 4; ++column )
			{
				byte saved = top[column];
				top[column] = bottom[column];
				bottom[column] = saved;
			}
		}
		for( size_t index = 0; index < bytes; index += 4 )
			output->pixels[index] = output->pixels[index + 1] = output->pixels[index + 2] = 255;
		return true;
	}
}
