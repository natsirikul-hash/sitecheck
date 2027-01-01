# Demo apartments (fictional lot, Maui rules) · code check (IBC R-2, concept.bldg)

**4 pass · 0 fail · 4 questions to answer · 4 missing data**

Only the laws in the pass and fail lists were compared with the design. The rules under "Design limits" are for information and are not a pass.

## Laws that pass

| Law | Result | Limit checked against the source |
|---|---|---|
| Zoning B-2.far | design far = 0.94 vs limit 2 | **no: confirm first** |
| Zoning B-2.height | design height = 36.00 vs limit 90 | **no: confirm first** |
| Zoning B-2.setback_front | design setback_front = 10.00 vs limit 0 | **no: confirm first** |
| Zoning B-2.setback_side_int | design setback_side_int = 10.00 vs limit 0 | **no: confirm first** |

## Questions to answer for this project

### Questions for the building official

1. **IRC vs IBC.** Design choice: townhouses/cottages (IRC) or stacked flats (IBC R-2)?
   - *Why:* Townhouses of not more than three stories with separate means of egress may be built under the State Residential Code (IRC 2018); engineered design is required over 3 stories or 3,000 sf gross. Stacked flats stay under the IBC.
   - *We propose:* Decide at concept stage.
   - *Answer:* 

2. **16.26C.705.1 exterior walls.** If this parcel is publicly owned: does the 16.26C.705.1 exception apply to it?
   - *Why:* Exterior wall rules (fire separation distance, openings) have an exception for lands owned by the State of Hawaii and County of Maui with building official approval.
   - *We propose:* Design to Table 705.8 and treat the exception as a bonus only if approved.
   - *Answer:* 

### Questions for the planning / zoning office

3. **B-2 height.** What is the current maximum building height in the B-2 district under MCC 19.18.050?
   - *Why:* Code text found gives 90 ft; B-2 development standards were amended 2022-05-03 after a bill to cut B-2 to 45 ft.
   - *We propose:* Design to 45 ft until the current limit is confirmed.
   - *Answer:* 

### Check yourself (source text, map or survey)

4. **zoning/HI-Maui/B-2.** B-2 Community Business District, MCC 19.18: values not yet checked against the source text.
   - *We propose:* Check the values against the source before relying on them.
   - *Answer:* 

## Missing data

- **[Spec · IBC 2018]** Layer not verified: Enforced by Maui County since 2023-10-28; table values not shipped
- **[Spec · MCC 19.18 B-2]** Layer not verified: Height limit needs confirming
- **[Library · model/IBC_2018]** Layer 'model/IBC_2018' is not in the library: copy codes/model/_TEMPLATE and fill it in from your own copy of the code.
- **[IBC · Chapter 5]** No table values for model/IBC_2018. ICC values are not shipped with sitecheck: copy codes/model/_TEMPLATE, fill it in from your own copy of the code, set "filled": true.

## Design limits

- **[county · MCC 16.26C (Ord. 5508)]** Adopts IBC 2018 with county amendments; no amendments to Chapter 5 (504, 506), so the IBC 2018 height/area tables apply as published.
- **[county · 16.26C.903.2.8 sprinklers]** Automatic sprinklers required throughout buildings with a Group R fire area; the HRS 46-19.8 exception covers detached one- and two-family dwellings only. An R-2 building must be sprinklered (S13R or S).
- **[county · 16.26C.1100 accessibility]** IBC Chapter 11 is replaced: HRS 103-50 / DCAB document review for State and County projects, the ADA Standards for Accessible Design, and HUD Fair Housing Act safe harbors. ICC A117.1 is not the adopted standard.
- **[county · 16.26C.1202 ventilation]** Natural ventilation per 1202.5 is allowed (the 5 ACH mechanical-ventilation trigger is removed); unvented attics are allowed where the design professional finds it beneficial.
- **[county · MCC 16.16C R401.2.1 tropical zone]** Residential buildings below 5,000 ft are deemed to comply if: no more than half of each unit is air-conditioned, no heating, renewable energy supplies at least 90% of water heating, operable windows give at least 14% of each room's floor area, bedrooms have exterior walls facing two directions, bedroom doors can be held open, ceiling fans or rough-ins, roof R-19 (or R-13 with a listed cool roof), roof slope at least 1/4 in per ft.
- **[county · MCC 16.16C C406.10 EV]** EV readiness applies only where a new multi-unit building adds 8 or more stalls; for affordable units at or below 100% AMI no charger-ready stalls are required.
- **[zoning · B-2 uses]** B-2 permits multifamily dwellings, duplexes and bungalow courts (Ord. 5473).
- **[zoning · B-2 side/rear setback rule]** Side and rear setback is 0 or the same as the adjoining district, whichever is greater: needs the zoning of each neighbour.
- **[Zoning · B-2.far]** far <= 2  (MCC 19.18.050: FAR 200% (eLaws copy; check for the 2022 amendment).)
- **[Zoning · B-2.height]** height <= 90  (MCC 19.18.050: 90 ft in the eLaws copy; a 2021 bill proposed 45 ft and B-2 standards were amended 2022-05-03 -> verify.)
- **[Zoning · B-2.setback_front]** setback_front >= 0  (Front: none.)
- **[Zoning · B-2.setback_side_int]** setback_side_int >= 0  (0 or the same as the adjoining zoning, whichever is greater.)

## Code library layers used

| Layer | Title | Last checked | Verified |
|---|---|---|---|
| state/HI/building | Hawaii State Building Code and State Residential Code (HRS 107) | 2026-12-21 | yes |
| local/HI-Maui/building | Maui County Building Code MCC 16.26C (Ord. 5508) and administrative code 16.25 (Ord. 5507) | 2026-12-21 | yes |
| local/HI-Maui/energy | Maui County Energy Code MCC 16.16C (Ord. 5455), IECC 2018 + state amendments | 2026-12-21 | yes |
| zoning/HI-Maui/B-2 | B-2 Community Business District, MCC 19.18 | 2026-12-21 | no |

---
_sitecheck · study tool, not legal or professional advice · confirm every value with the source and the building official_