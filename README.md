# sitecheck (beta)

Find out what may be built on a US lot before drawing the building: which rules apply, which are
clear, which need a question to the building official, and where the sun and wind come from.

> **Study tool, not legal or professional advice.** Rules change, and entries here can be wrong,
> incomplete or out of date. A licensed architect or engineer and the local building official must
> confirm anything used for a permit. No warranty: see `LICENSE`.

**ภาษาไทย:** เครื่องมือช่วยเช็คกฎหมายอาคารและผังเมืองของที่ดินในสหรัฐฯ ก่อนเริ่มออกแบบ แยกกฎที่ชัดเจนออกจากข้อที่ต้องถามเจ้าหน้าที่
เป็นเครื่องมือเพื่อการศึกษา ห้ามใช้ยื่นขออนุญาตโดยไม่มีผู้มีใบอนุญาตตรวจ ใครก็นำไปพัฒนาต่อได้ (MIT)

## The idea

A clear rule goes straight into the design limits. **An unclear rule is never settled silently: it
becomes a question for the official, with a proposed answer.** Every rule keeps its source, the date
it was last checked, and whether a person has verified it.

## Start

Python 3.10 or newer. From this folder:

    python -m pip install -r requirements.txt
    python -m sitecheck.code_check examples/demo_house        # writes report_code_check.md
    python -m sitecheck.setback_plan examples/demo_house      # writes setback_plan.png and setbacks.dxf
    python -m sitecheck.sun_wind   examples/demo_house        # writes sun_wind.png
    python -m sitecheck.library                               # what the code library holds
    python -m pytest -q tests

For your own lot, copy `examples/demo_house` (one-family house) or `examples/demo_apartments`
(IBC building) and change the files. Both lots are invented. The folder also works as a Claude
skill: `SKILL.md` tells the AI how to find the sources and fill in the files.

## Results

| Status | Meaning |
|---|---|
| PASS / FAIL | the design checked against a clear rule |
| CLEAR | a design limit, for information: **not** a pass |
| INTERPRET | needs a person to read it: becomes a question, with our proposed answer |
| CONFLICT | two rules disagree |
| MISSING | data not known yet |

`report_code_check.md` opens with three short parts:

- **What this building is under the codes**: the occupancy group, code path, construction type and zoning, tested
  against the number of homes and stories. You choose the group in `project.json`, or let the script suggest it from
  your program requirements (below). It does not read drawings.
- **What limits this design**: every limit with a number, tightest first, with the rule that governs.
- **Laws used**: what was compared, what is only a rule to follow, what is open, and what sitecheck does not check.

**Program requirements.** Add `program` to `project.json` and leave `occupancy` out to get a suggested group with reasons:

```json
"program": {"homes": 1, "residents": 6, "bedrooms": 4, "bathrooms": 4, "kitchens": 1, "paying_guests": false}
```

Bedrooms and bathrooms alone do not settle the group: four bedrooms can be one house or four apartments. What settles it
is the number of complete homes, how long people stay, who pays, how many people there are, and care. Leave out what you
do not know: it becomes a question. If you entered another group, the report shows a conflict. All fields are listed in
`sitecheck/program.py`. The limits were read in the 2021 editions; other editions and state amendments can differ.

After that comes what fails, then **Laws that pass** (with a column that says whether
the limit was checked against the source) and **Questions to answer for this project**, grouped by who
can answer, each with a space for the answer. A finding goes to the building official or the planning /
zoning office by its `layer`; add `"ask": "State environmental agency"` to a finding to send it elsewhere.

If `site.zoning` has no height definition, height is taken to the top of the building and the report
says so. Check how your ordinance measures height.

## Project files

| File | Holds |
|---|---|
| `site.parcel` | OZFS GeoJSON in feet, x = east, y = true north. A `centroid` feature with `lot_area` (acres), `lot_area_sf`, `lot_width`; one LineString per side with `side`, `seg`, `len_ft`, `street`. IBC buildings also need `w_ft` per side (506.3.2) and optionally `w_ft_low` when it is an estimate |
| `site.zoning` | OZFS constraints: `min_val` / `max_val` lists of `{condition, expression}`. Add `min_max` when several can apply |
| `*.bldg` | optional: the design. `bldg_info` (`height_top`, `footprint`, `setbacks`), `level_info`, `unit_info` |
| `specfile.csv` | every rule layer, its source, `verified` TRUE only when someone read the text |
| `project.json` | location, `code`, `code_layers` (library ids), `interpretations`, `wind`, `extra_findings` |

`code.occupancy` picks the path: `IRC-1F` (or any `IRC-...`) skips the IBC tables; anything else uses
`code.edition`, `sprinkler` and `construction_type`.

Rules can use numbers, the variables `lot_area`, `lot_area_sf`, `lot_width`, `lot_depth`,
`height_top`, `height_eave`, `stories`, `total_units`, `fl_area`, `far`, `lot_coverage`,
`setback_*`, the operators `+ - * /`, comparisons, `and` / `or` / `not`, `min()` and `max()`.
Anything else is refused, so a rule file from someone else cannot run code on your computer.

### Setbacks: every side, every condition

List **all** setbacks of each lot side in `site.parcel`, including conditional ones (with or without
openings, one storey, with a permit), so the limits are visible before the building is drawn:

```json
"setbacks": [
  {"ft": 18, "when": "wall with openings", "status": "CLEAR", "source": "Sec. 5"},
  {"ft": 10, "when": "wall without openings", "status": "CONDITION", "source": "Sec. 5"}
]
```

`status` is CLEAR, CONDITION, APPROVAL (permit or board decision) or INTERPRET (ask the official). The
largest setback on every side gives the safe envelope, drawn filled; the others are outlines. A side
without setbacks is drawn red. `setback_cases` in `site.parcel` names your own combinations, and
`site.context` adds flood limits, existing buildings and contours. `setbacks.dxf` holds the same lines
in metres, one layer each. All sides are measured from the lot line, straight and parallel.

## Code library (`codes/`)

Each rule is saved at the level of the authority that made it, and is reusable everywhere under it.

| Level | Reusable in | Folder |
|---|---|---|
| Country (federal law) | the whole country | `codes/national/US/` |
| Model code (IBC, IRC) | only places that adopted that edition | `codes/model/<EDITION>/` |
| State | the whole state | `codes/state/<ST>/` |
| County, city, township | that place | `codes/local/<ST>-<place>/` |
| Zoning district | every lot in that district of that place | `codes/zoning/<ST>-<place>/` |
| Officials' answers | that official's area | `codes/interpretations/<ST>-<place>.json` |

A verified state rule does not make the local rule verified: a lower level may be stricter.

In the library now: Hawaii and Maui County (partly verified), Pennsylvania and Franklin Township,
Erie County (**not verified**). Run `python -m sitecheck.library` for dates and status.

### IBC tables are not included

ICC codes are copyrighted, so this repository ships no table values. **You add them yourself**, from your
own copy of the code:

1. Copy the folder `codes/model/_TEMPLATE` to `codes/model/IBC_2021` (or your edition).
2. In `layer.json`, change `id` to `model/IBC_2021`, and fill in the title and `last_checked` (YYYY-MM-DD).
3. In `ch5.json`, type the R-2 rows of Tables 504.3 (`height_ft`), 504.4 (`stories`) and 506.2 (`area_sf`).
   Plain numbers only: `24000`, not `24,000`. Where the code says UL, write `"UL"`.
4. Frontage: for 2021 and later keep `table_506_3_3` and fill in Table 506.3.3. For 2018 set
   `"frontage_method": "formula_weighted_W"`; that table is then not used.
5. Set `"filled": true`. Set `"verified": true` only after a second look at every value.
6. Name the edition in your `project.json`: `"edition": "model/IBC_2021"`.

`null` means *not filled in*, never *unlimited*: while a cell the check needs is empty, the IBC check does
not run and the report lists the empty cells. Without any table, the zoning, state and local checks still
run. `.gitignore` keeps your filled tables out of git. Do not publish them, and remember that a report made
with them shows some of the values.

## What it does not do yet

Occupancies other than R-2 and one-family houses, egress (IBC
Chapter 10), IRC design rules, wind roses, shadows. See `CONTRIBUTING.md`.

## Built on

- Open Zoning Feed Specification (OZFS), Harvard GSD VibeLab: github.com/vibe-lab-gsd/ozfs-standard
- zoneR: the PASS / FAIL / MAYBE idea (here PASS / FAIL / INTERPRET); no code copied
- Zoning.Space: the idea of one spec file per jurisdiction
- NOAA solar position equations
