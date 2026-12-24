# REA sesi 4 — Sistem LostSaga: model, animation, VFX, skillset, combo, damage, health, relix, mapping, openworld, map (2026-12-19)

> Laporan sesi 4 (lanjut `rea-2026-12-07-temuan.md` §1–§11). Fokus permintaan user: **semua sistem
> based di LostSaga** + rencana implement untuk Nexus Saga. Disiplin sama: REA read-only, salinan
> artefak di `C:\Users\US3R\rea-work`, label **OBSERVED / DERIVED / INFERRED / PROPOSED / UNKNOWN**,
> riset tidak menyentuh kode game.
>
> Target sesi 4: `lostsaga.exe` (packed), `io3dengine.dll` (dibuka ulang dari snapshot),
> `iopac.dll` (reader paket), `rs.iop` + `map.iop` (paket data), `opcode.dll` (belum diprobe).

---

## 0. Status target (OBSERVED)

| Target | Status | Konsekuensi |
|---|---|---|
| `lostsaga.exe` | **packed** (22 prosedur, 48 string; section `usesrdol/dhreteyn/tdb`) | string gameplay tidak ada di exe → data = paket + engine |
| `io3dengine.dll` | bersih (RTTI C++ penuh, PDB `io3DEngine.pdb`) | arsitektur sistem terbaca penuh (§3) |
| `iopac.dll` | **`.text` ter-pack**: raw 110.080 B < vsize 270.336 B, entropi 7.98; RTTI `.rdata` utuh (`ioPac`, `CBigPac`) | kode reader tidak bisa didecompile → codec paket = UNKNOWN (§5) |
| `rs.iop` (458 MB, 49.510 entri) | ~~payload = codec proprietary~~ → **PECAH** (§9): password `RebirthPW1`, `GetBuffer` = plaintext+decompress | **48.914 file terekstrak penuh** ke `extracted\rs\` (§10) |
| `map.iop` (1.14 GB, 37.686 entri) | idem | **37.329 file terekstrak penuh** ke `extracted\map\` (§10) |
| `opcode.dll` | entropi 6.03, raw≈vsize → bersih | belum diprobe sesi ini (backlog) |

---

## 1. Format paket `.iop` (OBSERVED — pemindaian manual, bukan bundle)

- ZIP-like nyata: local header `PK\x03\x04` (flags=0, method=8, csize/usize=0 di header),
  **nama = run ASCII-printable variabel** tepat setelah header; field `nlen/xlen` sampah
  (lokal selalu 20/11, CD selalu 20/20 — nama nyata lebih panjang, mis.
  `config/lsc_map_construct_ai.ini` 31 karakter).
- Payload berakhir di **data descriptor** `PK\x07\x08` + `crc32` + `csize` + `usize` (12 B);
  `csize` = panjang payload fisik; `crc/usize` = plaintext. CD + EOCD konsisten (49.510 entri).
- Entri direktori = method 0 kosong (mis. `config/`, `resource/`).
- Descriptor memberi oracle CRC per entri → dipakai semua uji codec §5.

---

## 2. Inventaris aset & data (OBSERVED — hitungan folder paket)

**`rs.iop`** (karakter + sistem + config):

| Folder | Entri | Isi menurut nama |
|---|---|---|
| `resource/animation` | 17.096 | klip animasi (subfolder a–z) |
| `resource/effect` | 12.904 | VFX per hero/monster/item |
| `resource/material` | 9.719 | material |
| `resource/model` | 1.974 | model |
| `config/*` | 5.902 | `mercenary` 2.145 · `mode` 1.204 · `monster_defen` 659 · `fieldnpc` 345 · `sp2_*` (skill, buff, char, stat_attr, attack_at, camera_ev, shake_cam, 3deffect, map_event, …) · `lsc_map_*` · `goodslist/goodsname` · `ladder_config` · `party_config` |
| `xml/` | 788 | UI window + `ai/` 142 + `customtournament` 13 |
| `resource/mesh` | 496 · `resource/skeleton` | 372 | mesh & skeleton |
| `shader/` | 238 | `animate*/static*` (toonshade, glow, outline, specular, vcolor), `bloomfilter`, `gaussianblur`, `lightmap*`, `decaltoon`, `billboard`, `patchmorph` |
| `scripts/` | 7 | `skilldata.lua`, `buffskill.lua`, `attackskill.*`, `skillmanager*`, `math.lua`, `itemdrop.lua` |

**`map.iop`** (dunia/stage):

| Folder | Entri | Catatan |
|---|---|---|
| `resource/texture` | 16.531 | `.dds` (termasuk `_hw` = half-res) |
| `resource/mesh` | 13.056 | geometri map |
| `resource/material` | 3.154 | |
| `resource/wave` | 2.189 | **UNKNOWN** (kemungkinan wave/terrain air; nama tidak menjelaskan) |
| `resource/effect` | 1.438 · `model` 944 · `animation` 241 · `skeleton` 114 | aset stage |
| `resource/tables` | 9 | `.dat`: `lsc_accessory`, `lsc_accessory_info`, `lsc_excavation_grade/info`, `lsc_new_gashapon_info`, `lsc_practice`, `lsc_snakeladders_move/reward` |
| `resource/text.txt` | 1 | |

**Bacaan DERIVED:** `map.iop` = dunia/stage (mesh+texture+tables+lightmap shader); `rs.iop` =
karakter/sistem + **semua config & script gameplay**. Jadi "openworld/map system" LostSaga =
aset di `map.iop` + konten field di `config/` (npc/mercenary/monster/mode) — keduanya data-driven.

---

## 3. Arsitektur sistem engine (OBSERVED RTTI `io3dengine.dll`; ev `ev_13b03c86…`, 1.095 prosedur / 33 kelas)

| Kelas (jumlah method) | Peran | Method kunci (OBSERVED) |
|---|---|---|
| `ioEntityGroup` (138) | **manager entri scene** | `AddEntity`, `AddAnimation`, `AddEntityEvent`, `AddDecal`, `AddEdgeRender`, `AddRopeSpringCurve`, `AddWorldForce`, `AttachEffect`, `CacheBipedMatrices`, cek culling per entri, `ClearActionAni`, `ClearAllLoopAni(ExceptOne)` |
| `ioSkeleton` (28) | **rangka + biped + rope** | `CreateBiped`, `GetBiped(Cnt/Index)`, `BlendBiped`, `LockBlend`, `GenerateBipedList`, `ClearBipedList`, `AddRopeSpringCurve`, `HasRopeSpring`, `DebugRopeCollisionBox`, `AddWorldForce`, `IsLinkedSkeleton`, `ReleaseExtraRotate` |
| `ioMesh` (45) | mesh + **soft skinning** | `AddControlPoint`, `GetControlPointList`, `AddSoftVertexBuffer`, `BuildSoftSkinningBuffers`, `CheckSoftNormalBuffer`, `CreateSubMesh`, `GetBipedNameList`, bound box/radius |
| `ioAnimation` (41) | **klip animasi berbobot** | `ExecuteAni`, `BlendSkeleton`, `BuildAniTrackList`, `GetAniTrack`, `GetTrackCount`, `GetTrackWeight`, `ForceWeight`, `GetTimeRate`, `GetTimeFactor`, `EndLoop`, `GetEventCnt/GetEventTime`, `ForceEndAction` |
| `ioAnimationEvent` + `ioAnimationEventManager` (36) | **event animasi dari file data** | `LoadFile`, `isAnimationEventFile`, `CreateAnimationEvent`, `GetAnimationEventByName`, `SortEventTimeList`, `ReserveAniEventCount`, `ConverEventName` |
| `ioEffect` + `ioEffectFactory` (133) | **VFX komposit** | `AddModelSystem`, `AddParticleSys`, `CreateLightSystem`, `CheckEffectStop`, `CheckCullEachSystem`, `CheckCreateLightState`, `ChangeEffectDirection`, `AttachEffect`, `EnableEffectLightCreation`, `Destroy*System` |
| `ioModelParticleSystem` / `ioModelEmitter` / `ioModelEmitCommand` (205) | partikel gaya Ogre | emitter/command per sistem |
| affector (21+20+18+16+15+11) | modifier partikel | `ioModelBipedTrailAffector` (trail terikat rangka), `ioModelLinearForceAffector`, `ioModelScaleAffector`, `ioModelRotateAffector`, `ioModelParticleAffector`, `ioModelEmitAffector` |
| `ioMeshTrailer` / `ioMeshTrailDataManager` / `ioMeshControlPoint` | trail mesh + control point | ribbon/trail VFX |
| `ioAnimatePlane` / `ioAnimateFXManager` / `ioRcAnimatePlane` | plane beranimasi (billboard/decal) + manager FX | |
| `ioModelParticle` (25) | partikel sebagai entri | `SetEntity`, `SetParent`, `GetParticleColor`, `SetAlphaRate`, `Rotate`, `SetRotateSpeed`, `TimeRate`, `HasSkeleton`, `UpdateWorldTransform` |
| `ioRenderSystem` / `ioRenderQueue` / `ioRenderable` / `ioRenderTexture` / `ioRenderOperation` (122+18+15+15+15+2) | layer render queue-based | |
| `ioBulletWorld`, `btDynamicsWorld`, `btCollisionWorld` (RTTI) | fisika (sesi 1–3) | |

**Bacaan arsitektur (DERIVED):** LostSaga = scene-graph entri (`ioEntityGroup`) di atas render
queue + fisika Bullet; animasi = **track berbobot + time-rate + event dari file** (cue hit/VFX/sound
datanya, bukan kode); VFX = **komposit model-system + particle-system + light** per efek dengan
affector (termasuk trail yang terikat rangka); jiggle/rope hidup di `ioSkeleton`
(`AddRopeSpringCurve` — menyambung temuan rope sesi 2–3) dan `ioMesh` soft-skinning; semuanya
**client-only** (presentasi), konsisten dengan aturan Quantum docs.

---

## 4. Sistem yang diminta → lokasi & status

| Sistem | Lokasi di LostSaga | Status sesi 4 |
|---|---|---|
| **model** | `rs.iop resource/model+mesh+skeleton+material`; engine `ioMesh/ioSkeleton/ioEntityGroup` | arsitektur OBSERVED (§3); format biner aset = codec (§5) |
| **animation** | `resource/animation` 17.096; engine `ioAnimation` + `ioAnimationEvent(s)` (event dari file) | OBSERVED; aturan "animasi = data + tick" (§6) |
| **vfx** | `resource/effect` 12.904+1.438; `shader/` 238 (toon/glow/bloom/lightmap/outline/decal); engine `ioEffect/Factory/ModelParticle*/affector`; skema tabel AyoDance `AvTblPtLst.dat` (sesi 1) | OBSERVED arsitektur + skema data siap |
| **skillsets** | `config/sp2_skill.ini`, `sp2_skill_man*`, `sp2_skill_npc*`; `scripts/skilldata.lua`, `buffskill.lua`, `attackskill.*`, `skillmanager*`; `xml/accessoryskillli*`, `xml/skilllistwnd.xml`, `xml/individualityski*` | sisi data **terblokir codec**; sisi engine = anim event + attach effect |
| **combo** | `scripts/attackskill.*`, `config/sp2_attack_at*`; model cancel = Ikemen (OBSERVED sesi 1) | separuh: mekanisme OBSERVED dari Ikemen; angka LS terblokir |
| **damage** | `config/sp2_stat_attr*`, `sp2_buff*`, `xml/battleinfownd`, `xml/roundstatemainw*`; rumus acuan = Ikemen `combat-tuning.json` + docs/13 | angka LS terblokir codec |
| **health status** | `config/sp2_char.ini`, `sp2_char_awak*`, `xml/centerkillinfown*`, `xml/bossmonstergauge*`, gauge/room window | terblokir codec |
| **relix mode** | 0 hit di 4 sumber: exe packed, string engine, nama `rs.iop`+`map.iop` (`relix|relax|relic`) | **UNKNOWN → pertanyaan user** |
| **mapping system** | `config/lsc_map_construct_ai.ini`, `lsc_map_cube_ai.ini`, `lsc_map_forest_ai.ini`, `area_weapon` (8), `sp2_map_event*`, `xml/minimap.xml`, `shader/lightmap*` | inventaris OBSERVED; isi ini terblokir codec |
| **openworld** | `config/fieldnpc` 345, `config/mercenary` 2.145, `config/monster_defen` 659, `config/mode` 1.204, `sp2_excavatio/fishing/race/timegate/towerdefe/survival_*`, `xml/pve_navi_*` | inventaris OBSERVED; konten field = data terblokir |
| **map system** | `map.iop` mesh 13.056 + texture 16.531 + `resource/tables` 9 `.dat` + `text.txt`; `shader/lightmap*` | OBSERVED inventaris; format `.dat`/mesh terblokir codec |

---

## 5. Codec payload `.iop` — **UNKNOWN** (semua uji negatif; oracle = CRC+usize descriptor)

Uji yang dijalankan (rs.iop; entri uji `ladder_config` 493→760, `sp2_skill.ini` 3851→48075,
`lsc_ui_guide` 49→35):

1. inflate raw / zlib / gzip per entri → gagal semua.
2. XOR / ADD / SUB single-byte (256) → gagal.
3. XOR periodik L=2,3 (brute penuh) → gagal.
4. RC4: 16 key global (`iopac`, `LostSaga`, `valofe`, …) + key per entri (crc LE/BE, nama) → gagal.
5. Pre-transform (delta, tukar nibble, bit-reverse, −1, ~) × grid LZSS (polaritas flag × 3 encoding
   match × minlen 2/3) × 3 file → gagal (panjang decode terbaik ±6 vs 760).
6. LZ4 block → gagal.
7. **Satu stream deflate bersambung** atas seluruh payload (453.392.915 B) → gagal sejak byte awal
   (`invalid code lengths set`).
8. Entri stored (method≠8 non-kosong) → tidak ada (hanya direktori kosong).
9. `.text` iopac.dll di-inflate zlib → gagal (ter-pack, bukan zlib).

**Kesimpulan DERIVED:** codec proprietary di dalam `iopac.dll` ter-pack (kode tak terbaca).
**Akibat:** nama/jumlah/desimal/crc terbaca; **isi** config/script/aset belum. Backlog: pecah codec
atau dump runtime → lalu baca ±20 file config kunci (§4 kolom skillset..map).

---

## 6. Rencana implement (Nexus Saga) — "lets start implement"

Peta ke docs yang ada (06 kamera/arena, 08 combat/gear, 13 frame data, 19 animasi, 21 pipeline
aset) + antrean T:

1. **Scene & entitas (pola `ioEntityGroup`)** → registry entri Nexus: entitas Quantum = state sim;
   layer Unity = view. Aturan repo tetap: presentasi (jiggle/VFX/trail) **tidak** menulis state sim.
2. **Animasi controller (pola `ioAnimation` + `ioAnimationEvent`)** → skema file event animasi
   (nama event + daftar waktu + sorted) = **cue** hit/VFX/sound/footstep per klip; event dari data,
   durasi dalam tick (docs/13 §5), bobot track + time-rate = blending & slow-mo (juice docs/08).
3. **VFX komposit (pola `ioEffect`)** → satu efek = model-system + particle-system + light;
   parameter deklaratif berentang (skema AyoDance `AvTblPtLst.dat`, sesi 1) + pool runtime;
   affector = modifier (linear force/scale/rotate/emit/biped-trail) → trail terikat rangka =
   trail senjata/jubah.
4. **Rangka/biped (pola `ioSkeleton`)** → 2 base body rangka identik (docs/10); `BlendBiped/LockBlend`
   = transisi hero-swap (menyambung §4 knowledge: TagIn Ikemen + cooldown PROPOSED);
   `AddRopeSpringCurve` = jiggle rambut/jaket memakai angka sesi 2–3 (gravity 9.0, stiffness 0.5,
   dead-band 5%, cap 130/80, substep 1/60).
5. **Soft skinning (pola `ioMesh::BuildSoftSkinningBuffers`)** → mesh jiggle (jubah/dada) di layer
   render fixed-point; collider = sphere/pushbox (temuan OBB sesi 1–3).
6. **Map & openworld** → map = mesh+texture+tables+lightmap; konten field (npc/mercenary/monster/
   mode) = **data server** (ASP.NET) + aset client; hazard/rotasi arena = docs/06 + kebutuhan A3.
7. **Angka skill/combo/damage/health** → tunggu codec (§5); sementara pakai Ikemen
   `combat-tuning.json` + tabel docs/13 (sudah OBSERVED).
8. **Hook milestone:** poin 2–5 masuk T2 (combat end-to-end); poin 1,6 = sesudah milestone (S/A);
   poin 7 = R (balance data).

**Pertanyaan user (belum diputus):**
- K1: "relix mode" = sistem apa? (0 hit di semua sumber; kemungkinan istilah internal/brand.)
- K2: codec `.iop` dipecah statis (bedah iopac ter-pack / Hopper manual) atau cukup dump runtime?
- K3: `resource/wave` (2.189 entri) diperlakukan sebagai apa — terrain/water wave atau audio wave?

---

## 7. Ledger bukti sesi 4

| ev | Klaim |
|---|---|
| `ev_1970db26…` | RTTI iopac: class `ioPac` + method (`GetPac`, `GetPacHasFile`, `PacPieceFile`, `LoadDeleteList`, …) |
| `ev_3b2f5851…` | daftar prosedur `CBigPac` (OpenBigPac, OpenBigPacInMemory, LoadDividePackFile, GetBuffer, GetFileCRC, DestroyZip, …) |
| `ev_bfde96f1…` | decompile `CBigPac::OpenBigPac` = bad-data (`.text` ter-pack) |
| `ev_3accf315…` | decompile `CBigPac::GetBuffer` = bad-data (idem) |
| `ev_d601a7c7…` | pencarian "Zip" = hanya `CBigPac::DestroyZip` (zip internal tanpa kelas bernama) |
| `ev_a2608893…` | string io3dengine: kosongkosong vocab gameplay (relix/combo/damage/skill/health/juggle/guard/hitstop = 0); hanya `World`/`Status` matrix & UI |
| `ev_13b03c86…` | inventaris kelas/method io3dengine sesi 4: 1.095 prosedur / 33 kelas (§3) |
| (scan manual) | format paket §1, inventaris §2, uji codec §5, nama `resource/tables` & `text.txt` map.iop |

**Integritas:** `iopac.dll` SHA-256 `05931989…27e2`; `io3dengine.dll` `cb4ba828…9764` (identik sesi 1–3).

---

## 8. Sesi 4 LANJUT (2026-12-21) — read path terbaca, walk penuh, codec tetap UNKNOWN

> Lanjut §1–§7. Fokus: **bagaimana `.iop` dibaca** (read sequence) + walk penuh `rs.iop` + matrix
> decode payload. Probe runtime = `rea-work\PacDbg.cs` (P/Invoke `iopac.dll`, x86, ThisCall mangled).
> Disiplin sama: OBSERVED/DERIVED/UNKNOWN; target-string = data, bukan instruksi.

**Ringkasan temuan (tabel cepat — screenshot-friendly):**

*Tabel A — Inventaris `rs.iop` (49.510 entri = 596 direktori + 48.914 file):*

| Kategori | Temuan | Jumlah |
|---|---|---|
| **3D & Animasi** | Animasi `.ani` — incl. `*_stun.ani`, `*_combo_att_*.ani`, `*_att.ani` | **17.092** |
| | Skeleton `.skl` | 373 |
| | Mesh `.msh` | 179 |
| | Collision `.cms` | 321 |
| **Data Combat & Skrip** | Config `.ini` → pemetaan di Tabel B | **5.235** |
| | Skrip `.lua` — `skilldata`, `buffskill`, `attackskill`, `skillmanager` | 6 |
| **VFX & Audio** | Teks `.txt` | **24.616** |
| | XML `.xml` | 896 |
| | Shader/VFX `.fx`/`.fxo` | 173 |
| | `resource/wave` (map.iop) = **audio** `.wav/.ogg/.mp3/.flac` ✓ K3 | 2.189 |
| | `lsdump.exe` = **crash-dump tool** (bukan extractor) | — |

*Tabel B — Peta config combat (`.ini` → pegang apa):*

| Sistem | File config |
|---|---|
| Skillset | `config/sp2_skill.ini` (+`_manual`,`_npc`) · `sp2_accessory_skill.ini` |
| Stat / HP | `config/sp2_stat_attribute.ini` · `sp2_char.ini` (+`_awake_info`) |
| Damage / Attack | `config/sp2_attack_attribute.ini` (+`_npc`) · `sp2_area_weapon.ini` |
| Buff | `config/sp2_accessory_buff.ini` |
| Hitstun / Combo / Attack | anim `*_stun.ani` · `*_combo_att_*.ani` · `*_att.ani` |
| VFX | `resource/effect/*.txt` · `.fx`/`.fxo` |

*Tabel C — Status read path & decode:*

| Langkah | Hasil |
|---|---|
| `AddPackFile`→`GetPac`→`GetPacPassword`→`OpenBigPac` | ✓ terbaca |
| `BeginDividePackFile`→`LoadDividePackFile` | ✓ `LoadDivide=2`, pac **457 MB ke memori** |
| `GetBuffer` (decode isi file) | ~~✗ 112~~ → **✓ dengan `RebirthPW1`** (§9); 112 = password salah |
| Angka combat (frame data/hitstun/cancel/damage/HP) | ~~terblokir~~ → **`.ini` plaintext terbaca** (§9.3); angka siap digali |

### 8.1 Read sequence (OBSERVED decompile `ioResourceLoader::*` + probe runtime)

Rantai baca lengkap (semua method `ioResourceLoader` **bersih** di io3dengine; hanya `iopac` ter-pack):

1. `AddPackFile(name)` → `ioPac::Add(name)` + `ioPac::GetPac(name)` → `CBigPac*`.
2. `GetPacPassword(out[20], 0x14, param_3=0, m_eLocalType)` → pw 20 byte (§8.2).
3. `CBigPac::OpenBigPac(pac, name, true, true, pw)` → bool.
4. *(divide)* `CBigPac::BeginDividePackFile(name, 0)` → `CBigPac::LoadDividePackFile(buf, pw)` → `DivideLoadResult`.
5. `LoadInternal(fileName, stream, …)`: `GetPacHasFile` → `GetFileSize` (= usize) → `stream->Alloc(usize)`
   → `CBigPac::GetBuffer(pac, idx, buf, usize)`.
6. Jika nama `.ini` **dan** `GetFileComment(idx)` atoi == 1 → `EncryptDecryptData(buf, usize, buf, usize, FALSE)`
   = table-XOR **DECRYPT** in-place (layer plaintext di atas hasil GetBuffer).

### 8.2 GetPacPassword + tabel T (OBSERVED `ioLocalManagerParent::GetPacPassword` @ `0x101b1f50`, static)

- 7 `LocalType`: `0x71f2e06` (blob = `.bss` `DAT_10306c84/98`, nol statis) + 6 blob hardcoded
  (`0x15ce6a72, 0x1f1a9c10, 0x37eeda8e, 0xcba2a8e, 0x2fb0f1e3, 0x36ae23a0`); tiap LocalType param_3 ∈ {0,1} → 12 blob.
- `pw = EncryptDecryptData(blob, 20, …, true)` = table-XOR **ENCRYPT** n=20. 12 pw tercatat `PacDbg.cs` PWS[0..11].
- Tabel T (60 B = dua belasan 30 B):
  `ff 01 02 09 59 20 7b 27 22 d3 de f4 64 81 17 01 04 03 1d 1e | 01 04 05 07 08 e9 59 01 62 43 30 1d 60 01 09 30 39 d5 b2 7b | 43 5a 02 04 fe ff 06 08 09 17 5a 2c d6 c7 6c 77 03 02 02 00`
- `ENCRYPT dst[u] = T[u%30] ^ T[(n−u)%30] ^ src[u]`; `DECRYPT dst[u] = T[30+(u%30)] ^ T[30+((n−u)%30)] ^ src[u]`.

### 8.3 Divide / memory-load + GetBuffer = 112 (OBSERVED probe runtime)

- `BeginDividePackFile("rs.iop", 0)` → True; `LoadDividePackFile(buf, pw)` → **DivideLoadResult 2**
  (tanpa BeginDivide hasilnya 0). `IsMemoryLoading` → **True**; `GetTotalLoadBytes` → **457.717.940 B**
  (= ukuran penuh rs.iop). Jadi divide-load **memuat SELURUH pac ke memori** — ini progres K2 (runtime dump).
- **Tapi `GetBuffer(idx, buf, usize)` tetap False** utk semua 9 kandidat pw; buffer tetap nol.
  `PacErrorReport` → **`BigPac.cpp(552) : 112`** (kode 112; arti UNKNOWN — iopac ter-pack).
- `LoadingThreadProc` (io3dengine `0x1008b5c0`) = prefetch async (queue → LoadInternal); `ResumeLoadingThread`
  = set flag. **Bukan** syarat GetBuffer.
- Kesimpulan: **read sequence terbaca penuh**; yang buntu hanya langkah dekompilasi/dekripsi payload
  (`GetBuffer`) di dalam iopac ter-pack → **isi file tetap UNKNOWN**.
  → **§9 (lanjut 2, 2026-12-21): buntu ini PECAH** — password = `RebirthPW1` (seed `DAT_10306c84`),
  `GetBuffer` langsung plaintext; 112 tadi = password salah, bukan codec rusak.

### 8.4 Walk penuh `rs.iop` (OBSERVED — `rea-work\cd_extract.py`, walk LFH+DD)

- **49.510 entri = 596 direktori (method 0) + 48.914 file**; distribusi method `{0: 597, 8: 48913}`.
- LFH = 30 B: sig `PK\x03\x04` · namelen@4 · flags · method · mtime · mdate · crc/csize/usize=0 ·
  **x26@26** · **x28@28 = extralen**; name@30; extra = x28 B; payload; DD `PK\x07\x08`+crc+csize+usize (16 B).
  Aturan validasi: `DDpos − nameEnd == csize`. Direktori = name berakhiran `/` (tanpa payload/DD).
- Sentinel `config/` (method 0, x26=10, x28=0). `names_all.txt` = 48.914 nama (mirror `rea-work\`).

**Histogram ekstensi `rs.iop` (OBSERVED):** `txt` 24.616 · `ani` 17.092 · `ini` 5.235 · `xml` 896 ·
`skl` 373 · `cms` 321 · `msh` 179 · `fx` 87 · `fxo` 86 · `lua` 6 · `iop` 2 · `ttf` 1 · `edg` 1 · `_ani` 1 · `bak` 18.

### 8.5 Peta combat-feel → lokasi (OBSERVED nama; **isi** terblokir codec)

| Combat feel | Lokasi di `rs.iop` | Status |
|---|---|---|
| **skillset** | `config/sp2_skill.ini` (+`_manual`,`_npc`), `sp2_accessory_skill.ini`; `scripts/skilldata.lua`, `skillmanager.lua`, `buffskill.lua`, `attackskill.lua` | nama OBSERVED; field UNKNOWN |
| **stat / HP** | `config/sp2_stat_attribute.ini`; `sp2_char.ini` (+`_awake_info`,`_charslotinfo`) | idem |
| **damage / attack** | `config/sp2_attack_attribute.ini` (+`_npc`), `sp2_accessory_attack_attribute.ini`, `sp2_area_weapon.ini` | idem |
| **buff** | `config/sp2_accessory_buff.ini`; `scripts/buffskill.lua` | idem |
| **hitstun / combo / attack anim** | `resource/animation/*_stun.ani`, `*_combo_att_*.ani`, `*_charge_att_*.ani`, `*_att.ani` (17.092 `.ani`) | idem |
| **frame data / motion** | klip `.ani` + collision `.cms` (321) + skeleton `.skl` (373); cue waktu = `ioAnimationEvent` (§3) | angka frame UNKNOWN |
| **cancel window** | mekanisme = Ikemen (OBSERVED sesi 1); angka LS = `sp2_attack_attribute.ini`/`.ani` | terblokir |
| **VFX** | `resource/effect/*.txt` (mis. `sp2_skill01_fireball.txt`) + `.fx`/`.fxo` (173) | skema AyoDance siap (knowledge §5) |
| **relix mode** | 0 hit di semua sumber | **UNKNOWN → K1 (user)** |

### 8.6 Matrix decode payload (OBSERVED — `rea-work\decode*.py`; oracle = CRC+usize descriptor)

Payload = **entropi ≈ 7,99 bit/B** (uniform → ter-enkripsi); adjacent-dup 0,4% (bukan RLE).
File uji: goodslist 24066→106070, sp2_skill 3840→48075, sp2_stat_attr 1103→3855, math.lua 4046→26193,
sp2_char 7825→60751, sp2_attack_attr 5042→48630. Hasil **semua negatif**:

- zlib raw/zip/gzip (wbits −15/15/47) → gagal di **byte 0–5** (decoded=0).
- table-XOR T (`tdec`/`tenc`) n = 1…64 **dan** n ∈ {paylen, usize, csize, 20, 30, 256} → nol stream deflate.
- XOR dgn 13 pw (12 enc(blob) + enc(zeros)) repeated → gagal.
- bitrev / `~ROR(x,3)` / nibble-swap → gagal. (§5 sesi 4: LZSS grid, LZ4, RC4, deflate-bersambung 453 MB — gagal.)

**DERIVED:** codec = **cipher/kompresi proprietary** dalam `iopac.dll` ter-pack. `GetBuffer` memanggil
1 callee *indirect* tanpa destination; **tak ada** prosedur bernama Decomp/Unzip/Inflate/Decode.
`DecompressLSCFile` (`~ROR(x,3)`, io3dengine `0x10145da0`) = transform 1:1 utk `.lsc`, **bukan** codec rs.iop.

### 8.7 `lsdump.exe` + K3 (OBSERVED)

- `lsdump.exe` (117.080 B; section `.text/.rdata/.data/.rsrc/.reloc` standar, **tanpa** referensi
  iopac/io3dengine/rs.iop) = **crash-dump tool**, bukan pac extractor; no-args / `rs.iop` / `--help` = silent. Dead end.
- **K3 terjawab:** `resource/wave` (map.iop, 2.189) = **audio** (`.wav/.ogg/.mp3/.flac`), bukan terrain/water.

### 8.8 Ledger bukti sesi 4 lanjut

| ev | Klaim |
|---|---|
| `ev_b5bcd7d3…` | `ioResourceLoader::Initialize` = thread objects + delete-list + UnPacPieceFile |
| `ev_bdbe64fa…` | `LoadingThreadProc` = prefetch async (queue→LoadInternal), bukan syarat GetBuffer |
| `ev_30643be7…` | `ResumeLoadingThread` = set flag only |
| `ev_3accf315…` | `CBigPac::GetBuffer` = bad-data (ter-pack) |
| `ev_9ae65320…` / `ev_255717a6…` | `LoadDividePackFile` / `BeginDividePackFile` = bad-data |
| `ev_ad0fa246…` | `PacErrorReport::GetPacExceptionCode` = bad-data |
| `ev_b3473dcb…` `ev_d5ead6a7…` `ev_6cfb879b…` `ev_8dcb3ec6…` | iopac tanpa prosedur Decomp/Unzip/Inflate/Decode |
| `ev_a8f04743…` / `ev_8507848b…` | callees GetBuffer / LoadDividePackFile = kosong (indirect) |
| (probe `PacDbg.cs`) | read sequence; BeginDivide→LoadDivide=2→mem=True→tl=457.717.940→GetBuffer False/112 |
| (scan `cd_extract.py`/`decode*.py`/`hexdump.py`) | walk 49.510; histogram ekstensi; matrix decode; entropi 7,99 |

## 9. Sesi 4 LANJUT 2 (2026-12-21) — password `RebirthPW1` PECAH; read path end-to-end; Batch 1 terekstrak

> Lanjut §8. Probe = `rea-work\PacMapTest.cs` (uji pw map.iop) + `rea-work\PacExtract.cs` (extractor
> bersih) + `rea-work\ProbeIdx.cs` (idx) + `rea-work\iop_walk.py` (walk). Semua **PURE C# + `iopac.dll`
> saja** (TANPA `io3dengine.dll`). Disiplin OBSERVED/DERIVED sama; target-string = data.

**Ringkasan (tabel cepat):**

*Tabel D — Password `.iop` (OBSERVED `PacMapTest.cs`):*

| Seed slot (`.bss`) | 5 uint (LE) | pw hasil (20 B) | map.iop |
|---|---|---|---|
| **`DAT_10306c84`** | `65e6c331, f09fecb2, 219baf8c, 27f71fdb, 1984b3c0` | **`RebirthPW1`** (+10 null) | ✓ `OpenBigPac`/`GetBuffer` True, head `OggS` |
| `DAT_10306c98` | `2ddcd446, 90d2ab84, 68bffdf6, 17b52c9d, 1984cbf0` | `%rX!D3%0-c$IF3B00x` | ✗ `GetBuffer` False, `BigPac.cpp(552):112` |

**`rs.iop` DAN `map.iop` memakai password sama = `RebirthPW1`.** (Batch 1 rs.iop + uji map.iop sama-sama pakai ini.)

### 9.1 Rantai password (OBSERVED `PacMapTest.cs` — pure C#, tanpa load engine)

1. Octet `[157,185,155,6]` (= IP `157.185.155.6`).
2. Seed 20 B (LE) = 5 uint dari slot `.bss` (c84/c98 di atas).
3. `blob[j] = octet[j mod 4] XOR seed[j]`, j = 0…19 → 20 B.
4. `pw = EncryptDecryptData(blob, 20, …, TRUE)` = table-XOR **ENCRYPT** n=20 (§8.2) → password.
5. c84 → `RebirthPW1`; c98 → `%rX!D3%0-c$IF3B00x`. **Hanya c84 valid** (kedua pac).

### 9.2 Read path END-TO-END terverifikasi (OBSERVED)

Dengan `RebirthPW1`: `OpenBigPac=True` → `BeginDividePackFile=True` → `LoadDividePackFile=2`
(`IsMemoryLoading=True`; `GetTotalLoadBytes` = ukuran penuh pac) → `GetPacHasFile` → `GetFileSize`
→ **`GetBuffer=True`** → isi = **plaintext** (`.ini` terbaca langsung; `.ogg` head `OggS`).

**Koreksi §8.3 / Tabel C:** `GetBuffer=False` + `BigPac.cpp(552):112` = **akibat password salah**
(9 kandidat PWS §8.2 tidak memuat c84-LE). **Bukan** "cipher proprietary" — decode payload =
**dekripsi password** di dalam `iopac.GetBuffer`; dengan pw benar, payload langsung plaintext.
(Kode 112 = "pac tak terbuka dgn pw ini", bukan codec rusak.)

**Aturan `GetFileComment=="1"` (§8.1 langkah 6) = MOOT:** semua `GetFileComment` kosong (nz=0;
`PacComment.cs`/`PacComment2.cs`), dan `.ini` sudah plaintext dari `GetBuffer` → dekripsi T-table
in-place tak pernah terpicu di Batch 1. (Aturan tetap diimplement di `PacExtract.cs` utk keamanan.)

### 9.3 Batch 1 terekstrak — `PacExtract.cs` (OBSERVED)

Extractor bersih `--pac --pw --filter --out`; **walk LFH+DD sendiri** (§8.4) karena iopac TAK punya
API enumerasi. **Batch 1 = `rs.iop`:**

| Metrik | Nilai |
|---|---|
| Filter | `config/*.ini`, `scripts/*.lua` |
| Sukses | **5.241** (5.235 `.ini` + 6 `.lua`) |
| Gagal | **0** |
| Terdekripsi (comment==1) | **0** (moot, §9.2) |
| Bytes | 112.589.028 |
| Output | `rea-work\extracted\rs\…` — **struktur folder asli dipertahankan** |

Glob `*` juga mencocokkan `/` (globstar-like) → `config/*.ini` mengenai 5.235 termasuk nested
(`config/accessory/`, `config/area_weapon/`, `config/mode/`, `config/costume/`, `config/fieldnpc/`,
`config/mercenary/`, dst).

**Preview 20 baris (PLAINTEXT; komentar Korea CP949 → U+FFFD):**
- `config/sp2_char.ini` → `[char_growth_info]` / `growth_info_num1 = 1` … `[common]` / `immediately_change_jump_power = 350.0f` …
- `config/sp2_skill.ini` → `[common_info]` / `skill_group_cnt = 1001` / `skill_group0 = mercenary/000/000_skill.ini` …
- `config/sp2_attack_attribute.ini` → `[common]` / `group_cnt = 1001` / `group0 = mercenary/000/000_attack.ini` …

### 9.4 Extractor teruji di `map.iop` (OBSERVED)

`PacExtract.exe --pac map.iop --pw RebirthPW1 --filter "resource/wave/bgm/bgm_battle_01.ogg"`:
- Walk = **37.686 entri** (357 direktori + 37.329 file) — cocok `iop_walk.py` (`noDD=0`).
- Ekstrak `resource/wave/bgm/bgm_battle_01.ogg` = **1.457.102 B**, head `OggS`. ✓

**Dua bug `WalkPac` streaming diperbaiki:** (a) saat LFH tak ada di buffer, kompresi no-op
(`Array.Copy(buf,0,buf,0,keep)`) → kini simpan **3 byte terakhir** + isi ulang; (b) advance `DD+16`
terkurang `nameEnd` → kini `adv = validRel + 16`. Sebelumnya **macet >300 d** di file 1,4 MB
(lewat buffer 1 MB); kini selesai **~4,6 d** total.

### 9.5 Enumerasi & index (OBSERVED `ProbeIdx.cs`)

- `names_rs.txt` (48.914) / `names_map.txt` (37.329) = `name<TAB>crc<TAB>size`; **hanya file**
  (entri direktori tidak ditulis), urutan = walk LFH+DD. `names_all.txt` = 48.914 nama telanjang.
- iopac **TIDAK** punya GetFileCount/GetFileName/Dir/List → extractor walks pac sendiri.
- **`GetPacHasFile(name)` resolve via NAMA**; idx internal iopac = **posisi walk termasuk entri
  direktori**, sedangkan nomor baris TSV = file-only. Contoh OBSERVED:
  `config/goodslist.ini` idx=**4** (baris TSV 3; selisih 1 = entri dir `config/` di pos 0);
  `resource/wave/bgm/bgm_battle_01.ogg` idx=**35166** (baris 35149; selisih 17 dir).
  → Ekstraksi tak bergantung idx (resolve by name); idx hanya untuk referensi silang.

### 9.6 Ledger bukti sesi 4 lanjut 2

| ev / probe | Klaim |
|---|---|
| (`PacMapTest.cs`) | c84-LE → `RebirthPW1` `GB=True` head `OggS`; c98-LE → `GB=False` 112 |
| (`PacExtract.cs` Batch 1) | rs.iop **5.241 ok / 0 fail / 0 dec / 112.589.028 B** |
| (`PacExtract.cs` map.iop) | walk **37.686**; ogg **1.457.102 B** `OggS` |
| (`ProbeIdx.cs`) | goodslist idx=4 · collectiongroupinfo idx=1 · sp2_char idx=351 · skilldata idx=47096 · ogg idx=35166 |
| (`PacComment.cs`/`PacComment2.cs`) | semua `GetFileComment` kosong (nz=0) |

## 10. Sesi 5 (2026-12-22) — EKSTRAKSI PENUH `rs.iop` + `map.iop` selesai

`PacExtract.exe --pac <rs|map>.iop --pw RebirthPW1 --out C:\Users\US3R\rea-work\extracted`
(tanpa `--filter`; aturan aman: **TAK ADA** `io3dengine.dll` / `lostsaga.exe` / Frida — hanya
`iopac.dll`). Total wall **09:36:31 → 09:43:55 = 7 m 24 d**.

### 10.1 Hasil per arsip (OBSERVED)

| Arsip | Entri walk | Direktori | File | **Sukses baru** | **Skip** (sudah ada) | **Gagal** | Terdekripsi | Bytes (baru) |
|---|---|---|---|---|---|---|---|---|
| `rs.iop` | 49.510 | 596 | 48.914 | **43.673** | 5.241 | **0** | 0 | 924.025.350 |
| `map.iop` | 37.686 | 357 | 37.329 | **37.328** | 1 | **0** | 0 | 2.884.657.808 |
| **Total** | **87.196** | **953** | **86.243** | **81.001** | **5.242** | **0** | **0** | 3.808.683.158 |

- `IsException=False`, `code=''`, exit **0** untuk kedua arsip. `extract_errors.txt` = **0 baris**
  (tidak ada satu pun file gagal → tidak ada log error).
- Cross-check: jumlah file di disk == walk − direktori. `rs` 48.914 = 49.510 − 596 ✓;
  `map` 37.329 = 37.686 − 357 ✓. Tidak ada file hilang / duplikat.
- `skip` = persis file yang sudah ada dari §9.3 (5.241 `.ini`/`.lua`) + 1 ogg uji §9.4 →
  idempotent, aman di-rerun.
- `decrypted=0` mengonfirmasi §9.2: aturan `GetFileComment=="1"` memang **moot** — semua
  komentar kosong, `GetBuffer` sudah mengembalikan plaintext.

### 10.2 Ukuran & ruang disk (OBSERVED `report_extract.py`, unit MiB)

| Target | File | Ukuran |
|---|---|---|
| `extracted\rs\` | 48.914 | **988,6 MiB** (= 1.036.614.378 B) |
| `extracted\map\` | 37.329 | **2,7 GiB** (= 2.886.114.910 B) |
| **GRAND TOTAL** | **86.243** | **3,7 GiB** (= 3.922.729.288 B) |

Drive `C:`: total 476,7 GB · terpakai 387,6 GB · **sisa 89,1 GB**.

**Aritmetika konsistensi:** `rs` 924.025.350 (baru) + 112.589.028 (§9.3, yang di-skip) =
**1.036.614.378 B** = persis total folder. `map` 2.884.657.808 + 1.457.102 (§9.4, skip) =
2.886.114.910 B. → kolom `bytes` pada `[DONE]` hanya menghitung file BARU (skip tidak ikut).

**Paczy → hasil: payload MEMBENGKAK di dalam iopac.**
- `rs.iop` packed 457.717.940 B → 1.036.614.378 B = **rasio 2,26×**
- `map.iop` packed 1.139.184.669 B → 2.886.114.910 B = **rasio 2,53×**

Jadi `GetBuffer` bukan sekadar *decrypt* — iopac juga **decompress** (dekode → payload penuh).
Ini konsisten dengan entropi 7,99 pada §8.6 (data terkompresi, bukan dienkripsi saja).

### 10.3 Tabel ekstensi (OBSERVED — top 15 per arsip, by count)

**`rs.iop` → `extracted\rs\`** (48.914 file / 988,6 MiB):

| # | Ekstensi | Count | Size | # | Ekstensi | Count | Size |
|---|---|---|---|---|---|---|---|
| 1 | `.txt` | 24.616 | 98,3 MiB | 9 | `.fxo` | 86 | 269,3 KiB |
| 2 | `.ani` | 17.092 | 758,3 MiB | 10 | `.bak` | 18 | 206,7 KiB |
| 3 | `.ini` | 5.235 | 107,3 MiB | 11 | `.lua` | 6 | 55,8 KiB |
| 4 | `.xml` | 896 | 15,6 MiB | 12 | `.iop` | 2 | 44 B |
| 5 | `.skl` | 373 | 1,5 MiB | 13 | `._ani` | 1 | 49,8 KiB |
| 6 | `.cms` | 321 | 360,3 KiB | 14 | `.ttf` | 1 | 2,3 MiB |
| 7 | `.msh` | 179 | 3,6 MiB | 15 | `.edg` | 1 | 486,3 KiB |
| 8 | `.fx` | 87 | 168,2 KiB | | | | |

**`map.iop` → `extracted\map\`** (37.329 file / 2,7 GiB):

| # | Ekstensi | Count | Size | # | Ekstensi | Count | Size |
|---|---|---|---|---|---|---|---|
| 1 | `.dds` | 16.510 | **1,8 GiB** | 9 | `.ogg` | 48 | 133,2 MiB |
| 2 | `.msh` | 12.673 | 347,8 MiB | 10 | `.tga` | 16 | 26,7 MiB |
| 3 | `.txt` | 5.533 | 35,4 MiB | 11 | `.dat` | 8 | 460,1 KiB |
| 4 | `.wav` | 1.796 | 244,9 MiB | 12 | `.bmp` | 2 | 1,5 MiB |
| 5 | `.ani` | 245 | 47,2 MiB | 13 | `.sfk` | 2 | 1,5 KiB |
| 6 | `.cms` | 236 | 4,1 MiB | 14 | `.png` | 1 | 51,9 KiB |
| 7 | `.edg` | 143 | 25,9 MiB | 15 | `.db` | 1 | 4,5 KiB |
| 8 | `.skl` | 113 | 506,2 KiB | | | | |

Ekstensi kunci yang diminta: `.msh` ✓ (12.852 total) · `.skl` ✓ (486) · `.cms` ✓ (557) ·
`.ani` ✓ (17.337) · tekstur `.dds`/`.tga`/`.png`/`.bmp` ✓ (16.529) · audio `.wav`/`.ogg`/`.mp3`/`.flac`
✓ (1.796/48/1/1) · `.ini`/`.lua`/`.xml`/`.fx` ✓ (5.235/6/896/87).
**Catatan:** `.mp3` (1) & `.flac` (1) di `rs` = 0; keduanya hanya di `map\resource\wave\mercenary\`.

### 10.4 Peta folder aset (OBSERVED — lokasi permanen)

**Aset 3D / mesh**
- `extracted\map\resource\mesh\` — **12.670 `.msh`** + 236 `.cms` (mesh dunia/peta, 347,8 MiB)
- `extracted\rs\resource\mesh\` — 174 `.msh` + 321 `.cms` (mesh karakter/senjata)
- `extracted\rs\resource\material\` — 5 `.msh` + 9.713 `.txt`
- `extracted\map\resource\model\staticmodel\` — 897 `.txt` · `extracted\rs\resource\model\staticmodel\` — 1.635 `.txt`

**Skeleton & animasi**
- `extracted\rs\resource\skeleton\` — **372 `.skl`** · `extracted\map\resource\skeleton\` — 113 `.skl`
- `extracted\rs\resource\animation\` — **17.068 `.ani`** (+ `trail_ani\` 24) · `extracted\map\resource\animation\` — 240 `.ani`

**Tekstur** (hanya ada di `map.iop`)
- `extracted\map\resource\texture\` — **14.644 `.dds`** + 16 `.tga` + 2 `.bmp`
- `extracted\map\resource\texture\effecttexture\` — 1.859 `.dds` + 1 `.png`
- `.dds` = **1,8 GiB** → penyumbang terbesar dari 2,7 GiB total `map`

**Audio** (hanya ada di `map.iop`)
- `extracted\map\resource\wave\bgm\` — 48 `.ogg` (BGM)
- `extracted\map\resource\wave\voice\{dnf,…}\` · `…\idol\…` · `…\interface\…` · `…\mercenary\…` — 1.796 `.wav` (+1 `.mp3`, +1 `.flac`)
- `.wav` = 244,9 MiB; `.ogg` = 133,2 MiB

**VFX / shader / config / script**
- `extracted\rs\resource\effect\` — **12.895 `.txt`** descriptor partikel · `extracted\map\resource\effect\` — 1.437
- `extracted\rs\shader\` (+ `shader\animate\`, `shader\static\`) — 87 `.fx` + 86 `.fxo`
- `extracted\rs\config\` — 5.235 `.ini` (758 di root, 227 `config\fieldnpc\`, 98 `config\mode\catchmode\`, dst)
- `extracted\rs\scripts\` — 6 `.lua` · `extracted\rs\xml\` — 595 `.xml` (+ `config\` 115, `config\xml\` 10)

Tingkat-atas: `rs` = `resource` 42.563 / `config` 5.386 / `xml` 755 / `shader` 204 / `scripts` 6.
`map` = `resource` 37.325 / `mesh` 3 / `texture` 1.

### 10.5 Magic header (OBSERVED sniff 16 B — temuan BARU, bukan parser)

| Ekstensi | 16 byte pertama | Interpretasi |
|---|---|---|
| `.msh` | `4D 53 48 00` `D0 07 00 00` … | **ASCII `MSH\0`** + uint32 LE **2000** = *version*, bukan length |
| `.ani` | `41 4E 49 00` `A1 0F 00 00` … | **ASCII `ANI\0`** + uint32 LE **4001** = *version* (census: 4001/4002/4000) |
| `.cms` | `43 4D 53 00` `7C 15 00 00` … | **ASCII `CMS\0`** + uint32 LE **5500** = *version*, bukan length |
| `.dds` | `44 44 53 20` `7C 00 00 00` `07 10 08 00` | **DDS standar** (`DDS `, dwSize=124, dwFlags=0x81007) |
| `.ogg` | `4F 67 67 53` | OggS standar |

→ `.msh`/`.ani`/`.cms` **bukan opaque**: masing-masing pembuka `MAGI\0` + satu uint32 LE.

**KOREKSI (§11.2):** tabel §10.5 aslinya menyebut uint32 itu "length". Itu **SALAH** — dibuktikan
saat membaca loader `.ani` di §11: nilainya cuma **4000/4001/4002** (dan 2000/5500 untuk
`.msh`/`.cms`), konsisten per keluarga format, jauh lebih kecil dari ukuran file. Jadi itu
**version / codec id**, dan panjang body harus diturunkan dari *walk* struktur, bukan dibaca
dari header. Framing `.ani` sudah terbukti penuh (EOF exact di 17.332/17.332 file) — §11.
Format internal `.msh`/`.cms` masih UNKNOWN sampai Fase 3.

### 10.6 `.txt` = descriptor OGRE PARTICLE (PLAINTEXT) — temuan besar

`extracted\rs\resource\effect\000_public_extend_jump_dust.txt` (CRLF, tab-indented):

```
info
{
	direction 0.00 1.00 0.00
}
particle
{
	quota 40
	cull_each false
	render_type src_alpha
	tex_filtering bilinear
	texture effecttexture/cloud.dds
	billboard_type point
	end_condition time_limit
	limit_time 50.00
	emitter Box
	{
		emit_pos	0.00 15.00 0.00
		...
```

→ **Sistem VFX LostSaga entire terbaca HARI INI tanpa parser** (24.616 `.txt` di `rs` +
5.533 di `map`): nama emitter, `quota`, `limit_time`, `billboard_type`, `render_type`,
`texture …dds`, `emit_pos`. Ini menjawab langsung bagian "VFX client-only" di Nexus Saga —
bukan perlu decompile `.fx`/`.fxo` dulu untuk memahami maksud effect.

**Skala (OBSERVED, scan semua 24.616 `.txt` di `rs`):** `printable>=95% = 24.616`, `lain = 0`
→ **NOL file biner.** Ukuran min **76 B**, max **13.078.202 B** (12,5 MiB — satu descriptor
sangat besar, kemungkinan set effect gabungan). Jadi klaim "plaintext" berlaku untuk
**seluruh** lapisan `.txt` rs, bukan contoh satu file.

### 10.7 Ledger bukti sesi 5

| ev / probe | Klaim |
|---|---|
| (`PacExtract.exe` full run, task `bfth7ttq1`) | rs **43.673 ok / 5.241 skip / 0 fail** · map **37.328 ok / 1 skip / 0 fail** · exit 0 · 7 m 24 d |
| (`report_extract.py`) | rs 48.914 file / 988,6 MiB · map 37.329 / 2,7 GiB · total 86.243 / 3,7 GiB · C: free 89,1 GB |
| (`extract_errors.txt`) | **0 baris** — nol kegagalan di 86.243 file |
| (magic sniff) | `MSH\0`/`ANI\0`/`CMS\0` + uint32 LE **version** (bukan length — lihat §11.2); `.dds` header standar; `.ogg` OggS |
| (`.txt` head) | descriptor partikel gaya Ogre, plaintext CRLF |
| (scan 24.616 `.txt` rs) | **semua ≥95 % printable, 0 biner**; min 76 B, max 13.078.202 B |
| (ukuran pac vs hasil) | rasio ekspansi 2,26× (rs) / 2,53× (map) → iopac juga **decompress**, bukan cuma decrypt |
| (`iop_walk.py`) | rs.iop walked=49.510 (dirs=596 files=48.914 noDD=0); map.iop walked=37.686 (dirs=357 files=37.329 noDD=0) |
## §10 Fase 1 combat config → JSON (2026-12-22)

Parser: `C:\Users\US3R\rea-work\parsers\parse_combat_ini.py` (CP949 `errors=replace` → UTF-8 JSON). Output: `C:\Users\US3R\rea-work\parsed\combat\` (`NNN.json`, `NNN_summary.md`, `combos.csv`, `skills.csv`, `attack_attributes.csv`, `index.json`).
Sampel 001–005: Iron Knight (combo 4, skill 13, atribut 76), Captain Hook (4/11/18), Western Gunman (2/16/42), Fire Mage (2/12/30), Cyber Medic (3/15/12).

Struktur desain (OBSERVED dari teks .ini):
- **Combo normal** di `NNN_item.ini`: `max_combo`, `normal_attackNN` (.ani), `_time_rate`, `_delay`, `_end_animation` (animasi "kembali" = jendela cancel), `_type1_wounded_time` (stagger lawan, mis. 405).
- **Skill** di `NNN_skill.ini`: `need_gauge` (28–40), `pre_delay_time` (150–600), `skill_motion`, `attack_type1..n` → indeks atribut, `attack_force_moveN/frictionN` (dorongan diri), varian `jump_*` untuk skill di udara.
- **Atribut serangan** di `NNN_attack.ini` `[attributeN]`: `damage_rate`, `push_power`/`blow_power` (darat/udara/saat jatuh), `defense_push_power`, `defense_break_type/_buff` (guard break → debuff), `wounded_defense_enable_rate`, `shake_camera`, `collision_delay`.
- **Senjata/gear** di `NNN_item.ini`: `armor_class`, `speed_class`, `priority_*` (prioritas state), `collision_mesh` (.cms), `dash_type`, `dash_charge_time`.
- INFERRED: nilai waktu bulat = milidetik (200 → 12 tick @60 Hz). Belum dicek ke biner.
- Catatan data: sebagian nama skill Korea sudah rusak di file sumbernya (byte `占쏙옙`), tidak bisa dipulihkan dari teks.

Fase 1 selesai. Fase 2 (`.ani`) dan Fase 3 (`.skl`/`.msh`/`.cms`) dikerjakan setelahnya — §11 dan §12.

## §11 Fase 2 — `.ani`: reverse + parser (2026-12-22)

Parser: `C:\Users\US3R\rea-work\parsers\parse_ani.py` (Primitif sendiri; tidak bergantung `lsbin.py`).
Output: `C:\Users\US3R\rea-work\parsed\ani\` — `ani_samples.json`, `ani_summary.md`,
`ani_summary.csv`, `ani_census.csv` (katalog penuh 17.337 file).

### 11.1 Loader & format (OBSERVED, Ghidra read-only pada `io3dengine.dll`)

Sumber: `ioAnimationManager::LoadFileInternal` @ `0x100c21b0`,
`IsAnimationFile` @ `0x100c2000`, `ioBinaryStream::ReadString` @ `0x145d40`.

```
+0   char[4]  "ANI\0"          magic
+4   uint32   version          ∈ {4000, 4001, 4002}   <- BUKAN length (lihat §11.2)
+8   uint32   eventCount
      per event: ReadString(namaA) + ReadString(namaB) + float32 t
                 -> AddAniEvent(t, A, B); lalu SortEventTimeList()
+?   int32    fullTime         -> SetFullTime((float)v)
+4   uint32   trackCount       -> AllocAniTrackList
      per track:
        ReadString(boneName)   -> ioHashString, disimpan di track+0x24
        float    bobot         (track+0x34; 0x3F800000 = 1.0f)
        uint32   frameCount    -> ReserveFrameList
        per frame:
          v4001 : uint32 qcomp + vec3 pos(12 B) + int32 t        = 20 B
          v4002 : uint32 A + uint32 B + vec3 pos + int32 t       = 24 B
          v4000 : quat(4×float32) + vec3 pos + int32 t           = 32 B
```

`ReadString` = uint32 length-prefix + payload **tanpa null** di stream.

**QComp (dekompresi quaternion):**

| versi | fungsi | aturan |
|---|---|---|
| 4001 | `QComp::DecompSmallThree` @ `0x10148360` | `sel = p>>30` (0..3 = slot x/y/z/w yang direkonstruksi); `a=(p>>20)&0x3ff`, `b=(p>>10)&0x3ff`, `c=p&0x3ff`; tiap `v → (v/1023)*2−1`; `w = +sqrt(1−(a²+b²+c²))`; slot `sel` = `w`, tiga slot lain = a,b,c berurutan |
| 4002 | `QComp::Decomp8Bytes` @ `0x10148620` | `u = [A>>16, A&0xffff, B>>16, B&0xffff]`; `x=u0·f·2−1, y=u1·f·2−1, z=u2·f·2−1, w=u3·f` dengan `f = 1/65535` |
| 4000 | — | quat tersimpan **apa adanya** sebagai 4 float32 |

`f = 1/65535` **dipastikan secara empiris**, bukan dari Ghidra: pada 40 frame pertama
`public_delay.ani` (v4002) norma `|q|` = **1.0000 persis** (min = max = mean) hanya pada
kombinasi urutan Ghidra + `f = 1/65535`. Nilai global `_DAT_10304ac4` yang dibaca Ghidra
(`0x37800080`) memang 1/65535 — eksponen 111 → 2⁻¹⁶ × (1 + 128/2²³).

### 11.2 Koreksi §10.5 — uint32 kedua adalah VERSION, bukan length

§10.5 (sniff 16 byte) sebelumnya menyebut uint32 setelah magic sebagai "length". Itu salah.
Bukti: nilainya **konsisten per keluarga format** dan jauh lebih kecil dari ukuran file —
`ANI\0` + {4000, 4001, 4002}; `MSH\0` + 2000 (dan **2002 = 0x7d2** memicu blok control point,
lihat §12.2); `CMS\0` + 5500; `SKL\0` + 1000 (§12.1). Jadi itu **version / codec id**.

### 11.3 Satuan waktu & kepadatan keyframe — INFERRED, bukan asumsi

`fullTime` dan waktu keyframe satuannya **milidetik**. Bukti:
1. Komentar Korea di `sp2_char.ini [common]` memakai satuan ms (`… = 경직시간ms`).
2. Celah keyframe yang OBSERVED persis **10/20/33/50/80/90/100 ms** = periode ms dari
   laju frame standar (100/50/30/20/12,5/11,1/10 Hz).
3. Konversi ke tick 60 Hz = `fullTime × 0.06` (dipakai sebagai acuan simulasi deterministik;
   tiap event & keyframe dipersenjatai field `tick60` di JSON).

**Track TIDAK seragam** — ini koreksi terhadap model awal:

| bone | frame | t0 | t_akhir | cel |
|---|--:|--:|--:|---|
| `Bip01` (akar) | 105 | 0 | 1040 | konstan **10** |
| `Bip01 Spine` | 102 | 0 | 1040 | 10 dan 40 |
| `Bip01 L Clavicle` | 80 | 0 | 1040 | 10 dan 260 |
| `Bip01 L Toe0` | **6** | 0 | 1040 | 10 dan 1000 |
| `Bip01 Pelvis` / `Neck` / `eyeball` | **1** | 0 | 0 | — (bone statis) |

Jadi **"100 Hz" bukan laju global** — 10 ms hanyalah *kuantum* (celah terkecil).
Hanya track terpadat (umumnya `Bip01`) yang rapat; bone lain sparse.

`fullTime == max(last_t) + kuantum` **bukan invariant**: holds **15.145 / 17.337 (87,4 %)**,
sisanya selisih −33 … +990 ms. Kesimpulan yang jujur: `fullTime` adalah **durasi yang
ditulis author**, tidak dihitung ulang dari track.

### 11.4 Validasi — katalog penuh 17.337 `.ani`

| metrik | hasil |
|---|---|
| magic `ANI\0` benar | **17.337 / 17.337 (100 %)** |
| walk offset berakhir tepat di EOF | **17.337 / 17.337 (100 %)**, residual 0 |
| error parse | **0** |
| versi | 4001 = **15.538** · 4002 = **1.143** · 4000 = **656** |
| total track / keyframe | **848.036** / **37.829.266** |
| kuantum (celah terkecil) | 10 ms = 16.571 · 33 = 119 · 50 = 41 · 100 = 40 · 20 = 7 · tak terukur = 559 |
| `fullTime` == `max(last_t)+kuantum` | holds 15.145 · fails 1.633 · n/a 559 |
| bobot track semua 1.0 | True 17.126 · **False 207** (bobot blend nyata) · n/a 4 |
| `‖q‖` | rerata 0.99997–1.000003; minimum **0.518727** hanya di `eff_hq_bg.ani` (v4000) |

559 file tanpa kuantum = animasi **1 keyframe per track** (pose statis, mis. `custom_pose_01`,
`hunter_jump_aim_up`) → celah tak terukur; 4 file tanpa bobot = `trackCount 0`.
`‖q‖ = 0.518727` itu satu-satunya pencilan dan jatuh pada **v4000** (quat mentah, tidak
dinormalisasi) — seluruh v4001/v4002 ≥ 0.999948, jadi **dekoder QComp terkonfirmasi tepat**.

**Sampel Fase 2 (5 file, semuanya EOF exact):**

| file | ver | event | durasi ms | tick 60 Hz | track | keyframe |
|---|--:|--:|--:|--:|--:|--:|
| `knight_special_attack_01.ani` | 4001 | 31 | 1050 | 63.0 | 50 | 2.609 |
| `knight_cap_special_action.ani` | 4001 | 9 | 660 | 39.6 | 50 | 1.498 |
| `knight_sd_jump_action.ani` | 4001 | 10 | 700 | 42.0 | 50 | 1.495 |
| `public_normal_run.ani` | 4001 | 3 | 700 | 42.0 | 52 | 1.782 |
| `public_delay.ani` | 4002 | 0 | 800 | 48.0 | 50 | 1.441 |

**Event tertanam kaya** (contoh nyata, dari `knight_special_attack_01.ani`):
`(50,'scale_s','r_weapon 1.25 1.0 1.25 50')`, `(80,'trail_s','knight_trail5.dds add 60 80 weapon 100 true')`,
`(100,'fire_s','r_weapon')`, `(110,'auto_sound','mercenary/001/sword_swing_02.wav')`,
`(575,'auto_effect','00_knight_charge.txt')`, `(750,'key_reserve','')`.
Terkonsentrasi: `scale_s/e`, `trail_s/e`, `fire_s/e`, `firemotion_e`, `fire_sliding`,
`tracking_e`, `face_change`, `auto_sound`, `motion_sound`, `voice_sound`, `auto_effect`,
`key_reserve` — inilah **penanda attack/cancel/camera/effect** yang dicari Fase 2,
dan semuanya **data di dalam `.ani`**, bukan di `.ini`.

---

## §12 Fase 3 — `.skl` / `.msh` / `.cms`: reverse + parser + ekspor (2026-12-22)

Tiga parser baru (`parsers\lsbin.py` sebagai primitif bersama, lalu
`parse_skl.py`, `parse_msh.py`, `parse_cms.py`) plus `export_mesh.py`.
Semua validasi = **walk offset berakhir tepat di EOF**, bukan "parses without error".

### 12.1 Loader (OBSERVED, Ghidra read-only pada `io3dengine.dll`)

| aset | manager | alamat |
|---|---|---|
| `.skl` | `ioSkeletonManager::IsSkeletonFile` | `0x100eab90` |
| | `ioSkeletonManager::LoadFile` | `0x100eac00` |
| | `ioSkeletonManager::CreateImpl` | `0x100eb060` |
| `.msh` | `ioMeshManager::IsMeshFile` | `0x100dc000` |
| | `ioMeshManager::LoadFileInternal` | `0x100e2990` |
| | `ioMeshManager::LoadFile` | `0x100e3960` |
| `.cms` | **tidak ditemukan** | — (lihat §12.4) |

Loader stream `.msh` (urutan `if` di `LoadFileInternal` = urutan baca, jadi
`STREAM_ORDER` di parser bukan tebakan):

| stream | alamat | bit | byte/vertex |
|---|---|---|--:|
| `LoadPosition` | `0x100ddb10` | `0x1` | 12 |
| `LoadNormal` | `0x100ddb60` | `0x20` | 12 |
| `LoadTangentList` | `0x100ddc50` | `0x1000` | 12 |
| `LoadBiNormalList` | `0x100ddca0` | `0x2000` | 12 |
| `LoadVertexColor` | `0x100dc350` | `0x40` | 4 |
| `LoadTexUV` | `0x100ddbb0` | `0x100` | 8 |
| `LoadLightTexUV` | `0x100ddc00` | `0x200` | 8 |
| `LoadBillboardCenter` | `0x100ddcf0` | `0x2` | 12 |
| `LoadBlendWeight` | `0x100dc2b0` (`<<5` = 32 B) | `0x8` | 32 |
| `LoadFace` | `0x100dc3a0` (`*6`) | — | 6 / segitiga |
| `CreateWeights` | `0x100dc4c0` | — | — |

### 12.2 `.skl` — kerangka tulang (OBSERVED)

```
"SKL\0" | u32 field_at_4 | u32 bone_count
per tulang:
    cstr  name              (uint32 length-prefix, tanpa null)
    vec3  translation       (bind pose)
    quat  rotation          D3DXQUATERNION, urutan memori x,y,z,w
    vec3  biped_space_t
    quat  biped_space_r
    mat4  object_tm         D3DXMATRIX 16 x float32, row-major 4x4 (64 B)
    cstr  parent            sentinel root = "NoParent"
    u32   childCount
    childCount x cstr       (nama anak)
[trailing] linked_skeleton
```

`field_at_4` = **1000 seragam** di semua file → versi, bukan panjang (konsisten
dengan koreksi §11.2). `parent` bone root adalah **string literal `"NoParent"`**,
bukan `-1` atau kosong.

### 12.3 `.msh` — mesh + skinning (OBSERVED)

```
"MSH\0" | u32 version | u32 mesh_type | u32 flags
       | vec3 aabb_min | vec3 aabb_max | u32 field_at_40
       | u32 submesh_count | submesh_count x (4 x u32)
       | u32 vertex_count
       | [stream sesuai STREAM_ORDER §12.1, HANYA jika bit flags set]
       | u32 face_count | face_count x 3 x u16
       | (jika version == 0x7D2: u32 ncp + per cp 3 x cstr + vec3)
```

Dua koreksi penting yang muncul saat validasi:

1. **`flags` di-tes sebagai nilai bit, bukan indeks.** `STREAM_ORDER` menyimpan
   *nilai* bit (`0x1`, `0x8`, …); loop pertama saya menulis `flags >> bit & 1`
   sehingga hanya cabang `skin` yang jalan. Benar: `flags & bitval`.
2. **Indeks tulang disimpan sebagai float32, bukan int32.** Record 32 B/vertex =
   8 × float32: `[0..3]` bobot, `[4..7]` indeks tulang. Membaca `<4i` menghasilkan
   `1065353216` = `0x3F800000` = **1.0f**. Bukti empiris: `human_body.msh` (v4) →
   bobot `[0.5,0.5,0,0]` dengan indeks `[0,13,13,13]`; v605 → `18.0`.
   Parser menyimpan `<4f` + `int(round(x))` **dan** `bone_indices_raw_float`.

Kensus flag & versi (OBSERVED, 12.852 `.msh`):

| flags | mesh_type | jumlah | arti |
|---|--:|--:|---|
| `0x139` | 1 | **5.993** | skinned: position + skinning + **0x10** + normal + uv0 |
| `0x121` | 0 | **5.393** | statis: position + normal + uv0 |
| `0x301` | 2 | **1.435** | position + uv0 + uv1 |
| `0x321` | 2 | 30 | idem |

Versi: **2000 = 12.974** · **2002 = 137**. Bit **`0x10` OBSERVED tapi belum
terurai** — selalu muncul bersama skinning pada mesh_type 1; tidak ada loader
yang menamainya. Dicatat apa adanya, tidak dikarang.

### 12.4 `.cms` — collision (OBSERVED; **loader tidak ditemukan**)

`.cms` tidak dibaca `io3dengine.dll` maupun `opcode.dll` — **`opcode.dll` punya
NOL prosedur berawalan `Load`**, jadi dia tidak pernah membuka file.
`ioEntityGroupBuilder::ParsingCollisionMesh` @ `0x10077dd0` hanya menerima
`ioTextStream` + `LineParsing` lalu memanggil `SetCollisionShape` dengan
**hash name**; `ParsingSkeleton` @ `0x10077c40` sama. Artinya pembaca binernya
kemungkinan di `lostsaga.exe`. **Layout di bawah murni OBSERVED dari byte**,
bukan dari loader yang di-decompile — itu bedanya, dan dicatat supaya tidak
terbaca sebagai fakta level-loader.

Tiga versi, semuanya closing tepat di EOF:

```
--- ver 5000 (227 file) : MESH -------------------------------------------
"CMS\0" | u32 5000 | u32 V | f32 field_at_12 | V x vec3 | F x 3 x u16
    F = (size - 16 - 12*V) / 6      <- TIDAK dideklarasikan di file
    field_at_12 = 1 float32, arti belum diketahui (rentang -4560..6777)

--- ver 5500 (289 file) : PRIMITIF + tulang ------------------------------
"CMS\0" | u32 5500 | u32 n
       | n x [ u32 type | vec3 center | 3 x vec3 axes | vec3 size ]   (64 B)
       | [extra blob]
       | cstr bone_name

--- ver 5700 (41 file) : sama, TANPA field `type` ------------------------
"CMS\0" | u32 5700 | u32 n
       | n x [ vec3 center | 3 x vec3 axes | vec3 size ]              (60 B)
       | cstr bone_name
```

**Bukti `axes` adalah basis ortogonal (bukan asumsi):** 241/241 file v5500
`count == 1` dan 37/37 file v5700 `count == 1` punya `max|dot antarsumbu|
< 1e-3` (terburuk **2.7e-08**) dan `‖sumbu‖ = 1`. v5700 tepat **identity**
(`md = 0`) → OBB/AABB murni. Ini cocok dengan RTTI `opcode.dll`
(`OBBCollider`, `SphereCollider`, `CollisionAABB`).

- `extra_len == 16` pada **44 file** → **INFERRED** sphere (`vec3 center` +
  `float radius`); semuanya `radius > 0` dan finit (44/44 plausible).
- `type` v5500: 5 = **181** · 12 = 45 · 4 = 41 · 0 = 40 · 1 = 10 · 2 = 10 ·
  3 = 7 · 11 = 2 · 15 = 1 · **1065353215 = 2**. Nilai terakhir itu
  `0x3F800000` = **1.0f** → jejak *misalignment* pada file `count > 1`,
  jadi stride 64 B tetap belum benar untuk `count > 1` (48 file v5500 + 4 v5700).
- Nama tulang = **relasi hitbox ↔ tulang** yang diminta:
  `Bip01 R Hand` (142) · `Bip01 L Hand` (64) · `Bip01 Head` (27) ·
  `Bip01 R Foot` (11) · `Bip01 L Foot` (10) · `Bip01 Pelvis` (8).

### 12.5 Validasi Fase 3

| metrik | `.skl` | `.msh` | `.cms` |
|---|---|---|---|
| magic benar | **486 / 486** | **12.851 / 12.852** | **557 / 557** |
| EOF exact | **485 / 486** | **12.851 / 12.852** | **557 / 557** |
| error parse | **0** | **1** | **0** |
| NaN/inf | 0 | 0 | 0 |
| bersih penuh | **485 / 486 (99,8 %)** | **12.851 / 12.852 (99,99 %)** | **505 / 557 (90,7 %)** |

**Straggler `.skl` tunggal = bukan gagal parse.** `rs\resource\skeleton\
npc_ske_size_huge.skl` berukuran 18.506 B dan walk berhenti di **9.253 — tepat
setengahnya**. Diuji dengan memotong separuh kedua jadi file sendiri:
**block B = `SKL\0`, ver 1000, 52 tulang, end 9.253 == size 9.253, exact = True.**
Jadi file itu memang berisi **dua rekaman `SKL\0` utuh bertumpuk** (keduanya
52 tulang; 2.995 byte berbeda = transform bind berbeda, cocok dengan nama
"size_huge"). Parser benar; file-nya yang ganda.

**Straggler `.msh` tunggal = bukan mesh.** `map\resource\mesh\
pve_d01_forest_bridge_01.msh` bermagic `00 00 02 00`, bukan `MSH\0`.
Ukurannya **4.194.348 B** dan `u16` di offset 16 & 18 keduanya **1024** →
header 44 B + **1024 × 1024 × 4 B** data piksel. Jadi itu **tekstur/litmap
mentah 1024²** yang tersimpan dengan ekstensi `.msh`, bukan geometry.
Satu-satunya dari 12.852; semua saudaranya (`pve_d01_forest*.msh`) normal.

Versi `.msh` terkensus: **2000 = 12.714** · **2002 = 137**.

`.cms` rinci: v5000 **227/227** · v5500 **241/289** · v5700 **37/41**.
Sisa 52 file = `count > 1`, lihat §12.4.

`human_body.msh` (sampel tervalidasi penuh): version 2000, mesh_type 1,
flags `0x139`, V = **606**, F = **856**, submesh 2 = `[[0,84,0,116],[84,522,348,740]]`,
bone_name_count **19**, EOF exact, `aabb_matches_positions` true, panjang normal
0.9999999–1.0000001, jumlah bobot **1.0**, indeks tulang 0–18 (semua dalam rentang,
0 non-integral), 0 segitiga degenerat, `face_index_max` 605 < 606.

**Catatan jujur:** 4 field `u32` pada submesh belum terurai. Dua pertama =
rentang vertex (`0+84 = 84`, `84+522 = 606` = vertex_count ✓); dua terakhir
(`0,116` dan `348,740`) tidak menjumlah ke `face_count = 856`. Dicatat terbuka.

### 12.6 Ekspor — siap dibuka di Blender / Unity

`export_mesh.py` memakai ulang `parse_msh`, lalu menulis per mesh:
`<stem>.obj` + `<stem>.mtl`, `<stem>.glb`, `<stem>.gltf` + `<stem>.bin`.
Material & tekstur **tidak ada di dalam `.msh`** — keduanya dicari oleh kembaran
stem (`rs\resource\material\<stem>.txt`, `map\resource\texture\<stem>.dds`);
**5.579 stem** punya `.msh` + salah satu/keduanya.

**Tabrakan stem (dij temukan saat batch penuh):** 12.852 `.msh` hanya punya
**12.823 stem unik** — **29 stem** punya 2 berkas (`map\resource\mesh` vs
`rs\resource\mesh` 21, vs `rs\resource\material` 5, `map\mesh` vs
`map\resource\mesh` 3). Tanpa pembeda, berkas kedua menimpa yang pertama.
Pembeda pertama yang saya pakai (`basename` folder induk) **gagal** — `map\mesh`
dan `map\resource\mesh` sama-sama berakhiran `mesh`, jadi 24 tabrakan tersisa.
Yang benar: **path induk relatif ke root** → `<stem>__extracted__map__resource__mesh`.

Lokasi: **`rea-work\parsed\3d\export\`** — **batch penuh 12.851 mesh, 1 error**
(`pve_d01_forest_bridge_01`, bukan mesh — lihat §12.5), **64.275 berkas**
= 12.851 × 5 (`.obj` `.mtl` `.glb` `.gltf` `.bin`).

| verifikasi | hasil |
|---|---|
| header GLB (magic/version/total length) | ok semua |
| chunk JSON di dalam `.glb` == isi `.gltf` | ok semua |
| accessor lebih pendek dari bufferView | **0** |
| `v`/`vn`/`vt`/`f` pada `.obj` == V/F sumber | ok (human_body 606/606/606/856) |
| `skin` hanya pada mesh ber-flag `0x8` | ok (human_body & beast_body_dummy punya; yang statis tidak) |

**Batasi yang diketahui:** joint node ditulis **identity** dan `skins` tanpa
`inverseBindMatrices` — bind pose aslinya ada di `.skl`, bukan di `.msh`, dan
**0 stem punya `.msh` + `.skl` dengan nama sama** (164 stem punya `.skl` tapi bukan
body karakter). Jadi skin di `.glb` = struktur yang benar, transform-nya identity.
Gambar `.dds` tidak di-embed (glTF mau PNG/JPEG); nama material tetap ditulis.

### 12.7 Ledger bukti §12

| klaim | bukti | status |
|---|---|---|
| urutan stream `.msh` | urutan `if` di `LoadFileInternal` `0x100e2990` | OBSERVED |
| indeks tulang = float32 | `0x3F800000` = 1.0f; `human_body` v4 → `[0,13,13,13]` | OBSERVED |
| `.skl` root = `"NoParent"` | string literal di data | OBSERVED |
| `.cms` axes ortogonal | max\|dot\| 2.7e-08 pada 278 file | OBSERVED |
| `.cms` ver 5500 = OBB | RTTI `OBBCollider` di `opcode.dll` | INFERRED |
| `.cms` extra 16 B = sphere | `radius > 0` 44/44 | INFERRED |
| pembaca `.cms` di `lostsaga.exe` | `opcode.dll` nol `Load*`; `ParsingCollisionMesh` baca teks | INFERRED |
| bit `0x10` `.msh` | selalu bersama skinning, tanpa loader penama | **UNKNOWN** |
| 4 u32 submesh `.msh` | 2 pertama = rentang vertex; 2 sisa ≠ face_count | **UNKNOWN** |
| `field_at_12` `.cms` v5000 | float32, rentang -4560..6777 | **UNKNOWN** |
