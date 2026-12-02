#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
# Builds the small, LGPL FFmpeg that KASA Mirror ships (H.264 decoder + swscale + Direct3D 11 video decoding; nothing else).
# Free tools only: MSYS2 UCRT64 (MinGW-w64 gcc, GNU Make, NASM), official source ffmpeg-9.0.1.tar.xz from ffmpeg.org (GPG signature checked).
#   set MSYSTEM=UCRT64 ; C:\msys64\usr\bin\bash.exe -lc "cd <this folder> && ./build-ffmpeg.sh <source dir> <build dir> <output dir>"
# The libraries stay separate DLLs (LGPL 2.1+): the program loads them by name; a user may replace them with a build of their own.
set -e
HERE=$(cd "$(dirname "$0")" && pwd)   # this script's folder, taken before the script changes directory
SRC=${1:?source dir}; BLD=${2:?build dir}; OUT=${3:?output dir}
rm -rf "$BLD"; mkdir -p "$BLD" "$OUT"; cd "$BLD"
"$SRC/configure" --prefix="$OUT" --enable-shared --disable-static --disable-programs --disable-doc --disable-debug \
  --disable-everything --disable-autodetect --disable-network --disable-avdevice --disable-avformat --disable-avfilter --disable-swresample \
  --enable-avcodec --enable-swscale --enable-decoder=h264 --enable-parser=h264 \
  --enable-d3d11va --enable-dxva2 --enable-hwaccel=h264_d3d11va,h264_d3d11va2,h264_dxva2 \
  --disable-pthreads --enable-w32threads --enable-asm --enable-x86asm --extra-ldflags="-static-libgcc -static" --disable-gpl --disable-nonfree 2>&1 | tail -5
make -j8 && make install
strip --strip-unneeded "$OUT"/bin/*.dll
ls -l "$OUT"/bin/*.dll
mkdir -p "$HERE/bin" && cp "$OUT"/bin/*.dll "$HERE/bin/"
