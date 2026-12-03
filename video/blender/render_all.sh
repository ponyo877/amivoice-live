#!/bin/zsh
# すべてのショットを本番の設定で書き出す。途中で止めても、もう一度走らせれば続きから描く（書き出し済みのコマは飛ばす）。
#   zsh video/blender/render_all.sh [ショット名 ...]
cd "$(dirname "$0")/../.."
B=${BLENDER:-$HOME/Applications/Blender-5.3.app/Contents/MacOS/Blender}
typeset -A SPEC
SPEC=(
  s03  "s03_caption.py --mode broken"
  s05b "s03_caption.py --mode fixed"
  s04  "s04_dict.py"
  s06  "s06_numbers.py"
  s09  "s09_studio.py --mode viewer"
  s11  "s09_studio.py --mode report"
  s01  "s01_mic.py"
  s02  "s02_stage.py"
  s07  "s07_laptop.py"
  s08  "s08_phone.py"
  s10  "s10_wide.py"
  s12  "s12_end.py"
)
ORDER=(s03 s05b s04 s06 s09 s11 s01 s02 s07 s08 s10 s12)
[[ $# -gt 0 ]] && ORDER=("$@")
mkdir -p video/.cache/logs
for shot in $ORDER; do
  set -- ${=SPEC[$shot]}
  script=$1; shift
  t0=$(date +%s)
  echo "[$(date +%H:%M:%S)] $shot start"
  $B -b --factory-startup --python video/blender/shots/$script -- --samples 64 "$@" > video/.cache/logs/render_$shot.log 2>&1
  echo "[$(date +%H:%M:%S)] $shot done ($(( $(date +%s) - t0 )) s, exit $?) $(ls video/out/frames/$shot 2>/dev/null | wc -l | tr -d ' ') frames"
done
