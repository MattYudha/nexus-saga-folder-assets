# 39: Avatar & kosmetik (skema kegunaan setiap item)

> Keputusan user 2026-12-23: kosmetik adalah **avatar pemain** (gaya Roblox) untuk pamer dan mencari komunitas.
> Tampil di **Profil, Plaza, dan area santai**. Di **pertandingan** yang tampil hanya **hero + gear**.
> Tidak boleh ada kosmetik yang menganggur: setiap item wajib punya kegunaan.

## 1. Aturan
| # | Aturan | Ditegakkan di |
|---|---|---|
| A1 | Setiap kosmetik punya satu entri di `data/cosmetics_use.json` | `tools/build_catalog.py`: build gagal bila ada yang belum |
| A2 | Kosmetik tidak pernah tampil di match dan tidak memberi stat | match memakai `NxHeroAssembly` (hero + gear); avatar memakai `NxAvatarLook` |
| A3 | Satu item per slot. Kostum menempati Top + Bottom + Shoes | `InventoryService.EquipCosmeticAsync` |
| A4 | Item tidak dihapus dari katalog; yang belum punya model tetap dijual dan diurutkan paling belakang | `NxShopEntry.NoArt` |
| A5 | Pemain lain melihat avatar dari server, bukan dari klien pemiliknya | `look` di `GET /api/players/{id}/profile` |

A2 mengubah `06 §2`, `08 §8`, dan decision-log 2026-10-24 ("lapisan kostum tidak pernah lepas" di arena).

## 2. Slot dan tempat tampil
| Slot | Nama di UI | Jumlah | Tampil sebagai |
|---|---|---:|---|
| Set | Kostum | 103 | badan penuh |
| Hair | Rambut | 62 | rambut; disembunyikan bila topi menutup kepala |
| HeadAcc | Aksesoris Kepala | 45 | topi, helm, mahkota |
| Back | Punggung | 36 | sayap, jubah, ransel |
| Face | Wajah | 35 | wajah |
| Decor | Pajangan | 33 | di samping avatar; nanti juga perabot Squad HQ (`16 §2`) |
| Aura | Aura | 25 | cahaya di sekitar badan |
| Gloves | Sarung Tangan | 19 | pengganti tangan |
| HandR | Benda Genggam | 18 | bunga, drum, belati, karung hadiah |
| FaceAcc | Aksesoris Wajah | 12 | cahaya mata, anting |
| Pet | Peliharaan | 8 | melayang di samping avatar |
| Waist | Sabuk | 4 | sabuk |
| Backdrop | Latar | 3 | latar panggung Profil; nanti Photo Booth |
| Top, Bottom, Shoes | Atasan, Bawahan, Sepatu | 2 + 2 + 2 | item buatan Nexus |
| Badge | Lencana | 1 | di pinggang |
| **Total** | | **410** | |

## 3. Skema data
```jsonc
// data/cosmetics_use.json, boleh diedit manual
"items": {
  "368000": { "slot": "Back", "model": "angel_wing" },
  "185000": { "slot": "FaceAcc", "model": "eff_eye_flow_red", "tint": "#FF5A5A", "glow": true },
  "2107":   { "slot": "Back", "model": "angel_wing", "standIn": true }
}
```
| Field | Arti |
|---|---|
| `slot` | tempat pakai (tabel di atas) |
| `model` | stem `.glb` asli. Berbeda dari `mesh` di `data/cosmetics/*.json`, yang berisi stem **tekstur** |
| `tint` | warna untuk model yang teksturnya tidak berwarna |
| `glow` | efek cahaya: dicampur aditif (`Nexus/AvatarGlow`) |
| `standIn` | meminjam model lain sampai model Nexus sendiri jadi |

`slot` di berkas ini menang atas `slot` di `data/cosmetics/*.json`, sehingga mengimpor ulang tidak menghapus keputusan di sini.

## 4. Cara avatar dirakit
`NxAvatarLook.Build` (Unity):
1. Badan = kostum, atau baju awal bila tidak memakai kostum. Lalu wajah, rambut, tangan atau sarung tangan, dan sisanya.
2. Model yang **punya tulang** sudah pas di ruang tubuh. Tidak digeser.
3. Model **tanpa tulang** (efek, benda genggam, peliharaan) ditaruh menurut slot dan dikecilkan ke ukuran maksimum slot itu.
4. Pose santai: `public_shop_delay`.

Baju di korpus bernama `drop_x_upper` adalah versi tergeletak di lantai. Yang dipakai adalah `x_body`.

## 5. Tahap
| Tahap | Isi | Status |
|---|---|---|
| 1 | Skema, slot baru, model asli, gambar per item | selesai 2026-12-23 |
| 2 | Avatar di Profil dan Inventory, "Coba pakai" di Shop, avatar pemain lain di Kunjungi Profil | selesai 2026-12-23 |
| 3 | Gerakan dan gaya diam: dijual di Shop > Motion, dipilih di Inventory > Gerakan, tampil di Profil (juga untuk pengunjung) | selesai 2026-12-23 |
| 4 | Plaza: avatar berjalan, nama, emote, chat | menunggu E-D11 (`37` F9) |
| 5 | Pajangan di Squad HQ, Photo Booth | setelah Plaza |

## 6. Terbuka
- 3 item Nexus belum punya model: 2101 Jaket Neon Veridia, 2102 Celana Kargo Distrik, 2103 Sepatu Jet Runner.
- 10 item memakai model pinjaman (`standIn`): baju awal 2003-2005 dan 2104-2110.
- Atasan, bawahan, dan sepatu belum bisa dipadukan: model yang ada selalu satu badan penuh.

## 7. Warna rambut
- Tiap gaya rambut punya 29 lembar warna (`hair_<gaya>_<1..29>`). Warna bawaan ada di katalog (`color`), pilihan pemain disimpan di `DyeState`.
- `PUT /api/me/cosmetics/color` `{itemId, color}`. Sekarang gratis; tarifnya bagian dari E-D7 yang belum diputus.
- Pemain lain melihatnya lewat `lookColors` di endpoint profil.

## 8. Efek aura
- `fx` di katalog menunjuk efek asli. `NxFx.cs` memutarnya (partikel dan model) menempel ke tulang avatar. Tekstur diekspor oleh `tools/export_avatar_assets.py`.
- Shader `Nexus/Fx` punya lintasan alpha terpisah supaya efek tetap terlihat di atas RenderTexture tembus pandang (panggung lobby).

## 9. Gerakan dan gaya diam
- Slot `Motion` (225 item, id 600000 ke atas) dan `Idle` (256 item, id 620000 ke atas). Data dibuat `tools/emit_motion_data.py`.
- Tanpa pilihan, avatar menggilir beberapa gaya diam gratis. Dengan Motion terpasang, gerakan itu diputar terus di Profil dan panggung lobby.

## 10. Gambar kartu
- Dipotret dari model asli lewat `Nexus.EditorTools.NxAvatarShots`, disimpan di `NexusCache/ls-items/cos_<id>.png` (tidak di-commit). Dimuat langsung dari PNG karena impor Unity memaksa ukuran pangkat dua sehingga gambar gepeng.
- Model dua lapis (batu x cahaya, seperti Angkorwat) digabung dulu dengan `tools/bake_two_layer.py`.

## 11. Pembelian
- Barang yang dimiliki permanen tidak bisa dibeli lagi; server menolak dengan `AlreadyOwned`. Sewa yang masih berjalan bisa diperpanjang (sisa waktu ditambah) atau dijadikan permanen. Barang yang dimiliki tetap tampil di Shop (§15).

## 12. Audit aset: aura, benda genggam, potongan peta, efek gerakan (2026-12-23)
- **Potongan peta.** Angkorwat dan 8 item Pajangan lain adalah geometri arena (`staticmodel/…` di berkas `.ini` peta, mis. `sp2_boss_mode9_map1.ini`). Total 20 item diberi `usageType: "map_geometry"`, `listed: false`: tidak dijual, tetapi tetap ada di katalog dan tetap milik pemain yang sudah punya. Berkas asli tidak dihapus.
- **Benda genggam.** Model aslinya dibuat di ruang tulang tangan. Tangan, posisi, dan rotasi tiap model diambil dari berkas efek (`NxHandGrip.cs`); tanpa data = telapak kanan. 20 benda baru: id 630001–630020. Banyak gerakan menyembunyikan benda tangan (event `hide_weapon`), jadi coba benda di Shop memakai pose santai.
- **Aura.** 43 aura, semuanya menempel ke tulang; tidak ada yang berupa lingkaran sihir di lantai. Yang memakai tulang milik efek (`bip01_00`, `bip01_01`) sekarang memakai rangka efek itu sendiri.
- **Efek gerakan.** `NxFx` membaca blok `info` (rangka dan animasi efek) serta gambar bergerak material (geser, putar, skala). `NxAvatarPreview` menjalankan event klip: efek, suara, ganti wajah, sembunyikan benda/rambut/topi. **Belum ada:** jejak ayunan (`trail_s/e`) dan guncangan kamera (`auto_shake`).

## 13. Lobby utama
- Latar `Textures/LobbyBg_Rooftop.png`, dibuat ulang dengan `tools/generate_lobby_bg.py`. Bila tidak ada, latar lama tampil.
- Panggung 3D selayar penuh. `LayoutStage()` menghitung letak kaki di lingkaran latar untuk semua rasio layar; kamera mundur halus saat gerakan melompat.
- HUD hanya di tepi (`LobbyStage.uss`, kelas `lob-*`; logika di `NexusLobbyController.LobbyHud.cs`). Pengumuman, teman, dan obrolan dibuka lewat tombol. Tombol emote menampilkan gerakan milik pemain.

## 14. Match Room BATTLE (panggung 3D, 6 podium)
- Satu kotak 16:9 berisi tiga lapis: latar `Textures/BattleRoomBg_Stage.png` (hanya ruangan dan lantai), RenderTexture tembus pandang dari `NxBattleRoomStage.cs`, lalu papan nama. Ukurannya dihitung `LayoutBattle()` di `NexusLobbyController.BattleRoom.cs`; gaya di `BattleRoom.uss` (`br-*`).
- Kamera (FOV 38, menunduk 5 derajat) dicocokkan ke lingkaran lantai gambar. **Ganti gambar latar = kalibrasi ulang** konstanta di atas `NxBattleRoomStage.cs`. Origin (0,-4000,0), layer 29; tes lain jangan memakai pasangan itu.
- Slot genap = Tim Biru (kiri), ganjil = Tim Merah (kanan); kursi 0 depan, 1 samping, 2 belakang.
- Pemain sendiri = avatar lengkap dengan kosmetik; anggota lain = hero dari `heroId` dengan pose `idle`. TITAN-01 dan PULSE-X belum punya model 3D, jadi memakai badan standar.
- Kamera dan animasi mati saat room ditutup, dikecilkan, atau tertutup halaman penuh (Shop, Inventory, Hero).
- Room Street memakai panggung yang sama dengan 2/4/6 podium. Banner Faction War/Nexus Cup dan layar RANKED tidak berubah.
- Kapasitas room BATTLE = 6 (`CapFor`). **Jumlah pemain di pertandingan belum ikut**: `NexusGame.cs` masih 10 peserta dan maksimal 2 manusia.

## 15. Latar, ukuran karakter lobby, dan barang dimiliki di Shop (2026-12-23)
- **Karakter lobby** sekitar 70% dari ukuran sebelumnya (`StageHeadY = 0.245`). Gerakan yang mengangkat badan memakai ruang kosong di atas kepala dulu; kamera baru mundur kalau kepala hampir menyentuh tepi atas.
- **Latar** berdiri di lantai, tepi depannya 1,6 m di belakang karakter. `farClipPlane` selalu melewati tepi terjauh Pajangan dan Latar + 10. Latar milik layar yang tertutup dimatikan, dan mesh/materialnya dibuang saat diganti.
- **Lantai tak terlihat** (`Nexus/DepthFloor`) memotong efek gerakan yang menjulur ke bawah lantai, di lobby dan panggung BATTLE.
- **Shop** menampilkan barang yang dimiliki di semua tab dengan tanda `DIMILIKI`, `DIPAKAI`, atau `DISEWA`. Centang `Sembunyikan yang dimiliki` mati secara bawaan.

| Item `Latar` | Model | Hasil audit |
|---|---|---|
| 224000 Caribeanbay03 Top | `caribeanbay03_top` | Layak. Dulu hanya lapisan cahaya yang tampil; warna pasir dan palem digabung lewat `tools/bake_two_layer.py` |
| 407000 Caribbeanbay BG 01 | `caribbeanbay_bg_01` | Layak. Papan gambar tembus pandang yang dulu digambar padat |
| 176000 Construct BG Mask | `construct_bg_mask` | Bukan kosmetik: potongan lantai dan pagar arena. Tidak dijual dan tidak digambar; berkas dan kepemilikan lama tetap |

## 16. Hero 3D di arena battle, tahap 1 (2026-12-23)
- `NxArenaFighter` menggambar satu petarung dari keadaan simulasi; simulasi Quantum tidak diubah. `NexusView` merakit paling banyak satu model per frame. Kalau model tidak tersedia, kapsul lama tetap dipakai.
- Data tampilan: `Resources/NexusHeroes/hero_view.json`, dibuat `tools/build_battle_view.py` dari katalog dan `data/heroes`. Jalankan ulang sesudah `build_catalog.py`.
- Serangan J dan skill K memakai klip asli hero (203 dan 215 dari 221); sisanya memakai klip serang umum. Efek dan suara menyala dari event di klip itu.
- Gear yang rontok hilang dari badan. Korban KO jatuh di tempat 0,62 detik sebelum muncul lagi di titik lahir.
- Cincin lantai: biru dan oranye = tim, cyan = pemain sendiri, ungu berkedip = Critical, kuning = pusing, hijau = guard.
- TITAN-01 dan PULSE-X belum punya model sendiri; sementara memakai model Powerd dan Cyborg (`standIn: true`).
- Aset masih dibaca dari folder riset di komputer ini, jadi build di komputer lain akan kembali ke kapsul.
- Belum: deck dari Hero Deck (tahap 3), room 3v3 dengan 6 pemain (tahap 4).

## 17. Battle tahap 2: skill SD/ASD/AD/AS, HP per hero, gear jatuh, HUD (2026-12-23)
**Data.** `tools/build_skills.py` membaca `rs/config/mercenary/NNN/` + klip `.ani` lalu menulis `data/skills/battle_moves.json` dan 873 ikon asli ke `NexusCache/ls-skill-icons/`. Urutan sesudah mengubah angka: `build_skills.py` -> `build_catalog.py` -> `build_battle_view.py`, lalu menu Unity *Nexus/Bake Combat Moves*. `tools/export_battle_faces.py` mengekspor ekspresi wajah.
- 219 hero, 875 skill. Senjata = SD, armor = ASD, helm = AD, trinket = AS. 30 di antaranya pasif.
- Tidak ada di sumber: SD milik Human Man (memakai skill lama). Dua skill tanpa klip: AD Capoeira dan SD Paparazzi.
- **Efek 228 skill ditebak dari deskripsi resminya**, karena datanya tidak menyebut angkanya. Skill unik (panggil makhluk, berubah wujud, cengkeram) disederhanakan menjadi pukulan, proyektil, area, atau status.
- Katalog dan `GET /api/catalog` membawa `skills[]` per hero (nama, deskripsi, ikon, klip, efek, gauge, cooldown).

**Simulasi.**
- HP, cooldown, dan gear disimpan per hero di deck. H yang ditekan saat skill berjalan diantre sampai skill selesai.
- Combo J1 sampai J3, serangan dash, serangan lompat, hitung mundur 3-2-1, taunt (batal bila bergerak, menyerang, atau kena pukul), assist.
- Cooldown 3 sampai 15 detik; lebih cepat pulih saat memukul dan saat kena pukul.
- Gear jatuh ke lantai saat kritis, guard jebol, HP rendah, atau kena skill tertentu. Skill gear itu terkunci sampai diambil pemiliknya.
- TITAN-01 dan PULSE-X tetap memakai move lama, dengan angka yang sama.

**Tampilan.** Urutan klip mengikuti tick simulasi; efek dan suara pukulan asli; bola proyektil asli; ekspresi wajah; gear 3D di lantai. Klip, efek, suara, dan mesh dimuat bertahap sejak layar pilih hero (`NxWarm`).

**HUD.** `NexusBattleHud` + `BattleHud.uss` membaca `NxBattle` (diisi `NexusView`), tidak pernah menulis ke simulasi.

**Tombol** (F2 mengganti susunan, tersimpan):

| | Susunan 1 (bawaan) | Susunan 2 |
|---|---|---|
| Gerak | Panah | WASD atau panah |
| Serang, lompat, guard | D, A, S | J, Spasi, L |
| SD, ASD, AD, AS | tekan bersamaan | K, U, I, O |

Shift dash, H ganti hero, T taunt, dan angka 1 sampai 4 untuk skill berlaku di keduanya.

**Tes.** `NxBattleTests` (9), termasuk satu skill dari tiap hero dijalankan di simulasi. Belum diuji: dua komputer lewat Photon.

## 18. Gerak vertikal skill, Hero Showcase, Inventory RPG, login harian (2026-12-24)
**Audit Reaper** (hero 25, sumber `023`):

| Skill | Klip asli | Yang dulu hilang |
|---|---|---|
| SD Death Scythe | `reaper_sd_action` (di udara `reaper_sd_jump_action`) | Event `extra_ani_jump 1800` pada 480 ms = badan terangkat; jejak `reaper_trail_01.dds` |
| ASD Bind Soul | `reaper_asd_delay`, `reaper_asd_action` | Klip korban `reaper_asd_floating` |
| AD Stalk | `reaper_ad_delay`, `_start`, `_end` | `back_move_range` = pindah ke belakang musuh |
| AS Evil Ghost | `reaper_as_delay`, `_action` | Serangan jenis 19 = dua roh mengitari badan |

Efek yang dipasangkan: `skill_eff_pupple`, `skill_eff_purple`, `reaper_attack_move`, `reaper_sd`, `reaper_asd`, `reaper_ad`, `reaper_as_action`, `reaper_as_fire`, `shaman_weapon`, `space_exp03`, `attack_eff_purple`.

**Penyebab.** Pemutar `.ani` tidak membuang gerak Y; kenaikan itu memang ada di event klip, bukan di tulang. Tekstur model efek dan jejak senjata belum diekspor, jadi lapisannya dilewati diam-diam. `sp2_skill.ini` kosong; data asli ada di `rs/config/mercenary/NNN/`.

**Perbaikan untuk semua hero.**
- Simulasi: `NxMoveAsset.Lifts`, `GravityRate`, `AirGravityRate`, `Behind`, dan pukulan Kind 3 (mengitari). 64 gerakan mengangkat badan. Skala angkat: 1000 di sumber = 8 unit/detik.
- Tampilan: `NxWeaponTrail`, pembesaran senjata, ekspresi dari klip, getar kamera, benturan kedua, reaksi korban. Partikel `follow none` sekarang tertinggal di dunia.
- Tekstur: `tools/export_avatar_assets.py` mencakup semua efek battle.
- Bola peluru dulu dicari dengan `heroId`, padahal id move memakai nomor sumber, sehingga hero memakai bola milik hero lain. Sekarang memakai `moves[].id`.

**Hero Showcase.** `NxHeroShowcasePage` + `NxHeroStage`, dibuka dari Hero, SHOP -> Hero, dan Inventory. Peragaan menjalankan data move yang sama dengan arena.
- Empat stat dihitung `tools/build_battle_view.py`: 60% peringkat data combat antar hero, 40% sifat dasar role. Hanya informasi, tidak dipakai simulasi.
- Skin: `skins[]` di katalog. Isi lewat `"skins"` di `data/heroes/<hero>.json`; kartunya muncul tanpa mengubah UI. Memakai dan membeli skin belum dibuat.

**Serangan di dalam buff.** Sebagian skill menulis serangannya di buff (`call_attributeN_index`, `witch_fly_attack_type1`, `call_area_weapon_name`, `attack_index`), bukan di skill. `buff_attacks()` di `tools/build_skills.py` membacanya; 36 skill yang dulu tidak melukai sekarang melukai, dan 10 hero terbang sambil menyerang. Terbang dibatasi sekitar 1,4 detik dengan ketinggian otomatis; kendali naik/turun manual belum ada.

**Hadiah item login harian** harus aksesori yang punya model 3D (dijaga tes `Attendance_ItemRewards_AreAccessoriesWithModel`). Hari 7: Angel Wing (368000) menggantikan Jaket Neon Veridia.

**Login harian.** `GET /api/me/quests` membawa `claimedToday` dan `serverDay`. Popup otomatis hanya bila belum diambil; tombol Reward selalu membukanya.

**Gambar buatan sendiri** (`tools/gen_reward_icons.py`): koin, tiket, diamond, dan item 2101 sampai 2103 yang belum punya model 3D.

## 19. Putar hanya yaw, benda skill, kartu bertema role, Unggulan, hasil, dan Riwayat (2026-12-24)
**Tampilan 3D.** Drag hanya mengubah yaw; pitch selalu 0; zoom 0,85 sampai 1,25. Di Inventory kaki dikunci ke pusat bundaran `InventoryBg_Stage` (0,3106 x 0,688 dari gambar). Latar diam di belakang, hanya karakter yang berputar. RenderTexture mengikuti ukuran panel dengan AA 8; tekstur trilinear dan aniso 8; shader memakai key, fill, dan rim.

**Benda skill yang dulu hilang.**

| Hero | Yang dulu hilang | Sekarang |
|---|---|---|
| Captain Hook | SD: 5 bom `captain_throw_bomb` + `sp2_bomb_explosion`. ASD: bom raksasa `pirate_bomb` + `pirate_bigbomb_explosion` | Dilempar melambung, meledak saat kena lantai atau musuh |
| Kisaragi | SD: ledakan `jin_sd_exp`. Pedang tiruan dari gerakan diam tertinggal di udara | Ledakan tampil; tiruan dibuang saat klip berganti |
| Reaper | Jejak sabit dan roh (sudah di §18) | Tidak berubah |
| Iron Knight | Tidak ada benda tambahan di data | Tidak berubah |
| Fire Mage | SD: `fire_circle_blue`, `sp2_skill01_explosion-1`. AD: `fire_teleport_circle` | Tampil |
| Demonlord | AD: `demonlord_ad_circle`. ASD: `demonload_asd_bullet` | Tampil |

Seluruh katalog: 135 benda di tangan, 68 pemanggilan objek, 26 serangan melambung, 131 ledakan, 91 lingkaran lantai. Senjata 204 hero menempel ke tulang tangan; 17 hero memang tanpa senjata.

**Latar role.** `tools/gen_role_backdrops.py` membuat `RoleBg_<role>.png` dan `RoleBg_wide_<role>.png`. Dipasang lewat `NxRoleArt.Apply`; semua gaya di `RoleArt.uss`.

**SHOP -> Unggulan.** `NxHeroSpotlight`, lalu Rekomendasi Hero dan Kosmetik & Motion Pilihan. Pilihan berganti tengah malam WIB dan sama untuk semua pemain. Sorotan mengutamakan hero yang belum dimiliki.

**Hasil dan Riwayat.** Server menyimpan skor per slot. Kartu lama menampilkan slot 0 - slot 1 apa adanya, jadi pemain slot 1 yang menang melihat "MENANG 0 - 1". Semua layar sekarang memakai `NxMatchView` (skor, label, MVP dari sudut pandang pemain). MVP = KO x 100 + damage; tidak ada untuk seri dan WO.

**Batas.** Tidak ada distorsi layar, bloom HDR, atau partikel berbasis depth; gelombang kejut memakai cincin.

## 20. Audit mesh skill, mesin VFX, HUD battle, Squad, dan hover kartu hero (2026-12-24)

### 20.1 Akar masalah
| Gejala | Sebab | Perbaikan |
|---|---|---|
| Mesh skill putih polos (Assault Turtle Ship) | Rig hanya mencari tekstur di cache hero; tekstur benda skill ada di korpus tetapi tidak pernah dicari | `NxAssetLoader.MeshTexture`: cache hero, lalu `.dds` menurut GLB, semua pass material, nama mesh, terakhir lembar senjata hero yang sama |
| Efek battle buram | Ekspor PNG mengecilkan tekstur ke 256 px, tanpa trilinear/aniso | `NxDds` membaca `.dds` langsung: resolusi penuh, mipmap, Trilinear, aniso 8 |
| Efek battle terasa seadanya | Titik cahaya dan cincin buatan sendiri menimpa efek asli; batas 28 efek | Keduanya dihapus dari battle, diganti efek asli (`char_death_eff`, `char_change`, `teleport_end`, `attack_eff_*`); batas 72 |
| Lapisan efek hilang | Blok `light`, `random_sync_index`, `wait_time`, `Trail`, `alpha_test` diabaikan | Semua dibaca. `light` menjadi cahaya lantai dan ikut menerangi karakter |
| 195 pukulan tanpa efek | Skill panggilan: yang menyerang adalah objeknya, bukan hero | Serangan diambil dari `dummy_attackN_type`; sisanya memakai efek kena pukul paling umum milik hero itu |
| Human Man SD kosong | Skill `npc_Death_Assualt` ada di `config/fieldnpc/1023`, folder yang tidak pernah dibaca | `build_skills.py` membaca `fieldnpc/`; item `_dev` hanya dipakai bila slot itu tidak punya item lain |
| `2/1` di HUD | Itu KO/jatuh tanpa label, bukan HP | Baris tim menampilkan `72 / 100` dan `KO 0 · Jatuh 0` |
| `Team Up Rate: 10000%` | API sudah 0..100, UI mengalikan 100 lagi (win rate dan komposisi tim juga) | `NxSquadPct`, satu-satunya penulis persen Squad |
| Bot error | AI membaca pukulan pertama dari skill tanpa pukulan | Dijaga di `NxCombatSystem.DummyAi` |

### 20.2 Hasil audit mesh (`python tools/audit_skill_meshes.py`, rinci di `tools/mesh_audit.json`)
6.077 mesh yang ada di korpus diperiksa.

| Pemeriksaan | Jumlah | Keterangan |
|---|---|---|
| Tekstur ada di sumber tetapi tidak ditemukan rig | 3.729 | 133 panggilan, 631 senjata/benda, sisanya mesh efek; semua sekarang lewat `MeshTexture` |
| GLB belum dikonversi | 10 | Sudah dikonversi (`joker_hammer_01`, `eccentric_as_mine`, `line_dark_01`, dst.) |
| Tekstur tidak ada di sumber | 1 | `symbol-line01` |
| Material tidak menyebut tekstur | 2 | `forcer_ad` memakai lembar senjata Forcer; `neverland01_fence_b` pagar map, bukan skill |
| Tanpa normal | 633 | Normal dihitung saat dimuat |
| Urutan sisi berlawanan dengan normal | 66 | Mesh cermin kiri/kanan; digambar dua sisi, cahaya memakai normal asli |
| Ukuran janggal | 24 | Ombak, aurora, kapal terbang map; memang raksasa |

Tes `NxVfxTests` memeriksa semua mesh skill dan panggilan yang dipakai 221 hero: 0 tanpa tekstur.

### 20.3 Tampilan
- Kamera battle: HDR dan pendar (`NxGlow`, ambang 1,2), hanya bagian terang yang bertumpuk.
- Peluru kapal keluar dari kapal (gambar saja; posisi simulasi tetap).
- Squad: `SquadUi.uss` + `NexusLobbyController.SquadUi.cs`. "Pengumuman" memakai pesan chat terakhir Ketua/Perwira karena server belum punya fitur pengumuman.
- Hover kartu hero: `NxHeroHover`, satu panggung `NxHeroStage` bersama (sama dengan Hero Showcase), tunda 90 ms, mati saat keluar, scroll jauh, klik, atau halaman ditutup.

### 20.4 Batas yang diketahui
- Hadiah milestone Squad (1.500 s/d 15.000) baru angka tampilan: server belum membagikannya dan satuannya belum diputuskan.
- ASD dan AD Devil (107) di sumber hanya ada sebagai item `_dev`; tetap dipakai. TITAN-01 dan PULSE-X belum punya skill dari korpus.
- Arena masih lantai polos.

## 21. Tahap 1 kualitas render, hero mulus, hasil match, Riwayat, Login Harian (2026-12-24)

### 21.1 Hero patah-patah dan macet
- Dulu satu hero dimuat sekaligus di thread utama (190 s/d 660 ms). Sekarang `NxPreload` membaca berkas di thread latar dan `NxArenaFighter.PrepareSteps` merakitnya sedikit demi sedikit; hero lama tetap tampil sampai yang baru siap (`NxHeroStage.ShowSoon`/`Pump`).
- "Macet" karena klip pendek yang bukan gerakan berulang dipaksa berulang. `NxAniFile.Seam` mengukur beda pose akhir-awal: di atas 12 derajat diputar sekali lalu dicampur ke gerakan diam, di atas 5 derajat sambungannya dihaluskan. 96 dari 576 klip diam/masuk/variasi terkena (Captain Hook 129, Berserker 132, Fire Mage 147 derajat).
- Ayunan cepat di tengah klip (tebasan Berserker) memang gerakan aslinya.

### 21.2 Shader `Nexus/AvatarToon` dan bayangan
- Dari material asli: ramp `toongray.dds` x tekstur, garis tepi `AnimateOutLine` dengan `OutLineColor`/`OutLineThickness` per mesh. Tambahan Nexus: bayangan dingin, kilau, cahaya tepi, nyala sendiri. Mesh cermin, berlubang, dan aditif tidak diberi garis tepi.
- `Nexus/PlanarShadow`: siluet hero di lantai yang ikut bergerak, di showcase, hover, lobby, dan arena.
- Tekstur `.dds` penuh dipakai lebih dulu, baru PNG 256 piksel. Normal kosong diisi, normal titik berimpit dirata-rata.
- Pendar (`NxGlow`) di kamera battle dan showcase; di lobby dimatikan karena tidak menggambar apa pun.

### 21.3 Efek bawaan gear
`tools/build_battle_view.py` membaca `item_equip_effect` (cadangan `_hw`) menjadi `eq: [{fx, bit}]`: 105 hero, 200 efek (senjata 60, helm 61, baju 23, trinket 56). Efek lepas saat gear rontok.

### 21.4 Statistik match
- Proyektil menyimpan penembaknya (`NxProjectile.Src`), dan KO dikreditkan ke petarungnya, bot sekalipun. Jumlah KO satu tim = skornya.
- KO di layar = `kills + botKills`. Mode tim menampilkan baris `KO tim` terpisah dari KO sendiri.
- Bot online tidak punya catatan di server; layar menuliskannya, bukan menampilkan nol.

### 21.5 Layar
Gaya di `MatchView.uss`: layar hasil, Riwayat, sidebar Profil, dan Login Harian (tampilan saja, aturan klaim tidak berubah).

### 21.6 Untuk Tahap 2
Ikon 2D asli ada di `texture/soldier_icon_pack*.dds` (22 lembar), belum diekstrak.
