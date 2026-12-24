"""Render thumbnail 256x256 GEAR & KOSMETIK dari .glb korpus — jalan DI DALAM Blender.

Kenapa perlu skrip terpisah dari render_hero_portraits.py: portrait hero memakai
RUANG TUBUH (badan + helm/selubung/senjata dirangkai, pivot kaki y=0), sedangkan
kartu Gear/Kosmetik harus menampilkan SATU item ter-framing sendiri. Menggabungkan
keduanya dalam satu skrip akan memaksa tiap kartu heroes punya body ikut ter-load.

Keluaran: <out>/<slug>.png — RGBA latar transparan, autoframe dari bounding box
NYATA item (bukan asumsi ukuran kepala; lihat docs/38 §12.7: `angkorwat03_lface`
berukuran 719x1133x639 cm dan tanpa NORMAL).

KUNCI NAMING (waajib dibaca sebelum mengubah):
  nama file = slug dari stem `mesh` di catalog.json — stem yang DIKENU oleh C#
  (`NexusBackend.CatGear.mesh` / `CatCosmetic.mesh`). Sumber .glb-nya bisa BEDA:
    * gear     -> `mesh` adalah stem .glb-nya langsung (OBSERVED: reaper_scythe_02.glb)
    * kosmetik -> `mesh` adalah stem TEKSTUR (mis. `hair_01_1`), .glb-nya ada di
                 `data/cosmetics/<itemId>.json` `_ls.meshStem` (mis. `bindhair_01`).
  Jadi satu item boleh dirender dari .glb lain tapi tetap disimpan dengan nama
  stem `mesh`, supaya `NxAssetLoader.ItemPortrait(cd.mesh)` langsung ketemu.

Pakai:
  blender -b -P tools/render_item_portraits.py -- \
      --catalog <catalog.json> --out <dir> --size 256 --only "Knight Longsword"

Pilihan: --all, --kind gear|cosmetic|all, --only, --gain, --samples, --engine,
         --research, --corpus, --data, --cache-png, --out, --catalog, --size
"""
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)                      # -I + skrip sibling: wajib eksplisit

import bpy                                    # hanya ada di dalam Blender
import nxl_render_lib as R                    # noqa: E402

_argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def opt(name, default=None):
    if name in _argv:
        i = _argv.index(name)
        if i + 1 < len(_argv):
            return _argv[i + 1]
    return default


def flag(name):
    return name in _argv


CATALOG = opt("--catalog")
OUT = opt("--out")
SIZE = int(opt("--size", "256"))
ONLY = [s.strip().lower() for s in (opt("--only") or "").split(",") if s.strip()]
KIND = (opt("--kind") or "all").lower()       # gear | cosmetic | all
EXPORT_ALL = flag("--all")
GAIN = float(opt("--gain", "1.0"))            # item TIDAK dinaikkan: kartu gear/kosmetik
                                              # sebelumnya terlihat "overexposed"
RESEARCH = opt("--research", r"C:\Users\US3R\rea-work")
CORPUS = opt("--corpus", os.path.join(RESEARCH, "parsed", "catalog"))
DATA = opt("--data", os.path.join(HERE, "..", "data"))
GLB_DIR = os.path.join(RESEARCH, "parsed", "3d", "export")


def _glb_stem_for_cosmetic(item_id):
    """-> stem .glb kosmetik dari data/cosmetics/<itemId>.json, atau ""."""
    p = os.path.join(DATA, "cosmetics", "%d.json" % item_id)
    if not os.path.isfile(p):
        return ""
    try:
        with open(p, encoding="utf-8") as fh:
            o = json.load(fh)
    except (OSError, ValueError):
        return ""
    ls = o.get("_ls") or {}
    return (ls.get("meshStem") or ls.get("glb") or "").strip()


_GEAR_GLB = None


def _gear_glb_by_asset_key():
    """assetKey -> stem .glb gear (resolvedMeshes[0], duplikat `drop_*` dibuang).

    Kenapa perlu: `mesh` di catalog untuk gear adalah stem TEKSTUR
    (OBSERVED: Knight Longsword -> "knight_ironsword", sedangkan .glb-nya
    "knight_sword"). Stem .glb hanya ada di korpus:
    <CORPUS>/catalog_ls_gears.json `gears[].resolvedMeshes`, di-index oleh
    `_ls.assetKey` yang hidup di data/gears/<gearId>.json.
    """
    global _GEAR_GLB
    if _GEAR_GLB is not None:
        return _GEAR_GLB
    out = {}
    try:
        with open(os.path.join(CORPUS, "catalog_ls_gears.json"), encoding="utf-8") as fh:
            gc = json.load(fh)
    except (OSError, ValueError):
        gc = {}
    for g in gc.get("gears") or []:
        ak = g.get("assetKey")
        rm = g.get("resolvedMeshes") or []
        if not ak or not rm:
            continue
        st = os.path.splitext(os.path.basename(str(rm[0])))[0]
        if st and st not in out:
            out[ak] = st
    _GEAR_GLB = out
    return out


def _gear_asset_key(gear_id):
    pats = (os.path.join(DATA, "gears", "%d.json" % gear_id),
            os.path.join(DATA, "gears", "%d-*.json" % gear_id))
    for p in [q for pat in pats for q in glob.glob(pat)]:
        try:
            with open(p, encoding="utf-8") as fh:
                o = json.load(fh)
        except (OSError, ValueError):
            continue
        ak = (o.get("_ls") or {}).get("assetKey")
        if ak:
            return ak
    return ""


def work_list(cat):
    """-> list dict {kind, id, name, outStem, glbStem}.

    Satu entri per stem `mesh` UNIK (beberapa item berbagi mesh yang sama;
    me-render dua kali untuk mesh yang sama hanya wasting Cycles CPU).
    """
    out = []
    seen = {}

    def add(kind, iid, name, ui_stem, glb_stem):
        if not ui_stem:
            return
        if ui_stem in seen:
            return
        seen[ui_stem] = True
        out.append({"kind": kind, "id": iid, "name": name,
                    "outStem": ui_stem, "glbStem": glb_stem or ui_stem})

    if KIND in ("gear", "all"):
        gmap = _gear_glb_by_asset_key()
        for g in cat.get("gear") or []:
            s = (g.get("mesh") or "").strip()
            gid = g.get("gearId")
            glb = gmap.get(_gear_asset_key(gid), "") if gid is not None else ""
            add("gear", gid, g.get("name") or "", s, glb)
    if KIND in ("cosmetic", "all"):
        for c in cat.get("cosmetics") or []:
            s = (c.get("mesh") or "").strip()
            add("cosmetic", c.get("itemId"), c.get("name") or "", s,
                _glb_stem_for_cosmetic(c.get("itemId")))
    if ONLY:
        out = [w for w in out
               if w["name"].lower() in ONLY or w["outStem"].lower() in ONLY
               or w["glbStem"].lower() in ONLY]
    return out


def _resolve_glb(stem):
    """Path .glb untuk satu stem — toleran terhadap dua pola nama korpus.

    OBSERVED 2026-12-22: 1.142 stem unik di catalog.json, 1.129 punya
    "<stem>.glb" tepat. 13 sisanya keluarga `face_*_hw`, dan 3 lagi cuma beda
    huruf besar/kecil. Yang ada di disk:
      * "Boomerang"     -> boomerang.glb          (beda kapitalisasi)
      * "Size_cap"      -> size_cap.glb
      * "projectK_hand" -> projectk_hand.glb
      * "face_100_hw"   -> face_100_hw__extracted__{map,rs}__resource__mesh.glb
        (diekstrak dari arsip resource, BUKAN dari ekspor mesh biasa — jadi
        pencocokan persis tidak pernah menemukannya)
    Urutan: persis -> case-insensitive -> awalan "<stem>__extracted__".
    Untuk varian `map` vs `rs` dipakai `rs` dulu (INFERRED: rs.iop adalah
    arsip resource utama; map.iop khusus peta) dan dipilihkannya DICETAK agar
    bisa dikoreksi kalau ternyata salah.
    """
    p = os.path.join(GLB_DIR, stem + ".glb")
    if os.path.isfile(p):
        return p
    try:
        names = sorted(os.listdir(GLB_DIR))
    except OSError:
        return ""
    want = stem.lower()
    for fn in names:
        if fn.lower().endswith(".glb") and fn[:-4].lower() == want:
            return os.path.join(GLB_DIR, fn)
    hits = [fn for fn in names
            if fn.lower().startswith(want + "__extracted__") and fn.lower().endswith(".glb")]
    if not hits:
        return ""
    hits.sort(key=lambda f: (0 if "__rs__" in f.lower() else 1, f.lower()))
    if len(hits) > 1:
        R.log("  %s: %d kandidat __extracted__, pakai %s" % (stem, len(hits), hits[0]))
    return os.path.join(GLB_DIR, hits[0])


def main():
    if not CATALOG or not OUT:
        R.log("butuh --catalog dan --out")
        return 1
    with open(CATALOG, encoding="utf-8") as fh:
        cat = json.load(fh)
    os.makedirs(OUT, exist_ok=True)

    items = work_list(cat)
    # Resume: PNG yang sudah ada dilewati. --all memaksa render ulang.
    todo = [w for w in items
            if EXPORT_ALL or not os.path.isfile(os.path.join(OUT, R.slug(w["outStem"]) + ".png"))]
    R.log("target %d item (kind=%s): %d sudah ada, %d akan dirender, gain=%.2f"
          % (len(items), KIND, len(items) - len(todo), len(todo), GAIN))

    scene = R.setup_scene(SIZE, int(opt("--samples", "24")), opt("--engine", "CYCLES"))
    cam = R.new_camera()
    tex = R.TexFinder(RESEARCH, opt("--cache-png",
                                    os.path.join(HERE, "..", "game", "Assets", "NexusCache", "ls-assets")))

    done = skipped = nofile = 0
    for w in todo:
        glb = _resolve_glb(w["glbStem"])
        if not glb:
            R.log("SKIP %s (.glb tidak ada)" % w["glbStem"])
            skipped += 1
            nofile += 1
            continue
        R.clear_scene()
        try:
            objs = R.import_glb(glb)
        except Exception as e:
            R.log("SKIP %s (impor gagal: %s)" % (w["glbStem"], e))
            skipped += 1
            continue
        if not objs:
            R.log("SKIP %s (tanpa mesh)" % w["glbStem"])
            skipped += 1
            continue

        bb = R.world_bounds(objs)
        if bb is None:
            R.log("SKIP %s (bounds kosong)" % w["glbStem"])
            skipped += 1
            continue
        lo, hi = bb
        centre = (lo + hi) * 0.5

        # Tekstur: stem .glb sering TANPA map_Kd di .mtl-nya (OBSERVED:
        # bindhair_01_hw.mtl dan knight_sword.mtl sama sekali tidak punya
        # map_Kd), padahal stem TEKSTUR di catalog (`mesh`) punya .dds. Jadi
        # coba stem .glb dulu, lalu stem tekstur.
        t = tex.find(w["glbStem"])
        if t is None and w["outStem"] and w["outStem"] != w["glbStem"]:
            t = tex.find(w["outStem"])
        R.assign(objs, R.make_material(w["glbStem"], t))

        # frame_cam_fit (BUKAN frame_cam): sumbu panjang item bisa apa saja.
        # knight_sword.glb sumbu panjangnya di glTF Z -> Blender Y = arah
        # pandang, jadi framing sumbu-dunia membuatnya tampak dari ujung.
        #
        # Kamera yaw 180 menyorot sepanjang Y. Item TIDAK punya "depan"
        # kanonik seperti hero, jadi bila sumbu Y justru yang terpanjang
        # (OBSERVED: knight_sword 21x91x18 cm) kamera diputar 90 derajat
        # supaya sumbu terpanjang masuk bidang gambar. Ambang 1.5x mencegah
        # cloak (20x42x42) ikut berputar padahal Y-nya hanya sama dengan Z.
        ext = (hi.x - lo.x, hi.y - lo.y, hi.z - lo.z)
        yaw = 90.0 if (ext[1] > 1.5 * max(ext[0], ext[2]) and ext[1] > 0) else 180.0
        R.frame_cam_fit(cam, lo, hi, yaw)
        R.build_lights(centre, max(ext[0], ext[1], ext[2], 0.001), GAIN)

        out_png = os.path.join(OUT, R.slug(w["outStem"]) + ".png")
        scene.render.filepath = out_png
        try:
            bpy.ops.render.render(write_still=True)
        except Exception as e:
            R.log("SKIP %s (render gagal: %s)" % (w["glbStem"], e))
            skipped += 1
            continue
        done += 1
        R.log("%-28s %-9s -> %s  (%.0fx%.0fx%.0f cm)"
              % (w["outStem"], w["kind"], os.path.basename(out_png),
                 hi.x - lo.x, hi.y - lo.y, hi.z - lo.z))

    R.log("selesai: %d render, %d skip (%d .glb tidak ada)" % (done, skipped, nofile))
    return 0


if __name__ == "__main__":
    sys.exit(main())