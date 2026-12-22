// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.platform;

import java.io.ByteArrayOutputStream;
import java.nio.ByteBuffer;
import java.util.zip.Adler32;
import java.util.zip.CRC32;
import java.util.zip.Deflater;

/**
 * A PNG written quickly: every pixel of the screen kept (lossless, full size; the alpha byte, which a screen picture does not
 * need, is left out), each row stored as its difference from the row above and compressed lightly, the rows shared between a
 * few threads. Android's own PNG compressor takes seconds for a full screen with much detail; the price of this one is a
 * somewhat larger file. Plain Java (no Android classes), so it can be checked on the PC.
 */
public final class FastPng {
    private static final int LEVEL = 3;
    private static final int THREADS = 4;
    private static final int ADLER = 65521;

    private FastPng() {
    }

    /** `pixels`: rows of 4 bytes per pixel (red, green, blue, unused), `rowStride` bytes from one row to the next. */
    public static byte[] encode(ByteBuffer pixels, int width, int height, int rowStride) throws InterruptedException {
        int count = Math.max(1, Math.min(Math.min(THREADS, Runtime.getRuntime().availableProcessors()), height));
        final Band[] bands = new Band[count];
        Thread[] threads = new Thread[count];
        for (int n = 0; n < count; n++) {
            bands[n] = new Band(pixels.duplicate(), width, rowStride, height * n / count, height * (n + 1) / count, n == count - 1);
            threads[n] = new Thread(bands[n], "picture-" + n);
            threads[n].start();
        }
        ByteArrayOutputStream data = new ByteArrayOutputStream(1 << 22);
        data.write(0x78);                                          // the zlib wrapper around the deflate blocks of the bands
        data.write(0x5E);
        long adler = 1;
        for (int n = 0; n < count; n++) {
            threads[n].join();
            Band band = bands[n];
            if (band.failure != null) {
                throw new IllegalStateException("compression failed", band.failure);
            }
            byte[] packed = band.out.toByteArray();
            data.write(packed, 0, packed.length);
            adler = join(adler, band.adler, band.length);
        }
        writeInt(data, (int) adler);

        ByteArrayOutputStream png = new ByteArrayOutputStream(data.size() + 64);
        byte[] signature = {(byte) 0x89, 'P', 'N', 'G', '\r', '\n', 0x1a, '\n'};
        png.write(signature, 0, signature.length);
        ByteArrayOutputStream head = new ByteArrayOutputStream(13);
        writeInt(head, width);
        writeInt(head, height);
        head.write(8);                                             // bits per channel
        head.write(2);                                             // red, green, blue
        head.write(0);
        head.write(0);
        head.write(0);
        chunk(png, "IHDR", head.toByteArray());
        chunk(png, "IDAT", data.toByteArray());
        chunk(png, "IEND", new byte[0]);
        return png.toByteArray();
    }

    /** Some of the rows, compressed on a thread of their own; the last band closes the deflate stream. */
    private static final class Band implements Runnable {
        private final ByteBuffer pixels;
        private final int width, stride, from, to;
        private final boolean last;
        final ByteArrayOutputStream out = new ByteArrayOutputStream(1 << 20);
        long adler, length;
        Throwable failure;

        Band(ByteBuffer pixels, int width, int stride, int from, int to, boolean last) {
            this.pixels = pixels;
            this.width = width;
            this.stride = stride;
            this.from = from;
            this.to = to;
            this.last = last;
        }

        @Override
        public void run() {
            Deflater deflater = new Deflater(LEVEL, true);
            try {
                Adler32 sum = new Adler32();
                byte[] source = new byte[width * 4];
                byte[] above = new byte[width * 3];
                byte[] here = new byte[width * 3];
                byte[] line = new byte[width * 3 + 1];
                byte[] packed = new byte[1 << 16];
                if (from > 0) {
                    row(from - 1, source, above);
                }
                for (int y = from; y < to; y++) {
                    row(y, source, here);
                    line[0] = 2;                                   // PNG filter "Up"
                    for (int i = 0; i < here.length; i++) {
                        line[i + 1] = (byte) (here[i] - above[i]);
                    }
                    sum.update(line, 0, line.length);
                    length += line.length;
                    deflater.setInput(line);
                    while (!deflater.needsInput()) {
                        out.write(packed, 0, deflater.deflate(packed));
                    }
                    byte[] spare = above;
                    above = here;
                    here = spare;
                }
                if (last) {
                    deflater.finish();
                    while (!deflater.finished()) {
                        out.write(packed, 0, deflater.deflate(packed));
                    }
                } else {
                    int n;
                    do {                                           // ends on a byte boundary, so the next band can follow
                        n = deflater.deflate(packed, 0, packed.length, Deflater.SYNC_FLUSH);
                        out.write(packed, 0, n);
                    } while (n == packed.length);
                }
                adler = sum.getValue();
            } catch (Throwable t) {
                failure = t;
            } finally {
                deflater.end();
            }
        }

        private void row(int y, byte[] source, byte[] rgb) {
            pixels.limit(y * stride + source.length);
            pixels.position(y * stride);
            pixels.get(source);
            for (int from4 = 0, to3 = 0; to3 < rgb.length; from4 += 4, to3 += 3) {
                rgb[to3] = source[from4];
                rgb[to3 + 1] = source[from4 + 1];
                rgb[to3 + 2] = source[from4 + 2];
            }
        }
    }

    /** The Adler-32 of two pieces in a row, from the Adler-32 of each and the length of the second (as zlib combines them). */
    private static long join(long first, long second, long secondLength) {
        long rem = secondLength % ADLER;
        long low = first & 0xffff;
        long high = (rem * low) % ADLER;
        low = (low + (second & 0xffff) + ADLER - 1) % ADLER;
        high = (high + ((first >>> 16) & 0xffff) + ((second >>> 16) & 0xffff) + ADLER - rem) % ADLER;
        return (high << 16) | low;
    }

    private static void writeInt(ByteArrayOutputStream out, int value) {
        out.write(value >>> 24);
        out.write(value >>> 16);
        out.write(value >>> 8);
        out.write(value);
    }

    private static void chunk(ByteArrayOutputStream png, String kind, byte[] data) {
        byte[] name = {(byte) kind.charAt(0), (byte) kind.charAt(1), (byte) kind.charAt(2), (byte) kind.charAt(3)};
        CRC32 crc = new CRC32();
        crc.update(name);
        crc.update(data);
        writeInt(png, data.length);
        png.write(name, 0, 4);
        png.write(data, 0, data.length);
        writeInt(png, (int) crc.getValue());
    }
}
