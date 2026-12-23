#!/usr/bin/env bash
# Build the 2R JLCPCB package from the saved KiCad 10 integrated project.
set -euo pipefail
VER="R1.1"
PRJ="blackpants"
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/ee/integrated"
export PYTHONDONTWRITEBYTECODE=1
PCB="$PRJ.kicad_pcb"
SCH="$PRJ.kicad_sch"
DEST="$PWD/out/$VER"
ARCHIVE="${PRJ}_$VER.zip"

for tool in kicad-cli python3 zip sha256sum; do
    command -v "$tool" >/dev/null || { echo "Missing $tool" >&2; exit 1; }
done
test -f "$PCB" && test -f "$SCH" || exit 1
mkdir -p out
# Refuse to remove any previous release or local changes during a rebuild.
if [[ -e "$DEST" ]]; then
    if [[ -L "$DEST" || ! -f "$DEST/SHA256SUMS" ]] ||
       ! (cd "$DEST" && sha256sum --quiet -c SHA256SUMS &&
          diff -q SHA256SUMS <(find . -type f ! -path ./SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 sha256sum)); then
        echo "Preserving existing files in $DEST. Check the release folder before rebuilding." >&2
        exit 1
    fi
fi
work=$(mktemp -d "$PWD/out/.${VER}.XXXXXXXX")
release="$work/$VER"
fab="$release/fab"
plot="$fab/gerber"
asm="$work/2r"
cleanup() {
    if [[ -d "$work/previous" && ! -e "$DEST" ]]; then
        mv -- "$work/previous" "$DEST" || return
    fi
    rm -rf -- "$work"
}
trap cleanup EXIT
mkdir -p "$plot" "$fab/asm"
sha256sum "$PCB" *.kicad_sch "$PRJ.kicad_pro" >"$work/inputs"
kicad-cli sch export netlist --format kicadxml -o "$work/parts.xml" "$SCH"
python3 assembly/bill.py "$work/parts.xml"
kicad-cli pcb export gerbers -o "$plot/" \
    --layers F.Cu,In1.Cu,In2.Cu,In3.Cu,In4.Cu,In5.Cu,In6.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,F.Paste,B.Paste,Edge.Cuts "$PCB"
kicad-cli pcb export drill --excellon-separate-th --generate-map --map-format pdf \
    --generate-report --report-path "$plot/drill_report.rpt" -o "$plot/" "$PCB"
kicad-cli pcb export pos --format csv --units mm --side both -o "$work/pos.csv" "$PCB"
kicad-cli pcb export ipc2581 --bom-col-int-id Reference --bom-col-mfg-pn MPN \
    --bom-col-mfg Manufacturer --bom-col-dist-pn LCSC --bom-col-dist LCSC \
    -o "$work/board.xml" "$PCB"
python3 DDR3L/verify_copper.py "$plot" >"$work/memory.csv"
python3 assembly/build.py "$plot" "$work/pos.csv" "$work/board.xml" "$asm" --build 2r
# Use the same population for the stencil, placement table and assembly BOM.
for side in F_Paste.gtp B_Paste.gbp; do
    cp "$asm/$PRJ-2r-$side" "$plot/$PRJ-$side"
done
cp "$asm/jlc-bom.csv" "$fab/bom.csv"
cp "$asm/jlc-cpl.csv" "$fab/pos.csv"
cp "$asm"/{secondary.csv,fiducials.csv} assembly/assembly_notes.csv "$fab/asm/"
(
    cd "$plot"
    files=("$PRJ-F_Cu.gtl" "$PRJ-B_Cu.gbl" "$PRJ-Edge_Cuts.gm1"
           "$PRJ"-{F_Mask.gts,B_Mask.gbs,F_Paste.gtp,B_Paste.gbp}
           "$PRJ"-{F_Silkscreen.gto,B_Silkscreen.gbo,PTH.drl,NPTH.drl})
    for i in {1..6}; do files+=("$PRJ-In${i}_Cu.g$i"); done
    for name in "${files[@]}"; do test -s "$name" || { echo "Missing $name" >&2; exit 1; }; done
    zip -q -T ../gerbers.zip "${files[@]}"
)
kicad-cli sch export pdf -o "$release/$PRJ.pdf" "$SCH"
kicad-cli pcb export step --no-dnp -o "$release/$PRJ.step" "$PCB"
test -s "$release/$PRJ.pdf" && test -s "$release/$PRJ.step"
sha256sum --quiet -c "$work/inputs"
cat >"$release/readme.txt" <<EOF
Blackpants $VER   |   D3-02 integrated board   |   2R engineering quote

Upload fab/gerbers.zip for the PCB and fab/bom.csv with fab/pos.csv for
double-sided assembly. The larger $ARCHIVE bundles the whole fab folder.
Review part matches, rotations, pin 1 and origin offsets in the quote.

U201 is customer supplied. Confirm consignment of Allwinner A523H00X0000
with JLCPCB before ordering. Keep its bottom-side placement.
Fit DS801 (W395HDC001-A) and the other parts listed in fab/asm/secondary.csv
after reflow.
The keyboard, RAM module and cells are separate. Check current stock.

Use this set together. The revised U1 is LQFP-48. U922 now drives both
inputs of U923 separately. C33 and C34 have a positive polarity bar.
U910-U912 use TPS259474LRPWR with a circuit breaker after startup.
Test turn-on, load steps, overload latch and recovery, charger interlock
and bay transfer with current-limited emulators before installing cells.
Keep the cells out during assembly and bring-up.

Fit both 6.2 nH clock inductors L306/L307 and both 7.5 nH CK1 links
L304/L305 on this 2R build. C342 is 18 pF C0G. C344 is 10 nF C0G.
Qualify the DDR3L clock at the receivers, socket currents and VTT
transients before clearing this revision for production.

90 x 153 mm, 8-layer FR-4, 1.60 mm nominal, ENIG, controlled impedance.
Confirm the stack, 0.0762 mm escape rules, 0.35/0.15 mm through vias,
0.40 mm slots and A523 mask registration before manufacture.
Finished copper L1/L8 40.64 um, L2/L3/L6/L7 15.24 um, L4/L5 30.48 um.
Engineering review remains open. Do not order production boards from a quote.
EOF
(
    cd "$release"
    zip -q -r -T "$ARCHIVE" fab
    find . -type f ! -path ./SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 sha256sum > SHA256SUMS
    sha256sum --quiet -c SHA256SUMS
)
if [[ -d "$DEST" ]]; then mv -- "$DEST" "$work/previous"; fi
mv -- "$release" "$DEST"
printf 'Created %s/%s\nJLCPCB uploads in %s/fab/ (gerbers.zip, bom.csv, pos.csv)\n' "$DEST" "$ARCHIVE" "$DEST"
