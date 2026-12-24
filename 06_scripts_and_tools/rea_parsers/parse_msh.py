#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
parse_msh.py — FASE 3b: parser `.msh` (submesh, vertex, triangle, skinning).

FORMAT (OBSERVED dari `io3dengine.dll`, Ghidra read-only):

  sumber : `ioMeshManager::IsMeshFile`          @ 0x100dc000
           `ioMeshManager::LoadFileInternal`    @ 0x100e2990
           `ioMeshManager::LoadPosition`        @ 0x100ddb10
           `ioMeshManager::LoadNormal`          @ 0x100ddb60
           `ioMeshManager::LoadTexUV`           @ 0x100ddbb0
           `ioMeshManager::LoadVertexColor`     @ 0x100dc350
           `ioMeshManager::LoadFace`            @ 0x100dc3a0
           `ioMeshManager::LoadBlendWeight`     @ 0x100dc2b0

  +0   char[4]  "MSH\\0"      magic
  +4   uint32   version      OBSERVED 2000 (sniff §10.5) dan 2002 (0x7d2,
                             dipakai untuk blok control point)  -> BUKAN length
  +8   uint32   meshType     -> ioMesh+0x20 (enum MeshType)
  +12  uint32   flags        bitmask stream mana yang ada (lihat tabel di bawah)
  +16  vec3     aabb_min
  +28  vec3     aabb_max
  +40  uint32   field_9c     -> ioMesh+0x9c (semantik belum diketahui)
  +44  uint32   subMeshCount
        per submesh: 4 x uint32 (16 B)   [di-skip 0x10 B bila submesh tak ada]
  +?   uint32   vertexCount
  -- stream berurutan PERSIS seperti urutan `if` di LoadFileInternal --
        flags&0x1    position      vertexCount x 12 B  (3 float32)
        flags&0x20   normal        vertexCount x 12 B
        flags&0x1000 tangent       vertexCount x 12 B  (INFERRED, sama seperti normal)
        flags&0x2000 binormal      vertexCount x 12 B  (INFERRED)
        flags&0x40   color         vertexCount x  4 B  (4 byte; tipe belum pasti)
        flags&0x100  uv0           vertexCount x  8 B  (2 float32)
        flags&0x200  uv1/lightuv   vertexCount x  8 B  (INFERRED)
        flags&0x8    skinning:
                       uint32 boneNameCount
                       boneNameCount x ReadString
                       blendWeights  vertexCount x 32 B
                         (OBSERVED: 16 B pertama = 4 float bobot;
                          16 B terakhir = 4 int32 -> INFERRED indeks bone)
        flags&0x2    billboardCenter   (ukuran: lihat BILLBOARD_BYTES)
  +?   uint32   faceCount
        faces   faceCount x 6 B  -> 3 x uint16 (OBSERVED dari LoadFace)
  bila version == 2002 (0x7d2):
        uint32 controlPointCount
        per cp: ReadString(typeIndex) + ReadString(linkedBipedName)
              + ReadString(extraInfo) + vec3(12 B)

Pemakaian:
  python -I parsers/parse_msh.py --dir extracted --limit 5
  python -I parsers/parse_msh.py --dir extracted/map/resource/mesh --glob "*.msh"
  python -I parsers/parse_msh.py --sample human_body.msh --verts 8 --export gltf
"""

import argparse
import csv
import fnmatch
import json
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lsbin import BinReader, Truncated, finite, norm3   # noqa: E402

SCHEMA = "nexus.mesh.v1"
MAGIC = b"MSH\x00"
DEF_OUT = r"C:\Users\US3R\rea-work\parsed\3d"

# bit -> nama stream (urutan = urutan call di LoadFileInternal)
STREAM_ORDER = [
    (0x1, "position", 12),
    (0x20, "normal", 12),
    (0x1000, "tangent", 12),
    (0x2000, "binormal", 12),
    (0x40, "color", 4),
    (0x100, "uv0", 8),
    (0x200, "uv1", 8),
    (0x8, "skin", None),          # khusus: nama bone + blend weight
    (0x2, "billboard", 12),       # LoadBillboardCenter: param_2 * 0xc  (OBSERVED)
]
FLAG_NAMES = {0x1: "position", 0x2: "billboardCenter", 0x8: "skinning",
              0x20: "normal", 0x40: "vertexColor", 0x100: "uv0",
              0x200: "uv1/lightUV", 0x1000: "tangent", 0x2000: "binormal"}

# Semua ukuran stream DIUKUR dari loader (bukan ditebak):
#   LoadPosition/LoadNormal/LoadTangentList/LoadBiNormalList/LoadBillboardCenter
#     -> param_2 * 0xc   = 12 B/vertex
#   LoadTexUV/LoadLightTexUV -> param_2 * 8 = 8 B/vertex
#   LoadVertexColor          -> param_2 * 4 = 4 B/vertex
#   LoadBlendWeight          -> param_2 << 5 = 32 B/vertex
#   LoadFace                 -> param_2 * 6  = 6 B/triangle (3 x uint16)


def read_stream(rd, name, nbytes, count):
    """Baca `count` record @nbytes; kembalikan list-of-list (None bila tak cukup)."""
    if nbytes is None:
        return None
    rd._need(count * nbytes)
    out = []
    for _ in range(count):
        out.append(list(struct.unpack_from("<%df" % (nbytes // 4),
                                           rd.buf, rd.off)))
        rd.off += nbytes
    return out


def parse_msh(rd, want_verts=0):
    r = {}
    m = rd.magic()
    rd.off = 4
    r["magic"] = m.decode("latin-1").replace("\x00", "\\0")
    r["magic_ok"] = (m == MAGIC)
    if not r["magic_ok"]:
        r["error"] = "magic != MSH\\0"
        return r

    ver = rd.u32()
    r["version"] = ver
    r["mesh_type"] = rd.u32()
    flags = rd.u32()
    r["flags"] = flags
    r["flags_hex"] = "0x%x" % flags
    r["flag_names"] = sorted(
        FLAG_NAMES.get(1 << i, "bit_0x%x" % (1 << i))
        for i in range(32) if flags >> i & 1)
    r["unknown_flag_bits"] = ["0x%x" % (1 << i) for i in range(32)
                              if (flags >> i & 1) and (1 << i) not in FLAG_NAMES]

    r["aabb_min"] = rd.vec3()
    r["aabb_max"] = rd.vec3()
    r["field_at_40"] = rd.u32()

    nsub = rd.u32()
    r["submesh_count"] = nsub
    subs = []
    try:
        for _ in range(nsub):
            subs.append([rd.u32(), rd.u32(), rd.u32(), rd.u32()])
    except Truncated as e:
        r["error"] = "truncated di submesh: %s" % e
        return r
    r["submeshes"] = subs

    vcount = rd.u32()
    r["vertex_count"] = vcount

    streams = {}
    bone_names = []
    try:
        for bitval, name, nb in STREAM_ORDER:
            if not (flags & bitval):
                continue
            if name == "skin":
                nbn = rd.u32()
                r["bone_name_count"] = nbn
                for _ in range(nbn):
                    bone_names.append(rd.name())
                r["bone_names"] = bone_names
                # 32 B/vertex = 8 float32.
                #   [0..3]  = bobot (OBSERVED: LoadBlendWeight membandingkan `<= 0.0`;
                #             CreateWeights menyalin 4 float PERTAMA ke GPU buffer)
                #   [4..7]  = INDEKS bone, disimpan sebagai float32 (bukan int32) —
                #             OBSERVED empiris: v4 human_body.msh -> bobot
                #             [0.5,0.5,0,0] dengan indeks [0,13,13,13]; v605 -> 18.0
                rd._need(vcount * 32)
                wts, bidx, braw = [], [], []
                for _ in range(vcount):
                    rec = rd.raw(32)
                    wts.append(list(struct.unpack_from("<4f", rec, 0)))
                    f = struct.unpack_from("<4f", rec, 16)
                    braw.append(list(f))
                    bidx.append([int(round(x)) for x in f])
                streams["weights"] = wts
                r["bone_indices"] = bidx
                r["bone_indices_raw_float"] = braw
            else:
                streams[name] = read_stream(rd, name, nb, vcount)
    except Truncated as e:
        r["error"] = "truncated di stream %s: %s" % (name, e)
        r["streams_parsed"] = sorted(streams)
        return r
    r["streams"] = streams

    try:
        nface = rd.u32()
        r["face_count"] = nface
        rd._need(nface * 6)
        faces = []
        for _ in range(nface):
            faces.append(list(struct.unpack_from("<3H", rd.buf, rd.off)))
            rd.off += 6
        r["faces"] = faces
    except Truncated as e:
        r["error"] = "truncated di face: %s" % e
        r["faces_parsed"] = len(r.get("faces") or [])
        return r

    if ver == 0x7D2:
        ncp = rd.u32()
        r["control_point_count"] = ncp
        cps = []
        try:
            for _ in range(ncp):
                t, _a = rd.cstr()
                lb, _b = rd.cstr()
                ei, _c = rd.cstr()
                cps.append({"type_index": t, "linked_biped": lb,
                            "extra_info": ei, "point": rd.vec3()})
        except Truncated as e:
            r["error"] = "truncated di control point: %s" % e
            r["control_points_parsed"] = len(cps)
            r["control_points"] = cps
            return r
        r["control_points"] = cps

    # ---- sanity ----
    pos = streams.get("position")
    san = {}
    if pos:
        san["nan_or_inf"] = sum(1 for v in pos if not all(
            x == x and abs(x) != float("inf") for x in v))
        san["pos_min"] = [min(v[i] for v in pos) for i in range(3)]
        san["pos_max"] = [max(v[i] for v in pos) for i in range(3)]
        san["aabb_matches_positions"] = all(
            abs(san["pos_min"][i] - r["aabb_min"][i]) < 1e-3 and
            abs(san["pos_max"][i] - r["aabb_max"][i]) < 1e-3
            for i in range(3))
    nrm = streams.get("normal")
    if nrm:
        ln = [norm3(v) for v in nrm]
        san["normal_len_min"] = min(ln)
        san["normal_len_max"] = max(ln)
    bw = streams.get("weights")
    if bw:
        sums = [sum(rec) for rec in bw]
        san["weight_records"] = len(bw)
        san["weight_sum_min"] = min(sums)
        san["weight_sum_max"] = max(sums)
        bi = r.get("bone_indices") or []
        if bi and r.get("bone_name_count"):
            allv = [x for rec in bi for x in rec]
            san["bone_index_min"] = min(allv)
            san["bone_index_max"] = max(allv)
            san["bone_index_negative_n"] = sum(1 for x in allv if x < 0)
            san["bone_index_in_range"] = (
                min(allv) >= -1 and max(allv) < r["bone_name_count"])
            br = r.get("bone_indices_raw_float") or []
            san["bone_index_non_integral_n"] = sum(
                1 for rec in br for x in rec if abs(x - round(x)) > 1e-6)
    if faces:
        mx = max(max(f) for f in faces)
        san["face_index_max"] = mx
        san["face_index_within_vertices"] = mx < vcount
        san["degenerate_faces"] = sum(1 for f in faces if len(set(f)) < 3)
    r["sanity"] = san

    if want_verts and pos:
        r["verts_preview"] = [
            {"i": i, "pos": pos[i],
             "normal": (streams.get("normal") or [None] * (i + 1))[i],
             "uv0": (streams.get("uv0") or [None] * (i + 1))[i]}
            for i in range(min(want_verts, vcount))]
    return r


def find_files(root, globs, limit=0):
    out = []
    for dirpath, _dn, fn in os.walk(root):
        for f in fn:
            if any(fnmatch.fnmatch(f.lower(), g.lower()) for g in globs):
                out.append(os.path.join(dirpath, f))
    out.sort()
    return out[:limit] if limit else out


def main(argv=None):
    ap = argparse.ArgumentParser(description="Fase 3b: parser .msh LostSaga")
    ap.add_argument("--dir", default=r"C:\Users\US3R\rea-work\extracted")
    ap.add_argument("--glob", nargs="+", default=["*.msh"])
    ap.add_argument("--sample", nargs="+", default=[])
    ap.add_argument("--out", default=DEF_OUT)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--verts", type=int, default=0,
                    help="simpan N vertex pertama per file")
    ap.add_argument("--faces", type=int, default=0,
                    help="0 = simpan semua triangle index")
    ap.add_argument("--no-json", action="store_true")
    ap.add_argument("--csv", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args(argv)

    root = os.path.abspath(a.dir)
    out = os.path.abspath(a.out)
    os.makedirs(out, exist_ok=True)

    files = []
    if a.sample:
        by_name = {}
        for p in find_files(root, ["*"], 0):
            by_name.setdefault(os.path.basename(p).lower(), p)
        for s in a.sample:
            p = by_name.get(s.lower())
            if p:
                files.append(p)
            elif not a.quiet:
                print("[warn] sample tidak ditemukan: %s" % s)
        if a.all:
            seen = set(files)
            files += [p for p in find_files(root, a.glob, a.limit) if p not in seen]
    else:
        files = find_files(root, a.glob, a.limit)

    if not a.quiet:
        print("[find] %d file .msh di %s" % (len(files), root))

    per = {}
    rows = []
    n_exact = n_inexact = n_err = 0
    for p in files:
        rd = BinReader(p)
        try:
            rec = parse_msh(rd, want_verts=a.verts)
        except Exception as e:                              # noqa: BLE001
            rec = {"path": p, "bytes": rd.size, "error": "EXC %s" % e}
        rec["path"] = os.path.relpath(p, root).replace("\\", "/")
        rec["bytes"] = rd.size
        rec["eof"] = rd.eof()
        if not a.faces and rec.get("faces"):
            rec["n_faces_stored"] = len(rec["faces"])
            rec.pop("faces", None)
        per[rec["path"]] = rec

        if rec.get("error"):
            n_err += 1
        elif rec["eof"]["exact"]:
            n_exact += 1
        else:
            n_inexact += 1

        rows.append([
            rec["path"], rec.get("bytes"), rec.get("magic_ok"),
            rec.get("version"), rec.get("mesh_type"), rec.get("flags"),
            rec.get("vertex_count"), rec.get("face_count"),
            rec.get("submesh_count"), rec.get("bone_name_count"),
            rec.get("control_point_count"),
            rec.get("unknown_flag_bits"),
            rec["eof"]["end_offset"], rec["eof"]["file_size"],
            rec["eof"]["residual"], rec["eof"]["exact"],
            rec.get("error"),
        ])

        if not a.no_json:
            jp = os.path.join(out, "msh_%s.json"
                              % os.path.splitext(os.path.basename(p))[0])
            with open(jp, "w", encoding="utf-8") as fh:
                json.dump(rec, fh, indent=1, ensure_ascii=False)

    if not a.quiet:
        print("[eof ] exact=%d inexact=%d error=%d (total %d)"
              % (n_exact, n_inexact, n_err, len(files)))
        print("[out ] %s" % out)

    if not a.no_json:
        with open(os.path.join(out, "msh_index.json"), "w", encoding="utf-8") as fh:
            json.dump({"schema": SCHEMA, "n_files": len(files), "files": per},
                      fh, indent=1, ensure_ascii=False)

    if a.csv:
        with open(os.path.join(out, "msh_summary.csv"), "w", newline="",
                  encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["path", "bytes", "magic_ok", "version", "mesh_type",
                        "flags", "vertex_count", "face_count", "submesh_count",
                        "bone_name_count", "control_point_count",
                        "unknown_flag_bits", "end_offset", "file_size",
                        "residual", "eof_exact", "error"])
            w.writerows(rows)

    with open(os.path.join(out, "msh_summary.md"), "w", encoding="utf-8") as fh:
        fh.write("# `.msh` LostSaga Rebirth — Fase 3b\n\n")
        fh.write("Skrip `parsers/parse_msh.py` · skema `%s`\n\n" % SCHEMA)
        fh.write("| file | ver | type | flags | vertex | face | submesh | bone | "
                 "EOF sisa |\n|---|--:|--:|--:|--:|--:|--:|--:|--:|\n")
        for row in rows:
            fh.write("| `%s` | %s | %s | 0x%x | %s | %s | %s | %s | %s |\n" % (
                row[0], row[3], row[4], row[5] or 0, row[6], row[7],
                row[8], row[9], row[14]))
        fh.write("\nEOF exact: **%d/%d** · error: %d\n"
                 % (n_exact, len(files), n_err))

    return 0 if (n_err == 0 and n_inexact == 0) else 2


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    sys.exit(main(sys.argv[1:]))