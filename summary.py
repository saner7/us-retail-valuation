"""Stage 4: pull the comps and the DCF together into one valuation summary,
the data behind the football field chart.

Each row is one method with a low / mid / high value per share:
  - 52-week trading range (what the market actually paid; mid is empty),
  - one row per trading multiple (peer 25th-75th percentile, median as mid),
  - DCF Gordon growth and DCF exit multiple (base case as mid; the bar spans
    small changes in WACC and terminal growth / exit multiple).
"""

from __future__ import annotations

import itertools

import numpy as np
import pandas as pd

import comps
import config
import dcf

GROUPS = {"market": "Market", "comps": "Trading comps", "precedents": "Precedent transactions", "lbo": "LBO",
          "dcf": "DCF"}


def dcf_range(run_kwargs: dict, method: str) -> dict:
    """Low / base / high value per share for one DCF method.

    The bar covers every combination of WACC +/- FF_WACC_DELTA with terminal
    growth +/- FF_GROWTH_DELTA (Gordon) or exit multiple +/- FF_MULTIPLE_DELTA
    (exit), i.e. a 3 x 3 grid around the base case. Values can be negative here:
    football_field_data() decides what may be shown."""
    w = run_kwargs["wacc_rate"]
    if method == "gordon":
        key, x, dx = "terminal_growth", run_kwargs["terminal_growth"], config.FF_GROWTH_DELTA
    else:
        key, x, dx = "exit_multiple", run_kwargs["exit_multiple"], config.FF_MULTIPLE_DELTA
    dw = config.FF_WACC_DELTA
    values = [dcf.run_dcf(**{**run_kwargs, "wacc_rate": wi, key: xi})[method]["raw_value_per_share"]
              for wi, xi in itertools.product([w - dw, w, w + dw], [x - dx, x, x + dx])]
    values = [v for v in values if not np.isnan(v)]
    base = dcf.run_dcf(**run_kwargs)[method]["raw_value_per_share"]
    return {"low": min(values) if values else np.nan, "mid": base,
            "high": max(values) if values else np.nan}


FF_COLUMNS = ["key", "label", "group", "low", "mid", "high", "basis", "bear", "bull", "not_meaningful"]


def _hide_negative(row: dict, reason: str = None) -> dict:
    """A share cannot be worth less than zero. If the mid value is zero or negative the whole row is
    not meaningful: N/A, with the reason. If only the low end is, the bar starts at 0."""
    mid, low = row.get("mid"), row.get("low")
    if not pd.isna(mid) and mid <= 0:
        reason = reason or "net debt is larger than the implied enterprise value, which makes the equity value negative"
        return {**row, "low": np.nan, "mid": np.nan, "high": np.nan, "not_meaningful": reason,
                "basis": f"Not meaningful: {reason}. {row['basis']}"}
    if not pd.isna(low) and low < 0:
        return {**row, "low": 0.0, "basis": f"{row['basis']}; low end set to 0 (negative equity value)"}
    return row


def football_field_data(companies: dict, run_kwargs: dict, target: str = None,
                        peers: list = None, row_order: list = None, scenario_runs: dict = None,
                        precedent_row: dict = None, lbo_row: dict = None) -> pd.DataFrame:
    """Rows in display order (top to bottom), as set in config.FOOTBALL_FIELD_ROWS.
    Columns: key, label, group, low, mid, high, basis (how the range was built,
    for tooltips and the Excel export), bear, bull (scenario values, DCF rows only,
    from scenarios.run_scenarios(); the bar range itself is unchanged), not_meaningful
    (the reason, if the row has a zero or negative value per share and so shows N/A).
    `precedent_row` (precedents.football_field_row) adds "Precedents: EV / EBITDA";
    without it that row is left out; `lbo_row` (lbo.football_field_row) likewise
    adds "LBO analysis"."""
    target = target or config.TARGET
    peers = peers or config.PEERS
    row_order = list(row_order or config.FOOTBALL_FIELD_ROWS)
    # Banks and insurers are valued on book value, so their chart shows P/B (after P/E)
    if _is_financial_meta(companies[target]["meta"]) and "pb" not in row_order:
        row_order.insert(row_order.index("pe") + 1 if "pe" in row_order else len(row_order), "pb")
    v = companies[target]["values"]
    rows = {"52w": {"label": "52-week trading range", "group": GROUPS["market"],
                    "low": v["low_52w"], "mid": np.nan, "high": v["high_52w"],
                    "basis": "Lowest and highest share price of the last 52 weeks"}}

    for _, r in comps.football_field_rows(companies, target, peers).iterrows():
        rows[r["key"]] = {"label": f"Comps: {r['multiple']}", "group": GROUPS["comps"],
                          "low": r["price_low"], "mid": r["price_median"], "high": r["price_high"],
                          "basis": f"Peer {r['method']}: {r['multiple_low']:.1f}x / "
                                   f"{r['multiple_median']:.1f}x / {r['multiple_high']:.1f}x"
                                   + (f" ({r['note']})" if r["note"] else "")}

    if precedent_row:
        rows["prec_ev_ebitda"] = dict(precedent_row)
    if lbo_row:
        rows["lbo"] = dict(lbo_row)
    w = run_kwargs["wacc_rate"]
    dw = config.FF_WACC_DELTA
    g, m = run_kwargs["terminal_growth"], run_kwargs["exit_multiple"]
    if pd.isna(w):     # no risk-free rate yet: no DCF rows (shown as N/A elsewhere)
        row_order = [k for k in row_order if not k.startswith("dcf_")]
    if pd.isna(w):
        return pd.DataFrame([{"key": k, **_hide_negative(rows[k])} for k in row_order if k in rows],
                            columns=FF_COLUMNS)
    rows["dcf_exit"] = {"label": "DCF: Exit multiple", "group": GROUPS["dcf"],
                        **dcf_range(run_kwargs, "exit"),
                        "basis": f"WACC {w - dw:.1%}-{w + dw:.1%}, exit EV/EBITDA "
                                 f"{m - config.FF_MULTIPLE_DELTA:.1f}x-{m + config.FF_MULTIPLE_DELTA:.1f}x; "
                                 f"base case WACC {w:.1%}, {m:.1f}x"}
    rows["dcf_gordon"] = {"label": "DCF: Gordon growth", "group": GROUPS["dcf"],
                          **dcf_range(run_kwargs, "gordon"),
                          "basis": f"WACC {w - dw:.1%}-{w + dw:.1%}, terminal growth "
                                   f"{g - config.FF_GROWTH_DELTA:.1%}-{g + config.FF_GROWTH_DELTA:.1%}; "
                                   f"base case WACC {w:.1%}, g {g:.1%}"}
    if scenario_runs:
        for key, method in [("dcf_exit", "exit"), ("dcf_gordon", "gordon")]:
            for s in ("bear", "bull"):
                rows[key][s] = scenario_runs[s]["result"][method]["value_per_share"]
    base = dcf.run_dcf(**run_kwargs)
    reasons = {"dcf_exit": base["exit"]["not_meaningful"], "dcf_gordon": base["gordon"]["not_meaningful"]}
    return pd.DataFrame([{"key": k, **_hide_negative(rows[k], reasons.get(k))} for k in row_order if k in rows],
                        columns=FF_COLUMNS)


def wacc_warning(model: dict) -> str | None:
    """A WACC less than WACC_MIN_SPREAD above the risk-free rate is usually a low beta
    (e.g. ExxonMobil: 6.2% vs 5.24%), and the DCF is very sensitive to it."""
    wi, w = model["wacc_inputs"], model["wacc"]["wacc"]
    rf = wi["risk_free"]
    if pd.isna(w) or pd.isna(rf) or w - rf >= config.WACC_MIN_SPREAD:
        return None
    beta = "N/A" if pd.isna(wi["beta"]) else f"{wi['beta']:.2f}"
    return (f"Low WACC ({w:.1%}, only {w - rf:.1%} above the {rf:.2%} risk-free rate), mainly driven by a low "
            f"beta ({beta}). DCF values are very sensitive to this; consider reviewing beta and the equity risk "
            "premium.")


def reverse_dcf(run_kwargs: dict) -> dict:
    """What today's share price implies, one input at a time (all else unchanged):
    the WACC and terminal growth for the Gordon method, the exit multiple for the
    exit method. NaN when no value in a sensible range reaches the price."""
    w, g = run_kwargs["wacc_rate"], run_kwargs["terminal_growth"]
    return {
        "wacc": dcf.implied_by_price(run_kwargs, "wacc_rate", "gordon", g + 0.001, 0.25),
        "terminal_growth": dcf.implied_by_price(run_kwargs, "terminal_growth", "gordon", -0.05, w - 0.001),
        "exit_multiple": dcf.implied_by_price(run_kwargs, "exit_multiple", "exit", 0.0, 60.0),
    }


# ---------------------------------------------------------------------------
# User choices -> DCF inputs (shared by the app and the Excel export)
# ---------------------------------------------------------------------------

# Assumptions the user sets as one number; the two "paths" are set by start and end value
SCALAR_ASSUMPTIONS = ["da_pct", "capex_pct", "nwc_pct", "tax_rate"]


def default_choices(data: dict, target: str = None) -> dict:
    """Every number the user can change in the app, at its default value."""
    d = dcf.default_inputs(data, target)
    a, wi, kw = d["run_kwargs"]["assumptions"], d["wacc_inputs"], d["run_kwargs"]
    return {
        "growth_start": a["revenue_growth"][0],
        "growth_end": a["revenue_growth"][-1],          # = terminal growth by default
        "terminal_growth": kw["terminal_growth"],
        "margin_start": a["ebitda_margin"][0] if isinstance(a["ebitda_margin"], list) else a["ebitda_margin"],
        "margin_end": a["ebitda_margin"][-1] if isinstance(a["ebitda_margin"], list) else a["ebitda_margin"],
        **{k: a[k] for k in SCALAR_ASSUMPTIONS},
        "risk_free": wi["risk_free"], "beta": wi["beta"],
        "equity_risk_premium": wi["equity_risk_premium"],
        "country_risk_premium": wi["country_risk_premium"],
        "credit_spread": config.CREDIT_SPREAD,
        "exit_multiple": kw["exit_multiple"],
        "mid_year": config.MID_YEAR_CONVENTION,
        "per_year": None,   # optional {assumption: [Year 1..N]} that replaces the above
    }


def assumptions_from_choices(choices: dict, years: int = None) -> dict:
    """Year-by-year assumptions. Revenue growth runs in a straight line from
    growth_start to growth_end (default: the terminal growth rate), the EBITDA
    margin from margin_start to margin_end; the rest are flat. A per-year
    table, if given, wins."""
    years = years or config.PROJECTION_YEARS
    growth_end = choices.get("growth_end", choices["terminal_growth"])
    a = {"revenue_growth": dcf.growth_path(choices["growth_start"], growth_end, years),
         "ebitda_margin": dcf.growth_path(choices["margin_start"], choices["margin_end"], years)}
    a.update({k: [float(choices[k])] * years for k in SCALAR_ASSUMPTIONS})
    for k, values in (choices.get("per_year") or {}).items():
        a[k] = [float(x) for x in values]
    return a


def build_model(data: dict, choices: dict, target: str = None) -> dict:
    """Turn the user's choices into WACC inputs and run_dcf keyword arguments.
    The WACC uses the tax rate choice (one number), even if the per-year table
    changes the tax rate of individual years."""
    target = target or config.TARGET
    v = data["companies"][target]["values"]
    wacc_inputs = {
        "risk_free": choices["risk_free"],
        "equity_risk_premium": choices["equity_risk_premium"],
        "beta": choices["beta"],
        "country_risk_premium": choices["country_risk_premium"],
        "pre_tax_cost_of_debt": choices["risk_free"] + choices["credit_spread"],
        "tax_rate": choices["tax_rate"],
        "equity_value": v["market_cap"],
        "debt_value": v["debt_for_ev"],
    }
    w = dcf.wacc(**wacc_inputs)
    run_kwargs = {
        "base_revenue": v["revenue_ttm"],
        "assumptions": assumptions_from_choices(choices),
        "wacc_rate": w["wacc"],
        "terminal_growth": choices["terminal_growth"],
        "exit_multiple": choices["exit_multiple"],
        "net_debt": v["net_debt"],
        "shares": v["shares_outstanding"],
        "price": v["price"],
        "mid_year": choices["mid_year"],
    }
    return {"wacc_inputs": wacc_inputs, "wacc": w, "run_kwargs": run_kwargs,
            "credit_spread": choices["credit_spread"]}


# ---------------------------------------------------------------------------
# Company selection and warnings about the chosen group
# ---------------------------------------------------------------------------

def parse_tickers(target_text: str, peers_text: str, max_peers: int = None):
    """Clean the user's input: upper case, no spaces, no duplicates, the target
    not in its own peer group, at most `max_peers` peers.
    Returns (target, peers, messages) - messages explain anything that was changed."""
    max_peers = max_peers or config.MAX_PEERS
    target = (target_text or "").strip().upper()
    messages, peers = [], []
    for raw in (peers_text or "").replace(";", ",").split(","):
        t = raw.strip().upper()
        if not t:
            continue
        if t == target:
            messages.append(f"{t} is the target, so it was removed from the peer group.")
        elif t in peers:
            messages.append(f"{t} was listed twice.")
        else:
            peers.append(t)
    if len(peers) > max_peers:
        messages.append(f"Only the first {max_peers} peers are used ({', '.join(peers[max_peers:])} left out): "
                        f"every company means several requests to Yahoo Finance, which blocks heavy use.")
        peers = peers[:max_peers]
    return target, peers, messages


def company_name(data: dict, ticker: str) -> str:
    c = data["companies"].get(ticker)
    name = c["meta"].get("name") if c else None
    return config.COMPANY_NAMES.get(ticker) or name or ticker


def target_currency(data: dict, target: str) -> str:
    return data["companies"][target]["meta"].get("currency") or "N/A"


def _is_financial_meta(meta: dict) -> bool:
    industry = meta.get("industry") or ""
    return any(k.lower() in industry.lower() for k in config.FINANCIAL_INDUSTRY_KEYWORDS)


def is_financial(data: dict, ticker: str) -> bool:
    """Bank or insurer, judged from Yahoo's industry name."""
    return _is_financial_meta(data["companies"][ticker]["meta"])


# What a missing raw field switches off (shown so the user can understand the N/A values)
FIELD_EFFECTS = {
    "price": ("share price", "every per-share comparison"),
    "market_cap": ("market cap", "EV and every multiple"),
    "shares_outstanding": ("shares outstanding", "every value per share"),
    "total_debt": ("total debt", "net debt and EV: EV multiples, DCF and LBO"),
    "cash": ("cash", "net debt and EV: EV multiples, DCF and LBO"),
    "lease_liabilities": ("lease liabilities", "net debt and EV: EV multiples, DCF and LBO"),
    "ebitda_ttm": ("TTM EBITDA", "EV/EBITDA, the DCF margin and the LBO"),
    "revenue_ttm": ("TTM revenue", "EV/Sales and the DCF"),
    "net_income_ttm": ("TTM net income", "P/E"),
    "book_value_per_share": ("book value", "P/B"),
    "low_52w": ("52-week low", "the 52-week bar"),
    "high_52w": ("52-week high", "the 52-week bar"),
}


FINANCIAL_NOT_REPORTED = {"ebitda_ttm", "lease_liabilities"}


def data_warnings(data: dict, target: str, peers: list) -> list:
    """Problems with the downloaded data itself, for the top of the app:
    fields Yahoo did not deliver (and what shows N/A because of them), and a
    price outside the 52-week range (one of the two is likely stale)."""
    out, missing = [], []
    for t in [target] + [p for p in peers if p in data["companies"]]:
        c = data["companies"].get(t)
        if c is None:
            continue
        # Yahoo reports no EBITDA, leases or capex for banks and insurers: not a failed download, and the
        # financial-company warning already says EV/EBITDA and the DCF do not apply
        skip = FINANCIAL_NOT_REPORTED if _is_financial_meta(c["meta"]) else set()
        gone = [f for f in FIELD_EFFECTS if c["sources"].get(f) == "missing" and f not in skip]
        if gone:
            effects = sorted({FIELD_EFFECTS[f][1] for f in gone})
            missing.append(f"**{t}**: {', '.join(FIELD_EFFECTS[f][0] for f in gone)} "
                           f"(N/A as a result: {'; '.join(effects)})")
        if t == target and not skip:
            items = [col for col in c["history"].columns if c["history"][col].isna().all()] \
                if not c["history"].empty else ["all annual statements"]
            if items:
                missing.append(f"**{t}** annual history: {', '.join(items)} (DCF defaults may be N/A)")
        v = c["values"]
        if not any(pd.isna(v.get(k)) for k in ("price", "low_52w", "high_52w")) and \
                not v["low_52w"] <= v["price"] <= v["high_52w"]:
            sym = config.currency_symbol(c["meta"].get("currency"))
            out.append({"level": "warning", "text":
                        f"Data quality: {t}'s price {sym}{v['price']:,.2f} is outside its 52-week range "
                        f"({sym}{v['low_52w']:,.2f}-{sym}{v['high_52w']:,.2f}) as reported by Yahoo Finance. One "
                        "of them is probably stale; check the price and the range before relying on the "
                        "52-week bar. Try **Refresh data** later."})
    if missing:
        out.insert(0, {"level": "warning", "text":
                       "Some data could not be downloaded from Yahoo Finance (often a temporary block on shared "
                       "cloud servers). Missing fields:\n\n" + "\n\n".join(f"- {m}" for m in missing)
                       + "\n\nTry **Refresh data** later, or add the values to data/manual_overrides.csv."})
    return out


def small_group_warning(data: dict, target: str, peers: list) -> str | None:
    """Fewer than MIN_PEERS_FOR_QUARTILES valid peers behind a multiple of the football field:
    one or two companies then decide the comps values and the default exit multiple."""
    least = config.MIN_PEERS_FOR_QUARTILES
    table, _ = comps.multiples_table(data["companies"])
    stats = comps.peer_stats(table, peers)
    # banks and insurers have no EV/EBITDA; the financial-company warning covers that
    keys = ["pe", "pb"] if is_financial(data, target) else ["ev_ebitda", "pe", "ev_sales"]
    counts = {k: int(stats.loc["count", k]) for k in keys}
    if min(counts.values()) >= least:
        return None
    few = ", ".join(f"{comps.LABELS[k]} {n}" for k, n in counts.items() if n < least)
    text = (f"Small peer group: fewer than {least} valid peers ({few}). One or two companies can decide these comps "
            "values, and their ranges use min-max instead of the 25th-75th percentile.")
    n = counts.get("ev_ebitda", least)
    if n == 0:
        text += " There is no valid peer EV/EBITDA, so there is no default exit multiple."
    elif n < least:
        source = "that one peer's EV/EBITDA" if n == 1 else f"the median EV/EBITDA of only {n} peers"
        text += (f" The default exit multiple ({stats.loc['median', 'ev_ebitda']:.1f}x) is {source}, so the exit "
                 "multiple DCF depends on it too.")
    return text + " Add more peers before relying on these values."


def analysis_warnings(data: dict, target: str, peers: list) -> list:
    """Everything the user should know about the chosen group, as
    [{"level": "warning" | "info", "text": ...}], most important first.
    (A target that failed to load is handled by the app, not here.)"""
    out = []
    companies = data["companies"]
    for t in peers:
        if t in data.get("errors", {}):
            out.append({"level": "warning", "text": f"Left out of the peer group: {data['errors'][t]}"})
    loaded_peers = [p for p in peers if p in companies]
    if not loaded_peers:
        out.append({"level": "warning", "text": "No peer could be loaded, so there are no trading multiples "
                                                "and no default exit multiple."})
    elif (small := small_group_warning(data, target, loaded_peers)):
        out.append({"level": "warning", "text": small})

    t_meta = companies[target]["meta"]
    industry = t_meta.get("industry") or "unknown industry"
    if is_financial(data, target):
        out.append({"level": "warning", "text": (
            f"{target} is a financial company ({industry}). For banks and insurers, debt is part of the "
            f"business (deposits, policy reserves) and interest is an operating cost, so enterprise value, "
            f"EV/EBITDA and a DCF of free cash flow to the firm are not meaningful. Use P/B, P/E or a "
            f"dividend discount model instead; the results below are shown for reference only.")})

    ccy = t_meta.get("currency")
    group_ccy = {t: companies[t]["meta"].get("currency") for t in [target] + loaded_peers}
    other = {t: c for t, c in group_ccy.items() if c != ccy}
    if other:
        listed = ", ".join(f"{t} ({c or 'unknown'})" for t, c in other.items())
        out.append({"level": "info", "text": (
            f"The group mixes currencies: {listed} vs {target} ({ccy}). Multiples are ratios measured within "
            f"each company's own currency, so they can be compared across currencies. All absolute amounts "
            f"(EV, equity value, share price) are shown in {target}'s trading currency, {ccy}.")})
    t_fx = t_meta.get("fx")
    if t_fx:
        out.append({"level": "warning", "text": (
            f"{target} reports in {t_fx['from']} but trades in {t_fx['to']}. Its cash flows are earned in "
            f"{t_fx['from']}, so the DCF should be discounted with a {t_fx['from']} risk-free rate; here they are "
            f"converted to {t_fx['to']} at today's rate and discounted with the {t_fx['to']} rate, which mixes "
            f"two currencies' interest rates and inflation. If the company is also listed in {t_fx['from']} "
            f"(on its home exchange), analyse that ticker instead, e.g. RACE.MI instead of RACE for Ferrari.")})
    for t in [target] + loaded_peers:
        fx = companies[t]["meta"].get("fx")
        if fx:
            how = (f"converted at {fx['rate']:.4f} ({fx['date']})" if not pd.isna(fx["rate"])
                   else "NOT converted: the exchange rate is unavailable, so its statement figures are N/A")
            out.append({"level": "info", "text": f"{t} reports in {fx['from']} but trades in {fx['to']}: "
                                                 f"statement figures {how}."})

    rf = data["risk_free"]
    if rf.get("data_source") == "manual":
        out.append({"level": "warning", "text": (
            f"Enter the risk-free rate in the sidebar: it is not available automatically for {ccy}. "
            f"Use the {rf['guidance']}. The DCF shows N/A until it is entered.")})
    elif rf.get("data_source") == "unavailable":
        out.append({"level": "warning", "text": (
            f"The risk-free rate could not be downloaded and there is no saved copy. Enter the "
            f"{rf['guidance']} in the sidebar; the DCF shows N/A until then.")})

    unchecked = [t for t in [target] + loaded_peers if t not in config.ONE_OFFS_REVIEWED]
    if unchecked:
        out.append({"level": "info", "text": (
            f"One-off items were not checked for {', '.join(unchecked)}. Their TTM figures may include "
            f"impairments, disposal gains or other non-recurring items that distort the multiples. "
            f"Check recent filings and add adjustments to data/manual_overrides.csv.")})
    return out
