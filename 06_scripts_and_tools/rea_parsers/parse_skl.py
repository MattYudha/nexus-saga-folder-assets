#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
parse_skl.py — FASE 3a: parser `.skl` (hierarki bone + bind pose).

FORMAT (OBSERVED dari `io3dengine.dll`, Ghidra read-only):

  sumber : `ioSkeletonManager::IsSkeletonFile`  @ 0x100eab90
           `ioSkeletonManager::LoadFile`        @ 0x100eac00
           `ioSkeletonManager::CreateImpl`      @ 0x100eb060

  +0   char[4]  "SKL\\0"          magic (IsSkeletonFile membandingkan 4 byte)
  +4   uint32   field_X           DI-read lalu TIDAK dipakai LoadFile
                                  (kandidat version — catat, jangan menafsir)
  +8   uint32   boneCount         -> ioRcSkeleton::AllocBipedList
  per bone (i = 0 .. boneCount-1):
        ReadString(name)          -> ioRcBiped::SetName
        vec3    (12 B)            -> SetTranslation          (bind pose T)
        quat    (16 B)            -> SetRotation             (bind pose R)
        vec3    (12 B)            -> (bagian T biped-space)
        quat    (16 B)            -> D3DXMatrixRotationQuaternion
        mat4x4 (64 B)             -> SetBipedSpaceTM / SetObjectTM
        ReadString(parentName)    -> SetParentName
        uint32  childCount        -> ReserveChildCount
          per child: ReadString(childName) -> AddChild
  setelah bone terakhir:
        ReadString(linkedSkeletonName)  -> SetLinkedSkeleton  (jika panjang > 0)

`quat` = D3DXQUATERNION 4 x float32 (urutan memori x,y,z,w).
`mat4x4` = D3DXMATRIX 16 x float32 (64 B).

Pemakaian:
  python -I parsers/parse_skl.py --dir extracted --limit 5
  python -I parsers/parse_skl.py --dir extracted --glob "*.skl" --out parsed/3d
  python -I parsers/parse_skl.py --sample human_man.skl
"""

import argparse
import csv
import fnmatch
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lsbin import BinReader, Truncated, finite, norm4   # noqa: E402

SCHEMA = "nexus.rig.v1"
MAGIC = b"SKL\x00"
NO_PARENT = "NoParent"      # OBSERVED: sentinel parent untuk bone akar
DEF_OUT = r"C:\Users\US3R\rea-work\parsed\3d"


def parse_skl(rd):
    r = {}
    m = rd.magic()
    rd.off = 4
    r["magic"] = m.decode("latin-1").replace("\x00", "\\0")
    r["magic_ok"] = (m == MAGIC)
    if not r["magic_ok"]:
        r["error"] = "magic != SKL\\0"
        return r
    r["field_at_4"] = rd.u32()          # read & unused by LoadFile
    nb = rd.u32()
    r["bone_count"] = nb
    bones = []
    try:
        for _ in range(nb):
            name, _nl = rd.cstr()
            tr = rd.vec3()
            rot = rd.quat()
            bst = rd.vec3()
            bsr = rd.quat()
            omt = rd.mat4()
            parent, _pl = rd.cstr()
            nch = rd.u32()
            kids = []
            for _ in range(nch):
                cn, _cl = rd.cstr()
                kids.append(cn)
            bones.append({
                "name": name, "translation": tr, "rotation": rot,
                "biped_space_t": bst, "biped_space_r": bsr,
                "object_tm": omt, "parent": parent, "children": kids,
            })
    except Truncated as e:
        r["error"] = "truncated di bone: %s" % e
        r["bones_parsed"] = len(bones)
        r["bones"] = bones
        return r

    # linked skeleton (ReadString terakhir)
    linked = None
    if rd.off < rd.size:
        ln, _l = rd.cstr()
        if ln:
            linked = ln
    r["bones"] = bones
    r["linked_skeleton"] = linked
    return r


def enrich(r):
    """HIERARKI: root (parent == "NoParent"), yatim, dan konsistensi parent/child.

    OBSERVED: bone akar menyimpan parent = string literal `NoParent`, bukan
    string kosong. Jadi root harus dideteksi dari sentinel itu.
    """
    bones = r.get("bones") or []
    if not bones:
        r["hierarchy"] = None
        return
    by_name = {}
    for b in bones:
        by_name.setdefault(b["name"], b)
    declared_kids = set()
    for b in bones:
        for k in b["children"]:
            declared_kids.add(k)
    roots = sorted(b["name"] for b in bones if b["parent"] == NO_PARENT)
    r["hierarchy"] = {
        "n_bones": len(bones),
        "declared_child_slots": len(declared_kids),
        "tree_edges_expected_n_minus_1": len(bones) - 1,
        "tree_edges_ok": len(declared_kids) == len(bones) - 1,
        "roots_no_parent": roots,
        "n_roots": len(roots),
        "orphans_no_parent_field": sorted(
            b["name"] for b in bones
            if b["parent"] and b["parent"] != NO_PARENT
            and b["parent"] not in by_name),
        "children_not_in_skeleton": sorted(declared_kids - set(by_name)),
        "dup_names": sorted(n for n in set(b["name"] for b in bones)
                            if sum(1 for b in bones if b["name"] == n) > 1),
    }
    # sanity bind pose
    bad_q = [b["name"] for b in bones
             if abs(norm4(b["rotation"]) - 1.0) > 1e-3]
    bad_nan = [b["name"] for b in bones
               if not finite([b["translation"], b["rotation"],
                              b["biped_space_t"], b["biped_space_r"],
                              b["object_tm"]])]
    r["sanity"] = {
        "non_unit_bind_rotation": bad_q[:10],
        "non_unit_bind_rotation_n": len(bad_q),
        "nan_or_inf": bad_nan[:10],
        "nan_or_inf_n": len(bad_nan),
    }


def find_files(root, globs, limit=0):
    out = []
    for dirpath, _dn, fn in os.walk(root):
        for f in fn:
            if any(fnmatch.fnmatch(f.lower(), g.lower()) for g in globs):
                out.append(os.path.join(dirpath, f))
    out.sort()
    return out[:limit] if limit else out


def main(argv=None):
    ap = argparse.ArgumentParser(description="Fase 3a: parser .skl LostSaga")
    ap.add_argument("--dir", default=r"C:\Users\US3R\rea-work\extracted")
    ap.add_argument("--glob", nargs="+", default=["*.skl"])
    ap.add_argument("--sample", nargs="+", default=[])
    ap.add_argument("--out", default=DEF_OUT)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--all", action="store_true")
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
        print("[find] %d file .skl di %s" % (len(files), root))

    per = {}
    rows = []
    n_exact = n_inexact = n_err = 0
    for p in files:
        rd = BinReader(p)
        try:
            rec = parse_skl(rd)
            enrich(rec)
        except Exception as e:                              # noqa: BLE001
            rec = {"path": p, "bytes": rd.size, "error": "EXC %s" % e}
        rec["path"] = os.path.relpath(p, root).replace("\\", "/")
        rec["bytes"] = rd.size
        rec["eof"] = rd.eof()
        per[rec["path"]] = rec

        if rec.get("error"):
            n_err += 1
        elif rec["eof"]["exact"]:
            n_exact += 1
        else:
            n_inexact += 1

        h = rec.get("hierarchy") or {}
        rows.append([
            rec["path"], rec.get("bytes"), rec.get("magic_ok"),
            rec.get("field_at_4"), rec.get("bone_count"),
            h.get("declared_child_slots"), h.get("n_roots"),
            len(h.get("orphans_no_parent_field") or []),
            len(h.get("children_not_in_skeleton") or []),
            rec.get("linked_skeleton"),
            rec["eof"]["end_offset"], rec["eof"]["file_size"],
            rec["eof"]["residual"], rec["eof"]["exact"],
            rec.get("error"),
        ])

        if not a.no_json:
            jp = os.path.join(out, "skl_%s.json"
                              % os.path.splitext(os.path.basename(p))[0])
            with open(jp, "w", encoding="utf-8") as fh:
                json.dump(rec, fh, indent=1, ensure_ascii=False)

    if not a.quiet:
        print("[eof ] exact=%d inexact=%d error=%d (total %d)"
              % (n_exact, n_inexact, n_err, len(files)))
        print("[out ] %s" % out)

    if not a.no_json:
        with open(os.path.join(out, "skl_index.json"), "w", encoding="utf-8") as fh:
            json.dump({"schema": SCHEMA, "n_files": len(files), "files": per},
                      fh, indent=1, ensure_ascii=False)

    if a.csv:
        with open(os.path.join(out, "skl_summary.csv"), "w", newline="",
                  encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["path", "bytes", "magic_ok", "field_at_4", "bone_count",
                        "child_slots", "roots", "orphans", "dangling_children",
                        "linked_skeleton", "end_offset", "file_size",
                        "residual", "eof_exact", "error"])
            w.writerows(rows)

    with open(os.path.join(out, "skl_summary.md"), "w", encoding="utf-8") as fh:
        fh.write("# `.skl` LostSaga Rebirth — Fase 3a\n\n")
        fh.write("Skrip `parsers/parse_skl.py` · skema `%s`\n\n" % SCHEMA)
        fh.write("| file | ver-candidate | bone | slot child | root | "
                 "yatim | child menggantung | linked | EOF sisa |\n"
                 "|---|--:|--:|--:|--:|--:|--:|---|--:|\n")
        for row in rows:
            fh.write("| `%s` | %s | %s | %s | %s | %s | %s | %s | %s |\n" % (
                row[0], row[3], row[4], row[5], row[6], row[7], row[8],
                row[9] or "-", row[12]))
        fh.write("\nEOF exact: **%d/%d** · error: %d\n"
                 % (n_exact, len(files), n_err))

    return 0 if (n_err == 0 and n_inexact == 0) else 2


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    sys.exit(main(sys.argv[1:]))