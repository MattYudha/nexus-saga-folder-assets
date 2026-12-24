#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
export_mesh.py — ekspor `.msh` LostSaga ke format yang bisa dibuka Blender / Unity.

Keluaran per mesh (semua di --out):
    <stem>.obj + <stem>.mtl   OBJ + Material library (paling aman, selalu jalan)
    <stem>.glb                glTF-binary (satu file)
    <stem>.gltf + <stem>.bin  glTF JSON + buffer terpisah

Attribute yang diekspor (kalau ada di file):
    POSITION  <- streams["position"]   (wajib)
    NORMAL    <- streams["normal"]
    TEXCOORD_0<- streams["uv0"]
    JOINTS_0  <- bone_indices          (uint16, kalau flag skinning 0x8 set)
    WEIGHTS_0 <- streams["weights"]    (vec4 float)

Material & tekstur TIDAK ada di dalam `.msh`. Keduanya dicari oleh kembaran stem:
    rs/resource/material/<stem>.txt      (9713 file .txt)
    map/resource/texture/<stem>.dds      (14644 file .dds)
5579 stem punya `.msh` + salah satu/kedua-duanya.glb hanya menyebut NAMA material;
gambar DDS tidak di-embed (glTF asli mau PNG/JPEG — dicatat apa adanya).

Pemakean:
    python -I parsers/export_mesh.py --sample 8            # 8 sampel terverifikasi
    python -I parsers/export_mesh.py --stems human_body,foo
    python -I parsers/export_mesh.py --all --limit 200     # batch
"""

import argparse
import collections
import json
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lsbin import BinReader, Truncated  # noqa: E402
import parse_msh  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir))
DEF_OUT = os.path.join(ROOT, "parsed", "3d", "export")

CT = {"U16": 5123, "U32": 5125, "F32": 5126}
TGT_ARRAY = 34962
TGT_ELEM = 34963
GLB_MAGIC = 0x46546C67


# --------------------------------------------------------------------------- #
# pencarian companion (material / tekstur / skeleton)
# --------------------------------------------------------------------------- #
def _index_ext(root, exts):
    idx = {}
    for dp, _dn, fn in os.walk(root):
        for f in fn:
            e = os.path.splitext(f)[1].lower()
            if e in exts:
                idx.setdefault(os.path.splitext(f)[0], []).append(
                    os.path.join(dp, f))
    return idx


def find_companions(idx, stem):
    """Companion <stem>.txt / <stem>.dds / <stem>.skl dari indeks global."""
    hits = idx.get(stem, [])
    return {"material": [h for h in hits if h.lower().endswith(".txt")],
            "texture": [h for h in hits if h.lower().endswith((".dds", ".tga", ".bmp"))],
            "skeleton": [h for h in hits if h.lower().endswith(".skl")]}


# --------------------------------------------------------------------------- #
# OBJ + MTL
# --------------------------------------------------------------------------- #
def write_obj(r, stem, obj_path, mtl_path, mat_rel, tex_rel):
    pos = r["streams"].get("position") or []
    nrm = r["streams"].get("normal")
    uv = r["streams"].get("uv0")
    faces = r.get("faces") or []
    if not pos:
        return None
    L = ["# nexus .msh -> %s" % stem,
         "# V=%d F=%d flags=%s" % (len(pos), len(faces), r.get("flags_hex")),
         "mtllib %s" % os.path.basename(mtl_path),
         "o %s" % stem]
    for v in pos:
        L.append("v %.6g %.6g %.6g" % tuple(v))
    if nrm:
        for v in nrm:
            L.append("vn %.6g %.6g %.6g" % tuple(v))
    if uv:
        for v in uv:
            L.append("vt %.6g %.6g" % tuple(v[:2]))
    for f in faces:
        parts = []
        for vi in f:
            k = vi + 1
            if uv and nrm:
                parts.append("v%d/vt%d/vn%d" % (k, k, k))
            elif nrm:
                parts.append("v%d//vn%d" % (k, k))
            elif uv:
                parts.append("v%d/vt%d" % (k, k))
            else:
                parts.append("v%d" % k)
        L.append("f " + " ".join(parts))
    with open(obj_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")

    mat = ["# nexus material for %s" % stem,
           "newmtl %s" % stem,
           "Ka 1 1 1", "Kd 1 1 1", "Ks 0 0 0", "d 1", "illum 2"]
    if mat_rel:
        mat.append("# material txt : %s" % mat_rel)
    if tex_rel:
        mat.append("map_Kd %s" % os.path.basename(tex_rel))
    with open(mtl_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(mat) + "\n")
    return len(pos), len(faces)


# --------------------------------------------------------------------------- #
# glTF
# --------------------------------------------------------------------------- #
def _pad4(b):
    return b + b"\x00" * ((-len(b)) % 4)


def build_gltf(r, stem, mat_name):
    pos = r["streams"].get("position") or []
    if not pos:
        return None
    nrm = r["streams"].get("normal")
    uv = r["streams"].get("uv0")
    faces = r.get("faces") or []
    bw = r["streams"].get("weights")
    bidx = r.get("bone_indices")
    bones = r.get("bone_names") or []

    idx_max = max((max(f) for f in faces), default=0)
    itype = "U16" if idx_max < 65536 else "U32"
    ibytes = 2 if itype == "U16" else 4

    bin_buf = bytearray()
    views = []
    accessors = []

    def add_view(data, target):
        off = len(bin_buf)
        bin_buf.extend(data)
        pad = (-len(data)) % 4
        bin_buf.extend(b"\x00" * pad)
        views.append({"buffer": 0, "byteOffset": off,
                      "byteLength": len(data), "target": target})
        return len(views) - 1

    def push_acc(view, ctype, gtype, count, extra=None):
        a = {"bufferView": view, "componentType": ctype, "count": count, "type": gtype}
        if extra:
            a.update(extra)
        accessors.append(a)
        return len(accessors) - 1

    # POSITION
    pdata = b"".join(struct.pack("<3f", *v) for v in pos)
    vi = add_view(_pad4(pdata), TGT_ARRAY)
    mn = [min(v[i] for v in pos) for i in range(3)]
    mx = [max(v[i] for v in pos) for i in range(3)]
    a_pos = push_acc(vi, CT["F32"], "VEC3", len(pos), {"min": mn, "max": mx})

    prim = {"attributes": {"POSITION": a_pos}, "indices": None, "mode": 4}

    if nrm:
        nd = b"".join(struct.pack("<3f", *v) for v in nrm)
        prim["attributes"]["NORMAL"] = push_acc(add_view(_pad4(nd), TGT_ARRAY),
                                               CT["F32"], "VEC3", len(nrm))
    if uv:
        ud = b"".join(struct.pack("<2f", v[0], v[1]) for v in uv)
        prim["attributes"]["TEXCOORD_0"] = push_acc(add_view(_pad4(ud), TGT_ARRAY),
                                                    CT["F32"], "VEC2", len(uv))
    if bw and bidx:
        wd = b"".join(struct.pack("<4f", *rec) for rec in bw)
        prim["attributes"]["WEIGHTS_0"] = push_acc(add_view(_pad4(wd), TGT_ARRAY),
                                                   CT["F32"], "VEC4", len(bw))
        jd = b"".join(struct.pack("<4H", *[min(max(int(x), 0), 65535) for x in rec])
                      for rec in bidx)
        prim["attributes"]["JOINTS_0"] = push_acc(add_view(_pad4(jd), TGT_ARRAY),
                                                  CT["U16"], "VEC4", len(bidx))

    if faces:
        if itype == "U16":
            idata = b"".join(struct.pack("<3H", *f) for f in faces)
        else:
            idata = b"".join(struct.pack("<3I", *f) for f in faces)
        prim["indices"] = push_acc(add_view(_pad4(idata), TGT_ELEM), CT[itype],
                                   "SCALAR", len(faces) * 3)

    prim["material"] = 0

    g = {"asset": {"version": "2.0", "generator": "export_mesh.py (nexus.mesh.v1)"},
         "scene": 0,
         "scenes": [{"nodes": [0]}],
         "nodes": [{"name": stem, "mesh": 0}],
         "meshes": [{"name": stem, "primitives": [prim]}],
         "accessors": accessors,
         "bufferViews": views,
         "buffers": [{"byteLength": len(bin_buf)}],
         "materials": [{"name": mat_name, "pbrMetallicRoughness": {
             "baseColorFactor": [1, 1, 1, 1], "metallicFactor": 0.0,
             "roughnessFactor": 0.9}}]}

    if bones and bw:
        # Joint node identitas + skin. Bind pose ASLI ada di `.skl` (bukan `.msh`),
        # jadi joint di sini sengaja identity — lihat docs §12.
        joint_ids = []
        for b in bones:
            g["nodes"].append({"name": b})
            joint_ids.append(len(g["nodes"]) - 1)
        g["nodes"][0]["children"] = joint_ids
        g["skins"] = [{"name": stem + "_skin", "joints": joint_ids,
                       "inverseBindMatrices": None}]
        # inverseBindMatrices: None -> pakai identity (spec membolehkan absen)
        g["skins"][0].pop("inverseBindMatrices")

    return json.dumps(g), bytes(bin_buf)


def write_glb(path, js, binbuf):
    jb = js.encode("utf-8")
    jb += b" " * ((-len(jb)) % 4)
    bb = _pad4(binbuf)
    total = 12 + 8 + len(jb) + 8 + len(bb)
    with open(path, "wb") as fh:
        fh.write(struct.pack("<III", GLB_MAGIC, 2, total))
        fh.write(struct.pack("<II", len(jb), 0x4E4F534A))
        fh.write(jb)
        fh.write(struct.pack("<II", len(bb), 0x004E4942))
        fh.write(bb)


# --------------------------------------------------------------------------- #
def main():
    ap = argparse.ArgumentParser(description="Ekspor .msh LostSaga -> obj/gltf/glb")
    ap.add_argument("--dir", default=ROOT)
    ap.add_argument("--glob", default=os.path.join("**", "*.msh"))
    ap.add_argument("--out", default=DEF_OUT)
    ap.add_argument("--sample", type=int, default=8)
    ap.add_argument("--stems", default="", help="daftar stem dipisah koma")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--no-glb", action="store_true")
    ap.add_argument("--no-obj", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()

    root = os.path.abspath(a.dir)
    out = os.path.abspath(a.out)
    os.makedirs(out, exist_ok=True)

    paths = sorted(p for p in
                   (os.path.join(dp, f)
                    for dp, _dn, fn in os.walk(root) for f in fn
                    if f.lower().endswith(".msh")))
    if a.limit:
        paths = paths[:a.limit]

    idx = _index_ext(root, {".txt", ".dds", ".tga", ".bmp", ".skl"})

    chosen = []
    if a.stems:
        want = {s.strip() for s in a.stems.split(",") if s.strip()}
        chosen = [p for p in paths if os.path.splitext(os.path.basename(p))[0] in want]
    elif a.all:
        chosen = paths
    else:
        chosen = paths[:a.sample]

    # 29 stem punya >1 file (mis. map\resource\mesh vs rs\resource\mesh).
    # Tanpa pembeda, berkas kedua menimpa yang pertama — beri suffix folder induk.
    stem_counts = collections.Counter(
        os.path.splitext(os.path.basename(p))[0] for p in paths)

    done, errs = [], []
    for p in chosen:
        stem = os.path.splitext(os.path.basename(p))[0]
        if stem_counts.get(stem, 1) > 1:
            # basename induk saja TIDAK cukup: `map\mesh` dan `map\resource\mesh`
            # sama-sama berakhiran "mesh" (24 collision masih tersisa karena ini).
            # Pakai path induk RELATIF ke root supaya pasti berbeda.
            tag = os.path.relpath(os.path.dirname(p), root)
            tag = tag.replace(os.sep, "__").replace("/", "__") or "root"
            out_stem = "%s__%s" % (stem, tag)
        else:
            out_stem = stem
        try:
            rd = BinReader(p)
            r = parse_msh.parse_msh(rd)
            if r.get("error"):
                errs.append((stem, r["error"]))
                continue
            comp = find_companions(idx, stem)
            mat_rel = comp["material"][0] if comp["material"] else None
            tex_rel = comp["texture"][0] if comp["texture"] else None

            n_obj = None
            if not a.no_obj:
                n_obj = write_obj(r, stem, os.path.join(out, out_stem + ".obj"),
                                  os.path.join(out, out_stem + ".mtl"),
                                  mat_rel, tex_rel)
            built = None if a.no_glb else build_gltf(r, stem, stem)
            if built:
                js, bb = built
                write_glb(os.path.join(out, out_stem + ".glb"), js, bb)
                with open(os.path.join(out, out_stem + ".gltf"), "w", encoding="utf-8") as fh:
                    fh.write(js)
                with open(os.path.join(out, out_stem + ".bin"), "wb") as fh:
                    fh.write(bb)
            done.append({"stem": stem, "out": out_stem,
                         "src": os.path.relpath(p, root),
                         "verts": len(r["streams"].get("position") or []),
                         "faces": len(r.get("faces") or []),
                         "material": mat_rel, "texture": tex_rel,
                         "skeleton": comp["skeleton"][0] if comp["skeleton"] else None,
                         "obj": n_obj})
        except (Truncated, ValueError, struct.error, OSError) as e:
            errs.append((stem, str(e)))

    with open(os.path.join(out, "export_index.json"), "w", encoding="utf-8") as fh:
        json.dump({"n": len(done), "files": done,
                   "errors": [{"stem": s, "error": e} for s, e in errs]}, fh, indent=1)

    if not a.quiet:
        print("export: %d ok, %d error -> %s" % (len(done), len(errs), out))
        for d in done[:12]:
            print("   %-26s V=%-6d F=%-6d mat=%s tex=%s skl=%s"
                  % (d["stem"], d["verts"], d["faces"],
                     os.path.basename(d["material"]) if d["material"] else "-",
                     os.path.basename(d["texture"]) if d["texture"] else "-",
                     os.path.basename(d["skeleton"]) if d["skeleton"] else "-"))
        for s, e in errs[:8]:
            print("   ERR %s: %s" % (s, e))


if __name__ == "__main__":
    main()