# Demo house (fictional) · code check (IRC house, concept.bldg)

**4 pass · 1 fail · 2 questions to answer · 1 missing data**

Only the laws in the pass and fail lists were compared with the design. The rules under "Design limits" are for information and are not a pass.

## What this building is under the codes

| Item | Result | Where it is defined |
|---|---|---|
| Occupancy | **IRC-1F**: Detached house with one home | IRC R101.2, R202 |
| Code path | House: International Residential Code, not the IBC tables | IRC R101.2 |
| Zoning layer | Rural Residential (fictional) | RR rules in the zoning file |

The group comes from `project.json`: a person chose it. Test against the design data:

- **fits**: 1 home(s), IRC-1F needs 1.
- **fits**: 2 level(s) in the design, the IRC stops at 3 stories above grade plane. A level partly below ground may or may not count: check the definition of story above grade plane.
- **fits**: Rural Residential (fictional) (RR) allows: 1_unit. The design has 1 home(s)

### From the program requirements

**Suggested group: IRC-1F**

- 1 home(s): one or two homes is a house under the IRC up to 3 stories above grade plane, otherwise R-3 (IRC R101.2, IBC 310.4); the design has 2 levels

| Program | Given | What it decides |
|---|---|---|
| homes | 1 | decides house (IRC) or apartments (R-2) |
| residents | 6 | limits of 10 and 16 people in the R groups |
| bedrooms | 4 | escape openings (IRC R310) and often the septic size; does not decide the group |
| bathrooms | not known | plumbing and drains; does not decide the group |
| kitchens | 1 | a second full kitchen can make a second home |
| paying guests | no | house or lodging |

- **fits**: homes: the program asks for 1, the design has 1
- **fits**: bedrooms: the program asks for 4, the design has 4

## What limits this design

Tightest first. One row per item, with the strictest rule that was found.

| Item | Limit | Design | Room left | Result | Rule that governs | Other rules |
|---|---|---|---|---|---|---|
| front setback (ft) | at least 50 | 42 | -16% | **LIMIT NOT MET** | RR, Sample Sec. 5, from the right-of-way line | - |
| height (ft) | at most 35 | 28 | +20% | room left | RR, Sample Sec. 5 | - |
| side setback (ft) | at least 18 | 25 | +39% | room left | RR, Sample Sec. 5: depends on lot width | - |
| lot coverage | at most 0.15 | 0.08 | +47% | room left | RR, Sample Sec. 5 | - |
| rear setback (ft) | at least 40 | 60 | +50% | room left | RR, Sample Sec. 5 | - |

Only limits with a number are here. Rules in words are under "Design limits", and open questions can add more limits.

## Laws used

| Law | Compared with the design | Limit or rule to follow | Open question or missing |
|---|---|---|---|
| Pennsylvania Uniform Construction Code (34 Pa. Code 403.21) | - | PA UCC edition; PA UCC sprinklers | - |
| Zoning: Rural Residential (fictional) | RR.height; RR.lot_coverage; RR.setback_front; RR.setback_side_int; RR.setback_rear | - | - |
| Project notes: Zoning | - | - | deck in rear yard |

**Not checked by sitecheck, but the IRC normally covers them too:** loads, wind, snow and seismic (R301); fire separation from the lot line (R302); light, ventilation and heating (R303); ceiling height (R305); emergency escape openings (R310); stairs, handrails and ramps (R311); guards (R312); smoke and carbon monoxide alarms (R314, R315); foundations (Ch. 4); energy (Ch. 11).

## Design fails

- **[Zoning · RR.setback_front]** design setback_front = 42.00 vs limit 50

## Laws that pass

| Law | Result | Limit checked against the source |
|---|---|---|
| Zoning RR.height | design height = 28.00 vs limit 35 | not recorded |
| Zoning RR.lot_coverage | design lot_coverage = 0.08 vs limit 0.15 | not recorded |
| Zoning RR.setback_side_int | design setback_side_int = 25.00 vs limit 18 | not recorded |
| Zoning RR.setback_rear | design setback_rear = 60.00 vs limit 40 | not recorded |

## Questions to answer for this project

### Questions for the planning / zoning office

1. **deck in rear yard.** May an uncovered deck project into the rear yard?
   - *Why:* The sample ordinance does not say whether an open deck counts as a projection.
   - *We propose:* Keep the deck outside the rear yard until answered.
   - *Answer:* 

### Check yourself (source text, map or survey)

2. **state/PA/building.** Pennsylvania Uniform Construction Code (34 Pa. Code 403.21): values not yet checked against the source text.
   - *We propose:* Check the values against the source before relying on them.
   - *Answer:* 

## Missing data

- **[Spec · IRC 2021]** Layer not verified: Edition enforced in Pennsylvania from 2026

## Design limits

- **[state · PA UCC edition]** 2021 I-Codes (IBC, IRC, IECC ...) with state amendments, effective 2026-01-01; new permit applications from 2026-07-01 use the 2021 edition regardless of contract date.
- **[state · PA UCC sprinklers]** Act 1 of 2011 removed the automatic sprinkler requirement for one- and two-family dwellings.
- **[Zoning · RR.height]** height <= 35  (Sample Sec. 5)
- **[Zoning · RR.lot_coverage]** lot_coverage <= 0.15  (Sample Sec. 5)
- **[Zoning · RR.setback_front]** setback_front >= 50  (Sample Sec. 5, from the right-of-way line)
- **[Zoning · RR.setback_side_int]** setback_side_int >= 18  (Sample Sec. 5: depends on lot width)
- **[Zoning · RR.setback_rear]** setback_rear >= 40  (Sample Sec. 5)

## Code library layers used

| Layer | Title | Last checked | Verified |
|---|---|---|---|
| state/PA/building | Pennsylvania Uniform Construction Code (34 Pa. Code 403.21) | 2026-12-21 | no |

---
_sitecheck · study tool, not legal or professional advice · confirm every value with the source and the building official_