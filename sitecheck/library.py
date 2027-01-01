"""
sitecheck.library - see what the code library already holds before searching again.

    python -m sitecheck.library                 # every layer, with last-checked date
    python -m sitecheck.library HI              # layers whose id or jurisdiction contains "HI"

Layout of codes/:
    national/US/<topic>.json                   federal law
    model/<EDITION>/layer.json + ch5.json      model codes (IBC_2018 ...), usable anywhere
    state/<ST>/<topic>.json                    state amendments
    local/<ST>-<County or City>/<topic>.json   county / city ordinances
    zoning/<ST>-<County or City>/<district>.json   district rules (+ ozfs_feature)
    interpretations/<ST>-<County or City>.json answers from the building official
Each layer: id, layer, jurisdiction, title, sources, last_checked, verified,
recheck_after_days, findings [{status, section, message, question, proposed, applies_when}].
"""
import json
import os
import sys

from sitecheck.code_check import LIBRARY, stale


def layers():
    for root, _, files in os.walk(LIBRARY):
        if os.path.relpath(root, LIBRARY).startswith("interpretations"):
            continue
        for f in sorted(files):
            if f.endswith(".json") and f != "ch5.json" and "_TEMPLATE" not in root:
                with open(os.path.join(root, f), encoding="utf-8") as fh:
                    d = json.load(fh)
                if "id" in d:
                    yield d


def main(term=""):
    rows = [d for d in layers() if term.lower() in (d["id"] + " " + d.get("jurisdiction", "")).lower()]
    for d in sorted(rows, key=lambda x: x["id"]):
        flag = "RECHECK" if stale(d) else "ok"
        ver = "verified" if d.get("verified") else "unverified"
        print(f"{d['id']:<28} {d['last_checked']}  {flag:<7} {ver:<10} {d['title']}")
    ip = os.path.join(LIBRARY, "interpretations")
    for f in sorted(os.listdir(ip)) if os.path.isdir(ip) else []:
        with open(os.path.join(ip, f), encoding="utf-8") as fh:
            d = json.load(fh)
        if term.lower() in (f + d.get("jurisdiction", "")).lower():
            print(f"interpretations/{f:<15} {len(d.get('answers', []))} official answers")
    if not rows:
        print(f"Nothing for '{term}' in the library: search the sources and add layers.")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "")
