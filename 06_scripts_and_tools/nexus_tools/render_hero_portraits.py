"""Render portrait 256x256 dari .glb korpus REA — jalan DI DALAM Blender.

Kenapa Blender dan bukan kamera Unity: .glb ada di luar Assets/ (di rea-work),
jadi Unity hanya bisa membacanya lewat NxGltfMesh saat runtime; tidak ada jalur
editor yang murah untuk me-raster jadi PNG. Blender 5.3 sudah terpasang dan
impor glTF-nya bawaan.

Fase 4c poin 3: selain mesh badan, portrait SEKARANG juga merangkai mesh gear
bawaan hero (helm/selubung/senjata dari `assembly.gearMeshes` korpus) supaya
karakter tidak tampak tanpa kepala. Semua bagian berada dalam SATU ruang tubuh
absolut (y=0 tanah), jadi tidak perlu dipindah — cukup diimpor berdampingan
(temuan docs/38 §11.1).

Pakai:
  blender -b -P tools/render_hero_portraits.py -- \
      --catalog <catalog.json> --out <dir> --size 256 --only "Iron Knight"

Kategori gear bawaan diambil dari **catalog.json** (`gear[].heroId` +
`gear[].mesh`, dinormalkan ke stem .glb lewat `_ls.assetKey`). Sengaja BUKAN
`catalog_ls_heroes.json` `assembly.gearMeshes` — daftar itu berisi semua mesh
yang DIREFERENSI assembly, bukan yang dipakai hero (lihat `_gear_stems_by_hero`).
Hero tanpa gear di catalog (TITAN-01/PULSE-X) tetap badan saja.

Pilihan: --corpus, --data, --no-assemble, --gain <f>, --all, --yaw, --size,
         --samples, --engine, --research, --out, --catalog, --only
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
ONLY = [s.strip() for s in (opt("--only") or "").split(",") if s.strip()]
YAW = float(opt("--yaw", "180"))             # OBSERVED: yaw 0 = PENYUNGGUR, 180 = DEPAN
EXPORT_ALL = flag("--all")                   # paksa render ulang walau PNG sudah ada
ASSEMBLE = not flag("--no-assemble")
GAIN = float(opt("--gain", "1.15"))          # poin 3: "agak redup" -> naikkan sedikit
RESEARCH = opt("--research", r"C:\Users\US3R\rea-work")
CORPUS = opt("--corpus", os.path.join(RESEARCH, "parsed", "catalog"))
DATA = opt("--data", os.path.join(HERE, "..", "data", "heroes"))
GLB_DIR = os.path.join(RESEARCH, "parsed", "3d", "export")


GEAR_DATA = os.path.join(HERE, "..", "data", "gears")
_GEAR_CACHE = None


def _asset_key_to_glb():
    """assetKey -> stem .glb (resolvedMeshes[0]). Sama dengan resolver di
    render_item_portraits.py: `mesh` catalogkadang stem .glb langsung, kadang
    stem TEKSTUR (OBSERVED: Knight Longsword -> "knight_ironsword" sedangkan
    .glb-nya "knight_sword")."""
    out = {}
    try:
        with open(os.path.join(CORPUS, "catalog_ls_gears.json"), encoding="utf-8") as fh:
            gc = json.load(fh)
    except (OSError, ValueError):
        return out
    for g in gc.get("gears") or []:
        ak = g.get("assetKey")
        rm = g.get("resolvedMeshes") or []
        if not ak or not rm:
            continue
        st = os.path.splitext(os.path.basename(str(rm[0])))[0]
        if st and st not in out:
            out[ak] = st
    return out


def _gear_glb_stem(gear, amap):
    """Satu entri catalog.gear -> stem .glb.

    Urutan: (1) stem `mesh` catalog bila `<mesh>.glb` benar-benar ada;
    (2) `resolvedMeshes[0]` dari `_ls.assetKey`; (3) `mesh` apa adanya.

    Kenapa (1) dulu (OBSERVED 2026-12-22): assetKey "gear/013-victory-shield"
    resolve ke `drop_victory_shield` — versi "drop" dari item YANG SAMA. Saringan
    `drop_*` yang diwarisi dari `assembly.gearMeshes` membuang keempat gear
    Victory Defender sekaligus, jadi hero itu ter-render tanpa gear sama sekali.
    Dengan catalog sebagai sumber tidak ada duplikat lagi, jadi `drop_*` tidak
    perlu disaring — cukup didahulukan stem langsung bila filenya ada.
    """
    m = (gear.get("mesh") or "").strip()
    if m and os.path.isfile(os.path.join(GLB_DIR, m + ".glb")):
        return m
    ak = ""
    gid = gear.get("gearId")
    if gid is not None:
        for q in [q for pat in (os.path.join(GEAR_DATA, "%s.json" % gid),
                                os.path.join(GEAR_DATA, "%s-*.json" % gid))
                  for q in glob.glob(pat)]:
            try:
                with open(q, encoding="utf-8") as fh:
                    o = json.load(fh)
            except (OSError, ValueError):
                continue
            ak = (o.get("_ls") or {}).get("assetKey") or ""
            if ak:
                break
    if ak and ak in amap:
        return amap[ak]
    return m


def _gear_stems_by_hero():
    """-> {namaHero: [stem .glb gear bawaan]}.

    Sumber UTAMA **catalog.json** (`gear[].heroId` + `gear[].mesh`), ditambah
    mesh `assembly.gearMeshes` yang lolos saringan junk — lihat komentar di
    dalam fungsi untuk kenapa keduanya diperlukan.

    Kenapa diganti (OBSERVED 2026-12-22, Human Man): `assembly.gearMeshes` adalah
    DAFTAR MESH YANG DIREFERENSI assembly itu, bukan yang dipakai hero. Human
    Man punya 33 entri termasuk `detector`, `detector_01`, `flag_nor`,
    `none_phy`, dan 8× `equip_object_*` — di portrait hasilnya dua bidang
    abu-abu melayang di samping badan. Catalog memberi tepat 4 gear yang dimiliki
    hero itu (heroId 2 -> reaper_scythe_02, reaper_body_02, angel_ring,
    reaper_scroll_02), dan 221/221 hero punya gear di catalog, jadi tidak ada
    hero yang kehilangan gear karena perubahan ini.
    """
    global _GEAR_CACHE
    if _GEAR_CACHE is not None:
        return _GEAR_CACHE
    out = {}
    try:
        with open(CATALOG, encoding="utf-8") as fh:
            cat = json.load(fh)
    except (OSError, ValueError):
        cat = {}
    names = {}
    for h in cat.get("heroes") or []:
        if h.get("heroId") is not None:
            names[h["heroId"]] = h.get("name") or ""
    amap = _asset_key_to_glb()
    for g in cat.get("gear") or []:
        n = names.get(g.get("heroId"))
        if not n:
            continue
        st = _gear_glb_stem(g, amap)
        lst = out.setdefault(n, [])
        if st and not st.startswith("drop_") and st not in lst:
            lst.append(st)

    # Tambahan: mesh dari `assembly.gearMeshes` yang BUKAN junk.
    # Kenapa masih diambil walau catalog sudah presisi (OBSERVED 2026-12-22):
    # `human_body.glb` TIDAK punya kepala — badan saja dari leher ke bawah.
    # Kepala Human Man datang dari `reaper_hat_02`, yang TIDAK terdaftar sebagai
    # gear di catalog (base model `animodel/sp2_human_man.txt` tidak pernah
    # diekspor; `baseModelReason` bilang tautan hero->base model = UNKNOWN).
    # Aman karena 60/349 hero yang daftarnya kotor isinya mayoritas hanya
    # `none_phy`, dan sisanya disaring di bawah.
    JUNK = ("drop_", "equip_object_", "none_phy", "detector", "flag_nor")
    try:
        with open(os.path.join(CORPUS, "catalog_ls_heroes.json"), encoding="utf-8") as fh:
            hc = json.load(fh)
    except (OSError, ValueError):
        hc = {}
    by_src = {}
    for p in glob.glob(os.path.join(DATA, "*.json")):
        try:
            with open(p, encoding="utf-8") as fh:
                o = json.load(fh)
        except (OSError, ValueError):
            continue
        s = (o.get("_ls") or {}).get("sourceId")
        if s and o.get("name"):
            by_src[s] = o["name"]
    for h in hc.get("heroes") or []:
        n = by_src.get(h.get("sourceId"))
        if not n:
            continue
        lst = out.setdefault(n, [])
        for m in (h.get("assembly") or {}).get("gearMeshes") or []:
            st = os.path.splitext(os.path.basename(str(m)))[0]
            if not st or st.startswith(JUNK):
                continue
            if st not in lst:
                lst.append(st)

    _GEAR_CACHE = out
    return out


def gear_stems_for(name):
    """-> list stem .glb gear bawaan hero (helm/selubung/senjata), atau []."""
    return list(_gear_stems_by_hero().get(name) or [])


def main():
    if not CATALOG or not OUT:
        R.log("butuh --catalog dan --out")
        return 1
    with open(CATALOG, encoding="utf-8") as fh:
        cat = json.load(fh)
    heroes = [h for h in cat["heroes"] if (h.get("mesh") or "").strip()]
    if ONLY:
        heroes = [h for h in heroes if h["name"] in ONLY]
    os.makedirs(OUT, exist_ok=True)

    # Resume: PNG yang sudah ada dilewati supaya run ulang cepat (217 hero x Cycles
    # CPU itu mahal). --all memaksa render ulang SEMUA — dipakai setelah katalog
    # berubah, mis. clean_name() mengganti nama hero sehingga slug-nya pindah.
    todo = [h for h in heroes
            if EXPORT_ALL or not os.path.isfile(os.path.join(OUT, R.slug(h["name"]) + ".png"))]
    R.log("target %d hero: %d sudah punya PNG (dilewati), %d akan dirender, yaw=%.0f assemble=%s gain=%.2f"
          % (len(heroes), len(heroes) - len(todo), len(todo), YAW, ASSEMBLE, GAIN))
    heroes = todo

    scene = R.setup_scene(SIZE, int(opt("--samples", "24")), opt("--engine", "CYCLES"))
    cam = R.new_camera()
    tex = R.TexFinder(RESEARCH, opt("--cache-png",
                                    os.path.join(HERE, "..", "game", "Assets", "NexusCache", "ls-assets")))

    done = skipped = 0
    for h in heroes:
        stem = h["mesh"].strip()
        glb = os.path.join(GLB_DIR, stem + ".glb")
        if not os.path.isfile(glb):
            R.log("SKIP %s (glb tidak ada)" % stem)
            skipped += 1
            continue
        R.clear_scene()
        try:
            parts = [(stem, R.import_glb(glb))]
        except Exception as e:
            R.log("SKIP %s (impor gagal: %s)" % (stem, e))
            skipped += 1
            continue
        if not parts[0][1]:
            R.log("SKIP %s (tanpa mesh)" % stem)
            skipped += 1
            continue

        # Rangkai gear bawaan (poin 3). Gagal impor satu bagian TIDAK menggagalkan
        # hero — cukup dicatat, badan tetap ter-render.
        extras = gear_stems_for(h["name"]) if ASSEMBLE else []
        # Gear "Armor" sering ber-mesh SAMA dengan badan hero (OBSERVED: Iron
        # Knight 10101 -> knight_body). Mengimpornya dua kali hanya menumpuk
        # geometri di tempat yang sama, jadi buang yang stem-nya = stem badan.
        extras = [s for s in extras if s != stem]
        added = []
        for es in extras:
            eg = os.path.join(GLB_DIR, es + ".glb")
            if not os.path.isfile(eg):
                continue
            try:
                objs = R.import_glb(eg)
            except Exception:
                continue
            if objs:
                added.append((es, objs))

        meshes = [o for _s, objs in parts for o in objs] + [o for _s, objs in added for o in objs]
        bb = R.world_bounds(meshes)
        if bb is None:
            R.log("SKIP %s (tanpa mesh)" % stem)
            skipped += 1
            continue
        lo, hi = bb
        centre = (lo + hi) * 0.5

        # Tiap bagian pakai tekstur MILIKNYA sendiri (badan dan helm punya .mtl
        # berbeda); glTF korpus images=0 jadi material dibuat ulang di sini.
        for s, objs in parts + added:
            t = tex.find(s)
            R.assign(objs, R.make_material(s, t))

        R.log("%-22s mesh=%d+%d gear=[%s]" % (stem, len(parts[0][1]), len(added),
                                              ",".join(s for s, _ in added) or "-"))

        height = hi.z - lo.z
        width = hi.x - lo.x
        # frame_cam_fit = framing dari PROYEKSI bbox, bukan sumbu dunia. Untuk
        # hero yang tegak hasilnya sama, tapi ia tetap benar bila ada gear yang
        # sumbu panjangnya tidak tegak lurus pandang (lihat docs/38 §12.7).
        R.frame_cam_fit(cam, lo, hi, YAW)
        R.build_lights(centre, max(height, width, 0.001), GAIN)

        out_png = os.path.join(OUT, R.slug(h["name"]) + ".png")
        scene.render.filepath = out_png
        try:
            bpy.ops.render.render(write_still=True)
        except Exception as e:
            R.log("SKIP %s (render gagal: %s)" % (stem, e))
            skipped += 1
            continue
        done += 1
        R.log("%-22s -> %s" % (h["name"], os.path.basename(out_png)))

    R.log("selesai: %d render, %d skip" % (done, skipped))
    return 0


if __name__ == "__main__":
    sys.exit(main())