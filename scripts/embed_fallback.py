#!/usr/bin/env python3
"""Lägger in data.json som reservdata i index.html (används där fetch inte går, t.ex. lokalt eller i Claude)."""
import json, os, re
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
data = json.load(open(os.path.join(root, "data.json"), encoding="utf-8"))
blob = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
p = os.path.join(root, "index.html")
s = open(p, encoding="utf-8").read()
s2 = re.sub(r'(<script type="application/json" id="fallback">).*?(</script>)', lambda m: m.group(1) + blob + m.group(2), s, count=1, flags=re.S)
if s2 != s:
    open(p, "w", encoding="utf-8").write(s2)
    print("Reservdata uppdaterad")
