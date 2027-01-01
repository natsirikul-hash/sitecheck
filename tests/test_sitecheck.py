"""No real ICC values here: tests/data/model/FAKE holds invented numbers."""
import json
import os
import shutil

import pytest

from sitecheck import code_check as cc
from sitecheck import setback_plan as sp
from sitecheck import sun_wind
from sitecheck.solar import key_days

HERE = os.path.dirname(os.path.abspath(__file__))
EX = os.path.join(HERE, "..", "examples")
FAKE = cc.load(os.path.join(HERE, "data", "model", "FAKE", "ch5.json"))


@pytest.fixture
def lib(tmp_path, monkeypatch):
    d = tmp_path / "codes"
    shutil.copytree(cc.LIBRARY, d)
    shutil.copytree(os.path.join(HERE, "data", "model", "FAKE"), d / "model" / "FAKE")
    monkeypatch.setattr(cc, "LIBRARY", str(d))
    monkeypatch.setattr(cc, "RULES", str(d / "model"))
    return d


def project(tmp_path, name, **code):
    p = tmp_path / name
    shutil.copytree(os.path.join(EX, name), p)
    f = p / "project.json"
    d = json.loads(f.read_text(encoding="utf-8"))
    d["code"].update(code)
    f.write_text(json.dumps(d), encoding="utf-8")
    return str(p)


# --- rule reader ---------------------------------------------------------
def test_rules_evaluate():
    v = {"lot_width": 150, "stories": 2, "far": None}
    assert cc._eval("max(15, 0.12 * lot_width)", v) == 18
    assert cc._eval("lot_width >= 100 and not stories > 3", v) is True
    assert cc._eval("50 < lot_width < 200", v) is True
    with pytest.raises(NameError):
        cc._eval("far * 2", v)


@pytest.mark.parametrize("bad", [
    "__import__('os').system('echo hacked')", "().__class__.__bases__", "open('x')", "[1 for _ in 'a']",
    "lot_width.real", "9**9**9", "'a' * 999999999", "(lambda: 1)()", "min()", "1/0", "1 +", "+" * 600 + "1"])
def test_unsafe_or_broken_rules_are_refused(bad):
    with pytest.raises(ValueError):
        cc._eval(bad, {"lot_width": 150})


def test_bad_rule_becomes_a_question_not_a_crash():
    lim, maybe, why = cc.ozfs_limit([{"expression": "open('x')"}], {})
    assert lim is None and maybe and "cannot be read" in why


def test_library_ids_cannot_leave_the_library():
    assert cc.load_layer("../examples/demo_house/project") is None
    assert cc.load_layer("/etc/passwd") is None


# --- IBC frontage, invented table -----------------------------------------
def test_frontage_table_and_formula():
    segs = [("a", 100, 10), ("b", 100, 30), ("c", 100, 25), ("d", 100, 40)]   # F/P = 0.75, smallest W = 25
    assert cc.frontage(segs, FAKE, cc.Report()) == pytest.approx(0.33)
    f = dict(FAKE, frontage_method="formula_weighted_W")
    # W = (30 + 25 + 30) / 3 with 40 capped at 30; If = (0.75 - 0.25) * W / 30
    assert cc.frontage(segs, f, cc.Report()) == pytest.approx(0.5 * (85 / 3) / 30)


def test_report_lists_passing_laws_and_every_question():
    r = cc.Report()
    r.add(cc.PASS, "IBC", "504.3", "height ok", verified=True)
    r.add(cc.PASS, "Zoning", "B-2.far", "far ok", verified=False)
    r.add(cc.INTERPRET, "county", "705.1", "why text", question="Openings allowed?", proposed="No.")
    r.add(cc.INTERPRET, "zoning", "deck", "No question written.")      # must still be listed
    r.add(cc.CONFLICT, "Spec", "code edition", "2018 or 2021", question="Which edition?")
    r.add(cc.INTERPRET, "State", "105.1", "stream", question="Floodway?", ask="the state agency")
    md = cc.to_markdown("T", r, [])
    assert "**2 pass · 0 fail · 4 questions to answer · 0 missing data**" in md
    assert "| IBC 504.3 | height ok | yes |" in md and "| Zoning B-2.far | far ok | **no: confirm first** |" in md
    official, planning = md.split("### " + cc.PLANNING)
    assert "Openings allowed?" in official and "Which edition?" in official and "No question written." in planning
    assert md.count("*Answer:*") == 4
    assert "### Questions for the state agency" in md


def test_area_story_cap_and_each_story():
    """Invented table, VA = 10,000 sf: cap is 3 stories, 4 only for 13R; each story is limited on its own."""
    total = lambda sprk: {t: a for t, _, _, a in cc.ibc_options(FAKE, "R-2", sprk, 4, 0.0)}["VA"]
    assert (total("S"), total("S13R"), total("NS")) == (30000, 40000, 30000)
    r = cc.Report()
    cc.check_ibc(FAKE, {"height_top": 30, "stories": 3, "fl_area": 24000, "max_story_area": 20000},
                 "VA", "R-2", "S13R", 0.0, r)
    got = {f.section: f.status for f in r.items}
    assert got["506.2"] == cc.PASS and got["506.2 per story"] == cc.FAIL


# --- whole runs -----------------------------------------------------------
def test_house_path(tmp_path):
    out, r = cc.run(project(tmp_path, "demo_house"))
    assert [f.section for f in r.by(cc.FAIL)] == ["RR.setback_front"]
    assert not any(f.layer == "IBC" for f in r.items)
    md = open(out, encoding="utf-8").read()
    assert "IBC options" not in md and "## Questions to answer for this project" in md


def test_house_without_a_design_lists_limits_only(tmp_path):
    p = project(tmp_path, "demo_house")
    os.remove(os.path.join(p, "concept.bldg"))
    _, r = cc.run(p)
    assert not r.by(cc.PASS) and not r.by(cc.FAIL)
    assert any(f.section == "RR.setback_side_int" and f.value == 18 for f in r.by(cc.CLEAR))


def test_apartments_without_icc_values_say_so(tmp_path):
    _, r = cc.run(project(tmp_path, "demo_apartments"))
    assert any(f.section == "Chapter 5" and f.status == cc.MISSING for f in r.items)
    assert any(f.section == "B-2.far" and f.status == cc.PASS for f in r.items)


def test_apartments_with_a_filled_table(tmp_path, lib):
    out, r = cc.run(project(tmp_path, "demo_apartments", edition="model/FAKE"))
    assert any(f.layer == "Governing" for f in r.items)
    assert "## IBC options (R-2, S13R)" in open(out, encoding="utf-8").read()


def user_table(lib, **change):
    """What a user does: copy the template, type numbers (invented here), set filled."""
    d = lib / "model" / "IBC_2018"
    shutil.copytree(os.path.join(cc.PKG, "codes", "model", "_TEMPLATE"), d)
    t = json.loads((d / "ch5.json").read_text(encoding="utf-8"))
    for table in ("height_ft", "stories", "area_sf"):
        t[table] = FAKE[table]
    t.update(table_506_3_3=FAKE["table_506_3_3"], filled=True)
    t = json.loads(json.dumps(t))
    for path, v in change.items():
        table, row, typ = path.split("__")
        t[table]["R-2"][row][typ] = v
    (d / "ch5.json").write_text(json.dumps(t), encoding="utf-8")


def test_user_filled_template_runs_and_ul_is_unlimited(tmp_path, lib):
    user_table(lib, area_sf__S13R__VA="UL")
    _, r = cc.run(project(tmp_path, "demo_apartments"))
    assert any(f.section == "506.2" and f.status == cc.PASS and "unlimited" in f.message for f in r.items)
    assert any(f.section == "model/IBC_2018" and f.status == cc.MISSING for f in r.items)   # date still to fill in


@pytest.mark.parametrize("value", [None, "24,000", 0, True])
def test_empty_or_bad_cell_never_passes(tmp_path, lib, value):
    user_table(lib, area_sf__S13R__VA=value)
    _, r = cc.run(project(tmp_path, "demo_apartments"))
    assert not any(f.layer == "IBC" and f.status == cc.PASS for f in r.items)
    assert any(f.section == "Chapter 5" and "area_sf > R-2 > S13R > VA" in f.message for f in r.by(cc.MISSING))


def test_sprinkler_row_that_is_not_in_the_table_is_reported(tmp_path, lib):
    user_table(lib)
    _, r = cc.run(project(tmp_path, "demo_apartments", sprinkler="S13D"))
    assert any("no such row" in f.message for f in r.by(cc.MISSING))


def test_height_is_checked_without_a_definition(tmp_path):
    p = project(tmp_path, "demo_house")
    f = os.path.join(p, "site.zoning")
    d = cc.load(f)
    del d["definitions"]
    json.dump(d, open(f, "w"))
    _, r = cc.run(p)
    assert any(x.section == "RR.height" and x.status == cc.PASS and "no height definition" in x.message for x in r.items)


def test_report_shows_no_path_of_this_computer(tmp_path):
    out, _ = cc.run(project(tmp_path, "demo_apartments"))
    assert cc.LIBRARY not in open(out, encoding="utf-8").read()


def test_official_answer_clears_the_question(tmp_path, lib):
    p = lib / "interpretations" / "HI-Maui.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    d["answers"] = [{"date": "2027-01-05", "from": "test", "section": "B-2 height", "answer": "45 ft"}]
    p.write_text(json.dumps(d), encoding="utf-8")
    _, r = cc.run(project(tmp_path, "demo_apartments"))
    assert any(f.section == "B-2 height" and f.status == cc.CLEAR and "45 ft" in f.message for f in r.items)


# --- sun ------------------------------------------------------------------
@pytest.mark.parametrize("lat", [41.0, 34.0])
def test_sun_angles(lat):
    d = key_days(lat, -78.0)
    assert d["Equinox"]["sunrise_az"] == pytest.approx(90, abs=1)
    assert d["Summer solstice"]["noon_alt"] == pytest.approx(90 - lat + 23.44, abs=0.3)
    assert d["Winter solstice"]["noon_alt"] == pytest.approx(90 - lat - 23.44, abs=0.3)


def test_tropics_summer_noon_sun_is_north():
    az = key_days(20.89, -156.5)["Summer solstice"]["noon_az"]
    assert az < 10 or az > 350


def test_sun_wind_image(tmp_path):
    out, _ = sun_wind.run(project(tmp_path, "demo_house"))
    assert os.path.getsize(out) > 10000


# --- setbacks -------------------------------------------------------------
def test_envelopes_with_and_without_openings(tmp_path):
    p = project(tmp_path, "demo_house")                       # 150 x 200 ft lot
    out, rs = sp.run(p)
    assert rs[0][1] == pytest.approx((150 - 36) * (200 - 90) * sp.M ** 2)    # 18 ft sides, 50 front, 40 rear
    assert rs[1][1] == pytest.approx((150 - 20) * (200 - 75) * sp.M ** 2)    # 10 ft sides without openings, 25 rear
    assert os.path.getsize(out) > 10000
    dxf = open(os.path.join(p, "setbacks.dxf")).read()
    for layer in ("LOT", "ENVELOPE_1", "SETBACK_AB1_50FT", "SETBACK_BC2_10FT"):
        assert layer in dxf


def test_blocked_area_and_missing_side(tmp_path):
    p = project(tmp_path, "demo_house")
    f = os.path.join(p, "site.parcel")
    d = cc.load(f)
    for x in d["features"]:
        if x["properties"].get("seg") == "CD":
            del x["properties"]["setbacks"]
    json.dump(d, open(f, "w"))
    json.dump({"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {"kind": "exclusion", "id": "flood"},
               "geometry": {"type": "Polygon", "coordinates": [[[0, 100], [150, 100], [150, 200], [0, 200]]]}}]},
              open(os.path.join(p, "site.context"), "w"))
    _, rs = sp.run(p)
    assert rs[0][1] == pytest.approx((150 - 36) * 50 * sp.M ** 2)


# --- library --------------------------------------------------------------
def test_every_layer_is_complete():
    need = {"id", "layer", "jurisdiction", "title", "sources", "last_checked", "verified", "recheck_after_days"}
    for root, _, files in os.walk(cc.LIBRARY):
        if "interpretations" in root or "_TEMPLATE" in root:
            continue
        for f in files:
            if f.endswith(".json") and f != "ch5.json":
                p = os.path.join(root, f)
                d = cc.load(p)
                assert need <= set(d), p
                rel = os.path.relpath(p, cc.LIBRARY)[:-5].replace(os.sep, "/")
                assert d["id"] in (rel, rel.replace("/layer", "")), p
                for x in d.get("findings", []):
                    assert x["status"] in cc.ORDER, p
                    assert x["status"] != cc.INTERPRET or x.get("question"), p


def test_template_holds_no_icc_values():
    """The shipped template is empty. Your own filled copy is kept out of git by .gitignore."""
    t = cc.load(os.path.join(cc.PKG, "codes", "model", "_TEMPLATE", "ch5.json"))
    assert t["filled"] is False
    for table in ("height_ft", "stories", "area_sf"):
        assert all(v is None for row in t[table]["R-2"].values() for v in row.values())
