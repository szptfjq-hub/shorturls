# -*- coding: utf-8 -*-
"""hermes18 icon generator (pure stdlib: zlib PNG + PNG-in-ICO, no Pillow).
Glyph: indigo->violet gradient rounded square + white chain link (short links).
Writes: favicon.{png,ico} + icon.{png,ico} into this project dir.
Usage: <venv python> make_icons.py"""
import math
import os
import struct
import zlib

SS = 4  # supersample factor
SIZES = [16, 32, 48, 256]
OUT = os.path.dirname(os.path.abspath(__file__))


def png_bytes(w, h, rgba):
    raw = b"".join(b"\x00" + rgba[y * w * 4:(y + 1) * w * 4] for y in range(h))

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def ico_bytes(images):
    """PNG-in-ICO: ICONDIR + ICONDIRENTRY per size (256 -> 0) + PNG blobs."""
    out = struct.pack("<HHH", 0, 1, len(images))
    offset = 6 + 16 * len(images)
    entries = b""
    blobs = b""
    for size, blob in images:
        wh = 0 if size >= 256 else size
        entries += struct.pack("<BBBBHHII", wh, wh, 0, 0, 1, 32, len(blob), offset)
        blobs += blob
        offset += len(blob)
    return out + entries + blobs


def rr_sd(x, y, cx, cy, hw, hh, rad):
    """rounded-rect SDF (negative inside)."""
    qx = abs(x - cx) - (hw - rad)
    qy = abs(y - cy) - (hh - rad)
    return math.hypot(max(qx, 0.0), max(qy, 0.0)) + min(max(qx, qy), 0.0) - rad


def bg(fx, fy):
    """indigo->violet gradient rounded-square backdrop, (r,g,b,a255)."""
    t = (fx + fy) / 2.0
    r = 91 + (155 - 91) * t
    g = 108 + (91 - 108) * t
    sd = rr_sd(fx, fy, 0.5, 0.5, 0.5, 0.5, 0.22)
    return (int(r), int(g), 255, 255 if sd <= 0 else 0)


ANG = math.radians(45)
AX, AY = math.cos(ANG), math.sin(ANG)


def _band(fx, fy, cx, cy):
    """signed band SDF of one stadium-shaped chain link around (cx,cy)."""
    dx, dy = fx - cx, fy - cy
    qx = dx * AX + dy * AY
    qy = -dx * AY + dy * AX
    sd = rr_sd(qx, qy, 0.0, 0.0, 0.21, 0.10, 0.10)
    return abs(sd) - 0.052


def chain(fx, fy):
    base = bg(fx, fy)
    if base[3] == 0:
        return base
    # two links end-to-end along the diagonal, half-overlapping
    off = 0.105
    b1 = _band(fx, fy, 0.5 - off * AX, 0.5 + off * AY)
    b2 = _band(fx, fy, 0.5 + off * AX, 0.5 - off * AY)
    if b1 <= 0 or b2 <= 0:
        return (255, 255, 255, 255)
    return base


def render(size, glyph):
    """supersampled render + box downsample -> RGBA bytes."""
    n = size * SS
    px = bytearray(n * n * 4)
    for y in range(n):
        fy = (y + 0.5) / n
        for x in range(n):
            fx = (x + 0.5) / n
            r, g, b, a = glyph(fx, fy)
            i = (y * n + x) * 4
            px[i] = r
            px[i + 1] = g
            px[i + 2] = b
            px[i + 3] = a
    out = bytearray(size * size * 4)
    for y in range(size):
        for x in range(size):
            sr = sg = sb = sa = 0
            for dy in range(SS):
                row = (y * SS + dy) * n
                for dx in range(SS):
                    i = (row + x * SS + dx) * 4
                    a = px[i + 3]
                    sr += px[i] * a
                    sg += px[i + 1] * a
                    sb += px[i + 2] * a
                    sa += a
            o = (y * size + x) * 4
            if sa:
                out[o] = sr // sa
                out[o + 1] = sg // sa
                out[o + 2] = sb // sa
            out[o + 3] = sa // (SS * SS)
    return bytes(out)


png256 = render(256, chain)
imgs = [(s, png_bytes(s, s, render(s, chain))) for s in SIZES]

open(os.path.join(OUT, "favicon.png"), "wb").write(png_bytes(256, 256, png256))
open(os.path.join(OUT, "favicon.ico"), "wb").write(ico_bytes(imgs))
open(os.path.join(OUT, "icon.png"), "wb").write(png_bytes(256, 256, png256))
open(os.path.join(OUT, "icon.ico"), "wb").write(ico_bytes(imgs))
print("written: favicon.{png,ico} + icon.{png,ico} ->", OUT)
