#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
lsbin.py — primitif stream biner LostSaga (dipakai parse_skl / parse_msh / parse_cms).

Semua tipe di bawah ini OBSERVED dari loader di `io3dengine.dll` (REA/Ghidra
read-only), bukan tebakan:

  `ioBinaryStream::Read   (dst, n)`   — n byte mentah, little-endian
  `ioBinaryStream::ReadString(dst)`   — uint32 length-prefix + payload TANPA null
                                        (@ 0x145d40: Read(&len,4) lalu Read(dst,len))

Catatan urutan: tiap loader `io*Manager::LoadFile*` MEMBACA magic 4 byte sendiri
(sebelum/bersamaan dengan `Is*File`), jadi offset 0 selalu `MAGI\\0`.
"""

import math
import struct

MAGIC_NUL = b"\x00"


class Truncated(Exception):
    """Stream habis sebelum struktur selesai — jangan diam-diam lanjut."""


class BinReader(object):
    def __init__(self, path):
        with open(path, "rb") as fh:
            self.buf = fh.read()
        self.path = str(path)
        self.size = len(self.buf)
        self.off = 0

    # ---- primitif ----
    def _need(self, n):
        if self.off + n > self.size:
            raise Truncated("perlu %d B di off %d (size %d)"
                            % (n, self.off, self.size))

    def raw(self, n):
        self._need(n)
        b = self.buf[self.off:self.off + n]
        self.off += n
        return b

    def u8(self):
        self._need(1)
        v = self.buf[self.off]
        self.off += 1
        return v

    def u16(self):
        self._need(2)
        v = struct.unpack_from("<H", self.buf, self.off)[0]
        self.off += 2
        return v

    def u32(self):
        self._need(4)
        v = struct.unpack_from("<I", self.buf, self.off)[0]
        self.off += 4
        return v

    def i32(self):
        self._need(4)
        v = struct.unpack_from("<i", self.buf, self.off)[0]
        self.off += 4
        return v

    def f32(self):
        self._need(4)
        v = struct.unpack_from("<f", self.buf, self.off)[0]
        self.off += 4
        return v

    def i32_as_float(self):
        """Field yang Ghidra tipiskan int32 tapi isinya float (mis. track weight)."""
        v = self.i32()
        return struct.unpack("<f", struct.pack("<I", v & 0xFFFFFFFF))[0]

    def vec3(self):
        self._need(12)
        v = struct.unpack_from("<3f", self.buf, self.off)
        self.off += 12
        return [v[0], v[1], v[2]]

    def vec2(self):
        self._need(8)
        v = struct.unpack_from("<2f", self.buf, self.off)
        self.off += 8
        return [v[0], v[1]]

    def quat(self):
        """D3DXQUATERNION = 4 x float32, urutan memori x,y,z,w."""
        self._need(16)
        v = struct.unpack_from("<4f", self.buf, self.off)
        self.off += 16
        return [v[0], v[1], v[2], v[3]]

    def mat4(self):
        """D3DXMATRIX = 16 x float32, row-major 4x4 (64 B)."""
        self._need(64)
        v = struct.unpack_from("<16f", self.buf, self.off)
        self.off += 64
        return [list(v[r * 4:r * 4 + 4]) for r in range(4)]

    def cstr(self):
        """ReadString: uint32 length-prefix + payload."""
        n = self.u32()
        b = self.raw(n)
        try:
            return b.decode("utf-8"), n
        except UnicodeDecodeError:
            return b.decode("cp949", "replace"), n

    def name(self):
        return self.cstr()[0]

    def magic(self):
        self.off = 0
        return self.raw(4)

    def eof(self):
        return {"end_offset": self.off, "file_size": self.size,
                "residual": self.size - self.off,
                "exact": self.off == self.size}


def finite(vals):
    """True jika semua angka finit (cek NaN/inf untuk sanity mesh)."""
    def walk(v):
        if isinstance(v, (list, tuple)):
            return all(walk(x) for x in v)
        if isinstance(v, float):
            return math.isfinite(v)
        return True
    return walk(vals)


def norm3(v):
    return math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])


def norm4(v):
    return math.sqrt(sum(x * x for x in v))