# -*- coding: utf-8 -*-
"""
import_lostsaga_to_nexus.py  --  Fase 2 compiler: korpus REA -> katalog Nexus Saga.

Baca `rea-work` (hasil parser), tulis 6 katalog + 1 laporan ke
`<RESEARCH>/parsed/catalog/`. Tidak mengubah apa pun di `rea-work` selain
menulis ke folder `catalog/` yang baru.

Jalankan (dari mana saja):

    python -I C:\\Users\\US3R\\photon-backend\\tools\\import_lostsaga_to_nexus.py

`-I` wajib: script ini meng-`insert` folder `parsers/` milik rea-work ke
`sys.path` secara eksplisit, dan `-I` memastikan tidak ada `json.py` planted
di folder lain yang menimpa stdlib.

Environment:
    LS_RESEARCH_PATH   default C:\\Users\\US3R\\rea-work
    NEXUS_REPO         default = induk folder `tools/` ini (photon-backend)

Konstanta kalibrasi (a684 section 3) -- satu-satunya tempat mereka hidup:
    CM_TO_UNIT = 0.01                     # cm -> unit Unity/Quantum
    TICK_HZ    = 60                        sim 60 Hz
    ticks      = round(fullTime_ms * 60 / 1000)   JANGAN dari jumlah frame track

Aturan kejujuran yang dipegang skrip ini:
  * setiap turunan mencatat `*_source` = OBSERVED | INFERRED | UNKNOWN
  * family yang tidak ketemu dicatat di laporan, bukan dipaksa
  * `assetKey` = `<domain>/<slug>`, bukan nama file (docs/38 section 2.1)
"""

from __future__ import annotations

import collections
import csv
import json
import math
import os
import re
import sys
import time
from datetime import date

# --------------------------------------------------------------------------- #
# lokasi
# --------------------------------------------------------------------------- #

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.environ.get("NEXUS_REPO") or os.path.dirname(HERE)

sys.path.insert(0, HERE)  # aman: folder tools/ berisi hanya skrip ini

ROOT = os.environ.get("LS_RESEARCH_PATH") or r"C:\Users\US3R\rea-work"
PARSERS = os.path.join(ROOT, "parsers")
sys.path.insert(0, PARSERS)

OUT_DIR = os.path.join(ROOT, "parsed", "catalog")
GENERATED_AT = date.today().isoformat()
NAMESPACE = "nexus"

CM_TO_UNIT = 0.01
TICK_HZ = 60.0

# --------------------------------------------------------------------------- #
# impor parser rea-work (semua ada di <ROOT>/parsers)
# --------------------------------------------------------------------------- #

import lsmodel          # noqa: E402  read_model_cfg, ModelIndex
import parse_ani        # noqa: E402  AniReader
import parse_cms        # noqa: E402  parse_cms, obb_corners
import parse_skl        # noqa: E402  parse_skl, enrich


# --------------------------------------------------------------------------- #
# util
# --------------------------------------------------------------------------- #

_SLUG_RE = re.compile(r"[^a-z0-9]+")


def slug(s, fallback="x"):
    """Nama -> slug assetKey. Huruf kecil, [-a-z0-9], tanpa spasi/titik."""
    s = _SLUG_RE.sub("-", (s or "").strip().lower()).strip("-")
    return s or fallback


def cm(v):
    """sentimeter -> unit Nexus. None tetap None."""
    if v is None:
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(f):
        return None
    return round(f * CM_TO_UNIT, 5)


def num(v):
    """float aman; None/NaN -> None."""
    if v is None:
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def ticks_from_ms(ms):
    """a684 section 3: round(fullTime_ms * 60 / 1000). BUKAN dari frame track."""
    f = num(ms)
    if f is None:
        return None
    return int(round(f * TICK_HZ / 1000.0))


def rel(path):
    """Path relatif terhadap ROOT supaya katalog portabel."""
    if not path:
        return None
    p = os.path.normpath(path)
    r = os.path.normpath(ROOT)
    if p.lower().startswith(r.lower()):
        p = p[len(r):].lstrip("\\/")
    return p.replace("\\", "/")


def write_json(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=1, sort_keys=False)
        fh.write("\n")
    os.replace(tmp, path)
    return path


# --------------------------------------------------------------------------- #
# pemetaan role (5 role Nexus) -- rekaman alasan, bukan sihir
# --------------------------------------------------------------------------- #

ROLES = ("Brawler", "Gunner", "Support", "Bruiser", "Assassin")

# kata kunci pada display_name / nama skill.
# Urasi tuple = first-match-wins: spesifik dulu, Brawler paling akhir.
# Ini keputusan DESAIN Nexus (memetakan 349 mercenary LS ke 5 role Nexus),
# bukan temuan data -- makanya setiap hasil selalu membawa `roleReason`.
ROLE_KEYWORDS = (
    ("Gunner",   ("gun", "gunner", "rifle", "pistol", "cannon", "musket",
                  "sniper", "bow", "archer", "robin", "blowgun", "crossbow",
                  "shotgun", "blaster", "launcher", "revolver", "ranger",
                  "western gunman", "howitzer", "mortar")),
    ("Support",  ("medic", "heal", "healer", "nurse", "doctor", "priest",
                  "monk", "support", "buff", "chef", "cook", "bar", "dj",
                  "idol", "cheer", "dancer", "fairy", "cleric", "saint",
                  "shaman", "wizard of heal", "druid")),
    ("Assassin", ("assassin", "thief", "rogue", "ninja", "killer", "shadow",
                  "hook", "spy", "zorro", "phantom", "ghost", "silky",
                  "slayer", "stalker", "pirate", "smuggler")),
    ("Bruiser",  ("mage", "wizard", "witch", "sorcerer", "summon", "staff",
                  "ice", "fire", "lightning", "dark", "necro", "magic",
                  "lancer", "puppeteer", "alchemist", "warlock", "golem",
                  "rockstar", "rock star", "demon", "lucifer", "zeus",
                  "lich", "elemental", "overlord", "titan", "colossus")),
    ("Brawler",  ("boxer", "boxing", "viking", "samurai", "kungfu", "kung fu",
                  "muaythai", "muay thai", "capoeira", "fighter", "warrior",
                  "knight", "berserker", "smash", "crasher", "punch", "fist",
                  "sword", "lance", "spear", "axe", "hammer", "dojo",
                  "wrestler", "taekwondo", "karate", "judo", "judo",
                  "swordman", "swordsman", "blademaster", "gladiator",
                  "brawler", "hook", "miner", "explorer", "hunter",
                  "soldier", "soilder", "marine", "commando", "pirate",
                  "gauntlet", "iron", "steel", "bone", "skull")),
)

# token sub_type item yang kuat menunjuk role
ROLE_SUBTYPE = {
    "BOW": "Gunner", "THROW": "Gunner", "THROWBOMB": "Gunner",
    "MAGIC_STAFF": "Bruiser", "SMART_BOOM": "Bruiser", "HEAL_STAFF": "Support",
    "WERE_WOLF": "Assassin", "WEREWOLF": "Assassin", "DRINK": "Support",
}

# --------------------------------------------------------------------------- #
# Senjata (item_type WEAPON) — sinyal role TERKUAT setelah nama hero.
#
# Kenapa perlu: 172 dari 349 merc sebelumnya jatuh ke "Brawler: default"
# (nama/skill/sub_type tidak cocok) lalu move_range dipakai sebagai palu
# terakhir. move_range terbukti menipu — Hwarang punya move_range 3000 cm
# (terbaca "Gunner") padahal senjatanya "Hwarang Sword"; Mighty Paladin dan
# Saladin juga "Gunner" hanya karena move_range tepat 2000 cm. Nama senjata
# adalah OBSERVED langsung dari korpus: 272 dari 349 merc punya item WEAPON.
# --------------------------------------------------------------------------- #
WEAPON_KEYWORDS = (
    ("Gunner",   ("gun", "rifle", "cannon", "musket", "sniper", "bow",
                  "blowgun", "crossbow", "shotgun", "blaster", "launcher",
                  "revolver", "howitzer", "mortar", "bazooka", "beam",
                  "gatling", "bomb")),
    ("Support",  ("medic", "heal", "priest", "chalice", "tome", "book")),
    ("Assassin", ("dagger", "hook", "knife", "kunai", "shuriken", "thief",
                  "rogue", "ninja")),
    ("Bruiser",  ("staff", "wand", "grimoire", "orb", "scythe", "fan")),
    ("Brawler",  ("sword", "blade", "axe", "hammer", "spear", "lance",
                  "rapier", "glove", "knuckle", "fist", "gauntlet", "claw",
                  "whip", "shield", "board", "stick", "bat", "mace",
                  "flail", "chainsaw", "saw")),
)

# --------------------------------------------------------------------------- #
# Batas kata utuh, bukan substring bebas.
#
# Substring terbukti salah dua kali: "BarBarian" mengandung "bar" (Support)
# dan skill "091ES_machinegunner_ad" mengandung "GUN" (Gunner) padahal Succubus
# bersenjata cambuk. `\b` membuat keduanya tidak match.
# --------------------------------------------------------------------------- #
_WORD_RE = {}


def _has(word, text):
    """True bila `word` muncul sebagai KATA UTUH di `text` (case-insensitive)."""
    if not word or not text:
        return False
    r = _WORD_RE.get(word)
    if r is None:
        r = re.compile(r"\b" + re.escape(word) + r"\b")
        _WORD_RE[word] = r
    return r.search(text) is not None

# token nama skill yang kuat
ROLE_SKILL_TOKEN = {
    "GUN": "Gunner", "SHOOT": "Gunner", "BOW": "Gunner", "ARROW": "Gunner",
    "HEAL": "Support", "RECOVER": "Support", "BUFF": "Support",
    "STEALTH": "Assassin", "BACKSTAB": "Assassin", "SMOKE": "Assassin",
    "SUMMON": "Bruiser", "BLIZZARD": "Bruiser", "INFERNO": "Bruiser",
}


def reach_of(csv_rows):
    """
    `move_range` maksimum (cm) dari combat_numbers.csv -- bukti OBSERVED.

    Dipilih `move_range`, BUKAN `autotarget_range`: autotarget hanya radius
    akuisisi target (300-600 cm, sempit untuk semua hero), sedangkan
    move_range tersebar 400..15000 cm dan memisahkan dekat/jauh.
    """
    best = None
    for r in csv_rows or []:
        v = num(r.get("move_range"))
        if v is not None and (best is None or v > best):
            best = v
    return best


# move_range p90 korpus = 2500 cm, p50 = 775 cm. 2000 cm = garis "jangkauan jauh".
RANGED_MOVE_RANGE_CM = 2000.0
CLOSE_MOVE_RANGE_CM = 500.0


def map_role(display_name, skill_names, subtypes, move_range_cm, items=()):
    """-> (role, reason). Reason selalu diisi supaya auditable.

    Urutan sinyal, kuat → lemah:
      1. nama hero (kata utuh)
      2. nama / sub_type SENJATA (item_type WEAPON)
      3. sub_type item non-senjata
      4. nama skill (kata utuh)
      5. move_range
    Senjata ditaruh sebelum move_range karena move_range bisa datang dari skill
    khusus, bukan dari cara hero menyerang (lihat komentar WEAPON_KEYWORDS).
    """
    name = (display_name or "").lower()
    for role, words in ROLE_KEYWORDS:
        for w in words:
            if _has(w, name):
                return role, "display_name contains %r" % w

    wpn = None
    for it in items or ():
        if (it.get("item_type") or "").upper() == "WEAPON":
            wpn = it
            break
    if wpn is not None:
        wname = wpn.get("name") or ""
        blob = (wname + " " + (wpn.get("sub_type") or "")).lower()
        for role, words in WEAPON_KEYWORDS:
            for w in words:
                if _has(w, blob):
                    return role, "weapon %r contains %r" % (wname, w)
        st = (wpn.get("sub_type") or "").upper()
        if st in ROLE_SUBTYPE:
            return ROLE_SUBTYPE[st], "weapon sub_type %s" % st

    for st in subtypes:
        r = ROLE_SUBTYPE.get((st or "").upper())
        if r:
            return r, "item sub_type %s" % st

    blob = " ".join(n for n in skill_names if n).upper()
    for tok, role in ROLE_SKILL_TOKEN.items():
        if _has(tok, blob):
            return role, "skill name contains %s" % tok

    if move_range_cm is not None:
        if move_range_cm >= RANGED_MOVE_RANGE_CM:
            return "Gunner", ("move_range %g cm >= %g cm (p90 korpus = 2500 cm)"
                              % (move_range_cm, RANGED_MOVE_RANGE_CM))
        if move_range_cm <= CLOSE_MOVE_RANGE_CM:
            return "Brawler", ("move_range %g cm <= %g cm (close-quarters)"
                               % (move_range_cm, CLOSE_MOVE_RANGE_CM))
        return "Brawler", ("move_range %g cm mid-band, no stronger signal"
                           % move_range_cm)

    return "Brawler", "default: no role signal in name/weapon/sub_type/skills/move_range"


# --------------------------------------------------------------------------- #
# pemetaan slot gear (4 slot Nexus)
#
# Nama KANONIK = Inggris, karena itu yang divalidasi build_catalog.py
# (GEAR_SLOTS) dan yang sudah dipakai data/gears/*.json bawaan Nexus.
# Padanan Indonesia (Senjata/Armor/Helm/Trinket) dipakai di docs/ dan disimpan
# sebagai `slotAliases` supaya doc 38 tetap terbaca.
# --------------------------------------------------------------------------- #

SLOT_ALIASES = {
    "Weapon": "Senjata",
    "Armor": "Armor",
    "Helmet": "Helm",
    "Trinket": "Trinket",
}

# item_type (OBSERVED) -> slot Nexus
ITEM_TYPE_SLOT = {
    "WEAPON": "Weapon",
    "ARMOR":  "Armor",
    "HELMET": "Helmet",
    "CLOAK":  "Trinket",
}
# label slot mentah pada `items[].slot`
ITEM_LABEL_SLOT = {
    "weapon": "Weapon",
    "armor":  "Armor",
    "cap":    "Helmet",
    "cloak":  "Trinket",
    "helmet": "Helmet",
    "shoes":  "Shoes",
}
# token slot skill (SD/ASD/AD/AS) -- bukti sekunder
SKILL_SLOT_TOKEN = {"SD": "Weapon", "ASD": "Armor", "AD": "Helmet", "AS": "Trinket"}


def gear_slot(item, slot_label):
    """-> (slot, reason)."""
    it = (item.get("item_type") or "").upper()
    if it in ITEM_TYPE_SLOT:
        return ITEM_TYPE_SLOT[it], "item_type=%s" % it
    tail = (slot_label or "").split(";")[-1].strip().lower()
    if tail in ITEM_LABEL_SLOT:
        return ITEM_LABEL_SLOT[tail], "slot label %r" % slot_label
    st = (item.get("sub_type") or "").upper()
    if st in ("CONTACT_WEAPON", "CHARGE_CONTACT", "BOW"):
        return "Weapon", "sub_type=%s" % st
    return None, "UNKNOWN: item_type=%r slot=%r" % (item.get("item_type"), slot_label)


# --------------------------------------------------------------------------- #
# kosmetik: 10 kategori Nexus <- family stem mesh (OBSERVED di korpus)
# --------------------------------------------------------------------------- #

COSMETIC_CATEGORIES = (
    "Rambut", "Wajah", "Atasan", "Bawahan", "Sepatu",
    "Set", "Punggung", "Aksesoris Kepala", "Lencana", "Aura",
)

# urutan penting: yang lebih spesifik dulu
COSMETIC_RULES = (
    ("Rambut",             ("hair",)),
    ("Wajah",              ("face", "eye", "mask")),
    ("Sepatu",             ("shoe", "boot", "sneaker", "slipper", "sandal")),
    ("Punggung",           ("wing", "backpack", "cloak", "_back_", "back_",
                            "bg_", "backwall")),
    ("Aksesoris Kepala",   ("cap", "hat", "glove", "helmet", "helm")),
    ("Lencana",            ("badge", "emblem", "medal", "ring", "belt")),
    ("Aura",               ("aura",)),
    ("Set",                ("costume_", "dress", "outfit")),
    ("Atasan",             ("upper", "_top", "top_", "shirt", "jacket",
                            "coat", "vest")),
    ("Bawahan",            ("lower", "_pant", "pant", "bottom", "skirt")),
)

# stem yang sudah diklaim gear (helm/armor/senjata) -> bukan kosmetik
COSMETIC_EXCLUDE_SUBSTR = ("_body", "_hand", "_weapon", "_cloak", "eff_")


def cosmetic_category(stem):
    low = (stem or "").lower()
    for cat, words in COSMETIC_RULES:
        for w in words:
            if w in low:
                return cat, w
    return None, None


def build_cosmetics(export_files, gear_stems):
    """
    catalog_ls_cosmetics.json -- dari family stem mesh yang TERAMATI.

    Kejujuran: korpus ini TIDAK punya tabel kosmetik eksplisit. Lost Saga
    menyimpan kosmetik sebagai MESH terpisah (`drop_*_upper`, `costume_*`,
    `*_hair`, `*_cap`), bukan sebagai entri katalog dengan kategori. Jadi:

      * pengelompokan lewat stem -> `evidence: "STEM_ONLY"`
      * kategori tanpa family apa pun -> `evidence: "EMPTY"`, count 0.
        Ini bukan bug: `shoe`/`boot` dan `badge`/`emblem` memang tidak ada
        di 12.851 stem mesh hasil export.
      * stem yang sudah diklaim gear dikecualikan supaya tidak terhitung dua
        kali (helm gear != kosmetik kepala yang sama).
    """
    gear_lower = {s.lower() for s in gear_stems if s}
    cats = collections.OrderedDict((c, []) for c in COSMETIC_CATEGORIES)
    claimed = 0
    for f in export_files:
        stem = f.get("stem") or ""
        low = stem.lower()
        if low in gear_lower:
            claimed += 1
            continue
        cat, hit = cosmetic_category(stem)
        if not cat:
            continue
        cats[cat].append({
            "assetKey": "tex-mesh/%s" % slug(stem),
            "meshStem": stem,
            "matchedBy": hit,
            "glb": rel(f.get("out")),
            "verts": f.get("verts"),
            "faces": f.get("faces"),
        })

    out_cats = []
    for cat, rows in cats.items():
        seen = set()
        dedup = []
        for r in rows:
            if r["meshStem"] in seen:
                continue
            seen.add(r["meshStem"])
            dedup.append(r)
        out_cats.append({
            "category": cat,
            "count": len(dedup),
            "evidence": "STEM_ONLY" if dedup else "EMPTY",
            "items": dedup[:80],
        })

    return {"schema": "nexus.cosmetic.catalog.v1",
            "namespace": NAMESPACE,
            "generatedAt": GENERATED_AT,
            "categories": list(COSMETIC_CATEGORIES),
            "counts": {c["category"]: c["count"] for c in out_cats},
            "excludedByGearClaim": claimed,
            "note": ("Kosmetik di korpus = mesh terpisah, bukan tabel katalog. "
                     "Pengelompokan lewat stem; `evidence=STEM_ONLY` berarti "
                     "buktinya bentuk nama, `EMPTY` berarti family-nya tidak "
                     "ada di 12.851 stem mesh hasil export."),
            "byCategory": out_cats}

KIND_KEYWORDS = (
    ("Projectile", ("arrow", "bullet", "shot", "ball", "fireball", "missile",
                    "bomb", "throw", "slash_wave", "beam", "bolt", "gun")),
    ("Lunge",      ("dash", "lunge", "charge", "rush", "leap", "jump",
                    "roll", "blink", "slide")),
)


def move_kind(name, sub_type, motion_ani):
    blob = "%s %s %s" % (name or "", sub_type or "", motion_ani or "")
    blob = blob.lower()
    for kind, words in KIND_KEYWORDS:
        for w in words:
            if w in blob:
                return kind, "name/ani contains %r" % w
    return "Melee", "default: no projectile/lunge token"


# --------------------------------------------------------------------------- #
# assembly 3D per hero  (#MODEL_CFG graph + item meshes)
# --------------------------------------------------------------------------- #

# sp2_char.ini hanya punya 6 [characterN], 2 model berbeda, semua race HUMAN:
#   animodel/sp2_human_man.txt   -> human_man.skl, 13 anim
#   animodel/sp2_human_woman.txt -> human_man.skl, 15 anim
# Config mercenary TIDAK pernah menyebut [characterN] (OBSERVED: grep 'character'
# di config/mercenary/001/*.ini = 0 hasil selain kata "characters" di komentar).
# Jadi tautan hero -> base model = UNKNOWN; yang OBSERVED adalah mesh per item.
BASE_MODEL_FILES = ("animodel/sp2_human_man.txt", "animodel/sp2_human_woman.txt")
BASE_SKELETON = "human_man.skl"
BASE_LINK_REASON = ("sp2_char.ini punya hanya 6 [characterN] (2 model berbeda, "
                    "semua race HUMAN) dan config mercenary tidak pernah menyebut "
                    "[characterN] -> tautan hero->base model = UNKNOWN")


def assembly_of(m, assets_resolved):
    """
    Rangkai assembly 3D satu hero dari `assets_resolved` (SUDAH di-resolve
    parse_combat_ini: `{ext: [{name, found:[relpath,...]}, ...]}`).

    Memisahkan `bodyMesh` (stem berakhiran `_body`) dari `gearMeshes` supaya
    View layer bisa tahu mana yang diganti kosmetik/gear dan mana yang tetap.
    """
    res = assets_resolved or {}
    meshes = []
    for row in res.get(".msh") or []:
        for p in row.get("found") or []:
            meshes.append(p)
    if not meshes:                       # fallback: refs mentah
        for row in res.get(".msh") or []:
            if row.get("name"):
                meshes.append(row["name"])

    body, gear = [], []
    for p in meshes:
        stem = os.path.splitext(os.path.basename(p))[0].lower()
        (body if stem.endswith("_body") else gear).append(p)

    anim = [row.get("name") for row in (res.get(".ani") or []) if row.get("name")]
    skel = [row.get("name") for row in (res.get(".skl") or []) if row.get("name")]

    return {
        "bodyMesh": body[0] if body else None,
        "bodyMeshes": body,
        "gearMeshes": sorted(gear),
        "nMeshes": len(meshes),
        "skeletonCandidates": skel or [BASE_SKELETON],
        "baseModelFiles": list(BASE_MODEL_FILES),
        "baseModelReason": BASE_LINK_REASON,
        "animClips": sorted(set(a for a in anim if a))[:32],
        "nAnimRefs": len(anim),
    }


# --------------------------------------------------------------------------- #
# pemuat: katalog mentah
# --------------------------------------------------------------------------- #

def mesh_paths_of_item(item):
    """
    Semua path mesh/material/texture dari satu entri `items[]`.

    Bentuk mentah: `meshes = {family: [str|null, ...]}`. Ada juga bentuk dict
    (hasil resolve) -- ditangani supaya skrip tidak bergantung pada satu
    keluaran parser saja.
    """
    out = []
    for rows in (item.get("meshes") or {}).values():
        for row in rows or []:
            if isinstance(row, dict):
                for k in ("mesh", "material", "texture"):
                    out.extend(p for p in (row.get(k) or []) if p)
            elif isinstance(row, str) and row:
                out.append(row)
    return out


def mesh_paths_of_merc(m):
    """Gabung `item_meshes` (SUDAH resolved parse_combat_ini) + `items[].meshes`."""
    out = []
    for rows in (m.get("item_meshes") or {}).values():
        for row in rows or []:
            if isinstance(row, dict):
                for k in ("mesh", "material", "texture"):
                    out.extend(p for p in (row.get(k) or []) if p)
            elif isinstance(row, str) and row:
                out.append(row)
    for it in (m.get("items") or {}).values():
        out.extend(mesh_paths_of_item(it))
    return out


def load_mercs():
    """Semua parsed/combat/mercenary_NNN.json -> list record (urut NNN)."""
    d = os.path.join(ROOT, "parsed", "combat")
    if not os.path.isdir(d):
        raise SystemExit("tidak ada %s -- jalankan parse_combat_ini.py --all dulu" % d)
    pat = re.compile(r"^mercenary_(\d+)\.json$")
    out = []
    for fn in sorted(os.listdir(d)):
        m = pat.match(fn)
        if not m:
            continue
        with open(os.path.join(d, fn), encoding="utf-8") as fh:
            rec = json.load(fh)
        rec["_id"] = m.group(1)
        rec["_file"] = fn
        out.append(rec)
    return out


def load_csv():
    """parsed/combat/combat_numbers.csv -> (rows_by_merc, header)."""
    p = os.path.join(ROOT, "parsed", "combat", "combat_numbers.csv")
    rows = collections.defaultdict(list)
    header = []
    if not os.path.isfile(p):
        return rows, header
    with open(p, encoding="utf-8-sig", newline="") as fh:
        rd = csv.DictReader(fh)
        header = rd.fieldnames or []
        for r in rd:
            rows[(r.get("merc") or "").strip()].append(r)
    return rows, header


def load_ani_census():
    """
    -> (stems, paths)  keduanya lowercase-stem keyed.

    Census dipakai sebagai INDEKS PATH, bukan cuma angka: 17.308 dari 17.337
    `.ani` ada persis di `rs/resource/animation` + `map/resource/animation`,
    sisanya di subfolder (trail_ani, mesh, texture). Tanpa indeks ini,
    `find_ani_path` harus walks seluruh extracted/ per stem.
    """
    p = os.path.join(ROOT, "parsed", "ani", "ani_census.csv")
    stems, paths = {}, {}
    if not os.path.isfile(p):
        return stems, paths
    with open(p, encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh):
            path = (r.get("path") or "").strip()
            if not path:
                continue
            stem = os.path.splitext(os.path.basename(path))[0].lower()
            stems.setdefault(stem, r)      # kembar: ambil yang pertama
            paths.setdefault(stem, path)
    return stems, paths


def load_cms_index():
    p = os.path.join(ROOT, "parsed", "3d", "cms_index.json")
    if not os.path.isfile(p):
        return []
    with open(p, encoding="utf-8") as fh:
        d = json.load(fh)
    return d.get("files") or []


def load_export_index():
    p = os.path.join(ROOT, "parsed", "3d", "export", "export_index.json")
    if not os.path.isfile(p):
        return []
    with open(p, encoding="utf-8") as fh:
        d = json.load(fh)
    return d.get("files") or []


def find_ani_path(stem):
    """
    Stem .ani -> path absolut, lewat indeks census (O(1)). None jika tak ada.

    PENTING: kolom `path` pada ani_census.csv relatif terhadap `extracted/`,
    BUKAN terhadap ROOT (`rs/resource/animation/x.ani`). Dua kandidat diuji.
    """
    p = _ANI_PATHS.get((stem or "").lower())
    if not p:
        return None
    for base in (ROOT, os.path.join(ROOT, "extracted")):
        full = p if os.path.isabs(p) else os.path.join(base, p)
        if os.path.isfile(full):
            return full
    return None


_ANI_CACHE = {}
_ANI_PATHS = {}          # stem(.ani, lower) -> path relatif, diisi di main()


def ani_record(stem):
    """Parse satu .ani -> record, atau None. Di-cache per stem."""
    if stem in _ANI_CACHE:
        return _ANI_CACHE[stem]
    path = find_ani_path(stem)
    rec = None
    if path:
        try:
            rec = parse_ani.AniReader(path).parse()
        except Exception as exc:                       # Truncated, dll
            rec = {"path": path, "error": str(exc)}
    _ANI_CACHE[stem] = (rec, path)
    return _ANI_CACHE[stem]


# --------------------------------------------------------------------------- #
# timing move dari .ani
# --------------------------------------------------------------------------- #

FIRE_START = ("fire_s",)
FIRE_END = ("fire_e", "firemotion_e", "tracking_e", "fire_sliding")


def derive_timing(ani_rec, csv_row):
    """
    startup / active / recovery / total dalam tick 60 Hz.

    OBSERVED : .ani punya event fire_s dan fire_e -> batas nyata.
    INFERRED : tidak ada fire_* -> pakai pre_delay dari .ini + sisa dibagi 30/50/20.
    UNKNOWN  : .ani tidak ada / tidak punya event.
    """
    total = None
    startup = active = recovery = None
    source = "UNKNOWN"
    events = []

    if ani_rec:
        ft = num(ani_rec.get("fullTime"))
        total = ticks_from_ms(ft)
        if total is None and ani_rec.get("ticks_60hz") is not None:
            total = int(ani_rec["ticks_60hz"])
        ev = ani_rec.get("events") or []
        for e in ev:
            t = e.get("tick60")
            if t is None:
                continue
            events.append({"tick": int(round(t)),
                           "name": e.get("name"),
                           "param": e.get("param")})
        fs = [e["tick"] for e in events if e["name"] in FIRE_START]
        fe = [e["tick"] for e in events if e["name"] in FIRE_END]
        if fs and fe:
            s = min(fs)
            e2 = max(x for x in fe if x > s) if any(x > s for x in fe) else max(fe)
            startup = s
            active = max(0, e2 - s)
            recovery = max(0, (total or 0) - e2)
            source = "OBSERVED"

    if source == "OBSERVED" and total:
        return total, startup, active, recovery, source, events

    # ---- fallback INFERRED ----
    pre = None
    if csv_row is not None:
        pre = num(csv_row.get("pre_delay_ms"))
    if pre is None and ani_rec:
        pre = num(ani_rec.get("pre_delay_ms"))
    if total and pre is not None:
        startup = max(0, min(total, ticks_from_ms(pre)))
        rest = max(0, total - startup)
        active = int(round(rest * 0.50))
        recovery = rest - active
        source = "INFERRED(pre_delay + 50/50 split)"
        return total, startup, active, recovery, source, events

    if total:
        startup = int(round(total * 0.25))
        active = int(round(total * 0.50))
        recovery = total - startup - active
        source = "INFERRED(25/50/25 split, no fire_* event)"
        return total, startup, active, recovery, source, events

    return None, None, None, None, source, events


# --------------------------------------------------------------------------- #
# builder
# --------------------------------------------------------------------------- #

def build_heroes(mercs, csv_by_merc, census):
    """catalog_ls_heroes.json + peta assetKey."""
    heroes = []
    for i, m in enumerate(mercs):
        mid = m["_id"]
        disp = m.get("display_name") or mid
        rows = csv_by_merc.get(mid) or csv_by_merc.get(disp) or []
        subtypes = [(it.get("sub_type") or "")
                    for it in (m.get("items") or {}).values()]
        skill_names = [(s.get("name") or "") for s in (m.get("skills") or {}).values()]
        reach = reach_of(rows)
        role, reason = map_role(disp, skill_names, subtypes, reach,
                                list((m.get("items") or {}).values()))

        meshes = mesh_paths_of_merc(m)
        anim_clips = sorted({
            (s.get("motion") or {}).get("ani")
            for s in (m.get("skills") or {}).values()
            if (s.get("motion") or {}).get("ani")
        })

        heroes.append({
            "assetKey": "hero/%s-%s" % (mid, slug(disp, mid)),
            "assetId": i,
            "sourceId": mid,
            "displayName": disp,
            "role": role,
            "roleReason": reason,
            "reach": {
                "moveRangeCm": reach,
                "moveRangeUnit": cm(reach),
                "band": ("ranged" if reach is not None
                         and reach >= RANGED_MOVE_RANGE_CM else
                         "close" if reach is not None
                         and reach <= CLOSE_MOVE_RANGE_CM else
                         "mid-or-unknown"),
                "source": "OBSERVED(combat_numbers.csv move_range)"
                          if reach is not None else "UNKNOWN(no csv row)",
            },
            "counts": {
                "items": len(m.get("items") or {}),
                "skills": len(m.get("skills") or {}),
                "attributes": m.get("attribute_count"),
            },
            "assets": {
                "meshes": sorted(set(meshes))[:24],
                "animClips": anim_clips[:24],
                "nAnimClips": len(anim_clips),
            },
            "assembly": assembly_of(m, m.get("assets_resolved")),
            "lifecycle": "parsed",
        })
    return {"schema": "nexus.hero.catalog.v1",
            "namespace": NAMESPACE,
            "generatedAt": GENERATED_AT,
            "count": len(heroes),
            "heroes": heroes}


def build_moves(mercs, csv_by_merc, census, hero_key_of):
    """catalog_ls_combat_moves.json"""
    moves = []
    missing_ani = collections.Counter()
    timing_hist = collections.Counter()

    for m in mercs:
        mid = m["_id"]
        disp = m.get("display_name") or mid
        hkey = hero_key_of[mid]
        rows = csv_by_merc.get(mid) or csv_by_merc.get(disp) or []
        row_by_slot = {}
        for r in rows:
            row_by_slot[((r.get("skill_sec") or "") + "|" + (r.get("skill_name") or ""))] = r

        for sec, sk in sorted((m.get("skills") or {}).items()):
            name = sk.get("name") or sec
            motion = sk.get("motion") or {}
            ani = motion.get("ani")
            stem = os.path.splitext(ani)[0] if ani else None

            csv_row = row_by_slot.get(sec + "|" + name) or row_by_slot.get(name) or None
            if csv_row is None and rows:
                # fallback: satu-satunya baris yang cocok nama skillnya
                match = [r for r in rows if (r.get("skill_name") or "") == name]
                csv_row = match[0] if len(match) == 1 else None

            ani_rec = None
            if stem:
                ani_rec, _p = ani_record(stem)
                if ani_rec is None:
                    missing_ani[stem] += 1

            total, s, a, rec_, source, events = derive_timing(ani_rec, csv_row)
            timing_hist[source] += 1

            kind, kind_reason = move_kind(name, sk.get("sub_type"), ani)
            slot_label = sk.get("slot") or ""
            tok = slot_label.split(";")[-1].strip().upper()
            gslot = SKILL_SLOT_TOKEN.get(tok)

            tgt = sk.get("targeting") or {}
            gauge = sk.get("gauge") or {}

            moves.append({
                "moveId": "%s-%s" % (mid, sec),
                "heroAssetKey": hkey,
                "name": name,
                "kind": kind,
                "kindReason": kind_reason,
                "skillSlot": tok or None,
                "gearSlot": gslot,
                "skillType": num(sk.get("type")),
                "subType": num(sk.get("sub_type")),
                "clip": {
                    "ani": rel(ani_rec.get("path")) if ani_rec else rel(ani),
                    "stem": stem,
                    "fullTimeMs": num(ani_rec.get("fullTime")) if ani_rec else None,
                    "ticks60": total,
                    "timeRate": num(motion.get("time_rate")),
                    "endDelayMs": num(motion.get("end_delay")),
                    "loopAnimation": motion.get("loop_animation"),
                },
                "timing": {
                    "startupTicks": s,
                    "activeTicks": a,
                    "recoveryTicks": rec_,
                    "cooldownTicks": None,      # tidak ada di .ini; di-set di Nexus
                    "totalTicks": total,
                    "source": source,
                },
                "range": {
                    "autotargetRangeCm": num(tgt.get("autotarget_range")),
                    "autotargetRangeUnit": cm(tgt.get("autotarget_range")),
                    "minAngle": num(tgt.get("autotarget_min_angle")),
                    "maxAngle": num(tgt.get("autotarget_max_angle")),
                },
                "gauge": {"need": num(gauge.get("need_gauge"))},
                "numbers": {
                    "damageRate": num(csv_row.get("damage_rate")) if csv_row else None,
                    "pushPower": num(csv_row.get("push_power")) if csv_row else None,
                    "blowPower": num(csv_row.get("blow_power")) if csv_row else None,
                    "airPushPower": num(csv_row.get("air_push_power")) if csv_row else None,
                    "explosionRangeCm": cm(csv_row.get("explosion_range")) if csv_row else None,
                    "moveRangeCm": cm(csv_row.get("move_range")) if csv_row else None,
                    "hit": csv_row.get("hit") if csv_row else None,
                    "elementType": csv_row.get("element_type") if csv_row else None,
                },
                "events": events[:64],
            })

    return {"schema": "nexus.combat.catalog.v1",
            "namespace": NAMESPACE,
            "generatedAt": GENERATED_AT,
            "calibration": {
                "cmToUnit": CM_TO_UNIT,
                "tickHz": TICK_HZ,
                "tickFormula": "round(fullTime_ms * 60 / 1000)",
            },
            "count": len(moves),
            "moves": moves}, {"missingAni": missing_ani, "timing": timing_hist}


def build_gears(mercs, hero_key_of):
    """catalog_ls_gears.json -- gear memberi SKILL, bukan stat mentah."""
    gears = []
    slot_hist = collections.Counter()
    for m in mercs:
        mid = m["_id"]
        hkey = hero_key_of.get(mid)
        for iid, it in sorted((m.get("items") or {}).items()):
            slot, reason = gear_slot(it, it.get("slot"))
            slot_hist[slot or "UNASSIGNED"] += 1
            coll = it.get("collision") or {}
            gears.append({
                "assetKey": "gear/%s-%s" % (mid, slug(it.get("name") or iid, iid)),
                "assetId": len(gears),
                "sourceId": "%s:%s" % (mid, iid),
                "heroAssetKey": hkey,
                "slot": slot,
                "slotReason": reason,
                "name": it.get("name"),
                "itemType": it.get("item_type"),
                "subType": it.get("sub_type"),
                "armorClass": num(it.get("armor_class")),
                "speedClass": num(it.get("speed_class")),
                "collisionMesh": coll.get("collision_mesh"),
                "collisionMeshScale": num(coll.get("collision_mesh_scale")),
                "grantsSkill": True,          # aturan inti: gear => skill
                "skillStateId": "%s:%s" % (mid, iid),
                "resolvedMeshes": sorted(set(mesh_paths_of_item(it)))[:16],
                "lifecycle": "parsed",
            })
    return {"schema": "nexus.gear.catalog.v1",
            "namespace": NAMESPACE,
            "generatedAt": GENERATED_AT,
            "count": len(gears),
            "slots": ["Weapon", "Armor", "Helmet", "Trinket"],
            "slotAliases": SLOT_ALIASES,
            "gears": gears}, slot_hist


def build_colliders(cms_files):
    """catalog_ls_colliders.json -- OBB x 0.01 dari parse_cms."""
    colliders = []
    bad = 0
    for row in cms_files:
        path = os.path.join(ROOT, (row.get("rel") or "").replace("\\", os.sep))
        if not os.path.isfile(path):
            bad += 1
            continue
        try:
            r = parse_cms.parse_cms(path)
        except Exception:
            bad += 1
            continue
        stem = os.path.splitext(os.path.basename(path))[0]
        entry = {
            "assetKey": "collide/%s" % slug(stem),
            "sourceRel": rel(path),
            "kind": r.get("kind"),
            "eofExact": r.get("eof"),
        }
        if r.get("kind") == "primitives":
            prims = []
            for p in r.get("primitives") or []:
                corners = parse_cms.obb_corners(p["center"], p["axes"], p["size"])
                prims.append({
                    "centerCm": [round(x, 3) for x in p["center"]],
                    "sizeCm": [round(x, 3) for x in p["size"]],
                    "centerUnit": [cm(x) for x in p["center"]],
                    "sizeUnit": [cm(x) for x in p["size"]],
                    "axes": [[round(x, 4) for x in a] for a in p["axes"]],
                    "cornersUnit": [[cm(x) for x in c] for c in corners],
                    "orthonormal": (p.get("axes_metrics") or {}).get("orthonormal"),
                })
            entry["primitives"] = prims
            entry["nPrimitives"] = len(prims)
            entry["boneName"] = r.get("bone_name")
        elif r.get("kind") == "mesh":
            vs = r.get("vertices") or []
            if vs:
                mins = [min(v[i] for v in vs) for i in range(3)]
                maxs = [max(v[i] for v in vs) for i in range(3)]
                entry["aabbCm"] = {"min": [round(x, 3) for x in mins],
                                   "max": [round(x, 3) for x in maxs]}
                entry["aabbUnit"] = {"min": [cm(x) for x in mins],
                                     "max": [cm(x) for x in maxs]}
            entry["nVertices"] = r.get("vertex_count_declared")
            entry["nFaces"] = r.get("face_count_derived")
            entry["boneName"] = r.get("bone_name")
        else:
            bad += 1
        colliders.append(entry)

    return {"schema": "nexus.collider.catalog.v1",
            "namespace": NAMESPACE,
            "generatedAt": GENERATED_AT,
            "count": len(colliders),
            "unparsed": bad,
            "colliders": colliders}


def build_shop(hero_cat, gear_cat, cosmetic_cat):
    """catalog_ls_shop.json -- harga dari data/ yang sudah ditulis Nexus."""
    price_sets = None
    p = os.path.join(REPO, "data", "shop", "price_sets.json")
    if os.path.isfile(p):
        with open(p, encoding="utf-8") as fh:
            price_sets = json.load(fh)

    def offer(asset_key, name, kind, slot=None, role=None):
        return {"assetKey": asset_key, "name": name, "kind": kind,
                "slot": slot, "role": role}

    offers = []
    for h in hero_cat["heroes"]:
        offers.append(offer(h["assetKey"], h["displayName"], "hero",
                            role=h["role"]))
    for g in gear_cat["gears"]:
        offers.append(offer(g["assetKey"], g["name"], "gear", slot=g["slot"]))
    for c in cosmetic_cat["byCategory"]:
        for it in c["items"]:
            offers.append(offer(it["assetKey"], it["meshStem"], "cosmetic",
                                slot=c["category"]))

    return {"schema": "nexus.shop.catalog.v1",
            "namespace": NAMESPACE,
            "generatedAt": GENERATED_AT,
            "priceSource": rel(p) if price_sets else None,
            "priceSets": price_sets,
            "counts": {"hero": len(hero_cat["heroes"]),
                       "gear": len(gear_cat["gears"]),
                       "cosmetic": sum(c["count"] for c in cosmetic_cat["byCategory"])},
            "offers": offers}


# --------------------------------------------------------------------------- #
# main
# --------------------------------------------------------------------------- #

def main(argv=None):
    global _ANI_PATHS

    argv = list(argv if argv is not None else sys.argv[1:])
    quiet = "--quiet" in argv
    only = None
    if "--limit" in argv:
        only = int(argv[argv.index("--limit") + 1])

    t0 = time.time()
    log = (lambda *a: None) if quiet else (lambda *a: print(*a, flush=True))

    def say(fmt, *a):
        log("[%6.1fs] " % (time.time() - t0) + (fmt % a if a else fmt))

    say("research root : %s" % ROOT)
    say("nexus repo    : %s" % REPO)
    say("out dir       : %s" % OUT_DIR)
    os.makedirs(OUT_DIR, exist_ok=True)

    mercs = load_mercs()
    if only:
        mercs = mercs[:only]
    say("mercenaries   : %d" % len(mercs))

    csv_by_merc, header = load_csv()
    say("combat csv    : %d merc keys, %d cols" % (len(csv_by_merc), len(header)))

    census, _ANI_PATHS = load_ani_census()
    say("ani census    : %d stems" % len(census))

    cms_files = load_cms_index()
    export_files = load_export_index()
    say("cms index     : %d" % len(cms_files))
    say("export index  : %d" % len(export_files))

    hero_cat = build_heroes(mercs, csv_by_merc, census)
    hero_key_of = {h["sourceId"]: h["assetKey"] for h in hero_cat["heroes"]}
    say("heroes        : %d" % hero_cat["count"])

    move_cat, move_stats = build_moves(mercs, csv_by_merc, census, hero_key_of)
    say("moves         : %d" % move_cat["count"])

    gear_cat, slot_hist = build_gears(mercs, hero_key_of)
    say("gears         : %d  %s" % (gear_cat["count"], dict(slot_hist)))

    gear_stems = set()
    for g in gear_cat["gears"]:
        for p in g.get("resolvedMeshes") or []:
            gear_stems.add(os.path.splitext(os.path.basename(p))[0])
    cos_cat = build_cosmetics(export_files, gear_stems)
    say("cosmetics     : %s  (excluded by gear claim: %d)"
        % (cos_cat["counts"], cos_cat["excludedByGearClaim"]))

    say("colliders     : parsing .cms ...")
    col_cat = build_colliders(cms_files)
    say("colliders     : %d (%d unparsed)" % (col_cat["count"], col_cat["unparsed"]))

    shop_cat = build_shop(hero_cat, gear_cat, cos_cat)
    say("shop offers   : %d" % len(shop_cat["offers"]))

    # ---- tulis ----
    write_json(os.path.join(OUT_DIR, "catalog_ls_heroes.json"), hero_cat)
    write_json(os.path.join(OUT_DIR, "catalog_ls_combat_moves.json"), move_cat)
    write_json(os.path.join(OUT_DIR, "catalog_ls_gears.json"), gear_cat)
    write_json(os.path.join(OUT_DIR, "catalog_ls_cosmetics.json"), cos_cat)
    write_json(os.path.join(OUT_DIR, "catalog_ls_colliders.json"), col_cat)
    write_json(os.path.join(OUT_DIR, "catalog_ls_shop.json"), shop_cat)

    report = {
        "schema": "nexus.import.report.v1",
        "generatedAt": GENERATED_AT,
        "researchRoot": ROOT,
        "nexusRepo": REPO,
        "elapsedSeconds": round(time.time() - t0, 1),
        "inputs": {
            "mercenaries": len(mercs),
            "combatCsvMercKeys": len(csv_by_merc),
            "aniCensusStems": len(census),
            "cmsIndex": len(cms_files),
            "exportIndex": len(export_files),
        },
        "outputs": {
            "catalog_ls_heroes.json": hero_cat["count"],
            "catalog_ls_combat_moves.json": move_cat["count"],
            "catalog_ls_gears.json": gear_cat["count"],
            "catalog_ls_cosmetics.json": cos_cat["counts"],
            "catalog_ls_colliders.json": col_cat["count"],
            "catalog_ls_shop.json": len(shop_cat["offers"]),
        },
        "slotHistogram": dict(slot_hist),
        "timingSources": dict(move_stats["timing"]),
        "aniMissing": dict(move_stats["missingAni"].most_common(40)),
        "nAniMissing": sum(move_stats["missingAni"].values()),
        "roleHistogram": collections.Counter(
            h["role"] for h in hero_cat["heroes"]),
    }
    report["roleHistogram"] = dict(report["roleHistogram"])
    write_json(os.path.join(OUT_DIR, "import_report.json"), report)

    say("")
    say("WROTE %d files to %s" % (7, OUT_DIR))
    say("elapsed %.1fs" % report["elapsedSeconds"])
    return 0


if __name__ == "__main__":
    sys.exit(main())