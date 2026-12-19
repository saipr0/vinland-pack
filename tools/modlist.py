"""Rebuild README.md (mod table) and mods.md (table plus every mod's Modrinth description, for AI chatbots; CurseForge mods get a link instead) from the pack.

Run from the repo root after adding or removing mods: python3 tools/modlist.py
A new mod shows up under "Not sorted yet" until it gets a category and a short line in tools/categories.json.
"""

import glob
import json
import os
import re
import tomllib
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WHERE = {"both": "Server and players", "server": "Server only", "client": "Players only"}

pack = tomllib.load(open(os.path.join(ROOT, "pack.toml"), "rb"))
cats = json.load(open(os.path.join(ROOT, "tools", "categories.json")))

mods = {}
for path in glob.glob(os.path.join(ROOT, "mods", "*.pw.toml")):
    t = tomllib.load(open(path, "rb"))
    slug, update = os.path.basename(path)[: -len(".pw.toml")], t["update"]
    if "modrinth" in update:
        mods[slug] = {"side": t["side"], "id": update["modrinth"]["mod-id"]}
    else:
        cf = f"https://www.curseforge.com/projects/{update['curseforge']['project-id']}"
        mods[slug] = {"side": t["side"], "title": t["name"], "summary": "", "body": f"Hosted on CurseForge: {cf}", "url": cf}

ids = json.dumps([m["id"] for m in mods.values() if "id" in m])
req = urllib.request.Request(
    "https://api.modrinth.com/v2/projects?ids=" + urllib.parse.quote(ids),
    headers={"User-Agent": f"{pack['name']}-pack-modlist"},
)
projects = {p["id"]: p for p in json.load(urllib.request.urlopen(req))}
for m in (m for m in mods.values() if "id" in m):
    p = projects[m["id"]]
    m["title"], m["summary"], m["body"], m["url"] = p["title"], p["description"], p["body"], f"https://modrinth.com/mod/{p['slug']}"

groups = [(c["emoji"], c["name"], [(s, d) for s, d in c["mods"].items() if s in mods]) for c in cats["categories"]]
sorted_slugs = {s for _, _, ms in groups for s, _ in ms} | set(cats["libraries"])
unsorted = [(s, mods[s]["summary"]) for s in sorted(mods) if s not in sorted_slugs]
if unsorted:
    groups.append(("❔", "Not sorted yet", unsorted))
libraries = sorted((s for s in cats["libraries"] if s in mods), key=lambda s: mods[s]["title"].lower())

header = [f"# {pack['name']} modpack {pack['version']}", ""]
table = ["| Mod | What it does | Installed on |", "|---|---|---|"]
for emoji, name, ms in groups:
    table.append(f"| **{emoji} {name}** | | |")
    for s, desc in ms:
        table.append(f"| [{mods[s]['title']}]({mods[s]['url']}) | {desc} | {WHERE[mods[s]['side']]} |")
table += ["", "Libraries, installed automatically for the mods above: " + ", ".join(mods[s]["title"] for s in libraries) + "."]

readme = header + table
open(os.path.join(ROOT, "README.md"), "w").write("\n".join(readme) + "\n")


def clean(body):
    body = re.sub(r"<!--.*?-->", "", body, flags=re.S)
    body = re.sub(r"!\[[^\]]*\]\([^)]*\)|<img[^>]*>", "", body, flags=re.I)
    body = re.sub(r"<br\s*/?>", "\n", body, flags=re.I)
    body = re.sub(r"</?[a-z][a-z0-9]*[^>]*>", "", body, flags=re.I)
    body = re.sub(r"\[\s*\]\([^)]*\)", "", body)
    body = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", body)
    body = re.sub(r"^#{1,6} ", "#### ", body, flags=re.M)
    return re.sub(r"\n\s*\n+", "\n\n", body).strip()


details = header + [
    f"Minecraft {pack['versions']['minecraft']} with NeoForge {pack['versions']['neoforge']}.",
    "",
    "Use this page as context when answering questions about the mods on this server. Answer from what it says, and say so when it doesn't cover a question.",
    "",
] + table + ["", "## Mod details", ""]
for _, name, ms in groups:
    for s, desc in ms:
        m = mods[s]
        body = clean(m["body"])
        if len(body) > 8000:
            body = body[:8000].rsplit("\n", 1)[0] + f"\n\n(trimmed; full page: {m['url']})"
        details += [f"### {m['title']}", f"{name}. {WHERE[m['side']]}. {m['url']}", "", f"*{m['summary'] or desc}*", "", body, ""]
open(os.path.join(ROOT, "mods.md"), "w").write("\n".join(details) + "\n")

print(f"{len(mods)} mods, {len(unsorted)} not sorted yet")
