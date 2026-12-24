# Nexus Saga — Paket Aset Korpus (untuk teman)

**Dibuat:** 2026-12-24
**Isi:** hasil olahan korpus Lost Saga + loader Unity + skema data + dokumentasi.
**Ukuran:** **2,14 GB** di disk (2.142.744.255 byte), terkompresi jadi **617 MB**
**Jumlah berkas:** **69.706** di 7 folder + berkas skrip di akar
(64.808 + 364 + 2.974 + 1.521 + 19 + 16 + 4 = 69.706; dihitung langsung dari disk 2026-12-24,
dan dicocokkan ulang dengan isi arsip 7z — "69708 files" di sana termasuk
`README.md` dan `_build.sh`)

---

## 0. Baca dulu — apa ini dan apa BUKAN ini

Ini **bukan** game jadi. Ini **paket riset**: hasil pembacaan ulang berkas korpus
Lost Saga (`io3dengine.dll`, `opcode.dll`, `iopac.dll`, `rs.iop`, `map.iop`) menjadi
format yang bisa dipakai Unity — geometri `.glb/.obj`, tekstur `.png`, katalog
`.json`, animasi `.ani`, dan rig `.skl`.

Paket ini **tidak memuat** berkas mentah korpus (`03_raw_rig_anim_tex`, 3,74 GB /
86.243 berkas). Loader di `07_unity_loaders` membacanya lewat jalur terpisah; tanpa
folder itu, loader tetap jalan untuk geometri + tekstur + katalog, tetapi tidak bisa
memuat rig/animasi. Lihat bagian 4.

**Dua hal yang TIDAK ada di paket ini dan tidak bisa ditambal dari sini:**
1. **Skinning.** Mesh di `01_parsed_3d/export` **punya** atribut `JOINTS_0` /
   `WEIGHTS_0` di glTF-nya, tapi `NxGltfMesh.Result` hanya menyimpan
   `Vertices`/`Normals`/`Uv`/`Triangles` — bobot dan indeks tulang dibuang saat baca.
   Jadi model tampil dalam **pose bind**, tidak beranimasi. Rig `.skl` + klip `.ani`
   disiapkan jalurnya lewat `NxAssetLoader.SklFor`/`AniFor` dan mengisi
   `SkeletonPath`/`AnimPaths`, tetapi **tidak ada yang memakainya untuk merender**.
2. **Tekstur di dalam `.glb`.** Teramati: `images: null`, `samplers: null`. Tekstur
   diambil terpisah dari `04_nexus_cache_png/ls-assets` (nama = stem yang sama).

---

## 1. Isi paket

> **Tersedia dua repo GitHub.** Paket ini **tidak** memuat korpus mentah. Rangka
> (`.skl`), animasi (`.ani`) asli, tekstur `.dds`, mesh `.msh`, dan tabel `.ini`
> ada di repo kedua:
>
> | Repo | Isi |
> |---|---|
> | `nexus-saga-folder-assets` (repo ini) | geometri `.glb/.gltf/.bin/.obj/.mtl`, tekstur `.png`, potret, katalog, tools, loader, dokumentasi |
> | `nexus-animasi-dll` | korpus mentah: 485 `.skl`, 17.336 `.ani`, `.dds`, 13.055 `.msh`, 5.386 `.ini` — **86.243 berkas / 3,65 GB** |
>
> Cara pakai repo kedua ada di `README.md`-nya sendiri. Ringkasnya: arahkan
> `LS_RESEARCH_PATH` ke sana, dan ganti nama `03_raw_rig_anim_tex` menjadi
> `extracted` supaya cocok dengan yang dicari `NxAssetLoader`.
>
> **Peringatan yang berlaku di kedua repo:** animasi **belum bisa diputar**.
> `NxGltfMesh.Result` membuang atribut `JOINTS_0`/`WEIGHTS_0` saat membaca glTF, dan
> `SkeletonPath`/`AnimPaths` diisi tetapi tidak dipakai merender. Model tampil dalam
> pose bind. Melihat bagian 0 di atas.



| Folder | Berkas | Ukuran | Isi |
|---|---|---|---|
| `01_parsed_3d/export` | 64.256 | 1,51 GB | **12.851 mesh** korpus, masing-masing dalam 5 format berdampingan: `.glb` `.gltf` `.bin` `.obj` `.mtl` |
| `01_parsed_3d/obj` | 552 | 11 MB | Indeks CMS (`cms_index.json`) + ringkasan mesh |
| `02_parsed_data/ani` | 4 | 230 MB | Sensus **17.337 klip** animasi: `ani_census.csv` (17.337 baris data) + 2 ringkasan + sampel JSON |
| `02_parsed_data/catalog` | 7 | 5,5 MB | 6 katalog hasil impor: colliders, combat_moves, cosmetics, gears, heroes, shop |
| `02_parsed_data/combat` | 353 | 67 MB | Data combat hasil parse |
| `04_nexus_cache_png/ls-assets` | 1.613 | 163 MB | Tekstur hasil konversi `.dds` → `.png` |
| `04_nexus_cache_png/ls-items` | 1.142 | 55 MB | Potret item 1024×1024 (render Blender) |
| `04_nexus_cache_png/ls-portraits` | 219 | 12 MB | Potret hero 1024×1024 (render Blender) |
| `05_photon_catalog_and_data` | 1.521 | 2,5 MB | Katalog runtime Nexus + `data/heroes` (221), `data/gears` (884), `data/cosmetics` (410), `data/shop` (2) |
| `06_scripts_and_tools` | 19 | 0,4 MB | Parser REA + skrip Nexus (lihat bagian 3) |
| `07_unity_loaders` | 16 | 0,2 MB | Kode C# loader + rujukan (lihat bagian 4) |
| `08_docs` | 4 | 0,3 MB | `38-skema-aset` (skema aset korpus), `39-avatar-kosmetik` (cara avatar dirakit), 2 laporan sistem Lost Saga |

Catatan penting soal `01_parsed_3d/export`: **64.256 berkas, tapi hanya 12.851 mesh
unik.** Angka tepatnya: 12.851 `.glb` + 12.851 `.gltf` + 12.851 `.bin` + 12.851 `.obj`
+ 12.851 `.mtl` + 1 `.json` indeks. Kalau hanya butuh satu format, `.glb` saja cukup
(dan `.obj`/`.mtl` hanya perlu kalau kamu mau membaca `map_Kd` teksturnya).

---

## 2. Cara memakai — tanpa Unity (paling cepat)

Yang bisa langsung dibuka tanpa install apa pun:

```bash
# 1. Lihat daftar hero + mesin yang dipakainya
python -c "import json;d=json.load(open('05_photon_catalog_and_data/data/heroes/human_man.json'));print(d)"
# atau lihat katalog penuh:
cat 05_photon_catalog_and_data/catalog.json

# 2. Buka satu mesh di Blender / MeshLab / penampil .obj apa pun
#    (mulai dari yang kecil — .glb 2013santa_body.glb, badannya ~135 cm)
01_parsed_3d/export/knight_body.glb
01_parsed_3d/export/knight_body.obj

# 3. Lihat teksturnya
04_nexus_cache_png/ls-assets/knight_body.png
```

**Satuan.** Semua koordinat korpus dalam **sentimeter**, tanah di `y = 0`. Konversi
ke unit Unity = **× 0,01** (`CmToUnit`). Contoh terukur: `knight_body` sumbu Y
`0 → 135,09` cm → 1,35 unit.

**Kosmetik di-author di ruang tubuh absolut**, bukan ber-pivot sendiri. Contoh
terukur: `bindhair_01` Y `133,64 → 162,71` (rambut), `2013santa_hat` Y `152,59 →
176,92` (topi). Jadi menumpuk topi di atas badan = pasang apa adanya, **jangan**
sentralkan ke centroid masing-masing — kalau disentralkan, topi tidak akan pernah
pas di kepala.

---

## 3. Skrip di `06_scripts_and_tools`

### `nexus_tools/` — skrip Nexus (9 buah)

| Skrip | Guna |
|---|---|
| `convert_dds_to_png.py` | `.dds` korpus → `04_nexus_cache_png/ls-assets/*.png` |
| `build_catalog.py` | Bangun katalog runtime dari katalog hasil impor |
| `import_lostsaga_to_nexus.py` | `02_parsed_data/catalog/*` → 6 katalog + laporan impor |
| `emit_ls_hero_data.py` | Emit data hero per-berkas ke `05/data/heroes/` |
| `render_hero_portraits.py` | Render potret hero 1024² (butuh **Blender**) |
| `render_item_portraits.py` | Render potret item 1024² (butuh **Blender**) |
| `nxl_render_lib.py` | Pustaka bersama kedua skrip render di atas |
| `test_gltf_parse.py` | Uji parser GLB |
| `dds_report.json` | Laporan konversi DDS |

### `rea_parsers/` — parser korpus (10 buah)

`lsbin.py` `lsini.py` `lsmodel.py` `parse_msh.py` `parse_skl.py` `parse_ani.py`
`parse_cms.py` `parse_combat_ini.py` `export_mesh.py` `emit_nexus_asset_schema.py`

**Semua skrip mengharapkan akar korpus lewat environment variable:**

```bash
export LS_RESEARCH_PATH=/path/ke/rea-work        # Linux/macOS
set LS_RESEARCH_PATH=D:\rea-work                 # Windows cmd
$env:LS_RESEARCH_PATH = "D:\rea-work"            # PowerShell
```

Jalur default di dalam skrip adalah `C:\Users\US3R\rea-work` — **harus diganti**
kalau ditaruh di tempat lain. Tanpa `LS_RESEARCH_PATH` yang benar, skrip akan
menulis ke folder kosong atau gagal dengan pesan "tidak ditemukan".

Jalankan dengan `python -I` (isolated mode) supaya `site-packages` pengguna tidak
mencemari hasil. `import_lostsaga_to_nexus.py` dan `test_gltf_parse.py` meng-`insert`
folder `rea_parsers/` ke `sys.path` sendiri.

Kalau kamu **tidak** menerima `03_raw_rig_anim_tex` (korpus mentah), skrip-skrip ini
tidak bisa dijalankan — mereka membaca `.msh/.skl/.ani/.dds` mentah. Yang bisa
dijalankan tanpa korpus: `build_catalog.py`, `emit_ls_hero_data.py`,
`test_gltf_parse.py` (terhadap `01_parsed_3d/export`), dan kedua skrip render
(terhadap `01_parsed_3d`).

---

## 4. Loader Unity di `07_unity_loaders`

### `core_loaders/` — ini yang benar-benar jalan

| Berkas | Isi |
|---|---|
| `NxAssetLoader.cs` | Resolusi jalur + LRU cache byte (budget 192 MB) + baca `.png` |
| `NxGltfMesh.cs` | Pembaca GLB 2.0 minimal (JSON chunk + BIN chunk) |
| `NxAvatarPreview.cs` | MonoBehaviour: kamera sendiri + RenderTexture + mesh |
| `NexusAvatarUnlit.shader` | Shader `Nexus/AvatarUnlit` |

**Cara pasang:**

1. Salin keempat berkas ke `Assets/` di project Unity-mu (boleh di subfolder mana pun).
2. Set akar korpus:
   ```
   LS_RESEARCH_PATH = <folder tempat kamu menaruh 01_parsed_3d dan 03_raw...>
   ```
   Default di kode: `C:\Users\US3R\rea-work`. Kalau kamu menaruh paket ini di
   `D:\nexus-pack`, maka `LS_RESEARCH_PATH = D:\nexus-pack`.
3. Susun ulang folder supaya cocok dengan yang diharapkan loader:
   ```
   <LS_RESEARCH_PATH>/parsed/3d/export/<stem>.glb     <- dari 01_parsed_3d/export
   <LS_RESEARCH_PATH>/parsed/catalog/catalog_ls_*.json <- dari 02_parsed_data/catalog
   <LS_RESEARCH_PATH>/parsed/ani/...                   <- dari 02_parsed_data/ani
   <LS_RESEARCH_PATH>/extracted/...                    <- dari 03_raw (kalau ada)
   ```
   Yaitu: **ganti nama** `01_parsed_3d` → `parsed/3d`, `02_parsed_data` → `parsed`,
   `03_raw_rig_anim_tex` → `extracted`. Inilah bentuk yang diharapkan
   `NxAssetLoader` — lihat `GlbFor`, `SklFor`, `AniFor`, dan `CatalogJson` di
   `NxAssetLoader.cs`.
4. Taruh PNG cache di dalam project Unity: `Assets/NexusCache/ls-assets/`,
   `Assets/NexusCache/ls-items/`, `Assets/NexusCache/ls-portraits/`
   (salin dari `04_nexus_cache_png/`). Jalur ini **relatif terhadap project**, bukan
   terhadap `LS_RESEARCH_PATH` — lihat `CacheRoot` dan `PortraitRoot`.
5. Pakai:

```csharp
var go = new GameObject("Preview");
var av = go.AddComponent<Nexus.NxAvatarPreview>();
av.Show("knight_body", "knight_body");     // stem mesh, stem tekstur (boleh null)
```

   `NxAvatarPreview.Show(meshStem, textureStem)` — kalau `textureStem` null, ia
   mencoba membaca `map_Kd` dari berkas `.mtl` saudaranya.

### `quantum_ref/` — rujukan, jangan disalin bulat-bulat

`NxHeroConfig.cs`, `NxHeroes.cs`, `NxMoveAsset.cs`, `NxRoster.cs`,
`NexusMoveBaker.cs`. Ini **kode game Nexus**, bukan loader. Dipakai kalau kamu mau
memahami bentuk data hero/move. Kelimanya bergantung pada tipe Photon Quantum
(`FP`, `AssetRef<T>`, `DeterministicFrame`) yang **tidak ada** di paket ini, jadi
tidak akan terkompilasi sendirian.

### `ui_ref/` — rujukan UI

`NexusLobbyController.*.cs`, `NexusLobby.uss`, `NexusBackend.Inventory.cs`,
`Catalog.cs`. Sama seperti di atas: rujukan cara memakai loader, bukan kode lepas
pakai.

---

## 5. Menyusun sendiri paket ini

`_build.sh` di akar paket adalah skrip staging — **hanya menyalin**, tidak pernah
menyentuh sumber. Jalankan dari Git Bash:

```bash
bash _build.sh
```

Ia memerlukan ketiga pohon sumber (`rea-work`, `photon-backend`, `NyxCreats`)
di posisi yang sama. Kalau kamu hanya menerima paket ini, kamu tidak butuh
`_build.sh`.

---

## 6. Kalau ada yang tidak jalan

| Gejala | Sebab yang paling sering |
|---|---|
| `LastError = "glb tidak ada: <stem>"` | `LS_RESEARCH_PATH` salah, atau `01_parsed_3d` belum diganti nama jadi `parsed/3d` |
| Semua model kelabu, tanpa tekstur | `04_nexus_cache_png/ls-assets` belum disalin ke `Assets/NexusCache/ls-assets` di dalam project |
| Model tampil dalam pose kaku, tidak beranimasi | Memang begitu — skinning belum ada (bagian 0) |
| Potret hero kosong untuk TITAN-01 / PULSE-X | Keduanya tidak ada di korpus; jalur cadangannya `Assets/NexusUI/Resources/hero_titan.png` / `hero_pulse.png` yang **tidak ikut** paket ini |
| Blender tidak ketemu saat render | `render_hero_portraits.py` butuh Blender terpasang di `PATH` |

---

## 7. Status kejujuran

- Angka di bagian 1 dari penghitungan berkas langsung, bukan perkiraan.
- Semua klaim "terukur" di paket ini berasal dari pembacaan berkas nyata; yang
  belum diverifikasi ditandai eksplisit sebagai belum.
- Skinning, animasi, dan tekstur-dari-`.glb` **belum selesai** — itu bukan bug,
  memang belum dikerjakan.
- Paket ini **tidak memuat** berkas mentah korpus (3,74 GB). Kalau temanmu butuh
  menjalankan ulang parser dari nol, kirim `03_raw_rig_anim_tex` terpisah.
