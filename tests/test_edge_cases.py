"""Results that could mislead: a negative value per share, a tiny peer group, an exit
multiple that implies too much growth. In the app, the charts and the Excel file."""

import io
import shutil
import subprocess

import pandas as pd
import pytest
import streamlit as st
from openpyxl import load_workbook
from streamlit.testing.v1 import AppTest

import charts
import comps
import config
import data_loader as dl
import dcf
import export
import scenarios
import summary
from fake_data import make_data
from test_app import app, choose, metric  # noqa: F401  (app is a fixture)
from test_dcf import flat_assumptions

# Revenue 1,000, EBITDA 200, FCFF 112.5 a year; 10% discount rate
RUN_KWARGS = {"base_revenue": 1000.0, "assumptions": flat_assumptions(), "wacc_rate": 0.10, "terminal_growth": 0.02,
              "exit_multiple": 8.0, "net_debt": 200.0, "shares": 100.0, "price": 10.0}


def losses():
    """TGT with negative margins (negative cash flows and EBITDA in every projected year)."""
    data = make_data()
    return data, {**summary.default_choices(data), "margin_start": -0.05, "margin_end": -0.02}


def football(data, choices):
    model = summary.build_model(data, choices)
    runs = scenarios.run_scenarios(data, choices, scenarios.default_scenarios(data, "TGT", config.PEERS, choices), "TGT")
    return summary.football_field_data(data["companies"], model["run_kwargs"], scenario_runs=runs), runs


# --- 1) negative value per share ---------------------------------------------------------

def test_negative_equity_gives_no_value_per_share_but_a_reason():
    ev = dcf.run_dcf(**RUN_KWARGS)["exit"]["enterprise_value"]
    r = dcf.run_dcf(**{**RUN_KWARGS, "net_debt": ev * 2})["exit"]
    assert pd.isna(r["value_per_share"]) and pd.isna(r["upside"])
    assert r["raw_value_per_share"] == pytest.approx(-ev / RUN_KWARGS["shares"])
    assert "net debt" in r["not_meaningful"]
    good = dcf.run_dcf(**RUN_KWARGS)["exit"]
    assert good["not_meaningful"] is None and good["value_per_share"] == good["raw_value_per_share"]


def test_negative_cash_flows_reason_and_cross_checks():
    data, choices = losses()
    r = dcf.run_dcf(**summary.build_model(data, choices)["run_kwargs"])
    for m in ("gordon", "exit"):
        assert "projected cash flows are negative" in r[m]["not_meaningful"]
        assert pd.isna(r[m]["value_per_share"]) and pd.isna(r[m]["tv_share_of_ev"])
    assert pd.isna(r["exit"]["implied_growth"]) and pd.isna(r["gordon"]["implied_exit_multiple"])
    assert sum("not meaningful" in w for w in r["warnings"]) == 2


def test_missing_input_is_not_reported_as_negative():
    r = dcf.run_dcf(**{**RUN_KWARGS, "exit_multiple": float("nan")})
    assert r["exit"]["not_meaningful"] is None and pd.isna(r["exit"]["value_per_share"])


def test_reverse_dcf_still_works_across_negative_values():
    """At an exit multiple of 0 the equity value is negative; the solver must still find the price."""
    kw = {**RUN_KWARGS, "net_debt": 900.0, "price": 1.0}
    assert dcf.run_dcf(**{**kw, "exit_multiple": 0.0})["exit"]["not_meaningful"]
    m = summary.reverse_dcf(kw)["exit_multiple"]
    assert dcf.run_dcf(**{**kw, "exit_multiple": m})["exit"]["value_per_share"] == pytest.approx(1.0)


def test_football_field_and_charts_say_not_available():
    data, choices = losses()
    ff, runs = football(data, choices)
    row = ff.set_index("key").loc["dcf_exit"]
    assert pd.isna(row["low"]) and pd.isna(row["mid"]) and row["not_meaningful"] and row["basis"].startswith("Not meaningful")
    fig = charts.football_field(ff, 100.0, "t")
    assert sum("not meaningful" in t for t in fig.layout.yaxis.ticktext) == 2         # both DCF rows keep their place
    assert "DCF: Exit multiple" in fig.layout.yaxis.categoryarray
    table = scenarios.results_table(runs, config.SCENARIO_WEIGHTS)
    assert pd.isna(table.loc["exit_value", "bear"]) and pd.isna(table.loc["exit_value", "weighted"])
    assert "Exit multiple: N/A" in charts.scenario_chart(table, 100.0, "t").layout.yaxis.ticktext[0]
    assert any(n.startswith("Bear, exit multiple: ") for n in scenarios.not_meaningful_notes(runs))
    sens = dcf.sensitivity_tables(runs["base"]["run_kwargs"])["exit"]
    assert sum(a.text == "N/A" for a in charts.sensitivity_heatmap(sens, 100.0, "t").layout.annotations) == sens.size


def test_partly_negative_range_starts_at_zero():
    row = {"low": -5.0, "mid": 10.0, "high": 20.0, "basis": "b"}
    assert summary._hide_negative(row)["low"] == 0 and "negative equity" in summary._hide_negative(row)["basis"]
    comps_row = summary._hide_negative({**row, "mid": -1.0})                          # the same rule for every method
    assert pd.isna(comps_row["high"]) and comps_row["not_meaningful"]


def test_app_shows_na_with_the_reason(app):  # noqa: F811
    at = app
    at.number_input(key="in_margin_start").set_value(-5.0)
    at.number_input(key="in_margin_end").set_value(-2.0).run()
    assert not at.exception
    for label in ("DCF: Exit multiple", "DCF: Gordon growth"):
        assert metric(at, label).value == "N/A" and metric(at, label).delta == "not meaningful"
    warnings = [w.value for w in at.warning]
    assert sum(w.startswith("Exit multiple: the value per share is N/A (not meaningful)") for w in warnings) == 2  # Summary, DCF
    assert any("N/A = not meaningful" in w and "Bear, Gordon growth" in w for w in warnings)                      # Scenarios
    assert not any("$-" in m.value for m in at.metric)


def excel(raw, tmp_path):
    (tmp_path / "m.xlsx").write_bytes(raw)
    subprocess.run(["soffice", f"-env:UserInstallation=file://{tmp_path}/profile", "--headless", "--convert-to", "xlsx",
                    "--outdir", str(tmp_path / "out"), str(tmp_path / "m.xlsx")], check=True, capture_output=True, timeout=180)
    return load_workbook(tmp_path / "out" / "m.xlsx", data_only=True)


def test_excel_value_sheets_show_na():
    data, choices = losses()
    wb = load_workbook(io.BytesIO(export.build_workbook(data, choices)))
    rows = {r[0].value: [c.value for c in r[1:7]] for r in wb["Summary"].iter_rows() if r[0].value}
    assert rows["DCF: Exit multiple"][:3] == ["N/A"] * 3 and rows["DCF: Exit multiple"][5].startswith("Not meaningful")
    assert rows["Value per share: exit multiple"][:4] == ["N/A"] * 4
    assert any(str(k).startswith("Warning: Exit multiple: the value per share is N/A") for k in rows)
    assert wb["Sensitivity"]["B6"].value == "N/A"


@pytest.mark.skipif(shutil.which("soffice") is None, reason="LibreOffice not installed")
def test_excel_formulas_show_na(tmp_path):
    data, choices = losses()
    wb = excel(export.build_workbook(data, choices), tmp_path)
    ws = wb["DCF"]
    assert [ws[c].value for c in ("B46", "C46", "B48", "C48", "B49", "C49", "B50", "C50")] == ["N/A"] * 8
    assert ws["A51"].value.startswith("N/A = not meaningful")
    sc = wb["Scenarios"]
    assert [sc[f"{c}29"].value for c in "BCE"] == ["N/A"] * 3 and [sc[f"{c}30"].value for c in "BCE"] == ["N/A"] * 3
    normal = excel(export.build_workbook(data, summary.default_choices(data)), tmp_path)
    assert not normal["DCF"]["A51"].value                                             # no note when all is well
    runs = football(data, summary.default_choices(data))[1]
    weighted = scenarios.results_table(runs, config.SCENARIO_WEIGHTS).loc["exit_value", "weighted"]
    assert normal["Scenarios"]["E29"].value == pytest.approx(weighted, rel=1e-9)


def indebted():
    """TGT with so much debt that EV/Sales is negative at the low and median multiple only."""
    data = make_data()
    b = comps.bridge_table(data["companies"], "TGT", config.PEERS)["EV / Sales"].loc["= Implied enterprise value"]
    assert b["Median"] < b["High"]
    data["companies"]["TGT"]["values"]["net_debt"] = (b["Median"] + b["High"]) / 2
    return data


def test_comps_bridge_shows_na_with_the_reason():
    b = comps.bridge_table(indebted()["companies"], "TGT", config.PEERS)
    ev_sales = b["EV / Sales"]
    for step in ("= Implied value per share", "Upside vs current price"):
        assert list(ev_sales.loc[step].isna()) == [True, True, False]
    assert ev_sales.loc["= Implied equity value", "Low"] < 0                          # the step itself keeps its sign
    assert b["P / E"].loc["= Implied value per share"].notna().all()                  # no net debt in this one
    notes = comps.bridge_notes(b)
    assert any(n.startswith("EV / Sales (low, median): net debt (") for n in notes)
    assert comps.bridge_notes(comps.bridge_table(make_data()["companies"], "TGT", config.PEERS)) == []


def test_comps_and_precedent_sheets_show_na():
    data = indebted()
    data["companies"]["TGT"]["values"]["net_debt"] *= 100                             # every EV multiple is negative
    wb = load_workbook(io.BytesIO(export.build_workbook(data, summary.default_choices(data))))
    for name, label in (("Bridge", "= Implied value per share"), ("Precedents", "= Implied value per share (USD)")):
        rows = {r[0].value: [c.value for c in r[1:4]] for r in wb[name].iter_rows() if r[0].value}
        assert rows[label] == ["N/A"] * 3
        assert any(str(k).startswith("N/A = not meaningful. EV / ") for k in rows)


def test_app_tables_show_no_negative_value_per_share(monkeypatch):
    data = indebted()
    data["companies"]["TGT"]["values"]["net_debt"] *= 100
    monkeypatch.setattr(dl, "load_all", lambda *a, **k: data)
    monkeypatch.setattr(dl, "load_overrides", lambda path=None: pd.DataFrame(columns=dl.OVERRIDE_COLUMNS))
    st.cache_data.clear()
    at = AppTest.from_file("../app.py", default_timeout=60).run()
    st.cache_data.clear()
    assert not at.exception
    warnings = [w.value for w in at.warning]
    assert any("N/A = not meaningful" in w and "- EV / Sales (low, median, high)" in w for w in warnings)         # Comps
    assert any("N/A = not meaningful" in w and "negative. EV / EBITDA (low, median, high)" in w for w in warnings)  # Precedents
    for label in ("Implied value per share by multiple", "EV / EBITDA bridge to value per share",
                  "Precedents bridge to value per share"):
        table = next(h.proto.body for h in at.get("html") if f'aria-label="{label}"' in h.proto.body)
        assert "N/A" in table and "$-" not in table, label


# --- 2) small peer group -----------------------------------------------------------------

def small_warning(data, target, peers):
    return [w for w in summary.analysis_warnings(data, target, peers) if w["text"].startswith("Small peer group")]


def test_one_peer_gives_a_warning_that_names_the_exit_multiple():
    data = make_data(["TGT", "WMT"])                       # WMT: 12x EV/EBITDA
    w, = small_warning(data, "TGT", ["WMT"])
    assert w["level"] == "warning" and "fewer than 4 valid peers" in w["text"] and "EV / EBITDA 1" in w["text"]
    assert "default exit multiple (12.0x)" in w["text"] and "that one peer's EV/EBITDA" in w["text"]


def test_warning_counts_valid_multiples_not_companies():
    data = make_data()                                     # five peers: no warning
    assert small_warning(data, "TGT", config.PEERS) == []
    for t in ("WMT", "COST"):                              # still five companies, but only three usable EV/EBITDA
        data["companies"][t]["values"]["ebitda_ttm"] = -1.0
    w, = small_warning(data, "TGT", config.PEERS)
    assert "(EV / EBITDA 3)" in w["text"] and "median EV/EBITDA of only 3 peers" in w["text"]


def test_exactly_the_minimum_number_of_peers_is_enough():
    tickers = config.ALL_TICKERS[:config.MIN_PEERS_FOR_QUARTILES + 1]
    assert small_warning(make_data(tickers), tickers[0], tickers[1:]) == []


def test_app_warns_about_one_peer(app):  # noqa: F811
    at = choose(app, "TGT", "WMT")
    assert not at.exception and any(w.value.startswith("Small peer group") for w in at.warning)


# --- 4) growth implied by the exit multiple ------------------------------------------------

def implied_warning(r):
    return [w for w in r["warnings"] if "forever" in w]


def multiple_for(growth):
    """The exit multiple at which the Gordon formula gives `growth`."""
    p, w = dcf.run_dcf(**RUN_KWARGS)["projection"], RUN_KWARGS["wacc_rate"]
    return p.loc["fcff"].iloc[-1] * (1 + growth) / (w - growth) / p.loc["ebitda"].iloc[-1]


@pytest.mark.parametrize("growth, warned", [(0.034, False), (0.036, True)])
def test_implied_growth_warning_threshold(growth, warned):
    r = dcf.run_dcf(**{**RUN_KWARGS, "exit_multiple": multiple_for(growth)})
    assert r["exit"]["implied_growth"] == pytest.approx(growth)
    assert bool(implied_warning(r)) == warned
    if warned:
        assert "3.6% a year" in implied_warning(r)[0] and "above 3.5%" in implied_warning(r)[0]


def test_saved_target_data_keeps_its_default_multiple_and_warns(monkeypatch):
    """TGT on the saved data: 11.4x and 5.4%. Only the warning is new."""
    def offline(*args, **kwargs):
        raise RuntimeError("offline")
    monkeypatch.setattr(config, "CACHE_DIR", config.DATA_DIR / "no_cache_in_this_test")
    monkeypatch.setattr(dl, "fetch_from_yahoo", offline)
    monkeypatch.setattr(dl, "fetch_risk_free_from_yahoo", offline)
    with pytest.warns(UserWarning):
        data = dl.load_all()
    if data["companies"]["TGT"]["meta"]["fetched_at"][:10] != "2026-10-13":
        pytest.skip("the saved data was refreshed")
    kw = summary.build_model(data, summary.default_choices(data))["run_kwargs"]
    r = dcf.run_dcf(**kw)
    assert kw["exit_multiple"] == pytest.approx(11.40, abs=0.01)
    assert r["exit"]["implied_growth"] == pytest.approx(0.054, abs=0.001) and len(implied_warning(r)) == 1
