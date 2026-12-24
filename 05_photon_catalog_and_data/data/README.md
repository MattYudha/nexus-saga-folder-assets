# data/ — sumber konten Nexus Saga

Konten hero, gear, kosmetik, dan harga diedit **di sini**, bukan di `catalog.json` atau di kode Quantum.
Semua konten wajib asli Nexus Saga (urban cyber-street). Riset game lain hanya acuan pola struktur.

| Folder | Isi | Kunci unik |
|---|---|---|
| `heroes/*.json` | identitas, `archetype` (Brawler/Gunner/Support/Bruiser/Assassin), `price` → `shop/hero_prices.json`, `gear` bawaan (4 slot), `ai`, `moves.attack` (J) + `moves.skill` (K) | `heroId` (0..254), `moveId` |
| `gears/*.json` | satu gear per file; `skillStateId` wajib (gear memberi SKILL, bukan stat) | `gearId` |
| `cosmetics/*.json` | satu item per file; slot salah satu dari 10 kategori | `itemId` |
| `shop/price_sets.json` | set harga sewa/permanen (`D7`/`D30`/`Permanent`) | nama set |
| `shop/hero_prices.json` | aturan harga hero | nama aturan |
| `catalog.meta.json` | `version` + catatan katalog | — |

## Build

```
python tools/build_catalog.py          # tulis artefak
python tools/build_catalog.py --check  # exit 1 bila artefak tidak sinkron dengan data/
```

Artefak (jangan edit manual):
- `backend/src/PhotonBackend.Api/Data/Catalog/catalog.json` → backend (embedded) — redeploy `docker compose up -d --build api`.
- `game/Assets/QuantumUser/Data/combat_moves.json` → Unity auto-bake (atau menu **Nexus ▸ Bake Combat Moves**) ke
  `Assets/QuantumUser/Resources/NexusHeroes/` (`NxMoveAsset`, `NxHeroConfig`, `NxRoster`).

## Skema move

Tick 60 Hz, jarak dalam unit Quantum (meter). Angka desimal dikonversi ke FP raw (×65536) oleh generator.

| field | arti |
|---|---|
| `kind` | `melee` (sphere depan), `projectile`, `lunge` (dash + ayunan) |
| `startup` / `active` / `recovery` | tick sebelum aktif / jendela hitbox / terkunci setelah aktif berakhir |
| `cooldown` | ke `AttackCd` (J) atau `SkillCd` (K) |
| `groundOnly`, `allowedInCritical`, `isSkill` | prasyarat & statistik |
| `damage`, `knockback`, `launchUp`, `hitStun`, `hitPause`, `range` | resolusi hit (`range` = jarak & radius melee / radius peluru) |
| `projectileSpeed`, `projectileLife` | khusus projectile |
| `dashTicks`, `invulnTicks` | khusus lunge |
| `events[]` | `{tick, type, param}` offset dari awal move; `type` ∈ `trail`, `sfx`, `vfx`, `hitstop`, `expression`, `camera_shake`. Hanya untuk Unity View. |
