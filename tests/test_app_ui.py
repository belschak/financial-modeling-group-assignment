"""The real Streamlit page, driven headlessly (streamlit.testing), on the stored snapshot (no network)."""
import json
import os

import pytest

import data_layer as dl
from conftest import REPO, repo_results_json

pytestmark = pytest.mark.skipif(not dl.snapshot_available(), reason="no stored snapshot")
RJ = json.loads(repo_results_json().read_text(encoding="utf-8"))
S = RJ["portfolios"]["strategy"]


def _app():
    from streamlit.testing.v1 import AppTest
    os.chdir(REPO)
    at = AppTest.from_file(str(REPO / "app.py"), default_timeout=120)
    at.session_state["data_pref"] = "snapshot"
    at.run()
    assert not at.exception, at.exception
    return at


def _card(at, label_start):
    return next(m for m in at.metric if m.label.startswith(label_start))


def _md(at):
    return " ".join(m.value for m in at.markdown)


def test_default_cards_equal_prospectus_table1_and_badge():
    at = _app()
    assert "matches prospectus Table 1" in _md(at)
    assert _card(at, "Average return p.a.").value == f"{S['ann_return']:.1%}"
    assert _card(at, "Volatility p.a.").value == f"{S['ann_vol']:.1%}"
    assert _card(at, "Sharpe ratio").value == f"{S['sharpe']:.2f}"
    alpha = _card(at, "Alpha p.a. vs B1")
    assert alpha.value == f"{S['alpha_ann']:.1%}" and alpha.delta == f"t = {S['alpha_t']:.2f}"
    md = _md(at)   # the beta vs B1 of Table 1 stays on the page (note below the cards, All metrics table)
    assert f"The strategy's beta against B1: <b>{S['beta']:.2f}</b>" in md
    tbl = next(d.value for d in at.dataframe if "Measure" in d.value.columns)
    assert tbl.set_index("Measure").loc["Beta (vs B1, not annualised)", "Strategy (net)"] == f"{S['beta']:.2f}"


def test_market_beta_card_shows_strategy_and_b1_against_b3():
    """Group decision (A1): the beta card shows two market betas, strategy and B1, each against B3 MSCI World."""
    import core
    import fm_lean as fl
    at = _app()
    m = fl.table(core.run(core.DEFAULTS, dl.load_snapshot()), against="B3")
    card = _card(at, "Market beta of the strategy (vs B3 MSCI World, EUR)")
    assert card.value == f"{m.loc['Strategy', 'beta']:.2f}" == "0.23"   # fixed anchor: the snapshot run of 01.12.2026
    assert card.delta == f"B1 vs market: {m.loc['B1', 'beta']:.2f}" == "B1 vs market: 0.50"
    assert not any(x.label.startswith("Beta vs") for x in at.metric)
    tbl = next(d.value for d in at.dataframe if "Measure" in d.value.columns).set_index("Measure")
    row = tbl.loc["Market beta (vs B3 MSCI World, not annualised)"]   # the card's figures, also in the table
    assert (row["Strategy (net)"], row["B1 Same mix"], row["B3 MSCI World"]) == ("0.23", "0.50", "1.00")
    at.radio(key="bench").set_value("B2").run()   # the market betas do not depend on the chosen benchmark
    assert _card(at, "Market beta of the strategy").value == card.value


def test_both_information_ratios_shown():
    """D3: regression IR on the card, tracking-error IR in the caption, both equal to results.json."""
    at = _app()
    assert _card(at, "Information ratio (regression)").value == f"{S['information_ratio_regression']:.2f}"
    md = _md(at)
    assert "Regression (alpha / residual volatility" in md and "Tracking-error form (strategy return minus" in md
    assert f"<b>{S['information_ratio']:.2f}</b>" in md and f"<b>{S['information_ratio_regression']:.2f}</b>" in md


def test_client_target_and_ceiling_equal_results_json():
    """D2: the client's 10% target and 20% hard ceiling, as in results.json `client`."""
    import core
    at = _app()
    c = RJ["client"]
    assert (core.CLIENT_DD_TARGET, core.CLIENT_DD_CEILING) == (c["target_max_drawdown"],
                                                                                c["hard_max_drawdown"])
    assert (f"worst fall of at most {c['target_max_drawdown']:.0%}, with {c['hard_max_drawdown']:.0%} as the hard "
            "ceiling") in _md(at)
    assert f"cannot sit through a fall of more than {c['hard_max_drawdown']:.0%}." in _md(at)   # opening text, same constant
    assert "25% fall" not in _md(at)


def test_changing_one_assumption_changes_numbers_and_reset_restores():
    at = _app()
    sharpe0 = _card(at, "Sharpe ratio").value
    at.select_slider(key="cost_bps").set_value(75).run()
    assert _card(at, "Sharpe ratio").value != sharpe0 and "Custom assumptions" in _md(at)
    at.button[0].click().run()
    assert not at.exception and _card(at, "Sharpe ratio").value == sharpe0
    assert at.session_state["period_rev"] == 1 and at.select_slider(key="period_1").value == ("2005-01", "2025-12")


def test_next_day_shown_beside_and_selectable():
    at = _app()
    nd = RJ["prospectus_numbers"]["headline_next_day"]
    assert f"Sharpe ratio {nd['sharpe']:.2f}" in _md(at)
    at.radio(key="next_day").set_value(True).run()
    assert not at.exception and _card(at, "Sharpe ratio").value == f"{nd['sharpe']:.2f}"


def test_period_and_benchmark_keep_each_other():
    at = _app()
    at.select_slider(key="period_0").set_range("2010-01", "2020-12").run()
    at.radio(key="bench").set_value("B3").run()
    assert at.session_state["period_0"] == ("2010-01", "2020-12")
    assert any(m.label == "Alpha p.a. vs B3" for m in at.metric)


def test_long_window_keeps_the_2005_start():
    """The stand-ins give every sleeve enough history: even a 12-month average with a 2-month delay starts in 2005."""
    at = _app()
    at.slider(key="sma").set_value(12).run()
    at.radio(key="lag").set_value(2).run()
    assert not at.exception and not at.error
    assert not any("Start moved to" in i.value for i in at.info)
    assert "above its 12-month average" in _md(at)   # intro follows the window slider
    assert "Jan 2005 to Dec 2025" in _md(at)


def test_crash_first_stage_crises_and_bull_markets_equal_results_json():
    """The page leads with the worst falls of all four portfolios, then the notebook's crisis and bull-market tables."""
    at = _app()
    md = _md(at)
    stage = next(m.value for m in at.markdown if "class='stage'" in m.value)
    assert stage.index("Worst fall from a previous high") < stage.index("class='uw'")   # crash view first
    for key in ("strategy", "B1_same_mix", "B2_60_40", "B3_msci_world"):
        assert f"{RJ['portfolios'][key]['max_drawdown']:.1%}" in stage, key
    for row in RJ["robustness"]["crises"]:
        assert row["window"] in md and f"{row['Strategy']:+.1%}" in md and f"{row['B3 MSCI World']:+.1%}" in md
    bull = RJ["robustness"]["bull_markets"]
    assert at.segmented_control(key="bull_win").value == bull[0]["period"]
    assert f"{bull[0]['strategy']:.1%}" in md and f"{bull[0]['B3_msci_world']:+.1%}" in md
    at.segmented_control(key="bull_win").set_value(bull[1]["period"]).run()
    md = _md(at)
    assert not at.exception and f"{bull[1]['strategy']:.1%}" in md and f"{bull[1]['B3_msci_world']:+.1%}" in md


def test_rolling_view_and_costs_match_notebook():
    at = _app()
    md = _md(at)
    r = RJ["rolling"]
    assert (f"above B1's in {r['share_windows_sharpe_above_benchmark']:.0%} of all windows; its beta stayed between "
            f"{r['beta_min']:.2f} and {r['beta_max']:.2f}") in md
    assert _card(at, "Breakeven on Sharpe vs B1").value == f"{RJ['breakeven_cost_bps']['B1_same_mix_sharpe']:.0f} bps"
    assert _card(at, "Breakeven on return vs B1").value == "none"   # B1 ahead even at zero cost, as in the notebook


def test_extreme_settings_never_show_a_traceback():
    at = _app()
    for c in (dict(tickers=["SPY", "IEF"]), dict(bench="B2"), dict(bench="B3"), dict(cost_bps=100), dict(lag=2, sma=6),
              dict(next_day=True, tickers=["XLU", "GLD"])):
        for k, v in c.items():
            at.session_state[k] = v
        at.run()
        assert not at.exception, (c, at.exception)
        # guard() turns a failing view into a notice: none may appear either
        assert not [i.value for i in at.info if "cannot be shown" in i.value], c
    at.select_slider(key="period_0").set_range("2007-01", "2008-12").run()
    assert not at.exception and any("Method" in t.label for t in at.tabs)
    assert not [i.value for i in at.info if "cannot be shown" in i.value]


def test_brief_rows_marked_required():
    """The brief asks for alpha with its t-statistic and for beta: both betas (card and table) and the t are Required."""
    at = _app()
    tbl = next(d.value for d in at.dataframe if "Measure" in d.value.columns).set_index("Measure")
    for row in ("Alpha t-statistic", "Beta (vs B1, not annualised)", "Market beta (vs B3 MSCI World, not annualised)"):
        assert tbl.loc[row, "Brief"] == "Required", row


def test_live_failure_falls_back_to_snapshot_with_notice(monkeypatch):
    import streamlit as st
    st.cache_resource.clear()
    st.cache_data.clear()
    monkeypatch.setenv("FM_SIMULATE_LIVE_FAILURE", "1")
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(str(REPO / "app.py"), default_timeout=120)
    at.session_state["data_pref"] = "live"
    at.run()
    assert not at.exception, at.exception
    assert any("Live data unavailable, showing snapshot as of" in w.value for w in at.warning)
    calls = []
    real = dl.load_live
    monkeypatch.setattr(dl, "load_live", lambda *a, **k: calls.append(1) or real(*a, **k))
    at.select_slider(key="cost_bps").set_value(25).run()
    assert not at.exception and calls == []   # a failed download is remembered; clicks do not retry it


def test_outlook_never_shows_a_flat_zero_chance():
    """W1: none of the 10,000 paths = "<0.01%" with a note; a single path = "0.01%", not rounded away to 0.0%."""
    at = _app()
    mc = next(d.value for d in at.dataframe if "Chance of ending below start" in d.value.columns).set_index("Portfolio")
    row = mc.loc["Strategy (net)"]
    assert row["Chance of ending below start"] == "<0.01%" and row["Chance of a fall > 20% on the way"] == "0.01%"
    assert "<0.01% means none of the 10,000 paths did so" in _md(at)
    flat = mc.apply(lambda c: c.astype(str).str.fullmatch(r"(0|100)(\.0+)?%"))
    assert not flat.any().any(), mc
