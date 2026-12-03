#!/usr/bin/env bash
# Regenerates the carrier board and everything a PCB maker needs.
#   hardware/pcb/build.sh            (needs KiCad 7: kicad-cli and its Python module)
# Output in hardware/pcb/fab/:
#   worker_safety_carrier_gerbers.zip   upload this to the PCB maker (Gerbers + drill file)
#   bom.csv, positions.csv              parts list and SMD positions
#   (assembly_bom.csv, written by hand, is the parts list for an assembly service)
#   print_1to1.pdf                      print at 100 % to check the XIAO pin spacing
set -euo pipefail
cd "$(dirname "$0")"
PY=${KICAD_PYTHON:-/usr/bin/python3}
BOARD=worker_safety_carrier.kicad_pcb
OUT=fab
rm -rf "$OUT/gerbers" && mkdir -p "$OUT/gerbers"     # fab/assembly_bom.csv is hand-written: keep it

"$PY" make_board.py
"$PY" drc.py                                   # stops here on any DRC error or unrouted net

kicad-cli pcb export gerbers --subtract-soldermask --no-x2 \
  -l F.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts \
  -o "$OUT/gerbers/" "$BOARD"
kicad-cli pcb export drill --format excellon --drill-origin absolute --excellon-units mm \
  --excellon-zeros-format decimal --excellon-oval-format alternate \
  -o "$OUT/gerbers/" "$BOARD"
( cd "$OUT/gerbers" && rm -f ./*.gbrjob && zip -q -X ../worker_safety_carrier_gerbers.zip ./* )

kicad-cli pcb export pos --format csv --units mm --side front --smd-only --use-drill-file-origin -o "$OUT/positions.csv" "$BOARD"
cp bom.csv "$OUT/bom.csv"
kicad-cli pcb export pdf -l F.Mask,F.SilkS,Edge.Cuts,Dwgs.User --black-and-white \
  -o "$OUT/print_1to1.pdf" "$BOARD"

# Board pictures for README.md (optional: needs Node.js with Playwright)
if node -e "require('playwright')" 2>/dev/null; then
  mkdir -p ~/.config/kicad/7.0/colors && cp fab_green.json ~/.config/kicad/7.0/colors/
  tmp=$(mktemp -d)
  for L in F.Cu F.Mask F.SilkS B.Cu B.Mask B.SilkS; do
    case $L in B.*) mirror=--mirror;; *) mirror=;; esac
    kicad-cli pcb export svg --theme fab_green --exclude-drawing-sheet $mirror -l "$L" -o "$tmp/L_$L.svg" "$BOARD" >/dev/null
  done
  mkdir -p img && node render.js "$tmp" img && rm -r "$tmp"
fi
rm -rf "$OUT/gerbers"                          # the zip holds them

echo
echo "Upload: $(pwd)/$OUT/worker_safety_carrier_gerbers.zip"
unzip -l "$OUT/worker_safety_carrier_gerbers.zip"
