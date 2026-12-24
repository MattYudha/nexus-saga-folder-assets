#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
parse_cms.py — parser `.cms` (collision mesh / hitbox) LostSaga Rebirth.

Skema: `lostsaga.cms.v1`

===============================================================================
FORMAT (OBSERVED — 557/557 file; 3 versi, semua closing tepat di EOF)
===============================================================================

  magic "CMS\\0" | u32 version

  --- version 5000  (227 file) : MESH collision -----------------------------
      u32  vertex_count
      u32  face_count
      vertex_count x vec3  (3 x float32)      <- posisi vertex
      face_count   x 3 x u16                  <- indeks segitiga
      closure : 16 + 12*V + 6*F == size       (227/227 exact)

  --- version 5500  (289 file) : PRIMITIF + nama tulang ---------------------
      u32  n
      n x primitive(64 B):
          u32    type
          vec3   center
          3xvec3 axes   <- ORTONORMAL: 241/241, max|dot| 2.7e-08
          vec3   size
      [extra blob]   16 B pada 44 file (INFERRED: sphere = vec3 center + f32 radius)
      ReadString  bone_name            <- relasi hitbox <-> tulang

  --- version 5700  (41 file) : sama, TANPA field `type` --------------------
      u32  n
      n x primitive(60 B):  center + 3xaxes + size
      ReadString  bone_name
      37/37 orthonormal (md = 0, axes = identity)

  Catatanloader: `.cms` TIDAK dibaca io3dengine.dll maupun opcode.dll
  (opcode.dll nol prosedur `Load*`). `ioEntityGroupBuilder::ParsingCollisionMesh`
  @ 0x10077dd0 hanya membaca TEKS lalu men-set hash name. Pembaca binernya
  kemungkinan di `lostsaga.exe` — jadi layout di atas murni OBSERVED dari byte,
  bukan dari disassembled loader. Ditandai apa adanya.
===============================================================================
"""

import argparse
import csv
import glob
import json
import math
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lsbin import BinReader, Truncated, finite  # noqa: E402

SCHEMA = "nexus.collide.v1"
MAGIC = b"CMS\x00"
VALID_VERSIONS = (5000, 5500, 5700)

# ukuran primitif per versi (OBSERVED)
PRIM_BYTES = {5500: 64, 5700: 60}

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir))
DEF_OUT = os.path.join(ROOT, "parsed", "3d")
DEF_GLOB = os.path.join("**", "*.cms")

# nama type primitif — INFERRED dari RTTI opcode.dll (OBBCollider/SphereCollider/
# CollisionAABB). Nilai 0..5 OBSERVED; artinya belum terverifikasi.
TYPE_NAMES = {0: "type0", 1: "type1", 2: "type2", 3: "type3", 4: "type4", 5: "type5"}


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def find_tail_name(rd):
    """Cari string length-prefixed ASCII di ekor file. Return (text, prefix_off)."""
    for L in range(0, 80):
        s = rd.size - L
        if s - 4 < 12:
            break
        if struct.unpack_from("<I", rd.buf, s - 4)[0] != L:
            continue
        pay = rd.buf[s:s + L]
        if L == 0 or all(32 <= c < 127 for c in pay):
            return pay.decode("ascii"), s - 4
    return None, None


def axes_metrics(axes):
    """Deviasi dari matriks rotasi ortogonal: norm tiap sumbu + dot silang."""
    norms = [math.sqrt(sum(x * x for x in a)) for a in axes]
    dots = [sum(axes[a][k] * axes[b][k] for k in range(3))
            for a in range(3) for b in range(a + 1, 3)]
    ident = max(abs(axes[a][b] - (1.0 if a == b else 0.0))
                for a in range(3) for b in range(3))
    return {
        "axis_norms": [round(n, 6) for n in norms],
        "axis_norm_min": round(min(norms), 6),
        "axis_norm_max": round(max(norms), 6),
        "max_abs_offdiag_dot": round(max(abs(d) for d in dots), 9),
        "max_abs_dev_from_identity": round(ident, 6),
        "orthonormal": (max(abs(d) for d in dots) < 1e-3
                        and all(abs(n - 1.0) < 2e-3 for n in norms)),
    }


def obb_corners(center, axes, size):
    """8 sudut OBB. Index = a*4 + b*2 + c  (a,b,c ∈ {0,1} = sumbu axes)."""
    out = []
    for a in (0, 1):
        for b in (0, 1):
            for c in (0, 1):
                sa = (1.0 if a else -1.0) * size[0] * 0.5
                sb = (1.0 if b else -1.0) * size[1] * 0.5
                sc = (1.0 if c else -1.0) * size[2] * 0.5
                out.append([
                    center[0] + a * axes[0][0] * sa + b * axes[1][0] * sb + c * axes[2][0] * sc,
                    center[1] + a * axes[0][1] * sa + b * axes[1][1] * sb + c * axes[2][1] * sc,
                    center[2] + a * axes[0][2] * sa + b * axes[1][2] * sb + c * axes[2][2] * sc,
                ])
    return out


BOX_FACES = [  # 0-indexed corner ids, jadi OBJ = +1
    (0, 2, 3), (0, 3, 1),
    (4, 5, 7), (4, 7, 6),
    (0, 1, 5), (0, 5, 4),
    (2, 6, 7), (2, 7, 3),
    (0, 4, 6), (0, 6, 2),
    (1, 3, 7), (1, 7, 5),
]


# --------------------------------------------------------------------------- #
# parser
# --------------------------------------------------------------------------- #
def parse_cms(path):
    rd = BinReader(path)
    got = rd.magic()
    if got != MAGIC:
        raise ValueError("magic %r != CMS\\0" % got)

    r = {"schema": SCHEMA, "path": path}
    ver = rd.u32()
    r["version"] = ver
    r["version_known"] = ver in VALID_VERSIONS
    r["size"] = rd.size

    if ver == 5000:
        # ---- MESH ----
        # OBSERVED: off8 = vertex_count (u32). off12 = 1 x float32, artinya belum
        #   diketahui (dicatat apa adanya, jangan ditebak).
        #   lalu V x vec3, lalu F x 3 x u16.
        # F TIDAK dideklarasikan di file: F = (size - 16 - 12*V) / 6.
        #   Bukti V benar: max(tri) == V-1 dan 0 indeks >= V pada 4 sampel.
        vcount = rd.u32()
        r["field_at_12"] = rd.f32()
        derived = rd.size - rd.off - 12 * vcount
        r["kind"] = "mesh"
        r["vertex_count_declared"] = vcount
        r["face_count_derived"] = (derived // 6) if (derived >= 0 and derived % 6 == 0) else None
        r["face_count_is_derived"] = True
        r["closure_residual_derived"] = (derived % 6) if derived >= 0 else None
        r["vertices"] = [rd.vec3() for _ in range(vcount)]
        faces = []
        for _ in range(r["face_count_derived"] or 0):
            faces.append([rd.u16(), rd.u16(), rd.u16()])
        r["faces"] = faces
        v = r["vertices"]
        f = r["faces"]
        vmax = max((max(x) for x in f), default=-1)
        r["sanity"] = {
            "nan_or_inf": not finite(v) or not finite([x for t in f for x in t]),
            "vertex_count": vcount,
            "face_count": len(faces),
            "face_index_min": min((min(t) for t in f), default=-1),
            "face_index_max": vmax,
            "face_index_within_vertices": (vmax < vcount) if vcount else None,
            "degenerate_faces": sum(1 for t in f if t[0] == t[1] or t[1] == t[2] or t[0] == t[2]),
            "pos_min": [round(min(x[i] for x in v), 3) for i in range(3)] if v else None,
            "pos_max": [round(max(x[i] for x in v), 3) for i in range(3)] if v else None,
        }

    elif ver in (5500, 5700):
        # ---- PRIMITIF + nama tulang ----
        pb = PRIM_BYTES[ver]
        n = rd.u32()
        r["kind"] = "primitives"
        r["primitive_count"] = n
        r["primitive_bytes"] = pb
        r["has_type_field"] = (pb == 64)

        after = rd.off
        prims = []
        for _ in range(n):
            p = {"offset": rd.off}
            if pb == 64:
                p["type"] = rd.u32()
                p["type_name"] = TYPE_NAMES.get(p["type"], "type%d" % p["type"])
            p["center"] = rd.vec3()
            p["axes"] = [rd.vec3() for _ in range(3)]
            p["size"] = rd.vec3()
            p["axes_metrics"] = axes_metrics(p["axes"])
            prims.append(p)

        r["primitives"] = prims
        end_prims = rd.off

        # extra blob di antara primitif dan nama tulang
        name, name_off = find_tail_name(rd)
        if name_off is None:
            r["bone_name"] = None
            extra_off = end_prims
        else:
            r["bone_name"] = name
            extra_off = end_prims
            rd.off = name_off
            rd.name()  # konsumsi length-prefix + payload

        extra = list(rd.buf[extra_off:name_off]) if name_off is not None else list(rd.buf[extra_off:])
        r["extra_len"] = len(extra)
        r["extra_bytes"] = extra
        if len(extra) == 16:
            cx, cy, cz = struct.unpack_from("<3f", bytes(extra), 0)
            rad = struct.unpack_from("<f", bytes(extra), 12)[0]
            r["extra_inferred_sphere"] = {
                "center": [round(cx, 4), round(cy, 4), round(cz, 4)],
                "radius": round(rad, 4),
                "plausible": (rad > 0 and math.isfinite(rad)
                              and all(math.isfinite(x) for x in (cx, cy, cz))),
            }

        allv = ([p["center"] for p in prims] + [p["size"] for p in prims]
                + [a for p in prims for a in p["axes"]])
        r["sanity"] = {
            "nan_or_inf": not finite(allv),
            "primitive_count": n,
            "all_orthonormal": all(p["axes_metrics"]["orthonormal"] for p in prims) if prims else None,
            "n_orthonormal": sum(1 for p in prims if p["axes_metrics"]["orthonormal"]),
            "n_not_orthonormal": sum(1 for p in prims if not p["axes_metrics"]["orthonormal"]),
            "max_abs_offdiag_dot": max((p["axes_metrics"]["max_abs_offdiag_dot"] for p in prims),
                                       default=None),
            "nonpositive_size": sum(1 for p in prims
                                    if any(s <= 0 for s in p["size"])) if prims else None,
            "size_min": [round(min(p["size"][i] for p in prims), 3) for i in range(3)] if prims else None,
            "size_max": [round(max(p["size"][i] for p in prims), 3) for i in range(3)] if prims else None,
            "has_bone_name": r["bone_name"] is not None,
        }

    else:
        r["kind"] = "unknown_version"
        r["sanity"] = {"nan_or_inf": None}

    r["eof"] = rd.eof()
    return r


# --------------------------------------------------------------------------- #
# export
# --------------------------------------------------------------------------- #
def write_obj_mesh(r, out_path, name):
    v = r.get("vertices") or []
    f = r.get("faces") or []
    if not v:
        return None
    lines = ["# lostsaga .cms v5000 mesh -> %s" % name,
             "# V=%d F=%d" % (len(v), len(f))]
    for p in v:
        lines.append("v %.6g %.6g %.6g" % tuple(p))
    for t in f:
        lines.append("f %d %d %d" % (t[0] + 1, t[1] + 1, t[2] + 1))
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    return len(v), len(f)


def write_obj_prims(r, out_path, name):
    prims = r.get("primitives") or []
    if not prims:
        return None
    lines = ["# lostsaga .cms v%d primitives -> %s" % (r["version"], name),
             "# bone_name=%r  n=%d" % (r.get("bone_name"), r.get("primitive_count"))]
    base = 1
    for p in prims:
        cs = obb_corners(p["center"], p["axes"], p["size"])
        lines.append("g obb_%d" % (base - 1))
        for c in cs:
            lines.append("v %.6g %.6g %.6g" % tuple(c))
        for t in BOX_FACES:
            lines.append("f %d %d %d" % (base + t[0], base + t[1], base + t[2]))
        base += 8
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    return base - 1, len(BOX_FACES) * len(prims)


# --------------------------------------------------------------------------- #
# driver
# --------------------------------------------------------------------------- #
def collect(root, pat):
    out = []
    for p in glob.glob(os.path.join(root, pat), recursive=True):
        if os.path.isfile(p):
            out.append(p)
    return sorted(out)


def main():
    ap = argparse.ArgumentParser(description="Parser .cms LostSaga Rebirth")
    ap.add_argument("--dir", default=ROOT, help="root pencarian (default: rea-work)")
    ap.add_argument("--glob", default=DEF_GLOB, help="pola glob relatif --dir")
    ap.add_argument("--out", default=DEF_OUT, help="folder keluaran")
    ap.add_argument("--sample", action="store_true",
                    help="hanya sampel 1 per versi (default)")
    ap.add_argument("--all", action="store_true", help="scan seluruh --dir")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--no-json", action="store_true")
    ap.add_argument("--no-obj", action="store_true")
    ap.add_argument("--csv", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()

    root = os.path.abspath(a.dir)
    paths = collect(root, a.glob)
    if a.limit:
        paths = paths[:a.limit]

    # ---- pilih sampel: 1 per versi ----
    if a.sample and not a.all:
        seen = {}
        keep = []
        for p in paths:
            try:
                with open(p, "rb") as fh:
                    head = fh.read(8)
                if head[:4] != MAGIC:
                    continue
                ver = struct.unpack_from("<I", head, 4)[0]
            except OSError:
                continue
            if ver in seen:
                continue
            seen[ver] = p
            keep.append(p)
        paths = sorted(keep)

    out = os.path.abspath(a.out)
    objdir = os.path.join(out, "obj")
    os.makedirs(out, exist_ok=True)
    if not a.no_obj:
        os.makedirs(objdir, exist_ok=True)

    recs = []
    errs = []
    for p in paths:
        rel = os.path.relpath(p, root)
        stem = os.path.splitext(os.path.basename(p))[0]
        try:
            r = parse_cms(p)
            r["rel"] = rel
            r["stem"] = stem
            recs.append(r)
            if not a.no_obj:
                if r.get("kind") == "mesh":
                    write_obj_mesh(r, os.path.join(objdir, stem + ".obj"), stem)
                elif r.get("kind") == "primitives":
                    write_obj_prims(r, os.path.join(objdir, stem + ".obj"), stem)
        except (Truncated, ValueError, struct.error, OSError) as exc:
            errs.append((rel, str(exc)))

    # ---- tulis ----
    if not a.no_json:
        with open(os.path.join(out, "cms_samples.json"), "w", encoding="utf-8") as fh:
            json.dump({"schema": SCHEMA, "n": len(recs), "files": recs,
                       "errors": errs}, fh, indent=1)
        with open(os.path.join(out, "cms_index.json"), "w", encoding="utf-8") as fh:
            json.dump({"schema": SCHEMA, "n": len(recs),
                       "files": [{"rel": r["rel"], "version": r["version"],
                                  "kind": r["kind"],
                                  "n_vertices": (r.get("sanity") or {}).get("vertex_count"),
                                  "n_faces": (r.get("sanity") or {}).get("face_count"),
                                  "n_prims": (r.get("sanity") or {}).get("primitive_count"),
                                  "bone_name": r.get("bone_name"),
                                  "eof_exact": r["eof"]["exact"]} for r in recs]},
                      fh, indent=1)

    if a.csv:
        with open(os.path.join(out, "cms_summary.csv"), "w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["rel", "version", "kind", "n_vertices", "n_faces", "n_prims",
                        "bone_name", "eof_exact", "residual", "nan_or_inf",
                        "all_orthonormal", "degenerate_faces"])
            for r in recs:
                s = r.get("sanity") or {}
                w.writerow([r["rel"], r["version"], r.get("kind"),
                            s.get("vertex_count"), s.get("face_count"),
                            s.get("primitive_count"), r.get("bone_name"),
                            r["eof"]["exact"], r["eof"]["residual"],
                            s.get("nan_or_inf"), s.get("all_orthonormal"),
                            s.get("degenerate_faces")])

    if not a.quiet:
        print("cms: %d file, %d error" % (len(recs), len(errs)))
        byv = {}
        for r in recs:
            byv.setdefault((r["version"], r.get("kind")), []).append(r)
        for k in sorted(byv):
            g = byv[k]
            exact = sum(1 for r in g if r["eof"]["exact"])
            print("  ver %s %-12s n=%-4d eof-exact %d/%d" % (k[0], k[1], len(g), exact, len(g)))
        for rel, e in errs[:10]:
            print("  ERR %s: %s" % (rel, e))
        if errs:
            print("  ... total %d error" % len(errs))


if __name__ == "__main__":
    main()