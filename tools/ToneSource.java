// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
import android.content.Context;
import android.media.AudioAttributes;
import android.media.AudioFormat;
import android.media.AudioTrack;
import dev.kasamirror.server.platform.SystemContext;

/**
 * Test helper (never shipped): plays a quiet 440 Hz tone on the phone's media output for a few seconds, so the audio path can be checked with a
 * signal whose frequency and start time are known. Waits for a line on standard input, then prints its start time on the phone's monotonic
 * clock in microseconds ("START <us>") and, if asked, opens the quick-settings panel at the same moment (a visible event for the A/V check).
 * Build and run: see tools/avtest.py.   Arguments: seconds [panel] [amplitude, default 5000 of 32767; 1500 is very quiet]
 */
public class ToneSource {
    public static void main(String[] args) throws Exception {
        int seconds = args.length > 0 ? Integer.parseInt(args[0]) : 3;
        boolean panel = args.length > 1 && args[1].equals("panel");
        final int amplitude = args.length > 2 ? Integer.parseInt(args[2]) : 5000;
        SystemContext.shell();                                   // gives this process the shell identity (see SystemContext)
        final int rate = 48000;
        AudioTrack track = new AudioTrack.Builder()
                .setAudioAttributes(new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_MEDIA).setContentType(AudioAttributes.CONTENT_TYPE_MUSIC).build())
                .setAudioFormat(new AudioFormat.Builder().setEncoding(AudioFormat.ENCODING_PCM_16BIT).setSampleRate(rate).setChannelMask(AudioFormat.CHANNEL_OUT_STEREO).build())
                .setBufferSizeInBytes(rate / 5 * 4).build();
        short[] tone = new short[rate * 2 * seconds];
        for (int i = 0; i < rate * seconds; i++) {
            short v = (short) (Math.sin(2 * Math.PI * 440 * i / rate) * amplitude);
            tone[2 * i] = v;
            tone[2 * i + 1] = v;
        }
        System.out.println("READY");
        System.out.flush();
        System.in.read();                                        // the PC says go
        long t0 = System.nanoTime() / 1000;
        if (panel) {
            Runtime.getRuntime().exec(new String[]{"cmd", "statusbar", "expand-settings"});
        }
        track.play();
        System.out.println("START " + t0);
        System.out.flush();
        track.write(tone, 0, tone.length);
        Thread.sleep(600);
        track.stop();
        track.release();
        if (panel) {
            Runtime.getRuntime().exec(new String[]{"cmd", "statusbar", "collapse"});
        }
        System.out.println("DONE");
        System.out.flush();
        System.exit(0);
    }
}
