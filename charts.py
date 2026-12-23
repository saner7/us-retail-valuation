"""Plotly charts. Kept separate so the app (Stage 4) and the command line use
the same figures."""

from __future__ import annotations

import textwrap

import pandas as pd
import plotly.graph_objects as go

import config

# Colors (diverging pair + neutral midpoint, chart ink). Red and blue only ever mean
# below / above the reference value; the interface accent is green (.streamlit/config.toml).
BELOW = "#e34948"      # value below current price
NEUTRAL = "#eff1f0"    # value close to current price
ABOVE = "#2a78d6"      # value above current price
CELL_BELOW, CELL_ABOVE = "#ee8481", "#76abe9"      # lighter ends for heatmap cells: the number inside stays readable
INK = "#17211e"
INK_SECONDARY = "#4a5753"
MUTED = "#5c6965"
GRID = "#e6ebe9"
SURFACE = "#ffffff"

# Football field: the rows are named on the axis, so color does not repeat the method.
# Gray = where the share has traded (a reference); green = a valuation method.
MARKET_BAR, METHOD_BAR = "#8b9793", "#3d8f7a"
GROUP_COLORS = {"Market": MARKET_BAR, "Trading comps": METHOD_BAR, "Precedent transactions": METHOD_BAR,
                "LBO": METHOD_BAR, "DCF": METHOD_BAR}
TITLE_FONT = {"family": "Source Serif, Georgia, serif", "size": 18, "color": INK, "weight": 500}
FONT = {"family": "IBM Plex Sans, Helvetica, Arial, sans-serif", "color": INK}


def sensitivity_heatmap(table, current_price: float, title: str, x_is_multiple: bool = False,
                        base_x=None, base_wacc=None, currency: str = "USD") -> go.Figure:
    """Value per share for every WACC (rows) x terminal growth / exit multiple
    (columns) combination.

    Color is diverging around the CURRENT SHARE PRICE: red = model value below
    the market price, blue = above, gray = about the same. So you can see at a
    glance which assumptions would justify today's price.
    """
    x_labels = [f"{x:.1f}x" if x_is_multiple else f"{x:.1%}" for x in table.columns]
    y_labels = [f"{w:.1%}" for w in table.index]
    z = table.values.astype(float)
    sym = config.currency_symbol(currency)

    fig = go.Figure(go.Heatmap(
        z=z, x=x_labels, y=y_labels,
        colorscale=[[0, CELL_BELOW], [0.5, NEUTRAL], [1, CELL_ABOVE]], showscale=False,
        zmid=current_price,
        texttemplate=f"{sym}%{{z:,.0f}}", textfont={"color": INK, "size": 12},
        xgap=2, ygap=2,   # thin surface-colored gap between cells
        hovertemplate=(f"WACC %{{y}}<br>{table.columns.name} %{{x}}"
                       f"<br>Value per share {sym}%{{z:,.2f}}<extra></extra>"),
    ))

    # No value per share (negative equity, or growth above WACC): say so instead of an empty cell
    if pd.isna(z).any() and len(set(x_labels)) == len(x_labels):       # equal labels = no exit multiple at all
        for j, row in enumerate(z):
            for i, x in enumerate(row):
                if x != x:
                    fig.add_annotation(x=i, y=j, text="N/A", showarrow=False, font={"size": 12, "color": MUTED})
        for axis, names in (("xaxis", x_labels), ("yaxis", y_labels)):        # keep every label without a value too
            fig.update_layout({axis: {"categoryorder": "array", "categoryarray": names, "showgrid": False,
                                      "tickvals": names}})

    # Outline the base case so it is easy to find
    if base_x is not None and base_wacc is not None:
        cols, rows = list(table.columns), list(table.index)
        i = min(range(len(cols)), key=lambda k: abs(cols[k] - base_x))
        j = min(range(len(rows)), key=lambda k: abs(rows[k] - base_wacc))
        fig.add_shape(type="rect", x0=i - 0.5, x1=i + 0.5, y0=j - 0.5, y1=j + 0.5,
                      line={"color": INK, "width": 2})

    fig.update_layout(
        title={"text": f"{title}<br><sup>Current price {sym}{current_price:,.2f} "
                       f"(gray). Red: below, blue: above. Base case outlined.</sup>", "x": 0, "font": TITLE_FONT},
        # type=category: otherwise Plotly reads labels such as "7.5%" as numbers and misplaces the cells
        xaxis={"title": table.columns.name, "side": "bottom", "tickfont": {"color": MUTED}, "type": "category"},
        yaxis={"title": "WACC", "autorange": "reversed", "tickfont": {"color": MUTED}, "type": "category"},
        plot_bgcolor=SURFACE, paper_bgcolor=SURFACE,
        font=FONT,
        margin={"l": 70, "r": 20, "t": 80, "b": 60}, height=480,
    )
    return fig


def irr_heatmap(table: pd.DataFrame, target_irr: float, title: str, highlight=None) -> go.Figure:
    """Sponsor IRR for two LBO inputs. Diverging around the TARGET IRR: red =
    below the fund's required return, blue = above, gray = about the same.
    `highlight` = (row, column) of the user's case, outlined."""
    def label(x):
        return x if isinstance(x, str) else f"{x:.1f}x"
    x_labels = [label(c) for c in table.columns]
    y_labels = [label(r) for r in table.index]
    fig = go.Figure(go.Heatmap(
        z=table.values.astype(float), x=x_labels, y=y_labels,
        colorscale=[[0, CELL_BELOW], [0.5, NEUTRAL], [1, CELL_ABOVE]], showscale=False, zmid=target_irr,
        texttemplate="%{z:.1%}", textfont={"color": INK, "size": 12}, xgap=2, ygap=2,
        hovertemplate=(f"{table.index.name} %{{y}}<br>{table.columns.name} %{{x}}"
                       "<br>IRR %{z:.1%}<extra></extra>"),
    ))
    if highlight is not None:
        i = min(range(len(table.columns)), key=lambda k: abs(table.columns[k] - highlight[1])
                if not isinstance(table.columns[k], str) else 1e9)
        j = min(range(len(table.index)), key=lambda k: abs(table.index[k] - highlight[0]))
        fig.add_shape(type="rect", x0=i - 0.5, x1=i + 0.5, y0=j - 0.5, y1=j + 0.5,
                      line={"color": INK, "width": 2})
    fig.update_layout(
        title={"text": f"{title}<br><sup>Target IRR {target_irr:.0%} (gray). Red: below, blue: above. Your case outlined.</sup>", "x": 0, "font": TITLE_FONT},
        xaxis={"title": table.columns.name, "tickfont": {"color": MUTED}, "type": "category"},
        yaxis={"title": table.index.name, "autorange": "reversed", "tickfont": {"color": MUTED}, "type": "category"},
        plot_bgcolor=SURFACE, paper_bgcolor=SURFACE, font=FONT,
        margin={"l": 70, "r": 20, "t": 80, "b": 60}, height=420,
    )
    return fig


TOTAL_GRAY = "#8b9793"


def eps_waterfall(bridge: pd.DataFrame, title: str, currency: str = "USD") -> go.Figure:
    """EPS bridge from merger.bridge(): totals gray, increases blue, decreases red
    (the same blue / red as the sensitivity heatmaps), with the value on every bar."""
    sym = config.currency_symbol(currency)
    measure = ["absolute" if k == "total" else "relative" for k in bridge["kind"]]
    measure[-1] = "total"
    steps = ["<br>".join(textwrap.wrap(t, 14)) for t in bridge["step"]]      # wrapped, so labels do not overlap
    fig = go.Figure(go.Waterfall(
        x=steps, y=bridge["value"], measure=measure,
        text=[f"{sym}{v:,.2f}" if k == "total" else f"{'+' if v >= 0 else '-'}{sym}{abs(v):,.2f}"
              for v, k in zip(bridge["value"], bridge["kind"])],
        textposition="outside", textfont={"size": 12, "color": INK}, cliponaxis=False,
        increasing={"marker": {"color": ABOVE}}, decreasing={"marker": {"color": BELOW}},
        totals={"marker": {"color": TOTAL_GRAY}}, connector={"line": {"color": GRID, "width": 1}},
        hovertemplate="%{x}<br>%{y:+,.3f}<extra></extra>"))
    # a bar axis that starts at zero would hide the small changes: zoom on the range that matters
    running = bridge["value"].where(bridge["kind"] == "change", 0).cumsum() + bridge["value"].iloc[0]
    lo = min(bridge["value"].iloc[0], bridge["value"].iloc[-1], running.min())
    hi = max(bridge["value"].iloc[0], bridge["value"].iloc[-1], running.max())
    pad = max((hi - lo) * 0.25, abs(hi) * 0.02)
    fig.update_layout(
        title={"text": title, "x": 0, "font": TITLE_FONT}, showlegend=False, plot_bgcolor=SURFACE, paper_bgcolor=SURFACE, font=FONT,
        yaxis={"title": f"EPS ({currency})", "tickprefix": sym, "range": [lo - pad, hi + pad], "gridcolor": GRID,
               "zeroline": False, "tickfont": {"color": MUTED}},
        xaxis={"tickfont": {"color": INK, "size": 11}, "autotickangles": [0, 90]},     # upright only where they overlap
        margin={"l": 70, "r": 20, "t": 70, "b": 100}, height=450)
    return fig


def accretion_heatmap(table: pd.DataFrame, title: str, highlight: tuple = None,
                      row_fmt=lambda x: f"{x:.0%}", col_fmt=lambda x: f"{x:.0%}") -> go.Figure:
    """Year 1 accretion / dilution % for two deal inputs. Diverging around 0:
    red = dilutive, blue = accretive, gray = no change. `highlight` = (row value, column value)."""
    z = table.values.astype(float)
    bound = max(abs(z[~pd.isna(z)]).max(), 0.01) if (~pd.isna(z)).any() else 0.01
    fig = go.Figure(go.Heatmap(
        z=z, x=[col_fmt(c) for c in table.columns], y=[row_fmt(r) for r in table.index],
        colorscale=[[0, CELL_BELOW], [0.5, NEUTRAL], [1, CELL_ABOVE]], showscale=False, zmid=0, zmin=-bound, zmax=bound,
        texttemplate="%{z:+.1%}", textfont={"color": INK, "size": 12},
        xgap=2, ygap=2,
        hovertemplate=(f"{table.index.name} %{{y}}<br>{table.columns.name} %{{x}}"
                       "<br>Year 1 EPS %{z:+.1%}<extra></extra>")))
    if highlight is not None:
        i = min(range(len(table.columns)), key=lambda k: abs(table.columns[k] - highlight[1]))
        j = min(range(len(table.index)), key=lambda k: abs(table.index[k] - highlight[0]))
        fig.add_shape(type="rect", x0=i - 0.5, x1=i + 0.5, y0=j - 0.5, y1=j + 0.5, line={"color": INK, "width": 2})
    fig.update_layout(
        title={"text": f"{title}<br><sup>Red: dilutive, blue: accretive. Your case outlined.</sup>", "x": 0, "font": TITLE_FONT},
        xaxis={"title": table.columns.name, "tickfont": {"color": MUTED}, "type": "category"},
        yaxis={"title": table.index.name, "autorange": "reversed", "tickfont": {"color": MUTED}, "type": "category"},
        plot_bgcolor=SURFACE, paper_bgcolor=SURFACE, font=FONT,
        margin={"l": 70, "r": 20, "t": 80, "b": 60}, height=420)
    return fig


def football_field(rows, current_price: float, title: str, currency: str = "USD") -> go.Figure:
    """Horizontal floating bars, one per valuation method (low to high value
    per share), a thin tick at the mid point (peer median / DCF base case)
    and a dashed line at the current share price.

    `rows` is summary.football_field_data(): label, group, low, mid, high, basis.
    Rows with a missing low or high are left out (shown as N/A in the tables), except rows
    that are not meaningful (negative equity value): they keep their place, named N/A on the axis."""
    unusable = rows["not_meaningful"].notna() if "not_meaningful" in rows else pd.Series(False, index=rows.index)
    rows = rows[unusable | rows[["low", "high"]].notna().all(axis=1)].iloc[::-1]   # bottom-up: first row at the top
    labels = list(rows["label"])
    empty = rows[unusable.reindex(rows.index)]
    rows = rows.drop(index=empty.index)
    sym = config.currency_symbol(currency)
    fig = go.Figure()
    for group, color in GROUP_COLORS.items():
        part = rows[rows["group"] == group]
        if part.empty:
            continue
        fig.add_trace(go.Bar(
            name=group, orientation="h", y=part["label"], base=part["low"], showlegend=False,
            x=part["high"] - part["low"], marker={"color": color, "line": {"width": 0}},
            width=0.46, customdata=part[["low", "mid", "high", "basis"]].values,
            hovertemplate=(f"<b>%{{y}}</b><br>Low {sym}%{{customdata[0]:,.2f}}"
                           f"<br>Mid {sym}%{{customdata[1]:,.2f}}<br>High {sym}%{{customdata[2]:,.2f}}"
                           "<br>%{customdata[3]}<extra></extra>"),
        ))
    mids = rows.dropna(subset=["mid"])
    fig.add_trace(go.Scatter(
        name="Median / base case", x=mids["mid"], y=mids["label"], mode="markers",
        marker={"symbol": "line-ns", "size": 20, "line": {"width": 3, "color": INK}},
        hovertemplate=f"<b>%{{y}}</b><br>Mid {sym}%{{x:,.2f}}<extra></extra>",
    ))
    # Bear / Bull scenario values on the DCF bars (the bar range itself is unchanged)
    for col, name, symbol in (("bear", "Bear scenario", "triangle-left"), ("bull", "Bull scenario", "triangle-right")):
        if col not in rows:
            continue
        pts = rows.dropna(subset=[col])
        if pts.empty:
            continue
        fig.add_trace(go.Scatter(
            name=name, x=pts[col], y=pts["label"], mode="markers",
            marker={"symbol": symbol, "size": 13, "color": INK, "line": {"width": 2, "color": SURFACE}},
            hovertemplate=f"<b>%{{y}}</b><br>{name} {sym}%{{x:,.2f}}<extra></extra>",
        ))
    # Direct labels at both ends of each bar, in text ink (not the series color)
    for _, r in rows.iterrows():
        for x, anchor, shift in ((r["low"], "right", -6), (r["high"], "left", 6)):
            fig.add_annotation(x=x, y=r["label"], text=f"{sym}{x:,.0f}", showarrow=False,
                               xanchor=anchor, xshift=shift,
                               font={"size": 12, "color": INK_SECONDARY})
    fig.add_vline(x=current_price, line={"color": INK, "width": 2, "dash": "dash"})
    fig.add_annotation(x=current_price, y=1.0, yref="paper", yanchor="bottom",
                       text=f"Current price {sym}{current_price:,.2f}", showarrow=False,
                       font={"size": 12, "color": INK})

    plot_height = 40 + 52 * len(labels)
    # The axis must show every bar, marker and end label, and the current price line
    points = [rows["low"], rows["high"], rows["mid"]] + [rows[c] for c in ("bear", "bull") if c in rows]
    values = [float(x) for s in points for x in s.dropna()]
    if current_price is not None and current_price == current_price:
        values.append(float(current_price))
    lo, hi = min(values), max(values)
    pad = max((hi - lo) * 0.12, abs(hi) * 0.05)   # room for the "$123" labels outside the bar ends
    fig.update_layout(
        title={"text": title, "x": 0, "font": TITLE_FONT},
        barmode="overlay", bargap=0.35,
        xaxis={"title": f"Value per share ({currency})", "tickprefix": sym, "range": [max(lo - pad, 0), hi + pad],
               "gridcolor": GRID, "zeroline": False, "tickfont": {"color": MUTED}},
        yaxis={"tickfont": {"color": INK}, "automargin": True,
               "categoryorder": "array", "categoryarray": labels}
        | ({"range": [-0.5, len(labels) - 0.5], "tickvals": labels,
            "ticktext": [t + ("<br>N/A: not meaningful" if t in set(empty["label"]) else "") for t in labels]}
           if len(empty) else {}),
        # Legend a fixed distance below the plot, whatever the number of rows
        legend={"orientation": "h", "yanchor": "top", "y": -70 / plot_height, "x": 0},
        plot_bgcolor=SURFACE, paper_bgcolor=SURFACE, font=FONT,
        margin={"l": 20, "r": 30, "t": 80, "b": 110}, height=190 + plot_height,
        hoverlabel={"bgcolor": "white", "font": {"color": INK}},
    )
    return fig


# Scenario chart: one categorical hue per valuation method (palette slots 1-2)
METHOD_COLORS = {"Gordon growth": "#2a78d6", "Exit multiple": "#eb6834"}


def scenario_chart(table, current_price: float, title: str, currency: str = "USD") -> go.Figure:
    """Value per share by scenario (rows) for both DCF methods (dots), plus the
    probability-weighted value, against the current price (dashed line).
    `table` is scenarios.results_table()."""
    sym = config.currency_symbol(currency)
    rows = [("bear", "Bear"), ("base", "Base"), ("bull", "Bull"), ("weighted", "Probability-weighted")]
    labels = [label for _, label in rows][::-1]          # Plotly draws bottom-up
    fig = go.Figure()
    for (method, color), key in zip(METHOD_COLORS.items(), ["gordon_value", "exit_value"]):
        xs = [table.loc[key, col] for col, _ in rows]
        fig.add_trace(go.Scatter(
            name=method, x=xs, y=[label for _, label in rows], mode="markers+text",
            marker={"size": 13, "color": color, "line": {"width": 2, "color": SURFACE}},
            text=[("" if x != x else f"{sym}{x:,.0f}") for x in xs], textposition="top center",
            textfont={"color": INK_SECONDARY, "size": 12},
            hovertemplate=f"<b>%{{y}}</b><br>{method} {sym}%{{x:,.2f}}<extra></extra>",
        ))
    # A value that is not available has no dot: name it under the row's label
    ticks = []
    for col, label in rows:
        gone = [m for m, key in zip(METHOD_COLORS, ["gordon_value", "exit_value"]) if pd.isna(table.loc[key, col])]
        ticks.append(label + (f"<br>{', '.join(gone)}: N/A" if gone else ""))
    fig.add_vline(x=current_price, line={"color": INK, "width": 2, "dash": "dash"})
    fig.add_annotation(x=current_price, y=1.0, yref="paper", yanchor="bottom",
                       text=f"Current price {sym}{current_price:,.2f}", showarrow=False,
                       font={"size": 12, "color": INK})
    fig.update_layout(
        title={"text": title, "x": 0, "font": TITLE_FONT},
        xaxis={"title": f"Value per share ({currency})", "tickprefix": sym, "gridcolor": GRID,
               "zeroline": False, "tickfont": {"color": MUTED}},
        # Extra room above the top row so its value labels are not clipped
        yaxis={"categoryorder": "array", "categoryarray": labels, "tickfont": {"color": INK}, "automargin": True,
               "tickvals": [label for _, label in rows], "ticktext": ticks,
               "range": [-0.5, len(labels) - 0.2]},
        legend={"orientation": "h", "yanchor": "top", "y": -0.25, "x": 0},
        plot_bgcolor=SURFACE, paper_bgcolor=SURFACE, font=FONT,
        margin={"l": 20, "r": 30, "t": 80, "b": 90}, height=400,
        hoverlabel={"bgcolor": "white", "font": {"color": INK}},
    )
    return fig
