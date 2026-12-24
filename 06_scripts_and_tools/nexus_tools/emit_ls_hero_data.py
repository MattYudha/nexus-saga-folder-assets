#!/usr/bin/env python3
"""
emit_ls_hero_data.py — jembatan korpus REA → folder `data/` yang diedit manusia.

Rantai lengkapnya:

    rea-work/parsed/**            (hasil parser REA)
      -> tools/import_lostsaga_to_nexus.py   -> parsed/catalog/catalog_ls_*.json
      -> tools/emit_ls_hero_data.py          -> data/heroes|gears|cosmetics/*.json   <-- INI
      -> tools/build_catalog.py              -> backend catalog.json
                                              -> game/.../Data/combat_moves.json
      -> NexusMoveBaker.cs  (Nexus ▸ Bake Combat Moves) -> NxRoster/NxHeroConfig/NxMoveAsset

Kenapa jembatan ini terpisah: `build_catalog.py` adalah satu-satunya konsumen
`data/`, dan ia memvalidasi ketat (4 gear default per hero, heroId 0..254,
event type tertutup). Lebih jujur menyetor ke `data/` daripada mengubak
validasi itu ke dalam compiler korpus.

Pakai:
    python -I tools/emit_ls_hero_data.py                # tulis data/
    python -I tools/emit_ls_hero_data.py --dry-run      # hitung saja
    python -I tools/emit_ls_hero_data.py --cosmetic-cap 40

Environment:
    LS_RESEARCH_PATH   default C:\\Users\\US3R\\rea-work
"""

from __future__ import annotations

import argparse
import collections
import glob
import json
import os
import re
import sys

# Konsol Windows default cp1252: nama hero non-ASCII ("Yi Sun-Sin" aman, tapi
# ada stem Korea/Jepang di korpus) bisa melempar UnicodeEncodeError di tengah
# laporan. utf-8 + replace membuat ringkasan selalu tercetak.
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
DATA = os.path.join(ROOT, "data")

LS_ROOT = os.environ.get("LS_RESEARCH_PATH") or r"C:\Users\US3R\rea-work"
CAT = os.path.join(LS_ROOT, "parsed", "catalog")

# --------------------------------------------------------------------------- #
# batas keras yang DIKUALIDASI oleh build_catalog.py (bukan pilihan di sini)
# --------------------------------------------------------------------------- #
MAX_HERO_ID = 254              # build_catalog.py:178  "heroId 0..254 (byte)"
GEAR_SLOTS = ("Weapon", "Armor", "Helmet", "Trinket")
MOVE_KINDS = ("melee", "projectile", "lunge")
EVENT_TYPES = ("trail", "sfx", "vfx", "hitstop", "expression", "camera_shake")

# kosmetik: nama Nexus (data/cosmetics) <- kategori korpus (docs/38)
COSMETIC_SLOT = {
    "Rambut": "Hair", "Wajah": "Face", "Atasan": "Top", "Bawahan": "Bottom",
    "Sepatu": "Shoes", "Set": "Set", "Punggung": "Back",
    "Aksesoris Kepala": "HeadAcc", "Lencana": "Badge", "Aura": "Aura",
}

# item_type korpus -> slot Nexus (sama dengan pemetaan di compiler)
ITEM_TYPE_SLOT = {"WEAPON": "Weapon", "ARMOR": "Armor",
                  "HELMET": "Helmet", "CLOAK": "Trinket"}

# --------------------------------------------------------------------------- #
# portrait -- Fase 4: stem PNG tekstur korpus, BUKAN slug nama hero
#
# Kartu hero (HeroDeck), Shop, dan Inventory memakai PNG asli dari
# game/Assets/NexusCache/ls-assets/ (hasil tools/convert_dds_to_png.py),
# di-resolve lewat Nexus.NxAssetLoader.Texture(stem). Jadi `portrait` harus
# berupa stem tekstur tanpa ".dds".
#
# Rantai: assembly.bodyMeshes -> <stem>.txt (material) -> baris "texture X.dds".
# TITAN-01 & PULSE-X tidak lewat fungsi ini (hand-authored, _ls = null) sehingga
# portrait mereka tetap "hero_titan" / "hero_pulse" seperti sebelumnya.
# --------------------------------------------------------------------------- #
sys.path.insert(0, HERE)
try:
    from convert_dds_to_png import dds_index as _dds_index
    from convert_dds_to_png import material_texture as _material_texture
except Exception:                                     # korpus/Pillow tidak ada
    _dds_index = _material_texture = None


def texture_stem(stem):
    """
    -> stem PNG utk <stem>.msh, atau None bila korpus/material/DDS tak ada.

    Sumber kebenaran: baris "texture X.dds" di material .txt, dan X.dds harus
    benar-benar ada di indeks (hasil tools/convert_dds_to_png.py).
    """
    if _dds_index is None or _material_texture is None or not stem:
        return None
    tex = _material_texture("x/%s.msh" % stem)
    if tex and _dds_index().get(tex[:-4].lower()):
        return tex[:-4]                            # buang ".dds"
    return None


def portrait_stem(assembly, name, mid):
    """
    -> stem PNG tekstur untuk kartu hero; fallback "hero_<slug>" bila korpus
       tidak tersedia atau body mesh tidak punya material/DDS.
    """
    if _dds_index is None or _material_texture is None:
        return "hero_" + slug(name, mid)
    asm = assembly or {}
    cands = list(asm.get("bodyMeshes") or [])
    if asm.get("bodyMesh"):
        cands.insert(0, asm["bodyMesh"])
    for m in cands:
        if not m:
            continue
        stem = os.path.splitext(os.path.basename(str(m)))[0]
        s = texture_stem(stem)
        if s:
            return s
    return "hero_" + slug(name, mid)


def body_mesh_stem(assembly):
    """
    -> stem MESH korpus utk .glb preview avatar (BUKAN stem tekstur).

    .glb diekspor per mesh (`parsed/3d/export/<stem>.glb`); tekstrurnya
    diambil dari `map_Kd` di .mtl sister oleh NxGltfMesh. bodyMesh mendahului
    bodyMeshes. "" = hero tanpa body mesh (Human Man: bodyMesh null).
    """
    asm = assembly or {}
    cands = []
    if asm.get("bodyMesh"):
        cands.append(asm["bodyMesh"])
    cands += list(asm.get("bodyMeshes") or [])
    for m in cands:
        if not m:
            continue
        st = os.path.splitext(os.path.basename(str(m)))[0]
        if st:
            return st
    return ""


# Poin 2 (Fase 4d): 86 dari 349 hero korpus punya `bodyMesh: null` — korpus
# sendiri bilang tautan hero -> base model UNKNOWN (`baseModelFiles` menunjuk
# `animodel/sp2_human_man.txt`, dan `sp2_*` tidak pernah diekspor). Tanpa ini
# kartu mereka kosong. Di bawah ini padanan tubuh generik dari ekspor yang sama:
#
#   INFERRED (bukan OBSERVED) — dipilih karena satu-satunya tubuh ras-human /
#   rangka di `parsed/3d/export` yang berpivot kaki di y≈0 dan berkerangka
#   Bip01 seperti keluarga `<hero>_body` yang lain:
#     human_body    606 vert, y 3.9..135.1,  19 tulang Bip01  (race HUMAN)
#     npc_ske_body  198 vert, y -0.1..142.3, 14 tulang Bip01  (rangka)
#
# Kalau nanti korpus menambah `sp2_human_man.glb`, ganti isinya — jangan hapus
# entri ini diam-diam.
_BODY_FALLBACK = {
    "000": "human_body",     # Human Man
    "115": "npc_ske_body",   # Skeleton Boxer
}


def gear_stem(gear):
    """
    -> stem PNG utk gear (thumbnail tab Gear di Shop/Inventory).
    Diambil yang PERTAMA yang benar-benar punya PNG; "" = tak ada thumbnail.
    """
    for m in (gear.get("resolvedMeshes") or []):
        if not m:
            continue
        stem = os.path.splitext(os.path.basename(str(m)))[0]
        s = texture_stem(stem)
        if s:
            return s
    return ""

# --------------------------------------------------------------------------- #
# KALIBRASI  --  satu-satunya tempat angka authoring hidup
#
# Semua "*Scale" ber-ANGKA pada hero yang sudah shipped (data/heroes/00-titan-01.json)
# supaya roster baru tidak berubah TTK secara diam-diam:
#     damage_rate   median 6.00   x 4  -> 24   == TITAN-01.damage
#     push_power    median 0.750  x 8  ->  6   == TITAN-01.knockback
#     blow_power    median 1.000  x 5  ->  5   == TITAN-01.launchUp
# Yang TIDAK ADA di korpus dicatat eksplisit, bukan dikarang tanpa label.
# --------------------------------------------------------------------------- #
CALIBRATION = {
    "damageScale": 4.0,
    "knockbackScale": 8.0,
    "launchUpScale": 5.0,
    "hitStunScale": 4.0,
    "cmToUnit": 0.01,
    # --- tidak ada di korpus REA; konstanta authoring ---
    "hitPauseDefault": 8,        # = TITAN-01.hitPause
    "attackIntervalDefault": 90,  # = TITAN-01.ai.attackInterval
    "projectileSpeed": 12.0,     # unit/tick; korpus tidak menyimpan kecepatan
    "projectileLife": 90,        # tick (1.5 s pada 60 Hz)
    "cooldownFromGauge": True,   # cooldown = gauge_need (satunya angka gauge)
    "name": "emit_ls_hero_data.CALIBRATION (2026-12-22)",
}

# event .ani (15 nama teramati) -> 6 type yang diizinkan build_catalog.py
EVENT_TYPE_MAP = {
    "fire_s": "vfx", "fire_e": "vfx", "firemotion_e": "vfx", "fire_sliding": "vfx",
    "auto_effect": "vfx", "scale_s": "vfx", "scale_e": "vfx",
    "auto_sound": "sfx", "motion_sound": "sfx", "voice_sound": "sfx",
    "trail_s": "trail", "trail_e": "trail",
    "face_change": "expression",
    "key_reserve": "hitstop",
}
EVENT_TYPE_DEFAULT = "vfx"

_SLUG = re.compile(r"[^a-z0-9]+")


def slug(s, fb="x"):
    s = _SLUG.sub("-", (s or "").strip().lower()).strip("-")
    return s or fb


def load(name):
    p = os.path.join(CAT, name)
    if not os.path.isfile(p):
        raise SystemExit("tidak ada %s -- jalankan import_lostsaga_to_nexus.py dulu" % p)
    with open(p, encoding="utf-8") as fh:
        return json.load(fh)


def write_json(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    os.replace(tmp, path)


def num(v, d=0.0):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return d
    return f if f == f else d


# --------------------------------------------------------------------------- #
# pemilihan move per hero
# --------------------------------------------------------------------------- #

SLOT_ATTACK = ("Normal", "Nor")
SLOT_SKILL = ("SD", "ASD", "AD", "AS")


def pick_moves(moves_for_hero):
    """
    -> (attack_move, skill_move) atau (None, None).

    Korpus LS memakai slot skill: Normal (serangan dasar), SD/ASD/AD/AS
    (skill senjata/armor/helm/trinket), plus Jump/Charge/Dash/Counter.
    `build_catalog.py` hanya menampung 2 move per hero (J & K), jadi:
      attack = slot Normal bila ada, kalau tidak move pertama
      skill  = slot SD/ASD/AD/AS pertama
    """
    if not moves_for_hero:
        return None, None
    atk = next((m for m in moves_for_hero
                if (m.get("skillSlot") or "") in SLOT_ATTACK), None)
    if atk is None:
        atk = moves_for_hero[0]
    skl = next((m for m in moves_for_hero
                if m is not atk and (m.get("skillSlot") or "") in SLOT_SKILL), None)
    if skl is None:
        rest = [m for m in moves_for_hero if m is not atk]
        skl = rest[0] if rest else None
    return atk, skl


def build_events(ev_list, total_ticks):
    """Peta nama event .ani -> 6 type build_catalog; clamp ke durasi move."""
    limit = max(total_ticks or 0, 1) + 60
    out = []
    for e in ev_list or []:
        t = e.get("tick")
        if not isinstance(t, int) or t < 0 or t >= limit:
            continue
        typ = EVENT_TYPE_MAP.get(e.get("name"), EVENT_TYPE_DEFAULT)
        out.append({"tick": t, "type": typ, "param": str(e.get("param") or "")})
    return out[:24]


def build_move(mv, slot_name):
    """satu move korpus -> bentuk `moves.<slot>` yang dibaca build_catalog.py."""
    t = mv.get("timing") or {}
    clip = mv.get("clip") or {}
    n = mv.get("numbers") or {}
    kind = mv.get("kind") or "Melee"
    kind = {k.lower(): k.lower() for k in MOVE_KINDS}.get(kind.lower(), "melee")

    startup = max(0, int(num(t.get("startupTicks"))))
    active = max(1, int(num(t.get("activeTicks"))))       # build_catalog: melee/lunge butuh > 0
    recovery = max(0, int(num(t.get("recoveryTicks"))))
    total = max(1, startup + active + recovery)

    gauge = num((mv.get("gauge") or {}).get("need"))
    cooldown = int(round(gauge)) if CALIBRATION["cooldownFromGauge"] else 0
    cooldown = max(0, min(255, cooldown))

    rng_unit = num((mv.get("range") or {}).get("autotargetRangeUnit"))
    if rng_unit <= 0:
        rng_unit = num((mv.get("range") or {}).get("autotargetRangeCm")) * CALIBRATION["cmToUnit"]
    rng_unit = max(1.0, min(40.0, rng_unit))

    damage = max(1, int(round(num(n.get("damageRate")) * CALIBRATION["damageScale"])))
    knockback = max(1, int(round(num(n.get("pushPower")) * CALIBRATION["knockbackScale"])))
    launch_up = max(1, int(round(num(n.get("blowPower")) * CALIBRATION["launchUpScale"])))
    hit_stun = max(1, min(60, int(round(num(n.get("hit")) * CALIBRATION["hitStunScale"]))))

    move = {
        "moveId": mv.get("moveId"),
        "kind": kind,
        "startup": startup,
        "active": active,
        "recovery": recovery,
        "cooldown": cooldown,
        "groundOnly": kind != "projectile",
        "allowedInCritical": True,
        "isSkill": slot_name == "skill",
        "damage": damage,
        "knockback": knockback,
        "launchUp": launch_up,
        "hitStun": hit_stun,
        "hitPause": CALIBRATION["hitPauseDefault"],
        "range": rng_unit,
        "events": build_events(mv.get("events"), total),
    }

    if kind == "projectile":
        move["projectileSpeed"] = CALIBRATION["projectileSpeed"]
        move["projectileLife"] = CALIBRATION["projectileLife"]
    if kind == "lunge":
        move["dashTicks"] = max(1, active)
        move["invulnTicks"] = max(0, min(255, active))

    move["_ls"] = {
        "source": mv.get("clip", {}).get("ani"),
        "timingSource": t.get("source"),
        "skillSlot": mv.get("skillSlot"),
        "kindReason": mv.get("kindReason"),
    }
    return move


# --------------------------------------------------------------------------- #
# nama unik
# --------------------------------------------------------------------------- #

def unique_name(base, mid, taken):
    """
    Korpus punya 58 hero bernama "Normal", 75 tanpa nama, 6 "G_Friend".
    `build_catalog.py` menuntut `name` unik -> tambahkan sourceId bila bentrok.
    `base` sekarang selalu hasil clean_name() (sudah dibersihkan),
    jadi suffix [id] hanya muncul untuk bentrok SESUNGGUHNYA.

    Perbandingan SENGAJA tidak case-sensitive (`taken` berisi bentuk .lower()).
    Alasannya: korpus punya "Jump" (heroId 106, hakumen_body) dan "JUMP"
    (heroId 118, kimyunseong_body) — dua merc berbeda yang namanya cuma beda
    huruf besar/kecil. `build_catalog.py` menerimanya karena membandingkan
    secara ordinal, TAPI slug portrait `NxAssetLoader.Slug()` /
    `hero_slug()` keduanya menjadi "jump", jadi satu PNG menimpa yang lain dan
    satu hero mendapat portrait body mesh yang salah. Dengan .lower(), yang
    kedua menjadi "Jump [<sourceId>]" -> slug "jump-<sourceId>" -> unik.
    """
    n = (base or "").strip() or ("Mercenary " + mid)
    if n.lower() not in taken:
        taken.add(n.lower())
        return n
    cand = "%s [%s]" % (n, mid)
    k = 2
    while cand.lower() in taken:
        cand = "%s [%s]#%d" % (n, mid, k)
        k += 1
    taken.add(cand.lower())
    return cand


# Nama placeholder di korpus: display_name literally "Normal" (58 merc),
# "Normal Hit", atau kosong (75 merc). unique_name lama mengubahnya menjadi
# "Normal [032]" dst — benar secara unik tapi tidak informatif.
_NAME_PLACEHOLDER = ("normal", "normal hit", "g_friend", "g friend", "none", "")


def _title_first(s):
    """Kapitalisasi HURUF PERTAMA tiap kata saja.

    Sengaja TIDAK men-lowercase sisanya: korpus punya "TITAN-01", "PULSE-X",
    "ChainMagician", "Yi Sun-Sin", "F-Saber", "RedHood" yang justru rusak bila
    dipaksa title-case penuh ("Pulse-x", "Chainmagician", "F-saber").
    """
    return " ".join(w[:1].upper() + w[1:] for w in s.split())


# --------------------------------------------------------------------------- #
# Poin 4 (Fase 4d): nama kartu yang masih "bocor" dari korpus.
#
# Tiga masalah nyata yang dilaporkan, semuanya OBSERVED di data/*.json:
#   * typo korpus        : "Space Soilder"  (data/heroes/13-space-soilder.json)
#   * kata kembar        : "White Grim Reaper Reaper Ledger"
#                         (data/gears/10003.json)
#   * nama kode kosmetik : "bindhair_01_hw", "angkorwat03_lface",
#                         "badgangsi_cloak"  (393 dari 410 file kosmetik)
# --------------------------------------------------------------------------- #

# Typo yang dibaca per KATA (bukan per nama) supaya "Space Soilder" -> "Space Soldier"
# tanpa menyentuh kata lain. Ditambah bila ketemu lagi.
_NAME_TYPO = {"soilder": "Soldier"}

# Token kosmetik yang punya arti sendiri. Tanpa ini "bindhair_01_hw" hanya
# menjadi "Bindhair 01 Hw" — benar secara mekanis tapi tetap terbaca sebagai kode.
_ITEM_ALIASES = {
    "bindhair": "Bind Hair",
    "lface": "Left Face", "cface": "Center Face", "rface": "Right Face",
    "lside": "Left Side", "rside": "Right Side",
    "ltop": "Left Top", "rtop": "Right Top",
    "lstart": "Left Start", "rstart": "Right Start",
    "lhand": "Left Hand", "rhand": "Right Hand",
    "hw": "HW", "wcg": "WCG", "bg": "BG",
}

# Token yang HARUS tetap huruf besar semua (bukan akronim biasa).
_KEEP_UPPER = ("hw", "wcg", "bg", "fx", "vfx", "sfx", "asd", "sd")


def dedupe_words(s):
    """Buang kata yang pengulanganannya BARSEBELAHAN.

    "White Grim Reaper Reaper Ledger" -> "White Grim Reaper Ledger".
    Hanya bersebelahan: "Grim Reaper Scythe" dan nama yang mengulang kata
    jauh ('Red ... Red') tidak disentuh, karena itu kemungkinan sengaja.
    """
    out = []
    for w in (s or "").split():
        if out and w.lower() == out[-1].lower():
            continue
        out.append(w)
    return " ".join(out)


def fix_typos(s):
    """Ganti kata dari _NAME_TYPO di mana pun posisinya.

    Pencocokan lewat bentuk.lower(): korpus menulis "Space Soilder" dengan S
    kapital, sedangkan kuncinya "soilder". Tanpa ini typo-nya tidak pernah kena.
    """
    return " ".join(_NAME_TYPO.get(w.lower(), w) for w in (s or "").split())


def clean_item_name(raw):
    """Nama kosmetik/gear dari stem korpus.

    "bindhair_01_hw"    -> "Bind Hair 01 HW"
    "angkorwat03_lface" -> "Angkorwat03 Left Face"
    "badgangsi_cloak"   -> "Badgangsi Cloak"

    Aturan: underscore jadi spasi, token dikenal lewat _ITEM_ALIASES, token
    akronim tetap huruf besar, sisanya huruf besar awal per kata, lalu kata
    kembar bersebelahan dibuang. Nama yang sudah bersih ("Knight Longsword")
    keluar identik — jadi aman dipakai untuk gear juga.
    """
    r = (raw or "").strip()
    if not r:
        return ""
    words = []
    for tok in re.split(r"[_\s]+", r):
        if not tok:
            continue
        low = tok.lower()
        if low in _ITEM_ALIASES:
            words.extend(_ITEM_ALIASES[low].split())
            continue
        if low in _KEEP_UPPER:
            words.append(tok.upper())
            continue
        t = fix_typos(tok)
        words.append(t[:1].upper() + t[1:])
    return dedupe_words(" ".join(words))


def clean_name(raw, assembly, mid):
    """-> (nama bersih, sumber nama). Sumber dicatat supaya auditable (docs/38 §11).

    Perbaikan yang diminta Fase 4b:
      * "Dragon_Rider"  -> "Dragon Rider"   (underscore jadi spasi)
      * "lucifer"/"kali"/"iljimae" -> "Lucifer"/"Kali"/"Iljimae"
      * "Normal"/None/"Normal Hit"  -> stem bodyMesh (OBSERVED: 032=ksf_body,
        051=sonogong_body, 078=wind_body, 105=devil_body, 010=army_body),
        dan kalau bodyMesh juga tidak ada -> "Mercenary <sourceId>".
    """
    r = (raw or "").strip()
    if r.lower() in _NAME_PLACEHOLDER:
        stem = body_mesh_stem(assembly)
        if stem:
            stem = re.sub(r"_body$", "", stem).replace("_", " ").strip()
            if stem:
                return _title_first(stem), "bodyMesh"
        return "Mercenary " + str(mid), "sourceId"
    r = re.sub(r"\s+", " ", r.replace("_", " ")).strip()
    # Poin 4: "Space Soilder" -> "Space Soldier", dan kata kembar bersebelahan
    # dibuang ("White Grim Reaper Reaper Ledger").
    return _title_first(dedupe_words(fix_typos(r))), "display_name"


# --------------------------------------------------------------------------- #
# main
# --------------------------------------------------------------------------- #

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--cosmetic-cap", type=int, default=60,
                    help="maks mesh kosmetik per kategori (default 60)")
    ap.add_argument("--hero-cap", type=int, default=0,
                    help="batas hero LS yang dibaked (default: semua yang muat)")
    a = ap.parse_args(argv)

    heroes_cat = load("catalog_ls_heroes.json")
    moves_cat = load("catalog_ls_combat_moves.json")
    gears_cat = load("catalog_ls_gears.json")
    cos_cat = load("catalog_ls_cosmetics.json")

    moves_by_hero = collections.defaultdict(list)
    for m in moves_cat["moves"]:
        moves_by_hero[m["heroAssetKey"]].append(m)
    gears_by_hero = collections.defaultdict(list)
    for g in gears_cat["gears"]:
        gears_by_hero[g.get("heroAssetKey")].append(g)

    # heroId yang sudah dipakai file `data/heroes/` yang ada (jangan ditimpa)
    taken_ids = set()
    # taken_names SENGAJA tidak diisi dari file lama: nama lama ("Normal [032]",
    # "lucifer", "Dragon_Rider") akan DIGANTI oleh clean_name(), jadi menghitung
    # mereka sebagai "sudah dipakai" cuma memunculkan suffix [id] palsu.
    taken_names = set()
    existing = []
    path_by_id = {}
    for p in sorted(glob.glob(os.path.join(DATA, "heroes", "*.json"))):
        with open(p, encoding="utf-8") as fh:
            o = json.load(fh)
        taken_ids.add(o.get("heroId"))
        if o.get("heroId") is not None:
            path_by_id[o["heroId"]] = p
        existing.append((p, o))

    # Idempoten: hero LS yang SUDAH dibaked memakai ULANG heroId + namanya, jadi
    # jalankan ulang hanya menyegarkan `portrait`/`mesh`, bukan menumpuk file
    # duplikat. Tanpa ini, run ke-2 melihat 34 id bebas (221 dari 255 sudah
    # terpakai) dan memberi 34 hero yang sama id + nama baru.
    reused = {}
    for _p, _o in existing:
        _sid = (_o.get("_ls") or {}).get("sourceId")
        if _sid is not None and _o.get("heroId") is not None:
            reused[_sid] = _o

    free_ids = [i for i in range(MAX_HERO_ID + 1) if i not in taken_ids]

    # hero LS yang PUNYA 4 slot gear (build_catalog menuntut tepat 4)
    eligible = []
    for h in heroes_cat["heroes"]:
        gs = gears_by_hero.get(h["assetKey"]) or []
        slots = {g.get("slot") for g in gs}
        if slots >= set(GEAR_SLOTS) and moves_by_hero.get(h["assetKey"]):
            eligible.append(h)
    eligible.sort(key=lambda h: h["sourceId"])
    deferred = []
    if a.hero_cap:
        deferred = eligible[a.hero_cap:]
        eligible = eligible[:a.hero_cap]
    while len(free_ids) < len(eligible):
        break
    # HANYA hero baru yang memakan kuota id bebas; hero yang sudah ada id-nya
    # dipinjam dari file lama, jadi tidak dihitung sebagai overflow.
    fresh = [h for h in eligible if h["sourceId"] not in reused]
    overflow = fresh[len(free_ids):]
    fresh = fresh[:len(free_ids)]
    fresh_keys = set(id(h) for h in fresh)
    eligible = [h for h in eligible if h["sourceId"] in reused or id(h) in fresh_keys]
    deferred = overflow + deferred

    stats = collections.Counter()
    gear_count = 0
    report = {
        "schema": "nexus.emit.report.v1",
        "lsResearchPath": LS_ROOT,
        "calibration": CALIBRATION,
        "inputs": {
            "heroes": heroes_cat["count"],
            "moves": moves_cat["count"],
            "gears": gears_cat["count"],
            "cosmetics": sum(c["count"] for c in cos_cat["byCategory"]),
        },
        "eligibleHeroes": len(eligible) + len(overflow),
        "bakedHeroes": len(eligible),
        "deferredHeroes": ["%s (%s)" % (h["displayName"], h["sourceId"])
                           for h in deferred],
    }

    written_heroes = 0
    refreshed = 0
    renamed = []          # (heroId, nama lama, nama baru, sumber)
    # alokasi heroId berurutan (deterministik: urutan sourceId)
    id_iter = iter(free_ids)
    for h in eligible:
        mid = h["sourceId"]
        prev = reused.get(mid)
        # Nama SELALU dihitung ulang lewat clean_name(), termasuk untuk hero yang
        # sudah dibaked: "Dragon_Rider"/"lucifer"/"Normal [032]" lama diganti,
        # sementara TITAN-01/PULSE-X dibiarkan utuh (_title_first tidak
        # men-lowercase sisanya). Sumbernya dicatat di _ls.nameSource.
        clean, name_src = clean_name(h.get("displayName"), h.get("assembly"), mid)
        if prev is not None:
            nid = prev["heroId"]                  # idempoten: id tetap dipinjam
            if clean != prev["name"]:
                renamed.append((nid, prev["name"], clean, name_src))
                stats["renamed"] += 1
            name = unique_name(clean, mid, taken_names)
            refreshed += 1
        else:
            try:
                nid = next(id_iter)
            except StopIteration:
                break
            name = unique_name(clean, mid, taken_names)
        atk, skl = pick_moves(moves_by_hero.get(h["assetKey"]) or [])
        if atk is None or skl is None:
            stats["skip_no_moves"] += 1
            continue

        reach_u = num((h.get("reach") or {}).get("moveRangeUnit"))
        attack_range = max(1.0, min(20.0, reach_u if reach_u > 0 else 4.0))
        style = "zoner" if h.get("role") == "Gunner" else "melee"

        # gear: 4 slot wajib, isDefault. Ambil ITEM PERTAMA per slot -- hero LS
        # bisa punya 2 senjata, dan build_catalog menuntut tepat 4 slot berbeda.
        gear_ids = []
        gear_files = []
        gs = sorted(gears_by_hero.get(h["assetKey"]) or [],
                    key=lambda g: (GEAR_SLOTS.index(g["slot"])
                                   if g.get("slot") in GEAR_SLOTS else 99))
        base_gid = 10000 + int(num(mid, 0)) * 100
        seen_slot = set()
        for g in gs:
            s = g.get("slot")
            if s not in GEAR_SLOTS or s in seen_slot:
                continue
            seen_slot.add(s)
            gid = base_gid + len(gear_ids)
            gear_ids.append(gid)
            gear_files.append((gid, g))
        if sorted(seen_slot) != sorted(GEAR_SLOTS):
            stats["skip_no_4_gear"] += 1
            continue

        hero = {
            "_note": ("DIBUAT tools/emit_ls_hero_data.py dari korpus REA "
                      "(%s/parsed/catalog) — jangan edit manual." % LS_ROOT),
            "_ls": {
                "sourceId": mid,
                "assetKey": h["assetKey"],
                "roleReason": h.get("roleReason"),
                "reachBand": (h.get("reach") or {}).get("band"),
                "counts": h.get("counts"),
                "assembly": h.get("assembly"),
                # "display_name" = apa adanya dari korpus; "bodyMesh" = nama
                # placeholder ("Normal"/kosong) diturun dari stem bodyMesh;
                # "sourceId" = tidak ada nama sama sekali -> "Mercenary <id>".
                "nameSource": name_src,
            },
            "heroId": nid,
            "name": name,
            "archetype": h["role"],
            "starter": False,
            "price": "hero_std",
            "rotationFree": False,
            "releaseSeason": 1,
            "tagline": "%s / %s" % (h["role"], (h.get("reach") or {}).get("band", "mid")),
            "portrait": portrait_stem(h.get("assembly"), name, mid),
            # Fase 4: stem MESH korpus utk .glb preview avatar (bukan tekstur).
            # _BODY_FALLBACK menutup hero yang bodyMesh-nya null di korpus.
            "mesh": body_mesh_stem(h.get("assembly")) or _BODY_FALLBACK.get(mid, ""),
            "controls": ["J  %s" % (atk.get("name") or "attack"),
                         "K  %s" % (skl.get("name") or "skill")],
            "gear": gear_ids,
            "ai": {
                "style": style,
                "retreatRange2": 0,
                "advanceRange2": max(0, attack_range - 2),
                "attackRange2": attack_range,
                "attackInterval": CALIBRATION["attackIntervalDefault"],
            },
            "moves": {
                "attack": build_move(atk, "attack"),
                "skill": build_move(skl, "skill"),
            },
        }

        if not a.dry_run:
            os.makedirs(os.path.join(DATA, "heroes"), exist_ok=True)
            new_path = os.path.join(DATA, "heroes", "%02d-%s.json" % (nid, slug(name, mid)))
            # Nama tertanam di path -> kalau clean_name() mengubah nama, file lama
            # ("32-normal.json") jadi basi dan harus dihapus, bukan dibiarkan
            # berdampingan dengan yang baru ("32-ksf.json").
            old_path = path_by_id.get(nid)
            if old_path and os.path.exists(old_path):
                same = os.path.normcase(os.path.abspath(old_path)) == \
                    os.path.normcase(os.path.abspath(new_path))
                if not same:
                    os.remove(old_path)
            path_by_id[nid] = new_path
            write_json(new_path, hero)
            for gid, g in gear_files:
                write_json(os.path.join(DATA, "gears", "%d.json" % gid), {
                    "_note": "DIBUAT tools/emit_ls_hero_data.py — jangan edit manual.",
                    "_ls": {"sourceId": mid, "assetKey": g.get("assetKey"),
                            "slotReason": g.get("slotReason"),
                            "itemType": g.get("itemType"),
                            "subType": g.get("subType")},
                    "gearId": gid,
                    "heroId": nid,
                    "slot": g["slot"],
                    # Poin 4: "White Grim Reaper Reaper Ledger" -> "... Ledger".
                    "name": clean_item_name(g.get("name") or name),
                    "skillStateId": g.get("skillStateId") or ("%s:%s" % (mid, gid)),
                    "isDefault": True,
                    # Fase 4: stem PNG tekstur utk thumbnail gear (tab Gear Shop).
                    "mesh": gear_stem(g),
                })
        written_heroes += 1
        gear_count += len(gear_files)
        stats["heroes"] += 1

    # kosmetik: satu file per mesh, di-cap per kategori
    cos_written = 0
    item_id = 100000
    for c in cos_cat["byCategory"]:
        slot = COSMETIC_SLOT.get(c["category"])
        if not slot:
            continue
        rows = c["items"][:max(0, a.cosmetic_cap)]
        for r in rows:
            if not a.dry_run:
                os.makedirs(os.path.join(DATA, "cosmetics"), exist_ok=True)
                write_json(os.path.join(DATA, "cosmetics", "%d.json" % item_id), {
                    "_note": "DIBUAT tools/emit_ls_hero_data.py — jangan edit manual.",
                    "_ls": {"category": c["category"], "meshStem": r.get("meshStem"),
                            "matchedBy": r.get("matchedBy"), "glb": r.get("glb"),
                            "evidence": c.get("evidence")},
                    "itemId": item_id,
                    "slot": slot,
                    # Poin 4: nama kode korpus ("bindhair_01_hw") -> nama kartu
                    # ("Bind Hair 01 HW"). `mesh`/`_ls.meshStem TIDAK ikut
                    # dibersihkan — itu stem file, bukan nama.
                    "name": clean_item_name(r.get("meshStem")),
                    "prices": "std",
                    # Fase 4: stem PNG tekstur utk thumbnail kosmetik.
                    "mesh": texture_stem(r.get("meshStem")) or "",
                })
            item_id += 1000
            cos_written += 1
            stats["cosmetics"] += 1

    report["written"] = {
        "heroes": written_heroes,
        "heroesRefreshed": refreshed,
        "heroesRenamed": len(renamed),
        "renamedSample": ["%s -> %s (%s)" % (o, n, s) for _i, o, n, s in renamed[:15]],
        "gears": gear_count,
        "cosmetics": cos_written,
        "skipped": {"no_moves": stats["skip_no_moves"],
                    "no_4_gear": stats["skip_no_4_gear"]},
        "dryRun": a.dry_run,
    }
    report["cosmeticCategoryCounts"] = {
        c["category"]: (COSMETIC_SLOT.get(c["category"]), c["count"])
        for c in cos_cat["byCategory"]}

    print("eligible LS heroes (4 slot gear + moves) : %d" % (len(eligible) + len(overflow)))
    print("baked                                   : %d  (%d di antaranya refresh id/nama lama)"
          % (written_heroes, refreshed))
    print("deferred (heroId byte habis)            : %d" % len(deferred))
    if deferred:
        print("  -> %s%s" % (", ".join("%s (%s)" % (h["displayName"], h["sourceId"])
                                       for h in deferred[:12]),
                             " ..." if len(deferred) > 12 else ""))
    print("di-rename oleh clean_name               : %d" % len(renamed))
    for _i, old, new, src in renamed[:12]:
        print("  -> [%s] %s  ==>  %s   (sumber: %s)" % (_i, old, new, src))
    if len(renamed) > 12:
        print("  ... %d lagi (daftar lengkap: tools/emit_ls_report.json)"
              % (len(renamed) - 12))
    print("gears written                           : %d" % gear_count)
    print("cosmetics written (cap %d/kategori)     : %d" % (a.cosmetic_cap, cos_written))
    if stats["skip_no_moves"] or stats["skip_no_4_gear"]:
        print("skipped: no_moves=%d no_4_gear=%d"
              % (stats["skip_no_moves"], stats["skip_no_4_gear"]))
    if a.dry_run:
        print("DRY-RUN: tidak ada file ditulis")
    else:
        out = os.path.join(ROOT, "tools", "emit_ls_report.json")
        write_json(out, report)
        print("report -> %s" % out)
    return 0


if __name__ == "__main__":
    sys.exit(main())