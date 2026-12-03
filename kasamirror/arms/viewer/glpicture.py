# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The picture drawn by the graphics card. The processor hands over the decoded YUV planes as they are; the card does what used to cost the processor
most: the scaling (a separable Lanczos filter, the same filter the software path uses, in two passes, with the weights worked out once per size), the colour conversion (BT.709, limited range) and
the rotation. It needs OpenGL 3.3; where that is not available (no driver, a remote desktop, a failed shader) `available()` says so, the canvas keeps the
software path, and a failure while drawing switches back to it at once.

How a picture is made (all sizes in device pixels, `src` = the decoded picture, `dst` = the picture as it is shown, before the rotation):
  1. Y horizontally: dst.w x src.h        (one channel, 16-bit float)
  2. U and V horizontally: dst.w x src.h/2 (two channels)
  3. vertically + BT.709 -> RGB: dst.w x dst.h
  4. the finished picture is copied, rotated, to its place in the widget (exact pixels, no resampling)"""
from __future__ import annotations

import ctypes
import math
import os
import time
from array import array
from functools import lru_cache

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QOffscreenSurface, QOpenGLContext, QPainter, QSurfaceFormat
from PySide6.QtOpenGL import (QOpenGLFramebufferObject, QOpenGLFramebufferObjectFormat, QOpenGLFunctions_3_3_Core, QOpenGLPixelTransferOptions,
                              QOpenGLShader, QOpenGLShaderProgram, QOpenGLTexture, QOpenGLVertexArrayObject)
from PySide6.QtOpenGLWidgets import QOpenGLWidget

from ...ports import looks, resizing

PREHALF_CHROMA = 2.0             # the chroma planes are averaged first when they shrink by at least this much
PREHALF = 3.0                    # the luma plane is halved first when both directions shrink by at least this much
TEXTURE_SETS = 1                 # sets of plane textures (see _plane_textures)
SHARPEN = 0.07                  # puts back what the 2 x 2 average takes off the finest detail (tools/gltest.py checks the result against the software path)
MAX_PIXELS = 12_000_000          # a shown picture bigger than this stays on the software path

_GL_FRAMEBUFFER = 0x8D40
_GL_TEXTURE_2D = 0x0DE1
_GL_TRIANGLE_STRIP = 0x0005
_GL_R16F = 0x822D
_GL_RG16F = 0x822F
_GL_RGBA8 = 0x8058
_GL_SCISSOR_TEST = 0x0C11
_GL_BLEND = 0x0BE2

VERTEX = """#version 330 core
out vec2 uv;
void main() { vec2 p = vec2(float(gl_VertexID & 1), float(gl_VertexID >> 1)); uv = p; gl_Position = vec4(p * 2.0 - 1.0, 0.0, 1.0); }
"""

# While the user holds a window's edge the picture is drawn in ONE pass with the card's own bilinear filter (no weight tables: working them out for every new size cost about 50 ms of
# each step of a drag); when the edge is let go the full filter draws it once more.
Q_PASS = """#version 330 core
uniform sampler2D planeY;
uniform sampler2D planeU;       // U, or U and V interleaved (NV12: red, green)
uniform sampler2D planeV;
uniform int interleaved;
uniform vec2 origin;
uniform vec2 shown;
uniform vec2 widget;
uniform int rotation;
uniform vec3 background;
out vec4 outv;
void main() {
    ivec2 d = ivec2(int(gl_FragCoord.x), int(widget.y) - 1 - int(gl_FragCoord.y)) - ivec2(origin);
    if (d.x < 0 || d.y < 0 || d.x >= int(shown.x) || d.y >= int(shown.y)) { outv = vec4(background, 1.0); return; }
    ivec2 size = rotation % 180 == 0 ? ivec2(shown) : ivec2(shown.y, shown.x);
    ivec2 i;
    if (rotation == 0) i = d;
    else if (rotation == 90) i = ivec2(d.y, size.y - 1 - d.x);
    else if (rotation == 180) i = ivec2(size.x - 1 - d.x, size.y - 1 - d.y);
    else i = ivec2(size.x - 1 - d.y, d.x);
    vec2 p = (vec2(i) + 0.5) / vec2(size);
    float Y = texture(planeY, p).r;
    vec2 c = interleaved == 1 ? texture(planeU, p).rg : vec2(texture(planeU, p).r, texture(planeV, p).r);
    float y = (Y - 16.0 / 255.0) * (255.0 / 219.0);
    float cb = (c.x - 128.0 / 255.0) * (255.0 / 224.0);
    float cr = (c.y - 128.0 / 255.0) * (255.0 / 224.0);
    vec3 rgb = vec3(y + 1.5748 * cr, y - 0.187324 * cb - 0.468124 * cr, y + 1.8556 * cb);
    outv = vec4(clamp(rgb, 0.0, 1.0), 1.0);
}
"""

# The Lanczos weights of every output pixel are computed once per size (see weights()) and kept in two small textures, so the card only multiplies:
#   wtab  RGBA32F x = pair of taps, y = output pixel -> (position, weight, position, weight); a position is counted from the first source pixel's centre
#   ftab  RG32F   x = 0,            y = output pixel -> the first source pixel and the number of taps
# Two neighbouring taps of the same sign are served by ONE bilinear fetch placed between them (the card mixes the two pixels exactly as the two weights
# ask), so the filter needs about half the fetches; the few taps with the other sign (the filter's ripples) are fetched on their own.
H_PASS = """#version 330 core
uniform sampler2D plane;        // Y (one channel) or U (and uniform sampler2D plane2 for V); bilinear filtering, edges repeated
uniform sampler2D plane2;
uniform sampler2D wtab;
uniform sampler2D ftab;
uniform int channels;           // 1: Y only, 2: U and V in two textures, 3: U and V in one texture (red, green)
out vec4 outv;
void main() {
    int y = int(gl_FragCoord.y);
    int xd = int(gl_FragCoord.x);
    vec2 size = vec2(textureSize(plane, 0));
    vec2 fc = texelFetch(ftab, ivec2(0, xd), 0).rg;
    float first = fc.x + 0.5;
    int count = int(fc.y);
    float row = (float(y) + 0.5) / size.y;
    float sum = 0.0, sum2 = 0.0;
    for (int g = 0; g < (count + 1) / 2; g++) {                // one table fetch serves two taps (position and weight each)
        vec4 t = texelFetch(wtab, ivec2(g, xd), 0);
        vec2 a = vec2((first + t.x) / size.x, row);
        vec2 b = vec2((first + t.z) / size.x, row);
        if (channels == 1) sum += t.y * texture(plane, a).r + t.w * texture(plane, b).r;
        else if (channels == 2) {
            sum += t.y * texture(plane, a).r + t.w * texture(plane, b).r;
            sum2 += t.y * texture(plane2, a).r + t.w * texture(plane2, b).r;
        } else {
            vec2 ca = texture(plane, a).rg, cb = texture(plane, b).rg;
            sum += t.y * ca.r + t.w * cb.r;
            sum2 += t.y * ca.g + t.w * cb.g;
        }
    }
    outv = vec4(sum, sum2, 0.0, 1.0);
}
"""

# A picture that is shrunk by 3 or more is first halved (luma only): one bilinear fetch placed on the corner shared by four pixels is their exact average.
# (A 2 x 2 average keeps 95 % of the detail at the finest scale the final picture can show, and costs one fetch per pixel where a sharper four-tap filter
# cost nine: the graphics card's load is the number of fetches.) The Lanczos filter that follows is 2.4 times shorter than it would be on the full picture.
HALF_PASS = """#version 330 core
uniform sampler2D src;           // Y, bilinear filtering
out vec4 outv;
void main() {
    vec2 size = vec2(textureSize(src, 0));
    outv = vec4(texture(src, (2.0 * floor(gl_FragCoord.xy) + 1.0) / size).r, 0.0, 0.0, 1.0);
}
"""

# The chroma planes (already half size) are averaged 2 x 2 first when the picture is shrunk a lot: one bilinear fetch each, and the filter after it
# then has far fewer taps. Chroma has no fine detail, so nothing visible is lost.
CHROMA_HALF = """#version 330 core
uniform sampler2D u;            // U, or both chroma channels interleaved (NV12)
uniform sampler2D v;
uniform int interleaved;
out vec4 outv;
void main() {
    vec2 size = vec2(textureSize(u, 0));
    vec2 c = (2.0 * floor(gl_FragCoord.xy) + 1.0) / size;
    if (interleaved == 1) outv = vec4(texture(u, c).rg, 0.0, 1.0);
    else outv = vec4(texture(u, c).r, texture(v, c).r, 0.0, 1.0);
}
"""

# vertical pass + colour conversion + placement: BT.709, limited range in, full range RGB out (what the software scaler does). It draws straight into the
# widget, rotated by a multiple of 90 degrees (exact pixels, no resampling), so the finished picture is never copied again.
V_PASS = """#version 330 core
uniform sampler2D midY;
uniform sampler2D midUV;
uniform sampler2D wtabY;
uniform sampler2D ftabY;
uniform sampler2D wtabC;
uniform sampler2D ftabC;
uniform vec2 origin;            // top-left of the shown picture in the widget (device pixels, y down)
uniform vec2 shown;             // size of the shown picture
uniform vec2 widget;            // size of the widget
uniform int rotation;           // clockwise degrees: 0, 90, 180, 270
uniform vec3 background;
out vec4 outv;
void main() {
    ivec2 d = ivec2(int(gl_FragCoord.x), int(widget.y) - 1 - int(gl_FragCoord.y)) - ivec2(origin);
    if (d.x < 0 || d.y < 0 || d.x >= int(shown.x) || d.y >= int(shown.y)) { outv = vec4(background, 1.0); return; }
    ivec2 size = rotation % 180 == 0 ? ivec2(shown) : ivec2(shown.y, shown.x);          // the picture before the rotation
    ivec2 i;                                                    // the pixel of the (unrotated) picture that lands here
    if (rotation == 0) i = d;
    else if (rotation == 90) i = ivec2(d.y, size.y - 1 - d.x);
    else if (rotation == 180) i = ivec2(size.x - 1 - d.x, size.y - 1 - d.y);
    else i = ivec2(size.x - 1 - d.y, d.x);
    int x = i.x;
    int yd = i.y;                                             // image row (every texture here keeps row 0 = the top of the picture)
    vec2 sy = vec2(textureSize(midY, 0));
    float col = (float(x) + 0.5) / sy.x;
    vec2 fc = texelFetch(ftabY, ivec2(0, yd), 0).rg;
    float first = fc.x + 0.5;
    int count = int(fc.y);
    float Y = 0.0;
    for (int g = 0; g < (count + 1) / 2; g++) {
        vec4 t = texelFetch(wtabY, ivec2(g, yd), 0);
        Y += t.y * texture(midY, vec2(col, (first + t.x) / sy.y)).r + t.w * texture(midY, vec2(col, (first + t.z) / sy.y)).r;
    }
    vec2 sc = vec2(textureSize(midUV, 0));
    fc = texelFetch(ftabC, ivec2(0, yd), 0).rg;
    first = fc.x + 0.5;
    count = int(fc.y);
    vec2 uvv = vec2(0.0);
    for (int g = 0; g < (count + 1) / 2; g++) {
        vec4 t = texelFetch(wtabC, ivec2(g, yd), 0);
        uvv += t.y * texture(midUV, vec2(col, (first + t.x) / sc.y)).rg + t.w * texture(midUV, vec2(col, (first + t.z) / sc.y)).rg;
    }
    float y = (Y - 16.0 / 255.0) * (255.0 / 219.0);
    float cb = (uvv.r - 128.0 / 255.0) * (255.0 / 224.0);
    float cr = (uvv.g - 128.0 / 255.0) * (255.0 / 224.0);
    vec3 rgb = vec3(y + 1.5748 * cr, y - 0.187324 * cb - 0.468124 * cr, y + 1.8556 * cb);
    outv = vec4(clamp(rgb, 0.0, 1.0), 1.0);
}
"""

def _entries(ws: list) -> list:
    """(offset, weight) fetches for the weights `ws` of consecutive source pixels: two neighbours of the same sign become one bilinear fetch between them."""
    out = []
    j = 0
    while j < len(ws):
        w = ws[j]
        if j + 1 < len(ws) and w * ws[j + 1] > 0.0:
            t = w + ws[j + 1]
            out.append((j + ws[j + 1] / t, t))
            j += 2
        else:
            out.append((float(j), w))
            j += 1
    return out


@lru_cache(maxsize=24)
def weights(src: int, dst: int, fold: bool = False):
    """The Lanczos-3 weights that turn `src` pixels into `dst` pixels (the same filter swscale's LANCZOS uses), as the card wants them: (the fetches of every
    output pixel as float32 bytes: position, weight, position, weight per table pixel; the table of (first source pixel, number of fetches) as float32 bytes;
    table pixels per output pixel). A source pixel outside the picture counts as the nearest edge pixel.
    fold=True: the weights for the picture after it was averaged 2 x 2 (see HALF_PASS): the two weights of every pair of source pixels are added, which
    gives (to within the tiny change of the filter over two pixels) the very same result as the full filter on the full picture, with half the taps."""
    scale = src / dst
    ks = max(scale, 1.0)
    radius = 3.0 * ks
    rows, firsts = [], []
    for o in range(dst):
        c = (o + 0.5) * scale
        first = math.floor(c - radius + 0.5)
        last = math.floor(c + radius - 0.5)
        ws = []
        for j in range(last - first + 1):
            x = abs((first + j + 0.5 - c) / ks)
            if x < 1e-6:
                ws.append(1.0)
            elif x >= 3.0:
                ws.append(0.0)
            else:
                px = math.pi * x
                ws.append(3.0 * math.sin(px) * math.sin(px / 3.0) / (px * px))
        total = sum(ws) or 1.0
        ws = [w / total for w in ws]
        if fold:
            f0 = first // 2 - 1                                       # one more tap on each side for the sharpening below
            pair = [0.0] * ((last // 2) - f0 + 2)
            for j, w in enumerate(ws):
                pair[(first + j) // 2 - f0] += w
            n0 = len(pair)
            ws = [pair[j] * (1 + 2 * SHARPEN) - SHARPEN * ((pair[j - 1] if j > 0 else 0.0) + (pair[j + 1] if j + 1 < n0 else 0.0)) for j in range(n0)]
            first = f0
        rows.append(_entries(ws))
        firsts.append(first)
    pixels = max(len(r) for r in rows) // 2 + 1
    table = array("f", bytes(4 * 4 * pixels * dst))
    pairs = array("f")
    for o, r in enumerate(rows):
        base = o * pixels * 4
        for k, (off, w) in enumerate(r):
            table[base + 2 * k] = off
            table[base + 2 * k + 1] = w
        pairs.append(float(firsts[o]))
        pairs.append(float(len(r)))
    return table.tobytes(), pairs.tobytes(), pixels


_PROBE: bool | None = None


def available() -> bool:
    """Can this computer draw the picture with the graphics card? Decided once (a context is made and the shaders are compiled); never when the user
    switched it off (KASA_MIRROR_NO_GPU=1)."""
    global _PROBE
    if os.environ.get("KASA_MIRROR_NO_GPU"):
        return False
    if _PROBE is None:
        _PROBE = _probe()
    return _PROBE


def _surface_format() -> QSurfaceFormat:
    fmt = QSurfaceFormat()
    fmt.setVersion(3, 3)
    fmt.setProfile(QSurfaceFormat.OpenGLContextProfile.CoreProfile)
    fmt.setDepthBufferSize(0)
    fmt.setStencilBufferSize(0)
    fmt.setSwapInterval(0)
    return fmt


def prepare():
    """Before any window exists: windows made from now on present without waiting for the screen's refresh. (A window that holds a graphics-card picture
    otherwise waits for the refresh inside every paint, which also delays the mouse and keyboard.)"""
    if not os.environ.get("KASA_MIRROR_NO_GPU"):
        QSurfaceFormat.setDefaultFormat(_surface_format())


def _probe() -> bool:
    try:
        ctx = QOpenGLContext()
        ctx.setFormat(_surface_format())
        if not ctx.create():
            return False
        surface = QOffscreenSurface()
        surface.setFormat(ctx.format())
        surface.create()
        if not ctx.makeCurrent(surface):
            return False
        try:
            gl = QOpenGLFunctions_3_3_Core()
            if not gl.initializeOpenGLFunctions():
                return False
            for source in (H_PASS, V_PASS, HALF_PASS, CHROMA_HALF):
                prog = QOpenGLShaderProgram()
                if not (prog.addShaderFromSourceCode(QOpenGLShader.ShaderTypeBit.Vertex, VERTEX)
                        and prog.addShaderFromSourceCode(QOpenGLShader.ShaderTypeBit.Fragment, source) and prog.link()):
                    return False
            return True
        finally:
            ctx.doneCurrent()
    except Exception:
        return False


class WindowAnchor(QOpenGLWidget):
    """A graphics-card widget that is never shown. A window that gets its first graphics-card widget after it was shown is made again by Qt, and for a moment
    it is white (a flash when the first picture appears). One of these, put into the main window before the window is first shown, makes the window one
    that composes with the graphics card from the start, so the first picture comes without a flash."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setFormat(_surface_format())
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.hide()


class GlPicture(QOpenGLWidget):
    """Sits over the whole picture area of the canvas, ignores the mouse and the keyboard (they go to the canvas under it) and draws the picture."""
    failed = Signal(str)

    def __init__(self, canvas):
        super().__init__(canvas)
        self._canvas = canvas
        self._yuv = None
        self._uploaded = None
        self._gl: QOpenGLFunctions_3_3_Core | None = None
        self._ok = False
        self._textures: list[QOpenGLTexture] = []
        self._sets: list[list[QOpenGLTexture]] = [[], []]
        self._flip = 0
        self._tex_size = (0, 0)
        self._fbos: dict[str, QOpenGLFramebufferObject] = {}
        self._tables: dict[tuple, tuple] = {}              # (source size, shown size) -> the two weight textures
        self._progs: dict[str, QOpenGLShaderProgram] = {}
        self._vao: QOpenGLVertexArrayObject | None = None
        self.last_error = ""
        self._last_update = 0.0
        self.timing: dict | None = None                     # tests only: milliseconds spent in each step of one picture
        self._t0 = 0.0
        self.setFormat(_surface_format())
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setUpdateBehavior(QOpenGLWidget.UpdateBehavior.NoPartialUpdate)

    # --- what to draw -------------------------------------------------------------------------

    def show_frame(self, yuv):
        self._yuv = yuv
        if resizing.preview:                                    # the window is invisible while the group preview shows it live: half the pictures are enough for Windows' live picture
            now = time.perf_counter()
            if now - self._last_update < 0.033:
                return
            self._last_update = now
        self.update()

    def clear(self):
        self._yuv = None
        self._uploaded = None

    @property
    def ready(self) -> bool:
        return self._ok

    # --- OpenGL -------------------------------------------------------------------------------

    def _release(self):
        """Forget every graphics object: they belong to a context that is gone or going (the tab moved to another window, the card was reset, the window closes). The next paint
        makes them again. Qt only frees a texture, a program or a buffer while its context is current: so when this runs from the context's `aboutToBeDestroyed` (where nothing is
        current) the widget's context is made current first, as Qt's own documentation asks, and every object is let go of there. Objects left over for the end of the program
        were freed after the graphics driver was gone, which could crash the program on exit."""
        ctx = self.context()
        made = False
        if ctx is not None and QOpenGLContext.currentContext() is not ctx and (self._sets[0] or self._sets[1] or self._tables or self._fbos or self._progs or self._vao is not None):
            try:
                self.makeCurrent()
                made = QOpenGLContext.currentContext() is ctx
            except Exception:
                made = False
        try:
            for t in self._sets[0] + self._sets[1]:
                try:
                    t.destroy()
                except Exception:
                    pass
            self._sets = [[], []]
            for pair in self._tables.values():
                for t in pair:
                    try:
                        t.destroy()
                    except Exception:
                        pass
            self._textures = []
            self._tables = {}
            self._fbos = {}
            self._progs = {}
            if self._vao is not None:
                try:
                    self._vao.destroy()
                except Exception:
                    pass
            self._vao = None
        finally:
            if made:
                self.doneCurrent()
        self._tex_size = (0, 0)
        self._uploaded = None
        self._ok = False

    def dispose(self):
        """The picture is going away (its tab or window closes, the card path is dropped, the program ends): every graphics object is freed NOW, while this widget's own context is
        current. Left to the garbage collector they were freed at some later moment, inside the paint of another widget, with that widget's context current: a graphics object
        must be freed in the context it was made in, and on some graphics drivers (seen here with several pictures opened and closed) freeing it in another one crashes the program."""
        self._yuv = None
        self._release()

    def initializeGL(self):
        self._release()                         # called again when the tab moves to another window: a new context, so everything is made again
        ctx = self.context()
        if ctx is not None:
            ctx.aboutToBeDestroyed.connect(self._release)
        try:
            gl = QOpenGLFunctions_3_3_Core()
            if not gl.initializeOpenGLFunctions():
                raise RuntimeError("OpenGL 3.3 functions")
            self._gl = gl
            for name, source in (("h", H_PASS), ("v", V_PASS), ("half", HALF_PASS), ("chalf", CHROMA_HALF)):
                prog = QOpenGLShaderProgram()
                if not (prog.addShaderFromSourceCode(QOpenGLShader.ShaderTypeBit.Vertex, VERTEX)
                        and prog.addShaderFromSourceCode(QOpenGLShader.ShaderTypeBit.Fragment, source) and prog.link()):
                    raise RuntimeError(f"shader {name}: {prog.log()[:120]}")
                self._progs[name] = prog
            quick = QOpenGLShaderProgram()                  # (the drag filter is only a help: without it the full filter draws every step)
            if quick.addShaderFromSourceCode(QOpenGLShader.ShaderTypeBit.Vertex, VERTEX) and quick.addShaderFromSourceCode(QOpenGLShader.ShaderTypeBit.Fragment, Q_PASS) and quick.link():
                self._progs["quick"] = quick
            self._vao = QOpenGLVertexArrayObject()
            self._vao.create()
            resizing.changed.connect(self._resizing_changed)
            self._ok = True
        except Exception as e:
            self._fail(str(e))

    def _resizing_changed(self, _on: bool):
        if self._ok and self.isVisible():
            self.update()                                   # an edge was let go: the picture is drawn again with the full filter

    def _fail(self, why: str):
        self._ok = False
        self.last_error = why
        self.failed.emit(why)

    def paintGL(self):
        if not self._ok or self._gl is None:
            return
        try:
            self._draw()
        except Exception as e:
            self._fail(str(e))

    def _plane_textures(self, yuv):
        sizes = [(p[2], p[3]) for p in yuv.planes]
        layout = (yuv.width, yuv.height, yuv.nv12)
        if self._tex_size != layout or len(self._sets[0]) != len(yuv.planes):
            self._sets = [[], []]
            for texset in self._sets[:TEXTURE_SETS]:       # two sets (upload into one while the card reads the other) or one
                for n, (w, h) in enumerate(sizes):
                    t = QOpenGLTexture(QOpenGLTexture.Target.Target2D)
                    t.setFormat(QOpenGLTexture.TextureFormat.RG8_UNorm if (yuv.nv12 and n == 1) else QOpenGLTexture.TextureFormat.R8_UNorm)
                    t.setSize(w, h)
                    t.setMipLevels(1)
                    t.allocateStorage()
                    t.setMinMagFilters(QOpenGLTexture.Filter.Linear, QOpenGLTexture.Filter.Linear)      # (the planes are also read bilinearly)
                    t.setWrapMode(QOpenGLTexture.WrapMode.ClampToEdge)
                    texset.append(t)
            self._tex_size = layout
            self._uploaded = None
            self._flip = 0
        if self._uploaded is not yuv:
            if TEXTURE_SETS > 1:
                self._flip ^= 1
            self._textures = self._sets[self._flip]
            for n, (t, (addr, stride, w, h)) in enumerate(zip(self._textures, yuv.planes)):
                two = yuv.nv12 and n == 1
                opt = QOpenGLPixelTransferOptions()
                opt.setAlignment(1)
                opt.setRowLength(stride // 2 if two else stride)
                buf = memoryview((ctypes.c_ubyte * (stride * h)).from_address(addr))
                t.setData(0, 0, 0, w, h, 1, 0, QOpenGLTexture.PixelFormat.RG if two else QOpenGLTexture.PixelFormat.Red,
                          QOpenGLTexture.PixelType.UInt8, buf, opt)
            self._uploaded = yuv
        else:
            self._textures = self._sets[self._flip]

    def _table(self, src: int, dst: int, fold: bool = False):
        key = (src, dst, fold)
        t = self._tables.get(key)
        if t is None:
            if len(self._tables) > 24:
                self._tables.pop(next(iter(self._tables)))      # the oldest sizes go
            wbytes, fbytes, taps = weights(src, dst, fold)
            wt = QOpenGLTexture(QOpenGLTexture.Target.Target2D)
            wt.setFormat(QOpenGLTexture.TextureFormat.RGBA32F)
            wt.setSize(taps, dst)
            wt.setMipLevels(1)
            wt.allocateStorage()
            wt.setData(0, 0, 0, taps, dst, 1, 0, QOpenGLTexture.PixelFormat.RGBA, QOpenGLTexture.PixelType.Float32, wbytes)
            wt.setMinMagFilters(QOpenGLTexture.Filter.Nearest, QOpenGLTexture.Filter.Nearest)
            ft = QOpenGLTexture(QOpenGLTexture.Target.Target2D)
            ft.setFormat(QOpenGLTexture.TextureFormat.RG32F)
            ft.setSize(1, dst)
            ft.setMipLevels(1)
            ft.allocateStorage()
            ft.setData(0, 0, 0, 1, dst, 1, 0, QOpenGLTexture.PixelFormat.RG, QOpenGLTexture.PixelType.Float32, fbytes)
            ft.setMinMagFilters(QOpenGLTexture.Filter.Nearest, QOpenGLTexture.Filter.Nearest)
            t = self._tables[key] = (wt, ft)
        return t

    def _fbo(self, name: str, w: int, h: int, internal: int) -> QOpenGLFramebufferObject:
        f = self._fbos.get(name)
        if f is None or f.width() != w or f.height() != h:
            fmt = QOpenGLFramebufferObjectFormat()
            fmt.setInternalTextureFormat(internal)
            f = QOpenGLFramebufferObject(w, h, fmt)
            if not f.isValid():
                raise RuntimeError(f"framebuffer {name} {w}x{h}")
            gl = self._gl
            gl.glBindTexture(_GL_TEXTURE_2D, f.texture())
            gl.glTexParameteri(_GL_TEXTURE_2D, 0x2801, 0x2601)         # minifying filter: linear
            gl.glTexParameteri(_GL_TEXTURE_2D, 0x2800, 0x2601)         # magnifying filter: linear
            gl.glTexParameteri(_GL_TEXTURE_2D, 0x2802, 0x812F)         # edges repeated
            gl.glTexParameteri(_GL_TEXTURE_2D, 0x2803, 0x812F)
            self._fbos[name] = f
        return f

    def _tick(self, label: str):
        if self.timing is not None:
            self._gl.glFinish()
            now = time.perf_counter()
            self.timing[label] = self.timing.get(label, 0.0) + (now - self._t0) * 1000
            self._t0 = now

    def _u(self, prog, name: str, *values):
        """Sets a uniform: whole numbers as integers, others as floats (the program must be the one bound now)."""
        loc = prog.uniformLocation(name)
        gl = self._gl
        if all(isinstance(v, int) and not isinstance(v, bool) for v in values):
            {1: gl.glUniform1i, 2: gl.glUniform2i, 3: gl.glUniform3i}[len(values)](loc, *values)
        else:
            {1: gl.glUniform1f, 2: gl.glUniform2f, 3: gl.glUniform3f}[len(values)](loc, *[float(v) for v in values])

    def _pass(self, prog, fbo, w, h):
        gl = self._gl
        fbo.bind()
        gl.glViewport(0, 0, w, h)
        prog.bind()

    def _draw(self):
        gl = self._gl
        c = self._canvas
        dpr = self.devicePixelRatioF()
        ww, wh = round(self.width() * dpr), round(self.height() * dpr)
        placement, _dpr = c.gl_placement()
        bg = QColor(looks.picture_ground or "#0c0c0e")          # the surround of the picture (the theme's own when it names one)
        target = self.defaultFramebufferObject()
        yuv = self._yuv
        gl.glDisable(_GL_SCISSOR_TEST)
        gl.glDisable(_GL_BLEND)
        if yuv is not None and placement is not None:
            rotation = c.view_rotation
            shown_w, shown_h = int(placement.width), int(placement.height)
            tw, th = (shown_w, shown_h) if rotation % 180 == 0 else (shown_h, shown_w)
            if tw * th > MAX_PIXELS or tw < 1 or th < 1:
                raise RuntimeError("picture too big for the graphics card path")
            self._t0 = time.perf_counter()
            self._plane_textures(yuv)
            self._tick("upload")
            sw, sh = yuv.width, yuv.height
            vao = self._vao
            vao.bind()
            if resizing.active and "quick" in self._progs:
                q = self._progs["quick"]
                gl.glBindFramebuffer(_GL_FRAMEBUFFER, target)
                gl.glViewport(0, 0, ww, wh)
                q.bind()
                for unit, tex in enumerate(self._textures[:3]):
                    gl.glActiveTexture(0x84C0 + unit)
                    tex.bind(unit)
                self._u(q, "planeY", 0)
                self._u(q, "planeU", 1)
                self._u(q, "planeV", 2 if len(self._textures) > 2 else 1)
                self._u(q, "interleaved", 1 if yuv.nv12 else 0)
                self._u(q, "origin", float(round(placement.x)), float(round(placement.y)))
                self._u(q, "shown", float(shown_w), float(shown_h))
                self._u(q, "widget", float(ww), float(wh))
                self._u(q, "rotation", int(rotation) % 360)
                self._u(q, "background", bg.redF(), bg.greenF(), bg.blueF())
                gl.glDrawArrays(_GL_TRIANGLE_STRIP, 0, 4)
                q.release()
                vao.release()
                gl.glActiveTexture(0x84C0)
                p = QPainter(self)
                c.paint_overlays(p, placement, dpr, drawn=True)
                p.end()
                self._tick("quick")
                return
            # 0. a big reduction: the luma plane is halved first (see HALF_PASS)
            ysrc, ysw, ysh = self._textures[0], sw, sh
            if sw / tw >= PREHALF and sh / th >= PREHALF:
                ysw, ysh = (sw + 1) // 2, (sh + 1) // 2
                half = self._fbo("half", ysw, ysh, _GL_R16F)
                hp = self._progs["half"]
                self._pass(hp, half, ysw, ysh)
                self._textures[0].bind(0)
                self._u(hp, "src", 0)
                gl.glDrawArrays(_GL_TRIANGLE_STRIP, 0, 4)
                gl.glActiveTexture(0x84C0)
                ysrc = None
            self._tick("half")
            # 1. Y, horizontally
            cw, chh = yuv.planes[1][2], yuv.planes[1][3]
            wy, fy = self._table(sw, tw, True) if ysrc is None else self._table(ysw, tw)
            midy = self._fbo("midy", tw, ysh, _GL_R16F)
            p = self._progs["h"]
            self._pass(p, midy, tw, ysh)
            if ysrc is not None:
                ysrc.bind(0)
            else:
                gl.glActiveTexture(0x84C0)
                gl.glBindTexture(_GL_TEXTURE_2D, half.texture())
            wy.bind(2)
            fy.bind(3)
            self._u(p, "plane", 0)
            self._u(p, "plane2", 0)
            self._u(p, "wtab", 2)
            self._u(p, "ftab", 3)
            self._u(p, "channels", 1)
            gl.glDrawArrays(_GL_TRIANGLE_STRIP, 0, 4)
            self._tick("Y horizontal")
            # 2. U and V, horizontally (the chroma planes are half the size; a big reduction averages them 2 x 2 first)
            csw, csh = cw, chh
            self._textures[1].bind(0)
            self._textures[1 if yuv.nv12 else 2].bind(1)
            csrc = None
            if cw / tw >= PREHALF_CHROMA and chh / th >= PREHALF_CHROMA:
                csw, csh = (cw + 1) // 2, (chh + 1) // 2
                chalf = self._fbo("chalf", csw, csh, _GL_RG16F)
                cp = self._progs["chalf"]
                self._pass(cp, chalf, csw, csh)
                self._u(cp, "u", 0)
                self._u(cp, "v", 1)
                self._u(cp, "interleaved", 1 if yuv.nv12 else 0)
                gl.glDrawArrays(_GL_TRIANGLE_STRIP, 0, 4)
                csrc = chalf
            wc, fc = self._table(cw, tw, True) if csrc is not None else self._table(csw, tw)
            midc = self._fbo("midc", tw, csh, _GL_RG16F)
            self._pass(p, midc, tw, csh)
            wc.bind(2)
            fc.bind(3)
            if csrc is None and yuv.nv12:
                self._textures[1].bind(0)
                self._u(p, "plane", 0)
                self._u(p, "plane2", 0)
                self._u(p, "channels", 3)          # 3: the two channels are the red and green of one texture
            elif csrc is None:
                self._textures[1].bind(0)
                self._textures[2].bind(1)
                self._u(p, "plane", 0)
                self._u(p, "plane2", 1)
                self._u(p, "channels", 2)
            else:
                gl.glActiveTexture(0x84C0)
                gl.glBindTexture(_GL_TEXTURE_2D, csrc.texture())
                self._u(p, "plane", 0)
                self._u(p, "plane2", 0)
                self._u(p, "channels", 3)          # 3: the two channels are the red and green of one texture
            self._u(p, "wtab", 2)
            self._u(p, "ftab", 3)
            gl.glDrawArrays(_GL_TRIANGLE_STRIP, 0, 4)
            # 3. vertically, and the colour conversion
            wvy, fvy = self._table(sh, th, True) if ysrc is None else self._table(ysh, th)
            wvc, fvc = self._table(chh, th, True) if csrc is not None else self._table(csh, th)
            v = self._progs["v"]
            gl.glBindFramebuffer(_GL_FRAMEBUFFER, target)
            gl.glViewport(0, 0, ww, wh)
            v.bind()
            gl.glActiveTexture(0x84C0)
            gl.glBindTexture(_GL_TEXTURE_2D, midy.texture())
            gl.glActiveTexture(0x84C1)
            gl.glBindTexture(_GL_TEXTURE_2D, midc.texture())
            wvy.bind(2)
            fvy.bind(3)
            wvc.bind(4)
            fvc.bind(5)
            self._u(v, "midY", 0)
            self._u(v, "midUV", 1)
            self._u(v, "wtabY", 2)
            self._u(v, "ftabY", 3)
            self._u(v, "wtabC", 4)
            self._u(v, "ftabC", 5)
            self._u(v, "origin", float(round(placement.x)), float(round(placement.y)))
            self._u(v, "shown", float(shown_w), float(shown_h))
            self._u(v, "widget", float(ww), float(wh))
            self._u(v, "rotation", int(rotation) % 360)
            self._u(v, "background", bg.redF(), bg.greenF(), bg.blueF())
            gl.glDrawArrays(_GL_TRIANGLE_STRIP, 0, 4)
            v.release()
            vao.release()
            self._tick("vertical+colour+placement")
        else:
            gl.glBindFramebuffer(_GL_FRAMEBUFFER, target)
            gl.glViewport(0, 0, ww, wh)
            gl.glClearColor(bg.redF(), bg.greenF(), bg.blueF(), 1.0)
            gl.glClear(0x4000)
        # what the canvas paints over the picture (the scroll bars, the "connecting / lost" veil and words)
        p = QPainter(self)
        c.paint_overlays(p, placement, dpr, drawn=yuv is not None)
        p.end()
        self._tick("overlays")
