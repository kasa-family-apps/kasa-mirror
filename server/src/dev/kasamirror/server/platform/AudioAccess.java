// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.platform;

import android.content.Context;
import android.media.AudioFormat;
import android.media.AudioRecord;

import java.lang.reflect.Method;

/**
 * Capturing what the phone is playing (hidden Android API, through reflection): the system's "remote submix" input, which the
 * shell identity is allowed to read. The microphone is never opened here; sounds are only what the system itself routes
 * to the output.
 */
public final class AudioAccess {
    public static final int SAMPLE_RATE = 48000;
    public static final int CHANNELS = 2;
    private static final int AUDIO_SOURCE_REMOTE_SUBMIX = 8;

    private AudioAccess() {
    }

    /**
     * Opens the capture of the phone's sound output (48 kHz, 16-bit, stereo). Where the audio service refuses a user with nothing on the
     * screen (Android 11), the capture is tried once more while the shell package's own activity is shown (ShellForeground); the
     * caller closes it with settle() as soon as the capture runs. Every other Android version never gets past the first try.
     */
    public static AudioRecord openOutputCapture() throws Exception {
        try {
            return open();
        } catch (Throwable first) {
            Context context = SystemContext.shell();
            if (!ShellForeground.show(context)) {
                throw first;
            }
            try {
                return open();
            } catch (Throwable second) {
                ShellForeground.hide();
                throw second;
            }
        }
    }

    /** The capture runs: whatever was shown for it is closed. */
    public static void settle() {
        ShellForeground.hide();
    }

    private static AudioRecord open() throws Exception {
        Context context = SystemContext.shell();
        AudioFormat format = new AudioFormat.Builder().setEncoding(AudioFormat.ENCODING_PCM_16BIT)
                .setSampleRate(SAMPLE_RATE).setChannelMask(AudioFormat.CHANNEL_IN_STEREO).build();
        int min = AudioRecord.getMinBufferSize(SAMPLE_RATE, AudioFormat.CHANNEL_IN_STEREO, AudioFormat.ENCODING_PCM_16BIT);
        AudioRecord.Builder builder = new AudioRecord.Builder().setAudioSource(AUDIO_SOURCE_REMOTE_SUBMIX)
                .setAudioFormat(format).setBufferSizeInBytes(Math.max(min, 7680) * 4);
        try {
            Method m = AudioRecord.Builder.class.getMethod("setContext", Context.class);   // Android 12 and later
            m.invoke(builder, context);
        } catch (NoSuchMethodException ignored) {
            // older Android takes the identity from the process (see SystemContext)
        }
        AudioRecord record = builder.build();
        if (record.getState() != AudioRecord.STATE_INITIALIZED) {
            record.release();
            throw new IllegalStateException("audio capture not initialised");
        }
        return record;
    }
}
