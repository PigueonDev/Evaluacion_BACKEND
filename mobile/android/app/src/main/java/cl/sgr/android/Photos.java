package cl.sgr.android;

import android.content.ContentResolver;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Matrix;
import androidx.exifinterface.media.ExifInterface;
import android.net.Uri;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;

final class Photos {
    private static final int EDGE = 1600;
    private Photos() {}

    static byte[] jpeg(ContentResolver resolver, Uri uri) throws Exception {
        byte[] original;
        try (InputStream file = resolver.openInputStream(uri)) {
            if (file == null) throw new SgrApi.Failure("No se pudo leer la fotografía.");
            original = SgrApi.read(file, 32 * 1024 * 1024);
        }
        Bitmap image = preview(original);
        if (image == null) throw new SgrApi.Failure("Selecciona una fotografía válida.");
        Bitmap oriented = image;
        try {
            Matrix transform = transform(original);
            if (!transform.isIdentity()) {
                oriented = Bitmap.createBitmap(image, 0, 0, image.getWidth(), image.getHeight(), transform, true);
            }
            ByteArrayOutputStream output = new ByteArrayOutputStream();
            if (!oriented.compress(Bitmap.CompressFormat.JPEG, 85, output)) {
                throw new SgrApi.Failure("No se pudo preparar la fotografía.");
            }
            byte[] bytes = output.toByteArray();
            if (bytes.length > SgrApi.MAX_PHOTO) throw new SgrApi.Failure(413);
            return bytes;
        } finally {
            if (image != oriented) oriented.recycle();
            image.recycle();
        }
    }

    static Bitmap preview(byte[] bytes) {
        BitmapFactory.Options bounds = new BitmapFactory.Options();
        bounds.inJustDecodeBounds = true;
        BitmapFactory.decodeByteArray(bytes, 0, bytes.length, bounds);
        if (bounds.outWidth <= 0 || bounds.outHeight <= 0) return null;
        BitmapFactory.Options sample = new BitmapFactory.Options();
        sample.inSampleSize = 1;
        while (Math.max(bounds.outWidth, bounds.outHeight) / sample.inSampleSize > EDGE) sample.inSampleSize *= 2;
        return BitmapFactory.decodeByteArray(bytes, 0, bytes.length, sample);
    }

    private static Matrix transform(byte[] original) {
        Matrix result = new Matrix();
        int orientation = ExifInterface.ORIENTATION_NORMAL;
        try (ByteArrayInputStream source = new ByteArrayInputStream(original)) {
            orientation = new ExifInterface(source).getAttributeInt(ExifInterface.TAG_ORIENTATION, orientation);
        } catch (java.io.IOException ignored) {
            // Algunos formatos admitidos no incluyen metadatos de orientación.
        }
        switch (orientation) {
            case ExifInterface.ORIENTATION_FLIP_HORIZONTAL -> result.setScale(-1, 1);
            case ExifInterface.ORIENTATION_ROTATE_180 -> result.setRotate(180);
            case ExifInterface.ORIENTATION_FLIP_VERTICAL -> result.setScale(1, -1);
            case ExifInterface.ORIENTATION_TRANSPOSE -> { result.setRotate(90); result.postScale(-1, 1); }
            case ExifInterface.ORIENTATION_ROTATE_90 -> result.setRotate(90);
            case ExifInterface.ORIENTATION_TRANSVERSE -> { result.setRotate(-90); result.postScale(-1, 1); }
            case ExifInterface.ORIENTATION_ROTATE_270 -> result.setRotate(-90);
            default -> {}
        }
        return result;
    }
}
