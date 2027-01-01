# Contributing

The most useful contribution is **your own town**: one place you know well, checked against its real text.

## Add a place

1. Run `python -m sitecheck.library <state>` to see what exists.
2. Copy the closest layer file and save it at the right level (see the README table). The `id` must match
   the path, e.g. `zoning/PA-Erie-FranklinTwp/A-1`.
3. Fill in `sources` (official document and link), `last_checked`, `findings`, and for zoning the
   `ozfs_feature` with the numeric limits.
4. Write each finding in your own words with its section number. Use `CLEAR` for a clear rule and
   `INTERPRET` with a `question` and `proposed` answer for anything that can be read two ways.
5. Run `python -m pytest -q tests`.

## What "verified" means

`"verified": true` only when a person read **every value in the file** in the source text itself. A web
summary, a search result or an AI's extraction does not count. Say how in a `verification` field: document,
section, date. If a rule changed, update the file and `last_checked`; do not keep the old value silently.

Helping to verify the Pennsylvania files is a good first task.

## Do not add

- Text or table values from ICC, ASCE, ACI or other copyrighted standards. Section numbers are fine.
- Surveys, plans, competition briefs or client files.
- Answers about one lot (variance, flood study, lot status). They would clear the question for everybody
  else in that place.
- Names, emails or phone numbers of private people. Write the office, not the person.

## Code ideas

| Topic | Where |
|---|---|
| Setbacks that change with height (step-backs, sky planes), eave and deck projections | `setback_plan` |
| Reading the library's setback rules straight into the plan | `setback_plan` |
| Other occupancies (R-1, R-3, B, M ...) | `ibc_checks` and the template |
| IRC checks: stairs, egress windows, fire separation | new module |
| Corner lots and lots with two fronts | `check_zoning` |
| Wind roses, shadows from neighbours and terrain | `sun_wind` |
| Several designs compared in one report | `run` |

Rules for code: keep `_eval` a fixed list of allowed operations (never `eval()`), use invented numbers in
tests, and add a test for each new rule type.

By contributing you agree that your contribution is released under the MIT license.
