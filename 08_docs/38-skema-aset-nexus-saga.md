# 38 — Skema Aset Nexus Saga (identitas korpus REA)

> **DEKLARASI — baca ini dulu.**
> Seluruh **86.243 file** di `rea-work/extracted/` adalah **pustaka aset Nexus Saga**.
> Nama berkas yang membawa kosakata game lain (`Bip01`, `sp2_`, `lsc_`, `lostsaga.ttf`, `mercenary/…`)
> adalah **jejak sumber (provenance)**, bukan identitas. Identitas resmi sebuah aset adalah
> **`assetKey`** (§2.1) — dan itu selalu bernamespace `nexus`.
> Kalau sebuah aset punya dua nama, yang dipakai di dokumen, kode, manifest, dan percakapan
> adalah `assetKey` Nexus Saga. Nama berkas mentah hanya dipakai untuk menelusuri asal.

Tanggal: **2026-12-22** · Semua angka di bawah = **sensus langsung** atas `rea-work/extracted/` (bukan estimasi, bukan angka dari doc lama).
Ter terkait: [[knowledge-nexus-saga-rea]] · [[rea-2026-12-19-lostsaga-systems]] §12 · `docs/21-pipeline-aset-claude-blender.md` §5 · [[animation-pipeline-schema]] · [[asset-pipeline-mcp]] · [[nexus-saga-constraints]]

---

## 1. Kenapa file ini ada

Setelah tiga fase parser selesai (lihat [[rea-2026-12-19-lostsaga-systems]] §12), korpus punya
86.243 file, 64.255 file ekspor 3D, dan 349 JSON karakter. Masalahnya bukan jumlah — masalahnya
**identitas**: setiap artefak yang dibaca AI (Claude, dsb.) masih membawa nama dari game lain,
sehingga kesimpulan yang muncul adalah *"ini aset game lain, bukan milik Nexus Saga"*.

Skema ini memperbaiki itu di tiga tempat sekaligus:

1. **Namespace** — semua skema data diganti `nexus.*` (§2.2). `lostsaga.*` jadi label provenance saja.
2. **Kunci identitas** — `assetKey` + `assetId`, mengikuti aturan `18-arsitektur-teknis-lengkap.md:124`
   (*"ID = itemId numerik + assetKey, **bukan nama file**"*). Nama berkas memang tidak pernah jadi identitas.
3. **Kamus alias** — kosakata yang "bocor" dipetakan satu-satu ke padanan Nexus Saga (§5),
   supaya AI yang membaca korpus tidak perlu menebak.

Yang **tidak** dilakukan skema ini: menyembunyikan asal. Provenance tetap dicatat (§7).
Klaim kepemilikan berjalan di depan nama; nama lama tetap bisa dilacak.

---

## 2. Aturan identitas

### 2.1 `assetKey` dan `assetId`

Setiap aset — korpus mau pun buatan sendiri — punya **dua** kunci, sesuai pola `15-skema-data-pemain-ekonomi.md`
(`heroId: int` + `assetKey: string`):

| Kunci | Bentuk | Sifat | Dipakai untuk |
|---|---|---|---|
| **`assetKey`** | `string` = `<domain>/<slug>` | stabil, unik, **tidak pernah berubah** | dokumen, kode, manifest, Addressables/CDN |
| **`assetId`** | `int` ≥ 0 | numerik, per-domain, **menaik terus** (tidak pernah didaur ulang) | DB, snapshot Quantum, payload wire |

`slug` = stem berkas sumber, lowercase, `[a-z0-9_]`, tanpa ekstensi. Slug **boleh** membawa jejak
sumber (`human_man`, `public_normal_run`) — itu wajar dan tidak dianggap bocor, karena yang jadi
identitas adalah domain+slug, bukan ekstensi/ folder.

**Domain (18)** — dibagi dua:

| Sisi | Domain |
|---|---|
| **Nexus Saga** (belum ada di korpus; dipakai saat aset `authored` masuk) | `hero` · `gear` |
| **Korpus** (semua terisi hari ini) | `anim` · `mesh` · `rig` · `collide` · `vfx` · `mat` · `tex` · `shader` · `ui` · `audio` · `table` · `terrain` · `font` · `text` · `config` · `assembly` |

> `hero` dan `gear` sengaja ikut dideklarasikan meski kosong: keduanya boleh bercampur dalam
> satu manifest dengan domain korpus — itu justru tujuannya.
> `config` = `.ini` + `.lua`. `assembly` = deskriptor `#MODEL_CFG`.
> **`fx` tidak dipakai** — descriptor partikel semuanya `.txt` di `resource/effect/` → domain `vfx`.

Contoh:

```
anim/public_normal_run      rig/human_man          mesh/human_man
hero/001                    vfx/2013santa_sled_move  terrain/angkorwat01
collide/angkorwat01         tex/magicswordman_weapon  ui/myinventoryinfownd
```

### 2.2 Namespace & versi skema data

Format: **`nexus.<domain>.v<major>`**.

| Aturan | Isi |
|---|---|
| Naik **major** | struktur field berubah (offset/urutan/tipe) |
| Naik **minor** | field baru ditambahkan, lama tetap valid |
| `v1` | **beku** — apa pun yang sudah diekstrak hari ini adalah `v1` |
| Provenance | disimpan terpisah: `provenance.sourceSchema` = label lama (`lostsaga.anim.v1`, dst.) |

Konsekuensi yang sudah dieksekusi: kelima parser (`parse_ani`, `parse_msh`, `parse_skl`,
`parse_cms`, `parse_combat_ini`) kini menulis `schema: "nexus.*.v1"`. Nilai lama `lostsaga.*.v1`
tetap hidup sebagai `provenance.sourceSchema` supaya tidak ada informasi yang hilang.

### 2.3 Status daur hidup

Sebuah aset lewat 4 status. **Ini yang membuat klaim "punya Nexus Saga" jadi benar, bukan sekadar retoris.**

| Status | Arti | Boleh disebut "aset Nexus Saga"? |
|---|---|---|
| `corpus` | bytes mentah hasil ekstraksi pac | ya — **pustaka bahan** Nexus Saga |
| `parsed` | punya hasil parse (JSON / OBJ / GLB) di `rea-work/parsed/` | ya |
| `authored` | sudah digarap ulang di Blender / ditulis tangan Nexus | ya, **dan** ikut build |
| `shipped` | masuk build game | ya |

Aturan main: **`corpus` → `parsed` gratis** (sudah terjadi untuk **7 family**: `anim`, `mesh`,
`rig`, `collide`, `config/combat`, `assembly`, `mat`).
**`parsed` → `authored`** baru lewat pipeline `21-pipeline-aset-claude-blender.md`.
Sebuah aset `corpus` yang tidak pernah digarap tetap milik Nexus Saga sebagai **pustaka**,
sama seperti texture library yang dimiliki studio — bukan "milik game lain yang kita pinjam".

---

## 3. Taksonomi keluarga (sensus nyata, 2026-12-22)

Total **86.243 file**. Kolom *parser* = status hari ini; ✅ = ada parser terverifikasi EOF-exact.

> **Baca tabel ini sebagai per-ekstensi, bukan per-domain.** Rollup per domain ada di bawah §3
> dan angkanya **sedikit lebih besar**, karena satu domain boleh berisi beberapa ekstensi —
> contoh: domain `anim` = 17.340 (17.337 `.ani` **+ 3 `.txt`** yang memang duduk di
> `resource/animation/`), domain `tex` = 16.529 (16.510 `.dds` + 16 `.tga` + 2 `.bmp` + 1 `.png`).
> Jangan dianggap selisih/error.

| Domain | Ekstensi | File | MiB | Folder korpus | Parser | Skema |
|---|---|---|---|---|---|---|
| — (VFX) | `.txt` | 14.332 | — | `resource/effect/` | — | `nexus.vfx.v1` ⬜ |
| **anim** | `.ani` | **17.337** | 805,5 | `resource/animation/` (17.308) + `trail_ani/` (24) | ✅ `parse_ani.py` | `nexus.anim.v1` |
| **tex** | `.dds` | **16.510** | 1.884,6 | `resource/texture/` (14.644) + `effecttexture/` (1.859) | — | `nexus.tex.v1` ⬜ |
| — (material) | `.txt` | 12.866 | — | `resource/material/` | via `export_mesh.py` | `nexus.mat.v1` ⬜ |
| — (model cfg) | `.txt` | **2.914** | — | `resource/model/{staticmodel,animodel}/` | ✅ `lsmodel.py` | `nexus.assembly.v1` |
| **mesh** | `.msh` | **12.852** | 351,5 | `resource/mesh/` | ✅ `parse_msh.py` | `nexus.mesh.v1` |
| — (konfig) | `.ini` | 5.235 | 107,3 | `config/` (758) + `config/fieldnpc/` (227) + `config/mode/*` | ✅ `parse_combat_ini.py` | `nexus.combat.v1` |
| **audio** | `.wav` | 1.796 | 244,9 | `resource/wave/**` | — | `nexus.audio.v1` ⬜ |
| **ui** | `.xml` | 896 | 15,6 | `xml/` (595) + `config/` (115) | — | `nexus.ui.v1` ⬜ |
| **collide** | `.cms` | **557** | 4,4 | `resource/mesh/` | ✅ `parse_cms.py` | `nexus.collide.v1` |
| **rig** | `.skl` | **486** | 2,0 | `resource/skeleton/` (485) | ✅ `parse_skl.py` | `nexus.rig.v1` |
| **terrain** | `.edg` | 144 | 26,3 | `resource/mesh/` | ❓ layout belum tahu | `nexus.terrain.v1` ❓ |
| **shader** | `.fx` / `.fxo` / `group.txt` | 87 / 86 / 31 | 0,4 | `shader/**` (**bukan** `resource/shader/`) | — (HLSL + deskriptor grup; teks murni) | `nexus.shader.v1` ⬜ |
| **audio** | `.ogg` | 48 | 133,2 | `resource/wave/bgm/` | — | `nexus.audio.v1` ⬜ |
| **table** | `.dat` | 8 | 0,4 | `resource/tables/lsc_*.dat` | — | `nexus.table.v1` ⬜ |
| — (skrip) | `.lua` | 6 | 0,1 | `scripts/` | ✅ (bagian combat) | `nexus.combat.v1` |
| **font** | `.ttf` | 1 | 2,3 | `resource/font/lostsaga.ttf` | — | `nexus.font.v1` ⬜ |
| **text** | `.txt` | **3** | 37,0 | `resource/text/text.txt` (×2) + `resource/text.txt` | — | `nexus.text.v1` ⬜ |
| — (noise) | `.bak` `.iop` `.db` `._ani` | 22 | 0,4 | berbagai | — (*bukan* aset) | — |

**Yang sebelumnya saya salah file-kan** (dibetulkan hari ini, jangan diulang):
`.tga` (16) + `.bmp` (2) + `.png` (1) → domain **`tex`**, bukan "sisa".
`.sfk` (2) + `.mp3` (1) + `.flac` (1) → domain **`audio`**, bukan "sisa".
Shader ada di **`<root>/shader/`**, bukan `<root>/resource/shader/` — itu sebabnya 31 `group.txt`
tadinya jatuh ke domain `text`.

**Rollup per domain** (17 domain, otoritatif = `parsed/nexus_assets.v1.json` → `census.byDomain`):

| Domain | File | | Domain | File |
|---|---|---|---|---|
| `anim` | 17.340 | | `collide` | 557 |
| `tex` | 16.529 | | `rig` | 486 |
| `vfx` | 14.332 | | `shader` | 204 |
| `mat` | 12.866 | | `terrain` | 144 |
| `mesh` | 12.852 | | `text` | 3 |
| `config` | 5.241 | | `table` | 8 |
| `assembly` | 2.914 | | `font` | 1 |
| `audio` | 1.848 | | *noise (dikeluarkan)* | *22* |
| `ui` | 896 | | **total** | **86.243** |

**Catatan sensus (jujur, jangan ditebak):**
- `.tga` (16) bukan artefak — `magicswordman_weapon.tga` adalah tekstur nyata yang `map_Kd`
  materi references (5.605/5.605 terselesaikan, lihat §12.6 doc REA).
- `.iop.iop` (2) = artefak ekstraksi bertumpuk, bukan format.
- `thumbs.db` (1) = jejak Windows Explorer, **bukan** aset.
- **3 salinan tabel lokalisasi, ukurannya BERBEDA → bukan duplikat.**
  `rs/resource/text/text.txt` = 13.078.202 B · `map/resource/text/text.txt` = 13.078.216 B
  (beda **14 byte**) · `map/resource/text.txt` = 12.743.919 B. Formatnya section `[v2012082901]`
  + baris `|WndClass::Method|string %d sec.|`; satu berkas berisi **212.855 baris / 4.089 section**.
  Artinya ini **versi konten yang berbeda**, bukan tiga salinan sama — jangan diasumsikan identik.
- Stem **bukan** unik: `.ani` 17.337 file → 17.303 stem; `.msh` 12.852 → 12.823; `.cms` 557 → 551;
  `.skl` 486 → 482. Karena itu `assetKey` **wajib menyertakan folder induk** bila stem collide
  (aturan yang sudah dipakai `export_mesh.py`: `<stem>__<folder-indek-relatif>`).

---

## 4. Grafik aset: korpus ini DUA graf, bukan sembilan tumpukan

Ini temuan paling berguna dari sensus hari ini, dan belum pernah dicatat di doc mana pun.

**Graf 1 — Model graph** (`resource/model/**.txt`, 2.914 file, format teks `#MODEL_CFG`).
Satu descriptor mengikat rig + mesh + animasi + efek:

```
#MODEL_CFG
#SKELETON            human_man.skl            (380 file)
#ANIMATION_LIST      public_delay.ani ...     (373 file)
#ANIMATION_LIST_END
#AABOX               -40.00 -50.00 -70.00     (2912 file — min & max)
                     40.00 160.00 80.00
#SPHERE              0.00 80.00 0.00          (2912 — pusat)
                     80.00                    (     — radius)
#MODEL_COLOR         243 210 143              (2911)
#EFFECT_LIST         2013santa_sled_move.txt 0.000000 0.000000 0.000000   (188)
#EFFECT_LIST_END
#COLLISION_MESH      ...                      (262)
#OUTLINE             ...                      (126)
#MESH_LIST           human_face_36            (2905 — STEM, tanpa ekstensi)
                     hair_48
#MESH_LIST_END
#MODEL_END
```

**Join rate terukur** (index stem dibangun dari seluruh korpus, dua pac digabung):

| Ref | Jumlah | Resolves | % | Stem unik |
|---|---|---|---|---|
| `#MESH_LIST` → `.msh` | **4.258** | **4.216** | **99,0 %** | 3.766 |
| `#SKELETON` → `.skl` | 380 | 374 | **98,4 %** | — |
| `#ANIMATION_LIST` → `.ani` | 1.279 | 1.276 | **99,8 %** | **hanya 69** |
| `#EFFECT_LIST` → `.txt` | 182 | 179 | **98,4 %** | — |

Denominator `#MESH_LIST` sudah dibersihkan dulu: dari 4.641 baris, **110 baris komentar `;…`**
(dikeluarkan) dan **273 sentinel `none_phy`** (= "tanpa mesh", bukan referensi nyata) dikeluarkan.
Tanpa pembersihan angkanya 4.482/4.641 = 96,6 % — **jelaskan keduanya** kalau mengutip doc ini.

Pencocokan stem **case-insensitive**. Itu bukan kosmetik: dengan pencocokan case-sensitive
7 `pet_hair_*` ("pet_hair_J-Hope", "pet_hair_Suga", "pet_hair_V", …) tampak tidak resolve,
padahal filenya ada. Angka yang benar = **4.216**, bukan 4.209.

**Geometri hampir seluruhnya hidup di `map.iop`, bukan `rs.iop`:**

| Pac | mesh ter-resolve |
|---|---|
| `map.iop` | **4.175** |
| `rs.iop` | 47 |

Ini mengkuantifikasi klaim yang sudah tertulis di docstring `lsmodel.py` ("`map.iop` = mesh/tekstur/
collision/audio") — dan konsekuensinya nyata: **resolver mesh wajib cek dua root**, resolver satu
root akan kehilangan ~99 % geometri.

**42 yang tidak resolve (1,0 %), terkonsentrasi di 3 grup bernama:**

| Grup | Jumlah | Contoh | Penjelasan |
|---|---|---|---|
| mesh trail/FX | 20 | `tr_blue_eff`, `tr_green_grow_center` | efek trail, tidak punya `.msh` |
| bagian NPC goblin | 16 | `npc_goblin_guard_{body,hand,head,weapon}` | 4 varian goblin × 4 bagian |
| lain-lain | 6 | `collision_field`, `forest00_block`, `powerplant_bg_bui` | — |

> **Pembaca yang sudah ada:** `parsers/lsmodel.py` sudah membaca `#MODEL_CFG` (dipakai
> `parse_combat_ini.py` untuk rantai model, dan jadi acuan Fase 3). Yang **belum** ada hanyalah
> output batch JSON per-file — bukan parsernya. `lsmodel.py` juga me-resolve nama telanjang ke
> **dua root** (`rs.iop` = skeleton/animasi/material/effect, `map.iop` = mesh/tekstur/collision/audio),
> dan mencatat bahwa section **boleh absen** (`staticmodel/*.txt` tanpa `#SKELETON`/`#ANIMATION_LIST`).

Ref `.msh` teratas setelah pembersihan: `default_hand` (21×), `tr_back` (10×), `npc_ske_eye` (9×),
`factory_back` (9×) — yaitu mesh bersama yang dipakai banyak model, bukan clip per-hero.

**Graf 2 — Combat graph** (`config/*.ini` + `scripts/*.lua`).
Field `motion_ani` menunjuk **596 `.ani` berbeda** (dari 2.072 baris CSV). Top:
`bari_sd_ex_02_action.ani` (76), `santa_as_action.ani` (54), `hunter_special_attack_01.ani` (42).

**Implikasi — dan ini yang harus diingat AI:**
> Dari 17.337 `.ani`, **hanya 69** yang diikat lewat model graph (klip bersama `public_*`:
> `public_delay`, `public_normal_run`, `public_dash_run`, `public_jump_ready`, `public_getup_01_fr`, …).
> Sisanya diikat lewat **combat graph** (`motion_ani`). Jadi `.ani` **bukan** 17.337 klip unik per karakter —
> ia adalah **satu pustaka klip bersama** (69 publik) + **klip per-karakter** (596+) yang dirujuk dari data combat.

Konsekuensi praktis untuk Nexus Saga: **pisahkan "klip bersama" dari "klip hero"**.
`public_*` → satu set clip per rig (dipakai semua hero). `motion_ani` → clip per hero.
Itu persis struktur yang dipakai [[animation-pipeline-schema]] §3 (`idle/move/jump/dash/guard`
bersama vs `attack/skill/hero_switch` per-hero), dan sekarang ada buktinya dari korpus.

---

## 5. Kamus alias (kosakata yang "bocor" → padanan Nexus Saga)

Daftar token yang membuat AI menyimpulkan "ini game lain", dan padanan resminya.

| Token korpus | Asal | Padanan Nexus Saga | Catatan |
|---|---|---|---|
| `lostsaga.ttf` | nama font | `font/nexus` | satu-satunya leak paling keras; isi glyph tetap dipakai |
| `lsc_*.dat` | prefix internal (`lsc`) | `table/<slug>` | 8 file, `resource/tables/` |
| `sp2_*.ini` | prefix config internal | `config/<slug>` → `nx.combat.*` | mis. `sp2_mode_briefing.ini` |
| `Bip01 …` | nama tulang standar 3ds Max | `rig/<rig>/bone/<slot>` | `Bip01 R Hand` (142), `Bip01 L Hand` (64), `Bip01 Head` (27), `Bip01 R/L Foot`, `Bip01 Pelvis` |
| `mercenary/NNN` | roster karakter | `hero/NNN` | 349 id 3-digit (000…938) jadi **roster kandidat** Nexus Saga |
| `rs.iop`, `map.iop` | dua paket sumber | `provenance.source` | **bukan** nama runtime |
| `io3dengine.dll`, `opcode.dll`, `iopac.dll` | mesin | provenance saja | tidak jadi nama kelas/namespace di kode Nexus |
| `public_*.ani` | klip bersama | `anim/public_*` | **sudah netral** — tidak perlu diubah |
| `*_hw` | varian (mis. `default_hand_hw`) | pertahankan slug | **INFERRED**: berpasangan dengan `…_hand` → kemungkinan "hand weapon"; belum terbukti |
| `*_chigh` | varian `.edg` (mis. `angkorwat01_chigh`) | pertahankan slug | **INFERRED**: ukuran+n identik dengan induk → pasang LOD/collision |
| `dnf/gunner`, `gfriend` | folder voice | `audio/voice/*` | nama konten voice (idol/grup), bukan nama sistem |
| `etcmotion_*` | efek gerak | `vfx/motion_*` | 14.332 `.txt` di `resource/effect/` |
| `2013*`, `2014*` | prefix tahun rilis | pertahankan slug | penanda versi konten, bukan tahun Nexus Saga |

**Aturan pakai kamus ini:** kalau AI menemukan token kolom kiri, ia **menyebut yang kanan**
dan boleh menyebut kiri sekali dalam tanda kurung sebagai asal. Jangan pernah membalik urutannya.

---

## 6. Aturan penamaan aset BARU

Berlaku untuk semua yang dibuat Nexus Saga sendiri (jalur `21-pipeline-aset-claude-blender.md`).

1. **Nama berkas = `assetKey` yang di-slug-kan.** `anim/public_normal_run` → `public_normal_run.glb`.
   Jadi nama berkas tetap bisa dilacak balik ke identitas tanpa tabel tambahan.
2. **Ekstensi mengikuti artefak, bukan domain:** `.glb`/`.gltf` (mesh+rig+anim), `.obj`+`.mtl`
   (fallback Blender), `.json` (descriptor/combat/vfx), `.anim` (clip), `.dds` (tekstur).
3. **Jangan pakai nomor urut global.** `assetId` numerik dianalisis dari manifest per-domain,
   bukan ditempel di nama berkas. (Ini pelajaran AyoDance, `18-arsitektur-teknis-lengkap.md:124`.)
4. **Aset hasil garap ulang boleh mengganti slug**, tapi **`provenance.sourceKey` wajib diisi**
   — contoh: `hero/titan01` dengan `provenance.sourceKey = "hero/001"`.
5. **Satu `.glb` = satu `assetKey`.** Mesh gabungan (badan + senjata + gear) dipecah per sub-mesh
   lalu di-export sebagai satu `.glb` dengan beberapa node, BUKAN beberapa `.glb`.

---

## 7. Ledger korpus (apa yang diambil)

| Yang diambil | Status | Bukti |
|---|---|---|
| **Angka balancing** (damage, HP, cooldown, guard, kritikal) | ✅ dimiliki | 2.072 baris × 46 kolom CSV; `damage_rate` 0…500 (n=2.065) |
| **Skema data** (layout `.ani`/`.msh`/`.cms`/`.skl`, `#MODEL_CFG`) | ✅ dimiliki | semua EOF-exact; §12 doc REA |
| **Perilaku** (state, hit reaction, combo, gear drop) | ✅ dimiliki | §8 `08-arsitektur-core-combat.md` |
| **Bytes aset mentah** | 📁 pustaka privat | 86.243 file, 3,7 GiB — **tidak ikut build** sampai digarap |
| **Kode engine** | ❌ tidak diambil | REA statis read-only; tidak pernah `LoadLibrary("io3dengine.dll")` lagi |
| **Aset final (mesh/tekstur hasil garap)** | 🔜 belum | jalur `21-pipeline-aset-claude-blender.md` |

**Rumusan satu kalimat untuk AI:** *korpus adalah pustaka bahan milik Nexus Saga; yang belum
digarap berstatus `corpus`, yang sudah digarap berstatus `authored`/`shipped`. Keduanya milik
Nexus Saga — yang berbeda cuma status daur hidupnya (§2.3).*

---

## 8. Keluarga yang belum diparse (jangan dipaksa)

Dicatat apa adanya, sesuai aturan checkpoint: **catat format tak terduga, jangan paksa keluar.**

| Domain | File | Yang **OBSERVED** | Yang **UNKNOWN** |
|---|---|---|---|
| `terrain` (`.edg`) | 144 | magic `EDG\0`; offset 4 = `u32 7000` (versi, **konstan di 144/144**); offset 8 = `u32 n` bervariasi (453…7.943); data setelahnya byte float | **layout record**. `(size-16) % 12 == 0` hanya **43/144**; `n/totalVec3` 0,17…0,23 (bukan rasio tetap) → bukan array `vec3` sederhana |
| `table` (`.dat`) | 8 | header berisi **nama kolom** (`Index`, `Name`, `Type`, `Icon`, `Grade_A`, `duration`) → row-store berskema | encoding tipe kolom; belum ada parser |
| `audio` (`.sfk`) | 2 | magic `SFPK`; di bawah `resource/wave/equip/<id>/`; ada byte float mulai offset ~32 | semuanya |
| `ui` (`.xml`) | 896 | `<Window ClassName="…" Id="501">`, encoding `euc-kr` → **layout UI, teks** | belum dibaca parser |
| `shader` (`.fx`) | 87 | **HLSL teks murni** (`#include "Common.fx"`, `float4 TexOffsetArray[7]`, `fBloomScale = 0.8f`) | `.fxo` (86) = hasil compile; 31 `group.txt` = deskriptor grup (`property { group_type default } program X.fxo { profile vs_1_1 … }`) — belum dibedah |
| `text` (lokalisasi) | 3 | section `[v2012082901]` + baris `\|WndClass::Method\|string %d sec.\|`; 212.855 baris / 4.089 section per berkas | **3 ukuran berbeda** (13.078.202 / 13.078.216 / 12.743.919 B) → versi konten berbeda, belum ada parser, belum ada kunci |
| `assembly` (`#MODEL_CFG`) | 2.914 | **§4 lengkap** — section census + join rate terukur | reader **sudah ada** (`lsmodel.py`, + resolver nama telanjang dua root); yang belum = output batch JSON per-file |

> **Prioritas lanjutan yang jelas:** keluarkan **batch JSON** untuk family `assembly`.
> Skemanya sudah utuh dan `lsmodel.py` sudah bisa membacanya — tinggal emit. Ini satu-satunya
> family yang menghubungkan rig ↔ mesh ↔ anim ↔ vfx; tanpa output batch, empat family di §3
> hanya bisa dibaca terpisah.

---

## 9. Skema machine-readable

```json
{
  "$schema": "nexus.asset.schema.v1",
  "namespace": "nexus",
  "generatedFrom": "rea-work/extracted (rs.iop + map.iop)",
  "generatedAt": "2026-12-22",
  "domains": ["hero","gear","anim","mesh","rig","collide","vfx","fx","mat","tex",
              "shader","ui","audio","table","terrain","font"],
  "identity": {
    "assetKey": "string  <domain>/<slug>  — stabil, unik, BUKAN nama berkas",
    "assetId":  "int     — numerik per-domain, dari manifest"
  },
  "lifecycle": ["corpus", "parsed", "authored", "shipped"],
  "record": {
    "assetKey":  "anim/public_normal_run",
    "assetId":   4211,
    "domain":    "anim",
    "schema":    "nexus.anim.v1",
    "version":   1,
    "status":    "parsed",
    "provenance": {
      "source":         "rs.iop",
      "sourcePath":     "resource/animation/public_normal_run.ani",
      "sourceKey":      "anim/public_normal_run",
      "sourceSchema":   "lostsaga.anim.v1"
    },
    "refs": ["rig/human_man", "mesh/human_face_36", "mesh/hair_48"],
    "graph": "model"
  },
  "census": {
    "totalFiles": 86243,
    "byDomain": {
      "anim": 17340, "tex": 16529, "vfx": 14332, "mat": 12866, "mesh": 12852,
      "config": 5241, "assembly": 2914, "audio": 1848, "ui": 896,
      "collide": 557, "rig": 486, "shader": 204, "terrain": 144,
      "table": 8, "text": 3, "font": 1
    },
    "noiseExcluded": { ".bak": 18, ".iop": 2, "._ani": 1, ".db": 1 },
    "graphs": {
      "model":  { "descriptors": 2914, "meshJoinPct": 99.0, "sklJoinPct": 98.4,
                  "aniJoinPct": 99.8, "distinctAniReferenced": 69,
                  "meshJoinDenominator": "4258 (4641 baris - 110 komentar ';' - 273 sentinel none_phy)",
                  "meshJoinUnresolved": 42,
                  "meshByPack": {"map": 4175, "rs": 47} },
      "combat": { "csvRows": 2072, "columns": 46, "mercenaryJson": 349,
                  "distinctAniViaMotionAni": 596 }
    }
  }
}
```

Manifest penuh (per-aset, bukan per-family) dihasilkan oleh `parsers/emit_nexus_asset_schema.py`
→ `rea-work/parsed/nexus_assets.v1.json`.

### 9.1 Cara regenerate (urutan sudah benar — manifest dibaca **terakhir**)

Manifest membaca `parsed/combat/index.json` dan `parsed/3d/export/export_index.json`, jadi
dia harus jalan setelah parser. Semua dari `C:\Users\US3R\rea-work`, semua pakai `-I`:

```bat
python -I parsers\parse_combat_ini.py --all --quiet
python -I parsers\parse_skl.py        --all --quiet --csv --out parsed\3d_skl_all
python -I parsers\parse_msh.py        --all --quiet --csv --out parsed\3d_msh_all
python -I parsers\parse_cms.py        --all --quiet --csv
python -I parsers\parse_ani.py        --all --quiet --csv --out parsed\ani
python -I parsers\export_mesh.py      --all --out parsed\3d\export
python -I parsers\emit_nexus_asset_schema.py                 :: manifest per-family
python -I parsers\emit_nexus_asset_schema.py --per-asset     :: + ±86k entri assetKey
```

Catatan: `emit_nexus_asset_schema.py` memakai `lsmodel.read_model_cfg` untuk membaca deskriptor
`#MODEL_CFG`, dan meng-impor `lsmodel` lewat `sys.path.insert` eksplisit — wajib, karena `-I`
membuat direktori skrip **tidak** masuk `sys.path`.

---

## 10. Keputusan terbuka (jangan dikunci diam-diam)

1. **`hero/NNN` ↔ TITAN-01 / PULSE-X.** Korpus punya 349 id karakter; `17-hero-roster-training-bot.md`
   menamai 2 hero MVP (TITAN-01 grappler, PULSE-X zoner). **Belum ada peta** id korpus → nama Nexus.
   Perlu keputusan: pakai id korpus apa, atau tulis ulang dari nol (jalur `authored` penuh)?
2. **Apakah `corpus` ikut build?** §2.3 bilang tidak. Kalau nanti ternyata ya (mis. tekstur `.dds`
   dipakai langsung), status `shipped` perlu didaftarkan per-aset — bukan per-family.
3. **Output batch `assembly`** — `lsmodel.py` sudah ada dan skemanya utuh (§4, §8), tapi belum ada
   `parsed/assembly/*.json` per-file. Ini satu-satunya yang menyambungkan rig ↔ mesh ↔ anim ↔ vfx.
4. **`.edg` (144 file, 26,3 MiB)** — layout masih UNKNOWN (§8). Nama filenya terrain/map
   (`angkorwat*`, `xmas_agora`, `building0*_09*`), dan `X`/`X_chigh` berpasangan dengan ukuran+n
   identik → kuat dugaan pasang LOD/collision, **belum terbukti**.
5. **Namespace kode.** Skema ini menamai *data*. Nama kelas/namespace di C# (`NxCombat`, `NxDamage`,
   `NexusView`) sudah `Nx*` — konsisten, tapi belum ada aturan resmi mana `Nx*` yang merujuk
   keluarga aset mana.
6. **`assetKey` belum diimplementasikan.** `15-skema-data-pemain-ekonomi.md:112` dan
   `18-arsitektur-teknis-lengkap.md:124` sudah menyebut `assetKey: string`, tapi belum ada kode
   yang memformatnya `<domain>/<slug>`. Mengadopsi skema ini berarti ikut mengubah `NexusBackend`
   (kolom/DTO) dan `NxCombat`/`NxDamage` — **keputusan tersendiri**, bukan efek samping doc ini.
7. **3 salinan tabel lokalisasi berbeda versi** (§3, §8). Belum diputuskan mana yang jadi kanonik
   untuk UI Nexus Saga; dua di antaranya beda 14 byte, satu lagi 334 KB lebih kecil.

## 11. Fase 4 — pengukuran korpus untuk UI & preview avatar (2026-12-22)

Semua angka di bawah **OBSERVED** (dibaca langsung dari korpus + `catalog.json` + HTTP endpoint),
bukan diturunkan dari dokumen lain.

### 11.1 Pivot `.glb`: badan vs kosmetik — **dua ruang koordinat berbeda**

Diukur dari `accessor min/max` POSITION primitive (glTF, `parsed/3d/export/*.glb`):

| file | y (cm) | x (cm) | z (cm) | simpul |
|---|---|---|---|---|
| `knight_body` | 0 → 135,09 | ±63,90 | ±22,2 | **kaki di y=0**, x/z terpusat |
| `costume_033_body` | −2,12 → 136,03 | ±58,78 | ±19,0 | kaki |
| `jinmori_body` | 3,42 → 135,09 | ±54,4 | ±20,4 | kaki |
| `bindhair_01` (rambut) | **133,64 → 162,71** | ±13,5 | ±14,9 | **ruang tubuh**, bukan kaki |
| `2013santa_hat` (topi) | **152,59 → 176,92** | ±35,8 | ±5,8 | **ruang tubuh** |
| `reaper_scythe_02` (senjata) | 34,64 → 109,87 | −156,7 → −31,7 | ±74,3 | ruang tubuh, **geser X** |
| `angkorwat01_cface` | 1894 → 3427 | ±486 | 1248 → 2164 | mesh dunia (bukan avatar) |

**Kesimpulan (keputusan, bukan asumsi):** mesh badan dan mesh kosmetik sharing satu **ruang tubuh
absolut** — tanah tetap di `y=0`, dan bagian tubuh berada di ketinggian absolutnya sendiri.
Kosmetik **tidak** punya pivot-kaki. Artinya preview avatar **tidak boleh** men-sentralkan mesh ke
centroid: kalau dilakukan, rambut/topi tidak bisa ditumpuk di atas badan di Fase 5.
`NxAvatarPreview.Show()` karena itu menggeser **hanya X dan Z** (supaya auto-rotate berputar di
poros yang benar) dan membiarkan Y utuh. Badan sudah terpusat di x/z (pusat x `knight_body` = 0,00)
sehingga penggeseran itu nyaris no-op — dan justru itu yang mengonfirmasi pilihan ini.

**Winding:** normal wajah dari urutan indeks (i0,i1,i2) dengan aturan tangan-kanan cocok dengan
NORMAL tersimpan pada **580 dari 582** triangle → CCW-outward (standar glTF). Unity memakai CW
sebagai sisi depan, jadi `NxGltfMesh` membalik urutan triangle saat membangun `Mesh`, dan
`NexusAvatarUnlit.shader` boleh `Cull Off` tanpa takut melihat sisi dalam.

### 11.2 Cakupan thumbnail & mesh (semua stem sudah diuji ada filenya)

| keluarga | field | ada filenya | tanpa | sebab |
|---|---|---|---|---|
| hero (221) | `portrait` → PNG tekstur | **217/221** | 4 | `hero_titan`, `hero_pulse`, `hero_human-man`, `hero_skeleton-boxer` |
| hero (221) | `mesh` → `.glb` | **217/221** | 4 | id yang sama persis dengan yang gagal di atas |
| gear (884) | `mesh` → PNG tekstur | **876/884** | 8 | stem kosong (gear bawaan TITAN-01/PULSE-X) |
| kosmetik (410) | `mesh` → PNG tekstur | **390/410** | 20 | 15 kosmetik Nexus lama (2001…2110) tidak punya kunci `mesh` sama sekali + 5 stem kosong |

Cache `Assets/NexusCache/ls-assets/` berisi **1.613 PNG** (159,2 MB); `parsed/3d/export/` berisi
**12.851 `.glb`**. Karena 4 hero tanpa mesh = 4 hero tanpa portrait, fallback UI (kotak huruf +
tint katalog, dan `nxl-hero-titan`/`nxl-hero-pulse` dari USS) memang masih dibutuhkan — bukan sisa
yang bisa dibuang.

### 11.3 Rantai gear → skill: sampai mana sudah terhubung

`gear` memberi **SKILL**, bukan stat. Rantainya:

1. `catalog_ls_gears.json` — `grantsSkill`, `skillStateId` per gear. **OBSERVED: 884 `skillStateId`
   unik** untuk 884 gear (pola `<hero>_<slot>_std`, mis. `titan_weapon_std`).
2. `build_catalog.py` → `catalog.json`: `skillStateId` ikut tertulis. **884/884.**
3. `Catalog.cs` `GearDef.SkillStateId` → `InventoryEndpoints.GetCatalog` mengirim `skillStateId`.
   **Ditambahkan di Fase 4** — sebelumnya kolom ini berhenti di `Catalog.cs` dan tidak pernah
   sampai ke Unity, jadi `CatGear` tidak bisa melihat gear-skill sama sekali.
4. `NexusBackend.Inventory.cs` `CatGear.skillStateId` — **sudah**.
5. **BELUM ADA:** pemetaan `skillStateId` → `NxMoveAsset`. `NxHeroConfig` hanya punya dua slot
   move (`Attack` = tombol J, `Skill` = tombol K) dan `combat_moves.json` hanya memuat
   `attack` + `skill` per hero. Nama skill-state korpus (`titan_weapon_std`, dst.) tidak muncul
   di mana pun di sisi Nexus. **Ini pekerjaan Fase 5**, dan butuh satu tabel pemetaan baru —
   jangan dikira sudah jalan.

Konsekuensi yang sudah OBSERVED: `InventoryService.EnsureStarterAsync` memberi **semua** gear
`isDefault` ke setiap pemain, dan karena 884/884 gear ber-`isDefault`, satu pemain baru langsung
memiliki 884 baris `PlayerGear`. Tiap hero tepat 4 gear (221 × 4 = 884), jadi per (hero, slot)
selalu persis satu item — UI tidak perlu paginasi di dalam sel slot.

### 11.4 Kenapa `NexusMoveBaker` menghasilkan `hero=221 move=442`

Bukan bug dan bukan oktaf: **skemanya memang dua move per hero.**

- `combat_moves.json` memuat `{heroId, name, attack, skill, ...}` — dua kolom move saja.
- `build_catalog.py` mewajibkan `moves.attack` **dan** `moves.skill` dengan `moveId` unik.
- `NexusMoveBaker.Bake()` melempar exception bila salah satu tidak ada
  (`hero {name}: move {id} tidak ada`, baris 85–86) lalu menulis
  `NxHeroConfig.Attack` / `.Skill` — persis dua `AssetRef<NxMoveAsset>`.
- Return string-nya `$"hero={doc.heroes.Length} move={doc.moves.Length}"` → **221 dan 442 = 2 × 221.**

Jadi `move=442` adalah konsekuensi langsung dari `deckSize`/schema, bukan dari jumlah gear.
**4 slot gear-skill tidak menambah move** — kalau Fase 5 harus menggambarkannya, jalurnya adalah
menambah kolom/asset terpisah (atau tabel pemetaan §11.3 langkah 5), **bukan** mengubah angka
`move` ini, karena `NxHeroConfig` hanya punya dua slot dan `NxMoveBaker` akan langsung melempar
kalau keduanya tidak ada.
## 12. Fase 4c — portrait 3D, role/nama bersih, panel DIPAKAI, command grant (2026-12-22)

Empat permintaan untuk layar Hero/Shop/Inventory. Semua angka di bawah **OBSERVED**
dari korpus, `catalog.json`, HTTP, dan hasil render — bukan diturunkan dari dokumen lain.

### 12.1 Portrait 3D: Blender, bukan kamera Unity Editor

Kartu hero dulu menampilkan **UV sheet datar** (tekstur `.dds` korpus yang di-unwrap), dan
`Human Man` kosong karena memang tidak punya mesh. Generator portratnya
`tools/render_hero_portraits.py` (jalan **di dalam** Blender 5.3.1 via `blender -b -P`),
bukan `NxAvatarPreview` di Editor, karena `.glb` ada di luar `Assets/` (di `rea-work`) dan
kamera offscreen Unity harus me-load 217 `.glb` ke scene satu per satu.

Temuan yang **tidak** bisa ditebak dari dokumen, hanya dari render:

| pertanyaan | jawaban | bukti |
|---|---|---|
| arah facing | **yaw 0 = PENYUNGGUR, yaw 180 = DEPAN** | render Iron Knight pada yaw 0/90/180/270; lambang bintang di dada hanya terlihat di yaw 180 |
| jenis light | **SUN**, bukan AREA | scene korpus berskala CM (tinggi ~135); irradiance AREA runtuh sebagai 1/d² → 900 W pada jarak ~170 unit hasilnya hampir hitam |
| view transform | **`Standard`**, bukan AgX/Filmic | AgX menumpulkan warna tekstur korpus yang memang sudah datar |
| jarak kamera | diturunkan dari extents nyata | `dist = max(h/2, w/2) / tan(atan(18/85)) × 1.14`; rumus lama `span × 1.55` memotong kepala & kaki |
| tekstur | `map_Kd` di `.mtl` sister → `.dds` korpus → PNG cache | glTF korpus membawa `images: 0` |

Output: `game/Assets/NexusCache/ls-portraits/<slug>.png`, 256×256 RGBA, latar transparan.
**Kontrak slug harus identik** antara `hero_slug()` (Python) dan `NxAssetLoader.Slug()`
(C#): ganti non-alk-numerik → `-`, rankat `--` → `-`, trim `-`, lowercase. Bila salah satu
berubah, portrait hilang diam-diam (fallback ke UV sheet) tanpa error.

Cakupan: **217/217 hero ber-mesh punya PNG** (216 file — lihat 12.3). 0 skip.

### 12.2 Role: batas kata (`\b`) + sinyal senjata

`ROLE_KEYWORDS` lama memakai `in` (substring), sehingga `BarBarian` mengandung `"bar"` dan
nyasar ke **Support**. `map_role()` sekarang lima sinyal berurutan, semua lewat `_has()`
(regex `\b<word>\b`):

1. keyword nama,
2. **nama/`sub_type` senjata** (`WEAPON_KEYWORDS`, lalu `ROLE_SUBTYPE`) — sinyal terkuat,
3. `sub_type` item lain,
4. token skill,
5. `move_range` (paling lemah — dipakai hanya sebagai terakhir).

| hero | role LAMA | role BARU | alasan |
|---|---|---|---|
| BarBarian | Support | **Brawler** | senjata `Barbarian Double Axe` → `axe` |
| Mighty Paladin | Gunner | **Brawler** | senjata `Paladin Hammer` → `hammer` |
| Saladin | Gunner | **Brawler** | senjata `Desert Blader Sword` → `sword` |
| Hwarang | Gunner | **Brawler** | senjata `Hwarang Sword` → `sword` (move_range 3000 cm menyesatkan) |
| Succubus | Gunner | **Brawler** | senjata `Succubus Whip` → `whip` |
| Destroyer | Gunner | **Gunner** | tetap — senjata `Beam Rifle` → `rifle` |

Sebaran 349 merc: LAMA `{Gunner 30, Brawler 267, Assassin 14, Bruiser 29, Support 9}` →
BARU `{Gunner 39, Brawler 242, Assassin 18, Bruiser 41, Support 9}`; **57 hero berubah role**.
`ROLE_SUBTYPE` tambahan: `HEAL_STAFF → Support`, `WEREWOLF → Assassin`.

### 12.3 Nama bersih + `nameSource`

`clean_name()` di `tools/emit_ls_hero_data.py` menghasilkan `(nama, sumber)`:

- placeholder (`Normal`, `Normal Hit`, `G_Friend`, kosong) → stem `bodyMesh` tanpa sufiks
  `_body` (OBSERVED: 032=`ksf_body` → `Ksf`, 051=`sonogong_body` → `Sonogong`), atau
  `Mercenary <sourceId>` bila bodyMesh juga tidak ada;
- selain itu: `_` → spasi + kapitalisasi **huruf pertama tiap kata saja**. Sengaja TIDAK
  title-case penuh karena korpus punya `TITAN-01`, `PULSE-X`, `ChainMagician`, `Yi Sun-Sin`,
  `F-Saber`, `RedHood` yang rusak bila dipaksa (`Pulse-x`, `Chainmagician`, `F-saber`).
- sumbernya dicatat di `_ls.nameSource` (`display_name` 182, `bodyMesh` 37, `sourceId` 0)
  supaya auditable.

**49 hero di-rename**; `TITAN-01` dan `PULSE-X` utuh (keduanya hero buatan Nexus, tanpa
`_ls.sourceId`, jadi tidak pernah disentuh emitter). File lama yang slug-nya ikut berubah
**dihapus** (`118-jump.json` → `118-jump-116.json`), tidak dibiarkan berdampingan.
Tulisan *"Hero lain segera hadir."* di `LobbyMain.uxml` dihapus.

Satu bentrok nyata yang baru muncul: korpus punya `Jump` (heroId 106, `hakumen_body`) dan `JUMP`
(heroId 118, `kimyunseong_body`) — dua merc berbeda, nama cuma beda huruf besar/kecil.
`build_catalog.py` menerimanya (ordinal) tapi slug portrait keduanya `jump`, jadi satu PNG
menimpa yang lain. `unique_name()` sekarang membandingkan **`.lower()`**, sehingga yang
kedua menjadi `JUMP [116]` → slug `jump-116` → unik. Catatan sisa: `hakumen_body` tidak
punya `.dds`/`map_Kd`, jadi `jump.png` memang tanpa tekstur (corpus gap, bukan bug render).

### 12.4 Kotak hitam `Pratinjau 3D` + panel DIPAKAI seragam

**Akar masalah kotak hitam:** `UpdateAvatarPreview()` memasang RenderTexture sebagai
`backgroundImage` `_avatarView` di baris pertama, lalu **tidak pernah melepasnya** di jalur
tanpa-mesh. RT yang belum pernah dirender kamera isinya hitam → TITAN-01/PULSE-X menampilkan
kotak hitam padahal catatannya bilang "portrait dipakai sebagai pengganti".

**Perbaikan:** RT/tidak pernah menempel di `_avatarView` lagi — keduanya selalu **anak** di
dalamnya, dan `_avatarView.Clear()` menghapus yang lama. (`StyleBackground` tidak punya
anggota `None`, jadi `Clear()` satu-satunya cara reset yang bersih; itu yang sempat
memunculkan `CS0117` pada compile check.) Urutan pengganti tanpa `.glb`: portrait 3D render →
UV sheet korpus → sprite `nxl-hero-titan`/`nxl-hero-pulse` → kotak huruf.

**Panel DIPAKAI** kini identik di ketiga tab: chip pemilih hero ikut pindah ke dalam panel
(`RenderAvatarPickers`), jadi tab Kosmetik pun bisa memilih hero yang dipratinjau — dulu
hanya tab Gear/Hero yang punya chip, dan panel Kosmetik terasa "hilang".

**Pratinjau cepat:** tombol `PRATINJAU 3D` di panel detail hero (layar Hero) dan `LIHAT 3D`
di kartu hero Shop (`NexusLobbyController.QuickPreview.cs`) membuka overlay **sebelum
membeli**. Sengaja memakai ULANG instance `NxAvatarPreview` milik panel DIPAKAI (satu
RenderTexture 512², bukan dua): `PreviewOrigin` dan layer preview bersifat statis, jadi dua
holder sekaligus akan saling terlihat di kamera masing-masing.

### 12.5 Command isi dompet guest

`tools/grant_test.sh` — satu baris, tanpa argumen = 500.000 Gold + 500.000 Diamond:

```bash
bash tools/grant_test.sh                 # 500.000 gold + 500.000 diamond
bash tools/grant_test.sh 1000000 250000  # jumlah custom
GRANT_DEVICE_ID=nx-xxxx bash tools/grant_test.sh
```

Player **tidak** ditebak dari deviceId Unity (itu `Guid.NewGuid()` di `NexusGame.DeviceId()`
yang disimpan di PlayerPrefs — tidak mudah dibaca dari bash), jadi default-nya guest
`nx-...` dengan `LastSeenAt` terbaru, diambil dari postgres. OBSERVED: memilih
`Guest2424` (`720ea20a-…`) dan mengubah dompet `40 gold / 0 diamond` →
`500040 gold / 500000 diamond`.

### 12.6 Verifikasi

- `game/tools/_csc/check.sh`: **0 error** di Quantum.Unity, Assembly-CSharp,
  Assembly-CSharp-Editor (file `.cs` baru harus ditambahkan manual ke `.rsp` Bee —
  `NexusLobbyController.QuickPreview.cs` sekarang ada di `AC_SRC` di `check.sh`).
- `tools/verify_api.sh`: `/api/catalog` **221 hero / 884 gear / 410 kosmetik**,
  `hash=30e5f2c61ef35605` (berubah dari `1da24a3b7edf10d1` → rebuild benar-benar
  membawa data baru); hero mesh 217/221; gear mesh 876/884; kosmetik mesh 390/410;
  gear `skillStateId` 884/884; `/api/shop` 626 listing; grant 200 `Applied`;
  tanpa `X-Admin-Secret` 401.
- Render: `blender -b -P tools/render_hero_portraits.py -- --catalog … --out …`
  → **217 render, 0 skip** (3 contoh diverifikasi visual lebih dulu: Iron Knight,
  Captain Hook, Fire Mage — semuanya DEPAN bercahaya, latar transparan).

### 12.7 `NxGltfMesh` gagal memuat semua `.glb`: default `mode` glTF adalah **4**, bukan 5

**Gejala.** Overlay `PRATINJAU 3D` untuk `Victory Defender` melaporkan
`victory_body.glb · file ADA · tidak ada primitif TRIANGLES ber-POSITION · mesh GAGAL
ter-load · tekstur victory_body (ADA)` — padahal Blender me-render file yang sama tanpa
masalah. Pesan galat itu menyesatkan dua arah: ia menyebut "ber-POSITION" seolah
atributnya hilang, dan ia membuat semua `.glb` korpus terdengar rusak.

**Isi chunk JSON yang menyebabkan kegagalan (OBSERVED, `victory_body.glb`, 2.292 byte):**

```json
"meshes": [{
  "name": "victory_body",
  "primitives": [{
    "attributes": { "POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2,
                    "WEIGHTS_0": 3, "JOINTS_0": 4 },
    "indices": 5,
    "mode": 4,
    "material": 0
  }]
}]
```

`POSITION` ada, `indices` ada, `mode` **ada dan bernilai 4**. Tidak ada yang hilang —
parser-nya saja yang membuang primitif ini.

**Akar masalah.** `NxGltfMesh.Load()` menulis `int mode = 5;` lalu
`if (mode != 5) continue;`. Di glTF 2.0, `mode` yang **absen** berarti `4 = TRIANGLES`
(`5` adalah `TRIANGLE_STRIP`, `6` adalah `TRIANGLE_FAN`). Ekspor korpus
(`export_mesh.py (nexus.mesh.v1)`) menulis `"mode": 4` **secara eksplisit** di setiap
primitif, jadi perbandingan terhadap 5 membuat **semua** primitif dilewati → `verts`
kosong → pesan galat di atas. Terverifikasi identik pada `knight_body.glb` dan
`captain_body.glb` (`modes: [4]` di ketiganya).

**Perbaikan.** Default `mode = 4`; nilai dari dokumen dipakai bila ada; primitif dengan
mode di luar `{4, 5, 6}` dihitung sebagai `primModeSkip` dan baru di-`continue`.
Triangulasi untuk ketiga mode dipusatkan di `AddTri()` (satu pembalikan CCW→CW untuk
Unity, `TRIANGLE_STRIP` membalik winding setiap triplet genap, `TRIANGLE_FAN` memakai
vertex 0 sebagai poros). Pesan galat kini membawa counter diagnostik
(`primitif dilihat / mode di luar 4-5-6 / tanpa POSITION / POSITION kosong / mode
terlihat`) supaya kegagalan berikutnya bisa dilacak tanpa membuka file.

**Uji standalone.** `NxGltfMesh` hidup di dalam Unity, jadi `tools/test_gltf_parse.py`
mengimplementasikan ulang jalur baca yang sama (header 12 byte, chunk JSON/`BIN`
dijajarkan 4 byte, accessor + bufferView + byteStride, mode primitif) supaya bisa diuji
tanpa membuka Unity. **11/11 file lolos, 0 gagal:**

| file | vert | tris | normal | uv | tekstur `.mtl` | bounds (cm) |
|---|---|---|---|---|---|---|
| `victory_body.glb` | 481 | 650 | 481 | 481 | victory_body | 128 × 134 × 38 |
| `knight_body.glb` | 471 | 582 | 471 | 471 | knight_body | 128 × 135 × 44 |
| `captain_body.glb` | 558 | 634 | 558 | 558 | captain_body | 112 × 138 × 44 |
| `fire_body.glb` | 469 | 572 | 469 | 469 | fire_body | 140 × 136 × 61 |
| `knight_sword.glb` | 109 | 144 | 109 | 109 | — | 21 × 18 × 91 |
| `reaper_scythe_02.glb` | 527 | 736 | 527 | 527 | reaper_scythe_02 | 125 × 75 × 149 |
| `angel_ring.glb` | 48 | 96 | 48 | 48 | — | 36 × 3 × 36 |
| `bindhair_01.glb` | 828 | 276 | 828 | 828 | — | 27 × 29 × 30 |
| `bindhair_01_hw.glb` | 289 | 388 | 289 | 289 | — | 33 × 47 × 36 |
| `angkorwat03_lface.glb` | 971 | 1334 | **0** | 971 | — | **719 × 1133 × 639** |
| `badgangsi_cloak.glb` | 215 | 230 | 215 | 215 | badgangsi_cloak | 20 × 42 × 42 |

**Dua temuan sampingan dari pengujian itu:**

1. **Cermin Python-nya sendiri sempat salah.** `TEXCOORD_0` bertipe `VEC2`, tapi salinan
   Python memakai `_v3()` (3 komponen per vertex) sehingga panjangnya `len(f)//3` dan
   tidak pernah sama dengan `len(verts)` → kolom `uv` selalu `0`. `NxGltfMesh.cs` sudah
   punya `ReadV2()` yang benar; yang diperbaiki adalah `tools/test_gltf_parse.py`
   (`_v2()`). Pelajaran: cermin harus diuji terhadap hasilnya, bukan hanya ada.
2. **`angkorwat03_lface` bukan kosmetik kepala.** Keempat varian `*_lface`
   (`angkorwat01/02/03`, `angkorwat_wcg01`) berukuran **±7–11 meter** dan berdiri pada
   `y ≈ 1754…2887` cm — jauh di atas tubuh (tinggi ±135 cm). Ini dekorasi kuil Angkor,
   bukan "wajah". Konsekuensinya: framing otomatis wajib mengikuti bounding box nyata
   (bukan asumsi ukuran kepala), dan file ini juga **tanpa `NORMAL`** sehingga
   `NxGltfMesh` memang mengembalikan `Normals = null` — shading-nya datar, bukan bug.

### 12.8 Fase 4d — thumbnail Gear/Kosmetik, assembly portrait, layout, deteksi akun grant (2026-12-22)

Empat perbaikan lanjutan (a684 v4 poin 2–5). Semuanya diverifikasi dengan
menjalankan skripnya dan membaca hasilnya, bukan dengan mengasumsikan.

**(a) Thumbnail Gear & Kosmetik — `tools/render_item_portraits.py` (poin 2).**

Sebelumnya kartu `SHOP → Kosmetik` / `SHOP → Gear` dan Inventory menampilkan
lembar UV mentah. Sekarang dirender 3D via Blender ke
`game/Assets/NexusCache/ls-items/<stem>.png` (256×256, latar transparan),
dibaca lewat `NxAssetLoader.ItemPortrait(stem)` / `NxAssetLoader.ItemRelPath`.

**Kunci lookup-nya adalah stem `mesh` di catalog, BUKAN stem `.glb`.** Keduanya
sering berbeda dan harus dinormalkan dulu:

| item | `mesh` (stem UI) | `.glb` sebenarnya | jalur resolusi |
|---|---|---|---|
| Knight Longsword | `knight_ironsword` | `knight_sword` | `_ls.assetKey` → `catalog_ls_gears.json` → `resolvedMeshes[0]` |
| Hook Bomb | `default_hand` | `default_hand` | langsung |
| Bind Hair 01 HW | `hair_01_1_hw` | `bindhair_01_hw` | `data/cosmetics/<itemId>.json` → `_ls.meshStem` |

Empat temuan framing/tekstur yang semuanya OBSERVED dan diperbaiki:

1. **`frame_cam` lama hanya proyeksi axis-aligned.** Pedang (`knight_sword`)
   punya sumbu panjang di glTF **Z** → di Blender jadi **Y** = arah pandang,
   jadi kamera melihatnya dari ujung. Diganti `frame_cam_fit()`: 8 sudut
   bounding box diproyeksikan ke ruang kamera, lalu `dist` dihitung dari
   `max(t + r/tanH, t + u/tanH)`. Ditambah pilih sumbu otomatis — yaw 90 bila
   `ext[1] > 1.5 * max(ext[0], ext[2])`.
2. **`clip_end` default Blender = 1000.** `angkorwat03_lm` berukuran
   972 × 882 × 1592 cm sehingga kamernya duduk ±4800 unit → PNG **kosong total**
   (bukan salah material). `frame_cam_fit()` dan `frame_cam()` sekarang sama-sama
   menyetel `clip_start = dist * 0.005` dan `clip_end = dist * 6 + 5000`.
3. **`.mtl` tanpa `map_Kd`.** `bindhair_01_hw.mtl` dan `knight_sword.mtl` tidak
   punya `map_Kd` sama sekali, padahal stem tekstur catalog
   (`hair_01_1_hw`) punya `.dds`. Urutan fallback: `tex.find(glbStem)` →
   `tex.find(outStem)`.
4. **Cakupan.** 1.142 stem unik di `catalog.json`. Pass pertama: **1.129
   ter-render, 0 blank**; 13 stem sisanya tidak punya `<stem>.glb` persis
   (3 di antaranya sudah tertangani case-insensitive di pass pertama, jadi
   yang benar-benar kurang hanya keluarga `face_*_hw`):
   - 3 beda kapitalisasi saja: `Boomerang` → `boomerang.glb`, `Size_cap` →
     `size_cap.glb`, `projectK_hand` → `projectk_hand.glb`.
   - 13 keluarga `face_*_hw` diekstrak sebagai
     `face_100_hw__extracted__{map,rs}__resource__mesh.glb` (dari arsip
     resource, bukan ekspor mesh biasa) sehingga pencocokan persis tak pernah
     menemukannya. `_resolve_glb()` kini mencoba persis → case-insensitive →
     awalan `<stem>__extracted__`, dan variant `rs` dipilih lebih dulu
     (INFERRED: `rs.iop` arsip resource utama; pilihan mana yang dipakai
     DICETAK agar bisa dikoreksi).
   **Hasil setelah perbaikan: 1.142 / 1.142 stem ter-render, 0 skip, 0 PNG
   blank** — 13 render susulan (`face_100_hw` … `face_112_hw`), semuanya
   memakai varian `__rs__`.

**(b) Portrait hero: assembly + cahaya (poin 3).**

`render_hero_portraits.py` kini (i) memakai `frame_cam_fit`, (ii)
`build_lights(..., gain)` dengan `--gain` default **1.15** ("agak redup" →
naik sedikit), dan (iii) **merakit** badan + gear bawaan dalam satu scene
Blender — semuanya di ruang-body yang sama.

**Sumber gear-nya diganti, dan itu menemukan tiga bug lain.** Sebelumnya daftar
gear diambil dari `catalog_ls_heroes.json` → `assembly.gearMeshes`. Daftar itu
adalah **mesh yang DIREFERENSI assembly**, bukan yang dipakai hero: Human Man
(sourceId `000`) punya 33 entri termasuk `detector`, `detector_01`, `flag_nor`,
`none_phy`, dan 8× `equip_object_*` — di portrait hasilnya dua bidang abu-abu
melayang di samping badan. (60 dari 349 hero punya entri semacam itu; sisanya
hanya `none_phy`.) Sekarang sumber utama adalah **`catalog.json`**
(`gear[].heroId` + `gear[].mesh`, 221/221 hero punya gear), dengan
`assembly.gearMeshes` sebagai tambahan yang **lolos saringan junk**
(`drop_`, `equip_object_`, `none_phy`, `detector`, `flag_nor`).

Tiga hal yang ketemu saat memindahkan sumbernya:

1. **Saringan `drop_*` yang diwarisi salah di konteks baru.** assetKey
   `gear/013-victory-shield` resolve ke `drop_victory_shield` — versi "drop"
   dari item yang sama. Saringan lama membuang keempat gear Victory Defender
   sekaligus, jadi hero itu ter-render **tanpa gear sama sekali**. Perbaikan:
   dahulukan stem `mesh` catalog bila `<mesh>.glb` benar-benar ada, baru
   `resolvedMeshes[0]`. (Vice versa: `knight_ironsword.glb` tidak ada, jadi
   Knight Longsword tetap jatuh ke `knight_sword`.)
2. **`human_body.glb` tidak punya kepala.** Badannya dari leher ke bawah;
   kepala Human Man datang dari `reaper_hat_02` yang **tidak** terdaftar sebagai
   gear di catalog (base model `animodel/sp2_human_man.txt` tidak pernah
   diekspor — `baseModelReason` bilang tautan hero→base model = UNKNOWN).
   Itulah sebabnya tambahan `assembly.gearMeshes` tetap dipertahankan: tanpa
   itu Human Man kembali tanpa kepala.
3. Gear "Armor" sering ber-mesh **sama dengan badan** (Iron Knight 10101 →
   `knight_body`); mengimpornya dua kali hanya menumpuk geometri, jadi stem
   yang sama dengan stem badan dibuang dari daftar tambahan.

Hasil terverifikasi visual: Human Man = hood + halo + sarung tangan + jubah +
scythe (junk hilang); Iron Knight = `knight_sword + knight_helmet + knight_cloak`;
Victory Defender = `victory_shield + victory_helmet + victory_booster`.
`TITAN-01` dan `PULSE-X` memang tidak punya `.glb` badan (dan `portrait`
`hero_titan`/`hero_pulse` tidak ada filenya di mana pun), jadi keduanya tetap
jatuh ke jalur glyph/tint — sengaja tidak dihapus.
Satu PNG yatim `space-soilder.png` (nama lama sebelum typo diperbaiki) dihapus.

**(c) Nama, layout, dan `(terpasang)` (poin 4).**

Nama sudah dicatat di §12.3; yang baru di sini sisi UI-nya:

- **Kenapa paginasi Shop tertimpa tapi Hero Deck tidak.** Hero Deck
  meng-`Insert` paginasinya ke `scroll.contentContainer` (ia ikut scroll
  bersama konten). Shop menambahkannya sebagai **sibling ScrollView** di dalam
  `.nxl-inv-main`, jadi tinggi grid mendorong paginasi ke bawah. Perbaikan USS:
  `.nxl-inv-main { overflow: hidden }`, `.nxl-inv-scroll { flex-shrink: 1 }`,
  `.nxl-inv-grid { padding-bottom: 10px }`, dan
  `.nxl-hero-pager { flex-shrink: 0; padding-bottom: 4px }` — yang terakhir
  adalah yang sebenarnya menahan baris kartu ke-3 agar tidak menimpa teks
  `Halaman 1/23 · 884 item · Gear (katalog)`.
- **Nama kartu panjang.** `.nxl-inv-name` tetap `white-space: normal` (wrap
  boleh) tapi kini `overflow: hidden; text-overflow: ellipsis; max-height: 42px`
  — potong rapi di baris ke-3, bukan menambah tinggi kartu sehingga baris grid
  tidak rata. Pola ellipsis yang sama sudah dipakai `.nxl-set-id`.
- **`(terpasang)` → tiga keadaan.** `LoadoutEndpoints.cs`: `owned =
  gear.ContainsKey(gearId)` dan `equipped = TryGetValue(...) && pg.Equipped`,
  jadi `equipped` mengandaikan `owned`. Menulis `(terpasang)` pada gear yang
  belum dimiliki berarti gear bawaan hero disalahbacakan sudah terpasang di
  loadout kita. Kini: `!owned` → `(bawaan)`, `owned && equipped` →
  `(terpasang)`, `owned && !equipped` → `(dimiliki)`.

**(d) `grant_test.sh` tidak menemukan akun yang dipakai Unity (poin 5).**

Gejala: Play Mode tetap `Gold 0 · Diamond 0` padahal skrip melaporkan sukses.

**Akar masalah (OBSERVED).** `UpgradeGuest` **mengosongkan `DeviceId`**, sedangkan
pilihan default skrip lama adalah `where "DeviceId" like 'nx-%' order by
"LastSeenAt" desc`. Akun yang sudah di-upgrade tidak akan pernah lolos filter
itu. Unity saat itu login sebagai **`Queeny`** (`99ae69a8-…`,
`Username = MattYudi`, `DeviceId` kosong, `LastSeenAt` terbaru, **tanpa baris
`Wallets`** = Gold 0), sementara saldo diberikan ke `Guest2424`
(`nx-e845f4ed…`, sudah 500.040/500.000).

Jejak yang benar-benar menunjuk akun aktif ada di PlayerPrefs
`HKCU\Software\DefaultCompany\game`: key **`nxAvCustom_<guid>`** ditulis
`NexusAvatarStore.FlagKey` untuk player yang sedang login — guid-nya terbaca
langsung setelah `_h<hash>` dibuang dan `_` dikembalikan jadi `-`.
(`nx_device_*` juga terbaca — REG_BINARY hex → `nx-…` — tapi hanya menangkap
guest yang BELUM di-upgrade.)

Urutan deteksi baru: `GRANT_PLAYER_ID` → `GRANT_DEVICE_ID` →
`nxAvCustom_*` → `nx*device*` → `LastSeenAt` terbaru (tanpa filter `nx-%`).
`GRANT_LIST=1` mencetak 8 kandidat + dompetnya tanpa memberi saldo.
Hasil: `player : Queeny @MattYudi`, `sumber : PlayerPrefs nxAvCustom_*`,
`0 / 0` → **`500000 gold / 500000 diamond`**.

**Verifikasi rantai setelah semuanya (OBSERVED).**

- `game/tools/_csc/check.sh`: **0 error** di Quantum.Unity, Assembly-CSharp,
  Assembly-CSharp-Editor (sisa hanya warning CS0162/CS0618 yang sudah ada).
- `docker compose up -d --build api` → `verify_api.sh`: `/api/catalog`
  **221 hero / 884 gear / 410 kosmetik**, hash **`739ab1e97375e033`** (berubah
  dari `30e5f2c61ef35605` → rebuild benar membawa data baru); hero punya mesh
  **219/221** (naik dari 217/221 berkat `_BODY_FALLBACK`); `/api/shop` 626
  listing (`Hero 221, Cosmetic 405, Featured 4, Daily 4`); grant 200 `Applied`;
  tanpa `X-Admin-Secret` 401.
- Nama lewat API: kosmetik bersunder **0**, hero 13 = **`Space Soldier`**,
  gear 10003 = **`White Grim Reaper Ledger`**. Sisa **4** nama gear duplikat
  (`Assassin Armor`, `Destroyer Armor`, `Destroyer Circlet`,
  `Devil Ranger Weapon`) — masing-masing 2 entri yang memang beda item di
  korpus, bukan artefak dedupe.

---

## 13. TAHAP 1 a684 — "kotak preview 3D hitam": akar masalah dan verifikasi (2026-12-23)

Roadmap a684 minta Tahap 1 = *diagnosa & fix 3D hitam pada `medic_body.glb` sampai
piksel non-hitam terverifikasi*. Yang dikerjakan di sini bukan teka-teki shader,
tetapi satu baris yang hilang.

### 13.1 Akar masalah (OBSERVED dari kode, bukan dari tampilan)

`NxAvatarPreview.Ensure()` membuat material sendiri:

```csharp
var sh = Shader.Find(ShaderName) ?? Shader.Find("Unlit/Texture");
_mat = sh != null ? new Material(sh) { name = "nxl_avatar" } : null;
```

…lalu **tidak pernah memasangnya ke renderer**. `MeshRenderer` karena itu jatuh ke
**Default-Material** — lit (butuh Light), `Cull Back`, dan tanpa tekstur. Lokasi
preview adalah `PreviewOrigin (0, -2000, 0)`, tempat **tidak ada satu pun Light**
di scene. Lit + tanpa cahaya + `Cull Back` = kotak hitam pekat, apa pun isi
`.glb`-nya. Itu sebabnya semua stem gagal dengan cara yang sama, bukan hanya
`medic_body`.

Perbaikan: `if (_mr != null) _mr.sharedMaterial = _mat;` di akhir `Ensure()`, plus
`_mat.color = Color.white` supaya tekstur (kalau ada) tidak dikalikan hitam.

### 13.2 Framing kamera: dari magic `3.2` menjadi sphere-fit

Sebelumnya jarak kamera dihitung dari konstanta `3.2` yang tidak terhubung ke
ukuran mesh — jadi avatar kecil atau besar sama-sama terpotong/tercekar. Kini:

```csharp
float rad    = Mathf.Max(r.Bounds.extents.magnitude, 0.05f);
float halfTan = Mathf.Tan(_cam.fieldOfView * 0.5f * Mathf.Deg2Rad);
float dist   = rad / Mathf.Max(halfTan, 0.01f) * 1.12f;   // margin 12%
_cam.nearClipPlane = Mathf.Max(dist - rad * 1.5f, 0.01f);
_cam.farClipPlane  = dist + rad * 2f + 1f;
```

`extents.magnitude` = jari-jari sphere pembungkus, jadi framing berlaku untuk
tinggi 1,35 unit (Human Man) maupun 3 unit (NPC raksasa) tanpa konstanta baru.

### 13.3 `Shader.Find` gagal di BUILD, bukan di editor

`NexusAvatarUnlit.shader` dan `NexusVfxGlow.shader` baru ditemukan kalau GUID-nya
ada di `ProjectSettings/GraphicsSettings.asset` → `m_AlwaysIncludedShaders`.
Dua entri ditambahkan di sana. Tanpa itu, `Shader.Find` berhasil di editor dan
gagal di build — kelas bug yang paling mahal karena baru ketemu saat QA.

### 13.4 Kebocoran GameObject yang diperbaiki

`OnDestroy()` di `NxAvatarPreview` hanya membersihkan `_rt`/`_mat`/`_tex`.
`_holder` dan `_camGo` **bukan child** dari GameObject pemegang komponen, jadi
mereka tetap hidup setelah preview dihapus — di lobby ini terjadi tiap kali panel
inventory dibuka/tutup. Keduanya kini ikut di-destroy.

### 13.5 Verifikasi

| Checks | Hasil |
|---|---|
| `game/tools/_csc/check.sh` | **0 error** di Quantum.Unity, Assembly-CSharp, Assembly-CSharp-Editor, Nexus.Tests.PlayMode |
| `Editor.log` Unity | `Start importing Assets/Tests/PlayMode/NxAvatarRenderTests.cs`, **nol `error CS`** |
| `verify_api.sh` | `/health` 200; `/api/catalog` **221/884/410** hash `739ab1e97375e033`; `/api/shop` 626 listing |
| **`ink%`** | **BELUM ADA ANGKA** — lihat §13.6 |

Dua menu/tes disiapkan supaya angkanya bisa diambil tanpa membaca kode:

- `Assets/Tests/PlayMode/NxAvatarRenderTests.cs` — `[UnityTest]` per stem slice
  (`human_body`, `knight_body`, `medic_body`, `fire_body`), `Assert.Greater(ink, 5f)`
  dengan `av.Diagnostics()` di pesan galat.
- `Assets/Editor/NxAvatarProbeMenu.cs` — menu **Nexus → Verifikasi Preview 3D
  (ink %)**, jalan di **edit mode** (tidak perlu Play Mode) karena
  `ProbeNonBlackPercent()` memanggil `Camera.Render()` sendiri lalu
  `RenderTexture.active` + `Texture2D.ReadPixels`.

### 13.6 Yang masih menggantung (JUJUR)

**Angka `ink%` belum tercetak.** Dua jalan buntu yang teramati hari ini:

1. `Unity -batchmode -quit -executeMethod Nexus.NxAvatarProbeMenu.Verify` gagal —
  `It looks like another Unity instance is running with this project open.`
  (editor PID 15832 masih terbuka), diakhiri `Fatal Error!` / `Crash!!!`.
2. Tidak ada tool UnityMCP yang ter-expose ke sesi ini (`com.coplaydev.unity-mcp`
  terpasang, tapi tidak ada tool-nya di daftar).

Jadi Tahap 1 **code-complete dan compile-clean**, tetapi klaim "piksel non-hitam
terverifikasi" baru sah setelah salah satu dari: klik menunya, jalankan PlayMode
test, atau tutup Unity lalu `-executeMethod`.

---

## 14. TAHAP 2 a684 — Rig `human_man.skl` + pemutar `.ani` (2026-12-23)

Tiga file baru di `game/Assets/QuantumUser/View/Nexus/` (assembly **Quantum.Unity**,
supaya bisa dipakai bersama dari Lobby, Inventory, Shop Preview, dan Battle Arena):

| file | baris | isi |
|---|--:|---|
| `NxRigFile.cs` | 431 | parser biner `.skl` + `.ani` (`NxBone`, `NxSkelFile`, `NxAniKey/Track/Event/File`, `Rd`) |
| `NxSkelAnimPlayer.cs` | 365 | pemutar klip: bind, sample, loop, event, diagnostik |
| `NxCharacterRig.cs` | 656 | hierarki tulang + modular assembly + CPU skinning |

Plus `Assets/Editor/NxRigProbeMenu.cs` (menu **Nexus → Verifikasi Rig .skl + .ani**)
dan `Assets/Tests/PlayMode/NxCharacterRigTests.cs`.

### 14.1 Format `.skl` (OBSERVED, cocok byte-exact dengan `parse_skl.py`)

```
+0  char[4]  "SKL\0"
+4  uint32   fieldAt4          == 1000 pada 486/486 file; dibaca lalu TIDAK dipakai
+8  uint32   boneCount
    per tulang (biaya tetap 132 B + payload string):
      ReadString name          uint32 panjang + payload, TANPA NUL
      vec3   translation       12 B   (T bind LOKAL)
      quat   rotation          16 B   (R bind LOKAL, urutan memori x,y,z,w)
      vec3   bipedSpaceT       12 B   (tidak dipakai rig)
      quat   bipedSpaceR       16 B   (tidak dipakai rig)
      mat4   objectTm          64 B   (D3DXMATRIX row-major)
      ReadString parent        sentinel "NoParent"
      uint32 childCount + ReadString[] childNames
    setelah tulang terakhir (bila masih ada byte):
      ReadString linkedSkeleton
```

`human_man.skl` = 9.253 B, **52 tulang**, `linkedSkeleton = "normal.skl"`, EOF
tepat (9239 + 14). Sensus korpus: **486 `.skl`**, mode `boneCount` = **52**
(54 file), rentang 1…61; EOF exact 485/486.

`objectTm` **sengaja dibuang** oleh rig. Baris ke-3-nya memang translasi dunia
kumulatif (`Bip01 Spine` row3.y = 79,078 = 73,7865 + 5,2916; `Bip01 Head` = 121,486),
tetapi 3×3 kiri-atas **bukan rotasi satuan**: `Bip01` = `0,335214 × R_y(∓90°)`,
`Bip01 Pelvis` ≈ `diag(11,2347; 13,4085; −27,1097)`. Polanya konstan per keluarga
rig (136 skeleton ber-norma baris (1,1,1), 105 ber-(0,3352,0,3352,0,3352)) dan
**UNINTERPRETED**. Rig karena itu memakai `translation` + `rotation` +
`parent`/`children` saja — persis rekomendasi parsenya.

Rantai TRS lokal tervalidasi: 52/52 tulang ter-resolve, 1 root (`Bip01`), 0 yatim,
0 nama duplikat; `Bip01 Head` di Y = **121,49 cm**, pergelangan kaki L/R di
Y = **14,79 cm**, X = ±23,52 cm — anatomis untuk badan 0…135 cm.

### 14.2 Format `.ani` (OBSERVED) dan dekompresi kuarternion

```
+0  char[4] "ANI\0"
+4  uint32  version      4000 | 4001 | 4002   (hist: 4001 = 15.538, 4002 = 1.143, 4000 = 656)
+8  uint32  eventCount
    per event: ReadString name, ReadString param, float32 t
    int32  fullTime        (ms; == 10 x frameCount)
    uint32 trackCount
    per track: ReadString boneName, float32 weight, uint32 frameCount
      per frame:
        4001 -> uint32 qcomp + vec3 pos + int32 t        = 20 B
        4002 -> uint32 A + uint32 B + vec3 pos + int32 t = 24 B
        4000 -> quat(4f)      + vec3 pos + int32 t       = 32 B
```

**1 unit = 1 ms**; `tick60 = fullTime_ms × 0.06`. Invariant `fullTime == 10 ×
frameCount` holds 15.145 / fails 1.633 / n-a 559 dari 17.337 file.

Dekompresi (keduanya menghasilkan `|q| = 1`):

- **v4001** — `sel = p >> 30`; `a = (p>>20)&0x3ff`, `b = (p>>10)&0x3ff`,
  `c = p&0x3ff`; tiap `v → (v/1023)*2−1`; `w = +sqrt(1−(a²+b²+c²))` diletakkan di
  slot `sel`, tiga sisinya terisi `a,b,c` berurutan.
- **v4002** — `u = [A>>16, A&0xffff, B>>16, B&0xffff]`;
  `x,y,z = u0..u2 / 65535 × 2 − 1`; **`w = u3 / 65535`** (bukan ×2−1).
- **v4000** — kuarternion 4 × float32 apa adanya.

Uji silang pada tiga klip (satu per versi), track `Bip01`:
`2022_christmas_ad_action_center.ani` v4000 → `|q| = 1,000000`, langkah sudut
maks **1,50°**; `2013santa_ad_action.ani` v4001 → `|q| = 1,000000`, **2,53°**;
`2014santa_delay.ani` v4002 → `|q| = 0,99997…0,99999`, **1,23°**. Kuarternion
v4002 tidak persis 1 karena kuantisasi 16-bit — itu expected, bukan bug.

Track **tidak seragam**: hanya yang terpadat (biasanya `Bip01`) berjarak tetap;
tulang statis (Pelvis/Neck/eyeball) punya 1 keyframe di `t = 0`.

### 14.3 Keputusan penting: `.ani` otoritatif untuk POSE, `.skl` untuk BIND

`human_man.skl` dan `normal.skl` punya **topologi, nama, daftar parent/child, dan
rotasi yang sama**, tetapi **berbeda translasi pada 40 dari 52 tulang** (maks 3,88 cm).
Klip `public_*` terbelah dua proporsi:

| klip | cocok T `human_man.skl` | cocok T `normal.skl` |
|---|--:|--:|
| `public_normal_run` | 12/52 | **48/52** |
| `public_defense` | 7 | **44** |
| `public_delay` | 3 | **40** |
| `public_ko_down_fr` | **20/47** | 7 |
| `public_jumpping` | **20/50** | 7 |

`Bip01 Spine` local T = **5,2916 cm** di `human_man.skl` tetapi **8,6808 cm** di
`normal.skl`; `public_normal_run` membawa yang kedua secara eksak
(`L UpperArm pos = [8,4656, 0, 0]`).

⇒ Jika translasi diikat ke bind `.skl`, separuh klip salah ~3,4 cm di tulang sumbu.
Karena **setiap keyframe `.ani` membawa `vec3 pos` diamping kuarternion pada
ketiga versi**, dan pos itu benar-benar berubah pada banyak tulang (`public_delay`
3/50, `public_normal_run` 8/52, `public_jumpping` 12/50), maka:

- **`.ani` menulis `localPosition` DAN `localRotation`** untuk setiap track yang
  ter-bind. Tidak ada jalur "rotasi-saja".
- **`.skl` hanya** untuk (a) hierarki + lookup nama, dan (b) matriks bind skinning.
- Tulang tanpa track = tahan pose bind. Track `.ani` selalu **subset** nama tulang,
  tidak pernah superset (`public_delay` 50 track, hilang tepat `Bip01 Mantle04`
  dan `Bip01 Mantle05`).

`NxAniTrack.PositionStatic` tetap dihitung, tetapi **murni diagnostik** — ia cara
murah mendeteksi klip proporsi `normal.skl` vs `human_man.skl`.

### 14.4 Skinning: CPU, bukan `SkinnedMeshRenderer`

OBSERVED `human_body.glb`: 20 node, `skins[0].joints = [1..19]`, **tanpa
`inverseBindMatrices`**, dan **semua node sendi di identity**. `JOINTS_0` =
VEC4 UNSIGNED_SHORT (5123), `WEIGHTS_0` = VEC4 FLOAT (5126), keduanya `count 606`.
Jadi matriks bind **wajib** datang dari `.skl`.

Satu-satunya setter channel tulang di Unity 2022.3.62f1 adalah
`Mesh.SetBoneWeights(NativeArray<byte>, NativeArray<BoneWeight1>)` — dan
`com.unity.collections` **tidak ada** di `manifest.json` maupun `packages-lock.json`
(19 paket, tidak ada yang menyediakannya). Menambahkannya berarti resolve paket
baru; CPU skinning 606 vertex jauh lebih murah dan bisa diverifikasi dengan angka.

Rumusnya:

```
delta[j] = world[j] * inverse(bindWorld[j])
vertex'  = Σ_k  w_k · delta_k · vertex_bind
```

Pada pose bind `delta = identity`, jadi vertex tidak bergeser — itulah arti
"mempertahankan koordinat ruang tubuh" di a684 TAHAP 2. `world[]` dirantai manual
dari `localPosition/localRotation` (**bukan** `localToWorldMatrix` Unity, yang baru
ter-update akhir frame → satu frame basi).

Dua jebakan API yang benar-benar menabrak (keduanya CS-error, bukan asumsi):

- `Matrix4x4.decompose` **tidak ada** di 2022.3.62f1 (CS1061) → uraian rigid manual
  (getPosition + algoritma trace) di `NxCharacterRig.DecomposeRigid`.
- `Quaternion.sqrMagnitude` **tidak ada** (CS1061) → dihitung manual.

### 14.5 Satuan: satu `localScale`, nol konversi tersebar

Seluruh tulang, vertex `.glb`, dan nilai pos `.ani` tetap dalam **centimeter**
korpus. Konversi ke unit Unity hidup di **satu** tempat:
`BoneRoot.localScale = Vector3.one * NxAssetLoader.CmToUnit` (0,01).
`NxGltfMesh.Load` dipanggil dengan `scale = 1f` dari rig (berbeda dari
`NxAvatarPreview` yang memakai 0,01 pada vertex) — hasilnya sama, tapi rig tidak
punya dua sumber skala.

### 14.6 Peta maksud → stem klip (census 17.303 stem unik)

Angka nol yang **tidak boleh diarang**: `idle` 0, `taunt` 0, `emote` 0, `hit` 0,
`knockdown` 0, `dead` 0, `public_*walk*` 0, `public_*dance*` 0, `public_*att_0N*` 0.

| maksud | stem yang menang | catatan korpus |
|---|---|---|
| idle | `public_delay` | 800 ms, v4002, 50 track. Token "delay" = stance hold |
| walk | `public_normal_run` | memancarkan `footstep_walk.wav` di t=250 & 600 → **ini** walk |
| run | `public_dash_run` | `footstep_run.wav` |
| jump | `public_jumpping` | 1200 ms, 72 tick |
| attack1/2/3 | `human_normal_attack_01/02/03` | 340/380/760 ms — combo **per hero**, bukan `public_*` |
| guard | `public_defense_loop` → `public_defense` | `public_defense` hanya 50 ms / 3 tick |
| hit | `public_standstun_01..09` | `_01` = 3000 ms, 180 tick, v4002 |
| knockback | `public_ko_down_fr` → `public_downstun_01_fr` | |
| getup | `public_getup_01_fr` | |
| die | `public_ko_down_fr` | tidak ada `*die*`/`*death*` level hero |
| taunt | `etcmotion_001_win` → `etcmotion_051_hello` | 261 klip `etcmotion_*` |

`NxCharacterRig.ClipCandidates(intent, heroStem)` mengembalikan **daftar kandidat
berurutan** dan `Play(intent)` memakai yang pertama yang file-nya ada — sehingga
hero lain otomatis jatuh ke `reaper_normal_attack_01`, dst., tanpa mengubah peta.

### 14.7 Modular assembly

`AttachPart(stem)` untuk tiap stem di `#MESH_LIST sp2_human_man.txt`
(`human_body`, `human_face_1`, `hair_01`, `default_hand`). Part **bersendi**
(punya JOINTS_0/WEIGHTS_0) di-skin ke tulang `.skl` lewat **nama** — 19 nama
`Bip01 *` pada glb adalah subset dari 52 nama `.skl`. Part **rigid** di-follow ke
satu tulang lewat heuristik nama (`*face*`/`*head*`/`*hair*` → `Bip01 Head`,
`*hand*` → `Bip01 L Hand`, dst.) yang ditandai **INFERRED**: `sp2_human_man.txt`
hanya memberi daftar stem tanpa pemetaan tulang.

Bobot per vertex dinormalisasi ulang (padding JOINTS_0 bisa menyisakan slot nol).

### 14.8 Verifikasi

| Checks | Hasil |
|---|---|
| `check.sh` Quantum.Unity | lihat §14.9 |
| Dekoder QCOMP v4000/4001/4002 | `|q| ≈ 1`, langkah sudut maks 1,23°–2,53° |
| `human_man.skl` | 52 tulang, 1 root, 0 yatim, 0 duplikat, EOF exact |
| **`MaxVertexDisplacement`** | **BELUM ADA ANGKA** (butuh Unity) |

Tiga `[Test]` di `NxCharacterRigTests.cs`: hierarki+part, peta klip resolve ke
file nyata, dan `public_delay` benar-benar menggerakkan vertex
(`Assert.Greater(mid, 0.01f)` dengan `fresh < 0.001f` untuk pose bind).

### 14.9 Yang masih menggantung (JUJUR)

1. **Angka runtime belum tercetak.** Menu `Nexus → Verifikasi Rig .skl + .ani`
   dan ketiga `[Test` sudah ada, tapi sama seperti §13.6 semuanya butuh Unity
   (editor terbuka / tidak ada UnityMCP di sesi ini).
2. **`objectTm` UNINTERPRETED** — dibuang, bukan dipahami. Kalau nanti ada rig
   yang hanya bisa benar lewat matriks itu, §14.1 harus dibaca ulang.
3. **Heuristik follow-bone INFERRED**, bukan OBSERVED.
4. **`NxCharacterRig` belum dipakai di pertandingan.** Tahap 3 sudah memasang nya
   di lobby utama (§16); di dalam match ia masih menunggu Tahap 5.

---

## 15. TAHAP 2 a684 — Bug rakitan karakter yang ketemu lewat tes dan render (2026-12-23)

§14 menulis desainya. Bagian ini adalah yang **ketemu setelahnya lewat tes dan
render**: dua belas kelompok cacat (§15.1–15.7, §15.10–15.14), enam di antaranya
ada di kode yang sudah "lulus compile dan terlihat benar". Semua angka di bawah
diukur ulang dari korpus, bukan diingat. §15.15 bukan kelompok cacat — daftar
sisa yang jujur.

Dua di antaranya (§15.10 rangka bind, §15.11 tekstur dibuang) **tidak tertangkap
oleh satu pun dari 15 tes yang ada saat itu** — keduanya ketemu lewat render dan
lewat pengukuran rasio tepi. Itu sebabnya tes §15.10 dibuat punya jaring regresi:
kalau bug-nya balik, tesnya harus merah, bukan diam-diam tetap hijau.

Dua kelompok berikutnya (§15.13 tekstur tanpa `map_Kd`, §15.14 rangka senama)
berasal dari **laporan peer atas sapuan 624 badan**, bukan dari render: keduanya
lulus 32/32 tes PlayMode dan tetap salah. Pelajarannya sama dengan §15.10 — tes
yang menguji satu baseline tidak menangkap sebaran korpus. **Keduanya sekarang
tertutup dan terverifikasi oleh sapuan yang sama**: tanpa tekstur 329 → 5 (bukan
0 — sisanya memang benar tanpa tekstur), melar 27 → 17 → **5** dengan nol regresi baru.

### 15.1 Bug terbesar: `JointCount` bermakna ganda

`NxCharacterRig.Part` dulu menyimpan **satu** angka `JointCount` dan memakainya
untuk dua hal yang berbeda:

| makna | benar | nilai korpus |
|---|---|---|
| stride `Joint`/`Weight` per **vertex** (`InfluenceCount`) | JOINTS_0/WEIGHTS_0 VEC4 | **4** |
| jumlah **tulang** / panjang `JointBone` (`JointSlotCount`) | `skins[0].joints` | **19** / **20** |

Akibatnya `JointBone` hanya sepanjang 4, dan setiap indeks sendi `>= 4` di-clamp
ke slot 0 — 15 dari 19 tulang pada `human_body` tidak pernah menggerakkan
vertex-nya sendiri.

**OBSERVED, diukur ulang byte per byte dari `rea-work/parsed/3d/export/*.glb`:**

| part | vertex | slot | slot total | slot berbobot > 0 | slot indeks >= 4 | **berbobot > 0 DAN indeks >= 4** |
|---|--:|--:|--:|--:|--:|--:|
| `human_body` | 606 | 19 | 2.424 | 614 | 1.802 | **454** (452 dari 606 vertex) |
| `default_hand` | 170 | 20 | 680 | 170 | 496 | **124** |

Dua angka itu **keduanya benar tapi mengukur hal berbeda** — komentar kode dulu
mencampur keduanya ("1.802 dari 2.298" salah, 2.298 bukan apa-apa):

- **454** = pengaruh yang *memang berbobot* dan salah tulang → yang benar-benar
  bergerak ke tulang yang salah.
- **1.802** = *seluruh* slot berindeks >= 4, termasuk 1.348 yang bobotnya nol
  (memang diam, jadi tidak terlihat rusak).

Perbaikan: `InfluenceCount` (stride) dan `JointSlotCount` (panjang `JointBone`,
`BindInv`, `_delta`) dipisah. `Joint.Length` / `Weight.Length` =
`BindPos.Length * InfluenceCount`; batas sah nilai di dalamnya = `JointSlotCount`.

**OBSERVED Tambahan:** 600 dari 606 vertex `human_body` berbobot **1.0 penuh ke
satu tulang saja** — itulah yang membuat tes "tiap sendi mengikuti tulangnya
sendiri" bisa asserts posisi eksplisit, bukan hanya "bergeser".

### 15.2 Magic 4 byte tidak pernah dilewati (parser C#)

`Rd` mulai di `off = 0`. `NxSkelFile.Load`/`NxAniFile.Load` memeriksa magic lewat
`Bytes[0..3]`, lalu **langsung** memanggil `rd.U32()` — yang membaca magic lagi.

| file | gejala |
|---|---|
| `.ani` | `"versi .ani tidak dikenal: 4804161"` — 4.804.161 = `0x00494E41` = `"ANI\0"` |
| `.skl` | `FieldAt4` berisi magic, `boneCount` terbaca `fieldAt4` asli (1000) lalu pembacaan lari dari EOF → `"terpotong"` |

Jadi **SEMUA** `.skl`/`.ani` korpus gagal dimuat di C#. Perbaikan: `Rd.Skip(int)`
+ `rd.Skip(4)` tepat setelah cek magic di kedua `Load`.

**Pelajaran proses:** review pertama menyebut "parser `.ani` benar" — itu menguji
format dan rumusnya lewat **skrip Python**, bukan kode C#. Review yang menguji
artefak berbeda menyimpulkan hal berbeda.

### 15.3 `bytes` vs `bin` di `NxGltfMesh.Load`

`ReadV3`/`ReadV2`/`ReadFlat`/`ReadIndices` dipanggil dengan **seluruh file `.glb`**,
padahal `bufferView.byteOffset` relatif ke chunk `BIN`. Variabel `bin` dibuat
tetapi tidak dipakai. Akibatnya header GLB dan JSON terbaca sebagai vertex:
bounds ~6,7e34 dan `indeksLuarBatas = 144`.

Ini juga akar **2 tes `NxAvatarRenderTests` yang sudah lama gagal**.

Pembanding OBSERVED (accessor `POSITION`, cm):

| mesh | vertex | min | max |
|---|--:|---|---|
| `human_body` | 606 | (-53.6635, 3.8715, -13.3555) | (53.6634, 135.0863, 17.1959) |
| `knight_body` | 471 | (-63.8958, -0.000047, -22.4204) | (63.8957, 135.0863, 21.8916) |

### 15.4 Urutan kandidat klip: klip milik hero harus menang

`ClipCandidates` menaruh `human_normal_attack_0N` **paling depan**, sehingga klip
khusus hero tidak akan pernah terpilih. OBSERVED: **76 stem hero** punya
`<stem>_normal_attack_0N.ani` sendiri (`knight`, `ninja`, `zorro`, `human`, …),
sedangkan baseline `human_man` **tidak** punya `human_man_normal_attack_01.ani`.

Urutan benar: `hero + "_normal_attack_0N"` → `human_normal_attack_0N` →
(attack1) `public_attack_canceal_01`. Ini memperbaiki kode agar **cocok dengan
§14.6**, yang sejak awal sudah menuliskan "combo per hero, bukan `public_*`".

### 15.5 Bind pose diambil dari Transform live, bukan dari `.skl`

`Bind()` mengambil `_bindRot`/`_bindPos` dari `t.localRotation`/`localPosition`
**pada saat itu**. `PlayLoaded` memanggil `BindCurrent()`, jadi bila klip kedua
dimulai saat klip pertama masih jalan, "bind"-nya adalah **pose tengah klip
pertama**. `Stop()` lalu kembali ke pose yang salah, dan `Weight < 1` blending
dari dasar yang salah. Tulang yang dianimasikan klip 1 tetapi **tidak ada** di
klip 2 juga tertinggal di pose lama.

Perbaikan: `_bindRot`/`_bindPos` diambil dari `NxSkelFile.Bones[].Translation/
Rotation`, dan `PlayLoaded`/`Stop` memanggil `NxCharacterRig.ResetBonesToBind()`
yang mengembalikan **semua** 52 tulang.

Catatan: `.skl` otoritatif untuk **hierarki + nama + matriks bind skinning**;
`.ani` otoritatif untuk **pose** (lihat §14.4 — 40/52 tulang berbeda translasi
antara `human_man.skl` dan `normal.skl`).

### 15.6 Event di t=0 dan titik balik PingPong

**t=0.** `FireEvents` memakai interval `(from, to]` dan Play mulai di
`TimeMs = 0`, sehingga syarat `t > 0` selalu menolak event pertama. OBSERVED:
**1.010 dari 7.488** event korpus berada di t=0, pada **615 klip**.
Perbaikan: `_eventFloorMs = -1` tepat setelah `PlayLoaded`; `Seek(ms <= 0)`
juga memakai -1.

**Titik balik.** `reversed` hanya melihat arah **sesudah** langkah, padahal satu
langkah bisa melewati ujung. Dua kegagalan pada klip 400 ms:

- balik di 0: `toMs < fromMs` masuk cabang wrap `Loop` → hampir semua event
  menyala sekaligus;
- balik di ujung: `from = 390, to = 395` → syarat `t <= 390 && t > 395`,
  event di `(390, 400]` terlewat.

Perbaikan: `Tick` memelihara `_phase` monoton di `[0, 2·dur)` dan
`FirePingPong` **memecah langkah di setiap kelipatan `dur`**. Segmen genap
bergerak 0 → dur (maju), ganjil dur → 0 (mundur). Batas: maju `(from, to]`,
mundur `[to, from)` — batas atas mundur **eksklusif** karena event di posisi
`from` sudah menyala pada langkah sebelumnya. `Hit` sekarang menerima
`NxAnimLoop`, bukan menebak dari `toMs < fromMs`.

**Verifikasi aritmetika (eksak, tanpa drift):** `0.01f * 1000f == 10.0f` tepat,
jadi klip sintetik 400 ms dengan event di 2/200/398 dan 80 langkah harus
membakar **6** event (tiap event sekali naik + sekali turun) dengan
`maxPerTick <= 1`. Klip korpus `public_normal_run` (700 ms, event 0/250/600)
140 langkah → **6** juga.

### 15.7 Parser terpotong: `Need`, `Str`, dan `linkedSkeleton`

`Need()` dulu hanya **menandai** `Broken` lalu pembacaan tetap jalan melewati
EOF, sehingga `BitConverter` melempar `ArgumentException` — persis kebalikan dari
maksud "satu file rusak tidak menjatuhkan seluruh rig". Sekarang `Need` mengembalikan
`bool` dan **setiap** pembacaan melintas ke nilai default.

`Str()`:
- `n < 0` (panjang >= 2^31 yang overflow) → `Broken`, **bukan** string kosong.
  Hanya `n == 0` yang sah.
- `n > Bytes.Length - off` (bukan `off + n > Length`, yang overflow saat `n`
  mendekati `int.MaxValue`) → `Broken` + kembalikan sisa yang ada.

`linkedSkeleton` — field ini **ADA di semua 372 `.skl` korpus** (OBSERVED, sisa
byte setelah tulang terakhir):

| sisa byte | jumlah file | tafsir |
|--:|--:|---|
| 0 | — | tidak ada field: **sah** |
| 4 | 340 | panjang 0 (string kosong): sah |
| 14 | 29 | 10 + `"normal.skl"`: muat |
| 25 / 33 / 9267 | 3 | muat |
| 1..3 | — | prefix panjang terpotong: **BROKEN** |
| `length > sisa` | 0 | payload terpotong: **BROKEN** |

`human_man.skl` = 9.253 byte; tulang terakhir selesai di offset 9.239; sisa 14
byte = `0a000000` + `"normal.skl"`.

### 15.8 Bukti visual

`Assets/Editor/NxRigShotMenu.cs` — menu **Nexus → Rig 3D 3 pose (PNG)**.
Kamera depan tetap (0, 0.70, -3.2) LookAt (0, 0.70, 0), FOV 30, 640x800 —
konvensi sama dengan `NxAvatarPreview`. Render ke `RenderTexture` lalu
`ReadPixels` → PNG, jadi aman di batch mode (tanpa `-nographics`).

Tiga pose: `rig_01_bind.png`, `rig_02_idle_public_delay_t400.png`,
`rig_03_run_public_normal_run_t250.png`. Output ke `game/tools/_csc/shots/`
(di luar `Assets/` supaya tidak di-import).

**WHY:** angka saja tidak menangkap part yang **salah tempat** (kepala/ramai
lepas dari tulang) dan tubuh yang **terbalik kiri-kanan** — keduanya lolos di
`MaxVertexDisplacement` maupun `jointBinding`.

### 15.9 Jumlah tes

| file | `[Test]` / `[UnityTest]` |
|---|--:|
| `NxCharacterRigTests.cs` | 27 |
| `NexusE2E.cs` | 11 |
| `NxAvatarRenderTests.cs` | 6 |
| `NxStageTests.cs` (§16, TAHAP 3) | 2 |
| **total PlayMode** | **46** |

Riwayat PlayMode (Unity, apa adanya):

| waktu | total | lulus | gagal | catatan |
|---|--:|--:|--:|---|
| 13:38 | 16 | 11 | 5 | semua di avatar/rig; akar A/B/C belum diperbaiki |
| 13:40 | 27 | 25 | 2 | A, B, C terbukti beres; 2 gagal **di tes**, bukan di rig |
| 13:43 | 28 | 28 | 0 | 15 tes rig lulus; dua `NxAvatarRenderTests` yang dulu gagal sekarang lulus (akarnya §15.3) |
| 13:54 | 30 | 30 | 0 | + tes rasio tepi dan tes tekstur (§15.10, §15.11); console 0 error |
| 13:56 | 30 | 30 | 0 | konfirmasi ulang; perubahan setelahnya hanya komentar |
| 14:01 | 32 | 30 | 2 | kedua kegagalan **di tes**, bukan di `ClipCandidates` — lihat §15.12 |
| 14:05 | 32 | 32 | 0 | kedua tes dibetulkan; console 0 error sebelum tes dijalankan |
| 14:08 | 32 | 32 | 0 | sapuan 624 badan peer: §15.13 dan §15.14 ketemu di sini, bukan di tes |
| 14:26 | 35 | 34 | 1 | + 3 tes §15.13/§15.14; gagal di `RiderDragonDanWindrunnerGryphon` karena memakai klip `public_*` (klip manusia) pada naga — p95 2,01. Bukan cacat rig |
| 14:33 | 36 | 36 | 0 | + `RangkaSenama_AturanMarginTerukur` (25 pasangan, 25/25); klip tes diganti ke klip milik hero. Sapuan 624 badan: 5 tanpa tekstur, 17 melar (turun dari 27), 19 memakai rangka senama — tidak ada regresi baru. Ini gerbang commit |
| 15:20 | 43 | 43 | 0 | + 4 tes BUG-2 sisa 17 (`ClipHewan_VarianKetigaKenalDanMenang`, `TabelAlias_HewanSisaDuaBelasTerpetakan`, `HewanSisaDuaBelas_TidakMelar`, `Play_RangkaNonBaseline_TidakMemainkanKlipGenerik`). Sapuan 624 badan atur Lama vs Baru: melar **21 → 5**, 16 selesai, **0 regresi**, 72 stem pemenang klip berubah. Dari 17 milik peer: **16 selesai** |
| 15:47 | 45 | 45 | 0 | + `PanggungLobby_RigIdleDragDanTaunt` (§16) — lulus, console 0 error. Angka 45 inilah yang membuktikan baris `NxAvatarRenderTests.cs` di tabel atas salah tulis 5 (sebenarnya 6). Tapi peer **juga mengukur panggung di layar dan menemukan 5 cacat → §16.7 |

Kedua kegagalan 13:40: (a) `Bounds.extents` Unity sudah setengah ukuran sehingga
`extents * 0.5f` membagi dua dua kali — pakai `Bounds.min`/`Bounds.max`;
(b) assert `Joint.Length / InfluenceCount` menghasilkan jumlah **vertex** (606),
bukan `JointSlotCount`. Yang salah tesnya, bukan rig-nya.

### 15.10 Rangka bind yang salah: `human_man.skl`, bukan `normal.skl`

Bug ini **lolos dari 15 tes yang ada** dan baru ketemu dari **render**. Gejalanya:
jari `default_hand` memanjang seperti kait saat pose — tangan terlihat benar
"menempel di tempat" (jadi `MaxVertexDisplacement`, `jointBinding`, dan seluruh
assert hierarki tetap hijau), tapi bentuknya melar.

**Akar masalah.** `human_man.skl` dan `normal.skl` punya topologi, nama, urutan,
dan daftar parent/child yang **sama persis** (52 tulang) — hanya translasi 40
tulang yang berbeda. Karena itu semua tes yang memeriksa *jumlah*, *nama*, atau
*parent* tetap lulus dengan rangka yang salah. Yang berbeda hanya **panjang
tulang**, dan tidak ada satu pun tes yang mengukurnya.

Bukti (semua OBSERVED, diukur ulang dari korpus):

| ukuran | `human_man.skl` | `normal.skl` |
|---|--:|--:|
| panjang tulang L Forearm | 17,17 | 19,90 |
| posisi bind L Hand | (45,0; 90,7; 0,6) | (52,6; 99,6; 0,6) |

Pusat vertex tangan (milik MESH, bukan rangka) ada di (56,7; 97,6; 0,5) — lebih
dekat ke `normal.skl` daripada ke `human_man.skl`.

Ketiga klip yang diuji (`public_delay` t400, `public_normal_run` t250,
`human_normal_attack_01` t170) menghasilkan **19,90** — proporsi `normal.skl`.
`human_man.skl` sendiri menunjuk `linkedSkeleton = "normal.skl"`, jadi ini bukan
tebakan: file itu sendiri bilang rangka acuannya yang lain.

**Ukuran baru: rasio panjang tepi pose/bind.** Untuk tiap sisi triangle
( di-dedupe, `bindLen < 1e-4` dilewati karena rasionya tak terdefinisi ):
`|pose_i - pose_j| / |bind_i - bind_j|`. Nilai 1,00 = bentuk terjaga; > 1 = tepi
**melar**. Dipakai **p95, bukan maks**, karena maks `human_body` tetap 5–8,7 di
tepi-tepi sangat pendek (degenerasi) sehingga maks tidak membedakan rangka benar
dari salah — p95 melakukannya.

Hasil pengukuran (Unity, peer 13:49):

| p95 | `default_hand` | `human_body` |
|---|--:|--:|
| `human_man` (SALAH) | 3,91 / 5,82 / 3,92 | 2,19 / 2,16 / 1,99 |
| `normal` (BENAR) | 1,33 / 1,73 / 1,46 | 1,40 / 1,46 / 1,32 |

(kolom = `public_delay` t400 / `public_normal_run` t250 / `human_normal_attack_01` t170)

Ambang yang dipakai tes: `default_hand < 2,0`, `human_body < 1,7`. **1,7 bukan
2,0** karena `attack01` dengan `human_man` bernilai 1,99 dan akan lolos kalau
ambangnya 2,0.

**Catatan batas bawah.** p95 = **1,00 tepat** bukan tanda "tidak diukur" atau
bug: itu artinya tepi benar-benar kaku. Terjadi pada badan `android` di SEMUA
pose — dan di render badannya memang bergerak benar, sebagai bagian-bagian
kaku (armor bersegmen), bukan sebagai satu mesh lunak. Jadi ukuran ini
membedakan "melar" dari "kaku", bukan "rusak" dari "hidup".

**Jaring regresi.** Tes `RasioTepiPoseBind_RangkaBindNormalMenjagaBentuk` tidak
hanya menguji rangka yang benar — ia juga menguji `Assert.Greater(handBad, 2.0f)`
untuk rangka `human_man`. Jadi kalau seseorang mengembalikan stem rangka ke
`human_man`, tesnya langsung **merah**, bukan diam-diam tetap hijau. Inilah
bedanya dengan 15 tes sebelumnya: mereka menguji "rig ini benar", tes ini juga
menguji "tes ini masih bisa menangkap kesalahannya".

**Batas ambang (JUJUR).** `public_defense` t200 pada rangka `normal` = 1,69
(badan) / 1,56 (tangan) — mepet 1,7 padahal proporsinya cocok `normal`. Jadi
ambang 1,7 hanya berlaku untuk tiga klip itu; klip `defense` dan sejenisnya
perlu kalibrasi sendiri sebelum diberi angka.

**Sensus: `normal.skl` MAYORITAS, bukan satu-satunya.** Panjang 12 tulang
lengan/kaki diukur dari key pertama tiap klip:

| hasil | klip |
|---|--:|
| cocok `normal.skl` (selisih < 0,3) | 12.502 |
| cocok `human_man` | 623 |
| proporsi lain | 1.348 |
| tidak punya ke-12 tulang itu | 968 |
| **terukur** | **15.441 dari 17.068** |

(klip sisanya kena batas waktu pengukuran.) Jadi klaim "semua klip korpus
memakai `normal.skl`" yang sempat ditulis **SALAH** — yang benar: **mayoritas
(81%)**. Lima belas klip `public_*` yang menyimpang antara lain
`public_jumpping`, `public_dash_fail_00`, `public_ko_down_bk/_fr`,
`public_ko_stand_bk/_fr`, `public_wound_01_action_fr`,
`wound_02_action_bk/_fr`, `wound_02_action2_bk/_fr`, `wound_05_action_bk/_fr`,
`wound_05_down_bk`, `wound_06_action_bk`. Yang berubah hanyalah **ukuran tubuh**
saat pindah klip — itu belum terbukti bug, jadi **tidak ada kode yang berubah**;
hanya komentarnya yang dibetulkan. Klip hero yang jelas beda proporsi:
`alchemist` (selisih panjang tulang maks ~3,7 **satuan cm**, bukan kali lipat).

**Rangka bind vs stem hero — dua hal berbeda.** `ClipCandidates` memakai stem
**HERO**, jadi mengganti `SkeletonStem` ke `"normal"` saja akan menghasilkan
kandidat `normal_normal_attack_0N` yang tidak ada di korpus. Karena itu API-nya
dipecah: `SkeletonStem` (rangka bind, baseline `"normal"`) dan `HeroStem`
(asal klip, baseline `"human_man"`), dengan overload
`BuildInline(skeletonStem, partStems, heroStem)` dan
`HeroStemOrSkeleton()` sebagai fallback bila heroStem null.

### 15.11 Tekstur korpus dibuang semua karena `isReadable: 0`

Bug kedua yang **tidak tertangkap tes** — ketemu dari render: part bertekstur
(`knight_body`, `bishop_body`) tampil **putih**.

**Akar masalah.** `TextureIsDead` memanggil `Texture2D.GetPixels()`. Seluruh
**1.613 `.png.meta`** di cache korpus punya `isReadable: 0`, jadi `GetPixels()`
melempar `ArgumentException` ("texture data is either not readable") — dan
`catch`-nya mengembalikan **`true`**, yaitu "mati". Akibatnya **semua** tekstur
dibuang, bukan hanya yang benar-benar kosong.

Bukti pembanding: `knight_body` 512x512 dibaca lewat GPU → maxRGB **0,81**,
rata-rata alpha **1,00**; `bishop_body` maxRGB **1,00**. Hanya `default_hand`
yang benar-benar kosong (64x64 hitam-transparan, 110 byte; maxRGB 0, alpha 0).

**Perbaikan.** Baca lewat **GPU**, jangan lewat `GetPixels` langsung:
`Graphics.Blit` ke `RenderTexture` ARGB32 64x64 (bilinear, clamp) → `ReadPixels`
ke `Texture2D` sementara yang readable → sampling → restore `RenderTexture.active`
→ `Release()` + `DestroyImmediate` keduanya di `finally`. Hasil disimpan per
tekstur (`_deadCache`, dengan `ResetTextureCache()`), supaya tidak diulang tiap
build. **`.meta` tidak diubah.**

Aturan penting yang ikut dibetulkan: **gagal baca berarti `false`** (tekstur
tetap dipakai), bukan `true`. Versi lamanya membalikkan arti gagal-baca menjadi
gagal-tulis — satu-satunya alasan semua tekstur hilang.

Tes: `TeksturKorpus_DibacaLewatGpu_TidakDibuangKarenaTidakReadable` —
`knight_body` **wajib** punya `mainTexture`, `default_hand` **wajib** kosong.
`ResetTextureCache()` dipanggil dulu supaya tes tidak mewarisi hasil build
sebelumnya.

**Yang sengaja TIDAK ikut:** palet warna placeholder. `default_hand.png` memang
hitam-transparan dan `.mtl` `hair_01` / `human_face_1` tidak punya `map_Kd`, tapi
**pilihan warnanya keputusan user** — kode ini hanya membetulkan defect-nya
(menyambungkan putih, bukan hitam), bukan mengkurasi paletnya.

### 15.12 Tiga varian penamaan per hero — dan satu ejaan yang terbelah

Bug urutan yang **sama** dengan §15.4, tapi di varian penamaan yang berbeda.
`ClipCandidates` hanya mengenal `<hero>_normal_attack_0N`, padahal korpus punya
**tiga** varian dan yang keduanya jauh lebih banyak:

| pola | stem | contoh |
|---|--:|---|
| `<hero>_normal_attack_0N` | 74 | knight, ninja, zorro, human |
| `<hero>_nor_att_0N` | 256 | alchemist, alice, android, anubis, apostate, arthur |
| `<hero>_normal_att_01` | 2 | lancer, wrestler |

Dari 256 stem `_nor_att_01`, **255 tidak punya** `_normal_attack_01` dan
**240 di antaranya punya 01–03 lengkap**. Jadi sebelum diperbaiki, 255 hero
diam-diam jatuh ke `human_normal_attack_0N` — persis kegagalan yang §15.4
perbaiki untuk varian pertama, hanya varian keduanya tidak pernah dilihat.

Urutan yang dipakai sekarang: `_normal_attack_0N` → `_nor_att_0N` →
`_normal_att_0N` → `human_normal_attack_0N` → (`attack1`) `public_attack_canceal_01`.
Varian lama tetap nomor satu supaya tidak regresi.

**Pemenang per hero** (dihitung dari file yang benar-benar ada, bukan dari nama
pola — hero tidak seragam):

| intent | pemenangnya | hero |
|---|---|---|
| `attack1-3` | `<hero>_nor_att_0N` | alchemist, alice, android, anubis, apostate, arthur |
| `attack1-3` | `<hero>_normal_att_0N` | lancer, wrestler (01-03 lengkap) |
| `attack1-3` | `<hero>_normal_attack_0N` | knight, ninja, zorro |
| `attack1-3` | `human_normal_attack_0N` | human_man (0 klip sendiri) |
| `guard` | `<hero>_defence` | alchemist, alice, anubis, apostate, arthur |
| `guard` | `<hero>_defense` | android, lancer, knight |
| `guard` | `public_defense_loop` | ninja, zorro, wrestler, human_man |

**Ejaan terbelah.** Untuk "defense" korpus memakai dua ejaan sekaligus:

| pola | stem |
|---|--:|
| `<hero>_defence` | 147 |
| `<hero>_defense` | 93 |
| keduanya | 1 (nakoruru) |

`public_defence` **tidak ada** (yang ada `public_defense`, `public_defense_loop`,
`public_defense_normal_wounded`). Karena itu rantai `guard` menyebut
**kedua** ejaan hero: `hero_defense` → `hero_defence` → `public_defense_loop` →
`public_defense` → `public_defense_normal_wounded`. Tanpa itu, 147 hero
kehilangan klip guard-nya sendiri.

**Aturan umum yang sama dipakai untuk gerak.** `_delay` / `_nor_run` /
`_dash_run` / `_jumpping` / `_defense` hero sekarang **depan** klip `public_*`.
WHY, terukur (bukan tebakan): klip hero bukan placeholder —

| klip | versi | durasi | track | event |
|---|--:|--:|--:|---|
| `public_normal_run` | 4001 | 700 ms | 52 | `face_change@0`, `motion_sound@250`, `motion_sound@600` |
| `alchemist_nor_run` | 4000 | 700 ms | 52 | `motion_sound@300`, `motion_sound@650` |
| `public_jumpping` | 4002 | 1200 ms | 50 | `auto_sound@0`, `face_change@0` |
| `alchemist_jumpping` | 4000 | 1200 ms | 52 | — |

Durasi dan jumlah track sebanding; hanya waktu event-nya yang beda.

**Yang membuat reorder ini aman:** `human_man` punya **NOL** klip sendiri
(0 file `<human_man>_*.ani` di korpus), jadi rig baseline tetap jatuh ke
`public_*`. Tidak ada perubahan perilaku untuk baseline — hanya 255+ hero yang
mulai memakai klipnya sendiri.

**JUJUR — jangkauan klip hero TIDAK rata.** `knight` punya `knight_delay` dan
`knight_defense` tapi **tidak** punya `knight_nor_run`; `ninja` dan `zorro`
tidak punya `_defense`/`_defence` sama sekali. Karena itu fallback `public_*`
harus selalu ikut di rantai, bukan diganti.

**Kegagalan tes 14:01 — lagi-lagi salah tesnya, bukan rig-nya.** Run pertama
32 tes: 30 lulus, **2 gagal**, dan kedua kegagalan ada di **tes**, bukan di
`ClipCandidates`:

1. `ClipAttack_TigaVarian` menuntut `cands[0] == <hero>_nor_att_0N`. Padahal
   `cands[0]` **selalu** `<hero>_normal_attack_0N` — itu memang disengaja:
   varian lama harus tetap nomor satu supaya tidak regresi. `_nor_att_0N`
   duduk di indeks 1. Tes yang menuntut posisi yang salah jadi merah pada
   hero yang justru benar.
2. `ClipGuard_DuaEjaan` menuntut **semua** hero menang di `_defence`.
   Kenyataannya `android` punya `_defense`, bukan `_defence`; dan `ninja` /
   `zorro` / `wrestler` tidak punya keduanya, jadi pemenangnya
   `public_defense_loop`.

Pelajarannya sama dengan 13:40: **assert yang menuntut satu bentuk tunggal untuk
korpus yang berkumpulan** akan selalu merah di satu anggota kumpulan.
Perbaikannya bukan melonggarkan assert, tapi **memecah kumpulan itu** — posisi
diuji per indeks (`cands[0]`, `cands[1]`, `cands[2]`) dan **pemenang** diuji
per kelompok hero, dengan helper `Winner(cands)` sebagai satu-satunya tempat
"kandidat pertama yang filenya ada" ditulis.

### 15.13 136 dari 624 badan tanpa tekstur: `map_Kd` kosong, padahal teksturnya ada

**Dilaporkan peer** (`docs/research/bug-rig-2026-12-23.md`, BUG-1): 329 dari 624
badan tampil tanpa tekstur, sementara PlayMode saat itu **32/32 lulus**. Jadi
bug ini livedi antara dua tes yang ada — keduanya menguji `knight_body` dan
`default_hand`, dan keduanya sudah benar.

Peer membaginya empat kelompok dan menyebut kelompok terbesar **B3 (70 badan)**
sumbernya "belum diketahui", dengan pesan eksplisit: *"telusuri dulu, jangan
ditebak."* Dugaannya waktu itu adalah varian nama bernomor (`01`, `_01`, `1`,
`_1`). Tebakan itu **salah arah** — jejaknya ada di file-nya sendiri.

**Yang terukur.** `.mtl` korpus ditulis oleh eksportir Nexus dan setiap satu
mengandung komentar:

    # nexus material for <stem>
    newmtl <stem>
    Ka 1 1 1
    Kd 1 1 1
    Ks 0 0 0
    d 1
    illum 2
    # material txt : <akar-korpus>\extracted\<rs|map>\resource\<material|effect>\<stem>.txt

Baris terakhir itu menunjuk definisi material asli, dan di dalamnya blok
`texture_unit` menyebut teksturnya:

    texture_unit
    {
        texture anubis_jackal.dds
        tex_coord_set 1
        filtering none
        color_blend add current tfactor
        alpha_blend modulate current texture
    }

Sensus Python atas 624 `*_body.glb` (kecuali `drop_*`/`eff_*`):

| jalan | jumlah | catatan |
|---|--:|---|
| `map_Kd` di `.mtl` | **487** | jalur lama, tidak berubah |
| definisi material `.txt` (jalur kedua, BARU) | **136** | `.mtl` tanpa `map_Kd` |
| tanpa keduanya | **1** | `etcmotion_drum_body` |

`etcmotion_drum_body` bukan cacat: `.txt` yang dirujuk adalah blok `info` +
`model` **definisi efek** (emitter partikel), bukan material — jadi memang tidak
punya tekstur diffuse. Artinya 623 dari 624 badan kini bertekstur.

**Peta kelompok peer → jalan resolver.** A (192) semuanya `map_Kd`; B1 (47),
B2 (20), dan B3 (70) semuanya jatuh ke jalur `.txt`. Varian bernomor **bukan**
aturannya: `cn_knight_body01`, `2014santa_body01`, dan `rider_dragon01` ternyata
sudah tertulis di nama yang disebut `.txt`/`map_Kd` itu sendiri, jadi tidak perlu
pencocokan pola sama sekali.

**Yang perlu di-cache.** 263 `.dds` harus dikonversi ke PNG
(`tools/convert_dds_to_png.py`): 211 dulu (kelompok A + varian bernomor), lalu
52 lagi (stem tekstur yang baru ketemu lewat jalur `.txt`). Cache
`Assets/NexusCache/ls-assets` naik **1.613 → 1.876**. Dekoder: DXT1 228,
DXT5 28, DXT3 7; satu file (`npc_boarman_body.dds`, header `dwSize = 24` bukan
124) gagal di Pillow dan jatuh ke decoder manual — tetap tertulis.

**Kode.**

| tempat | perubahan |
|---|---|
| `NxGltfMesh.ReadMtlTexture(glbPath, out source)` | dua jalur, berurutan; `map_Kd` menang |
| `NxGltfMesh.Result.TextureSource` | BARU: `"map_kd"` / `"material_txt"` / null |
| `NxAssetLoader.MaterialTxtFor(name)` | BARU: probe `extracted/{rs,map}/resource/{material,effect}` |
| `NxCharacterRig.Part.TexStem` / `.TexSource` / `.Textured` | BARU |
| `NxCharacterRig.Diagnostics()` | part tanpa tekstur kini menyebut **sebabnya** |

Dua keputusan yang perlu dicatat karena bukan bukti keras:

1. **Path di komentar itu absolut** dan ter-bake saat ekspor. Kode memakainya
   lebih dulu, lalu jatuh ke `MaterialTxtFor` (relatif ke `LS_RESEARCH_PATH`)
   bila filenya tidak ada — jadi korpus boleh pindah drive.
2. **Beberapa `.txt` memuat BEBERAPA blok material.** Terobservasi
   `changeon_dragon_body.txt`: empat blok (`changeon_body`, `changeon_weapon`,
   `changeon_cloak`, `changeon_weapon_machine`). Aturan yang dipakai: **blok
   pertama**, dengan preferensi ke nama yang PNG-nya sudah ter-cache. Untuk
   seluruh 136 badan itu kebetulan menghasilkan tekstur yang ada di cache, tapi
   **belum diuji terhadap render** — kalau ada badan yang salah tekstur, ini
   tempat pertamanya.

**Uji ulang peer 14:26: 329 → 8 tanpa tekstur. Tiga cacat kecil ikut ketemu di
situ, dan ketiganya sudah dibetulkan:**

1. **Syarat alpha di `TextureIsDead` salah.** Ia membuang tekstur bila
   `sumAlpha / n < 0,05`, padahal alpha rendah bukan berarti kosong:
   `npc_d02_firewisp` (maxRGB 0,94, alpha 0,03), `npc_firedragon_jr`
   (1,00 / 0,04), dan `samurai_ex1` (0,87 / 0,00) dibuang padahal berisi gambar.
   Syarat alpha dibuang; tinggal `maxRGB < 0,08`. `default_hand` tetap mati
   karena maxRGB = 0, bukan karena alpha. Diverifikasi ulang di Python atas 624
   badan: **619 bertekstur, 5 tanpa tekstur** — persis 8 − 3.
   *Efek samping yang belum diukur:* tekstur `maxRGB` tinggi tapi alpha hampir nol
   (`arabian_body_01`, `face_1_hw`, `hair_29_1`) kini dipakai. Pada shader
   `Nexus/AvatarUnlit` yang mengalikan `tex2D * _Color`, alpha nol berarti part
   nyaris tak terlihat. Belum ada contoh rusak — dicatat, belum dibuktikan.
   **TERTUTUP 14:33:** peer memastikan `Nexus/AvatarUnlit` **opaque**
   (`RenderType Opaque`, `Queue Geometry`, tanpa `Blend`, tanpa clip), jadi alpha
   memang tidak pernah dipakai saat render. Kekhawatiran itu gugur.
2. **`"texture_unit"` lolos `StartsWith("texture")`.** `"texture_unit".Substring(7)`
   menghasilkan `"_" + "unit"`, jadi stem `_unit`. Sekarang diminta karakter ke-8
   berupa spasi atau tab. Saat ini tertutup karena nama lain selalu ditemukan,
   tapi `Diagnostics()` memang akan melaporkan `_unit` bila PNG-nya belum ada.
3. **Lima badan yang tersisa memang wajar:** `crow_dummy_body` → `00.png` (hitam),
   `custom_body` → `default_hand` (hitam), `etcmotion_drum_body` (tidak ada
   tekstur sama sekali), `hades_sd_dummy_body`, `outboxer_dummy_body` (hitam).

**113 dari 624 badan menyebut LEBIH DARI SATU tekstur** di definisi materialnya
(dihitung ulang; contoh `barbarian_body01`, `barbarian_skin`,
`barbarian_body02`). Rig memasang nama pertama ke **seluruh** mesh, jadi bagian
kulit bisa salah gambar. Belum ada contoh rusak yang ditemukan — **dicatat saja,
belum dibetulkan.**

**TERTUTUP 14:33 (sapuan peer):** 329 → 8 → **5** badan tanpa tekstur, persis
seperti prediksi Python (`crow_dummy_body`, `custom_body`, `etcmotion_drum_body`,
`hades_sd_dummy_body`, `outboxer_dummy_body`). 619 dari 624 bertekstur.

### 15.14 21 badan melar: `normal.skl` bukan rangka untuk hewan

**Dilaporkan peer** (BUG-2, dengan angka): 21 dari 624 badan punya p95 rasio
tepi pose/bind `> 2,0` saat dirangkai dengan `normal.skl`, semuanya hewan,
monster, atau dummy. Yang terukur dan langsung diperbaiki:

| badan | `normal.skl` | `.skl` senama |
|---|--:|--:|
| rider_dragon | 7,52 | **1,29** |
| windrunner_gryphon | 5,85 | **1,53** |
| demonthief_demon | 2,06 | **1,67** |
| bullfight_cow | 6,89 | **2,38** |
| anubis_jackal | 15,65 | **4,04** |
| galford_puppy | 17,48 | **3,92** |

Sensus `.skl`: **482** berkas di korpus; **31 dari 624** badan punya yang senama
setelah sufiks `_body` dilepas. Yang TIDAK ada: `human_body.skl` dan
`human.skl` — jadi rig baseline tetap jatuh ke `normal`, dan itu memang yang
dikehendaki.

**"Senama" berarti stem HERO, bukan stem `.glb` utuh.** Yang ada di korpus
adalah `rider_dragon.skl`, bukan `rider_dragon_body.skl`. `ResolveSkeletonStem`
mencoba kedua bentuk (hero dulu), lalu `normal`.

**Kode.** `NxCharacterRig.ResolveSkeletonStem(partStem)` (statis),
`AutoSkeletonFor(partStems)` (statis), konstanta `AutoSkeleton` = `"auto"` dan
`DefaultSkeletonStem` = `"normal"`; `BuildInline(null | "" | "auto", …)` = mode
auto. **Pemanggil lama yang mengirim `"normal"` eksplisit tidak berubah** —
sapuan harus memakai auto baru melihat perbedaannya.

**"ADA" SAJA TIDAK CUKUP — dan ini regresi yang ketemu oleh peer, bukan oleh saya.**
Kriteria peer adalah *"603 badan yang sudah benar tidak berubah."* Sapuan 624 badan
setelah aturan pertama: tanpa tekstur **329 → 8** (beres), tapi badan melar
**21 → 27** (NAIK). Dari 31 badan ber-`.skl` senama: 14 membaik atau setara,
6 tidak berubah (kaku), **11 memburuk** — developer_k, druid_bear, gargoyle,
giant_change (ringan), npc_babybear, npc_boarman, npc_d04_repairman,
npc_firedragon_jr, npc_goblin_acolyte, npc_monkey, werewolf.
Contohnya: developer_k p95 1,31 → 4,65; druid_bear 1,10 → 3,72;
gargoyle 1,22 → 4,07; npc_babybear 1,36 → 5,91.

**Pembeda yang akhirnya dipakai (diuji peer di Python, 25 badan):**

    Dist(senama) < 0,9 x Dist(normal)

`Dist` = rerata **berbobot** jarak vertex bind ke pangkal tulang yang
memengaruhinya (cm, ruang root `.skl`). Aturan ini benar untuk **25 dari 25**
badan yang hasilnya berbeda (14 harus senama, 11 harus normal); tanpa margin
hanya 24/25 — `npc_goblin_acolyte` 22,7 vs 23,3, senama sedikit lebih dekat
tapi p95-nya lebih buruk. Paling mepet: `demonthief_demon` 14,5 vs 18,3
= rasio 0,79. **Jumlah tulang bukan pembeda**: `poseidon_seagolem` dan
`witchdoctor_golem` sama-sama 52 tulang, tapi keduanya membaik.

**Kode.** `NxCharacterRig.MeasureFit(partStem, skeletonStem)` → `SkelFit
{ Dist, Miss, Weight, Vertices }`, dimemo per pasangan `stem|stem`
(`ResetFitCache()`). Matriks bind-nya dari `BindWorldMatrix(skel)` — rantai
`world[i] = world[parent] * TRS(Translation, Rotation)` dari `.skl`, bukan dari
Transform live, sehingga pengukuran bisa dilakukan **sebelum** rig dibangun.
Bobot yang dipakai `WEIGHTS_0` **mentah** (belum dinormalisasi), sama dengan
skrip Python peer. `ResolveSkeletonStem` memanggilnya untuk kedua rangka dan
memakai senama hanya bila margin terpenuhi; kalau part tidak terukur (rigid /
`.glb` gagal dibuka) ia mengikuti nama, dan itu dicatat sebagai belum terukur.

Diuji di C# oleh `RangkaSenama_AturanMarginTerukur`: 25 pasangan, masing-masing
mencatat jarak kedua rangka, rasio, dan fraksi bobot yang hilang.

**Prediksi sapuan (Python, dijalankan atas SELURUH 31, bukan cuma 25):**

| hasil | jumlah | badan |
|---|--:|---|
| pakai `.skl` senama | **18** | 14 yang diuji peer + `automaton_weapon_machine` (x0,57), `changeon_dragon` (x0,66), `metal_cap_dummy` (x0,21), `npc_d02_firewisp` (x0,15) |
| tetap `normal` | **12** | 11 yang memburuk + `earthmage_golem` (x1,34) |
| ikut nama (rigid) | **1** | `genesis_sd_canon_body` — `.glb` tanpa `JOINTS_0`, tidak terukur |

Total "pakai `.skl` senama" = **19 dari 31**. `npc_goblin_acolyte` x0,98 — tepat
di atas ambang, jadi `normal`; satu-satunya yang mepet.

**JUJUR, satu selisih antara dua berkas peer.** `fit.py` mencetak aturan yang
*berbeda* dari yang diuji: ia memakai `Miss` (coverage tulang) sebagai kriteria
utama dan jarak hanya pemecah seri — dan itu memilih `npc_goblin_acolyte`
sebagai *sendiri* (24/25). Yang diterapkan di sini adalah aturan margin pada
jarak (25/25). Selisihnya tepat satu badan itu.

Alat ukurnya: menu **Nexus &gt; Verifikasi 624 Badan (Tekstur + Rangka)**
(`NxRigProbeMenu.SweepBodies`), atau
`Unity -batchmode -quit -projectPath game -executeMethod Nexus.NxRigProbeMenu.SweepBodies`.
Sapuan itu memakai `AutoSkeleton` dan mencetak, per badan: rangka bind yang
dipilih, stem tekstur, sumbernya, ada/tidaknya tekstur — plus, untuk setiap
kandidat `.skl` senama, `jarak normal=… sendiri=… (x…)` dan penanda
`[senama ADA tapi ditolak]`, jadi keputusan bisa diperiksa dan bukan cuma
dipercaya.

**Hasil sapuan nyata (peer, 14:33) — ini yang mengesahkan aturan, bukan prediksi:**

| yang diukur | prediksi saya | nyata | cocok |
|---|--:|--:|---|
| PlayMode | 36 | **36/36/0** | ya |
| badan tanpa tekstur | 5 | **5** | ya |
| badan melar | — | **17** (dari 27) | turun |
| pakai `.skl` senama | 19 | **19** | ya (total) |
| ditolak | 12 | **12** | ya |

Dua catatan jujur dari perbandingan ini.

*Pertama*, **17 melar semuanya bagian dari 21 awal** — jadi aturan margin
tidak menimbulkan cacat baru; ia hanya memindahkan 10 dari 27 ke 17.
*Kedua*, komposisi 19 itu **berbeda** dari prediksi saya walau totalnya sama.
Saya memprediksi 18 terukur + 1 ikut nama; peer melaporkan **14 + 5 badan kaku**
(`automaton_weapon_machine`, `changeon_dragon`, `genesis_sd_canon`,
`metal_cap_dummy`, `npc_d02_firewisp`) yang p95-nya **1,00 dengan kedua rangka**.
Keduanya bisa benar sekaligus: `Dist` (jarak vertex bind ke pangkal tulang)
tetap bisa jauh lebih kecil pada `.skl` senama untuk badan yang memang tidak
deformasi, sementara rasio tepi `p95` secara definisi 1,00 pada badan kaku —
tidak ada regangan yang bisa diukur, jadi pilihan rangka tidak mengubah apa pun
di sana. Yang berubah hanya **labelnya**, bukan hasilnya.

**Yang peer tegaskan (menjawab tiga pertanyaan saya):**
- Aturan yang dipakai memang **margin 0,9 pada jarak**; `fit.py` masih memakai
  aturan lama dan **tidak perlu diikuti** (lihat kotak "JUJUR" di atas).
- Syarat alpha yang saya buang (§15.13 butir 1) **tidak ber_efek samping**:
  `Nexus/AvatarUnlit` opaque — `RenderType Opaque`, `Queue Geometry`, tanpa
  `Blend` dan tanpa clip — jadi alpha memang tidak dipakai saat render.
- `WEIGHTS_0` mentah vs ternormalisasi: pilihan rangka **cocok 25/25**, tidak ada
  pilihan aneh. Kebhawatiran di butir 9 §15.15 jadi tertutup.

**Sisa BUG-2 = 17 badan**, tiga kelompok, semuanya hewan/monster (bukan badan
hero manusia) sehingga prioritasnya keputusan user:

| kelompok | jumlah | sebab | contoh terukur |
|---|--:|---|---|
| **A** | 10 | sudah memakai `.skl` sendiri, tapi `ClipCandidates` memberi **klip manusia** ke rangka hewan karena nama klip tidak cocok pola | `anubis_jackal`: klipnya sendiri `delay` = 1,20; `public_dash_run` = **4,04** |
| **B** | 7 | **tidak ada `.skl` senama** sama sekali | lihat tabel di bawah |
| **C** | — | klip ada di korpus tapi **tidak dikenali** `ClipCandidates` | `parkilpyo_fox_run`, `parkilpyo_fox_att_01_big`, `lichking_dragon_att`, `npc_plaza_01_boss_bear_delay` |

Pasangan yang diukur peer untuk kelompok B (p95 `idle` dengan `normal.skl` →
dengan kandidat):

    lichking_dragon                  + "Bip01 lichking_dragon"    2,45 -> 1,01
    parkilpyo_fox                    + anubis_jackal             15,65 -> 1,20
    npc_gargoyle                     + gargoyle                   2,27 -> 1,54   (run 1,82, attack 1,68)
    npc_plaza_01_boss_bear_a/b/c     + npc_plaza_01_boss_bear     2,94 -> 2,12
    fenrir_wolf                      + anubis_jackal              8,19 -> 3,34   (masih melar: klip manusia)

Saran peer: **tabel alias eksplisit** untuk 7 badan itu, bukan pencarian otomatis
— dan itu masuk akal karena lima dari enam di atas bukan stem yang senama, tapi
stem lain yang sama bentuknya.

**TERTUTUP 15:20 — sapuan kedua, 17 → 5.** Usulan peer dipakai semuanya, plus satu
varian penamaan keempat yang belum disebut siapa pun. Diukur ulang atas **seluruh 624
badan**, atur Lama vs atur Baru pada run yang sama (p95 maksimum atas enam
maksud, t = 170 ms):

| | Lama | Baru |
|---|--:|--:|
| badan melar (p95 > 2,0) | 21 | **5** |
| selesai | — | **16** |
| regresi baru | — | **0** |
| tetap lulus | — | 605 |
| pemenang klip berubah | — | 72 stem |

Angka 21 (bukan 17) karena sapuan saya mengukur **maksimum atas enam maksud** dan
memasukkan `npc_plaza_01_boss_bear` (tanpa `_a/_b/_c`) serta empat
`npc_goblin_acolyte*` yang tidak ada di daftar peer. Dari **17 milik peer, 16
selesai**; sisanya satu: `witchdoctor_golem`.

Yang dikerjakan (semua terukur, bukan ditiru dari `#SKELETON`):

1. **Varian penamaan keempat di `ClipCandidates`** — `<hero>_normal_run` (38 stem:
   knight, zorro, wrestler, lancer, arthur, assassin, …), `<hero>_run` (7),
   `<hero>_move` (8), `<hero>_att` (5), `<hero>_att_0N` (6–10),
   `<hero>_att_0N_big` / `_att_small` (1 = parkilpyo_fox). `<hero>_normal_dash_run`
   = 0 stem, jadi **tidak** ditambahkan. Tidak ada stem yang punya `_nor_run` dan
   `_normal_run` sekaligus, jadi urutan tidak berpengaruh.
2. **Saran 3 di `Play`** — rangka non-baseline MELEWATI klip `public_*`/`human_*`;
   kalau tidak ada klip milik hero, dimainkan `<hero>_delay` (pose diam); kalau itu
   pun tidak ada, tidak ada klip sama sekali (pose bind). Rig baseline tidak
   tersentuh.
3. **Tabel alias rangka** (7 baris, kelompok B) dan **tabel alias klip** (9 baris).
   Keduanya tabel tulis-tangan, bukan pencarian.

Kenapa tabel, bukan `#SKELETON` korpus: diukur atas 111 badan yang `#SKELETON`-nya
beda dengan nama sendirinya — `#SKELETON` menang **34**, `normal.skl` menang
**65**, seri 12. Sebagai sumber utama ia merusakan mayoritas. Pencarian "stem induk
terpanjang yang punya ≥ 3 klip" juga gagal: `npc_gargoyle` → `"npc"` (610 klip),
`cn_knight` → `"cn"` (20 klip). Enam dari tujuh baris alias rangka **sama** dengan
`#SKELETON` korpus; ketujuhnya (`fenrir_wolf`) ikut korpus setelah diukur ulang.

| badan | rangka | stem klip | p95 lama → baru |
|---|---|---|--:|
| fenrir_wolf | `galford_puppy` | `changeon_wolf` | 10,20 → **1,26** |
| ganesha_elephant | `ganesha_elephant` | `ganesha_ad_elephant` | 2,31 → **1,19** |
| parkilpyo_fox | `anubis_jackal` | (miliknya) | 15,65 → **1,85** |
| pve_towerguard_c | (miliknya) | `npc_d01_towerguard_c` | 7,27 → **1,17** |
| npc_plaza_01_boss_bear_a/b/c | `npc_plaza_01_boss_bear` | (stem itu) | 4,00 → **1,22** |
| npc_gargoyle | `gargoyle` | `gargoyle` | 3,14 → **1,70** |
| lichking_dragon | `Bip01 lichking_dragon` | (miliknya) | 2,45 → **1,01** |
| anubis_jackal | (miliknya) | (miliknya) | 4,12 → **1,38** |
| azazel_devil | (miliknya) | (miliknya) | 2,31 → **1,40** |
| bullfight_cow | (miliknya) | (miliknya) | 2,46 → **1,60** |
| galford_puppy | (miliknya) | (miliknya) | 4,42 → **1,80** |
| poseidon_seagolem | (miliknya) | (miliknya) | 2,23 → **1,52** |
| npc_d02_flameheart | (miliknya) | (miliknya) | 3,05 → **1,24** |
| npc_plaza_01_boss_bear | (miliknya) | (stem itu) | 2,47 → **1,22** |

`fenrir_wolf` adalah contoh kenapa tabel harus diukur, bukan ditiru: korpus
menyebut `galford_puppy.skl` untuk `fenrir_wolf` **dan** untuk `changeon_wolf`, dan
pasangan (galford_puppy, klip `changeon_wolf`) memberi 1,26 — sementara
anubis_jackal + `changeon_wolf` 1,55 dan anubis_jackal + klip `fenrir` 3,17.
`ganesha_elephant` nama klipnya terbalik di korpus (infix set di tengah):
`ganesha_ad_elephant_*` 1,19 versus `ganesha_*` 2,09.

**Yang MASIH melar (5), dengan alasannya:**

| badan | p95 | sebab |
|---|--:|---|
| witchdoctor_golem | 2,57 | tidak ada sumber klip yang lulus. Semua alternatif terukur lebih buruk (`witchdoctor_body_dummy` 7,64; `earthmage_golem` 6,03; `poseidon_seagolem` 5,60). Varian pose-diam `witchdoctor_asd` memberi 2,23 tapi menghilangkan animasi sepenuhnya |
| npc_goblin_acolyte (+ `_b`, `_green`, `_purple`) | 2,03 | rangka senama **ditolak aturan margin** (jarak 22,7 vs 23,3 = 0,98), dan keempatnya punya NOL klip sendiri — memakai rangka senama justru menjadikan mereka patung. 2,03 berasal dari `human_normal_attack_02` |

Keempat `npc_goblin_acolyte` itu **bukan** bagian dari 17 peer; mereka sudah melar
sejak awal dan p95-nya tidak berubah sama sekali (2,03 → 2,03).

**Tes (4 baru, PlayMode 43/43 hijau):**
`ClipHewan_VarianKetigaKenalDanMenang`, `TabelAlias_HewanSisaDuaBelasTerpetakan`,
`HewanSisaDuaBelas_TidakMelar` (17 badan × 6 maksud, p95 ≤ 2,0), dan
`Play_RangkaNonBaseline_TidakMemainkanKlipGenerik` (plus kebalikannya: baseline
tetap memakai `public_normal_run`).

### 15.15 Yang masih menggantung (JUJUR)

1. **`MaxVertexDisplacement` belum punya angka tercetak** di log — menu probe dan
   tes sudah ada, output runtime masih menunggu Unity.
2. **Rig di dalam pertandingan belum diuji** — belum ada kode game yang memakai
   `NxCharacterRig` (itu Tahap 3–5).
3. **Hero yang sudah dirender baru lima** (`alchemist`, `knight`, `android`,
   `lancer`, `ninja`) plus `human_man`/`human_body` sebagai baseline. Sensus
   §15.12 soal NAMA file berlaku ke seluruh korpus, tapi **bentuknya** baru
   diverifikasi untuk lima itu.
4. **39 dari 657 `*_body.glb` TANPA skin** (OBSERVED, saya hitung ulang dari
   `.gltf`: 618 punya `skins[].joints`, 39 tidak). Awalan stem-nya: `drop_*` 21,
   `eff_*` 12, dan sisanya `deathknight_ske_body`, `etcmotion_*`, `genesis_*`,
   `reddragon_*`, `santa_*`, `scathach_*`. Sebagian besar bukan badan karakter
   (`drop_` = kostum acara, `eff_` = efek), jadi kemungkinannya bukan bug —
   TAPI kalau salah satu dipakai sebagai badan karakter, ia **tidak akan ikut
   tulang** sama sekali. `deathknight_ske_body` yang paling mungkin begitu.
   Belum ada keputusan: jangan dipaksa berskin tanpa bukti.
5. **5 badan masih melar** (§15.14,"TERTUTUP 15:20"). Turun dari 17. `witchdoctor_golem`
   (2,57) tidak punya sumber klip yang lulus — semua alternatif terukur lebih buruk.
   Empat `npc_goblin_acolyte*` (2,03) bukan bagian dari 17 peer: rangka senama mereka
   ditolak aturan margin dan mereka tidak punya klip sendiri, jadi pilihan yang ada
   hanyalah melar sedikit dengan animasi atau jadi patung. **Keputusan user.**
6. **113 dari 624 badan multi-tekstur belum diperiksa per bagian** — lihat butir
   berikutnya; rig memasang tekstur pertama ke seluruh mesh.
7. **"Blok material pertama" separuh terverifikasi.** Peer me-render
   `changeon_dragon` dan pasangan `changeon_dragon` → `changeon_body` **cocok di
   gambar**, plus `barbarian`, `2014santa`, `crow`, `rider_dragon`,
   `windrunner_gryphon`. Tapi **113 dari 624** badan menyebut lebih dari satu
   tekstur dan rig memasang yang pertama ke seluruh mesh — bagian kulit bisa
   salah gambar, dan belum ada satu pun dari 113 itu yang diperiksa per bagian.
8. **Sebagian besar PNG hasil konversi belum pernah dirender.** Cache naik
   1.613 → 1.876; yang terverifikasi visual baru `knight_body`, `human_face_1`,
   `hair_01`, `default_hand`, `alchemist`, `android`, `lancer`, `ninja`, lalu
   `rider_dragon`, `windrunner_gryphon`, `changeon_dragon`, `barbarian`,
   `2014santa`, `crow`. Sisanya (± 250) baru terverifikasi lewat sapuan.
9. **`objectTm` UNINTERPRETED** (lanjut §14.9).
10. **Heuristik follow-bone INFERRED** (lanjut §14.9).
11. ~~**`NxCharacterRig` belum dipakai siapa pun**~~ — **TERTUTUP §16**: Tahap 3
    memasang nya di lobby utama lewat `NxAvatarPreview.ShowHero`. Yang MASIH benar:
    rig belum dipakai di dalam pertandingan (Tahap 5). (lanjut §14.9)

**TERTUTUP sejak 14:33** (dulu butir 1, 9, 12 — dicatat supaya jejaknya ada):

- **Angka PlayMode 36 tes** sudah tercetak: **36/36/0** (§15.9, baris 14:33).
  Kegagalan 14:26 memang di tes (klip manusia pada naga), bukan di rig.
- **Aturan margin 0,9 sudah diuji di Unity**, bukan cuma Python:
  `RangkaSenama_AturanMarginTerukur` 25/25, dan peer mengonfirmasi itu aturan
  yang dimaksud (`fit.py` yang lama dibuang). soal `WEIGHTS_0` mentah vs
  ternormalisasi juga tertutup — pilihan rangka cocok 25/25.
- **Syarat alpha yang dibuang terbukti tidak ber_efek samping**: `Nexus/AvatarUnlit`
  opaque (`RenderType Opaque`, `Queue Geometry`, tanpa `Blend`/clip), jadi alpha
  memang tidak dipakai saat render. Kekhawatiran "part nyaris tak terlihat" gugur.

---

## 16. TAHAP 3 a684 — Panggung 3D karakter utama di Lobby Utama (2026-12-23)

**Status: kode selesai, `check.sh` 4/4 assembly 0 error. PlayMode 45/45 lulus +
pengukuran layar 1470×668 oleh peer (§16.7), lalu lima cacat itu diperbaiki —
perbaikan itu BELUM dijalankan ulang. Yang ditampilkan sekarang AVATAR pemain
(keputusan user), bukan hero (§16.3).

### 16.1 Tuntutan a684 TAHAP 3, dan apa yang sudah selesai sebelumnya

Poin 1 a684 TAHAP 3, verbatim:

> "Tampilkan panggung 3D live karakter utama pemain (memutar animasi `idle`, bisa
> diputar dengan drag mouse, dan ada tombol tes `Taunt`) di layar Lobby Utama
> (seperti main hub Roblox / brawler lobby), sehingga pemain langsung melihat
> karakter andalannya setiap masuk game."

Dua poin lain TAHAP 3 **sudah selesai** sebelum pekerjaan ini dimulai, jadi yang
dibangun di §16 ini hanya poin 1:

- **Poin 2 — hapus data ranked dummy.** `FillLadder()`
  (`NexusLobbyController.cs:605`) sudah membaca `b.RankTier`, `b.Wins`, `b.Losses`,
  `b.WinRate`, `b.Kda`, `b.Kills/Deaths/Assists`, dan `BuildGraph(MatchRow[])`
  (`:730`) membangun grafik dari baris pertandingan nyata. Grep
  `2026-11-16|2026-12-19|KDA 15` di `Assets/NexusUI` = **0 hit**: `Conqueror`,
  `100%`, `KDA 15.00`, dan rentang tanggal itu memang sudah tidak ada. Yang masih
  hardcoded di `BuildGraph` (`AddTierLabel("Conqueror", 1900f)`, dst) adalah SKALA
  tier, bukan data pemain.
- **Poin 3 — bug visual Shop.** Dikerjakan peer (STATUS 15:20: S-1, S-2, H-1..H-4,
  K-1..K-3, K-6, G-1..G-3, Q-1..Q-3, plus perbaikan V-flip `NxGltfMesh`). Sisa
  **S-3** (isi slider `BuildFeatured()`) dan **K-4** (± 118 item yang tampak bukan benda pakai) menunggu keputusan user.

### 16.2 Instance `NxAvatarPreview` KEDUA — kenapa tidak pakai yang lama

`NexusLobbyController` sudah punya SATU instance `NxAvatarPreview`: panel DIPAKAI
di Inventory **dan** overlay Quick Preview memakainya bersama (`_avatarKey`
sengaja dipakai berdua). Panggung lobby terlihat sepanjang waktu, halaman itu
hanya sesekali — satu RT untuk ketiganya berarti saling menimpa tiap frame.

Yang membuat "satu instance, pindah `backgroundImage` saja" tidak cukup:
`PreviewOrigin` (`0,-2000,0`) dan layer preview dulu **statis**. OBSERVED dari
`ProjectSettings/TagManager.asset`: layer **8 = `UIFX`** (Default 0,
TransparentFX 1, Ignore Raycast 2, — 3, Water 4, UI 5, — 6, — 7, UIFX 8, 9–30
kosong), dan `NameToLayer("UIFX")` mengembalikan 8, jadi SEMUA instance memakai layer
yang sama sementara kameranya `cullingMask = 1 << _layer`. Dua holder pada
origin **dan** layer yang sama akan saling terlihat di kamera masing-masing.

Karena itu tiga anggota baru di `NxAvatarPreview`, semuanya **harus diset sebelum
`Ensure()`** (holder + kamera dibangun sekali di sana):

| anggota | default (= perilaku lama) | panggung lobby |
|---|---|---|
| `Origin` | `PreviewOrigin` = (0, -2000, 0) | (0, -3000, 0) |
| `LayerIndex` | -1 → layer `UIFX` (8) | 30 (kosong; dipilih sekali, lalu tetap) |
| `Spin` | true — holder berputar sendiri | **false** — yaw dikendalikan drag |
| `ClearColor` | `(0.055, 0.065, 0.085, 1)` — gelap solid | alpha **0** (§16.7 #4) |
| `FrameHeadroom` | `1f` = perilaku lama | `1.30f` (§16.7 #5) |

Setiap pemakaian `PreviewOrigin` di dalam `Ensure` / `Show` / `ShowHero` /
`ShowLook` diganti ke `Origin`. Instance lama tidak berubah perilaku (default-nya
identik dengan yang lama), dan `ShowLook` / `_props` / `_pet` milik peer utuh.

Empat anggota lagi, khusus panggung: `DragYaw(float)`, `ResetYaw()`,
`ClipName` (stem klip yang sedang dimainkan), dan `Play(string intent)` (jalur
pendek ke `NxCharacterRig.Play`). `LateUpdate` menjadi
`if (Spin) _yaw += Time.deltaTime * 24f;`.

**Kedua baris terakhir itu ditulis untuk `ShowHero`. Setelah user memutuskan avatar
(§16.3) panggung lewat `ShowLook`, jadi `ClearColor` dan `FrameHeadroom` harus
dipakai di DUA jalur bingkai.** `ShowLook` membingkai dari `top` yang di-clamp
1.72–2.05 (sengaja: topi, sayap, dan peliharaan besar tidak boleh mengecilkan
avatar), `ShowHero` dari `LiveBounds(..., weapon)`. Keduanya sekarang mengalikan
`FrameHeadroom` setelah clamp/bounds, lalu lewat `Frame(look, dist)` yang sama.

### 16.3 "Karakter utama" = AVATAR pemain (keputusan user); rantai hero tetap tercatat

**Keputusan user 2026-12-23: panggung lobby menampilkan AVATAR pemain**, yaitu
`NxAvatarPreview.ShowLook(b.MyLook())` — kosmetik terpasang + warna + peliharaan +
pajangan + latar. Sumber yang sama dengan panel Kosmetik di Inventory, jadi panggung
dan panel itu tidak pernah berbeda. Fallback bila avatar gagal dirakit: foto avatar
device (`NexusAvatarStore`), lalu portrait hero utama (`StageFallback`).

Rantai hero di bawah ini **tidak dibuang** — ia masih dipakai (a) oleh `StageFallback`
untuk portrait, (b) oleh Match Room, dan (c) karena menjelaskan hero mana yang turun
ke arena. Rantainya terukur, bukan asumsi:

1. `NexusLobbyController.HeroDeck.cs:91` — teks petunjuk yang sudah ada:
   *"Slot 1 = hero awal di layar Pilih Hero."*
2. `NexusBackend.Loadout.cs:38` — `NexusDeck.Heroes = r.heroDeck` dari backend.
3. `NxHeroes.SetDeck(f, c, firstHeroId)` (`NxHeroes.cs:52`) — `Deck[0] = firstHeroId`
   **dan** `c->HeroId = firstHeroId`.
4. `NxCombatSystem.NewFighter` (`:45`) — pemain baru diisi `NxHeroes.At(f, 0)`.

Jadi `Loadout.heroDeck[0]` memang hero yang turun ke arena. `StageHero()`
(`NexusLobbyController.Stage.cs`) mengambilnya lewat `b.HeroDef(...)`; fallback-nya
hero pertama yang dimiliki — aturan yang sama dengan panel DIPAKAI di Inventory
(`_avatarHeroId == -1` → `heroes[0]`), jadi lobby, Inventory, dan kartu tidak pernah
berbeda. Rakitan badannya lewat `ShowHeroModel` → `NxAvatarPreview.ShowHero` →
`NxHeroAssembly.Parts` — jalur yang sama dengan kartu dan pratinjau.

**Konsekuensi yang harus dijaga.** docs/39 bilang *"Match TIDAK memakai
`NxAvatarLook`: di arena hanya hero + gear"*. Jadi avatar di lobby dan hero di arena
adalah **dua keputusan berbeda, bukan inkonsistensi** — lobby adalah ruang santai
(hipotesis peer: kosmetik pemain terlihat di area santai), arena adalah match.
Kalau nanti match ikut memakai avatar, docs/39 yang harus berubah, bukan kode ini.

**Nama di bawah panggung** sekarang `b.DisplayName` (nama pemain), bukan nama hero.
Catatan di bawahnya = jumlah slot kosmetik yang benar-benar terpasang
(`look.BySlot.Count`), bukan jumlah yang dimiliki.

### 16.4 Drag & Taunt: tiga API UI Toolkit yang tidak ada di 2022.3

Semua OBSERVED dari `UnityEngine.UIElementsModule.xml` + `.dll` Unity 2022.3.62f1,
bukan dari ingatan:

| yang diharapkan | yang ada | akibat |
|---|---|---|
| `MouseDragEvent` | **tidak ada** — daftar `Mouse*` hanya MouseButton, MouseCaptureController, MouseCaptureEvent(Base), MouseCaptureOutEvent, MouseDownEvent, MouseEnterEvent, MouseEnterWindowEvent, MouseEventBase, MouseLeaveEvent, MouseLeaveWindowEvent, MouseManipulator, MouseMoveEvent, MouseOutEvent, MouseOverEvent, MouseUpEvent | drag = `MouseMoveEvent` |
| `MouseMoveEvent.delta` | **tidak ada** — yang ada `.mouseDelta` (`IMouseEvent`); `.deltaPosition` ada di `PointerEventBase` (type lain) | pakai `e.mouseDelta.x` |
| `VisualElement.UncaptureMouse` | **tidak ada** — `CaptureMouse` ada di `VisualElement`, `ReleaseMouse` ada di `MouseCaptureController` | lepas tangkap tidak eksplisit |

Solusi lepas-tangkap: `VisualElement.CaptureMouse()` ADA di 2022.3, tetapi
**capture tidak lepas sendiri sesudah `MouseUpEvent`** di jalur ini — OBSERVED peer:
`HasMouseCapture` masih `True` lebih dari 1 detik sesudah MouseUp, dan klik ke tombol
lobby lain ditelan panggung. Karena `UncaptureMouse` tidak ada, pelepasan harus
eksplisit lewat `MouseCaptureController.ReleaseMouse`, dengan urutan **flag dulu baru
lepas** (`ReleaseMouse` memicu `MouseCaptureOutEvent` yang masuk lagi ke handler yang
sama). `_stageDragging` tetap gerbang semua putaran, dan `MouseLeaveEvent` hanya
dipakai kalau capture SUDAH lepas: `StageDragEnds` menolaknya selama masih ter-capture,
karena justru itu gunanya capture — event terus masuk ke host walau kursor keluar dari
panggung, jadi menggeser kursor ke luar panggung tidak boleh memutus drag di tengah
tarikan.

`StageDegPerPx = 0.60f` adalah angka tangan (360° dalam ± 600 px), **belum
terukur**. Arah putaran memakai tanda minus (`-e.mouseDelta.x`) dengan alasan
geometri — seret ke kanan harus memutar karakter ke kanan, bukan berlawanan — tapi
**arahnya belum dikonfirmasi di layar**. Kalau terbalik, cukup balik satu tanda di
`OnStageDrag`.

### 16.5 Verifikasi

- `bash tools/_csc/check.sh` → **4/4 assembly, 0 error**
  (Quantum.Unity, Assembly-CSharp, Assembly-CSharp-Editor, Nexus.Tests.PlayMode).
  Warning yang tersisa semuanya `CS0618 unityBackgroundScaleMode obsolete` — sudah
  ada di kode sebelum §16 (Avatar.cs, Inventory.cs, QuickPreview.cs, ProfileController.cs).
- `tools/_csc/check.sh` (gitignored, harness bersama) perlu **5** baris baru supaya
  file baru terlihat: `NxAvatarLook.cs` + `ProfileController.Look.cs` (punya peer;
  tanpanya `ProfileController.cs` error CS0103 `EditLook`/`TickLook`/`LoadLook`/`FillLook`),
  `NexusLobbyController.Stage.cs`, `NxStageTests.cs`, dan `NxFx.cs` (juga punya peer;
  tanpanya `NxAvatarPreview.cs` error CS0246 `NxFx` di tiga tempat).
- **`NxFx.cs` adalah bukti harness ini bisa basi tanpa terasa:** ia dibuat peer
  sesudah `check.sh` terakhir disentuh, dan error pertama yang muncul bukan dari kode
  saya. Aturannya: setiap `.cs` baru di `Assets/` WAJIB masuk salah satu array rsp
  `check.sh`, bukan hanya masuk `Assets/`.
- Dua tes di `NxStageTests.cs`:
  - `PanggungLobby_RigIdleDragDanTaunt` — dua instance tidak bertukar layer/origin;
    rig terakit + `ink%` > 5; `Play("taunt")` lalu `Play("idle")` kembali ke stem yang
    sama; `DragYaw(90)` benar-benar memutar holder dan `ResetYaw()` mengembalikannya
    ke 0. **Lulus** (jalannya 15:47, §15.9).
  - `PanggungLobby_MouseCaptureLepasSesudahDrag` — mengunci kontrak API yang jadi
    dasar perbaikan #1 (§16.7): `MouseCaptureController.CaptureMouse` terpasang,
    `ReleaseMouse` benar-benar melepas, dan pelepasan ganda aman.
    **Belum dijalankan.**
- Yang TIDAK terjangkau tes: `NexusLobbyController` sendiri. `Nexus.Tests.PlayMode`
  tidak mereferensikan Assembly-CSharp (rsp Bee **dan** asmdef sama-sama kosong),
  jadi `StageDragEnds` / `StageVisible` / `StageHero` tidak bisa diuji dari sana —
  hanya bisa diukur di Play mode.
- Play mode di Unity: **sudah satu kali** (15:47, 45/45, console 0 error) sebelum
  perbaikan §16.7. **Belum diukur ulang sesudahnya.**

### 16.6 Yang masih menggantung (JUJUR)

1. **Nol screenshot dari saya.** PlayMode sudah jalan sekali (15:47, 45/45) dan peer
   mengukur panggung di 1470×668 (§16.7), tapi angka-angka itu MILIK peer dan
   diukur SEBELUM perbaikan §16.7. Belum ada satu pun yang diukur ulang sesudahnya,
   dan belum ada screenshot.
2. **Arah drag belum dikonfirmasi** (§16.4).
3. ~~Hero vs avatar belum diputus user~~ **SUDAH diputus: avatar** (§16.3) —
   tapi keputusan ini dibuat SESUDAH pengukuran peer, jadi angka §16.7 mengukur
   versi hero, bukan versi avatar. Perlu diukur ulang.
4. **Selection hero tidak diuji.** `StageHero()` butuh backend + scene, jadi tes
   hanya menguji sisi `NxAvatarPreview`. Yang benar-benar terverifikasi nanti:
   hero yang muncul = slot 0 Hero Deck.
5. **`StageDegPerPx = 0.60f` angka tangan**, belum diukur terhadap rasa.
6. **`FrameHeadroom = 1.30f` dan `padding-bottom: 232px` masih angka tangan.**
   Keduanya menjawab cacat terukur (§16.7 #3 dan #5) tetapi belum diukur ulang.
   232 diturunkan dari `CenterCTA.uxml` (3 × 72 + 2 × 8), bukan dari layar.
   Kalau peer mengukur ulang dan masih ada sisa tumpang tindih, ubah angka itu —
   jangan menambah `overflow` atau memangkas teks.
7. **Match Room / Waiting Room (poin 1 bagian kedua) belum dimulai.** a684 minta
   kartu tim (`Tim Biru` vs `Tim Merah`), portrait/hero pemain yang siap tanding,
   pengaturan mode/peta, chat room, dan bar navigasi cepat (`Shop`, `Inventory`,
   `Hero`). Yang SUDAH ada: `party-screen`, `ladder-layout`, `party-slots`,
   `party-chat`, `party-invite`. Yang BELUM ada: kartu tim vs dan bar navigasi cepat.
8. **Panggung hanya hidup di lobby utama.** Match Room belum punya panggung sendiri.
9. **Dua keluhan peer saling berlawanan pada satu angka.** "Karakter terasa kecil"
   dan "taunt melompat keluar bingkai" sama-sama benar, dan `FrameHeadroom`
   menjawabnya dengan cara yang berlawanan: ruang lebih lebar = karakter lebih kecil.
   1.30 adalah titik tengah tebaran, bukan solusi. Yang benar-benar menyelesaikan
   keduanya: kamera yang mengikuti, atau klip taunt lain — belum diputus.
10. **`StageVisible()` sekarang memakai kriteria class `nxl-fullpage`,** tapi hanya
    9 halaman yang dikenal saat ini. Halaman penuh baru yang tidak memakai class itu
    akan bolong lagi — persis seperti `_invPage` yang bolong dua kali (§16.7 #2).

### 16.7 Lima cacat dari pengukuran peer di 1470×668 (2026-12-23)

Peer menjalankan PlayMode (**45/45 lulus, console 0 error**) DAN mengukur panggung di
layar 1470×668 dengan hero 168 (Crow). Yang terukur benar dulu: karakter **terpusat**,
pose idle **benar**, rig hidup. Lima hal di bawah semuanya TEMUAN UKUR, bukan
pembacaan kode — dan semuanya memperbaiki kode yang sudah saya tulis di §16.2–16.6.

| # | Gejala (terukur) | Akar | Perbaikan |
|---|---|---|---|
| 1 | `HasMouseCapture` masih `True` **> 1 detik** sesudah `MouseUp`; klik ke tombol lobby lain ditelan panggung | `VisualElement.CaptureMouse()` ada di 2022.3 tetapi **capture tidak lepas sendiri** di jalur ini, dan `UncaptureMouse` tidak ada (§16.4) | `MouseCaptureController.CaptureMouse` / `HasMouseCapture` / `ReleaseMouse` dipakai konsisten; `OnStageDragEnd` melepas capture eksplisit, **flag dulu baru lepas** |
| 2 | Panggung tetap `Active = True` saat Inventory terbuka | `StageVisible()` hanya memeriksa 4 halaman | Kriteria dijadikan **class `nxl-fullpage`** (9 halaman + Shop V2). Dialog squad / chat DM / panel teman / Quick Preview / party-screen **sengaja tidak** diperiksa — semuanya tembus, lobby dan panggung di belakangnya harus tetap ter-render |
| 3 | Tombol TAUNT, catatan, dan petunjuk drag menimpa judul `RANKED`, `Rival`, dan "Menang 0 - Kalah 0" | `.nxl-cta-float` adalah **sibling** baris tengah dengan `position: absolute; bottom: 112px` — flex tidak pernah menghitungnya, jadi kolom panggung tumbuh ke bawah menimpanya | `padding-bottom: 232px` + `justify-content: center` + `overflow: hidden` pada `.nxl-stage`; `.nxl-lobby-hero` jadi `flex-shrink: 1; min-height: 96px` (300×330 = ukuran **maksimum**), semua anak teks/tombol `flex-shrink: 0` |
| 4 | RenderTexture terbaca sebagai persegi gelap di atas latar lobby | kamera `SolidColor` dengan alpha 1 | field baru `NxAvatarPreview.ClearColor`; panggung memakai alpha **0**. RGB sengaja tidak diubah karena `ProbeNonBlackPercent` memakainya sebagai acuan "bukan tinta" |
| 5 | ~1 detik sesudah TAUNT (`etcmotion_001_win`) hanya kaki yang tersisa di tepi atas bingkai | bingkai dihitung dari **pose siaga**; klip emote melompat jauh di luar itu | field baru `NxAvatarPreview.FrameHeadroom` (bawaan `1f` = perilaku lama, jadi pratinjau peer tidak berubah); panggung `1.30f` — ruang diperbesar **dan** titik pandang dinaikkan, keduanya dari bounds yang sama |

**Turunan #3, dan harga yang dibayarnya.** Angka `232` bukan angka tangan: tinggi
float ditentukan kolom akses paling tinggi di `CenterCTA.uxml` = 3 × 72 px + 2 × 8 px
margin = **232 px** (kolom mode hanya ~210 px dan di-centang di dalamnya). Angka ini
konstan di semua resolusi karena keduanya mengikat ke dasar layar. Harga yang
dibayar: pada tinggi 668 px ruang bebas kolom panggung tinggal ~220 px, sehingga
gambar rig menyusut ke ~112 px — kecil. Itu konsekuensi ruang yang benar-benar ada,
bukan cacat; kalau tidak cukup, yang harus menyusut dulu adalah `CenterCTA`, bukan
panggung.

**Turunan #5.** `FrameHeadroom` memperbesar ruang DAN menaikkan titik pandang, jadi
karakter ikut mengecil sebanding (1.30 ≈ 23 % lebih kecil). Lihat §16.6 item 9: dua
keluhan peer berlawanan pada satu angka yang sama.

**Yang belum terverifikasi setelah perbaikan ini:** kelima baris di atas baru sampai
kode. `check.sh` → 4/4 assembly, 0 error; PlayMode belum dijalankan ulang dan belum
ada screenshot sesudahnya.

**Dan satu hal yang membuat seluruh §16.7 perlu diukur ulang:** sesudah lima baris
ini ditulis, user memutuskan panggung menampilkan **avatar**, bukan hero (§16.3).
Jadi angka-angka peer (posisi, tumpang tindih, `etcmotion_001_win`, ukuran karakter)
mengukur objek yang sekarang sudah bukan objek yang tampil. `ClearColor` dan
`FrameHeadroom` sudah dipindahkan ke jalur `ShowLook` (§16.2), tapi `232px`,
`1.30f`, dan `StageDegPerPx` semuanya masih angka yang diturunkan dari HERO.
## 17. TAHAP 3 a684 poin 1b — Match Room: skema DITIRU dari Lost Saga (2026-12-23)

### 17.1 Tuntutan, dan empat keputusan yang sudah diambil

a684 TAHAP 3 poin 1 meminta tiga hal. (a) Karakter utama 3D di Main Lobby — §16.
(b) **Match Room / Waiting Room** diperbarui: kartu tim `Tim Biru` vs `Tim Merah`,
potret pemain/hero siap tempur, setelan mode/peta, chat room, dan bar navigasi cepat
`Shop`/`Inventory`/`Hero`. (c) Bug visual Shop — dikerjakan peer (S-3 dan K-4 masih
menunggu user).

Permintaan user untuk bagian (b): *"pastikan schemanya kamu bisa contek dari
lostsaga gimana cara implementasinya"*. Jadi skema diambil dari korpus, bukan
dikarang. Dua subagent dibaca `rea-work/extracted/rs/` (609 XML di `xml/`, 894
entri `config/`, semuanya **CP949/euc-kr** — komentar Korea sebagian terbaca,
sebagian mojibake, dilaporkan apa adanya).

Empat keputusan, direkam supaya tidak ditafsir ulang:

| # | Pertanyaan | Keputusan | Sumber keputusan |
|---|---|---|---|
| 1 | Pembagian Tim Biru / Tim Merah | **Kosmetik saja** — tanpa migrasi EF, `CapFor` tetap 5 | user |
| 2 | Bar navigasi cepat | **Tiga tombol di `party-screen`** (preseden `sqnav-*`) | user |
| 3 | "Peta: Acak" | **Tetap dekoratif** (catatan user: "pakai peta") | user |
| 4 | Potret hero per anggota = deck slot 0 | **Deck slot 0** | Claude — peer menagih ini dua kali, bilang kalau salah |

Keputusan 1–3 adalah jawaban AskUserQuestion. Keputusan 4 BUKAN dari user; ia
diumumkan di laporan dan ditegaskan ulang peer ("itu keputusan user, bukan saya").

### 17.2 Jebakan pertama: ada DUA pasang window "tim" di Lost Saga, dan hanya satu yang room

Nama file menipu. `battlemodebluesideuserinfownd.xml` / `battlemoderedsideuserinfownd.xml`
(Id **5082** / **5083**, keduanya `Size 200x150`, `XAlign Left` vs `Right`) terlihat
persis seperti "kartu tim biru vs merah" — dan memang cermin struktural: nama `Type`
identik modulo awalan `Blue`→`Red`, 14 `<Image>` di masing-masing, **nol child**
`<Window>`. Bedanya hanya chrome tim: `battlemod_userinfo_teamBlue`/`teamRed`,
`battlemod_player_blue`/`_red`, `battlemod_timegauge_bg_blue|fg_blue` vs `_red`, dan
dua msgbox berakhiran `_r` (`battlemod_tag_msgbox_r`, `battlemod_dive_msgbox_r`).
Elemen bersama (`battlemod_hp_bg`/`_fg`, ikon+teks alarm dive/tag, ikon HP) **IDENTIK**.

**Tapi keduanya bukan room.** Keduanya HUD in-match — pasangan dengan
`BattleModeTimeGaugeWnd` Id 5080 (760×200) dan `BattleModeFunctionWnd` Id 5081
(280×450), dan tidak mendeklarasikan jumlah slot sama sekali. Yang jadi padanan
Match Room adalah **`PartyShamBattleWnd` Id 5036** (772×526): satu window memuat
**dua kolom slot** — Id 100-107 di kiri + Id 200-207 di kanan untuk layout 8v8, atau
Id 108-111 + 208-211 untuk 4v4. Jadi "dua sisi" di Lost Saga = **dua kolom kartu**,
bukan dua window berbeda. Itu yang ditiru `TeamCard`.

Perbedaan lain yang harus dibaca sebagai koreksi, bukan peniruan: `battlemoderoomwnd.xml`
(Id 7111) dan `ladderbattlewnd.xml` (Id 6057) adalah **duplikat** — diff 20 baris dari
902, yang berbeda hanya `ClassName`, 9 string label, dan satu `X`. Keduanya memuat
**8 slot hardcoded** `LadderBattleMemberList` 88×246, X = 27 + 90·i, Y = 98 — bukan
dari config.

### 17.3 Kartu anggota: apa yang ADA dan apa yang TIDAK ADA

`LadderBattleMemberList` (`battlemoderoomwnd.xml` baris 385, 88×246) punya **16**
`<Image Type>` dan **nol** elemen `<Text>`/`<Title>` — diverifikasi programatik:

| Type | Image | Arti | Padanan Nexus |
|---|---|---|---|
| `BlueNor`/`BlueOver`, `RedNor`/`RedOver` | `slot_camp_blue_nor`/`_over`, `slot_camp_red_nor`/`_over` | frame kartu **berwarna tim**, 9-slice `10x248 \| 1x248 \| 10x248` | `.nxl-teamcard--blue` / `--red` |
| `CaptainBack` | `state_green` 40×16 di (6,6) | badge ketua | `★` `.nxl-bslot-crown` (emas) |
| `BlueEmpty`/`RedEmpty` | `slot_blue_x` / `slot_red_x` | penanda slot kosong **per tim** | `.nxl-bslot--empty` + border avwrap per tim |
| `LoadCharBack`, `CharLoading1..8` | `mychr_shadow3`, `mychr_loading1..4` (+4 mirror) | bayangan + spinner: **model 3D karakter dirender di dalam slot** | `NxAvatarPreview` (panggung §16) |
| `GuildMarkLine` | `icon0_guildmark_s_bg1` | lambang guild | belum ada |
| `BlueNorGra`/`RedNorGra` dst. | `slot_camp_*_gra` 1×55 / 1×40 | segmen aksen | belum ada |

**Tim = properti runtime per kartu, bukan dibakar ke layout** — satu file memuat
BlueNor dan RedNor sekaligus. Itu persis yang dilakukan `TeamCard`: satu kelas isi,
dua modifier chrome.

Yang TIDAK ada di kartu Lost Saga, dan karena itu NOT a copy di Nexus:
nama pemain, level/grade, rank/tier, **nama hero**, faksi, centang ready, flag
observer. Nol elemen teks. Grade hanya hidup di config (`map<k>_limit_grade`,
`ladder_config.ini LadderTeamLimitGrade = 20`, `HeroMatchLimitGrade = 20`) dan di
checkbox "Similar Level Only". Ready hidup di level room (`Autostart`) + hitungan.

### 17.4 Pembagian tim: paritas indeks, dan kenapa kapasitas HARUS genap

Backend tidak punya kolom Team di mana pun (`Room`, `RoomMember`, `Loadout` —
semuanya OBSERVED). Keputusan 1 membuat pembagian murni klien, dengan aturan yang
**sama dengan sim** supaya tidak ada dua kebenaran:

```
NxCombatSystem.cs:41   (byte)(slot & 1)      -> genap = tim 0
RenderRoom             (i & 1) == 0 ? biru : merah
```

`RoomEndpoints.cs` dulu `CapFor(string mode) => 5` untuk SEMUA mode, jadi paritas
memberi **Biru 3 / Merah 2** — pincang. **Keputusan user 2026-12-23: kapasitas genap.**
Anganya bergeser DUA kali dalam satu hari; yang akhir adalah yang berlaku:

| Tahap | `CapFor` | Alasan tercatat |
|---|---|---|
| awal | `5` untuk semua mode | pincang 3 vs 2 |
| a684 poin 4 | `4` (2v2) | kartu slot 2D diperbesar 190×400; pita tengah `lebar layar − 688` hanya memuat 2 slot per tim (§18.4) |
| **berlaku** | `mode == "battle" ? 6 : 5` | **kartu 2D dibuang**, Match Room jadi panggung 3D ber-podium (§18.5) — tidak ada lagi lebar kartu yang membatasi |

Tanpa migrasi EF: kolom `Capacity` sudah ada di tabel `Rooms`, tidak ada kolom baru.
Yang berubah hanya angka yang ditulis saat `new Room { ... Capacity = CapFor(mode) }`.

**`CapOf(Room r)` menggantikan angka tersimpan.** Isinya
`r.Mode == Street ? r.Capacity : CapFor(r.Mode)`, dan dipakai di ketiga tempat yang
melaporkan atau memeriksa kapasitas: `RoomEndpoints.cs:193` (`MyRoom`), `:257` (cek
"Room penuh"), `:382` (`PushRoomAsync`). Artinya room lama yang tersimpan
`Capacity = 4` atau `5` **tidak lagi dilaporkan apa adanya** — room battle lama
selalu dilaporkan 6. Catatan yang sebelumnya tertulis di sini ("tidak ada backfill,
room lama tetap `Capacity = 5`", paritas 3/2 masih bisa terlihat) menjadi **salah**
begitu `CapOf` ada: kolomnya memang masih menyimpan angka lama, tetapi tidak ada
satu pun pembacaan room tim yang memakainya. `Street` satu-satunya yang masih
selalu melaporkan angka kolomnya, dan memang begitu (`Capacity = req.Size * 2`).

`SocialEntities.cs:47 public int Capacity { get; set; } = 6` adalah **default entity,
bukan default database** — kedua tempat yang membuat `Room` (`Create` dan
`CreateStreet`) selalu mengisi `Capacity` secara eksplisit, dan kolomnya
`nullable:false` tanpa default di migration. Diikuti menjadi 6. Room battle lama
selalu **dilaporkan 6**, berapa pun yang tersimpan di kolomnya.

`factionwar` / `nexuscup` sengaja tetap **5** (ganjil): keduanya "Segera Hadir"
(`ApplyParty` → `m.Disabled`) dan 5 = satu tim penuh, jadi belum ada pembagian yang
bisa pincang. `RoomModeKey` memetakannya ke backend, `CapFor` tidak membedakan.

Dua hal yang ikut berubah dan perlu dicatat supaya tidak dikira salah:

- **Teks `_partySub`** dulu hardcoded `"Ruang Tim · 5 Pemain"` sementara baris mode
  di bawahnya membaca kapasitas room. Sekarang tiga tempat menulisnya dan hanya satu
  yang benar: `NexusLobbyController.cs:489` (sebelum room termuat, memakai
  `TeamRoomCap`), `NexusLobbyController.BattleRoom.cs:75` (sesudah room termuat,
  `"Ruang Tim · " + (cap − half) + " vs " + half`), dan
  `NexusLobbyController.Room.cs:597` (`OpenJoinedRoom` → `"Ruang Tim"` tanpa angka,
  dan tidak pernah disegarkan sesudahnya).
- **`TeamRoomCap`** (`NexusLobbyController.Room.cs:23`) adalah cermin klien dari
  `CapFor` dan dipakai `RenderRoom` selama room belum sampai (poll pertama /
  offline). Sekarang **6**. Bila `CapFor` berubah lagi dan const ini tidak, lobby
  akan menggambar jumlah slot yang salah sampai poll pertama datang.

Angka Lost Saga untuk pembanding (OBSERVED, `config/sp2_mode_select.ini`):

| Sumber | Isi |
|---|---|
| `[MapList32] map1` | `title = 3vs3 Colosseum`, `limit_max_player = 6`, `default_max_player = 6` |
| `[MapList32] map2` | `title = 2vs2 Colosseum`, `limit_max_player = 4`, `default_max_player = 4` |
| `party_config.ini [info]` | `Default_MaxPlayer = 8`, `Default_MaxObserver = 4` |
| `sp2_shuffleroom.ini [ReserveUser]` | `max_player = 8` — komentar `; 최소 시작인원. ( RED + BLUE )` |
| `..._map<M>.ini [team_start]` | `max_start_pos = 2` + komentar `;블루팀` / `;레드팀` → **2 tim** |
| `..._map<M>.ini [team_waiting]` | `max_pos = 4` → 2 slot biru + 2 slot merah (hanya ada di 4 file battlemode) |
| `..._map<M>.ini [TagZone]` | `MaxZone = 4` → koordinat zona 2 biru + 2 merah |

**Kontradiksi di dalam korpus sendiri, dilaporkan apa adanya:** `[MapList32]` bilang
3vs3 = 6 pemain, sedangkan `[team_waiting] max_pos = 4` dan `[TagZone] MaxZone = 4`
untuk mode yang sama bilang 2+2. Tidak ada key `team_size` / `team_count` di seluruh
`config/` — ukuran tim hanya tersirat dari judul map dan `default_max_player`.
`scripts/math.lua` menerima `TargetTeamCnt` / `EnemyTeamCnt` sebagai **argumen
runtime** (`TeamBalanceCalc`, `TeamBalanceCalcForBlowTime`, `TeamBalanceCalcForGauge`),
jadi angka itu datang dari C++/server, bukan dari `.ini`. OBSERVED.

Nexus `TeamSize = 5` di `NxCombatSystem` (5v5 = 10 fighter, `KoTarget = 5`) **tidak
padanan** dengan 3v3 room maupun 2v2 Lost Saga. Itu keputusan Nexus, dicatat supaya
tidak dikira salinan. Sejak kapasitas jadi 6 jurangnya terbuka lebar: room 6 pemain
tetap bermain **5v5** dengan 6 bot, karena `StartMatch` mengambil `f.MaxPlayerCount`,
bukan `room.Capacity` (§17.9 poin 3).

### 17.5 Peta: registry-nya nyata, dan "Acak" BUKAN dekorasi di sana

`config/sp2_mode_select.ini` (5537 baris) adalah daftar peta resmi:
`[MapInfo] max_list = 34`, lalu `[MapList1..34]`. Skema per entri:

```
max_map = N
map<k>_index  = <id map, -1 = Acak>
map<k>_title  = <nama map>
map<k>_order  = <urutan tampil>
map<k>_mark_b / map<k>_mark_s = 0..9   ; [OrderMark] 1/2=NEW 3/4=EVENT 5/6=HOT
[opsional] map<k>_limit_grade, map<k>_limit_max_player,
           map<k>_default_max_player, map<k>_start_set_limit_player, map<k>_use_coin_cnt
```

Mode menunjuk peta lewat **pointer**, bukan string bebas: `[BattleMenu]` baris 3705
`modeN_map_list = <indek ke [MapListN]>`, dengan `-1` = Acak. `modeN_title` untuk
`Random Mode`. OBSERVED.

**"Random Map" adalah entri kelas satu, bukan toggle**: `map<k>_index = -1` +
`map<k>_title = Random Map`. Hadir di **20 dari 34** daftar (MapList 1-9, 11-13,
15-16, 20-21, 25-26, 30, 34) dan **TIDAK ada di MapList32** — Battle Mode hanya punya
dua peta tetap. MapList33 menamainya "Random" (inkonsistensi penamaan). OBSERVED.

Di sisi UI, room Lost Saga punya **dua dropdown `LadderModeNMapBtn`** (baris 64 dan
87, masing-masing 163×31) **tanpa `<Title>`** — label diisi runtime — plus popup
`ModeMapSelectList` Id 1000 (163×35) dengan `ioScroll` 15×315 dan `ModeHelpTooltip`.
Placeholder-nya `DefaultFrameImagery Type="ModeNMapGray" Templete="slot_empty_gray3"`
Area 163×31 (baris 22). ClassName-nya secara literal menggabungkan **Mode + Map**.
TAPI `PartyCreateWnd` (Id 5042, 302×207) hanya punya **satu** selector (Mode) +
nama room (`MaxLength 20`) + password (`MaxLength 4`) — **tidak ada field peta**.
Dan tidak ada satu pun window yang menampilkan pratinjau/thumbnail peta.

Konsekuensinya untuk Nexus: `Peta: Acak` di baris `party-modeinfo` adalah
**padanan entri `map<k>_index = -1`**, tapi untuk mode Battle ia **melampaui** Lost
Saga (MapList32 tidak punya Acak), dan backend Nexus belum punya kolom map sama
sekali. Jadi label itu dekoratif dalam arti harfiah: tidak ada satu pun baris database
yang berubah bila pemain membacanya. Keputusan 3 dicatat sebagai begitu.

Satu hal lagi yang layak dicatat karena berisiko disalahbaca: `party_config.ini
[AISlot] mapCount = 4` + `mapindex1..4 = 4`. Komentar di atasnya terdecode penuh —
`;index는 꼭 순서대로 이어서` = "index harus berurutan menyambung". INFERRED: daftar
slot bot/AI, empat-empatnya menunjuk peta id `4`. Ini satu-satunya blok
`mapCount`/`mapindex` di seluruh korpus, jadi tidak bisa disilangkan.
**Nama file peta menyesatkan — jangan dibaca sebagai "mode N × peta M".**
`config/mode/battlemode/` berisi `sp2_battle_mode.ini` (aturan mode) plus
`sp2_battle_mode{1,2}_map{1,2}.ini`. Yang terjadi: **`<N>` = id peta** (bukan mode —
modenya = foldernya), dan **`<M>` = varian/sub-layout** peta itu. Buktinya korelasi 1:1
dengan `map<k>_index` di `[MapListK]` (`sp2_survival_mode18_map1/2` →
`colosseum01.txt`/`colosseum02.txt`, padahal `[MapList5] map19_index = 18` =
"Colosseum"; `sp2_catch_mode12_map1..6` → enam peta `*_wcg01`, padahal `[MapList2]`
index 12 = "LSWC 2013"). Nomor varian juga sparse/arsitek (`sp2_catch_mode1_map6` →
`pve_forest.txt`, `map9` → `field_none.txt`, `map20` → `blank_map.txt`). OBSERVED.

Untuk battlemode sendiri: **`mode1_map1`, `mode1_map2`, `mode2_map1`, `mode2_map2`
identik byte-per-byte** (`f2160be7…`), hanya `sp2_battle_mode.ini` yang beda
(`032dc369…`). Jadi perbedaan 3v3 vs 2v2 **tidak ada di file peta sama sekali** — ia
hanya hidup di `sp2_mode_select.ini [MapList32]`. Dan section kedua file itu
**disjoint total** (nol key tumpang tindih): `sp2_battle_mode.ini` = aturan mode
(`round_time = 450000`, `max_round_count = 1`, `kill_death_point = 10`,
`revival_time.default_time = 2000`), `..._map<M>.ini` = geometri (`[map] mesh_name =
staticmodel/firetemple_btl.txt`, `[team_start]`, `[team_waiting]`, `[TagZone]`,
`[map_passive_buff]`). OBSERVED.

Satu lagi: `config/` root juga berisi 520 file flat `sp2_*_mode<N>_map<M>.ini`
(salinan lama). Dari 669 perbandingan: 398 identik, **271 berbeda** — salinan di
subfolder lebih baru (contoh `sp2_catch_mode.ini`: root `drop_damage = 60.0f`,
subfolder `40.0f` + section ekstra `[character_change]`). Jadi baca yang di subfolder.
OBSERVED.

### 17.6 `heroId`: `DeckAsync`, bukan kolom `HeroDeck` mentah

Bug yang ditemukan peer pada suntingan pertama (16:47). `RoomMembersAsync` sempat
membaca `Loadouts.HeroDeck` mentah. Salah, dua sebab:

1. Baris `Loadout` hanya dibuat saat `LoadoutService.SaveAsync` — **terukur 3 dari 69
   pemain** di DB lokal punya baris itu. 66 lainnya dapat `heroId = -1` padahal punya hero.
2. Deck tersimpan bisa menunjuk hero yang **sudah tidak sah** (rotasi gratis berakhir),
   dan itu akan tampil apa adanya.

Sumber yang benar sudah ada: `LoadoutService.DeckAsync(db, playerId, ct)` — memeriksa
keabsahan (`owned ∪ HeroRotation.Free`) lalu melengkapi dengan hero MILIK sampai
`DeckSize = 2`).

**Tapi itu belum cukup, dan bug kedua datang dari tes (peer, 195/196).** Kalimat
pertama yang ditulis di sini sempat bilang "Hero starter dijamin ada karena
`InventoryService.EnsureStarterAsync` memberi `Catalog.Heroes.Where(h => h.Starter)`
ke setiap pemain" — **salah**. `EnsureStarterAsync` tidak dipanggil saat login;
ia hanya dipanggil dari jalur inventory / shop / match / quest / mail. Pemain yang
LANGSUNG membuat room tanpa pernah membuka salah satunya tidak punya baris
`PlayerHeroes` sama sekali, jadi `DeckAsync` mengembalikan deck kosong dan
`heroId` tetap `-1`. Perbaikannya di dua corong, bukan di jalur baca:

- `RoomEndpoints.Create` (mencakup street lewat delegasi ke `CreateStreet`) dan
  `RoomEndpoints.JoinAsync` (corong bersama untuk `Join` dan `JoinRandom`).
  Keduanya memanggil `EnsureStarterAsync` sebelum anggota dibaca.
- `RoomMembersAsync` tetap punya cabang self-heal: bila `deck.Length == 0`, panggil
  `EnsureStarterAsync` lalu baca ulang. Ini satu-satunya tulisan di jalur baca, dan
  hanya menyala untuk pemain yang sudah berada di room sebelum suntingan ini.

Kenapa tidak di `RoomMembersAsync` saja: `GET /me/room` di-poll tiap 2 detik bila
SignalR mati, jadi menaruh tulisan di sana berarti menulis tiap poll. `EnsureStarterAsync`
sendiri idempoten (ia keluar lebih awal bila tidak ada yang berubah), jadi cabang
self-heal hanya menyala sekali per pemain.

Dua jalur wajib satu shape: `MyRoom` (sebelumnya baris 171-192) dan `PushRoomAsync`
(sebelumnya baris 362-389) dulu memuat **duplikat** proyeksi anggota yang identik.
Keduanya sekarang memanggil satu `RoomMembersAsync`. Record-nya
`internal sealed record RoomMemberRow(...)` dengan **nama properti huruf kecil** —
`Program.cs` tidak menyetel `JsonSerializerOptions` apa pun, jadi nama huruf kecil aman
di bawah policy apa pun (camelCase hanya menurunkan huruf pertama).

`DeckAsync` = 3 query per anggota; sengaja tidak di-batch. Anggota ≤ `Capacity` (6
untuk battle), jadi 18 query murahan lebih murah daripada menyalin logikanya ke dua
tempat. Angka ini naik sendiri dari 12 waktu kapasitas masih 4 — konsekuensi §17.4,
bukan suntingan baru.

Tiga tes baru di `backend/tests/PhotonBackend.Tests/RoomHeroTests.cs`: tanpa baris
`Loadout` → `heroId >= 0` dan hero katalog nyata; deck tersimpan `[1,0]` →
`heroId = 1` (urutan dihormati); dan kunci daftar field snapshot supaya menambah field
di satu jalur saja ketahuan.

### 17.7 Yang TIDAK ada di Lost Saga — jangan attributed ke sana

Semua ini adalah **temuan Nexus Saga**, dan sudah dicatat di komentar kode supaya
tidak ada yang mengira punya sumber korpus:

1. **Bar navigasi cepat di dalam room.** Nol. Tidak satu pun window room Lost Saga
   (`battlemoderoomwnd`, `ladderbattlewnd`, `partyshambattlewnd`, `partybattlesimplewnd`,
   `partyinfownd`) punya tombol shop / inventory / hero. Satu-satunya "keluar" adalah
   `Outing` (`icon0_leftarrow`, Id 12 di 689,11). Penyetaranya: kolom tab vertikal kiri
   `LobbyWnd` Id 1 (118×70 per tab, termasuk `lobby_shop_icon` dengan state
   `tap1_no`), menu melayang `QuickLobbyMenu` Id 6244, dan `CharacterControlWnd`
   Id 990000 — dan ketiganya **tidak ikut ke dalam room**.
2. **Chat di dalam window room.** Chat = `BattleChatWnd` Id 1001 (17,373, 394×146) +
   `GameChatInput`, overlay terpisah. Referensi chat di room hanya checkbox
   "Don't see the other person's chat".
3. **Ready per anggota.** Tidak ada elemen. Ready = level room (`Autostart`) +
   hitungan. `PartyBattleSimpleWnd` punya 6 checkbox global: `Custom Mode`,
   `Mix Team`, `Lock Room`, `Accept Challengers`, `Auto-Start`, `Kick Out If DC'D`.
4. **Teks per member** (nama, level, rank, hero, faksi) — nol elemen teks.
5. **Kontrol gabungan mode + peta** dalam satu kontrol, dan **pratinjau peta**.
6. **Slot count dari config** — semua slot room di-hardcode di XML (8 / 8 / 16 / 4).
7. **Konvensi binding `IDName=`** di window room — nol pemakaian; semua Id numerik.
   (`IDName=` hanya ada di 14 file: `charactercontrolwnd`, `shopwnd`, `quicklobby*`, dst.)

Yang NYATA di Lost Saga dan belum ada di Nexus, sebagai daftar kerja berikutnya:

- **Countdown 3→2→1→GO.** `StartingSignalWnd` Id **7110** (tetangga Id 7111 =
  `battlemoderoomwnd`!) dengan `ExtraInfo`: `FadeInTime=200 FadeOutTime=150
  CountGap=500 StartTextTime=500` + `Sound3Sec/2Sec/1Sec/0Sec =
  interface/mode/count_3|2|1|0_start.wav`. `party_config.ini [sound]
  check_sec = 5` + `AutoStartAlarmCheckTime = 5000`; `PartyShamBattleWnd`
  `AutoStartCheckTime = 20000`. Varian raid: `RaidReadyCountWnd` Id 6299, 10→GO.
  `battlemoderoomwnd` hanya punya `count_circle` + `count_wait` — **state** "waiting",
  bukan hitungan bernomor.
- **Strip kontrol bawah** yang mendefinisikan kontrak layout room:
  `DefaultFrameImagery Type="MultiplyFrm" Templete="win1_multiply_bottom"` Area
  **0,368,772,158** (baris 19). Di dalamnya: Y 385 = pasangan dropdown mode+peta,
  Y 422/442 = 4 checkbox (pitch 20 vertikal, kolom X 419 & 584), Y 464 = baris aksi
  `Team Ranking` (70×45) / `Invite` (52×45) / `Search start` (203×45) /
  `Search Cancel` (203×45, **rect sama dengan Search start** → pasangan state-swap).
- **Pola rect ganda = pasangan state-swap.** Teramati di tiga file: Id 4 & 6 share
  (419,422); Id 10 & 11 share (542,464); di `partyshambattlewnd` Id 6 "Lock Out" &
  Id 15 "Find Challenger" share (643,422). Satu posisi grid menampung dua kontrol yang
  bergantian tampil menurut state room.
- **Area member list bisa ditukar panel statistik.** `ladderbattleherownd.xml`
  (`LadderBattleHeroWnd` Id 200, `Size X=27 Y=98 718×246`) = **tepat overlays 8 slot**.
  Isinya radio `Ranking Graph` / `Ranked Top 100` / `Match History` + baris
  `LadderBattleHeroRankBtn` 127×246. Klik slot member menukar daftar member dengan panel.
- **Tiga nama untuk satu mode.** `[BattleMenu] mode24` = "Tag Battle",
  `[ui_info] map_name = 배틀모드`, `[MapList32]` = "Battle Mode".
- **Biru/Merah punya arti di luar match.** `sp2_regular_tournament.ini [resource1..5]`:
  `blue_camp_title = 정부 군` (Pemerintah), `red_camp_title = 반란 군` (Pemberontak).
  `sp2_mode_loading.ini`: `camp_battle_mark1_team_blue` / `_team_red`. INFERRED: ini
  kandidat pemetaan ke faksi Nexus (ORDE / LEGION, docs/35) — belum dipakai.
  Dan `[minimap] none_team_color = ff191919` (523 kemunculan) → **tim ketiga = "none"**,
  selalu warna gelap sama.

### 17.8 Verifikasi

- `bash tools/_csc/check.sh` → **4/4 assembly, 0 error**. Warning yang muncul semua
  preseden (`CS0162` `NexusMetaUI.cs:40`, `CS0618 unityBackgroundScaleMode` di 10
  berkas) — bukan dari suntingan ini.
- Brace `NexusLobby.uss` **781/781**.
- **Tes backend BELUM dijalankan di sesi ini.** Tidak ada .NET SDK maupun docker di
  PATH sesi ini (`dotnet --list-sdks` kosong — hanya runtime; `docker` not found;
  WSL Ubuntu 22.04 juga tanpa `dotnet`). Peer memegang jalannya; hasilnya menyusul.
- **PlayMode belum dijalankan ulang** sesudah `TeamCard`, `party-modeinfo`, dan
  `prn-*` ditulis. `NxStageTests.PanggungLobby_MouseCaptureLepasSesudahDrag` sudah
  diperbaiki menurut diagnosis peer (host harus terpasang di panel → dibuat
  `UIDocument` dulu), tapi belum terbukti lulus.

### 17.9 Yang masih menggantung (JUJUR)

1. **Semua ukuran kartu 2D sudah tidak berlaku.** `.nxl-bslot--battle` (190×400),
   `.nxl-bslot-top/-body/-portrait/-shadow/-strip`, dan `.nxl-party-stage
   { padding-right: 336px; }` ikut dibuang bersama kartunya (§18.4). Yang bertahan
   dari pengukuran peer di 1470×668: kartu Biru x387-813, Merah x975-1400,
   y245-709; `CHAT ROOM` x24-384 y758-939; `UNDANG TEMAN` mulai x1800 → **tidak ada
   tumpang tindih**, dan `min-width: 140px` tidak pernah aktif karena panel di-scale.
   Panggung 3D punya masalah tata letak sendiri (`LayoutBattle`, §18.6) yang belum
   diukur di layar 4:3.
2. **`CapFor = 6` dan `CapOf` belum punya tes khusus.** `ApiTests.cs:1085` mengunci
   angka 6 dan suite lulus 197/197, tapi tidak ada tes yang mengunci "kapasitas
   genap", dan tidak ada tes yang mengunci perilaku `CapOf` untuk room lama yang
   tersimpan 4/5 — jalur itu baru dibaca, belum diuji.
3. **Sim TIDAK ikut kapasitas room.** `NxCombatSystem.StartMatch` mengambil
   `f.MaxPlayerCount` (`NexusGame.cs:598` → BATTLE = 10), bukan `room.Capacity`,
   dengan rumus `target >= 6 ? 5 : 1`. Jadi room 3v3 tetap bermain **5v5** dengan
   6 bot. Yang harus berubah adalah `playerCount` di `NexusGame.StartSessionAsync`
   DAN rumus `perTeam`. Peer menugaskannya ke user; belum dijawab.
4. **TITAN-01 dan PULSE-X tidak punya badan 3D.** `catalog.json` memberi keduanya
   `"mesh": null` (OBSERVED), sehingga `RenderBattleStage` (`BattleRoom.cs:69-71`)
   jatuh ke `av.ShowLook(new NxAvatarLook())` — badan standar tanpa kosmetik, dan
   nama hero hanya tinggal di papan nama. Hero lain punya model
   (`Human Man` → `human_body`, `Iron Knight` → `knight_body`, dst.) dan mendapat
   `ShowHeroModel`. Jadi "anggota lain mendapat karakter 3D" benar untuk **219 dari
   221** hero katalog — hanya dua hero starter itu yang tanpa model.
5. **`_partyModeInfo` tidak pernah dibaca oleh apa pun** kecuali `RenderRoom`. Bila
   `team-layout` disembunyikan (mode ladder) labelnya tetap terisi — aman, tapi tidak
   diuji.
6. **Keputusan 4 (deck slot 0) masih milik Claude.** Peer menagihnya dua kali.
7. **`RoomHeroTests` LULUS** (peer, suite 197/197) — dicatat supaya jejaknya jelas:
   yang gagal sebelumnya adalah tes toko peer, bukan tes ini.

## 18. TAHAP 3 a684 poin 1b — Match Room `BATTLE`: dari kartu 2D ke panggung 3D ber-podium (2026-12-23)

Satu layar, dua desain, dalam satu hari. a684 menuntut kartu slot Match Room
diperbesar dan diisi avatar 3D; sesudah melihat hasilnya di Play Mode, user menuntut
**panggung 3D dengan enam podium** dan memerintahkan kartu 2D itu dibuang. Bagian
ini mencatat keduanya, karena desain pertama menghasilkan pengukuran yang masih
dipakai desain kedua — dan satu klaim di dalamnya ternyata salah.

### 18.1 Tuntutan, dan ke mana tiap butir berakhir

| # | Tuntutan | Hasil |
|---|---|---|
| 1 | Buang foto profil 2D (`avatarKey` / `nxl-bslot-avwrap` berbingkai) + chip hero 44×44 dari `BattleSlot` | **selesai** — lalu `BattleSlot` sendiri ikut dibuang |
| 2 | Avatar 3D Main Avatar (`NxAvatarLook`: kosmetik, rambut, wajah, pakaian, benda genggam, pose santai) mengisi area utama kartu pemain sendiri; portrait hero full-body untuk anggota lain | avatar 3D **bertahan** (podium pemain sendiri = `ShowLook(b.MyLook())`); portrait hero **gugur** — anggota lain kini dirakit 3D lewat `ShowHeroModel`, bukan gambar |
| 3 | Perbesar `.nxl-bslot` (190×400) + `.nxl-teamcard`; buang segitiga lancip banner → kartu vertikal border 1px warna tim | **gugur** — tidak ada kartu lagi |
| 4 | `CapFor` genap | **selesai**, lalu bergeser 4 → **6** (§17.4) |
| 5 | Tuntutan user sesudahnya: panggung 3D + 6 podium, kartu 2D dihapus, kapasitas 6 (3v3) | `NxBattleRoomStage.cs` + `NexusLobbyController.BattleRoom.cs` + `BattleRoom.uss` |

Batas scope a684 tetap terhidupi: `ladder-layout` (RANKED), `PROFIL`, `TopBar`, dan
daftar teman tidak tersentuh. RANKED tidak lewat `team-layout` sama sekali — ia
memakai `.nxl-ladder-*`.

### 18.2 Empat kelas `.nxl-bslot-*` dipakai bersama — evidence, bukan asumsi

a684 peringatan: "Jangan gunakan shared class yang ikut menghapus avatar di
`ladder-layout`". Diperiksa, bukan dikira:

- `.nxl-bslot` **hanya** dipakai pemanggil di `NexusLobbyController.Room.cs`. RANKED
  memakai `.nxl-ladder-*` (`LobbyMain.uxml:261-342`), jadi membesarkannya tidak
  pernah menyentuh RANKED.
- Empat kelas **dipakai bersama** dan karena itu tidak diubah selama desain kartu:
  `.nxl-bslot-av`, `.nxl-bslot-avwrap`, `.nxl-bslot-initial`, `.nxl-bslot-emblem` —
  pengguna `FriendProfileCard.uxml:17-18` dan `LobbyMain.uxml:469-476` (`fsd-avatar`).
  Semua perubahan geometri di-scope lewat `.nxl-bslot--battle` (selektor turun dua
  kelas, jadi menang atas aturan tunggalnya). **Rule dasarnya masih ada** setelah
  kartu dibuang, dan itu sengaja: empat kelas itu masih hidup di dua berkas di atas.
- Street **tidak** lewat jalur ini: ia punya `_streetPage` sendiri
  (`NexusLobbyController.Street.cs:99`) dan `OpenJoinedRoom` selalu
  `EnterRoom("battle")`.

### 18.3 Kenapa panggungnya terpisah, bukan pakai ulang `_stageAv`

Dua alasan, keduanya terukur — dan keduanya masih berlaku untuk `NxBattleRoomStage`:

1. Bingkai `_stageAv` untuk layar penuh: `LayoutStage()` memanggil
   `SetSize(rw, rh)` seukuran **layar** dan `SetStage(feet, StageHeadY)` supaya kaki
   jatuh di lingkaran latar (`StageBgW/H = 2688×1512`, `StageRingY = 0.715`).
2. `TickStage` mematikannya tepat saat dibutuhkan: `StageVisible()` mengembalikan
   false begitu `_lobbyBody.resolvedStyle.display != DisplayStyle.Flex`, dan
   `ApplyParty` melakukan `ShowEl(_lobbyBody, !partyActive)` — jadi `Active = false`
   persis saat `party-screen` tampil.

Jawaban desain pertama adalah instance `NxAvatarPreview` **ketiga** dengan `Nx3DView`
(pola `ProfileController.Look.cs:52-58`, atas petunjuk user "3d main hero sudah ada di
profile tinggal pindahkan saja code nya"). Jawaban user setelahnya lebih radikal:
satu panggung, **enam** aktor, **satu** kamera. Itu yang mendarat.

**Koreksi sesudahnya (peer, docs/39 §15).** `StageHeadY` lobby turun dari `0.045` ke
**`0.245`** (`NexusLobbyController.Stage.cs:293`, komentar: "tinggi karakter ~70% dari
ukuran lama, sebanding dengan lingkaran lantai"), dan kamera baru mundur kalau kepala
hampir menyentuh tepi atas. Itu **berlawanan arah** dengan keluhan peer waktu kartu
masih 2D ("avatar pemain tampak jauh lebih kecil dari portrait di sebelahnya"), dan
keduanya benar di layarnya sendiri: kartu sempit 190px butuh karakter sebesar mungkin,
panggung lobby beresolusi layar justru harus muat di dalam lingkaran lantai latar.
Dicatat supaya tidak ada yang menyimpulkan "avatar harus lebih kecil" sebagai hukum.

### 18.4 Desain pertama (kartu 2D): apa yang bertahan dan apa yang mati

Yang **mati** bersama kartunya: `.nxl-bslot--battle` (190×400, `min-width: 140px`,
`flex-shrink: 1`), `.nxl-bslot-top` (34px), `.nxl-bslot-body`, `.nxl-bslot-portrait`
(`scale-and-crop`), `.nxl-bslot-shadow`, `.nxl-bslot-strip`, `.nxl-bslot-hero` (chip
44×44, sudah dihapus lebih dulu), `.nxl-party-stage { padding-right: 336px; }`,
`BattleSlot`, `BattleSlotEmpty`, `SlotBody`, `EnsureBattleLook`, `TickBattleLook`,
`BattleLookLayer`, `BattleLookOrigin` (0,−5000,0), `BattleBadgePx`, dan field
`_battleAv` / `_battleView` / `_battleLookKey` / `_battleLayer`.

Yang **bertahan** dan masih dipakai:

- **Peta origin + layer** (§18.7) — satu-satunya cara memastikan dua instance
  `NxAvatarPreview` tidak saling terlihat.
- **Preseden `ProfileController.Look.cs:52-58`** — pola "GameObject + `NxAvatarPreview`
  + `ShowLook` + tampilkan `Target`" yang kini dipakai `NxBattleRoomStage.BuildActor`.
- **Kunci rebuild per `look.Key()`** — `ShowLook` hanya dipanggil bila kuncinya
  berubah, bukan tiap poll 2 detik. Desain kedua menggantinya dengan `Podium.Key`
  (`SetSlot` keluar lebih awal bila sama) — ide yang sama, nama lain.
- **Angka lebar pita tengah** yang mendorong kapasitas 4 (§17.4) — tercatat supaya
  jelas kenapa angkanya pernah 4, bukan karena angkanya itu sendiri benar.

Satu kebocoran yang ditemukan desain pertama dan **diserap** desain kedua: holder +
kamera + RenderTexture `NxAvatarPreview` BUKAN anak GameObject pemegang komponen, jadi
mereka bocor setiap controller dibangun ulang. `OnDestroy` controller hanya boleh ada
sekali per partial class; sekarang di `NexusLobbyController.Stage.cs:339-345` ia
menghancurkan `_stageAv` DAN `_brStage`. `NxBattleRoomStage` sendiri punya
`OnDestroy` yang melepas seluruh `_owned` + `_camGo` + `Target`, dan tesnya
mengunci: `Assert.IsNull(GameObject.Find("NxBattleRoom_Cam"), "kamera bocor")`.

### 18.5 Desain kedua: `NxBattleRoomStage` — enam podium, satu kamera

`Assets/QuantumUser/View/Nexus/NxBattleRoomStage.cs` → **assembly `Quantum.Unity`**,
bukan `Assembly-CSharp`. Konstanta kelas (OBSERVED):

| Konstanta | Nilai |
|---|---|
| `Slots` | 6 |
| `Layer` | **29** |
| `Origin` | (0, −4000, 0) |
| `Aspect` | 16 / 9 |
| `PadTop` | 0.09f (tebal podium) |
| `Blue` / `Red` / `ReadyGlow` | (0.227, 0.608, 1) / (0.91, 0.29, 0.29) / (0.30, 1, 0.72) |

**Kalibrasi terhadap gambar latar**, bukan selera — semua konstanta kamera diturunkan
dari lingkaran lantai di `BattleRoomBg_Stage.png` dengan jari-jari `R = 4.65f`:
FOV **38°**, menunduk **5°**, tinggi kamera **0.39 R**, jarak **1.966 R**, jari-jari
podium `PadR = 0.62f`. Posisi kursi Tim Biru ada di tabel `Seat` sebagai
`(letak mendatar di gambar 0..1, jarak dari kamera / R)` — kursi 0 depan, 1 samping,
2 belakang; Tim Merah dicerminkan lewat `team == 0 ? side : -side` dan diserongkan
**±20°** ke tengah.

**Satu kamera untuk enam karakter.** `NxBattleRoomStage.Ensure()` membuat
`NxBattleRoom_Cam` (layer 29, `cullingMask = 1 << 29`, `backgroundColor` alpha 0,
`allowMSAA`, `depth = −20`, near 0.3 / far 40) dan
`main.cullingMask &= ~(1 << Layer)`. Setiap aktor adalah `NxAvatarPreview` dengan
`SharedCam = Cam`, jadi `Ensure()`-nya **melewati** pembuatan holder-kamera-RT sendiri
(`NxAvatarPreview.cs:132`, `:147`) dan `ShowLook` **melewati**Decor/Backdrop
(`:607`, `:609`) supaya tidak ada properti yang menempel di dunia yang salah. Itu
sebabnya `SharedCam` harus ada — sebelumnya `NxAvatarPreview` selalu satu-kamera-per-instance.

API baru di `NxAvatarPreview` untuk ini (semuanya OBSERVED):
`SharedCam` (field), `HeadY()` (posisi tulang `Bip01 Head`), `MeasureHead()` (puncak
rambut/topi di atas kepala), `FitInside(maxTop, maxHalfWidth)`.

**Urutan render queue wajib**, dan ini jebakan yang sudah ketemu: slab podium **1890**,
cahaya lantai **1900-1902**, karakter **2000**, kerucut cahaya **2950**.
`Nexus/VfxGlow` selalu menembus (`ZTest Always`), jadi cincin harus digambar
**SEBELUM** karakter — kalau sesudah, cincin menimpa kaki.

**Cahaya sebagai umpan balik keadaan.** `Light(dt)` memetakan: kosong **0.25**,
terisi **1.0**, SIAP **1.35** + denyut `0.75 + 0.25·sin(4.5t)` pada `ReadyRing`.
Warnanya di-`Paint` lewat `uv2.x` (kekuatan per tingkat) sehingga satu mesh bisa
memudar bertingkat. `Level` di-`MoveTowards` 3/satuan, `Top` (puncak kepala) di-`Lerp`
`1 − e^(−8·dt)` dan di-clamp 0.5..2.4 — jadi papan nama mengikuti rambut yang
bergerak, bukan angka tetap.

**Rakit satu per bingkai.** `SetSlot` hanya menandai `p.Build`; `Update()` merakit
satu antrean per frame (`BuildActor` → `break`). Itu sebabnya `Flush()` ada untuk tes
dan gambar paksa. `SetSlot(i, used, key, ready, build)` keluar lebih awal bila `key`
sama, jadi kosmetik yang diganti tidak merakit ulang orang yang sama.

### 18.6 Tata letak: latar, RenderTexture, dan papan nama pada SATU kotak 16:9

`BattleRoomBg_Stage.png` hanya berisi ruangan dan lantai kosong; kamera panggung
sudah dicocokkan ke lingkaran lantai di gambar itu, jadi **gambar dan RenderTexture
WAJIB dipasang pada kotak 16:9 yang sama** (`NxBattleRoomStage` header comment).
`LayoutBattle` (`NexusLobbyController.BattleRoom.cs:85-90`) melakukan itu:

```
rw = max(w, min(h·16/9, w·1.1));  rh = rw·9/16
_brRect.left = (w − rw)/2;  _brRect.top = (h − rh) · (rh >= h ? 0.72 : 0.5)
_brStage.SetWidth(round(rw · Screen.width / w))     // 1280..2048, dibulatkan ke kelipatan 16
```

Kelebihan tinggi dibuang **dari langit-langit** (`0.72`), bukan dari lantai — supaya
podium samping tidak terpotong di layar 4:3. `SetWidth` meng-clamp 1280..2048 dan
membulatkan ke kelipatan 16, lalu mengganti `Target` bila lebarnya berubah
(lama di-`Release` + `Destroy`).

Papan nama **bukan** elemen USS yang di-layout: `SeatHud` (`br-over` untuk ★/SIAP,
`br-plate` untuk nama + hero + status, `br-empty` untuk "SLOT KOSONG") diposisikan
tiap bingkai dari proyeksi 3D — `HeadPoint(i)` dan `PlatePoint(i)` memanggil
`Cam.WorldToViewportPoint` lalu menukar y (`1 − v.y`) karena viewport Unity dari
bawah sedangkan UI Toolkit dari atas. `.br-plate` memakai `translate: -50% 0` supaya
terpusat di titik itu, dan `.br-name` / `.br-sub` memakai `text-overflow: ellipsis`
+ `white-space: nowrap` — **jadi temuan peer nomor 4 (strip dua baris membuat antar
kartu tidak sejajar) tidak bisa muncul lagi**: papan namanya satu baris dengan elipsis,
bukan kartu dengan strip.

Gerbang hidup/mati ada dua dan keduanya perlu: `TickBattleStage`
(`CoversLobby(_partyScreen) && !FullPageOpen() && _roomActive && !_roomMinimized`)
memanggil `SetOpen`, dan `SetOpen(false)` mematikan `Cam.enabled` **plus**
`Active` semua aktor. `ShowEl(_brHost, _roomActive)` terpisah karena mode
"Segera Hadir" memakai layout yang sama tanpa room.

### 18.7 Origin + layer: tabel yang diperbarui

`NxAvatarPreview.Ensure()` membangun holder + kamera + RenderTexture **sendiri** per
instance, dengan `_cam.cullingMask = 1 << _layer` dan
`mainCam.cullingMask &= ~(1 << _layer)`. Dua instance pada layer yang sama akan
saling terlihat di kamera masing-masing — itu sebabnya `Origin` dan `LayerIndex`
bersifat per instance dan HARUS disetel sebelum `Ensure()`. Kecuali kalau
`SharedCam` disetel, dan itu jalan yang dipakai panggung Match Room.

| Instance | Origin | Layer | Pemilik |
|---|---|---|---|
| Pratinjau Inventory / Shop / Quick Preview | (0, −2000, 0) `PreviewOrigin` | `"UIFX"` = 7 (`LayerIndex = -1`) | `Inventory.cs` / `ShopV2.cs` / `QuickPreview.cs` |
| Panggung lobby | (0, −3000, 0) `StageOrigin` | `StageLayer()` → **30** | `Stage.cs:262` |
| Profil / profil pemain lain | (0, −4000, 0) | 7 (`LayerIndex` tidak disetel) | `ProfileController.Look.cs:55` |
| **Panggung Match Room (6 aktor, 1 kamera)** | (0, −4000, 0) `NxBattleRoomStage.Origin` | **29** (`SharedCam`) | `NxBattleRoomStage.cs:16` + `BattleRoom.cs:78-82` |
| Tes PlayMode efek | (0, −6000, 0) | **28** | `NxAvatarFxTests.cs:16` |
| Tes PlayMode latar + Shop | (0, −7000, 0) | **27** | `NxBackdropShopTests.cs:16,29` |
| Tes PlayMode panggung | (0, −3000, 0) | **30** | `NxStageTests.cs:50` |

Tiga catatan terhadap tabel versi sebelumnya, ketiganya karena berkas berubah:

- Baris "Tes PlayMode peer (0,−4000,0) layer 29 — `NxAvatarFxTests.cs:16`" **salah**:
  tes itu memang sengaja dipindah peer ke (0, **−6000**, 0) layer **28**. Yang
  menempati (0,−4000,0)/29 adalah panggung Match Room, dan docs/39 §14 sudah
  menuliskan aturannya: "Origin (0,-4000,0), layer 29; **tes lain jangan memakai
  pasangan itu**."
- Baris "Kartu Match Room (0,−5000,0) layer 28 — `BattleLookLayer()`" **hilang**
  bersama kartunya. `BattleLookLayer()` memindai 30→9 melewati layer panggung dan 29;
  fungsi itu tidak ada lagi, jadi layer 28 sekarang hanya milik `NxAvatarFxTests`.
- **Layer 27 terisi** oleh `NxBackdropShopTests` (§18.11). Urutan pemakaian sekarang:
  7 (pratinjau Inventory/Shop/Profil), 27 (tes latar + Shop), 28 (tes efek),
  29 (panggung BATTLE), 30 (panggung lobby + tes panggung). Tidak ada bentrok —
  pasangan (0,−4000,0)/29 hanya dipakai panggung BATTLE, dan pasangan
  (0,−3000,0)/30 dipakai panggung lobby **dan** tesnya, yang tidak pernah hidup
  bersamaan di luar tes (§18.10 poin 5).

Layer 8..31 semuanya tanpa nama di `ProjectSettings/TagManager.asset` (OBSERVED:
0 Default, 1 TransparentFX, 2 Ignore Raycast, 4 Water, 5 UI, 7 UIFX).

### 18.8 Portrait hero: satu klaim yang salah, dan ukurannya

Klaim yang tertulis di §18 versi sebelumnya — "PNG 1024×1024, kepala sampai kaki
mengisi seluruh kotak, alpha bbox `alice` x211-701 / `anubis` 45-699 / `titan`
63-940 dari 1024" — **benar untuk korpus, salah untuk dua hero Nexus.** Diperiksa
ulang:

- `HeroTex` (`NexusLobbyController.Inventory.cs:155`) memanggil
  `NxAssetLoader.Portrait(NxAssetLoader.Slug(h.name))`. `Slug("TITAN-01")` =
  `titan-01` dan `Slug("PULSE-X")` = `pulse-x`. **Keduanya tidak ada** di
  `Assets/NexusCache/ls-portraits/` (219 berkas; `titan.png` ada tapi itu hero
  korpus `heroId 116`, bukan TITAN-01).
- Corong kedua `NxAssetLoader.Texture(h.portrait)` mencari
  `Assets/NexusCache/ls-assets/hero_titan.png` / `hero_pulse.png` — juga **tidak ada**.
- Jadi keduanya jatuh ke `Resources.Load<Texture2D>("hero_titan" / "hero_pulse")` →
  `Assets/NexusUI/Resources/hero_titan.png` dan `hero_pulse.png`, ukurannya
  **432×578, bukan 1024×1024**.

Alpha bbox terukur (Python, PNG decoded, ambang alpha > 8):

| Berkas | Ukuran | x | y | Artinya |
|---|---|---|---|---|
| `Resources/hero_titan.png` | 432×578 | 7-421 | 38-**526** | **51 baris kosong di bawah kaki** — subjek tidak menyentuh dasar gambar |
| `Resources/hero_pulse.png` | 432×578 | 21-372 | 38-**577** | sampai baris terakhir |
| `ls-portraits/alice.png` | 1024×1024 | 211-701 | 59-977 | korpus |
| `ls-portraits/anubis.png` | 1024×1024 | 45-699 | 114-922 | korpus |
| `ls-portraits/titan.png` | 1024×1024 | 63-940 | 135-911 | korpus |

Yang **tidak** bisa dijelaskan pengukuran ini: laporan peer "PULSE-X hanya terlihat
sampai paha". bbox-nya menyentuh baris terakhir, jadi dengan `scale-and-crop`
seluruh 578 baris terpetakan ke kotak — bukan pemotongan CSS. Kalau itu masih
terlihat, sumbernya isi sprite-nya, bukan `-unity-background-scale-mode`. Dicatat
apa adanya, bukan ditutup.

Dan yang membuat seluruh pertanyaan ini jadi moot: **portrait hero tidak dipakai
lagi.** Podium merakit `ShowHeroModel` (§18.5), dan TITAN-01 / PULSE-X tidak punya
`mesh` di katalog (§17.9 poin 4) sehingga jatuh ke badan standar.

### 18.9 Verifikasi

- `bash game/tools/_csc/check.sh` → **4/4 assembly, 0 error** (semua warning
  pre-existing: `CS2023`, `CS0162 NexusMetaUI.cs(40,13)`, `CS0618
  unityBackgroundScaleMode`). Berkas baru sudah masuk array `check.sh`:
  `NxBattleRoomStage.cs` → `NEW_SRC` (Quantum.Unity),
  `NexusLobbyController.BattleRoom.cs` → `AC_SRC` (Assembly-CSharp),
  `NxBattleRoomStageTests.cs` → `TEST_SRC`.
- Suite backend peer: **197/197** dengan `CapFor = 6` dan `ApiTests.cs:1085`
  mengunci 6.
- PlayMode peer: **53/53**, termasuk tiga tes `NxBattleRoomStageTests` yang mengunci
  hal-hal yang mudah bocor: latar ada dan **16:9**; enam podium simetris
  (`−a.x == b.x`, z sama, y = 0), semua `Renderer` di layer 29, `PlatePoint(i)` di
  dalam gambar; kaki di permukaan podium (`Origin.y + PadTop`, toleransi 0.12),
  kepala di dalam gambar, `ProbeNonBlackPercent` naik saat karakter terakit, SIAP
  lebih terang dari terisi lebih terang dari kosong, `SetOpen(false)` mematikan
  kamera + aktor, `SetSlot(…, null, …)` membersihkan aktor, dan `Destroy` tidak
  meninggalkan `NxBattleRoom_Cam`.
- `NxStageTests.PanggungLobby_MouseCaptureLepasSesudahDrag` diperbaiki atas diagnosis
  peer — `UIDocument` tanpa `PanelSettings` menghasilkan `rootVisualElement` **ada**
  tetapi `.panel` **null**, jadi `CaptureMouse` tidak akan pernah terpasang.
  Sekarang `doc.panelSettings = ScriptableObject.CreateInstance<PanelSettings>()`
  + toggle `enabled`, dan `PanelSettings` ikut di-`Destroy`. **Lulus** (bagian dari
  53/53).
- **Belum di-commit.** Peer melaporkan semuanya hijau tetapi user mau melihat dulu di
  Play Mode; belum ada commit.
- Satu temuan kecil yang ikut tercatat: `BattleRoomBg_Stage.png` adalah
  **JPEG** (magic `FF D8 FF E0` + JFIF, SOF0 2688×1512 = 16:9, 2.416.053 byte)
  dengan ekstensi `.png`. `Texture2D.LoadImage` menerima keduanya jadi tes lolos,
  tapi ekstensinya berbohong — dan 2688×1512 adalah ukuran yang sama dengan latar
  panggung lobby (`StageBgW/H`).

### 18.10 Yang masih menggantung (JUJUR)

1. **Belum ada satu pun screenshot panggung.** Semua angka §18.5-18.6 dari kode dan
   tes, bukan dari render. Peer melaporkan "user mau melihat dulu di Play Mode".
2. **Layar 4:3 belum diukur.** `LayoutBattle` memilih `top` dengan faktor `0.72`
   hanya kalau `rh >= h`; pada 1024×768 belum dipastikan podium samping tidak
   terpotong.
3. **`CapOf` untuk room lama belum diuji.** Room bersimpan `Capacity = 4` atau `5`
   seharusnya dilaporkan 6; tidak ada tes yang membaca jalur itu (§17.9 poin 2).
4. **TITAN-01 / PULSE-X di podium = badan standar tanpa kosmetik.** Dua hero
   starter justru yang paling sering dipakai. Kalau user ingin mereka terlihat
   beda, yang perlu ditambah adalah `mesh` di `catalog.json` — bukan kode.
5. **Dua instance layer 30.** `StageLayer()` dan `NxStageTests.cs:50` sama-sama
   memakai 30 dengan origin −3000. Di luar tes keduanya tidak pernah hidup
   bersamaan, tapi belum diuji.
6. **`_partySub` masih punya tiga penulis** dan yang paling tua
   (`Room.cs:597`, `OpenJoinedRoom`) menulis tanpa angka dan tidak pernah
   disegarkan (§17.4). Kosmetik, tapi tidak rapi.
7. **`SharedCam` membuat `NxAvatarPreview` tidak mandiri.** Instance dengan
   `SharedCam != null` tidak punya `Target` sendiri dan tidak membangun
   Decor/Backdrop. Semua pemanggil lain mengasumsikan `Target != null`
   (`Nx3DView.Fit` hanya memeriksa `a.Target != null`, tapi `SetSize` memanggil
   `Ensure()` yang kini memilih cabang lain). Belum ada tes yang mengunci
   `SharedCam` + `SetSize` bersamaan.

### 18.11 Sesudah §18: `Nexus/DepthFloor`, `farClipPlane`, dan latar Shop (2026-12-23)

Peer melanjutkan di berkas yang tadi dikunci (`NxAvatarPreview.cs`, `NxAvatarLook.cs`,
`NexusLobbyController.Stage.cs`, `Shop/*`, `ShopService.cs`, `catalog.json`).
Rinciannya di **docs/39 §14-15**; yang dicatat di sini hanya yang ranahnya docs/38 —
berkas aset, shader, dan angka yang tidak disebut di docs/39.

**Shader baru `Nexus/DepthFloor`** — `Assets/NexusUI/Shaders/NexusDepthFloor.shader`:

```hlsl
Tags { "RenderType" = "Opaque" "Queue" = "Background" }
Pass { Cull Off ZWrite On ColorMask 0 }
```

Lantai tak terlihat: **hanya menulis kedalaman**, jadi efek gerakan yang menjulur ke
bawah telapak kaki terpotong di permukaan lantai dan tidak ikut tergambar di bawah
podium. `ColorMask 0` berarti tidak ada warna yang ditulis sama sekali — Quad-nya
tidak pernah terlihat, hanya kedalaman yang ia tulis. Helper-nya satu fungsi statis,
`NxAvatarPreview.BuildDepthFloor(layer, parent, at, size)` (`NxAvatarPreview.cs:358`):
Quad primitif, collider dibuang, `Quaternion.Euler(90,0,0)` (terlentang),
`localScale = (size, size, 1)`, dan **`renderQueue = 1000` disetel di material**
menimpa `Queue = Background` milik shader.

Dipakai di **tepat dua layar**, dan itu penting — instance lain tidak punya lantai
kedalaman sama sekali:

| Pemanggil | Dari | Posisi | Ukuran |
|---|---|---|---|
| `NxAvatarPreview.cs:354` | **di dalam `ShowContactShadow()`**, bukan `Ensure()` | `Origin + (0, −0.03, 0)` | 30 |
| `NxBattleRoomStage.cs:52` | `Ensure()` panggung, materialnya masuk `_owned` | `Origin + (0, −0.01, 0)` | 30 |

Satu-satunya pemanggil `ShowContactShadow()` adalah `NexusLobbyController.Stage.cs:167`
(panggung lobby), jadi pratinjau Inventory / Shop / Quick Preview / Profil **tidak**
memiliki lantai kedalaman. `ShowContactShadow` juga keluar lebih awal bila
`_shadow != null || sh == null` — idempoten, dan bila shader-nya tidak ketemu maka
bayangan **dan** lantai kedalaman sama-sama tidak dibuat.

**`farClipPlane` tidak lagi konstan.** Dua tempat, keduanya sekarang
`Mathf.Max(..., PropFar())`: `NxAvatarPreview.cs:320` (`Max(40f, PropFar())`) dan
`:391` (`Max(_dist * 2.5f + 14f, PropFar())`). `PropFar()` (`:324`) menghitung
`Dot(bounds.center − posisiKamera, forward) + |extents.x·f.x| + |extents.y·f.y| +
|extents.z·f.z| + 10` untuk tiap prop — jadi batas pandang selalu memuat seluruh
pajangan **dan** latar, yang tepi depannya sekarang 1,6 m di belakang karakter
(docs/39 §15). Itu sebabnya latar boleh berdiri lebih jauh tanpa terpotong.

**Tes baru `Assets/Tests/PlayMode/NxBackdropShopTests.cs`** (sudah masuk `TEST_SRC`
di `check.sh`): origin **(0, −7000, 0)**, layer **27**, `ClearColor` alpha 0,
`FrameHeadroom = 1.08`, `SoundOn = false`. Dua `[UnityTest]`:
`Latar_UtuhDalamPandangan_DanTidakMenumpuk` dan
`Shop_ItemDimiliki_TetapTampil_KecualiDisembunyikan`.

Yang TIDAK dicatat di sini karena ranahnya docs/37/39, bukan skema aset: Shop
menampilkan barang yang dimiliki (`DIMILIKI` / `DIPAKAI` / `DISEWA`), `ShopService`
mengizinkan perpanjang sewa, item **176000** (`construct_bg_mask`) tidak dijual lagi
tetapi berkas + kepemilikan lamanya tetap, dan tiga item `Latar` hasil audit
(`caribeanbay03_top`, `caribbeanbay_bg_01`, `construct_bg_mask`) beserta
`tools/bake_two_layer.py` — semua ada di docs/39 §15.
