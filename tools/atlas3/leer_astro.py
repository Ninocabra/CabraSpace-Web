"""
Reads the images fichas.py can take as a source, as float arrays 0..1 (h, w) or (h, w, 3):
  - PixInsight masters (.xisf, uncompressed, Float32 or UInt16),
  - uncompressed 8/16-bit TIFF (Pillow cannot open 16-bit RGB),
  - anything else through Pillow (JPG, PNG, WebP).
Read only: it never writes next to a source.
"""
import re
import struct

import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None


def _xisf(path):
    with open(path, "rb") as f:
        if f.read(8) != b"XISF0100":
            raise ValueError(f"no es un XISF: {path}")
        n = struct.unpack("<I", f.read(4))[0]
        f.read(4)
        head = f.read(n).decode("utf-8", "replace")
        tag = re.search(r"<Image\b[^>]*>", head).group(0)
        at = dict(re.findall(r'(\w+)="([^"]*)"', tag))
        if "compression" in at:
            raise ValueError(f"XISF comprimido, no soportado: {path}")
        w, h, c = map(int, at["geometry"].split(":"))
        kind = {"Float32": ("<f4", 1.0), "UInt16": ("<u2", 65535.0)}[at["sampleFormat"]]
        _, pos, size = at["location"].split(":")
        f.seek(int(pos))
        a = np.frombuffer(f.read(int(size)), kind[0]).astype(np.float32) / kind[1]
    a = a.reshape(c, h, w)
    return a[0] if c == 1 else np.moveaxis(a[:3], 0, 2)


def _tiff(path):
    """Uncompressed, chunky, 8 or 16 bits; None if it is anything else (Pillow tries then)."""
    with open(path, "rb") as f:
        order = {b"II": "<", b"MM": ">"}[f.read(2)]
        f.read(2)
        f.seek(struct.unpack(order + "I", f.read(4))[0])
        tags = {}
        entries = [f.read(12) for _ in range(struct.unpack(order + "H", f.read(2))[0])]
        for e in entries:
            tag, typ, cnt = struct.unpack(order + "HHI", e[:8])
            fmt = {3: "H", 4: "I"}.get(typ)
            if not fmt:
                continue
            size = struct.calcsize(fmt) * cnt
            if size <= 4:
                raw = e[8:8 + size]
            else:
                f.seek(struct.unpack(order + "I", e[8:12])[0])
                raw = f.read(size)
            tags[tag] = struct.unpack(order + fmt * cnt, raw)
        bits, comp = tags.get(258, (1,))[0], tags.get(259, (1,))[0]
        planar, spp = tags.get(284, (1,))[0], tags.get(277, (1,))[0]
        if comp != 1 or bits not in (8, 16) or (planar != 1 and spp > 1) or tags.get(317, (1,))[0] != 1 or 273 not in tags:
            return None
        w, h = tags[256][0], tags[257][0]
        buf = bytearray()
        for off, n in zip(tags[273], tags[279]):
            f.seek(off)
            buf += f.read(n)
    a = np.frombuffer(bytes(buf), order + ("u2" if bits == 16 else "u1"), w * h * spp).astype(np.float32) / (65535 if bits == 16 else 255)
    a = a.reshape(h, w, spp)
    return a[..., 0] if spp < 3 else a[..., :3]


def leer(path):
    low = path.lower()
    if low.endswith(".xisf"):
        return _xisf(path)
    if low.endswith((".tif", ".tiff")):
        a = _tiff(path)
        if a is not None:
            return a
    im = Image.open(path)
    im = im.convert("L" if im.mode in ("L", "1") else "RGB")
    return np.asarray(im, np.float32) / 255
