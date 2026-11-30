#!/bin/bash
# Ciclos: DRC -> mini roteador -> limpeza -> DRC, ate nao sobrar ligacao aberta ou parar de melhorar.
S="C:/Users/WIN10~1/AppData/Local/Temp/claude/6b8e972e120f8438/7e6b9f6a-d497-4d87-bf87-9a8a1141b4b6/scratchpad"
PY="/c/Program Files/KiCad/10.0/bin/python.exe"
CLI="/c/Program Files/KiCad/10.0/bin/kicad-cli.exe"
cd "/c/Users/Win 10/Downloads/bms_tle9012/bms-amp-227"
prev=9999
for i in 1 2 3 4 5 6 7 8; do
  "$CLI" pcb drc --severity-error --refill-zones --save-board -o "$S/drc_loop.rpt" bms-amp-227.kicad_pcb >/dev/null 2>&1
  n=$(grep -c "^\[unconnected_items\]" "$S/drc_loop.rpt")
  c=$(grep -c "^\[clearance\]" "$S/drc_loop.rpt")
  echo "ciclo $i: $n abertas, $c isolamento  $(date +%T)"
  cp bms-amp-227.kicad_pcb "$S/kicad_bak/loop_$i.kicad_pcb"
  if [ "$n" -eq 0 ] || [ "$n" -ge "$prev" ]; then break; fi
  prev=$n
  "$PY" "$S/fix_holes.py" bms-amp-227.kicad_pcb "$S/drc_loop.rpt" 2>&1 | grep -v "leak\|image handler"
  "$PY" -u "$S/mini_router6.py" bms-amp-227.kicad_pcb "$S/drc_loop.rpt" 2>&1 | grep -v "leak\|image handler" | grep -c "^ok" | sed 's/^/  roteadas: /'
done
echo fim
