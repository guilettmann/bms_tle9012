#!/bin/bash
# Ciclos: DRC -> mini roteador (limite menor, log por ligacao, salva a cada 5) ate zerar ou parar de melhorar.
S="C:/Users/WIN10~1/AppData/Local/Temp/claude/6b8e972e120f8438/7e6b9f6a-d497-4d87-bf87-9a8a1141b4b6/scratchpad"
PY="/c/Program Files/KiCad/10.0/bin/python.exe"
CLI="/c/Program Files/KiCad/10.0/bin/kicad-cli.exe"
BAK="/c/Users/Win 10/Downloads/bms_tle9012/bms-amp-227/routing_bak"
cd "/c/Users/Win 10/Downloads/bms_tle9012/bms-amp-227"
prev=9999
export VIA_D=0.5
for i in 16 17 18 19 20; do
  "$CLI" pcb drc --severity-error --refill-zones --save-board -o "$S/drc_loop.rpt" bms-amp-227.kicad_pcb >/dev/null 2>&1
  n=$(grep -c "^\[unconnected_items\]" "$S/drc_loop.rpt")
  c=$(grep -c "^\[clearance\]" "$S/drc_loop.rpt")
  echo "ciclo $i: $n abertas, $c isolamento  $(date +%T)"
  cp bms-amp-227.kicad_pcb "$BAK/loop_$i.kicad_pcb"
  if [ "$n" -eq 0 ] || [ "$n" -ge "$prev" ]; then break; fi
  prev=$n
  "$PY" "$S/fix_holes.py" bms-amp-227.kicad_pcb "$S/drc_loop.rpt" 2>&1 | grep -v "leak\|image handler"
  "$PY" -u "$S/mini_router8.py" bms-amp-227.kicad_pcb "$S/drc_loop.rpt" 2>&1 | grep --line-buffered -v "leak\|image handler" > "$S/router_ciclo_$i.log"
  echo "  roteadas: $(grep -c '^ok' "$S/router_ciclo_$i.log")  $(date +%T)"
done
echo fim
