#!/usr/bin/env python3
"""
convert_dds_to_png.py — Fase 3: tekstur korpus REA → PNG untuk Unity.

Mengapa perlu: Unity hanya bisa meng-*import* tekstur yang berada DI dalam
`Assets/`. Korpus REA (86.243 file) hidup di luar itu (`LS_RESEARCH_PATH`), dan
aturan anti-freeze a684 §3 melarang menyalin semuanya (1,5 GiB). Jadi tekstur
dikonversi satu-per-satu ke folder cache yang di-`gitignore`.

Format `.dds` yang TERAMATI di korpus (1.500 sampel, header DDS standar,
fourCC pada offset 84 — BUKAN 76; lihat laporan di bawah):

    DXT1 780 · DXT5 451 · DXT3 189 · tak-termampatkan bc=65 (A8R8G8B8) 74
    bc=64 2 · DX10 1 · rusak 3

Ukuran umum: 512×512, 128×128, 256×256, 64×64, 1024×1024.

PNG ditulis tangan (zlib + CRC32) supaya tidak butuh PIL/numpy.

Pakai:
    python -I tools/convert_dds_to_png.py --from-catalog      # tekstur hero+belt gear
    python -I tools/convert_dds_to_png.py --stem knight_body  # satu
    python -I tools/convert_dds_to_png.py --from-catalog --dry-run

Environment:
    LS_RESEARCH_PATH   default C:\\Users\\US3R\\rea-work
"""

from __future__ import annotations

import argparse
import collections
import glob
import json
import os
import struct
import sys
import zlib

try:
    from PIL import Image          # Pillow 10.3.0 tersedia di mesin ini
except ImportError:                # pragma: no cover
    Image = None

# Diisi dds_to_png() bila Pillow menolak sebuah .dds (header dwSize != 124).
# Decay: mode "auto" jatuh ke decoder tangan, mode "pil" raise.
PIL_FAILS = []

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))

LS_ROOT = os.environ.get("LS_RESEARCH_PATH") or r"C:\Users\US3R\rea-work"
CAT = os.path.join(LS_ROOT, "parsed", "catalog")
EXTRACTED = os.path.join(LS_ROOT, "extracted")

# Folder cache. DI DALAM Assets/ supaya importer Unity melihatnya, tapi
# di-gitignore -- ini cache, bukan sumber.
CACHE = os.path.join(ROOT, "game", "Assets", "NexusCache", "ls-assets")


# --------------------------------------------------------------------------- #
# pembaca .dds
# --------------------------------------------------------------------------- #

class Dds(object):
    """Header + payload .dds. Offsets mengikuti DDS_HEADER 124 byte standar."""

    def __init__(self, path):
        self.path = path
        with open(path, "rb") as fh:
            self.buf = fh.read()
        b = self.buf
        if len(b) < 128 or b[:4] != b"DDS ":
            raise ValueError("bukan DDS (magic %r)" % b[:4])
        self.size = struct.unpack_from("<I", b, 4)[0]
        self.flags = struct.unpack_from("<I", b, 8)[0]
        self.height = struct.unpack_from("<I", b, 12)[0]
        self.width = struct.unpack_from("<I", b, 16)[0]
        self.linear = struct.unpack_from("<I", b, 20)[0]
        self.mips = struct.unpack_from("<I", b, 24)[0]
        # OBSERVED: fourCC ada di offset 84, bukan 76 (offset 76 = 32, 80 = flag).
        self.fourcc = b[84:88]
        self.bitcount = struct.unpack_from("<I", b, 80)[0]
        self.data_off = 128
        if self.fourcc == b"DX10":
            self.dxgi = struct.unpack_from("<I", b, 96)[0]
        else:
            self.dxgi = None

    @property
    def fmt(self):
        f = self.fourcc
        if f == b"DXT1":
            return "DXT1"
        if f == b"DXT3":
            return "DXT3"
        if f == b"DXT5":
            return "DXT5"
        if f == b"DX10":
            return "DX10:%d" % (self.dxgi or 0)
        if f[:1] == b"\x00":
            return "RGB%d" % self.bitcount
        return "UNKNOWN:%r" % f


# --- DXT1 ------------------------------------------------------------------ #

# --- Verifikasi decoder (Request D butir 3, diukur 2026-12-22) -------------- #
# Method: decoder tangan vs Pillow 10.3.0, PER-BLOK, in-memory (tanpa round-trip
# PNG, supaya artefak basi di tools/_dxt/ tidak ikut dibandingkan).
DECODER_CHECK = {
    "date": "2026-12-22",
    "pillow": "10.3.0",
    "samples": {
        "DXT1_00.dds_64x64": {
            "diff": "0/4096 piksel (0.000%)", "verdict": "identik"},
        "DXT3_2013santa_sled_512x512": {
            "diff": "0/262144 piksel (0.000%)",
            "verdict": "identik SETELAH green rounding diperbaiki "
                       "(sebelumnya 55,5% piksel, delta maksimum 2)"},
        "DXT5_2013santa_weapon_512x512": {
            "diff": "24/16384 blok",
            "verdict": "beda HANYA di cabang a0<=a1 && a0!=a1"},
    },
    "dxt5_census": {
        "files": 153, "blocks": 2199552,
        "blocks_a0_le_a1_and_neq": 243963,
        "blocks_actually_differing": 31267,
        "pct_of_blocks": 1.4215,
        "pixels_differing": 96158,
        "worst_alpha_delta": 153,
    },
    "fixes_applied": [
        "decode_block(): DXT3/DXT5 -> warna dari off+8, alpha dari off (sebelumnya terbalik)",
        "decode_dxt5_alphas(): tabel a0>a1 jadi 8 entri penuh (tanpa 0 dan 255)",
        "_c565_to_rgb888(): hijau (g<<2)|(g>>4), bukan (g<<2)|(g>>5)",
    ],
    "authority": "Pillow (default). Decoder tangan tetap ada via --decoder manual.",
    "known_divergence": (
        "Pillow membalik entri 2..5 tabel alpha DXT5 saat a0<=a1; tabel SGI/"
        "DirectX kanonik ada di decode_dxt5_alphas(). Dampak terukur: 1,42% blok "
        "DXT5, 96.158 piksel, delta alpha maksimum 153. Sengaja DIBIARKAN -- "
        "Pillow lebih cepat dan ikut menangani BC4/BC5/BC7/DX10."),
}


def _c565_to_rgb888(c):
    r = (c >> 11) & 0x1F
    g = (c >> 5) & 0x3F
    b = c & 0x1F
    # Ekspansi bit-replikasi.对于 hijau 6->8 bit pakai (g<<2)|(g>>4): mereplikasi
    # DUA bit teratas, mendekati nilai ideal g*255/63. Bentuk (g<<2)|(g>>5)
    # hanya mereplikasi satu bit dan meleset 1-2 level (terverifikasi pada
    # 2013santa_sled: c0.g=50 -> 201 vs 203 dari Pillow 10.3.0).
    return ((r << 3) | (r >> 2), (g << 2) | (g >> 4), (b << 3) | (b >> 2))


def decode_dxt1_block(buf, off):
    """4×4 piksel RGBA8. Mengembalikan list 16 (r,g,b,a)."""
    c0, c1 = struct.unpack_from("<2H", buf, off)
    bits = struct.unpack_from("<I", buf, off + 4)[0]
    a = _c565_to_rgb888(c0)
    b = _c565_to_rgb888(c1)
    out = []
    for i in range(16):
        sel = (bits >> (2 * i)) & 3
        if c0 > c1:                       # 4 warna
            if sel == 0:
                out.append((a[0], a[1], a[2], 255))
            elif sel == 1:
                out.append((b[0], b[1], b[2], 255))
            elif sel == 2:
                out.append(((2 * a[0] + b[0]) // 3, (2 * a[1] + b[1]) // 3,
                            (2 * a[2] + b[2]) // 3, 255))
            else:
                out.append(((a[0] + 2 * b[0]) // 3, (a[1] + 2 * b[1]) // 3,
                            (a[2] + 2 * b[2]) // 3, 255))
        else:                              # 3 warna + 1透明
            if sel == 0:
                out.append((a[0], a[1], a[2], 255))
            elif sel == 1:
                out.append((b[0], b[1], b[2], 255))
            elif sel == 2:
                out.append(((a[0] + b[0]) // 2, (a[1] + b[1]) // 2,
                            (a[2] + b[2]) // 2, 255))
            else:
                out.append((0, 0, 0, 0))
    return out


def decode_dxt3_alphas(buf, off):
    """4 × uint16, tiap word = 4 nibble alpha -> 16 alpha 0..255."""
    raw = struct.unpack_from("<4H", buf, off)
    out = []
    for v in raw:
        for shift in (0, 4, 8, 12):
            out.append(((v >> shift) & 0xF) * 17)
    return out


def decode_dxt5_alphas(buf, off):
    """
    a0,a1 (2 byte) + 48 bit = 16 selector 3-bit -> 16 alpha.

    Tabel 8 nilai (DELAPAN entri, bukan 6 + clamp):
      a0 >  a1 : [a0, a1, (6a0+a1)/7, (5a0+2a1)/7, (4a0+3a1)/7,
                   (3a0+4a1)/7, (2a0+5a1)/7, (a0+6a1)/7]
      a0 <= a1 : [a0, a1, (4a1+a0)/5, (3a1+2a0)/5,
                   (2a1+3a0)/5, (a1+4a0)/5, 0, 255]

    CATATAN DIVERGENSI (OBSERVED, diverifikasi per-blok pada 2013santa_weapon):
      tabel `a0 <= a1` di atas adalah tabel SGI/DirectX kanonik. Pillow 10.3.0
      membalik urutannya -- entri 2..5 menjadi
      [(a1+4a0)/5, (2a1+3a0)/5, (3a1+2a0)/5, (4a1+a0)/5].
      Hanya cabang `a0 <= a1` yang berbeda; `a0 > a1`, DXT1, dan DXT3 sepenuh.
      Decoder default tetap Pillow (lebih cepat + ikut menangani BC4/BC5/BC7/DX10);
      divergensi dicatat di tools/dds_report.json, bukan diam-diam.
    """
    a0, a1 = struct.unpack_from("<2B", buf, off)
    lo = struct.unpack_from("<I", buf, off + 2)[0]
    hi = struct.unpack_from("<H", buf, off + 6)[0]
    bits = lo | (hi << 32)
    if a0 > a1:
        tbl = [a0, a1,
               (6 * a0 + a1) // 7, (5 * a0 + 2 * a1) // 7,
               (4 * a0 + 3 * a1) // 7, (3 * a0 + 4 * a1) // 7,
               (2 * a0 + 5 * a1) // 7, (a0 + 6 * a1) // 7]
    else:
        tbl = [a0, a1, (4 * a1 + a0) // 5, (3 * a1 + 2 * a0) // 5,
               (2 * a1 + 3 * a0) // 5, (a1 + 4 * a0) // 5, 0, 255]
    n = len(tbl)
    out = []
    for i in range(16):
        sel = (bits >> (3 * i)) & 7
        out.append(tbl[sel] if sel < n else tbl[n - 1])
    return out


def decode_block(buf, off, fmt):
    """
    -> (16 RGB tuples, 16 alpha ints atau None).

    SUSUNAN BLOK DXT3/DXT5 (OBSERVED, sesuai spesifikasi DDS):
      byte  0..7   = blok ALPHA
      byte  8..15  = blok WARNA DXT1
    Jadi warna dibaca dari `off + 8`, alpha dari `off`. (Versi sebelumnya
    terbalik: warna dari `off`, alpha dari `off + 8`.)
    """
    if fmt == "DXT1":
        return decode_dxt1_block(buf, off), None
    if fmt == "DXT3":
        return decode_dxt1_block(buf, off + 8), decode_dxt3_alphas(buf, off)
    if fmt == "DXT5":
        return decode_dxt1_block(buf, off + 8), decode_dxt5_alphas(buf, off)
    return decode_dxt1_block(buf, off), None


def decode_rgb(buf, off, fmt, n):
    out = []
    for i in range(n):
        r, g, b, a = struct.unpack_from("<4B", buf, off + i * 4)
        out.append((r, g, b, a))
    return out


# --------------------------------------------------------------------------- #
# penulis PNG (tanpa PIL)
# --------------------------------------------------------------------------- #

_PNG_SIG = b"\x89PNG\r\n\x1a\n"


def _chunk(tag, data):
    # PNG: panjang chunk & CRC keduanya BIG-ENDIAN. (Bukan <I.)
    return (struct.pack(">I", len(data)) + tag + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))


def write_png(path, w, h, rgba_rows):
    """rgba_rows: list h baris, tiap baris = list w tupel (r,g,b,a)."""
    raw = bytearray()
    for row in rgba_rows:
        raw.append(0)                                  # filter type 0 (None)
        for (r, g, b, a) in row:
            raw += bytes((r & 0xFF, g & 0xFF, b & 0xFF, a & 0xFF))
    # IHDR: width, height (BIG-ENDIAN), depth, colour type 6 = RGBA
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    blob = (_PNG_SIG + _chunk(b"IHDR", ihdr)
            + _chunk(b"IDAT", zlib.compress(bytes(raw), 6))
            + _chunk(b"IEND", b""))
    tmp = path + ".tmp"
    with open(tmp, "wb") as fh:
        fh.write(blob)
    os.replace(tmp, path)


def dds_to_png(dds, out_path, decoder="auto"):
    """
    -> {"width","height","format","bytes","decoder"}

    `decoder`:
      auto   -- Pillow bila terimpor, kalau tidak decoder tangan
      pil    -- paksa Pillow (DXT1/DXT3/DXT5/uncompressed ditangani plugin DDS)
      manual -- decoder tangan di berkas ini (DXT1/DXT3/DXT5/RGB32 saja)
    """
    w, h = dds.width, dds.height

    if decoder in ("auto", "pil") and Image is not None:
        try:
            im = Image.open(dds.path)
            if im.mode != "RGBA":
                im = im.convert("RGBA")
            im.save(out_path, "PNG")
            return {"width": im.width, "height": im.height, "format": dds.fmt,
                    "bytes": os.path.getsize(out_path), "decoder": "pil"}
        except Exception as ex:
            # Plugin DDS Pillow hanya menerima dwSize == 124. Beberapa .dds korpus
            # tidak satisfy itu (OBSERVED: "Unsupported header size 24"). Mode
            # "auto" boleh jatuh ke decoder tangan; mode "pil" diminta keras,
            # jadi exception diteruskan.
            if decoder == "pil":
                raise
            PIL_FAILS.append((dds.path, "%s: %s" % (type(ex).__name__, ex)))

    grid = [[(0, 0, 0, 0)] * w for _ in range(h)]

    if dds.fmt in ("DXT1", "DXT3", "DXT5"):
        bpr = (w + 3) // 4
        bpp_block = 8 if dds.fmt == "DXT1" else 16
        off = dds.data_off
        for by in range(0, h, 4):
            for bx in range(bpr):
                px, al = decode_block(dds.buf, off, dds.fmt)
                off += bpp_block
                for i in range(16):
                    x = bx * 4 + (i % 4)
                    y = by + (i // 4)
                    if x < w and y < h:
                        grid[y][x] = (px[i][0], px[i][1], px[i][2],
                                      255 if al is None else al[i])
    else:
        px = decode_rgb(dds.buf, dds.data_off, dds.fmt, w * h)
        for y in range(h):
            row = px[y * w:(y + 1) * w]
            for x in range(w):
                grid[y][x] = row[x] if x < len(row) else (0, 0, 0, 0)

    write_png(out_path, w, h, grid)
    return {"width": w, "height": h, "format": dds.fmt,
            "bytes": os.path.getsize(out_path), "decoder": "manual"}


# --------------------------------------------------------------------------- #
# resolusi tekstur dari katalog hero
# --------------------------------------------------------------------------- #

_DDS_INDEX = None


def dds_index():
    """
    stem(.dds, lower) -> path absolut. Di-bangun SEKALI.

    Tanpa indeks ini, `texture_candidates` melakukan os.walk penuh (86.243
    file) per stem -- 1.196 stem berarti 1.196 walk.
    """
    global _DDS_INDEX
    if _DDS_INDEX is not None:
        return _DDS_INDEX
    idx = {}
    for base in ("rs", "map"):
        root = os.path.join(EXTRACTED, base)
        for dirpath, _d, files in os.walk(root):
            for fn in files:
                if fn.lower().endswith(".dds"):
                    stem = fn[:-4].lower()
                    idx.setdefault(stem, os.path.join(dirpath, fn))
    _DDS_INDEX = idx
    return idx


def texture_candidates(stem):
    """Semua lokasi `<stem>.dds` di bawah extracted/ (rs lalu map)."""
    idx = dds_index()
    hit = idx.get((stem or "").lower())
    return [hit] if hit else []


def material_texture(mesh_rel):
    """
    `<stem>.msh` -> `<stem>.txt` (material) -> nama tekstur pertama.

    Material LS menyebut tekstur dengan baris `texture <nama>.dds` di dalam
    blok `texture_unit` (OBSERVED di knight_body.txt).
    """
    if not mesh_rel:
        return None
    stem = os.path.splitext(os.path.basename(mesh_rel))[0]
    for base in ("rs", "map"):
        for sub in ("resource/material", "resource"):
            p = os.path.join(EXTRACTED, base, sub, stem + ".txt")
            if os.path.isfile(p):
                with open(p, "rb") as fh:
                    txt = fh.read().decode("utf-8", "replace")
                for line in txt.splitlines():
                    s = line.strip()
                    if s.startswith("texture ") and s.lower().endswith(".dds"):
                        return s.split(None, 1)[1].strip()
                # texture_unit tanpa `texture X.dds` -> pakai nama stem
                return None
    return stem + ".dds"


def _tex_of_stem(stem):
    """
    stem mesh/material -> nama `.dds` teksturnya.

    `material_texture` sudah menangani keduanya: `<stem>.msh` dan `<stem>.txt`
    sama-sama diselesaikan ke `<stem>.txt` dulu, lalu baris `texture X.dds`.
    Bila material tidak ditemukan ia jatuh ke `<stem>.dds` (stem itu sendiri),
    jadi hasil "gagal" baru ketahuan di `texture_candidates()` (stats no_dds).
    """
    return material_texture("x/%s.msh" % stem)


def _stem_list(obj):
    """Ambil stem dari string path/relatif apa pun."""
    if not obj:
        return []
    return [os.path.splitext(os.path.basename(str(obj)))[0]]


def needed_textures(heroes_json, with_cosmetics=True, with_gears=True):
    """
    OrderedDict  stem -> nama tekstur. Tiga sumber korpus:

      catalog_ls_heroes.json    assembly.bodyMeshes + gearMeshes   (selalu)
      catalog_ls_cosmetics.json byCategory[].items[].meshStem      (opsional)
      catalog_ls_gears.json     gears[].resolvedMeshes             (opsional)

    Urutan决定 prioritas: hero dulu, jadi tekstur body/gear hero tidak
    tertimpa oleh kosmetik/gear generik.
    """
    need = collections.OrderedDict()

    def add(obj_stems):
        for st in obj_stems:
            if not st:
                continue
            t = _tex_of_stem(st)
            if t:
                need.setdefault(st, t)

    with open(heroes_json, encoding="utf-8") as fh:
        doc = json.load(fh)
    for h in doc["heroes"]:
        asm = h.get("assembly") or {}
        add([os.path.splitext(os.path.basename(p))[0]
             for p in (asm.get("bodyMeshes") or []) + (asm.get("gearMeshes") or [])])

    def load_cat(fn):
        p = os.path.join(CAT, fn)
        if not os.path.isfile(p):
            return None
        with open(p, encoding="utf-8") as fh:
            return json.load(fh)

    if with_cosmetics:
        cos = load_cat("catalog_ls_cosmetics.json") or {}
        for grp in cos.get("byCategory") or []:
            for it in grp.get("items") or []:
                add(_stem_list(it.get("meshStem")))

    if with_gears:
        gears = load_cat("catalog_ls_gears.json") or {}
        for g in gears.get("gears") or []:
            for m in g.get("resolvedMeshes") or []:
                add(_stem_list(m))
    return need


# --------------------------------------------------------------------------- #
# main
# --------------------------------------------------------------------------- #

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--from-catalog", action="store_true",
                    help="ambil tekstur dari catalog_ls_heroes.json + kosmetik + gear")
    ap.add_argument("--no-cosmetics", action="store_true",
                    help="skip meshStem dari catalog_ls_cosmetics.json")
    ap.add_argument("--no-gears", action="store_true",
                    help="skip resolvedMeshes dari catalog_ls_gears.json")
    ap.add_argument("--stem", action="append", default=[],
                    help="stem tekstur/mesh spesifik (boleh berulang)")
    ap.add_argument("--cap", type=int, default=400,
                    help="maks PNG yang ditulis (LRU-ish, default 400)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--clean", action="store_true", help="kosongkan cache dulu")
    ap.add_argument("--decoder", choices=("auto", "pil", "manual"), default="auto",
                    help="auto = Pillow bila ada (default), manual = decoder tangan")
    a = ap.parse_args(argv)

    if a.clean and os.path.isdir(CACHE):
        for fn in os.listdir(CACHE):
            if fn.lower().endswith(".png"):
                os.remove(os.path.join(CACHE, fn))

    targets = collections.OrderedDict()
    if a.from_catalog:
        hj = os.path.join(CAT, "catalog_ls_heroes.json")
        if not os.path.isfile(hj):
            raise SystemExit("tidak ada %s -- jalankan import_lostsaga_to_nexus.py" % hj)
        for st, tex in needed_textures(hj, not a.no_cosmetics, not a.no_gears).items():
            targets[tex] = st
    for s in a.stem:
        targets[s if s.lower().endswith(".dds") else s + ".dds"] = s

    stats = collections.Counter()
    written = []
    os.makedirs(CACHE, exist_ok=True)
    for tex, src_stem in list(targets.items())[:max(0, a.cap)]:
        stem = os.path.splitext(tex)[0]
        cands = texture_candidates(stem)
        if not cands:
            stats["no_dds"] += 1
            continue
        dds = Dds(cands[0])
        out = os.path.join(CACHE, stem + ".png")
        if a.dry_run:
            written.append((tex, dds.fmt, dds.width, dds.height))
            stats["dry"] += 1
            continue
        info = dds_to_png(dds, out, a.decoder)
        stats[info["format"]] += 1
        stats["decoder:" + info["decoder"]] += 1
        stats["written"] += 1
        written.append((tex, info["format"], info["width"], info["height"]))

    print("targets            : %d (cap %d)" % (len(targets), a.cap))
    print("cache              : %s" % CACHE)
    print("written / dry      : %d / %d" % (stats["written"], stats["dry"]))
    print("no_dds             : %d" % stats["no_dds"])
    if PIL_FAILS:
        print("pil rejected       : %d  -> fallback decoder tangan" % len(PIL_FAILS))
        for p, msg in PIL_FAILS[:6]:
            print("    %s\n       %s" % (p, msg))
    fmts = {k: v for k, v in stats.items()
            if k not in ("written", "dry", "no_dds") and not k.startswith("decoder:")}
    if fmts:
        print("by format          : %s" % fmts)
    dec = {k: v for k, v in stats.items() if k.startswith("decoder:")}
    if dec:
        print("by decoder         : %s" % dec)
    for t in written[:8]:
        print("  %s" % (t,))
    if len(written) > 8:
        print("  ... %d lagi" % (len(written) - 8))

    if not a.dry_run:
        rep = os.path.join(HERE, "dds_report.json")
        with open(rep, "w", encoding="utf-8", newline="\n") as fh:
            json.dump({"cache": CACHE, "cap": a.cap,
                       "stats": dict(stats),
                       "decoderCheck": DECODER_CHECK,
                       "pilFails": [{"path": p, "error": m} for p, m in PIL_FAILS],
                       "written": [{"tex": t[0], "fmt": t[1],
                                    "w": t[2], "h": t[3]} for t in written]},
                      fh, ensure_ascii=False, indent=1)
            fh.write("\n")
        print("report -> %s" % rep)
    return 0


if __name__ == "__main__":
    sys.exit(main())