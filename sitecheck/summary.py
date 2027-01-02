"""
sitecheck.summary - the first part of the report: what the building is under the codes, which laws
were used, and what limits the design.

The occupancy group is what you typed in project.json, or the one that program.py suggests from the program
requirements. This module explains it and tests it against the design data; it does not read drawings.
Definitions are short descriptions in our own words, with the section to read, never the code text.
"""
import re

from .program import program_md

# group: (plain description, section)
GROUPS = {
    "IRC-1F": ("Detached house with one home", "IRC R101.2, R202"),
    "IRC-2F": ("Detached building with two homes", "IRC R101.2, R202"),
    "IRC-TH": ("Townhouse: attached homes, each with its own way out", "IRC R101.2, R202"),
    "R-1": ("Sleeping rooms for short stays, such as a hotel", "IBC 310"),
    "R-2": ("More than two homes, or shared sleeping rooms, for long stays, such as apartments", "IBC 310"),
    "R-3": ("Small residential building outside R-1, R-2 and R-4, such as one or two homes", "IBC 310"),
    "R-4": ("Small supervised care home", "IBC 310"),
    "A": ("Assembly: people gather", "IBC 303"), "B": ("Business: offices and services", "IBC 304"),
    "E": ("Education", "IBC 305"), "F": ("Factory", "IBC 306"), "H": ("High hazard", "IBC 307"),
    "I": ("Institutional: care or custody", "IBC 308"), "M": ("Mercantile: shops", "IBC 309"),
    "S": ("Storage, parking garages included", "IBC 311"), "U": ("Utility and small accessory buildings", "IBC 312"),
}
SPRINKLER = {"NS": "no sprinklers", "S": "sprinklers to NFPA 13", "S13R": "sprinklers to NFPA 13R", "S13D": "sprinklers to NFPA 13D"}
TYPE = {"I": "fire-resistive, noncombustible", "II": "noncombustible", "III": "noncombustible outside walls, any inside",
        "IV": "heavy or mass timber", "V": "any material the code allows, such as light wood frame"}
NOT_CHECKED = {
    "IRC": ["loads, wind, snow and seismic (R301)", "fire separation from the lot line (R302)", "light, ventilation and heating (R303)",
            "ceiling height (R305)", "emergency escape openings (R310)", "stairs, handrails and ramps (R311)", "guards (R312)",
            "smoke and carbon monoxide alarms (R314, R315)", "foundations (Ch. 4)", "energy (Ch. 11)"],
    "IBC": ["mixed occupancies (508)", "fire ratings by construction type (Ch. 6)", "fire walls, openings and separation (Ch. 7)",
            "fire protection systems (Ch. 9)", "exits (Ch. 10)", "accessibility (Ch. 11)", "structure (Ch. 16 and after)", "energy code"],
}
LOT_ITEMS = {"lot_area", "lot_area_sf", "lot_width", "lot_depth"}
NAMES = {"height": "height (ft)", "lot_coverage": "lot coverage", "far": "floor area ratio (FAR)", "lot_area_sf": "lot area (sf)",
         "lot_area": "lot area (acres)", "lot_width": "lot width (ft)", "lot_depth": "lot depth (ft)", "setback_front": "front setback (ft)",
         "setback_side_int": "side setback (ft)", "setback_side_ext": "street side setback (ft)", "setback_rear": "rear setback (ft)"}
TIGHT = 0.10        # less than 10 % left is called tight


def cell(s):
    return str(s).replace("|", "/").replace("\n", " ")


def group_info(occ):
    return GROUPS.get(occ) or GROUPS.get(str(occ).split("-")[0]) or ("Not in sitecheck's list", "IBC Ch. 3 or IRC R101.2")


def class_checks(occ, var):
    """[(result, text)] : does the design data fit the group that was typed in? result: fits / DOES NOT FIT / not known."""
    units, stories, out = var.get("total_units") or None, var.get("stories") or None, []
    irc = occ.startswith("IRC")
    want = {"IRC-1F": (1, 1), "IRC-2F": (2, 2), "R-2": (3, None), "R-3": (1, 2)}.get(occ)
    if want:
        lo, hi = want
        need = f"{lo}" if lo == hi else f"{lo} to {hi}" if hi else f"{lo} or more"
        if units is None:
            out.append(("not known", f"number of homes: not in the design file ({occ} needs {need})"))
        else:
            ok = units >= lo and (hi is None or units <= hi)
            other = "" if ok else (" Shared sleeping rooms can still be R-2." if occ == "R-2" else
                                   " More than two homes in one building is normally R-2." if units > 2 else "")
            out.append(("fits" if ok else "DOES NOT FIT", f"{units} home(s), {occ} needs {need}.{other}"))
    if irc:
        if stories is None:
            out.append(("not known", "number of stories: not in the design file (the IRC stops at 3 above grade plane)"))
        else:
            out.append(("fits" if stories <= 3 else "DOES NOT FIT",
                        f"{stories} level(s) in the design, the IRC stops at 3 stories above grade plane. A level partly below ground "
                        "may or may not count: check the definition of story above grade plane."))
    elif (var.get("height_top") or 0) > 75:
        out.append(("not known", "over 75 ft to the top: check if it is a high-rise (IBC 202, 403), measured to the highest occupied floor"))
    return out


def use_checks(zoning, var):
    """Is this number of homes on the district's list of allowed home types (OZFS res_types_allowed)?"""
    units, out = var.get("total_units") or None, []
    for f in zoning["features"]:
        p = f["properties"]
        allowed = p.get("res_types_allowed")
        name = f"{p.get('dist_name') or p['dist_abbr']} ({p['dist_abbr']})"
        if not allowed:
            out.append(("not known", f"{name}: the zoning file does not list the allowed home types"))
        elif units is None:
            out.append(("not known", f"{name} allows: {', '.join(allowed)}. Number of homes not in the design file"))
        else:
            ok = any(re.match(str(units) if units <= 3 else r"4\s*(\+|_?plus)", str(a)) for a in allowed)      # 1_unit, 2_fam, 4_plus, 4+_unit
            out.append(("fits" if ok else "ask", f"{name} allows: {', '.join(allowed)}. The design has {units} home(s)"
                        + ("" if ok else ", which is not on that list: ask the zoning office")))
    return out


def classification_md(proj, zoning, var, rpt, bldg=None):
    c = proj["code"]
    occ = str(c.get("occupancy") or "")
    text, sec = group_info(occ)
    out = ["## What this building is under the codes", "", "| Item | Result | Where it is defined |", "|---|---|---|",
           f"| Occupancy | **{cell(occ or 'not entered')}**: {text} | {sec} |"]
    if occ.startswith("IRC"):
        out.append("| Code path | House: International Residential Code, not the IBC tables | IRC R101.2 |")
    else:
        out.append(f"| Code path | International Building Code, {cell(str(c.get('edition') or 'edition not entered').replace('model/', '').replace('_', ' '))} | IBC 101.2 |")
        t = str(c.get("construction_type") or "")
        m = re.match(r"IV|I{1,3}|V", t)
        out.append(f"| Construction type | {cell(t or 'not entered')}{': ' + TYPE[m.group()] if m else ''} | IBC 602 |")
        out.append(f"| Sprinklers | {cell(c.get('sprinkler') or 'not entered')}: {SPRINKLER.get(c.get('sprinkler'), 'not known')} | IBC 903.3.1 |")
    for p in (f["properties"] for f in zoning["features"]):
        out.append(f"| Zoning layer | {cell(p.get('dist_name') or p['dist_abbr'])} | {cell(p['dist_abbr'])} rules in the zoning file |")
    out += ["", ("The group was suggested from the program requirements. A person must confirm it." if proj.get("_from_program") else
                 "The group comes from `project.json`: a person chose it.") + " Test against the design data:", ""]
    out += [f"- **{r}**: {t}" for r, t in class_checks(occ, var) + use_checks(zoning, var)]
    asks = [f for f in rpt.items if f.status in ("INTERPRET", "CONFLICT") and re.search(r"\b(use|occupancy|classification)\b", f.section, re.I)]
    out += [f"- **ask**: {f.question or f.message}" for f in asks]
    return out + [""] + program_md(proj, bldg)


def laws_md(proj, rpt):
    """One row per law: the sections used and what was done with them."""
    rows = {}
    for f in rpt.items:
        if f.layer in ("Library", "Governing", "Spec") or not f.source:
            continue
        rows.setdefault(f.source, []).append(f)
    out = ["## Laws used", "", "| Law | Compared with the design | Limit or rule to follow | Open question or missing |", "|---|---|---|---|"]
    for src, fs in rows.items():
        pick = lambda st: list(dict.fromkeys(cell(f.section) for f in fs if f.status in st))
        done = pick(("PASS", "FAIL"))
        rule = [s for s in pick(("CLEAR",)) if s not in done]
        opened = pick(("INTERPRET", "CONFLICT", "MISSING"))
        out.append(f"| {cell(src)} | " + " | ".join("; ".join(x) or "-" for x in (done, rule, opened)) + " |")
    path = "IRC" if str(proj["code"].get("occupancy", "")).startswith("IRC") else "IBC"
    return out + ["", f"**Not checked by sitecheck, but the {path} normally covers them too:** " + "; ".join(NOT_CHECKED[path]) + ".", ""]


def room(op, lim, actual):
    """Share of the limit that is left: below 0 = broken."""
    return ((lim - actual) if op == "<=" else (actual - lim)) / lim if lim else (0.0 if actual == lim else 1.0 if op == ">=" else -1.0)


def strictest(limits):
    """{(item, op): [limits, strictest first]}"""
    by = {}
    for x in limits:
        by.setdefault((x["name"], x["op"]), []).append(x)
    for (_, op), xs in by.items():
        xs.sort(key=lambda x: x["limit"] if op == "<=" else -x["limit"])
    return by


def num(v):
    return f"{v:,.0f}" if abs(v) >= 1000 else f"{v:.{3 if abs(v) < 1 else 2}f}".rstrip("0").rstrip(".")


def limits_md(rpt):
    if not rpt.limits:
        return []
    rows = []
    for (name, op), xs in strictest(rpt.limits).items():
        x = xs[0]
        a = x["actual"]
        left = None if a is None else room(op, x["limit"], a)
        state = ("design value not known" if a is None else "**LIMIT NOT MET**" if left < 0 else "**tight**" if left < TIGHT else "room left")
        if name in LOT_ITEMS:
            state += ", fixed by the lot"
        also = "; ".join(f"{num(y['limit'])} ({cell(y['source'].split(',')[0])})" for y in xs[1:]) or "-"
        rows.append((2 if left is None else left, f"| {cell(NAMES.get(name, name))} | {'at most' if op == '<=' else 'at least'} {num(x['limit'])} | "
                     f"{'-' if a is None else num(a)} | {'-' if left is None else format(left, '+.0%')} | {state} | {cell(x['source']).rstrip('. ')} | {also} |"))
    rows.sort(key=lambda r: r[0])
    return ["## What limits this design", "", "Tightest first. One row per item, with the strictest rule that was found.", "",
            "| Item | Limit | Design | Room left | Result | Rule that governs | Other rules |", "|---|---|---|---|---|---|---|"] + [r for _, r in rows] + [
            "", "Only limits with a number are here. Rules in words are under \"Design limits\", and open questions can add more limits.", ""]


def summary_md(proj, zoning, var, rpt, bldg=None):
    return classification_md(proj, zoning, var, rpt, bldg) + limits_md(rpt) + laws_md(proj, rpt)
