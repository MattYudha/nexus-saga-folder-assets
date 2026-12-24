# TUTORIAL LENGKAP — dari clone sampai karakter tampil

Panduan langkah demi langkah untuk dua repo ini. Ditulis untuk orang yang **belum
pernah** menyentuh korpus Lost Saga maupun loader Unity-nya.

**Waktu:** ~30 menit untuk sampai melihat karakter di layar.
**Yang dibutuhkan:** Git, Unity 2022.3 (atau versi lain — tidak sensitif), Python 3.9+.

---

## 0. Peta besar dulu

Ada **dua repo**, dan kamu butuh keduanya:

| Repo | Isi | Ukuran | Wajib? |
|---|---|---|---|
| `nexus-saga-folder-assets` | geometri `.glb/.obj`, tekstur `.png`, potret, katalog, tools, loader, docs | ~2,9 GB | **Ya** — mulai dari sini |
| `nexus-animasi-dll` | korpus mentah: `.skl`, `.ani`, `.dds`, `.msh`, `.ini` | 3,65 GB | Hanya kalau mau menggarap animasi |

Keduanya di `https://github.com/MattYudha/`.

**Yang akan kamu dapat di akhir:** karakter 3D berdiri di layar Unity, lengkap
dengan teksturnya. **Yang tidak akan kamu dapat:** karakter beranimasi. Itu belum
dikerjakan di mana pun — lihat bagian 8.

---

## 1. Clone

```bash
cd D:\            # atau di mana pun kamu punya ~10 GB kosong
git clone https://github.com/MattYudha/nexus-saga-folder-assets.git
```

Kalau koneksimu putus di tengah:

```bash
cd nexus-saga-folder-assets
git fetch --depth 1 origin main
git checkout main
```

**Jangan** klik "Download ZIP" di GitHub — 129.000 berkas akan dibangun di server
dan sering gagal.

Repo kedua (opsional, menyusul nanti di bagian 7):

```bash
git clone https://github.com/MattYudha/nexus-animasi-dll.git
```

---

## 2. Lihat isinya SEBELUM menyentuh Unity

Ini cara tercepat membuktikan clone-mu tidak rusak. Tidak butuh Unity, tidak butuh
apa pun selain penampil model.

### 2a. Lihat katalog hero

```bash
cd nexus-saga-folder-assets
python -c "import json; d=json.load(open('05_photon_catalog_and_data/catalog.json')); print(len(d['heroes']), 'hero'); print(d['heroes'][0])"
```

Harusnya keluar `221 hero` dan data TITAN-01.

### 2b. Buka satu model di Blender / MeshLab / penampil .obj apa pun

```
01_parsed_3d/export/knight_body.glb
```

`knight_body` itu ksatria berbaju besi. Tingginya ±135 satuan (sentimeter — kamu
akan melihatnya besar di Blender; itu normal, kalikan 0,01 untuk unit Unity).

Kalau Blender: `File → Import → glTF 2.0`, pilih berkasnya. Kalau bentuknya benar
tapi kelabu, itu wajar — teksturnya terpisah (langkah 2c).

### 2c. Lihat teksturnya

```
04_nexus_cache_png/ls-assets/knight_body.png
```

Nama berkasnya **sama** dengan nama mesh. Itu bukan kebetulan — begitulah cara
loadernya memasangkan keduanya.

### 2d. Lihat potret hero

```
04_nexus_cache_png/ls-portraits/titan.png      (1024x1024)
04_nexus_cache_png/ls-items/<nama-item>.png    (1024x1024)
```

**Titik yang sudah terverifikasi:** TITAN-01 dan PULSE-X **tidak ada** di
`ls-portraits/`. Keduanya tidak punya potret di korpus. Jangan mengira clone-mu
kurang lengkap.

---

## 3. Susun folder untuk Unity

Loader mencari berkas di struktur tertentu. Kamu harus **mengganti nama** folder
supaya cocok.

Buat satu folder induk, misalnya `D:\nexus-pack\`:

```
D:\nexus-pack\
├── parsed\
│   ├── 3d\
│   │   └── export\          <- ISI dari  01_parsed_3d/export
│   ├── catalog\             <- ISI dari  02_parsed_data/catalog
│   └── ani\                 <- ISI dari  02_parsed_data/ani
└── extracted\               <- ISI dari  03_raw_rig_anim_tex   (dari repo KEDUA)
    ├── map\resource\skeleton\
    ├── rs\resource\skeleton\
    ├── map\resource\animation\
    └── rs\resource\animation\
```

**Pemetaan namanya** — inilah yang paling sering salah:

| Di repo | Jadi |
|---|---|
| `01_parsed_3d` | `parsed\3d` |
| `02_parsed_data` | `parsed` |
| `03_raw_rig_anim_tex` | `extracted` |

`parsed\3d\export` dan `parsed\catalog` itu yang **wajib** untuk langkah 5.
`extracted` hanya perlu kalau kamu punya repo kedua.

---

## 4. Pasang loader ke project Unity

1. Buat project Unity baru (Built-in Render Pipeline; URP juga jalan asalkan shader
   diganti — lihat bagian 9).

2. Salin **keempat** berkas ini dari `07_unity_loaders/core_loaders/` ke `Assets/`
   di project-mu:

   | Berkas | Guna |
   |---|---|
   | `NxAssetLoader.cs` | resolusi jalur + cache byte + baca PNG |
   | `NxGltfMesh.cs` | pembaca GLB 2.0 |
   | `NxAvatarPreview.cs` | MonoBehaviour: kamera + RenderTexture + mesh |
   | `NexusAvatarUnlit.shader` | shader `Nexus/AvatarUnlit` |

   Taruh di subfolder `Assets/NexusLoader/` kalau mau rapi — tidak masalah.

3. Salin **folder PNG** ke dalam project, di jalur yang **persis** ini:

   ```
   Assets/NexusCache/ls-assets/       <- dari 04_nexus_cache_png/ls-assets
   Assets/NexusCache/ls-items/        <- dari 04_nexus_cache_png/ls-items
   Assets/NexusCache/ls-portraits/    <- dari 04_nexus_cache_png/ls-portraits
   ```

   **Jalur ini relatif terhadap project Unity, bukan terhadap `LS_RESEARCH_PATH`.**
   Kalau salah taruh, semua model jadi kelabu.

4. Set environment variable. Cara paling aman: buat berkas
   `Assets/Editor/SetResearchPath.cs`:

   ```csharp
   using UnityEditor;

   [InitializeOnLoad]
   public static class SetResearchPath
   {
       static SetResearchPath()
       {
           System.Environment.SetEnvironmentVariable("LS_RESEARCH_PATH", @"D:\nexus-pack");
       }
   }
   ```

   Ganti `D:\nexus-pack` sesuai tempatmu di langkah 3.

   Kenapa lewat editor script dan bukan System Properties Windows: supaya jalurnya
   ikut tersimpan bersama project, dan tidak bentrok kalau kamu punya lebih dari
   satu salinan paket ini.

---

## 5. Uji: tampilkan satu karakter

1. Buat scene baru. Hapus `Main Camera` bawaan (loader punya kameranya sendiri, dan
   ia meredupkan kamera utama supaya tidak saling ganggu).

   Sebenarnya tidak **wajib** dihapus — `NxAvatarPreview.Ensure()` akan
   mengeluarkan layer-nya dari `mainCam.cullingMask`. Tapi lebih bersih dihapus.

2. Buat GameObject kosong, beri nama `Preview`.

3. Buat berkas `Assets/Scripts/ShowKnight.cs`:

   ```csharp
   using UnityEngine;

   public class ShowKnight : MonoBehaviour
   {
       void Start()
       {
           var av = gameObject.AddComponent<Nexus.NxAvatarPreview>();
           av.Show("knight_body", "knight_body");
           if (!av.HasAvatar) Debug.LogError("Gagal: " + av.LastError);
           else Debug.Log("Berhasil. Mesh=" + av.MeshStem + " Tekstur=" + av.TextureStem);
       }
   }
   ```

4. Pasang skrip itu ke GameObject `Preview` (Add Component → ShowKnight).

5. **Play.** Kamu akan melihat ksatria berbaju besi.

`av.Show(meshStem, textureStem)` — argumen kedua boleh `null`, dan loader akan
mencoba membaca `map_Kd` dari berkas `.mtl` saudaranya.

---

## 6. Kalau tidak muncul — tabel diagnosis

| Gejala | Sebab | Perbaikan |
|---|---|---|
| `Gagal: glb tidak ada: knight_body` | `LS_RESEARCH_PATH` salah, atau folder masih bernama `01_parsed_3d` bukan `parsed\3d` | Cek dua-duanya. Jalur harus `<root>\parsed\3d\export\knight_body.glb` |
| Karakter muncul tapi **seluruhnya kelabu** | PNG tidak ketemu | Pastikan ada `Assets/NexusCache/ls-assets/knight_body.png` **di dalam project**, dan huruf besarnya persis |
| Tidak ada apa-apa, tidak ada error | Kamu melihat kamera utama, bukan RenderTexture-nya | `NxAvatarPreview` merender ke `Target` (RenderTexture). Untuk melihatnya, kamu perlu menampilkannya di UI atau bahan — lihat bagian 9 |
| `Shader 'Nexus/AvatarUnlit' tidak ditemukan` | Shader belum ikut ter-import | Pastikan `NexusAvatarUnlit.shader` ada di `Assets/`, lalu `Assets → Refresh` |
| Semua berkas ada tapi model tetap kosong | Korpus REA tidak terdeteksi | `NxAssetLoader.Available` harus `true`. Tambahkan `Debug.Log(NxAssetLoader.ResearchRoot)` |

**Catatan penting soal `Target`.** `NxAvatarPreview` tidak menggambar langsung ke
layar. Ia merender ke sebuah `RenderTexture` (`av.Target`) pada layer-nya sendiri.
Untuk melihatnya kamu harus menampilkan RenderTexture itu. Ada dua cara:

- **Cara cepat (uji):** tambahkan `RawImage` di Canvas, isi `texture = av.Target`.
- **Cara yang dipakai game Nexus:** komponen `Nx3DView` (VisualElement UI Toolkit)
  yang memasang RenderTexture sebagai `backgroundImage`. Itu **tidak ikut** paket
  ini; kalau mau, salin dari repo utama Nexus.

Sampai kamu melakukan salah satunya, layar akan tampak kosong meski semuanya benar.
Ini kesalahpahaman nomor satu pada loader ini.

---

## 7. Menambah repo kedua (korpus mentah)

Hanya perlu kalau kamu mau menggarap animasi/skinning.

```bash
cd D:\
git clone https://github.com/MattYudha/nexus-animasi-dll.git
```

Lalu salin isinya ke `<root>\extracted\` seperti pemetaan di langkah 3, dan
tambahkan `ani` + `skeleton` ke struktur. Setelah itu
`NxAssetLoader.SklFor("human_man")` dan `AniFor("...")` akan mengembalikan jalur
yang benar (bukan `null`).

Verifikasi cepat:

```bash
python -c "import os; p=r'D:\nexus-pack\extracted\rs\resource\skeleton'; print(len(os.listdir(p)), 'skl')"
```

Harusnya `372`.

---

## 8. PERINGATAN KERAS — baca ini sebelum kecewa

**Animasi belum bisa diputar. Model akan selalu kaku dalam pose bind.**

Ini bukan kekurangan paketmu, dan bukan kesalahan langkah di atas. Sebabnya ada di
kode loader:

1. `NxGltfMesh.Result` hanya menyimpan `Vertices`, `Normals`, `Uv`, `Triangles`.
   Atribut `JOINTS_0` dan `WEIGHTS_0` dari glTF **dibuang saat membaca** — bobot
   tulang tidak pernah sampai ke mesh Unity.
2. `NxAvatarPreview` mengisi `SkeletonPath` dan `AnimPaths` lewat `SklFor()` /
   `AniFor()`, lalu **tidak ada yang memakainya untuk merender**.

Jadi kalau kamu mau animasi jalan, yang harus kamu bangun:

- pembaca `.skl` di sisi Unity (atau jadikan glTF skin lewat `parse_skl.py`)
- pembaca `.ani` yang memetakan kurva ke tulang, lalu `AnimationClip`
- `SkinnedMeshRenderer`, atau jalur glTF skin yang benar

Itu pekerjaan beberapa hari, bukan beberapa menit. Tapi semua bahan mentahnya sudah
ada di kedua repo, dan kedua parser Python (`parse_skl.py`, `parse_ani.py`) sudah
terbukti membaca seluruh korpus tanpa galat — jadi kamu tidak mulai dari nol.

---

## 9. Catatan teknis yang menghemat waktu

**Satuan.** Koordinat korpus dalam **sentimeter**, tanah di `y = 0`, badan manusia
±135. Konversi ke unit Unity = **× 0,01** (`NxAssetLoader.CmToUnit`).

**Kosmetik di-author di ruang tubuh absolut.** Contoh terukur: `bindhair_01` Y
133,64→162,71 (rambut), `2013santa_hat` Y 152,59→176,92 (topi). Jadi memasang topi
= pasang apa adanya, **jangan** sentralkan ke centroid masing-masing — kalau
disentralkan, topi tidak akan pernah pas di kepala.

**Layer.** `NxAvatarPreview.Ensure()` memilih layer kosong otomatis (memindai 30
turun ke 8) dan mengeluarkannya dari `mainCam.cullingMask`. Kalau kamu punya dua
instance, beri `LayerIndex` dan `Origin` yang berbeda **sebelum** `Ensure()`
dipanggil (yaitu sebelum `Show()`), kalau tidak keduanya akan saling terlihat.

**URP.** Shader `Nexus/AvatarUnlit` ditulis untuk Built-in. Di URP ia akan berwarna
magenta. Perbaikannya: ganti `Shader.Find("Nexus/AvatarUnlit")` di
`NxAvatarPreview.cs` dengan shader URP (`Universal Render Pipeline/Unlit`).

**Tekstur tidak tertanam di `.glb`.** Teramati: `images: null`, `samplers: null`.
Itu sebabnya tekstur diambil terpisah dari folder PNG.

**`.gltf` butuh `.bin`.** `.glb` mandiri (buffer tertanam sebagai chunk BIN).
`.gltf` merujuk `.bin` di sebelahnya. Dua-duanya ikut paket, jadi tidak masalah —
tapi kalau kamu memindahkan `.gltf` sendirian, ia akan gagal.

---

## 10. Urutan yang disarankan

1. Langkah 1-2 — clone + lihat isinya tanpa Unity. **5 menit.**
2. Langkah 3-5 — susun folder + karakter pertama muncul. **20 menit.**
3. Baca `08_docs/38-skema-aset-nexus-saga.md` — di situ seluruh skema aset
   dijelaskan dengan angka terukur, termasuk yang belum selesai.
4. `08_docs/39-avatar-kosmetik.md` — cara avatar dirakit dari potongan.
5. Baru langkah 7-8 — korpus mentah + skinning, kalau kamu memang mau ke sana.
