// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.video;

import android.media.MediaCodec;
import android.media.MediaCodecInfo;
import android.media.MediaFormat;

import dev.kasamirror.server.ports.DisplayState;
import dev.kasamirror.server.ports.Options;

/** Decides what size to encode and how to configure the H.264 encoder. */
final class EncoderConfig {
    private EncoderConfig() {
    }

    /**
     * The size to encode. It should be exactly the display size: any difference makes the system
     * rescale the whole picture, which softens every fine line. Only what the encoder cannot do
     * (its alignment, or an unsupported size) is given up.
     */
    static int[] size(Options opt, DisplayState s, MediaCodec codec) {
        int w = s.width;
        int h = s.height;
        if (opt.maxSize > 0 && Math.max(w, h) > opt.maxSize) {
            double k = (double) opt.maxSize / Math.max(w, h);
            w = (int) Math.round(w * k);
            h = (int) Math.round(h * k);
        }
        try {
            MediaCodecInfo.VideoCapabilities vc = codec.getCodecInfo()
                    .getCapabilitiesForType(MediaFormat.MIMETYPE_VIDEO_AVC).getVideoCapabilities();
            int wa = Math.max(1, vc.getWidthAlignment());
            int ha = Math.max(1, vc.getHeightAlignment());
            int aw = w - w % wa;
            int ah = h - h % ha;
            System.err.println("KM_SIZE display " + s.width + "x" + s.height + " alignment " + wa + "x" + ha
                    + " -> " + aw + "x" + ah + " supported=" + vc.isSizeSupported(aw, ah));
            // Some vendor encoders report their exact display size as unsupported although they encode it (Android's own
            // screenrecord does): the exact size is tried first, VideoArm falls back to fallbackSize() if configuring fails.
            return new int[]{aw, ah};
        } catch (Throwable t) {
            System.err.println("KM_SIZE capabilities unavailable: " + t);
        }
        return new int[]{w & ~7, h & ~7};
    }

    private static final double[] STEPS = {1.0, 0.75, 0.5, 0.375};

    /** How many smaller sizes fallbackSize() offers. */
    static int steps() {
        return STEPS.length;
    }

    /** Smaller sizes (multiples of 8, same shape), used only when the encoder refuses the exact one: some encoders (for example a
     * software encoder) cannot do a full phone screen. Step 0 is the display size rounded to 8, then 3/4, 1/2 and 3/8 of it. */
    static int[] fallbackSize(Options opt, DisplayState s, int step) {
        int w = s.width;
        int h = s.height;
        if (opt.maxSize > 0 && Math.max(w, h) > opt.maxSize) {
            double k = (double) opt.maxSize / Math.max(w, h);
            w = (int) Math.round(w * k);
            h = (int) Math.round(h * k);
        }
        return new int[]{((int) Math.round(w * STEPS[step])) & ~7, ((int) Math.round(h * STEPS[step])) & ~7};
    }

    /** Drops the requested bit-rate mode when this encoder does not support it (it then keeps its own default). */
    static void checkBitrateMode(Options opt, MediaCodec codec) {
        if (opt.bitrateMode < 0) {
            return;
        }
        try {
            MediaCodecInfo.EncoderCapabilities caps = codec.getCodecInfo().getCapabilitiesForType(MediaFormat.MIMETYPE_VIDEO_AVC).getEncoderCapabilities();
            if (caps == null || !caps.isBitrateModeSupported(opt.bitrateMode)) {
                opt.bitrateMode = -1;
            }
        } catch (Throwable t) {
            opt.bitrateMode = -1;
        }
    }

    static MediaFormat format(Options opt, int[] size) {
        return format(opt, size, false);
    }

    /** `plain` leaves out the one tuning key some software encoders refuse (the Android 10 emulator's encoder rejects
     * prepend-sps-pps): the picture is the same, the stream just carries its parameter sets once, at the start (the PC keeps them). */
    static MediaFormat format(Options opt, int[] size, boolean plain) {
        MediaFormat format = MediaFormat.createVideoFormat(MediaFormat.MIMETYPE_VIDEO_AVC, size[0], size[1]);
        format.setInteger(MediaFormat.KEY_COLOR_FORMAT, MediaCodecInfo.CodecCapabilities.COLOR_FormatSurface);
        format.setInteger(MediaFormat.KEY_BIT_RATE, opt.bitRate);
        format.setInteger(MediaFormat.KEY_FRAME_RATE, opt.maxFps);
        format.setInteger(MediaFormat.KEY_I_FRAME_INTERVAL, 10);
        if (!plain && opt.bitrateMode >= 0) {
            // Variable bit rate: the encoder spends the bits where the picture needs them (a still screen or a calm scene costs little, so the
            // stream and the decoding work are smaller) and the first picture keeps its full quality. The plain retry leaves this out.
            format.setInteger(MediaFormat.KEY_BITRATE_MODE, opt.bitrateMode);
        }
        format.setInteger(MediaFormat.KEY_PRIORITY, 0);
        if (!plain) {
            format.setInteger(MediaFormat.KEY_OPERATING_RATE, opt.maxFps);      // tells the encoder it must keep up with this rate (about 20 ms less delay on the S22); the plain retry leaves it out
        }
        // The PC converts with BT.709 limited range, so say it explicitly instead of relying on a default.
        format.setInteger(MediaFormat.KEY_COLOR_STANDARD, MediaFormat.COLOR_STANDARD_BT709);
        format.setInteger(MediaFormat.KEY_COLOR_RANGE, MediaFormat.COLOR_RANGE_LIMITED);
        format.setInteger(MediaFormat.KEY_COLOR_TRANSFER, MediaFormat.COLOR_TRANSFER_SDR_VIDEO);
        format.setInteger("max-bframes", 0);
        if (!plain) {
            format.setInteger("prepend-sps-pps-to-idr-frames", 1);
        }
        format.setLong(MediaFormat.KEY_REPEAT_PREVIOUS_FRAME_AFTER, 100_000L);
        // Without this the encoder follows the display refresh rate (120 Hz on recent phones).
        format.setFloat("max-fps-to-encoder", opt.maxFps);
        return format;
    }
}
