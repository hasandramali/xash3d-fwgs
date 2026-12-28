package su.xash.svencoop.util;

import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.Typeface;
import android.text.Layout;
import android.text.StaticLayout;
import android.text.TextPaint;

import java.nio.charset.StandardCharsets;

public final class UnicodeTextRasterizer {
    private UnicodeTextRasterizer() {}

    @SuppressWarnings("deprecation")
    public static int[] render(byte[] utf8, int height, boolean rasterize) {
        if (utf8 == null || utf8.length == 0 || utf8.length > 1024 || height < 4 || height > 128) {
            return null;
        }
        String text = new String(utf8, StandardCharsets.UTF_8);
        TextPaint paint = new TextPaint(Paint.ANTI_ALIAS_FLAG | Paint.SUBPIXEL_TEXT_FLAG);
        paint.setTypeface(Typeface.SANS_SERIF);
        paint.setColor(Color.WHITE);
        paint.setTextSize(height * 0.75f);
        Paint.FontMetrics metrics = paint.getFontMetrics();
        paint.setTextSize(paint.getTextSize() * height / Math.max(1f, metrics.bottom - metrics.top));
        float desired = Layout.getDesiredWidth(text, paint);
        if (Float.isNaN(desired) || Float.isInfinite(desired) || desired < 0 || desired > 65532) {
            return null;
        }
        int advance = (int) Math.ceil(desired);
        int width = Math.max(1, advance + 2);
        if (!rasterize) {
            return new int[]{width, height, advance};
        }
        if (width > 4096) {
            return null;
        }
        Bitmap bitmap = null;
        try {
            StaticLayout layout = new StaticLayout(text, paint, width,
                    Layout.Alignment.ALIGN_NORMAL, 1f, 0f, false);
            bitmap = Bitmap.createBitmap(width, height, Bitmap.Config.ARGB_8888);
            Canvas canvas = new Canvas(bitmap);
            canvas.translate(0, Math.max(0, (height - layout.getHeight()) / 2f));
            layout.draw(canvas);
            int[] result = new int[3 + width * height];
            result[0] = width;
            result[1] = height;
            result[2] = advance;
            bitmap.getPixels(result, 3, width, 0, 0, width, height);
            return result;
        } catch (IllegalArgumentException | OutOfMemoryError error) {
            return null;
        } finally {
            if (bitmap != null) {
                bitmap.recycle();
            }
        }
    }
}
