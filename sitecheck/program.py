"""
sitecheck.program - suggest the occupancy group from the project's program requirements.

"program" in project.json, all fields optional. Leave a field out when it is not known: an unknown that
matters becomes a question, never a guess.
    homes             complete homes, each with its own living, sleeping, cooking and bathroom, in ONE building
    sleeping_rooms    rooms let one by one that are NOT part of a home (hotel, dormitory, boarding house)
    residents         people who live or stay there at the same time, guests included
    bedrooms, bathrooms, kitchens
    paying_guests     true / false: does anyone pay to stay?
    guest_rooms       rooms inside a home that are rented out
    stay              "long", or "short" = not more than 30 days
    owner_lives_there true / false
    townhouse         true: homes side by side, each from foundation to roof, open on two sides
    people_in_care    people who get custodial care there, staff not counted
    other_uses        other uses in the building, such as ["M", "B"]
    gathering         largest number of people at one event

Limits read on 2027-01-01 in the 2021 editions: IBC 202, 308.2, 310.2 to 310.5 and IRC R101.2 (numbers and
section numbers only). Other editions and state amendments can differ.
"""
from dataclasses import dataclass, field

COUNTS = ("homes", "sleeping_rooms", "residents", "bedrooms", "bathrooms", "kitchens", "guest_rooms", "people_in_care", "gathering")
FLAGS = ("paying_guests", "owner_lives_there", "townhouse")
OWNER, OFFICE = "the owner", ""


@dataclass
class Suggestion:
    group: str = ""                                   # "" = cannot be told yet
    why: list = field(default_factory=list)
    asks: list = field(default_factory=list)          # (section, question, proposed, who)
    needs: list = field(default_factory=list)         # conditions that come with the group
    bad: list = field(default_factory=list)           # fields that cannot be read


def read(prog):
    """Keep the fields that can be read, and name the others."""
    p, bad = {}, []
    for k, v in prog.items():
        if v is None or k == "notes":
            continue
        ok = ((k in COUNTS and isinstance(v, int) and not isinstance(v, bool) and v >= 0) or (k in FLAGS and isinstance(v, bool))
              or (k == "stay" and v in ("long", "short"))
              or (k == "other_uses" and isinstance(v, list) and all(isinstance(x, str) for x in v)))
        if ok:
            p[k] = v
        else:
            bad.append(k)
    return p, bad


def suggest(prog, stories=None):
    p, bad = read(prog)
    s = Suggestion(bad=bad)
    homes, rooms, people, guests = (p.get(k) for k in ("homes", "sleeping_rooms", "residents", "guest_rooms"))
    pays, stay, care = p.get("paying_guests"), p.get("stay"), p.get("people_in_care") or 0
    if guests:
        pays = True
    ask = lambda what, q, prop="", who=OWNER: s.asks.append((f"use: {what}", q, prop, who))

    if p.get("other_uses"):
        s.why.append("other uses in the building: " + ", ".join(p["other_uses"]))
        ask("mixed occupancy", "The building has more than one use. Are they separated, nonseparated or accessory (IBC 508)?",
            "sitecheck checks the homes only: check the other uses by hand.", OFFICE)
    if care > 5:
        s.group = "R-4" if care <= 16 else "I-1"
        s.why.append(f"{care} people in care: 6 to 16 is R-4, more than 16 is I-1 (IBC 310.5, 308.2)")
        ask("kind of care", "Is it custodial care only? Medical care is another group.", "Custodial care only.")
        return s
    if homes is None and rooms is None:
        ask("number of homes", "How many complete homes are there, each with its own living, sleeping, cooking and bathroom? "
            "Bedrooms, bathrooms and residents alone do not tell: 4 bedrooms can be one house or four apartments.")
        return s
    if homes and rooms:
        ask("homes and single rooms", "The building has homes and rooms let one by one. How is it classified?", "", OFFICE)
        return s

    if not homes:                                     # rooms only
        if not rooms:
            s.why.append("no homes and no sleeping rooms: not a residential building, choose the group by its use (IBC Ch. 3)")
            return s
        if stay is None or people is None:
            missing = [t for v, t in ((stay, "how long do people stay, more than 30 days or not"), (people, "how many people sleep there at most")) if v is None]
            ask("rooms let one by one", f"For these {rooms} rooms: " + ", and ".join(missing) + "?")
            return s
        limit = 10 if stay == "short" else 16
        s.group = "R-3" if people <= limit else "R-1" if stay == "short" else "R-2"
        s.why.append(f"{rooms} sleeping rooms, {people} people, {'stays of 30 days or less' if stay == 'short' else 'long stays'}: "
                     f"the line between R-3 and {'R-1' if stay == 'short' else 'R-2'} is {limit} people (IBC 310)")
        ask("hotel or shared living", "The people limit is for shared living, where rooms share a bathroom or kitchen. Is this a hotel or motel instead? "
            f"A {'hotel is R-1' if stay == 'short' else 'long-stay hotel is R-2'} at any size.")
        return s

    if p.get("kitchens", 0) > homes:
        ask("kitchens", f"{p['kitchens']} kitchens for {homes} home(s): can a part be lived in on its own? Each complete part counts as a home, and more than two "
            "homes leaves the house rules.", "Only one full kitchen for each home.")
    if homes >= 3:
        if p.get("townhouse"):
            low = None if stories is None else stories <= 3
            s.group = "IRC-TH" if low is not False else "R-2"
            if low is False:
                ask("tall townhouses", "Townhouses over 3 stories leave the IRC. Is each one a separate building behind fire walls, or is it all one R-2 building?", "", OFFICE)
            s.why.append(f"{homes} townhouses: the IRC covers them up to 3 stories above grade plane (IRC R101.2)")
        else:
            s.group = "R-1" if stay == "short" else "R-2"
            s.why.append(f"{homes} homes, taken as one building: more than two is outside the IRC and R-3 (IBC 310.3, IRC R101.2). Homes split over several buildings: run each building on its own")
        if stay == "short":
            ask("short stays", "Homes let for 30 days or less: R-1, or another group such as timeshare?", "R-1 for short stays.", OFFICE)
        elif stay is None:
            ask("length of stay", "Do people stay longer than 30 days? Short stays point to R-1.", "Long stays.")
        return s

    house = f"IRC-{homes}F"
    tall = stories is not None and stories > 3
    s.group = "R-3" if tall else house
    s.why.append(f"{homes} home(s): one or two homes is a house under the IRC up to 3 stories above grade plane, otherwise R-3 (IRC R101.2, IBC 310.4)"
                 + (f"; the design has {stories} levels" if stories else ""))
    if care:
        s.why.append(f"{care} people in care: up to 5 can stay under the house rules (IBC 310.4.1)")
        s.needs.append("sprinklers, because of the care (IBC 310.4.1, IRC R101.2)")
    if pays is None:
        ask("paying guests", "Will anyone ever pay to stay here, short rentals included? It can change the group and may need a local permit.",
            "No: the family and its own guests only.")
    elif pays:
        if guests is None or people is None or p.get("owner_lives_there") is None:
            ask("rented rooms", "For the paying guests: how many rooms are rented, how many people are there at most, and does the owner live there? "
                "The limits are 5 guest rooms and 10 people (IBC 310.4).")
        elif homes == 1 and guests and guests <= 5 and people <= 10:
            s.why.append(f"{guests} rented rooms and {people} people: inside the lodging house limits of 5 rooms and 10 people (IBC 310.4)")
            if p["owner_lives_there"]:
                s.needs.append("sprinklers, because rooms are rented out (IBC 310.4.2, IRC R101.2)")
            else:
                s.group = "R-3"
                s.why.append("the owner does not live there, so the lodging house path in the IRC is not open")
        elif homes == 1 and guests:
            s.group = "" if stay is None else "R-1" if stay == "short" and people > 10 else "R-2" if stay == "long" and people > 16 else ""
            s.why.append(f"{guests} rented rooms and {people} people: outside the lodging house limits of 5 rooms and 10 people (IBC 310.4)")
            ask("rented rooms", "With this many rented rooms or people, which group applies?", "", OFFICE)
        else:
            ask("renting the whole home", "The home is let as a whole. Does the building or zoning office treat it as a house or as transient lodging?", "", OFFICE)
    return s


def design_checks(p, bldg):
    """[(result, text)] : does the design hold what the program asks for?"""
    units = (bldg or {}).get("unit_info") or []
    out = []
    for key, name, have in (("homes", "homes", lambda u: 1), ("bedrooms", "bedrooms", lambda u: u.get("bedrooms")), ("bathrooms", "bathrooms", lambda u: u.get("bathrooms"))):
        if p.get(key) is None:
            continue
        vals = [have(u) for u in units]
        if not units or None in vals:
            out.append(("not known", f"{name}: the program asks for {p[key]}, the design file does not say"))
            continue
        n = sum(v * u["qty"] for v, u in zip(vals, units))
        out.append(("fits" if n == p[key] or (key != "homes" and n > p[key]) else "DOES NOT FIT", f"{name}: the program asks for {p[key]}, the design has {n}"))
    return out


def apply_program(proj, bldg, rpt):
    """Suggest the group. Use it when project.json has none; when it has another one, report a conflict."""
    prog = proj.get("program")
    if not prog:
        return None
    s = suggest(prog, len((bldg or {}).get("level_info") or []) or None)
    entered = proj["code"].get("occupancy")
    law = "Project program"
    for k in s.bad:
        rpt.add("MISSING", "Program", k, f"program > {k} cannot be read: see the list of fields in sitecheck/program.py.", source=law)
    for sec, q, prop, who in s.asks:
        rpt.add("INTERPRET", "Program", sec, "Needed to settle the occupancy group.", question=q, proposed=prop, ask=who, source=law)
    for n in s.needs:
        rpt.add("CLEAR", "Program", "condition", f"{s.group} comes with a condition: {n}. A state can change this.", source=law)
    if s.group and not entered:
        proj["code"]["occupancy"], proj["_from_program"] = s.group, True
    elif s.group and s.group != entered:
        rpt.add("CONFLICT", "Program", "occupancy", f"project.json says {entered}, the program points to {s.group}: " + "; ".join(s.why) + ".",
                question=f"Is this building {entered} or {s.group}?", proposed=f"Settle this first. This report was run as {entered}.", source=law)
    proj["_suggestion"] = s
    return s


USES = (("homes", "decides house (IRC) or apartments (R-2)"), ("sleeping_rooms", "with the length of stay: R-1, R-2 or R-3"),
        ("residents", "limits of 10 and 16 people in the R groups"), ("bedrooms", "escape openings (IRC R310) and often the septic size; does not decide the group"),
        ("bathrooms", "plumbing and drains; does not decide the group"), ("kitchens", "a second full kitchen can make a second home"),
        ("paying_guests", "house or lodging"), ("guest_rooms", "limit of 5 rented rooms in a lodging house"), ("stay", "30 days: short stays point to R-1"),
        ("owner_lives_there", "lodging house under the IRC only when yes"), ("townhouse", "IRC or R-2 for 3 homes or more"),
        ("people_in_care", "limits of 5 and 16 people"), ("other_uses", "mixed occupancy (IBC 508)"),
        ("gathering", "check exits and parking; not used to choose the group"))


def program_md(proj, bldg):
    s = proj.get("_suggestion")
    if s is None:
        return []
    p, _ = read(proj["program"])
    show = lambda v: {True: "yes", False: "no"}.get(v, v) if isinstance(v, bool) else ", ".join(v) if isinstance(v, list) else v
    final = "" if not s.asks else " for now, until the questions are answered"
    out = ["### From the program requirements", "", f"**Suggested group: {s.group + final if s.group else 'cannot be told yet'}**", ""]
    out += [f"- {w}" for w in s.why] + [f"- Condition: {n}" for n in s.needs]
    out += ["", "| Program | Given | What it decides |", "|---|---|---|"]
    out += [f"| {k.replace('_', ' ')} | {str(show(p[k])).replace('|', '/') if k in p else 'not known'} | {t} |" for k, t in USES
            if k in p or k in ("homes", "residents", "bedrooms", "bathrooms", "kitchens", "paying_guests")]
    out += [""] + [f"- **{r}**: {t}" for r, t in design_checks(p, bldg)]
    return out + [""]
