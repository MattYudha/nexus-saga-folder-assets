#!/usr/bin/env bash
# Bangun arsip kiriman dari nexus-share-pack.
#
# HANYA BACA. Skrip ini tidak pernah menyentuh nexus-share-pack.
# Korpus mentah 03_raw_rig_anim_tex (86.243 berkas / 3,74 GB) SENGAJA dilewati.
#
# PENTING (Git Bash / MSYS): argumen 7-Zip yang diawali "/" di-CONVERT jadi path
# oleh MSYS sehingga 7z keluar dengan error. MSYS2_ARG_CONV_EXCL='*' mematikannya.
set -eu
export MSYS2_ARG_CONV_EXCL='*'

SZ="/c/Program Files/7-Zip/7z.exe"
SRC='C:\Users\US3R\nexus-share-pack'
OUT='C:\Users\US3R\nexus-share-out'
BASE='nexus-share-pack-2026-12-24'

VOL='1990m'          # volume 1,99 GB (di bawah batas 2 GB FAT/Drive)
LEVEL=5              # .glb/.bin sudah terkompresi; .obj/.gltf/.mtl teks masih untung

cd "$(dirname "$0")"

echo "== membersihkan keluaran lama =="
rm -f /c/Users/US3R/nexus-share-out/${BASE}*.7z*

echo "== membangun volume =="
# -v: multi-volume. -mx5: level sedang. -ms=off: tanpa solid block, supaya satu
#      berkas rusak tidak menjatuhkan seluruh volume.
#
# JANGAN tambahkan -mcu=on. 7-Zip 23.01 mengembalikan "System ERROR: The
# parameter is incorrect." dan TIDAK menghasilkan volume apa pun kalau opsi itu
# dipakai bersama -v (diuji 2026-12-24: -v + -mcu=on gagal, -v sendiri sukses).
# Tanpa -mcu, nama UTF-8 tetap ditulis sebagai UTF-16 di header 7z, jadi aman.
"$SZ" a -t7z -v"$VOL" -mx"$LEVEL" -ms=off -bd -bso0 -bsp0 \
  "$OUT\\${BASE}.7z" \
  "$SRC\\README.md" \
  "$SRC\\_build.sh" \
  "$SRC\\01_parsed_3d" \
  "$SRC\\02_parsed_data" \
  "$SRC\\04_nexus_cache_png" \
  "$SRC\\05_photon_catalog_and_data" \
  "$SRC\\06_scripts_and_tools" \
  "$SRC\\07_unity_loaders" \
  "$SRC\\08_docs"

echo "== selesai =="
ls -la /c/Users/US3R/nexus-share-out/
