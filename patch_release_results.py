"""Adds the Trading results link to both dashboard layouts, sets the Command Centre header to 17 agents,
and puts the updated manuals into the buyer zips. Backs up each file first. Safe to run twice."""
import shutil, zipfile, sys
from pathlib import Path
R = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.home() / "trading-system"
SNIP = (R / "release_snip.html").read_text()
def dash(name, text):
    if 'id="trLink"' not in text:
        i = text.rfind("</body>"); text = text[:i] + SNIP + text[i:]
    if name.endswith("command.html"):
        text = text.replace("12 AGENTS · SHARED INTELLIGENCE", "17 AGENTS · SHARED INTELLIGENCE")
    return text
# 1) the owner's own dashboard
for f in [R / "dashboard/index.html", R / "dashboard/templates/command.html"]:
    b = f.with_name(f.name + ".bak-before-results-link")
    if not b.exists(): shutil.copy2(f, b)
    f.write_text(dash(f.name, f.read_text()))
    print("patched", f.relative_to(R))
# 2) buyer zips
MAN = {"AI-Trading-Agents-v1.0.zip": ("docs/AGENT_FLOOR_MANUAL.md", R / "docs/AGENT_FLOOR_MANUAL.md"),
       "AI-Trading-Agents-Agents.zip": ("docs/AI_AGENTS_MANUAL.md", R / "docs/AI_AGENTS_MANUAL.md")}
for zname, (mrel, msrc) in MAN.items():
    z = R / zname; bak = R / (zname + ".bak-before-audit")
    if not bak.exists(): shutil.copy2(z, bak)
    src = zipfile.ZipFile(bak); tmp = R / (zname + ".tmp")
    out = zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED)
    n = 0
    for it in src.infolist():
        data = src.read(it.filename)
        if it.filename.endswith(mrel):
            data = msrc.read_bytes(); n += 1
        elif it.filename.endswith(("dashboard/index.html", "dashboard/templates/command.html")):
            data = dash(it.filename, data.decode()).encode(); n += 1
        out.writestr(it, data)
    out.close(); src.close()
    if n < 3: sys.exit(f"{zname}: expected 3 files to update, found {n}. Nothing replaced.")
    tmp.replace(z)
    print(zname, "updated", n, "files")
