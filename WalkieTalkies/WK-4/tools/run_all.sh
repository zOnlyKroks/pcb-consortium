#!/bin/bash
# full pipeline: placement -> RF hand routing -> fan-out -> Freerouting -> import -> DRC  (discards manual edits!)
cd "$(dirname "$0")"
PY="/c/Program Files/KiCad/10.0/bin/python.exe"
JAVA="/c/Program Files/Eclipse Adoptium/jdk-25.0.4.101-hotspot/bin/java.exe"
JAR="/c/Users/finnr/Documents/KiCad/10.0/3rdparty/plugins/app_freerouting_kicad-plugin/jar/freerouting-2.5.0.jar"
"$PY" -I make_pcb.py --force | tail -1
"$PY" -I route_rf.py 2>&1 | tail -1
"$PY" -I fanout.py | tail -1
cp ../WK4.kicad_pro ../route/WK4.tmp.kicad_pro
"$PY" -I route_prep.py | tail -1
cd ../route && rm -f WK4.ses
timeout 500 "$JAVA" -Djava.awt.headless=true -jar "$JAR" -de WK4.dsn -do WK4.ses -mp 30 -mt 4 --gui.enabled=false --profile.allow_telemetry=false --usage_and_diagnostic_data.disable_analytics=true --router.job_timeout="00:07:00" > fr.log 2>&1
grep -E "Auto-routing stage completed" fr.log | cut -c1-200
cd ../tools && "$PY" -I route_import.py 2>&1 | grep -v swig | tail -2
cd .. && "/c/Program Files/KiCad/10.0/bin/kicad-cli.exe" pcb drc --severity-all --all-track-errors --refill-zones --save-board -o /c/Users/finnr/AppData/Local/Temp/wk4drc.rpt WK4.kicad_pcb > /dev/null 2>&1
grep -E "^\[" /c/Users/finnr/AppData/Local/Temp/wk4drc.rpt | sed 's/\]:.*/]/' | sort | uniq -c
