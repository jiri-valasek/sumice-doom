#!/bin/bash
# Pořídí screenshoty dema v GZDoomu (headless přes Xvfb).
# Použití: tools/shots.sh "X Y úhel sklon výška" ...   (souřadnice v jednotkách Doomu)
set -e
VIEWS=("$@")
ROOT=$(cd "$(dirname "$0")/.." && pwd)
IWAD=${IWAD:-/tmp/claude-0/s/354608235175/scratchpad/dl/freedoom-0.13.0/freedoom2.wad}
GZ=${GZ:-/opt/gzdoom/gzdoom}
W=${W:-854}; H=${H:-480}
export HOME=${GZHOME:-/tmp/claude-0/s/354608235175/scratchpad/gzhome}
SHOTDIR=$HOME/.config/gzdoom/screenshots
rm -rf "$SHOTDIR"; mkdir -p "$SHOTDIR"
(cd "$ROOT/tools/debugcam" && rm -f ../../build/debugcam.pk3 && zip -q ../../build/debugcam.pk3 *)
CMDS="god; notarget; ${HUD:-r_drawplayersprites 0; screenblocks 11}; wait 30"
for v in "${VIEWS[@]}"; do
  set -- $v
  PACK=$(( $3 * 1000000 + ($4 + 90) * 1000 + $5 / 4 ))
  CMDS="$CMDS; netevent cam $1 $2 $PACK; wait 8; screenshot; wait 2"
done
CMDS="$CMDS; quit"
timeout ${TMO:-300} xvfb-run -a -s "-screen 0 ${W}x${H}x24" "$GZ" -iwad "$IWAD" -file "$ROOT/build/sumice.pk3" "$ROOT/build/debugcam.pk3" \
  -width $W -height $H +vid_fullscreen 0 $EXTRA -nosound -skill 3 +map MAP01 +"$CMDS" > "$ROOT/build/gzdoom.log" 2>&1 || true
mkdir -p "$ROOT/build/shots"; rm -f "$ROOT/build/shots/"*.png
i=0; for f in $(ls "$SHOTDIR"/*.png 2>/dev/null | sort); do i=$((i+1)); cp "$f" "$ROOT/build/shots/shot$i.png"; done
echo "screenshotů: $i"; grep -iE "error|warning|script" "$ROOT/build/gzdoom.log" | head -20
