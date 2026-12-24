#!/usr/bin/env python3
"""
build_catalog.py — satu sumber data hero/gear/kosmetik/harga Nexus Saga → artefak runtime.

Sumber (diedit manusia):
  data/catalog.meta.json        version + _note
  data/heroes/*.json            hero: identitas, harga (ref), gear bawaan, AI bot, move J/K (+ events[])
  data/gears/*.json             satu gear per file, gearId unik (siap gear non-bawaan/drop)
  data/cosmetics/*.json         satu kosmetik per file, itemId unik
  data/shop/price_sets.json     set harga sewa/permanen (dirujuk 'prices')
  data/shop/hero_prices.json    aturan harga hero (dirujuk 'price' di hero)

Hasil (JANGAN edit manual):
  backend/src/PhotonBackend.Api/Data/Catalog/catalog.json   → Catalog/Shop/Inventory/Loadout backend
  game/Assets/QuantumUser/Data/combat_moves.json            → baker Unity → NxMoveAsset/NxHeroConfig/NxRoster

Pakai:
  python tools/build_catalog.py           # tulis artefak
  python tools/build_catalog.py --check   # gagal (exit 1) bila artefak di disk beda dari sumber
"""
import argparse
import glob
import json
import os
import sys
from collections import OrderedDict

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATA = os.path.join(ROOT, "data")
CATALOG_OUT = os.path.join(ROOT, "backend", "src", "PhotonBackend.Api", "Data", "Catalog", "catalog.json")
MOVES_OUT = os.path.join(ROOT, "game", "Assets", "QuantumUser", "Data", "combat_moves.json")

FP_ONE = 65536                       # Photon.Deterministic.FP: Q48.16
TICK_RATE = 60
DECK_SIZE = 2                        # samakan dgn NxHeroes.DeckSize & LoadoutService.DeckSize
ROLES = ("Brawler", "Gunner", "Support", "Bruiser", "Assassin")
GEAR_SLOTS = ("Weapon", "Armor", "Helmet", "Trinket")
COSMETIC_SLOTS = ("Hair", "Face", "Top", "Bottom", "Shoes", "Set", "Back", "HeadAcc", "Badge", "Aura")
DURATIONS = ("D7", "D30", "Permanent")
CURRENCIES = ("gold", "micash")
MOVE_KINDS = {"melee": 0, "projectile": 1, "lunge": 2}
AI_STYLES = {"melee": 0, "zoner": 1}
EVENT_TYPES = ("trail", "sfx", "vfx", "hitstop", "expression", "camera_shake")
HERO_CATALOG_KEYS = ("heroId", "name", "archetype", "starter", "priceGold", "priceMiCash",
                     "goldUnlockAfterDays", "rotationFree", "releaseSeason", "portrait", "mesh")


class BuildError(Exception):
    pass


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f, object_pairs_hook=OrderedDict)


def load_dir(sub):
    files = sorted(glob.glob(os.path.join(DATA, sub, "*.json")))
    return [(os.path.relpath(p, ROOT), load(p)) for p in files]


def strip_meta(o):
    return OrderedDict((k, v) for k, v in o.items() if not k.startswith("_"))


def need(cond, where, msg):
    if not cond:
        raise BuildError("%s: %s" % (where, msg))


def fp_raw(v, where):
    need(isinstance(v, (int, float)) and not isinstance(v, bool), where, "angka FP harus number")
    return int(round(v * FP_ONE))


def uniq(items, key, kind):
    seen = {}
    for src, o in items:
        need(key in o, src, "tanpa %s" % key)
        need(o[key] not in seen, src, "%s %s duplikat (juga di %s)" % (kind, o[key], seen.get(o[key])))
        seen[o[key]] = src
    return seen


# ---------------------------------------------------------------- shop
def build_prices():
    sets = strip_meta(load(os.path.join(DATA, "shop", "price_sets.json")))
    for name, opts in sets.items():
        need(isinstance(opts, list) and opts, "price_sets." + name, "harus list opsi")
        for o in opts:
            need(o.get("currency") in CURRENCIES, "price_sets." + name, "currency %r" % o.get("currency"))
            need(o.get("duration") in DURATIONS, "price_sets." + name, "duration %r" % o.get("duration"))
            need(isinstance(o.get("amount"), int) and o["amount"] > 0, "price_sets." + name, "amount > 0")
    hero_prices = strip_meta(load(os.path.join(DATA, "shop", "hero_prices.json")))
    return sets, hero_prices


# ---------------------------------------------------------------- moves
def build_move(m, where):
    need(m.get("kind") in MOVE_KINDS, where, "kind harus salah satu %s" % list(MOVE_KINDS))
    need(isinstance(m.get("moveId"), str) and m["moveId"], where, "moveId wajib")
    ints = ("startup", "active", "recovery", "cooldown", "hitStun", "hitPause")
    for k in ints:
        need(isinstance(m.get(k), int) and m[k] >= 0, where, "%s int >= 0" % k)
    kind = m["kind"]
    if kind in ("melee", "lunge"):
        need(m["active"] > 0, where, "melee/lunge butuh active > 0")
    if kind == "lunge":
        need(isinstance(m.get("dashTicks"), int) and m["dashTicks"] > 0, where, "lunge butuh dashTicks")
        need(isinstance(m.get("invulnTicks"), int) and 0 <= m["invulnTicks"] <= 255, where, "invulnTicks 0..255")
    if kind == "projectile":
        need(m.get("projectileSpeed", 0) > 0, where, "projectile butuh projectileSpeed > 0")
        need(isinstance(m.get("projectileLife"), int) and m["projectileLife"] > 0, where, "projectileLife > 0")
    total = m["startup"] + max(m["active"], 1) + m["recovery"]
    events = []
    for i, ev in enumerate(m.get("events", [])):
        w = "%s.events[%d]" % (where, i)
        need(ev.get("type") in EVENT_TYPES, w, "type harus salah satu %s" % list(EVENT_TYPES))
        need(isinstance(ev.get("tick"), int) and 0 <= ev["tick"] < max(total, 1) + 60, w, "tick offset di luar durasi move")
        events.append(OrderedDict([("tick", ev["tick"]), ("type", ev["type"]), ("param", str(ev.get("param", "")))]))
    out = OrderedDict([
        ("moveId", m["moveId"]), ("kind", kind), ("kindId", MOVE_KINDS[kind]),
        ("startupTicks", m["startup"]), ("activeTicks", m["active"]), ("recoveryTicks", m["recovery"]),
        ("cooldownTicks", m["cooldown"]),
        ("groundOnly", bool(m.get("groundOnly", False))),
        ("allowedInCritical", bool(m.get("allowedInCritical", True))),
        ("isSkill", bool(m.get("isSkill", False))),
        ("hitStunTicks", m["hitStun"]), ("hitPauseTicks", m["hitPause"]),
        ("projectileLife", m.get("projectileLife", 0)),
        ("dashTicks", m.get("dashTicks", 0)), ("invulnTicks", m.get("invulnTicks", 0)),
    ])
    for k in ("damage", "knockback", "launchUp", "range", "projectileSpeed"):
        v = m.get(k, 0)
        out[k] = v
        out[k + "Raw"] = fp_raw(v, "%s.%s" % (where, k))
    need(out["rangeRaw"] > 0, where, "range > 0")
    out["events"] = events
    return out


# ---------------------------------------------------------------- build
def build():
    meta = load(os.path.join(DATA, "catalog.meta.json"))
    price_sets, hero_prices = build_prices()
    heroes = load_dir("heroes")
    gears = load_dir("gears")
    cosmetics = load_dir("cosmetics")
    need(heroes, "data/heroes", "kosong")

    uniq(heroes, "heroId", "heroId")
    uniq(heroes, "name", "nama hero")
    gear_by_id = {g["gearId"]: (src, g) for src, g in gears}
    uniq(gears, "gearId", "gearId")
    uniq(cosmetics, "itemId", "itemId")
    hero_ids = {h["heroId"] for _, h in heroes}

    # gear
    for src, g in gears:
        need(g.get("slot") in GEAR_SLOTS, src, "slot harus salah satu %s" % (GEAR_SLOTS,))
        need(g.get("heroId") in hero_ids, src, "heroId %r tidak ada di data/heroes" % g.get("heroId"))
        need(isinstance(g.get("skillStateId"), str) and g["skillStateId"], src, "gear memberi SKILL: skillStateId wajib")
        # Fase 4: "mesh" = stem PNG tekstur (NexusCache/ls-assets) utk thumbnail.
        need(isinstance(g.get("mesh", ""), str), src, "mesh harus string (stem PNG, '' = tanpa thumbnail)")
        if "prices" in g:
            need(g["prices"] in price_sets, src, "prices %r tidak ada di price_sets" % g["prices"])

    # kosmetik
    for src, c in cosmetics:
        need(c.get("slot") in COSMETIC_SLOTS, src, "slot harus salah satu %s" % (COSMETIC_SLOTS,))
        for s in c.get("occupiesSlots", []):
            need(s in COSMETIC_SLOTS, src, "occupiesSlots %r" % s)
        if c.get("isDefault"):
            need("prices" not in c, src, "item default tidak dijual")
        else:
            need(c.get("prices") in price_sets, src, "prices %r tidak ada di price_sets" % c.get("prices"))
        # Fase 4: kosmetik lama (2001..2110) tidak punya mesh — boleh kosong.
        need(isinstance(c.get("mesh", ""), str), src, "mesh harus string (stem PNG, '' = tanpa thumbnail)")

    # hero + move
    cat_heroes, mv_heroes, mv_moves, move_ids = [], [], [], set()
    for src, h in sorted(heroes, key=lambda t: t[1]["heroId"]):
        need(isinstance(h["heroId"], int) and 0 <= h["heroId"] <= 254, src, "heroId 0..254 (byte; PickHero = heroId+1)")
        need(h.get("archetype") in ROLES, src, "archetype harus salah satu %s" % (ROLES,))
        need(h.get("price") in hero_prices, src, "price %r tidak ada di hero_prices" % h.get("price"))
        slots = []
        for gid in h.get("gear", []):
            need(gid in gear_by_id, src, "gear %s tidak ada di data/gears" % gid)
            g = gear_by_id[gid][1]
            need(g["heroId"] == h["heroId"], src, "gear %s milik hero %s" % (gid, g["heroId"]))
            need(g.get("isDefault"), src, "gear bawaan %s harus isDefault" % gid)
            slots.append(g["slot"])
        need(sorted(slots) == sorted(GEAR_SLOTS), src, "gear bawaan harus tepat 4 slot %s, dapat %s" % (GEAR_SLOTS, slots))

        merged = dict(h); merged.update(hero_prices[h["price"]])
        # Fase 4: "portrait" = stem PNG tekstur korpus (NexusCache/ls-assets),
        # dipakai UI Toolkit + NxAssetLoader untuk thumbnail hero.
        need(isinstance(merged.get("portrait"), str) and merged["portrait"],
             src, "hero butuh field 'portrait' (stem tekstur korpus)")
        # Fase 4: "mesh" = stem mesh korpus utk .glb preview avatar; "" = hero
        # tanpa body mesh (Human Man). Boleh kosong, tapi wajib berupa string.
        need(isinstance(merged.get("mesh", ""), str), src, "mesh harus string (stem mesh, '' = tanpa body)")
        cat_heroes.append(OrderedDict((k, merged.get(k)) for k in HERO_CATALOG_KEYS))

        ai = h.get("ai", {})
        need(ai.get("style") in AI_STYLES, src, "ai.style harus salah satu %s" % list(AI_STYLES))
        moves = h.get("moves", {})
        need("attack" in moves and "skill" in moves, src, "moves.attack & moves.skill wajib")
        refs = {}
        for slot in ("attack", "skill"):
            mv = build_move(moves[slot], "%s.moves.%s" % (src, slot))
            need(mv["moveId"] not in move_ids, src, "moveId %s duplikat" % mv["moveId"])
            move_ids.add(mv["moveId"])
            mv_moves.append(mv)
            refs[slot] = mv["moveId"]
        mv_heroes.append(OrderedDict([
            ("heroId", h["heroId"]), ("name", h["name"]), ("archetype", h["archetype"]),
            ("tagline", h.get("tagline", "")), ("portrait", h.get("portrait", "")),
            ("controls", list(h.get("controls", []))),
            ("attack", refs["attack"]), ("skill", refs["skill"]),
            ("ai", OrderedDict([
                ("style", ai["style"]), ("styleId", AI_STYLES[ai["style"]]),
                ("retreatRange2Raw", fp_raw(ai.get("retreatRange2", 0), src + ".ai")),
                ("advanceRange2Raw", fp_raw(ai.get("advanceRange2", 0), src + ".ai")),
                ("attackRange2Raw", fp_raw(ai.get("attackRange2", 0), src + ".ai")),
                ("attackInterval", int(ai.get("attackInterval", 0))),
            ])),
        ]))
    need(len(mv_heroes) >= DECK_SIZE, "data/heroes", "minimal %d hero (deck)" % DECK_SIZE)

    catalog = OrderedDict([
        ("version", meta["version"]),
        ("_note", meta["_note"] + " DIBUAT tools/build_catalog.py dari data/ — jangan edit manual."),
        ("heroes", cat_heroes),
        ("gear", [strip_meta(g) for _, g in sorted(gears, key=lambda t: t[1]["gearId"])]),
        ("cosmetics", [strip_meta(c) for _, c in sorted(cosmetics, key=lambda t: t[1]["itemId"])]),
        ("priceSets", price_sets),
    ])
    moves_doc = OrderedDict([
        ("_note", "DIBUAT tools/build_catalog.py dari data/heroes — jangan edit manual. Baker: Nexus ▸ Bake Combat Moves."),
        ("version", 1), ("tickRate", TICK_RATE), ("fpOne", FP_ONE), ("deckSize", DECK_SIZE),
        ("heroes", mv_heroes), ("moves", mv_moves),
    ])
    return catalog, moves_doc


# ---------------------------------------------------------------- serialisasi
def dump_catalog(cat):
    """Gaya file lama: satu entri per baris agar diff mudah dibaca."""
    def one(o):
        return "{ " + json.dumps(o, ensure_ascii=False)[1:-1] + " }"
    lines = ["{"]
    lines.append('  "version": %s,' % json.dumps(cat["version"]))
    lines.append('  "_note": %s,' % json.dumps(cat["_note"], ensure_ascii=False))
    for key in ("heroes", "gear", "cosmetics"):
        lines.append('  "%s": [' % key)
        items = cat[key]
        for i, o in enumerate(items):
            lines.append("    " + one(o) + ("," if i < len(items) - 1 else ""))
        lines.append("  ],")
    lines.append('  "priceSets": {')
    names = list(cat["priceSets"].keys())
    for n, name in enumerate(names):
        lines.append('    "%s": [' % name)
        opts = cat["priceSets"][name]
        for i, o in enumerate(opts):
            lines.append("      " + one(o) + ("," if i < len(opts) - 1 else ""))
        lines.append("    ]" + ("," if n < len(names) - 1 else ""))
    lines.append("  }")
    lines.append("}")
    return "\n".join(lines) + "\n"


def dump_moves(doc):
    return json.dumps(doc, ensure_ascii=False, indent=2) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="bandingkan saja, jangan tulis")
    a = ap.parse_args()
    try:
        catalog, moves = build()
    except BuildError as e:
        print("GAGAL:", e, file=sys.stderr)
        return 2
    outputs = [(CATALOG_OUT, dump_catalog(catalog)), (MOVES_OUT, dump_moves(moves))]
    stale = []
    for path, text in outputs:
        old = open(path, encoding="utf-8").read() if os.path.exists(path) else None
        if old != text:
            stale.append(os.path.relpath(path, ROOT))
            if not a.check:
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "w", encoding="utf-8", newline="\n") as f:
                    f.write(text)
    print("hero=%d gear=%d kosmetik=%d move=%d priceSets=%d" % (
        len(catalog["heroes"]), len(catalog["gear"]), len(catalog["cosmetics"]), len(moves["moves"]), len(catalog["priceSets"])))
    print("thumbnail mesh: hero=%d/%d gear=%d/%d kosmetik=%d/%d" % (
        sum(1 for h in catalog["heroes"] if h.get("portrait")), len(catalog["heroes"]),
        sum(1 for g in catalog["gear"] if g.get("mesh")), len(catalog["gear"]),
        sum(1 for c in catalog["cosmetics"] if c.get("mesh")), len(catalog["cosmetics"])))
    if a.check:
        if stale:
            print("BEDA dari sumber:", ", ".join(stale), file=sys.stderr)
            return 1
        print("artefak sinkron")
    else:
        print("ditulis:" if stale else "tidak ada perubahan", ", ".join(stale))
    return 0


if __name__ == "__main__":
    sys.exit(main())
