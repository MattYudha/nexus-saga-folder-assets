#!/usr/bin/env bash
# Staging build untuk nexus-share-pack. HANYA COPY — tidak menyentuh sumber.
#
# PENTING (Git Bash / MSYS): argumen yang diawali "/" seperti /E /NFL /NJH
# di-CONVERT jadi path ("E:/", "C:/Program Files/Git/NFL") sehingga robocopy
# keluar dengan 16. MSYS2_ARG_CONV_EXCL="*" mematikan konversi itu.
set -u
export MSYS2_ARG_CONV_EXCL='*'
R='C:\Users\US3R\rea-work'
P='C:\Users\US3R\photon-backend'
D='C:\Users\US3R\nexus-share-pack'

rc() { # rc <src> <dst> [robocopy args...]
  local s="$1" d="$2"; shift 2
  robocopy "$s" "$d" /E /NFL /NDL /NJH /NJS /NP "$@" >/dev/null 2>&1
  local e=$?
  if [ "$e" -gt 7 ]; then echo "  !! robocopy $e  $s -> $d"; else echo "  ok  $s"; fi
}

echo "== 01_parsed_3d =="
rc "$R\parsed\3d\export" "$D\01_parsed_3d\export"
rc "$R\parsed\3d\obj"    "$D\01_parsed_3d\obj"
# cms_index.json hidup di parsed\3d\ (bukan di obj\) — salinan manual.
cp "$R\parsed\3d\cms_index.json" "$D\01_parsed_3d\obj\cms_index.json" && echo "  ok  cms_index.json"

echo "== 02_parsed_data =="
rc "$R\parsed\combat"  "$D\02_parsed_data\combat"
rc "$R\parsed\ani"     "$D\02_parsed_data\ani"
rc "$R\parsed\catalog" "$D\02_parsed_data\catalog"

echo "== 03_raw_rig_anim_tex =="
rc "$R\extracted" "$D\03_raw_rig_anim_tex"

echo "== 04_nexus_cache_png =="
rc "$P\game\Assets\NexusCache\ls-assets"    "$D\04_nexus_cache_png\ls-assets"    /XF '*.meta'
rc "$P\game\Assets\NexusCache\ls-portraits" "$D\04_nexus_cache_png\ls-portraits" /XF '*.meta'
rc "$P\game\Assets\NexusCache\ls-items"     "$D\04_nexus_cache_png\ls-items"     /XF '*.meta'

echo "== 05_photon_catalog_and_data =="
rc "$P\data" "$D\05_photon_catalog_and_data\data"
cp "$P\backend\src\PhotonBackend.Api\Data\Catalog\catalog.json"        "$D\05_photon_catalog_and_data\catalog.json"        && echo "  ok  catalog.json"
cp "$P\game\Assets\QuantumUser\Data\combat_moves.json"                 "$D\05_photon_catalog_and_data\combat_moves.json"   && echo "  ok  combat_moves.json"

echo "== 06_scripts_and_tools =="
rc "$R\parsers" "$D\06_scripts_and_tools\rea_parsers" /XD '__pycache__'
T="$D\06_scripts_and_tools\nexus_tools"; mkdir -p "$T"
for f in import_lostsaga_to_nexus.py emit_ls_hero_data.py build_catalog.py \
         convert_dds_to_png.py render_hero_portraits.py render_item_portraits.py \
         nxl_render_lib.py test_gltf_parse.py dds_report.json; do
  cp "$P\tools\\$f" "$T\\$f" && echo "  ok  tools\\$f"
done

echo "== 07_unity_loaders =="
C="$D\07_unity_loaders\core_loaders"; mkdir -p "$C"
for f in NxAssetLoader.cs NxGltfMesh.cs NxAvatarPreview.cs; do
  cp "$P\game\Assets\QuantumUser\View\Nexus\\$f" "$C\\$f" && echo "  ok  $f"
done
cp "$P\game\Assets\NexusUI\Shaders\NexusAvatarUnlit.shader" "$C\\NexusAvatarUnlit.shader" && echo "  ok  NexusAvatarUnlit.shader"

Q="$D\07_unity_loaders\quantum_ref"; mkdir -p "$Q"
for f in NxHeroConfig.cs NxHeroes.cs NxMoveAsset.cs NxRoster.cs; do
  cp "$P\game\Assets\QuantumUser\Simulation\Nexus\\$f" "$Q\\$f" && echo "  ok  $f"
done
cp "$P\game\Assets\Editor\NexusMoveBaker.cs" "$Q\\NexusMoveBaker.cs" && echo "  ok  NexusMoveBaker.cs"

U="$D\07_unity_loaders\ui_ref"; mkdir -p "$U"
for f in NexusLobbyController.HeroDeck.cs NexusLobbyController.Shop.cs \
         NexusLobbyController.Inventory.cs NexusLobbyController.QuickPreview.cs \
         NexusLobby.uss; do
  cp "$P\game\Assets\NexusUI\\$f" "$U\\$f" && echo "  ok  $f"
done
cp "$P\game\Assets\QuantumUser\View\Nexus\NexusBackend.Inventory.cs" "$U\\NexusBackend.Inventory.cs" && echo "  ok  NexusBackend.Inventory.cs"
cp "$P\backend\src\PhotonBackend.Api\Services\Catalog.cs"            "$U\\Catalog.cs"               && echo "  ok  Catalog.cs"

echo "== 08_docs =="
O="$D\08_docs"; mkdir -p "$O"
DOC='C:\Users\US3R\NyxCreats\docs'
cp "$DOC\38-skema-aset-nexus-saga.md"        "$O\38-skema-aset-nexus-saga.md"        && echo "  ok  38-skema"
cp "$DOC\research\rea-2026-12-19-lostsaga-systems.md" "$O\rea-2026-12-19-lostsaga-systems.md" && echo "  ok  rea-systems"

echo "== SELESAI =="