// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.ports;

/** What the control arm may ask of the audio arm: the PC switches the phone's audio capture on or off. */
public interface AudioSwitch {
    /**
     * @param capture the phone's sound output is sent to the PC (live playback and/or recording)
     * @param aac     in addition the sound is encoded as AAC (only while a recording with sound runs)
     */
    void set(boolean capture, boolean aac);
}
