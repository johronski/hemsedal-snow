#!/usr/bin/env python3
"""Lägger in data.json som reservdata i index.html.

Sidan ritar först med reservdatan (<script type="application/json" id="fallback">) och
byter sedan till data.json när den hämtats. Reservdatan gör att sidan visar något även
när fetch inte fungerar, till exempel när filen öppnas direkt från disk.
Körs av workflowen efter varje uppdatering, och för hand efter ändringar i index.html.
"""
import json
import os
import re

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
with open(os.path.join(root, "data.json"), encoding="utf-8") as f:
    data = json.load(f)
# Kompakt JSON. "</" skrivs som "<\/" så att texten inte kan avsluta script-taggen i förtid.
blob = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")

path = os.path.join(root, "index.html")
with open(path, encoding="utf-8") as f:
    page = f.read()
new = re.sub(r'(<script type="application/json" id="fallback">).*?(</script>)',
             lambda m: m.group(1) + blob + m.group(2), page, count=1, flags=re.S)
if new != page:
    with open(path, "w", encoding="utf-8") as f:
        f.write(new)
    print("Reservdata uppdaterad")
