---
name: site-code-check
description: Early site and code check for any US lot - find which code and zoning sources apply, say which ones the user must fetch, sort rules into design limits vs questions for the building official, and draw sun and wind. Use when starting design on a site.
---

# Site code check (sitecheck)

Before any massing, find out what may be built on a lot, what must be asked of the building official,
and where the sun and wind come from. The tool is the Python package `sitecheck` in this folder; the
README describes the files.

**Clear rules go straight into the design limits. Everything that needs interpretation becomes a question
for the official, with a proposed reading. Never settle an unclear rule silently.**

## 0. Library first
Run `python -m sitecheck.library <state or place>`. Reuse a layer it holds, but search online that it is
still current. Read `codes/interpretations/<place>.json`: those questions are already answered.

## 1. Find the sources (search, never from memory)
Model code edition actually enforced; state amendments; county / city / township ordinances; zoning
district, chapter, overlays and every later amendment; flood, stream and coastal rules; parcel number, lot
area, rights-of-way; the project brief. Prefer official sites. Layers that disagree are a CONFLICT.
- Not every place enforces the building code itself: some leave it to the state or a third-party agency.
- Zoning maps and amendments are often scans or images: look at the page, a text extraction misses them.
- A brief may give only some of the zoning limits. Check yards, coverage and minimum lot size yourself.

## 2. Tell the user what they must do
One table, each source marked READ, LINK FOR USER, REGISTER / PAY or NOT FOUND, with the action needed and
whether it is needed now or later.

## 3. Get the lot right
Take the lot from a survey if there is one. Check side lengths and area against it, and check the scale of
any CAD file against a known dimension. Identify streets from a map. Record how true north was found: a
survey bearing may be grid north. Do not guess which lines are side and rear on a corner lot: ask.

## 4. Fill the project and run
Copy an example folder, change the files, then run `code_check`, `setback_plan` and `sun_wind`.
**Every side of the lot must show its setbacks, conditional ones included** (openings, storeys, permits,
side or rear on a corner lot). Never draw only the side the brief mentions. Design inside the safe envelope;
say which condition must be met before using a larger one. Occupancy `IRC-1F` for a
one-family house. IBC table values come from the user's own copy of the code (`codes/model/_TEMPLATE`).

## 5. Report unclear items in the chat
In the user's language: what governs, what fails, then every INTERPRET, CONFLICT and MISSING item with what
it changes, who to ask and the proposed reading. Items that can change the size or position of the building
come first. Keep an open-items list in the project's README.

## 6. Save what is verified
Save each rule at the level of the authority that made it (country, state, place, district). Set
`verified: true` only when every value was read in the source text. Answers about one lot stay in
`project.json`. Never store ICC text or table values in a shared copy.

This is a study tool: a licensed professional and the official confirm anything used for a permit.
