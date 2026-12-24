#!/usr/bin/env python3
"""
test_gltf_parse.py — parser GLB standalone (Python) sebagai cermin NxGltfMesh.cs.

Kenapa duplikat: <c>NxGltfMesh</c> hidup DI DALAM Unity, jadi satu-satunya
tempat menjalankannya adalah Editor/Play Mode — dan itu lambat untuk menguji
satu bug. Skrip ini mengimplementasikan ulang jalur baca yang sama (header 12
byte, chunk JSON/BIN yang dijajarkan 4 byte, accessor + bufferView + byteStride,
mode primitif) supaya parser bisa diuji tanpa membuka Unity.

BUKAN sumber kebenaran: <c>NxGltfMesh.cs</c> tetap yang dipakai runtime. Kalau
kedua hasilnya beda, curigai skrip ini dulu.

Bug yang motivasinya dicatat di docs/38 §12.7: default glTF 2.0 `mode` adalah
**4 = TRIANGLES**, bukan 5 (5 = TRIANGLE_STRIP). Ekspor korpus menulis
"mode": 4 eksplisit, jadi NxGltfMesh lama membandingkan dengan 5 dan melewati
SEMUA primitif -> "mesh GAGAL ter-load" padahal Blender sukses me-render file
yang sama.

Pakai:
    python -I tools/test_gltf_parse.py                 # daftar bawaan
    python -I tools/test_gltf_parse.py a.glb b.glb     # file tertentu
"""
import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
EXPORT = os.environ.get("LS_EXPORT_PATH") or r"C:\Users\US3R\rea-work\parsed\3d\export"

# Cermin ElementSize() NxGltfMesh.cs
_ELEMENT_SIZE = {5120: 1, 5121: 1, 5122: 2, 5123: 2, 5124: 4, 5125: 4, 5126: 4}
_COMP_COUNT = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT2": 4, "MAT3": 9, "MAT4": 16}


def _chunks(buf):
    """(version, {tipe: (isi, start)}) dari header 12 byte + deretan chunk."""
    if buf[:4] != b"glTF":
        raise ValueError("bukan GLB (magic salah)")
    version = struct.unpack_from("<I", buf, 4)[0]
    out, off = {}, 12
    while off + 8 <= len(buf):
        clen = struct.unpack_from("<I", buf, off)[0]
        ctype = buf[off + 4:off + 8].decode("ascii", "replace")
        if clen < 0 or off + 8 + clen > len(buf):
            break
        out[ctype.strip("\x00")] = (buf[off + 8:off + 8 + clen], off + 8)
        off += 8 + ((clen + 3) & ~3)          # chunk dijajarkan 4 byte
    return version, out


def _read_flat(buf, bvs, accs, idx):
    """Cermin ReadFlat(): float[] untuk satu accessor, ikut byteStride."""
    if idx < 0 or idx >= len(accs):
        return None
    a = accs[idx]
    bvi = a.get("bufferView", -1)
    bv = bvs[bvi] if 0 <= bvi < len(bvs) else {}
    base = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
    ct = a.get("componentType", 5126)
    es = _ELEMENT_SIZE.get(ct, 4)
    stride = bv.get("byteStride", es) or es    # byteStride absen = tightly packed
    count = a.get("count", 0)
    n = count * _COMP_COUNT.get(a.get("type", "SCALAR"), 1)
    fmt = {5126: "f", 5125: "I", 5124: "i", 5123: "H", 5122: "h", 5121: "B", 5120: "b"}[ct]
    out = []
    for i in range(n):
        p = base + i * stride
        if p + es > len(buf):
            break
        out.append(struct.unpack_from("<" + fmt, buf, p)[0])
    return out


def _v3(buf, bvs, accs, idx):
    f = _read_flat(buf, bvs, accs, idx)
    if f is None:
        return None
    return [tuple(f[i * 3:i * 3 + 3]) for i in range(len(f) // 3)]


def _v2(buf, bvs, accs, idx):
    """Cermin ReadV2() NxGltfMesh.cs. TEXCOORD_0 adalah VEC2, JANGAN pakai _v3:
    _v3 mengambil 3 komponen per vertex, jadi panjangnya len(f)//3 bukan
    len(f)//2 dan tidak pernah sama dengan len(verts) -> uv selalu 0."""
    f = _read_flat(buf, bvs, accs, idx)
    if f is None:
        return None
    return [tuple(f[i * 2:i * 2 + 2]) for i in range(len(f) // 2)]


def _mtl_texture(glb_path):
    """Cermin ReadMtlTexture(): map_Kd di .mtl sister (glTF korpus images=0)."""
    p = os.path.splitext(glb_path)[0] + ".mtl"
    if not os.path.isfile(p):
        return None
    try:
        with open(p, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                if not line.lower().startswith("map_kd"):
                    continue
                tok = line[6:].strip()
                if not tok:
                    continue
                sp = tok.rfind(" ")
                if sp >= 0:
                    tok = tok[sp + 1:]
                tok = tok.replace("\\", "/").strip()
                stem = os.path.splitext(os.path.basename(tok))[0]
                if stem:
                    return stem
    except OSError:
        pass
    return None


def parse(glb_path):
    """-> dict hasil, atau raise ValueError dengan pesan se-infektif NxGltfMesh."""
    with open(glb_path, "rb") as fh:
        buf = fh.read()
    if len(buf) < 20:
        raise ValueError("terlalu pendek")
    version, ch = _chunks(buf)
    if version != 2:
        raise ValueError("versi glTF %d (yang didukung: 2)" % version)
    if "JSON" not in ch:
        raise ValueError("chunk JSON tidak ditemukan")
    doc = json.loads(ch["JSON"][0].decode("utf-8"))
    binary = ch.get("BIN", (b"", 0))[0]

    meshes = doc.get("meshes") or []
    accs = doc.get("accessors") or []
    bvs = doc.get("bufferViews") or []
    mats = doc.get("materials") or []

    verts, norms, uvs, tris = [], [], [], []
    seen, modes = 0, set()
    no_pos = empty = mode_skip = 0
    mat_name = None
    for m in meshes:
        for pr in m.get("primitives") or []:
            seen += 1
            mode = pr.get("mode", 4)          # ABSEN = 4 = TRIANGLES
            modes.add(mode)
            if mode not in (4, 5, 6):
                mode_skip += 1
                continue
            at = pr.get("attributes") or {}
            if "POSITION" not in at:
                no_pos += 1
                continue
            v = _v3(binary, bvs, accs, at["POSITION"])
            if not v:
                empty += 1
                continue
            n = _v3(binary, bvs, accs, at["NORMAL"]) if "NORMAL" in at else None
            t = _v2(binary, bvs, accs, at["TEXCOORD_0"]) if "TEXCOORD_0" in at else None
            base = len(verts)
            verts.extend(v)
            if n and len(n) == len(v):
                norms.extend(n)
            if t and len(t) == len(v):
                uvs.extend(t)

            def tri(a, b, c):                  # CCW (glTF) -> CW (Unity)
                ia, ib, ic = a + base, b + base, c + base
                if max(ia, ib, ic) < len(verts):
                    tris.extend((ia, ic, ib))

            iv = pr.get("indices")
            if iv is not None:
                idx = _read_flat(binary, bvs, accs, iv) or []
                if mode == 4:
                    for k in range(0, len(idx) - 2, 3):
                        tri(idx[k], idx[k + 1], idx[k + 2])
                elif mode == 5:
                    for k in range(len(idx) - 2):
                        if k % 2 == 0:
                            tri(idx[k], idx[k + 1], idx[k + 2])
                        else:
                            tri(idx[k + 1], idx[k], idx[k + 2])
                else:
                    for k in range(2, len(idx)):
                        tri(idx[0], idx[k], idx[k - 1])
            else:
                for k in range(0, len(v) - 2, 3):
                    tri(k, k + 2, k + 1)

            if pr.get("material") is not None:
                mi = pr["material"]
                if 0 <= mi < len(mats):
                    mat_name = mats[mi].get("name") or mat_name
    if not verts:
        raise ValueError("tidak ada primitif TRIANGLES ber-POSITION "
                         "(mesh=%d dilihat=%d mode_lain=%d tanpa_POS=%d POS_kosong=%d mode=[%s])"
                         % (len(meshes), seen, mode_skip, no_pos, empty, ",".join(map(str, sorted(modes)))))
    lo = [min(p[i] for p in verts) for i in range(3)]
    hi = [max(p[i] for p in verts) for i in range(3)]
    return {
        "verts": len(verts), "tris": len(tris) // 3, "normals": len(norms), "uv": len(uvs),
        "bounds": (lo, hi), "images": len(doc.get("images") or []),
        "material": mat_name, "texture": _mtl_texture(glb_path),
    }


DEFAULT = [
    "victory_body.glb",     # yang dilaporkan gagal di overlay PRATINJAU 3D
    "knight_body.glb",      # hero yang potretnya sudah benar (Blender)
    "captain_body.glb",
    "fire_body.glb",
    "knight_sword.glb",         # gear (Weapon)
    "reaper_scythe_02.glb",     # gear (Weapon)
    "angel_ring.glb",           # gear (Helmet, "Developer Exclusive")
    "bindhair_01.glb",          # kosmetik (Hair)
    "bindhair_01_hw.glb",       # kosmetik (Hair, varian HW)
    "angkorwat03_lface.glb",    # kosmetik (Face) — yang terlihat overexposed
    "badgangsi_cloak.glb",      # kosmetik (Cloak)
]


def main(argv):
    paths = argv[1:] or [os.path.join(EXPORT, d) for d in DEFAULT]
    bad = 0
    print("%-28s %7s %7s %7s %6s  %s" % ("file", "vert", "tris", "normal", "uv", "tekstur (.mtl) / bounds cm"))
    for p in paths:
        if not os.path.isfile(p):
            print("%-28s   TIDAK ADA" % os.path.basename(p))
            bad += 1
            continue
        try:
            r = parse(p)
        except Exception as e:
            print("%-28s   GAGAL: %s" % (os.path.basename(p), e))
            bad += 1
            continue
        lo, hi = r["bounds"]
        size = [hi[i] - lo[i] for i in range(3)]
        ok = r["verts"] > 0 and r["tris"] > 0
        bad += 0 if ok else 1
        print("%-28s %7d %7d %7d %6d  %s  [%.1f %.1f %.1f] cm%s"
              % (os.path.basename(p), r["verts"], r["tris"], r["normals"], r["uv"],
                 r["texture"] or "(tanpa .mtl)", size[0], size[1], size[2],
                 "" if ok else "   <-- RAGU"))
    print("gagal/ragu: %d dari %d" % (bad, len(paths)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))