r"""
sitecheck.code_check - compare code layers for one site and sort every result.

    python -m sitecheck.code_check examples/demo_house

A project folder holds:
    site.zoning    OZFS zoning constraints (FAR, height, setbacks ...)
    site.parcel    OZFS parcel: centroid with lot_area (acres) + one LineString per lot side,
                   each with len_ft and w_ft (IBC 506.3.2: building face across the full street width,
                   or to the closest interior lot line)
    *.bldg         OZFS building to check (the first one found; optional: without it only the limits are listed)
    specfile.csv   every rule layer, its source and whether it is verified
    project.json   code edition, occupancy, sprinkler, construction type, extra findings

Statuses: PASS / FAIL (design vs clear rule), CLEAR (design limit), INTERPRET (question for the
building official), CONFLICT (layers disagree), MISSING (data not yet known).
Zoning format: Open Zoning Feed Specification (github.com/vibe-lab-gsd/ozfs-standard).
Code library (codes/): model codes, state, county and zoning layers saved from earlier projects,
plus answers from building officials. project.json names the layers it uses ("code_layers").
Set SITECHECK_LIBRARY to keep the library in another folder.
Two paths: occupancy "IRC-..." (one- and two-family houses) skips the IBC tables; any other occupancy
uses codes/model/<edition>/ch5.json. ICC table values are not shipped: copy codes/model/_TEMPLATE and
fill it in from your own copy of the code. Without it the zoning checks still run.
"""

import ast
import csv
import json
import datetime
import operator
import os
import re
from dataclasses import dataclass, field

from .program import apply_program
from .summary import summary_md

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIBRARY = os.environ.get("SITECHECK_LIBRARY") or os.path.join(PKG, "codes")
RULES = os.path.join(LIBRARY, "model")
FT_TO_M = 0.3048
SF_TO_M2 = FT_TO_M ** 2
ACRE_SF = 43560
TYPES = ["IA", "IB", "IIA", "IIB", "IIIA", "IIIB", "IV", "VA", "VB"]

PASS, FAIL, CLEAR, INTERPRET, CONFLICT, MISSING = (
    "PASS", "FAIL", "CLEAR", "INTERPRET", "CONFLICT", "MISSING")
ORDER = [CONFLICT, FAIL, INTERPRET, MISSING, CLEAR, PASS]
HEAD = {CONFLICT: "Conflicts between layers (red flag)", FAIL: "Design fails",
        INTERPRET: "Needs interpretation", MISSING: "Missing data",
        CLEAR: "Design limits", PASS: "Design passes"}


# ---------------------------------------------------------------------------
# Records
# ---------------------------------------------------------------------------
@dataclass
class Finding:
    status: str
    layer: str
    section: str
    message: str
    value: object = None
    question: str = ""
    proposed: str = ""
    ask: str = ""                # who answers it, when it is not the usual office for the layer
    verified: object = None     # PASS / FAIL: was the limit checked against the source? None = not recorded
    source: str = ""            # the law it comes from, for the list of laws used


@dataclass
class Report:
    items: list = field(default_factory=list)
    limits: list = field(default_factory=list)      # numeric limits: name, op, limit, actual, source

    def add(self, *a, **k):
        self.items.append(Finding(*a, **k))

    def by(self, s):
        return [f for f in self.items if f.status == s]


def load(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def fmt_len(ft):
    return "unlimited" if ft is None else f"{ft:g} ft ({ft * FT_TO_M:.2f} m)"


def fmt_area(sf):
    return "unlimited" if sf is None else f"{sf:,.0f} sf ({sf * SF_TO_M2:,.0f} m²)"


# ---------------------------------------------------------------------------
# Library: code layers saved from earlier projects
# ---------------------------------------------------------------------------
def edition_path(ref):
    """'model/IBC_2018' (library id) or a legacy file name like 'IBC_2018_ch5.json'."""
    if ref.startswith("model/"):
        return os.path.join(LIBRARY, ref, "ch5.json")
    legacy = ref.replace("_ch5.json", "")
    return os.path.join(RULES, legacy, "ch5.json")


def load_layer(layer_id):
    if not re.fullmatch(r"[A-Za-z0-9_\-]+(/[A-Za-z0-9_\-]+)*", layer_id):
        return None   # library ids only: never a path outside the library
    for cand in (os.path.join(LIBRARY, layer_id + ".json"), os.path.join(LIBRARY, layer_id, "layer.json")):
        if os.path.exists(cand):
            return load(cand)
    return None


def stale(meta, today=None):
    today = today or datetime.date.today()
    try:
        last = datetime.date.fromisoformat(meta["last_checked"])
    except ValueError:
        return True         # date not filled in yet
    return (today - last).days > meta.get("recheck_after_days", 365)


def apply_library(proj, zoning, rpt):
    """Add each library layer's findings and zoning feature; return the layer list for the report."""
    used = []
    irc = str(proj["code"].get("occupancy", "")).startswith("IRC")
    ids = ([] if irc else [proj["code"].get("edition")]) + proj.get("code_layers", [])
    for lid in [i for i in ids if i]:
        meta = load_layer(lid)
        if meta is None:
            rpt.add(MISSING, "Library", lid, f"Layer '{lid}' is not in the library: "
                    + ("copy codes/model/_TEMPLATE and fill it in from your own copy of the code." if lid.startswith("model/")
                       else "find the source and add it."))
            continue
        used.append(meta)
        tag = meta.get("layer", "library")
        if stale(meta):
            rpt.add(MISSING, "Library", lid, f"Last checked {meta['last_checked']}: check that this is still the current edition and amendments.")
        if not meta.get("verified", False):
            rpt.add(INTERPRET, "Library", lid, f"{meta['title']}: values not yet checked against the source text.",
                    question="", proposed="Check the values against the source before relying on them.")
        occ = proj["code"].get("occupancy")
        for f in meta.get("findings", []):
            if occ and f.get("applies_when", {}).get("occupancy") and occ not in f["applies_when"]["occupancy"]:
                continue
            rpt.add(f["status"], tag, f["section"], f["message"],
                    question=f.get("question", ""), proposed=f.get("proposed", ""), ask=f.get("ask", ""), source=meta["title"])
        if meta.get("ozfs_feature"):
            abbr = meta["ozfs_feature"]["properties"].get("dist_abbr")
            meta["ozfs_feature"]["properties"]["law"] = meta["title"]
            meta["ozfs_feature"]["properties"]["verified"] = bool(meta.get("verified", False))
            if not any(x["properties"].get("dist_abbr") == abbr for x in zoning["features"]):
                zoning["features"].insert(0, meta["ozfs_feature"])
    return used


def apply_interpretations(proj, rpt):
    name = proj.get("interpretations")
    path = os.path.join(LIBRARY, "interpretations", f"{name}.json") if name else None
    if not path or not os.path.exists(path):
        return 0
    n = 0
    for a in load(path).get("answers", []):
        for f in rpt.items:
            if f.status == INTERPRET and f.section == a["section"]:
                f.status, f.question, f.proposed = CLEAR, "", ""
                f.message += f"  ->  Official answer {a['date']} ({a.get('from', '')}): {a['answer']}"
                n += 1
    return n


def library_md(used):
    out = ["", "## Code library layers used", "", "| Layer | Title | Last checked | Verified |", "|---|---|---|---|"]
    for m in used:
        flag = " (recheck)" if stale(m) else ""
        out.append(f"| {m['id']} | {m['title']} | {m['last_checked']}{flag} | {'yes' if m.get('verified') else 'no'} |")
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------------------
# 1. OZFS: variables from .bldg + .parcel, and constraint evaluation
# ---------------------------------------------------------------------------
def ozfs_variables(bldg, parcel_feature):
    """Known variables for the rules. bldg may be None (no design yet).
    Optional bldg_info fields: footprint (sf, all buildings), setbacks {front, side_int, side_ext, rear} (ft)."""
    p = parcel_feature["properties"]
    acres = p.get("lot_area")
    lot_sf = p.get("lot_area_sf") or (acres * ACRE_SF if acres is not None else None)
    v = {"lot_area": acres, "lot_area_sf": lot_sf, "lot_width": p.get("lot_width"), "lot_depth": p.get("lot_depth")}
    if bldg is None:
        return v
    bi = bldg["bldg_info"]
    fl_area = sum(l["gross_fl_area"] for l in bldg["level_info"])
    v.update({
        "_has_design": True,
        "height_top": bi.get("height_top"),
        "height_eave": bi.get("height_eave"),
        "stories": len(bldg["level_info"]) or None,
        "total_units": sum(u["qty"] for u in bldg["unit_info"]),
        "fl_area": fl_area,
        "max_story_area": max((l["gross_fl_area"] for l in bldg["level_info"]), default=None),
        "far": fl_area / lot_sf if lot_sf and fl_area else None,
        "lot_coverage": bi["footprint"] / lot_sf if bi.get("footprint") and lot_sf else None,
    })
    for k, d in (bi.get("setbacks") or {}).items():
        v["setback_" + k] = d
    return v


_BIN = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}
_CMP = {ast.Lt: operator.lt, ast.LtE: operator.le, ast.Gt: operator.gt, ast.GtE: operator.ge,
        ast.Eq: operator.eq, ast.NotEq: operator.ne}
_FUNC = {"min": min, "max": max}


def _eval(expr, var):
    """Evaluate an OZFS expression/condition on known variables.
    Rule files come from other people, so this never uses eval(): it walks the syntax tree and accepts
    only numbers, True/False, text in quotes, known variables, + - * /, comparisons, and/or/not,
    min() and max(). NameError = variable unknown; ValueError = anything not on that list."""
    expr = str(expr).strip()
    if len(expr) > 500:
        raise ValueError("expression too long")
    try:
        tree = ast.parse(expr, mode="eval")
    except (SyntaxError, RecursionError, MemoryError):
        raise ValueError("not a valid expression")

    def go(n):
        if isinstance(n, ast.Expression):
            return go(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (bool, int, float, str)):
            return n.value
        if isinstance(n, ast.Name):
            if var.get(n.id) is None:
                raise NameError(n.id)
            return var[n.id]
        if isinstance(n, ast.BinOp) and type(n.op) in _BIN:
            x, y = go(n.left), go(n.right)
            if isinstance(x, str) or isinstance(y, str):
                raise ValueError("arithmetic on text")
            return _BIN[type(n.op)](x, y)
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd, ast.Not)):
            x = go(n.operand)
            return (not x) if isinstance(n.op, ast.Not) else (-x if isinstance(n.op, ast.USub) else +x)
        if isinstance(n, ast.BoolOp):
            vals = (go(v) for v in n.values)
            return all(vals) if isinstance(n.op, ast.And) else any(vals)
        if isinstance(n, ast.Compare) and all(type(o) in _CMP for o in n.ops):
            left = go(n.left)
            for o, c in zip(n.ops, n.comparators):
                right = go(c)
                if not _CMP[type(o)](left, right):
                    return False
                left = right
            return True
        if (isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in _FUNC
                and n.args and not n.keywords):
            return _FUNC[n.func.id](*[go(x) for x in n.args])
        raise ValueError(f"'{type(n).__name__}' is not allowed in a rule")

    try:
        return go(tree)
    except (TypeError, ZeroDivisionError, OverflowError) as e:
        raise ValueError(str(e))


def ozfs_limit(entries, var):
    """Resolve a min_val/max_val list -> (value, maybe_flag, note)."""
    vals = []
    for e in entries:
        cond = e.get("condition", "True")
        try:
            if not _eval(cond, var):
                continue
            vals.append(_eval(e["expression"], var))
        except NameError as x:
            return None, True, f"needs unknown data ({x})"
        except ValueError as x:
            return None, True, f"rule cannot be read ({x})"
        if "min_max" not in e:
            break  # first matching condition wins
    if not vals:
        return None, True, "no condition matched"
    mm = entries[0].get("min_max")
    if len(vals) > 1 and mm is None:
        return None, True, "several values, no min_max given"
    return (min(vals) if mm == "min" else max(vals) if mm == "max" else vals[0]), False, ""


def check_zoning(zoning, var, rpt):
    var = dict(var)
    for d in zoning.get("definitions", {}).get("height", []):
        try:
            if _eval(d.get("condition", "True"), var):
                var["height"] = _eval(d["expression"], var)
                break
        except (NameError, ValueError):
            continue
    note = {}
    if var.get("height") is None and var.get("height_top") is not None:
        var["height"] = var["height_top"]
        note["height"] = " (to the top of the building: no height definition in site.zoning)"
    for feat in zoning["features"]:
        dist = feat["properties"]["dist_abbr"]
        law = feat["properties"].get("law") or f"Zoning: {feat['properties'].get('dist_name') or dist}"
        for name, c in feat["properties"]["constraints"].items():
            sec = f"{dist}.{name}"
            for side, op in (("max_val", "<="), ("min_val", ">=")):
                if side not in c:
                    continue
                lim, maybe, why = ozfs_limit(c[side], var)
                actual = var.get(name)
                if maybe:
                    rpt.add(INTERPRET, "Zoning", sec, f"{side} unresolved: {why}.",
                            question=f"Clarify {name} for district {dist}.", proposed="—", source=law)
                    continue
                rpt.add(CLEAR, "Zoning", sec, f"{name} {op} {lim:g}  ({c.get('notes', '')})", lim, source=law)
                rpt.limits.append({"name": name, "op": op, "limit": lim, "actual": actual, "source": f"{dist}, {c['notes']}" if c.get("notes") else dist})
                if actual is None:
                    if var.get("_has_design"):
                        rpt.add(MISSING, "Zoning", sec, f"Design value for {name} not known yet.", source=law)
                    continue
                ok = actual <= lim if op == "<=" else actual >= lim
                rpt.add(PASS if ok else FAIL, "Zoning", sec,
                        f"design {name} = {actual:.2f} vs limit {lim:g}{note.get(name, '')}",
                        verified=feat["properties"].get("verified"), source=law)
    return var


# ---------------------------------------------------------------------------
# 2. IBC Chapter 5 (tables from codes/model/<edition>/ch5.json)
# ---------------------------------------------------------------------------
def frontage(segments, code, rpt):
    """segments: [(name, length_ft, W_ft)], W=None if unknown."""
    if any(w is None for _, _, w in segments):
        rpt.add(MISSING, "IBC", "506.3", "Frontage W distances unknown — need site plan.")
        return 0.0
    P = sum(L for _, L, _ in segments)
    q = [(n, L, w) for n, L, w in segments if w >= 20]
    F = sum(L for _, L, _ in q)
    fp = F / P
    for n, L, w in segments:
        if any(abs(w - t) <= 0.25 for t in (20, 25, 30)):
            rpt.add(INTERPRET, "IBC", "506.3.2", f"{n}: W = {fmt_len(w)} is within 3 in. of a threshold.",
                    question=f"Confirm measured W for {n}.", proposed="Use surveyed value.")
    if fp < 0.25:
        rpt.add(CLEAR, "IBC", "506.3.1", f"F/P = {fp:.2f} < 0.25 → If = 0", 0.0)
        return 0.0
    if code["frontage_method"] == "table_506_3_3":
        wmin = min(w for _, _, w in q)
        band = "20-25" if wmin < 25 else "25-30" if wmin < 30 else "30+"
        If = next(row[band] for (lo, hi), row in code["table_506_3_3"] if lo <= fp < hi)
        how = f"Table 506.3.3, F/P={fp:.3f}, smallest W={wmin:g} ft"
    else:
        wa = sum(L * min(w, 30) for _, L, w in q) / F
        If = (fp - 0.25) * wa / 30
        how = f"Eq. 5-4/5-5, F/P={fp:.3f}, weighted W={wa:.2f} ft (each w capped at 30 ft)"
        if any(w > 30 for _, _, w in q):
            rpt.add(CLEAR, "IBC", "506.3.2 W cap",
                    "W over 30 ft is taken as 30 ft; each measured w is capped before the weighted average "
                    "(506.3.2 caps W before it introduces Eq. 5-4; the lower, conservative reading).")
    rpt.add(CLEAR, "IBC", "506.3", f"If = {If:.3f}  [{how}]", If)
    return If


# Sa cap in Eq. 5-2 (IBC 2018 506.2.3): three stories; four only with NFPA 13R (903.3.1.2), not NFPA 13.
MAX_SA = {"S13R": 4}


def ibc_options(code, occ, sprk, stories, If):
    rows = []
    for t in TYPES:
        h = code["height_ft"][occ][sprk][t]
        s = code["stories"][occ][sprk][t]
        ns = code["area_sf"][occ]["NS"][t]
        at = code["area_sf"][occ]["SM" if sprk == "S" else sprk][t]
        aa = None if at is None else (at + ns * If) * min(stories, MAX_SA.get(sprk, 3))
        rows.append((t, h, s, aa))
    return rows


# how the IBC items are named in the limits table. IBC height is measured from grade plane, so it stays apart from zoning height.
IBC_NAMES = {"height": "IBC height (ft)", "stories": "IBC stories", "building area": "IBC total floor area (sf)",
             "largest story area": "IBC floor area of one story (sf)"}


def check_ibc(code, var, ctype, occ, sprk, If, rpt):
    h = code["height_ft"][occ][sprk][ctype]
    s = code["stories"][occ][sprk][ctype]
    aa = dict((t, a) for t, _, _, a in ibc_options(code, occ, sprk, var["stories"], If))[ctype]
    one = dict((t, a) for t, _, _, a in ibc_options(code, occ, sprk, 1, If))[ctype]   # Sa = 1: limit for each story
    tag = f"{code['edition']} {occ} {ctype} {sprk}"
    def checked(table):
        v = code.get("verification", {}).get(table)
        return bool(v["verified"] if isinstance(v, dict) and "verified" in v else code.get("verified", False))

    for name, actual, lim, sec, tbl in (("height", var["height_top"], h, "504.3", "height_ft"),
                                   ("stories", var["stories"], s, "504.4", "stories"),
                                   ("building area", var["fl_area"], aa, "506.2", "area_sf"),
                                   ("largest story area", var["max_story_area"], one, "506.2 per story", "area_sf")):
        if lim is None:
            rpt.add(PASS, "IBC", sec, f"{tag}: {name} unlimited", verified=checked(tbl), source=code["edition"])
        else:
            rpt.add(PASS if actual <= lim else FAIL, "IBC", sec,
                    f"{tag}: design {name} {actual:,.0f} vs allowed {lim:,.0f}", verified=checked(tbl), source=code["edition"])
            rpt.limits.append({"name": IBC_NAMES[name], "op": "<=", "limit": lim, "actual": actual, "source": f"{code['edition']} {sec}, Type {ctype}"})


# ---------------------------------------------------------------------------
# 3. Layer comparison + governing rule
# ---------------------------------------------------------------------------
def compare_layers(spec, rpt):
    ed = [r for r in spec if r["layer"] == "model_code"]
    if len({r["source_document"] for r in ed}) > 1:
        rpt.add(CONFLICT, "Spec", "code edition",
                "; ".join(f"{r['source_document']}: {r['notes']}" for r in ed),
                question="Which model-code edition governs a permit filed now: "
                         + " or ".join(r["source_document"] for r in ed) + "?",
                proposed=f"Design to {ed[0]['source_document']} and report differences.")
    for r in spec:
        if r["verified"].upper() != "TRUE":
            rpt.add(MISSING, "Spec", r["source_document"], f"Layer not verified: {r['notes']}")


def governing(var_limits, rpt):
    for name, items in var_limits.items():
        known = [(v, src) for v, src in items if v is not None]
        if known:
            v, src = min(known)
            rpt.add(CLEAR, "Governing", name, f"{name} governed by {src}: {v:,.0f}", v)


# ---------------------------------------------------------------------------
# 4. Markdown report
# ---------------------------------------------------------------------------
OPT_LABEL = ""
OFFICIAL = "Questions for the building official"
PLANNING = "Questions for the planning / zoning office"
SELF = "Check yourself (source text, map or survey)"


def who_answers(f):
    """Who can answer an open item: the building official, the planning / zoning office, or you."""
    if f.ask:
        return "Questions for " + f.ask
    if f.layer == "Library" or "506.3.2" in f.section:
        return SELF
    return PLANNING if f.layer.lower() in ("zoning", "flood") else OFFICIAL


def open_questions(rpt):
    """Every INTERPRET and CONFLICT item, by who answers it. An item without a question uses its message."""
    groups = {OFFICIAL: [], PLANNING: [], SELF: []}
    for f in rpt.by(CONFLICT) + rpt.by(INTERPRET):
        groups.setdefault(who_answers(f), []).append(f)
    groups[SELF] = groups.pop(SELF)     # your own checks last
    return groups


def passes_md(rpt):
    if not rpt.by(PASS):
        return []
    cell = lambda s: str(s).replace("|", "/").replace("\n", " ")
    mark = {True: "yes", False: "**no: confirm first**", None: "not recorded"}
    out = ["## Laws that pass", "", "| Law | Result | Limit checked against the source |", "|---|---|---|"]
    out += [f"| {cell(f.layer)} {cell(f.section)} | {cell(f.message)} | {mark[f.verified]} |" for f in rpt.by(PASS)]
    return out + [""]


def questions_md(rpt):
    groups = open_questions(rpt)
    if not any(groups.values()):
        return []
    out, i = ["## Questions to answer for this project", ""], 0
    for who, items in groups.items():
        if not items:
            continue
        out += [f"### {who}", ""]
        for f in items:
            i += 1
            out.append(f"{i}. **{f.section}.** {f.question or f.message}" + (" *(layers conflict)*" if f.status == CONFLICT else ""))
            if f.question:
                out.append(f"   - *Why:* {f.message}")
            if f.proposed and f.proposed != "—":
                out.append(f"   - *We propose:* {f.proposed}")
            out += ["   - *Answer:* ", ""]
    return out


def to_markdown(title, rpt, rows, summary=()):
    n_open = sum(len(v) for v in open_questions(rpt).values())
    out = [f"# {title}", "",
           f"**{len(rpt.by(PASS))} pass · {len(rpt.by(FAIL))} fail · {n_open} questions to answer · "
           f"{len(rpt.by(MISSING))} missing data**", "",
           "Only the laws in the pass and fail lists were compared with the design. "
           "The rules under \"Design limits\" are for information and are not a pass.", "", *summary]
    listed = lambda st: ([f"## {HEAD[st]}", ""] + [f"- **[{f.layer} · {f.section}]** {f.message}" for f in rpt.by(st)] + [""]
                         if rpt.by(st) else [])
    out += listed(FAIL) + passes_md(rpt) + questions_md(rpt) + listed(MISSING) + listed(CLEAR)
    if rows:
        out += [f"## IBC options ({OPT_LABEL})", "",
                "| Type | Height | Stories | Total area |", "|---|---|---|---|"]
        out += [f"| {t} | {fmt_len(h)} | {'UL' if s is None else s} | {fmt_area(a)} |" for t, h, s, a in rows]
        out.append("")
    out += ["---", "_sitecheck · study tool, not legal or professional advice · confirm every value with the source and the building official_"]
    return "\n".join(out)




# ---------------------------------------------------------------------------
# 5. Run on a project folder
# ---------------------------------------------------------------------------
def template_filled(code):
    """True when the user says the ch5 table is filled in (the shipped template is not)."""
    return bool(code) and code.get("filled") is True


def table_problems(code, occ, sprk):
    """Cells this check needs that are empty or not usable. null = not filled in; "UL" = unlimited.
    An empty cell must never read as "unlimited", so the IBC check does not run until they are filled."""
    need = [("height_ft", sprk), ("stories", sprk), ("area_sf", "NS"), ("area_sf", "SM" if sprk == "S" else sprk)]
    bad = []
    number = lambda v, low: isinstance(v, (int, float)) and not isinstance(v, bool) and v >= low
    for table, row in dict.fromkeys(need):
        cells = code.get(table, {}).get(occ, {}).get(row)
        if cells is None:
            bad.append(f"{table} > {occ} > {row} (no such row)")
            continue
        bad += [f"{table} > {occ} > {row} > {t}" for t in TYPES
                if cells.get(t) != "UL" and not number(cells.get(t), 1)]
    method = code.get("frontage_method")
    if method == "table_506_3_3":
        for (lo, hi), row in code.get("table_506_3_3") or [((0, 0), {})]:
            bad += [f"table_506_3_3 > {lo}-{hi} > {k}" for k in ("20-25", "25-30", "30+") if not number(row.get(k), 0)]
    elif method != "formula_weighted_W":
        bad.append("frontage_method")
    return bad


def read_unlimited(code):
    """Turn "UL" into None, which the checks read as unlimited."""
    for table in ("height_ft", "stories", "area_sf"):
        for rows in code[table].values():
            for cells in rows.values():
                for t, v in cells.items():
                    if v == "UL":
                        cells[t] = None
    return code


def ibc_checks(proj, zoning, var, sides, r):
    """IBC Chapter 5 for the occupancy in project.json. Returns the options table (may be empty)."""
    global OPT_LABEL
    c = proj["code"]
    lacking = [k for k in ("occupancy", "edition", "sprinkler", "construction_type") if not c.get(k)]
    if lacking:
        r.add(MISSING, "IBC", "Chapter 5", "IBC check not run: project.json > code has no " + ", no ".join(lacking) + ".", source="IBC")
        return []
    occ, sprk, ctype = c["occupancy"], c["sprinkler"], c["construction_type"]
    OPT_LABEL = f"{occ}, {sprk}"
    path = edition_path(c["edition"])
    code = load(path) if os.path.exists(path) else None
    if not template_filled(code):
        r.add(MISSING, "IBC", "Chapter 5", f"No table values for {c['edition']}. ICC values are not shipped with sitecheck: "
              "copy codes/model/_TEMPLATE, fill it in from your own copy of the code, set \"filled\": true.", source=c["edition"])
        return []
    if occ not in code["height_ft"]:
        r.add(MISSING, "IBC", "Chapter 5", f"Occupancy {occ} is not in the {c['edition']} table yet.", source=c["edition"])
        return []
    bad = table_problems(code, occ, sprk)
    if bad:
        r.add(MISSING, "IBC", "Chapter 5", f"IBC check not run: {len(bad)} table cells for {occ}, {sprk} are empty or not a number "
              "(write \"UL\" for unlimited). First ones: " + "; ".join(bad[:8]), source=c["edition"])
        return []
    code = read_unlimited(code)
    segs = [(s.get("seg", "?"), s["len_ft"], s.get("w_ft")) for s in sides]
    low = [(s.get("seg", "?"), s["len_ft"], s.get("w_ft_low", s.get("w_ft"))) for s in sides]
    rA, rB = Report(), Report()
    If_A, If_B = frontage(segs, code, rA), frontage(low, code, rB)
    for f in rA.items:
        if low != segs and f.status == INTERPRET and f.section == "506.3.2":
            continue  # estimated W: covered by the right-of-way question below
        f.section = "W as entered · " + f.section
        f.source = code["edition"]
        r.items.append(f)
    if low != segs:
        for f in rB.items:
            if f.status == CLEAR:
                f.section = "W low · " + f.section
                f.source = code["edition"]
                r.items.append(f)
        r.add(INTERPRET, "IBC", "506.3.2 W (street width)",
              f"If = {If_A:.3f} with W as entered, {If_B:.3f} with the low values.",
              question="What is the full right-of-way width of each street at this lot? (W = building setback + entire street width, IBC 506.3.2)",
              proposed=f"Use If = {min(If_A, If_B):.3f} until the widths are confirmed.", source=code["edition"])
    If = min(If_A, If_B)
    if not var.get("_has_design"):
        return ibc_options(code, occ, sprk, 1, If)
    lacking = [n for n in ("height_top", "stories") if not var.get(n)]
    if lacking:
        r.add(MISSING, "IBC", "Chapter 5", f"IBC check not run: the design file has no {' and no '.join(lacking)}.", source=code["edition"])
        return ibc_options(code, occ, sprk, 1, If)
    check_ibc(code, var, ctype, occ, sprk, If, r)

    lot_sf = proj.get("lot_area_sf_for_far") or var["lot_area_sf"]
    lims = {"far": [], "height": []}
    for feat in zoning["features"]:
        for k in lims:
            for e in [feat["properties"]["constraints"].get(k, {}).get("max_val")]:
                v = ozfs_limit(e, var)[0] if e else None
                if v is not None:
                    lims[k].append(v)
    far, height = (min(lims[k]) if lims[k] else None for k in ("far", "height"))
    opts = ibc_options(code, occ, sprk, var["stories"], If)
    area = dict((t, a) for t, _, _, a in opts)[ctype]
    governing({"floor area (sf)": [(lot_sf * far if far else None, "zoning FAR"), (area, f"IBC 506.2, Type {ctype}")],
               "height (ft)": [(height, "zoning"), (code["height_ft"][occ][sprk][ctype], "IBC 504.3")]}, r)
    return opts


def run(folder):
    proj = load(os.path.join(folder, "project.json"))
    with open(os.path.join(folder, "specfile.csv"), encoding="utf-8") as fh:
        spec = list(csv.DictReader(fh))
    zoning = load(os.path.join(folder, "site.zoning"))
    pfeats = load(os.path.join(folder, "site.parcel"))["features"]
    parcel = [f for f in pfeats if f["properties"]["side"] == "centroid"][0]
    sides = [f["properties"] for f in pfeats if f["properties"]["side"] != "centroid"]
    designs = sorted(f for f in os.listdir(folder) if f.endswith(".bldg"))
    bldg = load(os.path.join(folder, designs[0])) if designs else None

    r = Report()
    apply_program(proj, bldg, r)        # may fill in the occupancy, so it comes first
    irc = str(proj["code"].get("occupancy", "")).startswith("IRC")
    compare_layers(spec, r)
    used = apply_library(proj, zoning, r)
    var = check_zoning(zoning, ozfs_variables(bldg, parcel), r)
    for e in proj.get("extra_findings", []):
        r.add(e["status"], e["layer"], e["section"], e["message"],
              question=e.get("question", ""), proposed=e.get("proposed", ""), ask=e.get("ask", ""),
              source=e.get("source") or f"Project notes: {e['layer']}")
    opts = [] if irc else ibc_checks(proj, zoning, var, sides, r)

    apply_interpretations(proj, r)
    path = "IRC house" if irc else f"IBC {proj['code'].get('occupancy') or 'occupancy not known'}"
    md = to_markdown(f"{proj['name']} · code check ({path}, {designs[0] if designs else 'no design yet'})", r, opts, summary_md(proj, zoning, var, r, bldg))
    head, sep, foot = md.rpartition("\n---\n")
    md = head + library_md(used) + sep + foot
    out = os.path.join(folder, "report_code_check.md")
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(md)
    return out, r


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        sys.exit("usage: python -m sitecheck.code_check <project folder>")
    out, r = run(sys.argv[1])
    counts = {k: len(r.by(k)) for k in ORDER}
    print(out)
    print(", ".join(f"{k} {v}" for k, v in counts.items()))
