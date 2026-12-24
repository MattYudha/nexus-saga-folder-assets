# KNOWLEDGE NEXUS SAGA — Hasil Reverse Engineering (REA) siap pakai

> File ini = **satu lembar pengetahuan terpadu** dari 4 sesi REA (2026-12-07 s/d 2026-12-19) atas
> `io3dengine.dll` (LostSaga), AyoDance, Ikemen-GO (MIT), dan PhotonBackend — ditulis 2026-12-19.
> Semua angka bertanda **OBSERVED** (dari artefak, aman jadi default) atau **PROPOSED** (keputusan
> desain Nexus).
> Detail bukti per klaim: ledger di [rea-2026-12-07-temuan.md](rea-2026-12-07-temuan.md) §7 + §10–§11.

---

## 1. Kamera arena (quarter-view) — OBSERVED dari `ioTargetLookAtCameraController`

> ⚠️ **Koreksi T-12 (2026-12-19):** angka di bawah = **satuan engine LostSaga (≈cm)** dan memuat rotasi
> pemain yang **tidak** dipakai (kamera Nexus tetap). Versi Nexus dalam **meter** ada di `docs/06 §1.1` + `docs/13 §9`.

```jsonc
{
  "distance":  { "rest": 400, "min": 100, "max": 1000, "current": 400, "snapThreshold": 1.0 },
  "height":    1000,
  "springDist": { "k": 2.5, "d": 0.25 },   // efektif 2K=5.0, 2D=0.5
  "springMove": { "k": 5.0, "d": 0.25 },   // posisi & rotasi
  "rotateSpeed": 4.0,
  "sensitivity": { "yaw": 0.1, "pitch": 0.07 },  // yaw -= inYaw*4.0*0.1 ; pitch -= inPitch*4.0*0.07
  "pitchLimitDeg": 70,                     // clamp ±70
  "moveSpeed": 50                          // OBSERVED: SetSpeed(move,rot) → +0x64 = move, +0x68 = rotasi
}
```

**Rumus spring persis (OBSERVED, sesi 2):**
- `SpringDistDamp`: `f = cur − rest`; jika `|f| ≤ 1.0` → snap `−f`; selain itu
  `(f·K + (prev−cur)·D) · frameDt` — `frameDt` = dt nyata (variabel, dari ioFrameTimer).
- `SpringMoveDamp`: dead-zone `|cur−target| < 1.0` → snap ke target; selain itu
  step = f(K, D, vel dari prev) · frameDt; arah dipilih via cek kolinearitas (dot ≥ 0.99).
- K/D = konstanta **per-detik (FDT)** → integrasi dengan dt nyata client (kamera = layer presentasi,
  tak menyentuh state sim).
- Occlusion: ray camPos→lookAt vs sphere(lookAt, dist) → pull-in ke titik kontak.
- `Update` = `UpdatePos` + `UpdateAngleByDir` (lock-on).

---

## 2. Jiggle/rope (rambut, kain, jaket) — client-only, OBSERVED

**Pipeline (sesi 2–3):**
- Integrator = `ioBulletWorld` vtable `+0x30` (`0x1020f3c0`): **fixed-step 60 Hz + akumulator waktu**
  (sisa disimpan di `+0x44`); `n = min(floor(acc·60), substeps)`; per step: integrate → contact → finalize.
- Rantai dibangun dari **hierarki bone nyata** (jarak node = jarak bone); partikel = **`btSphereShape`**
  (Bullet), radius dari `param[1]`.
- Gravitasi default dunia rope = **(0, −9.0, 0)** → **9.0** (bukan 9.8).
- Broadphase AABB ±1000.

**Constraint rantai (OBSERVED sesi 3) — spring semi-implicit, bukan hard constraint:**
```
for tiap segmen induk→anak:
    if |curDist - rest| > 0.05 * rest:                       // dead-band 5%
        vel += normalize(dir) * (rest - curDist)/dt * stiffness   // stiffness = param[4], default 0.5
    if |vel| > 130: vel = normalize(vel) * min(0.3*|vel|, 80)  // cap kecepatan
// + limit yaw/pitch per segmen (clamp min/max) + damping 0.2 saat mendekati induk
```

**Skema parameter `RopeSpringParam`:**
```jsonc
{
  "gravity":   9.0,   // OBSERVED param[0] = (0,-v,0); default engine 9.0
  "radius":    1.0,   // OBSERVED param[1] = radius sphere
  "coefA":     0.5,   // param[2] di-clamp[0,1]; makna INFERRED (response tumbukan)
  "coefB":     0.5,   // param[3] di-clamp[0,1]; makna INFERRED
  "stiffness": 0.5,   // OBSERVED param[4] = stiffness constraint; 0 = off
  "colliders": []     // vektor handoff collider (STL assign)
}
```

**Wajib Nexus:** jiggle tidak boleh menulis state combat; collision = sphere vs pushbox/OBB
fixed-point di layer render; tuning lewat data, bukan kode; substep tetap 1/60 dengan akumulator.

---

## 3. Collision OBB (hitbox/pushbox) — OBSERVED

- **OBB–OBB** (`0x10135d60`): SAT 15 sumbu; kedalaman penetrasi = **overlap minimum 6 sumbu face**;
  9 sumbu edge×edge hanya boolean; **tanpa epsilon**.
- **OBB–Sphere** (`0x10136c10`): **boolean-only** (tanpa depth); hit ⟺ `r² ≥ Σ max(excess,0)²`
  (kuadrat, tanpa pembagian).
- Box layout: center `+0x00`, axes `+0x0c/+0x18/+0x24`, extents `+0x30/+0x34/+0x38`, disable `+0x40`.
- Caller statis OBB–OBB = **tabel dispatch collision** (14 overload `ioMath::TestIntersection`
  sebagai RVA @ `0x102a2740`); engine **mengimpor `OPCODE.DLL`** (narrow-phase eksternal).
- **Kesimpulan U3 (negatif):** consumer pushback **tidak ada di io3dengine** → pemetaan
  depth→pushback adalah logika game.

**Wajib ditambah Nexus (tidak ada di engine):** simpan **`axisIndex`** (sumbu face pemenang) untuk
arah pushback; semua op fixed-point (dot/abs/compare/min); cross butuh rentang 64-bit.

---

## 4. Hero swap / Tag (Ikemen GO, MIT) — OBSERVED

- `TagIn`/`TagOut` (`bytecode.go:5260-5432`): swap `changeState`/`standby`/`ctrl`/
  `changeTagOrder` (hanya TM_Tag)/`changeTagLeader`.
- `SCF_standby` → kontrol false, **hit-detection dilewati**, kamera tak ikut, karakter tetap
  disimulasikan.
- **Tidak ada** cooldown, HP bersama, biaya swap, atau swap-saat-hitstun.

**Wajib ditambah Nexus (PROPOSED di atas Ikemen):** cooldown swap (3 dtk netral / 12 dtk defensif),
HP milik pemain, `SwapLock` saat startup/hitstun/Critical, state 1800/1810 i-frame 10 tick,
juggle = pool milik korban (S1) tidak di-reset saat penyerang swap.

---

## 5. VFX deklaratif (AyoDance `AvTblPtLst.dat`) — OBSERVED

- Tabel teks 44 kelas partikel; tiap subclass: `NumPtc`, `Blbd` (billboard), `StrT` (start time),
  `ImgN` + rentang min–max untuk pos/vel/accel/rot/rotVel/scale/scaleVel/count/color/colorVel/warp/burn.
- Skema target Nexus: `effectId`, `billboard`, `startTimeMs`, `imageRef`, `particleCount [min,max]`,
  semua `vc*` sebagai rentang; runtime **pool** (bukan `new` per efek).
- `SCRIPT\*.bin` = terenkripsi (header + payload entropy tinggi); `.dat` = teks → cukup observasi.

---

## 6. Checklist fitur sosial/ekonomi (AyoDance `list.gul`, 184 root UI) — OBSERVED

| Root UI (AyoDance) | Padanan Nexus | Status |
|---|---|---|
| `LumiGacha`/`LumiInventory`/`LumiUpgradeZone` | Gacha + Inventory + Upgrade | belum |
| `AudiPass`/`AudiPassRenewal` | Battle Pass | belum |
| `CoupleGarden*`/`SoulMate` | Couple/Soulmate | belum |
| `FamBossBattleRoot`/`ClubGuildRoot` | Squad/Guild + Guild Boss | Squad ADA; boss belum |
| `AvatarDyeingRoot`/`DressingRoomBoard` | Avatar cosmetics/dyeing | avatar ADA; dyeing belum |
| `RpsMiniGameEvent`/`PianoChallengePopup` | Mini-game event | belum |

Pakai sebagai checklist terbukti-pasar, bukan target wajib; prioritas ikut roadmap Nexus.

---

## 7. Verifikasi artefak PhotonBackend — OBSERVED

- `PhotonBackend.Api.dll` (Debug/net8.0): .NET 8, 406 TypeDef, 2.966 MethodDef, 47 AssemblyRef,
  MVID `4f798ee6-…` — cocok dengan source & `docs/ARCHITECTURE.md` (guest login → Photon auth →
  webhook → result → rating; skor divalidasi `max == WinScore`, `min < WinScore`, slot ∈ {0,1}).
- `Patcher.exe` (AyoDance): .NET Framework 4.7.2 — contoh pola launcher .NET terpisah.
- Risiko terbuka (lama): `appsettings.Development.json` ter-track berisi secret → user-secrets sebelum rilis.

---

## 8. Ledger U1–U4 (status akhir)

| ID | Status | Jawaban singkat |
|---|---|---|
| U1 | ✅ terjawab (sesi 3) | param[0]=gravitasi 9.0, param[1]=radius sphere, param[4]=stiffness constraint 0.5 (semi-implicit, dead-band 5%); param[2]/[3] tetap INFERRED (kosmetik untuk desain) |
| U2 | ✅ terjawab (sesi 2) | `+0x64` = move speed 50.0 via `SetSpeed(move,rot)`; `+0x68` = rotasi 4.0 |
| U3 | ✅ terjawab (sesi 3, negatif) | consumer pushback tidak ada di io3dengine (narrow-phase = OPCODE.DLL) → `axisIndex` + pushback = desain Nexus sendiri |
| U4 | ✅ terjawab (sesi 2, observasi) | `.bin` = terenkripsi; `.dat` = teks; tidak didekode (docs/90) |

---

## 9. Lokasi semua file hasil riset

| File | Isi |
|---|---|
| `C:\Users\US3R\NyxCreats\docs\research\knowledge-nexus-saga-rea.md` | **File ini** — pengetahuan terpadu siap pakai |
| `C:\Users\US3R\NyxCreats\docs\research\rea-2026-12-07-temuan.md` | Laporan lengkap 3 sesi (semua temuan + ledger evidence_id #1–#28 + §10–§11) |
| `C:\Users\US3R\NyxCreats\docs\research\rea-2026-12-07-upgrade-data.md` | Peta upgrade → docs/06, /08, /13, /19, /21 + checklist patch |
| `C:\Users\US3R\NyxCreats\docs\research\rea-deepseek-playbook.md` | Playbook REA versi perintah (semua larangan → kewajiban) |
| `C:\Users\US3R\NyxCreats\docs\research\backlog-riset-logic.md` | Backlog riset per domain (baris OBB/rope/kamera diupdate) |
| `C:\Users\US3R\NyxCreats\docs\research\kebutuhan-lostsaga-ayodance.md` | Checklist kebutuhan LostSaga & AyoDance (§E = hasil REA) |
| `C:\Users\US3R\rea-work\README.md` | Panduan folder kerja + cara membuka ulang sesi REA |
| `C:\Users\US3R\rea-work\binaries\` | Salinan target: `io3dengine.dll`, `Patcher.exe`, `iovoicechat.dll`, `lslog.dll` |
| `C:\Users\US3R\rea-work\ayodance-text\` | Salinan teks AyoDance (`AvTblPtLst.dat`, `list.gul`, `macro.txt`, dll.) |
| `C:\Users\US3R\rea-work\evidence\io3dengine-evidence-2026-12-07.json` | Bundle bukti sesi 1 (33 record) |
| `C:\Users\US3R\rea-work\evidence\io3dengine-evidence-2026-12-07-2.json` | Bundle bukti sesi 2 (47 record) |
| `C:\Users\US3R\rea-work\evidence\io3dengine-evidence-2026-12-08-3.json` | Bundle bukti sesi 3 (51 record) |
| `C:\Users\US3R\rea-work\evidence\io3dengine-2026-12-07.snapshot.json` | Snapshot Ghidra (421 KB) — buka ulang analisis cepat |
| `C:\Users\US3R\rea-work\notes\s3-draft.md` | Catatan kerja sesi 3 |
| `C:\Users\US3R\NyxCreats\docs\research\rea-2026-12-19-lostsaga-systems.md` | **Laporan sesi 4** — arsitektur sistem engine, inventaris rs.iop/map.iop, codec `.iop`, + **§8 sesi 4 lanjut**: read path, walk penuh 49.510, peta combat-feel, matrix decode, GetBuffer-112 |
| `C:\Users\US3R\rea-work\PacDbg.cs` | **Probe runtime** (P/Invoke iopac.dll x86) — read sequence + 12 pw + divide/memory-load; output = sumber §8.3 |
| `C:\Users\US3R\rea-work\PacExtract.cs` | **Extractor bersih** (pure C#+iopac) `--pac --pw --filter --out`; walk LFH+DD sendiri; skip-file-ada + try/catch per file → `extract_errors.txt`; **dipakai untuk ekstraksi penuh §10** |
| `C:\Users\US3R\rea-work\PacMapTest.cs` | Uji password map.iop (seed c84 vs c98) → `RebirthPW1` menang |
| `C:\Users\US3R\rea-work\ProbeIdx.cs` | Cek idx internal iopac (`GetPacHasFile`) vs baris TSV |
| `C:\Users\US3R\rea-work\iop_walk.py` | Walker LFH+DD (rs/map) → `names_rs.txt`/`names_map.txt` (`name\tcrc\tsize`, files-only) |
| `C:\Users\US3R\rea-work\names_rs.txt` / `names_map.txt` | 48.914 / 37.329 nama + crc + size (urutan walk) |
| `C:\Users\US3R\rea-work\extracted\rs\` | **EKSTRAKSI PENUH §10** — 48.914 file / 988,6 MiB, 0 gagal. Mesh 174 `.msh`+321 `.cms`, skeleton 372 `.skl`, animasi **17.068 `.ani`**, config 5.235 `.ini`, VFX **12.895 `.txt`** (descriptor partikel plaintext), shader 87 `.fx`/86 `.fxo`, script 6 `.lua`, xml 896 |
| `C:\Users\US3R\rea-work\extracted\map\` | **EKSTRAKSI PENUH §10** — 37.329 file / 2,7 GiB, 0 gagal. Mesh **12.673 `.msh`**, tekstur **16.510 `.dds`** (1,8 GiB), audio 1.796 `.wav`+48 `.ogg`+1 `.mp3`+1 `.flac`, skeleton 113 `.skl`, animasi 245 `.ani` |
| `C:\Users\US3R\rea-work\report_extract.py` | Laporan ekstraksi (os.walk → histogram ekstensi, folder top-level, sisa disk C:) — bukan parser |
| `C:\Users\US3R\rea-work\parsers\lsbin.py` | **Primitif stream biner bersama** — `BinReader` (u8/u16/u32/i32/f32/vec2/vec3/quat D3DXQUATERNION/mat4 D3DXMATRIX row-major/cstr length-prefix/magic/eof) + `Truncated` + `finite`/`norm3`/`norm4`. Dipakai parse_skl / parse_msh / parse_cms |
| `C:\Users\US3R\rea-work\parsers\parse_combat_ini.py` | **Fase 1** — angka combat `.ini`/`.lua` → `parsed\combat\` (sampel mercenary 001–005) |
| `C:\Users\US3R\rea-work\parsers\parse_ani.py` | **Fase 2** — `.ani`: magic/version/track/keyframe + **dekoder QComp** (`DecompSmallThree`/`Decomp8Bytes`) + event tertanam + konversi **tick 60 Hz** → `parsed\ani\`. CLI `--dir --glob --sample --all --keys --csv` |
| `C:\Users\US3R\rea-work\parsers\parse_skl.py` | **Fase 3a** — `.skl`: hierarki tulang, parent index, bind pose, sentinel `"NoParent"` → `parsed\3d\` |
| `C:\Users\US3R\rea-work\parsers\parse_msh.py` | **Fase 3b** — `.msh`: submesh, vertex pos/normal/UV, indeks segitiga, **bone weights/skinning** → `parsed\3d\`. CLI `--verts N --faces N` |
| `C:\Users\US3R\rea-work\parsers\parse_cms.py` | **Fase 3c** — `.cms`: v5000 = mesh collision (V vertex + F segitiga u16); v5500/v5700 = primitif OBB (+sphere) + **nama tulang** → `parsed\3d\` + OBJ di `parsed\3d\obj\` |
| `C:\Users\US3R\rea-work\parsers\export_mesh.py` | **Ekspor 3D** — `.msh` → `.obj`+`.mtl`, `.glb`, `.gltf`+`.bin`; material/tekstur dicari dari kembaran stem (`rs\resource\material\<stem>.txt`, `map\resource\texture\<stem>.dds`) → `parsed\3d\export\`. **Batch penuh: 12.851 mesh → 64.275 berkas**; 29 stem bentrok antara dua folder, diberi suffix `<stem>__extracted__<folder>…` |
| `C:\Users\US3R\rea-work\parsers\lsmodel.py` | **Reader `#MODEL_CFG`** (bukan `parse_*.py`, dipanggil sebagai modul) — deskriptor model + resolver nama mesh telanjang ke **dua root**: `rs.iop` = skeleton/animasi/material/effect, `map.iop` = mesh/tekstur/collision/audio. Dipakai `parse_combat_ini.py` (rantai model) + acuan Fase 3. Section **boleh absen** (`staticmodel/*.txt` tanpa `#SKELETON`/`#ANIMATION_LIST`) |
| `C:\Users\US3R\rea-work\parsers\emit_nexus_asset_schema.py` | **Manifest identitas aset** — sensus korpus 86.243 file + join rate `#MODEL_CFG`, dipetakan ke namespace `nexus.*` → `parsed\nexus_assets.v1.json`. Skema: `docs\38-skema-aset-nexus-saga.md`. CLI `--root --out --per-asset --no-json --quiet` |
| `C:\Users\US3R\rea-work\extract_errors.txt` | **0 baris** — tidak ada kegagalan di 86.243 file |
| `C:\Users\US3R\rea-work\cd_extract.py` | Walker LFH+DD rs.iop → `names_all.txt` (48.914 nama) |
| `C:\Users\US3R\rea-work\decode*.py`, `hexdump.py` | Matrix decode payload (semua negatif) |
| `C:\Users\US3R\rea-work\names_all.txt` | 48.914 nama file rs.iop (mirror) |
| `C:\Users\US3R\rea-work\lostsaga-data\` | Mirror teks paket — ~~0 B (codec terblokir)~~ **SUPERSEDED**: ekstraksi penuh §10 langsung ke `extracted\rs\` + `extracted\map\` (86.243 file), mirror ini tidak jadi dipakai |
| `C:\Users\US3R\rea-work\evidence\io3dengine-evidence-2026-12-19-4.json` | Bundle bukti sesi 4 (RTTI iopac + inventaris kelas io3dengine) |
| `C:\Users\US3R\rea-work\evidence\` (sesi 4 lanjut 2026-12-21) | Bundle bukti read path + walk + decode (io3dengine + iopac) |

**Namespace data → `nexus.*` (2026-12-22).** Konstanta `SCHEMA` di kelima parser diganti
`lostsaga.<x>.v1` → `nexus.<domain>.v1` (`nexus.anim.v1` / `.mesh.v1` / `.rig.v1` / `.collide.v1` /
`.combat.v1`), dan `export_mesh.py` ikut di-rebrand (`# nexus .msh -> …`; glTF `generator` →
`"export_mesh.py (nexus.mesh.v1)"`). Label lama tidak dibuang — tetap hidup sebagai
`provenance.sourceSchema`. Aturan lengkap + `assetKey`/`assetId` + kamus alias:
`docs\38-skema-aset-nexus-saga.md`. Manifest mesin: `parsed\nexus_assets.v1.json`.

**Integritas target:** `io3dengine.dll` SHA-256 `cb4ba828…9764` (PE32 x86, image base `0x10000000`,
RVA = alamat − `0x10000000`) · `Patcher.exe` SHA-256 `11c84346…162` · `PhotonBackend.Api.dll` SHA-256
`10633012…379a` · `iopac.dll` SHA-256 `05931989…27e2`.

---

## 10. Sistem LostSaga — arsitektur engine & peta sistem (sesi 4, 2026-12-19)

> Detail + ledger bukti: [rea-2026-12-19-lostsaga-systems.md](rea-2026-12-19-lostsaga-systems.md) §3–§4, §6–§7.
> **Sesi 4 lanjut (2026-12-21):** read path + walk penuh + peta combat-feel → §8 (khususnya §8.4–§8.6);
> read sequence + password + divide/memory-load + GetBuffer-112 → §8.1–§8.3.

**Arsitektur engine (OBSERVED RTTI `io3dengine.dll`, 1.095 prosedur / 33 kelas):**
- Scene = `ioEntityGroup`: manager entri (add entity/animation/decal/event/**rope-spring**/world-force,
  attach effect, culling per entri, cache biped matrices).
- Animasi = `ioAnimation`: **track berbobot** (`GetTrackWeight/ForceWeight`) + **time-rate**
  (`GetTimeRate/GetTimeFactor`) + event waktu; `ioAnimationEventManager` = **event dimuat dari file
  data** (`LoadFile`, `isAnimationEventFile`, `GetAnimationEventByName`) → cue hit/VFX/sound datanya.
- VFX = `ioEffect`/`ioEffectFactory`: satu efek = **model-system + particle-system + light**
  (`AddModelSystem/AddParticleSys/CreateLightSystem`), affector (linear-force/scale/rotate/emit/
  **biped-trail**) + `ioMeshTrailer`/`ioMeshControlPoint`.
- Rangka = `ioSkeleton`: biped blend/lock (`CreateBiped/BlendBiped/LockBlend/GenerateBipedList`) +
  `AddRopeSpringCurve/HasRopeSpring/DebugRopeCollisionBox` (jiggle terikat rangka = sesi 2–3) +
  soft-skinning `ioMesh::AddSoftVertexBuffer/BuildSoftSkinningBuffers`.
- Render = queue-based (`ioRenderSystem/ioRenderQueue/ioRenderable`); fisika Bullet (sesi 1–3).
- Semua layer presentasi → **client-only**; aturan Quantum tetap: tidak menulis state sim.

**Peta sistem yang diminta (LostSaga → Nexus):**
| Sistem | LostSaga (OBSERVED) | Nexus |
|---|---|---|
| model / animation | `resource/animation` 17.096 + model/mesh/skeleton + kelas §3 | anim controller event-file (docs/19); 2 base body (docs/10) |
| vfx | `resource/effect` 12.904 + `shader/` 238 (toon/glow/bloom/lightmap/outline/decal) + komposit `ioEffect` | skema deklaratif berentang AyoDance + pool runtime (docs/21) |
| skillset / combo / damage / health status | config `sp2_skill*`, `sp2_attack_at*`, `sp2_stat_attr*`, `sp2_char*`, `sp2_buff*` + scripts lua (`skilldata/buffskill/attackskill/skillmanager`) + `xml/ai`, `xml/*skilllist*` | data server + docs/13; **angka LS kini terbaca** (`.ini` plaintext, §9.3) — gali dari `extracted\rs\config\` |
| mapping / openworld / map | `map.iop` mesh 13.056 + texture 16.531 + `resource/tables` 9 `.dat` + `shader/lightmap*`; konten field `config/fieldnpc/mercenary/monster_defen/mode` | aset client + konten field server (ASP.NET) |
| relix mode | **UNKNOWN** — 0 hit di exe packed, string engine, nama rs.iop+map.iop | menunggu user (K1) |

---

## 11. Codec payload `.iop` + read path (sesi 4 & 4-lanjut 2026-12-21)

**Read path = TERBAKA (read sequence OBSERVED decompile + probe runtime `PacDbg.cs`):**
1. `AddPackFile` → `GetPac` (`CBigPac*`) → `GetPacPassword(out[20], 0x14, 0, m_eLocalType)` → `OpenBigPac(pac, name, true, true, pw)`.
2. *(divide)* `BeginDividePackFile(name, 0)` → `LoadDividePackFile(buf, pw)` → `DivideLoadResult 2` → `IsMemoryLoading True`, `GetTotalLoadBytes 457.717.940` (**seluruh rs.iop ke memori** = progres K2).
3. `LoadInternal`: `GetPacHasFile` → `GetFileSize` (=usize) → `GetBuffer(idx, buf, usize)`.
4. `.ini` + `GetFileComment` atoi==1 → `EncryptDecryptData(..., FALSE)` = table-XOR **DECRYPT** in-place.
- `GetPacPassword` = `pw = EncryptDecryptData(blob, 20, …, true)`; 7 LocalType (`0x71f2e06` blob `.bss` nol + 6 hardcoded) × param_3∈{0,1} = 12 pw; tabel T 60 B = dua belasan 30 B (enc/dec beda operasi). Detail: [laporan sesi 4](rea-2026-12-19-lostsaga-systems.md) §8.1–§8.2.

**Password PECAH (2026-12-21 lanjut 2, `PacMapTest.cs`):** `rs.iop` DAN `map.iop` pakai pw sama =
**`RebirthPW1`**. Rantai: octet `[157,185,155,6]` (IP) XOR seed 20 B (LE, slot `.bss` `DAT_10306c84`)
→ blob → `EncryptDecryptData(blob,20,…,TRUE)` (table-XOR ENCRYPT n=20) → `RebirthPW1`. Seed slot
`DAT_10306c98` → `%rX!D3%0-c$IF3B00x` → **GAGAL** (112). Dengan pw benar: `GetBuffer=True`, isi
**plaintext** (`.ini` terbaca; `.ogg` head `OggS`). **Koreksi:** `GetBuffer=False`/`112` (§8.3) =
password salah, BUKAN codec rusak; "matrix decode negatif" (§8.6) menguji payload MENTAH (pra-`GetBuffer`).

**Matrix decode payload (semua negatif, oracle CRC+usize):** entropi ≈ 7,99 bit/B; uji zlib raw/zip/gzip
(byte 0–5), table-XOR T n=1…64 + {paylen,usize,csize,20,30,256}, XOR 13 pw, bitrev/`~ROR(x,3)`/nibble-swap,
LZSS grid, LZ4, RC4, deflate bersambung 453 MB → **tidak ada** yang jadi stream deflate.
`DecompressLSCFile` (`~ROR(x,3)`, io3dengine) = 1:1 utk `.lsc`, **bukan** codec rs.iop.
**DERIVED (revisi):** "codec" = **dekripsi ber-kunci password** di dalam `iopac.dll` (dipanggil
`LoadDividePackFile`/`GetBuffer`); iopac tetap instruction-obfuscated (POPCOUNT/CARRY/SBORROW/swi),
callee indirect, tanpa prosedur bernama Decomp/Unzip/Inflate/Decode — tapi dengan pw benar hasilnya plaintext.

**Walk penuh rs.iop (OBSERVED `cd_extract.py`):** **49.510 entri = 596 direktori + 48.914 file**; method
`{0: 597, 8: 48913}`. Histogram ekstensi: `txt` 24.616 · `ani` 17.092 · `ini` 5.235 · `xml` 896 · `skl` 373 ·
`cms` 321 · `msh` 179 · `fx`/`fxo` 173 · `lua` 6 · `iop` 2 · `ttf` 1 · `edg` 1. `names_all.txt` = 48.914 nama.

**Lain-lain:** `lsdump.exe` = crash-dump tool (bukan pac extractor); `resource/wave` (map.iop 2.189) =
**audio** (`.wav/.ogg/.mp3/.flac`) → K3 terjawab. **Batch 1 terekstrak (2026-12-21):** `PacExtract.cs`
menarik **5.241 file** `.ini`/`.lua` dari `rs.iop` (0 gagal) → `rea-work\extracted\rs\` plaintext.
Pertanyaan terbuka: **K1** arti "relix mode" (user; deprioritized) · ~~**K2**~~ **terjawab** (read path +
password `RebirthPW1` + `GetBuffer` plaintext + Batch 1) · ~~K3~~ terjawab.

**EKSTRAKSI PENUH (2026-12-22, §10 laporan `rea-2026-12-19-lostsaga-systems.md`):** `PacExtract.exe`
menarik **seluruh sisa** `rs.iop` (43.673 file baru + 5.241 skip) dan `map.iop` (37.328 baru + 1 skip)
→ **86.243 file, 0 gagal, `extract_errors.txt` kosong**, 988,6 MiB + 2,7 GiB = **3,7 GiB** di
`rea-work\extracted\`. Payload **membengkak 2,26× (rs) / 2,53× (map)** vs pac → iopac juga
**decompress**, bukan cuma decrypt. Temuan baru: `.msh`/`.ani`/`.cms` pembuka `MSH\0`/`ANI\0`/`CMS\0`
+ uint32 LE **version** (bukan length — koreksi §11.2); **ketiganya sudah punya parser** (§11 `.ani`,
§12 `.skl`/`.msh`/`.cms`) plus `export_mesh.py` untuk `.obj`/`.glb`/`.gltf`.
**24.616 `.txt` VFX = descriptor partikel gaya Ogre yang PLAINTEXT** (`particle { emitter Box … texture …dds }`) → sistem VFX
terbaca tanpa parser.

**Peta combat-feel → lokasi (OBSERVED nama; **`.ini` config sudah terekstrak plaintext**, §9.3):** skillset = `config/sp2_skill.ini`
(+`_manual`,`_npc`) + `sp2_accessory_skill.ini` + scripts `skilldata/buffskill/attackskill/skillmanager.lua`;
stat/HP = `sp2_stat_attribute.ini` + `sp2_char.ini`; damage/attack = `sp2_attack_attribute.ini` (+`_npc`) +
`sp2_area_weapon.ini`; buff = `sp2_accessory_buff.ini`; hitstun/combo/attack = `resource/animation/*_stun.ani`
/`*_combo_att_*.ani`/`*_att.ani`; VFX = `resource/effect/*.txt` + `.fx`/`.fxo`.