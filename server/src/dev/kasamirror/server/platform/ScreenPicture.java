// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.platform;

import android.graphics.Bitmap;
import android.graphics.PixelFormat;
import android.media.Image;
import android.media.ImageReader;

import dev.kasamirror.server.ports.DisplayState;
import dev.kasamirror.server.ports.Mirror;

import java.io.ByteArrayOutputStream;
import java.nio.ByteBuffer;

/**
 * One picture of a display at its full size, as a PNG: the display is mirrored (the same way the video is) into an image
 * reader just long enough for one frame, and compressed by Android's own PNG compressor, the one the `screencap` command uses.
 * Windows that Android protects stay blank, as on every other path.
 */
public final class ScreenPicture {
    private static final long WAIT_NANOS = 1_500_000_000L;

    private ScreenPicture() {
    }

    public static byte[] png(int displayId) throws Exception {
        DisplayState state = DisplayAccess.state(displayId);
        ImageReader reader = ImageReader.newInstance(state.width, state.height, PixelFormat.RGBA_8888, 1);
        Mirror mirror = null;
        try {
            mirror = DisplayAccess.mirror("kasamirror-picture", state.width, state.height, state, displayId, reader.getSurface());
            long end = System.nanoTime() + WAIT_NANOS;
            Image image = reader.acquireNextImage();
            while (image == null) {
                if (end - System.nanoTime() <= 0) {
                    throw new IllegalStateException("no picture in time");
                }
                Thread.sleep(4);
                image = reader.acquireNextImage();
            }
            try {
                return compress(image, state.width, state.height);
            } finally {
                image.close();
            }
        } finally {
            if (mirror != null) {
                mirror.release();
            }
            reader.close();
        }
    }

    private static byte[] compress(Image image, int width, int height) {
        Image.Plane plane = image.getPlanes()[0];
        if (plane.getPixelStride() != 4) {
            throw new IllegalStateException("unexpected pixel layout");
        }
        ByteBuffer pixels = plane.getBuffer();
        int row = plane.getRowStride();
        if (row != width * 4) {                                   // rows with padding: copied together
            ByteBuffer tight = ByteBuffer.allocateDirect(width * 4 * height);
            for (int y = 0; y < height; y++) {
                pixels.limit(y * row + width * 4);
                pixels.position(y * row);
                tight.put(pixels);
            }
            tight.flip();
            pixels = tight;
        }
        Bitmap bitmap = Bitmap.createBitmap(width, height, Bitmap.Config.ARGB_8888);
        try {
            bitmap.copyPixelsFromBuffer(pixels);
            ByteArrayOutputStream out = new ByteArrayOutputStream(1 << 20);
            if (!bitmap.compress(Bitmap.CompressFormat.PNG, 100, out)) {
                throw new IllegalStateException("compression failed");
            }
            return out.toByteArray();
        } finally {
            bitmap.recycle();
        }
    }
}
