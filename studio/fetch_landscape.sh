#!/bin/sh
# Every download that sky.py, build_env_sinai.py, build_env_moriah.py and build_masonry.py need.
# Run from anywhere: sh studio/fetch_landscape.sh   (Landsat bands are fetched by build_env_sinai.py itself when its cache is missing)
cd "$(dirname "$0")" || exit 1
mkdir -p work/dem work/textures work/assets work/shots work/sky
for t in N28/N28E033 N28/N28E034 N31/N31E034 N31/N31E035; do f="work/dem/$(basename $t).hgt.gz"; [ -s "$f" ] || curl -sS -f -o "$f" "https://s3.amazonaws.com/elevation-tiles-prod/skadi/$t.hgt.gz"; done
get() { [ -n "$(ls -A "work/textures/$2" 2>/dev/null)" ] || python3 fetch.py "$1" "$2" "$3"; }
for i in kloofendal_48d_partly_cloudy_puresky qwantani_sunset_puresky qwantani_moon_noon_puresky kloppenheim_02_puresky; do get ph-hdri $i 4k; done
for i in gravelly_sand sandy_gravel_02 dry_ground_rocks rock_face_03 marble_cliff_02 marble_cliff_04 marble_cliff_05 gravel_ground_01 rocks_ground_02 rocks_ground_05 withered_grass broken_wall rustic_stone_wall_02 worn_rock_natural_01; do get ph-tex $i 2k; done
for i in namaqualand_boulder_03 namaqualand_boulder_04 namaqualand_boulder_05 namaqualand_boulder_06 namaqualand_boulders_01 namaqualand_rocks_01 namaqualand_stones_01 shrub_02 wild_rooibos_bush searsia_burchellii othonna_cerarioides tree_small_02 island_tree_01 island_tree_02; do get ph-model $i 1k; done
get acg Travertine009 2K
