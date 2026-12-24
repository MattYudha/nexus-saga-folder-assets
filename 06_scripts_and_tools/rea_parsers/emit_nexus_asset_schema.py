#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
emit_nexus_asset_schema.py — manifest identitas aset Nexus Saga.

Skema   : `docs/38-skema-aset-nexus-saga.md`  (nexus.asset.schema.v1)
Keluaran: `parsed/nexus_assets.v1.json`

Tugas skrip ini BUKAN mem-parse ulang geometri. Ia sensus korpus + verifikasi
join antar-family, lalu memplot hasilnya ke dalam namespace `nexus.*` supaya
sebuah AI yang membaca manifest ini melihat **satu pustaka aset Nexus Saga**,
bukan sembilan tumpukan file dari game lain.

Satu walk `extracted/` dipakai bersama oleh sensus, join, dan --per-asset
(`scan`). `lsmodel.read_model_cfg` dipakai untuk membaca deskriptor `#MODEL_CFG`
supaya angka join di manifest = angka join di doc 38 §4.

PENTING (dipelajari saat skrip ini ditulis): `lsmodel.ModelIndex.resolve_mesh`
hanya mencari `<nama>.msh` / `.txt` / `.dds` — **tidak** `.skl` dan **tidak**
`.ani`. Jadi join skeleton/animasi TIDAK boleh diukur lewat situ; ukur lewat
stem index di bawah (lowercase, sama seperti `_lookup` lsmodel).

Dipakai:
    python -I parsers/emit_nexus_asset_schema.py
    python -I parsers/emit_nexus_asset_schema.py --per-asset
    python -I parsers/emit_nexus_asset_schema.py --out C:\\path\\lain.json

`-I` wajib (lihat aturan kerja): `-I` membuat direktori skrip TIDAK masuk
`sys.path`, jadi `lsmodel` di-impor lewat sys.path.insert eksplisit di bawah.
"""

import argparse
import collections
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import lsmodel  # noqa: E402  (reader #MODEL_CFG yang sudah ada)

ROOT = r"C:\Users\US3R\rea-work"
DEFAULT_OUT = os.path.join(ROOT, "parsed", "nexus_assets.v1.json")
SCHEMA = "nexus.asset.schema.v1"
NAMESPACE = "nexus"
GENERATED_AT = "2026-12-22"

# ---------------------------------------------------------------- domain ----
EXT_DOMAIN = {
    ".ani": "anim",
    ".msh": "mesh",
    ".skl": "rig",
    ".cms": "collide",
    ".edg": "terrain",
    ".fx": "shader",
    ".fxo": "shader",
    ".xml": "ui",
    ".wav": "audio",
    ".ogg": "audio",
    ".mp3": "audio",
    ".flac": "audio",
    ".sfk": "audio",
    ".dat": "table",
    ".ttf": "font",
    ".dds": "tex",
    ".tga": "tex",
    ".bmp": "tex",
    ".png": "tex",
    ".ini": "config",
    ".lua": "config",
}

# Folder induk -> domain untuk `.txt` (dicek relative ke root pac).
# URUTAN PENTING: prefix paling spesifik dulu. `shader` ada di <root>/shader/
# (BUKAN <root>/resource/shader/), isinya 31 `group.txt` = deskriptor grup shader.
TXT_DOMAIN = (
    ("resource/effect", "vfx"),
    ("resource/material", "mat"),
    ("resource/model", "assembly"),
    ("resource/animation", "anim"),
    ("shader", "shader"),
    ("resource/text", "text"),
)

# `.txt` di path PERSIS ini — prefix saja tidak cukup.
# `extracted/map/resource/text.txt` (12,7 MB) duduk langsung di `resource/`,
# di luar `resource/text/`, jadi tidak tertangkap prefix mana pun.
TXT_EXACT = {
    "resource/text.txt": "text",
}

# Bukan aset: jejak tooling / artefak ekstraksi.
NOISE_EXT = {".bak", ".db", ".iop", "._ani"}

# Domain yang DEKLARATIF (doc 38 §2.1). Dua pertama = sisi Nexus Saga (belum ada
# di korpus, tapi ikut dipakai manifest saat aset authored masuk). Sisanya = korpus.
# `config` dan `assembly` WAJIB ada di sini — keduanya benar-benar dihasilkan
# `domain_of()`; dulu hilang dari daftar dan bikin manifest tak konsisten dengan doc.
DOMAINS = ["hero", "gear",
           "anim", "mesh", "rig", "collide", "vfx", "mat", "tex",
           "shader", "ui", "audio", "table", "terrain", "font", "text",
           "config", "assembly"]


def domain_of(relpath, ext):
    """Domain sebuah file. `relpath` relatif ke root pac, memakai '/'."""
    if ext in NOISE_EXT:
        return None
    if ext == ".txt":
        low = relpath.lower()
        if low in TXT_EXACT:
            return TXT_EXACT[low]
        for prefix, dom in TXT_DOMAIN:
            if low.startswith(prefix + "/"):
                return dom
        return "text"
    return EXT_DOMAIN.get(ext, "other")


# ------------------------------------------------------------- satu walk ----
def scan(root):
    """SATU os.walk atas kedua pac. Kembalikan (rows, stems).

    rows  : list dict per file (pack, rel, folder, name, ext, stem, bytes, domain)
    stems : {ext_lower: set(stem_lower)}  — indeks join, case-insensitive
            (sengaja lowercase: lsmodel._lookup juga menurunkan nama dengan .lower())
    """
    rows = []
    stems = collections.defaultdict(set)
    for tag in ("rs", "map"):
        base = os.path.join(root, "extracted", tag)
        if not os.path.isdir(base):
            continue
        for dirpath, _dn, files in os.walk(base):
            rel_dir = os.path.relpath(dirpath, base).replace("\\", "/")
            if rel_dir == ".":
                rel_dir = ""
            for name in files:
                ext = os.path.splitext(name)[1].lower()
                stem = os.path.splitext(name)[0]
                try:
                    sz = os.path.getsize(os.path.join(dirpath, name))
                except OSError:
                    sz = 0
                rel = (rel_dir + "/" if rel_dir else "") + name
                rows.append({"pack": tag, "rel": rel, "folder": rel_dir or ".",
                             "name": name, "ext": ext, "stem": stem,
                             "bytes": sz, "domain": domain_of(rel, ext)})
                stems[ext].add(stem.lower())
    return rows, stems


def msh_locations(rows):
    """stem(.msh, lower) -> Counter(pack). Untuk tahu geometri hidup di pac mana."""
    out = collections.defaultdict(collections.Counter)
    for r in rows:
        if r["ext"] == ".msh":
            out[r["stem"].lower()][r["pack"]] += 1
    return out


# --------------------------------------------------------------- sensus -----
def census(rows):
    per_domain = collections.OrderedDict()
    per_ext = collections.Counter()
    ext_bytes = collections.Counter()
    noise = collections.Counter()
    total = 0
    total_bytes = 0
    for r in rows:
        total += 1
        total_bytes += r["bytes"]
        per_ext[r["ext"] or "(none)"] += 1
        ext_bytes[r["ext"] or "(none)"] += r["bytes"]
        if r["domain"] is None:
            noise[r["ext"] or "(none)"] += 1
            continue
        d = per_domain.setdefault(r["domain"], {"files": 0, "bytes": 0,
                                                "exts": collections.Counter(),
                                                "folders": collections.Counter()})
        d["files"] += 1
        d["bytes"] += r["bytes"]
        d["exts"][r["ext"] or "(none)"] += 1
        d["folders"][r["folder"]] += 1
    return {"totalFiles": total, "totalMiB": round(total_bytes / 1048576.0, 1),
            "perDomain": per_domain, "perExt": per_ext, "extBytes": ext_bytes,
            "noise": noise}


def domain_summary(c):
    out = collections.OrderedDict()
    for dom in sorted(c["perDomain"], key=lambda k: -c["perDomain"][k]["files"]):
        d = c["perDomain"][dom]
        out[dom] = {"files": d["files"], "mib": round(d["bytes"] / 1048576.0, 1),
                    "exts": dict(sorted(d["exts"].items(), key=lambda kv: -kv[1])),
                    "folders": dict(sorted(d["folders"].items(), key=lambda kv: -kv[1])[:6])}
    return out


# ------------------------------------------------------- join #MODEL_CFG ----
# Baris MESH_LIST yang BUKAN referensi nyata: komentar `;...` dan sentinel
# `none_phy` ("tanpa mesh"). Dikeluarkan dari denominator — lihat doc 38 §4.
def is_real_ref(s):
    return bool(s) and not s.startswith(";") and s != "none_phy"


def _strip_ext(s, ext):
    return s[:-len(ext)] if s.lower().endswith(ext) else s


def model_graph(rows, stems, mshloc, limit_report=12):
    """Join rate #MODEL_CFG -> .skl / .ani / .msh / .txt."""
    descs = [r for r in rows if r["domain"] == "assembly" and r["ext"] == ".txt"]
    n_desc = len(descs)
    refs = {"mesh": [0, 0], "skeleton": [0, 0], "animation": [0, 0], "effect": [0, 0]}
    distinct = {"mesh": set(), "animation": set()}
    unres = collections.Counter()
    by_pack = collections.Counter()
    sections = collections.Counter()

    for r in descs:
        m = lsmodel.read_model_cfg(os.path.join(ROOT, "extracted", r["pack"],
                                                r["rel"].replace("/", os.sep)))
        for sec in m["order"]:
            sections[sec] += len(m["raw"].get(sec, []))

        for s in m["skeleton"]:
            refs["skeleton"][0] += 1
            if _strip_ext(s, ".skl").lower() in stems[".skl"]:
                refs["skeleton"][1] += 1

        for s in m["animation_list"]:
            refs["animation"][0] += 1
            distinct["animation"].add(s)
            if _strip_ext(s, ".ani").lower() in stems[".ani"]:
                refs["animation"][1] += 1

        for s in m["mesh_list"]:
            if not is_real_ref(s):
                continue
            refs["mesh"][0] += 1
            distinct["mesh"].add(s)
            k = s.lower()
            if k in stems[".msh"]:
                refs["mesh"][1] += 1
                for pack, n in mshloc.get(k, {}).items():
                    by_pack[pack] += n
            else:
                unres[s] += 1

        for s in m["raw"].get("EFFECT_LIST", []):
            tok = s.split()[0] if s.split() else ""
            if not tok:
                continue
            refs["effect"][0] += 1
            if _strip_ext(tok, ".txt").lower() in stems[".txt"]:
                refs["effect"][1] += 1

    def pct(pair):
        return round(100.0 * pair[1] / pair[0], 1) if pair[0] else None

    joins = collections.OrderedDict()
    for k in ("mesh", "skeleton", "animation", "effect"):
        j = {"refs": refs[k][0], "resolved": refs[k][1], "pct": pct(refs[k])}
        if k in distinct:
            j["distinctStems"] = len(distinct[k])
        joins[k] = j
    joins["mesh"]["byPack"] = dict(by_pack.most_common())

    return {"descriptors": n_desc, "joins": joins,
            "sections": dict(sections.most_common()),
            "meshUnresolved": {"total": sum(unres.values()),
                               "top": dict(unres.most_common(limit_report))},
            "denominatorNote": ("refs['mesh'] membuang baris komentar ';' dan sentinel "
                                "'none_phy'; pencocokan stem CASE-INSENSITIVE (doc 38 §4)")}


# --------------------------------------------------- artefak turunan --------
def derived(root):
    """Angka dari hasil parser yang SUDAH ada di parsed/ (jangan dihitung ulang)."""
    out = collections.OrderedDict()
    pj = os.path.join(root, "parsed", "combat", "index.json")
    if os.path.isfile(pj):
        try:
            d = json.load(open(pj, encoding="utf-8"))
            out["combat"] = {k: d[k] for k in ("schema", "available", "csv_rows", "n")
                             if k in d}
        except Exception as e:
            out["combat"] = {"error": repr(e)}
    ej = os.path.join(root, "parsed", "3d", "export", "export_index.json")
    if os.path.isfile(ej):
        try:
            d = json.load(open(ej, encoding="utf-8"))
            out["export3d"] = {"entries": d.get("n"), "errors": d.get("errors"),
                               "files": d.get("files")}
        except Exception as e:
            out["export3d"] = {"error": repr(e)}
    return out


# ----------------------------------------------------------- per-asset ------
def asset_rows(rows):
    """Daftar assetKey lengkap. Stem collide dalam domain sama -> wajib folder induk."""
    seen = collections.Counter()
    for r in rows:
        if r["domain"] is None:
            continue
        seen[(r["domain"], r["stem"])] += 1
    out = []
    for r in rows:
        if r["domain"] is None:
            continue
        k = (r["domain"], r["stem"])
        key = "%s/%s" % (r["domain"], r["stem"])
        if seen[k] > 1:
            tag = r["folder"].replace("/", "__").replace("\\", "__") or "root"
            key = "%s/%s__%s" % (r["domain"], r["stem"], tag)
        out.append({"assetKey": key, "domain": r["domain"], "stem": r["stem"],
                    "ext": r["ext"], "pack": r["pack"], "folder": r["folder"],
                    "sourcePath": "%s/%s" % (r["pack"], r["rel"])})
    return out


# ---------------------------------------------------------------- main ------
def build(argv=None):
    ap = argparse.ArgumentParser(description="Manifest identitas aset Nexus Saga (doc 38)")
    ap.add_argument("--root", default=ROOT)
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--per-asset", action="store_true",
                    help="sertakan daftar assetKey lengkap (±86k entri)")
    ap.add_argument("--no-json", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args(argv)

    rows, stems = scan(a.root)
    mshloc = msh_locations(rows)
    c = census(rows)
    mg = model_graph(rows, stems, mshloc)
    dv = derived(a.root)

    manifest = collections.OrderedDict()
    manifest["$schema"] = SCHEMA
    manifest["namespace"] = NAMESPACE
    manifest["generatedFrom"] = "rea-work/extracted (rs.iop + map.iop)"
    manifest["generatedAt"] = GENERATED_AT
    manifest["spec"] = "docs/38-skema-aset-nexus-saga.md"
    manifest["domains"] = DOMAINS
    manifest["identity"] = collections.OrderedDict([
        ("assetKey", "string  <domain>/<slug>  — stabil, unik, BUKAN nama berkas"),
        ("assetId", "int  — numerik per-domain, dari manifest"),
    ])
    manifest["lifecycle"] = ["corpus", "parsed", "authored", "shipped"]
    manifest["census"] = collections.OrderedDict([
        ("totalFiles", c["totalFiles"]),
        ("totalMiB", c["totalMiB"]),
        ("byDomain", domain_summary(c)),
        ("byExt", dict(c["perExt"].most_common())),
        ("extMiB", {k: round(v / 1048576.0, 1)
                    for k, v in sorted(c["extBytes"].items(), key=lambda kv: -kv[1])}),
        ("noiseExcluded", dict(c["noise"].most_common())),
    ])
    manifest["graphs"] = collections.OrderedDict([("model", mg), ("derived", dv)])
    if a.per_asset:
        ar = asset_rows(rows)
        manifest["assetCount"] = len(ar)
        manifest["assets"] = ar

    if not a.no_json:
        d = os.path.dirname(a.out)
        if d and not os.path.isdir(d):
            os.makedirs(d)
        with open(a.out, "w", encoding="utf-8") as fh:
            json.dump(manifest, fh, indent=2, ensure_ascii=False, sort_keys=False)
            fh.write("\n")

    if not a.quiet:
        print("=== %s ===" % SCHEMA)
        print("total file            : %d  (%.1f MiB)" % (c["totalFiles"], c["totalMiB"]))
        print("noise dikeluarkan     : %d  %s" % (sum(c["noise"].values()),
                                                  dict(c["noise"].most_common())))
        print("\n%-10s %8s %10s" % ("DOMAIN", "FILES", "MiB"))
        for dom, v in domain_summary(c).items():
            print("%-10s %8d %10.1f" % (dom, v["files"], v["mib"]))
        print("\n=== join #MODEL_CFG (descriptors=%d) ===" % mg["descriptors"])
        for k, v in mg["joins"].items():
            extra = ""
            if "byPack" in v:
                extra = "  byPack=%s" % v["byPack"]
            print("  %-10s refs=%-6d resolved=%-6d %5s%%  distinct=%s%s"
                  % (k, v["refs"], v["resolved"], v["pct"], v.get("distinctStems", "-"), extra))
        print("  mesh unresolved: %d  top=%s"
              % (mg["meshUnresolved"]["total"], list(mg["meshUnresolved"]["top"])[:6]))
        if dv:
            print("\n=== artefak turunan ===")
            print(" ", json.dumps(dv, ensure_ascii=False)[:400])
        if a.per_asset:
            print("\nassets: %d entri" % manifest["assetCount"])
        if not a.no_json:
            print("\nwritten: %s" % a.out)
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    sys.exit(build())