#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
lsmodel.py — pembaca deskriptor `#MODEL_CFG` LostSaga Rebirth + resolver nama mesh telanjang.

Dipakai bersama oleh Fase 1 (parse_combat_ini.py: rantai model) dan Fase 3
(parse_msh.py / parse_skl.py: daftar mesh & skeleton yang harus di-parse).

STRUKTUR (OBSERVED, contoh `extracted/rs/resource/model/animodel/sp2_human_man.txt`):

    #MODEL_CFG
    #SKELETON
    human_man.skl
    #ANIMATION_LIST
    public_delay.ani
    ...
    #ANIMATION_LIST_END
    #AABOX
    -14.00 0.00 -14.00
    14.00 160.00 14.00
    #SPHERE
    0.00 80.00 0.00
    80.00
    #MODEL_COLOR
    243 210 143
    #MESH_LIST
    human_face_1
    hair_01
    human_body
    default_hand
    #MESH_LIST_END
    #MODEL_END

CATATAN PENTING (OBSERVED):
  * `#MESH_LIST` berisi NAMA TELANJANG tanpa ekstensi. Resolver di bawah
    memetakan ke `map/resource/mesh/<nama>.msh` (geometri),
    `rs/resource/material/<nama>.txt` (material, gaya Ogre),
    dan `map/resource/texture/<nama>.dds` (tekstur, ikut konvensi).
  * Aset TERSEBAR di dua arsip: `rs.iop` = skeleton/animasi/material/effect,
    `map.iop` = mesh/tekstur/collision/audio. Jadi resolver WAJIB cek dua root.
  * `staticmodel/*.txt` memakai blok yang SAMA tanpa `#SKELETON`/`#ANIMATION_LIST`
    (hanya AABOX/SPHERE/MODEL_COLOR/MESH_LIST) — jadi section boleh absen.
"""

import os
import sys

__all__ = ["read_model_cfg", "resolve_mesh", "ModelIndex"]

_NUM = ("-0.00",)


def _f(s):
    try:
        return float(s)
    except ValueError:
        return s


def read_model_cfg(path):
    """#MODEL_CFG -> dict(section -> [baris]). Baris dipertahankan apa adanya."""
    with open(path, "rb") as fh:
        b = fh.read()
    for codec, errs in (("utf-8", "strict"), ("cp949", "strict"),
                        ("cp949", "replace"), ("latin-1", "replace")):
        try:
            text = b.decode(codec, errs)
            break
        except UnicodeDecodeError:
            continue
    else:
        text = b.decode("latin-1", "replace")
        codec = "latin-1"

    sections = {}
    order = []
    cur = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("#"):
            cur = line.lstrip("#").strip()
            if cur not in sections:
                sections[cur] = []
                order.append(cur)
            continue
        if cur is not None:
            sections[cur].append(line)

    out = {
        "path": os.path.abspath(path),
        "bytes": len(b),
        "codec": codec,
        "order": order,
        "raw": sections,
        "skeleton": [s for s in sections.get("SKELETON", [])],
        "animation_list": list(sections.get("ANIMATION_LIST", [])),
        "mesh_list": list(sections.get("MESH_LIST", [])),
    }
    ab = sections.get("AABOX") or []
    if len(ab) >= 2:
        out["aabox"] = {"min": [_f(x) for x in ab[0].split()],
                        "max": [_f(x) for x in ab[1].split()]}
    sp = sections.get("SPHERE") or []
    if sp:
        out["sphere"] = {"center": [_f(x) for x in sp[0].split()],
                         "radius": _f(sp[1]) if len(sp) > 1 else None}
    mc = sections.get("MODEL_COLOR") or []
    if mc:
        out["model_color"] = [_f(x) for x in mc[0].split()]
    return out


class ModelIndex(object):
    """Index nama-file -> path, per root, dibangun sekali (O(n) bukan O(n*m))."""

    def __init__(self, rs_root, map_root):
        self.roots = (("rs", rs_root), ("map", map_root))
        self._idx = {}
        for tag, root in self.roots:
            d = {}
            for dirpath, _dn, fn in os.walk(root):
                for name in fn:
                    d.setdefault(name.lower(), []).append(
                        os.path.relpath(os.path.join(dirpath, name), root).replace("\\", "/"))
            self._idx[tag] = d

    def _lookup(self, name, limit=4):
        bn = os.path.basename(name.replace("\\", "/")).lower()
        hits = []
        for tag, _root in self.roots:
            for rel in self._idx[tag].get(bn, [])[:limit]:
                hits.append("%s/%s" % (tag, rel))
        return hits

    def resolve_mesh(self, bare_name):
        """Nama mesh telanjang -> (msh, material_txt, texture)."""
        bare = bare_name.strip().replace("\\", "/")
        if not bare:
            return {"mesh": [], "material": [], "texture": []}
        if "." not in os.path.basename(bare):
            return {"mesh": self._lookup(bare + ".msh"),
                    "material": self._lookup(bare + ".txt"),
                    "texture": self._lookup(bare + ".dds")}
        return {"mesh": self._lookup(bare), "material": [], "texture": []}


def main(argv):
    import argparse
    ap = argparse.ArgumentParser(description="Baca deskriptor #MODEL_CFG + resolve mesh telanjang")
    ap.add_argument("paths", nargs="*", help="file .txt #MODEL_CFG")
    ap.add_argument("--rs", default=r"C:\Users\US3R\rea-work\extracted\rs")
    ap.add_argument("--map", default=r"C:\Users\US3R\rea-work\extracted\map")
    a = ap.parse_args(argv)
    if not a.paths:
        print(__doc__)
        return 0
    idx = ModelIndex(a.rs, a.map)
    for p in a.paths:
        m = read_model_cfg(p)
        print("=== %s (%d B, codec=%s) ===" % (os.path.basename(p), m["bytes"], m["codec"]))
        print("  skeleton      : %s" % m["skeleton"])
        print("  animation_list: %d -> %s" % (len(m["animation_list"]), m["animation_list"][:5]))
        print("  mesh_list     : %s" % m["mesh_list"])
        print("  aabox         : %s" % m.get("aabox"))
        print("  sphere        : %s" % m.get("sphere"))
        print("  model_color   : %s" % m.get("model_color"))
        for name in m["mesh_list"]:
            r = idx.resolve_mesh(name)
            print("    mesh %-18s -> msh=%s mat=%s tex=%s" % (
                name, r["mesh"][:1], r["material"][:1], r["texture"][:1]))
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    sys.exit(main(sys.argv[1:]))