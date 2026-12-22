// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
// Test harness for fastpngtest.py: the phone's PNG writer run on the PC. Arguments: raw RGBA file, width, height, row stride, out file.
import dev.kasamirror.server.platform.FastPng;

import java.nio.ByteBuffer;
import java.nio.file.Files;
import java.nio.file.Paths;

public final class PngHarness {
    public static void main(String[] args) throws Exception {
        byte[] raw = Files.readAllBytes(Paths.get(args[0]));
        ByteBuffer pixels = ByteBuffer.wrap(raw);
        Files.write(Paths.get(args[4]), FastPng.encode(pixels, Integer.parseInt(args[1]), Integer.parseInt(args[2]), Integer.parseInt(args[3])));
    }
}
