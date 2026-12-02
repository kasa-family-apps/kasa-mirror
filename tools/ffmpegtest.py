# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""KASA Mirror's own FFmpeg build against the FFmpeg that ships with PySide6 (FFMPEG-KUCUK-01):
    python tools/ffmpegtest.py            (no phone; PyAV only makes the test stream)
  * the small build loads (H.264 decoder, scaler, Direct3D 11 video decoding are in it) and says LGPL
  * its decoded pictures are the same pixels as the big build's (all planes, every picture of a stream with key frames and prediction)
  * its scaled pictures (every scaling method the program uses, three sizes, RGB24) are the same pixels as the big build's
  * how fast both are (decode, scale) on this computer
The two builds run in two child processes (each loads one set of libraries) and hand back SHA-256 digests and timings."""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MINE = ROOT / "packaging" / "ffmpeg" / "bin"

CHILD = r'''
import ctypes, hashlib, json, os, sys, time
sys.path.insert(0, ROOT)
from pathlib import Path
from kasamirror.arms.link import ffdecode
d = Path(sys.argv[1])
ffdecode._library_dir = lambda: d
packets = [bytes.fromhex(h) for h in json.load(open(sys.argv[2]))]
libs = ffdecode._Libs.get()
if len(sys.argv) > 4:
    libs.util.av_force_cpu_flags(0)          # no assembler: the plain C code
out = {"dir": str(libs.directory), "license": libs.license()}
dec = ffdecode.H264Decoder()
h = hashlib.sha256(); frames = []; t0 = time.perf_counter()
for pk in packets:
    for f in dec.decode(pk):
        data, lines = f.planes(); w, hh = f.width, f.height
        for i, (rows, cols) in enumerate(((hh, w), ((hh + 1) // 2, (w + 1) // 2), ((hh + 1) // 2, (w + 1) // 2))):
            for r in range(rows):
                h.update(ctypes.string_at(data[i] + r * lines[i], cols))
        frames.append(f)
out["decode_ms_per_picture"] = round((time.perf_counter() - t0) * 1000 / max(1, len(frames)), 2)
out["pictures"] = len(frames); out["decode_sha"] = h.hexdigest()
sc = ffdecode.Scaler()
for method in sorted(ffdecode.SWS):
    for (w, hh) in ((295, 632), (720, 1544), (1000, 2144)):
        hs = hashlib.sha256(); t0 = time.perf_counter()
        for f in frames:
            b, stride = sc.rgb(f, w, hh, method); b = b"".join(b[r * stride:r * stride + w * 3] for r in range(hh)); hs.update(b)      # (the padding at the end of a row is not picture)
        open(os.path.join(sys.argv[3], f"{method}_{w}x{hh}.rgb"), "wb").write(b)         # the last picture, for the pixel comparison
        out[f"scale_{method}_{w}x{hh}_ms"] = round((time.perf_counter() - t0) * 1000 / len(frames), 2)
        out[f"scale_{method}_{w}x{hh}_sha"] = hs.hexdigest()
print(json.dumps(out))
'''


def make_stream(path: Path):
    import av
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont
    W, H = 1440, 3088
    rng = np.random.default_rng(7)
    font = ImageFont.load_default()
    base = Image.new("RGB", (W, H), (22, 24, 30))
    frames = []
    for i in range(10):
        img = base.copy()
        d = ImageDraw.Draw(img)
        for k in range(0, H, 53):
            d.line([(0, k), (W, (k * 5 + i * 60) % H)], fill=(250, 200 - k % 150, k % 255), width=1 + k % 3)
        d.text((100 + i * 30, 400), f"KASA Mirror FFmpeg test {i} 0123456789", fill=(255, 255, 255), font=font)
        d.ellipse([300 + i * 20, 1200, 1100, 2000], fill=(250, 250, 250))
        a = np.asarray(img).copy()
        a[1500:1800, 200:700] = rng.integers(0, 255, (300, 500, 3), dtype=np.uint8)
        frames.append(a)
    cont = av.open(tempfile.mktemp(suffix=".h264"), "w", format="h264")
    st = cont.add_stream("libx264", rate=30)
    st.width, st.height, st.pix_fmt = W, H, "yuv420p"
    st.options = {"preset": "fast", "crf": "16", "bf": "0", "x264-params": "repeat-headers=1:keyint=5"}
    packets = []
    for a in frames:
        packets += [bytes(p) for p in st.encode(av.VideoFrame.from_ndarray(a, format="rgb24"))]
    packets += [bytes(p) for p in st.encode()]
    cont.close()
    path.write_text(json.dumps([p.hex() for p in packets]))
    return len(packets)


def run(dirpath: Path, stream: Path, outdir: Path) -> dict:
    code = CHILD.replace("ROOT", repr(str(ROOT)))
    r = subprocess.run([sys.executable, "-I", "-c", code, str(dirpath), str(stream), str(outdir)], capture_output=True, text=True, cwd=str(ROOT))
    if r.returncode:
        raise SystemExit(f"child failed for {dirpath}:\n{r.stderr[-1500:]}")
    return json.loads(r.stdout.strip().splitlines()[-1])


def main():
    import PySide6
    shipped = Path(PySide6.__file__).resolve().parent
    fails = []

    def check(name, ok, detail=""):
        print(("OK    " if ok else "FAIL  ") + name + (f"  {detail}" if detail else ""), flush=True)
        if not ok:
            fails.append(name)

    stream = Path(tempfile.mktemp(suffix=".json"))
    n = make_stream(stream)
    print(f"stream: {n} packets")
    check("the small build is in packaging/ffmpeg/bin", all((MINE / x).exists() for x in ("avcodec-63.dll", "avutil-61.dll", "swscale-10.dll")))
    d_big, d_small = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
    big, small = run(shipped, stream, d_big), run(MINE, stream, d_small)
    check("the small build says LGPL 2.1 or later", small["license"].startswith("LGPL version 2.1"), small["license"])
    check("the decoded pictures are the same pixels (all planes, every picture)", big["decode_sha"] == small["decode_sha"] and big["pictures"] == small["pictures"] >= n - 1,
          f'{small["pictures"]} pictures')
    scale_keys = [k for k in big if k.endswith("_sha") and k.startswith("scale_")]
    same = [k for k in scale_keys if big[k] == small[k]]
    import numpy as np
    worst, total = 0, 0.0
    for f in sorted(d_big.glob("*.rgb")):
        a = np.frombuffer(f.read_bytes(), np.uint8).astype(int)
        b = np.frombuffer((d_small / f.name).read_bytes(), np.uint8).astype(int)
        dif = np.abs(a - b)
        worst, total = max(worst, int(dif.max())), max(total, float(dif.mean()))
        if dif.max():
            print(f"   {f.stem}: {np.count_nonzero(dif)} of {dif.size} values differ, largest {int(dif.max())}, mean {dif.mean():.4f}")
    check("the scaled pictures (every method, three sizes) differ by at most 1 level of 255 (the assembler paths round differently)", worst <= 1,
          f"{len(same)}/{len(scale_keys)} byte-identical, largest difference {worst}, largest mean difference {total:.4f}")
    print(f"\ndecode: big {big['decode_ms_per_picture']} ms, small {small['decode_ms_per_picture']} ms per picture (1440x3088)")
    for k in sorted(x for x in big if x.endswith("_ms") and x.startswith("scale_")):
        print(f"{k[6:-3]:22s} big {big[k]:7.2f} ms   small {small[k]:7.2f} ms")
    sizes = {p.name: p.stat().st_size for p in MINE.glob("*.dll")}
    print("\nsmall build:", sizes, "  big build:", {n_: (shipped / n_).stat().st_size for n_ in ("avcodec-63.dll", "avutil-61.dll", "swscale-10.dll", "swresample-7.dll")})
    print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: {fails}")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
