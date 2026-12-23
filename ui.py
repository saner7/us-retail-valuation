"""Look of the app: a small stylesheet and the financial statement table.

Colors, fonts and radii are set in .streamlit/config.toml; this file only adds
what the theme cannot do. Nothing here calculates anything.
"""

from __future__ import annotations

from html import escape

import pandas as pd
import streamlit as st

CSS = """<style>
[data-testid="stMainBlockContainer"] {padding-top: 3rem; max-width: 1320px;}
@media (min-width: 900px) {[data-testid="stMainBlockContainer"] {padding-left: 3.5rem; padding-right: 3.5rem;}}
[data-testid="stMetricValue"], [data-testid="stMetricDelta"], .fin {font-variant-numeric: tabular-nums;}
[data-testid="stMetricLabel"] p {white-space: normal;}
[data-testid="stMetricValue"] {font-family: "Source Serif", Georgia, serif; letter-spacing: -0.01em;}
[data-testid="stMain"] h1 {letter-spacing: -0.02em; line-height: 1.1;}
[data-testid="stMain"] h3 {letter-spacing: -0.01em; padding-top: 1.5rem;}
/* Key figures as a ruled strip, like the summary line of a research report */
.st-key-figures {border-top: 2px solid #17211e; border-bottom: 1px solid #b9c4c0; padding: 1.1rem 0 1.2rem;}
@media (min-width: 900px) {
  .st-key-figures [data-testid="stColumn"] + [data-testid="stColumn"] {border-left: 1px solid #d5dcd9; padding-left: 1.1rem;}
}
/* Notices stay readable but no longer outweigh the numbers */
[data-testid="stMain"] [data-testid="stAlert"] :is(p, li) {font-size: 0.875rem; line-height: 1.5;}
[data-testid="stMain"] [data-testid="stAlertContainer"] {padding: 0.7rem 0.9rem;}
[data-testid="stMainBlockContainer"] [data-testid="stCaptionContainer"] p,
[data-testid="stMainBlockContainer"] [data-testid="stMarkdownContainer"] > p {max-width: 85ch;}
[data-testid="stMainBlockContainer"] [data-testid="stAlert"] [data-testid="stMarkdownContainer"] > p {max-width: none;}
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p {color: #56635f; opacity: 1;}
[data-testid="stSidebar"] [data-testid="stCaptionContainer"], [data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {color: #a9beb6;}
[data-testid="stSidebar"] [data-testid="stExpander"] [data-testid="stMarkdownContainer"] strong {font-size: 0.875rem;}
[data-testid="stMultiSelect"] [data-tag] {background: #2a5347; color: #edf3f0;}
[data-testid="stMultiSelect"] [data-tag] button {color: #edf3f0;}
[data-testid="stSidebar"] [data-testid="stMultiSelect"] svg {color: #edf3f0; opacity: 1;}
[data-testid="stMultiSelect"] [role="group"]:has(> [data-testid="stMultiSelectTagsContainer"]) {max-height: none;}
[data-testid="stRadioOption"]:not([data-selected]) > div > div:first-child {box-shadow: 0 0 0 1px #7b8884; border-radius: 50%;}
[data-testid="stTab"] p {font-size: 0.9375rem;}

/* Buttons: lift on hover, press in on click, spring back on release (only transform and shadow move) */
[data-testid="stBaseButton-primary"], [data-testid="stBaseButton-secondary"] {
  transition: transform 220ms cubic-bezier(0.34, 1.56, 0.64, 1), box-shadow 180ms ease-out,
    background-color 150ms ease-out, border-color 150ms ease-out, color 150ms ease-out;}
@media (hover: hover) {
  [data-testid="stBaseButton-primary"]:hover:not(:disabled) {transform: translateY(-2px); box-shadow: 0 5px 12px rgba(11, 93, 75, 0.28);}
  [data-testid="stBaseButton-secondary"]:hover:not(:disabled) {transform: translateY(-1px); box-shadow: 0 3px 8px rgba(23, 33, 30, 0.12);}
  [data-testid="stDownloadButton"] button:hover [data-testid="stIconMaterial"] {animation: icon-drop 480ms ease-out;}
}
[data-testid="stBaseButton-primary"]:active:not(:disabled),
[data-testid="stBaseButton-secondary"]:active:not(:disabled) {transform: scale(0.97); box-shadow: none; transition-duration: 70ms;}
[data-testid="stNumberInputStepUp"] svg, [data-testid="stNumberInputStepDown"] svg {transition: transform 160ms cubic-bezier(0.34, 1.56, 0.64, 1);}
[data-testid="stNumberInputStepUp"]:active svg, [data-testid="stNumberInputStepDown"]:active svg {transform: scale(0.75);}
/* While the model recalculates, a light band crosses Analyze (after 0.3s, so quick updates do not flash) */
[data-testid="stSidebar"] [data-testid="stBaseButton-primary"] {position: relative; overflow: hidden;}
[data-test-script-state="running"] [data-testid="stSidebar"] [data-testid="stBaseButton-primary"]::after {
  content: ""; position: absolute; inset: 0; pointer-events: none; transform: translateX(-100%);
  background: linear-gradient(90deg, transparent, rgba(255, 255, 255, 0.45), transparent);
  animation: working 1.2s ease-in-out 300ms infinite;}
@keyframes icon-drop {0% {transform: none;} 40% {transform: translateY(3px);} 70% {transform: translateY(-1px);} 100% {transform: none;}}
@keyframes working {to {transform: translateX(100%);}}
@media (prefers-reduced-motion: reduce) {
  [data-testid^="stBaseButton"], [data-testid^="stNumberInputStep"] svg {transition: none !important; transform: none !important;}
  [data-testid="stDownloadButton"] button:hover [data-testid="stIconMaterial"] {animation: none;}
  [data-test-script-state="running"] [data-testid="stSidebar"] [data-testid="stBaseButton-primary"]::after {content: none;}
}

/* Streamlit darkens the accent almost to black on hover: use a brighter green instead (white text 6:1) */
[data-testid="stBaseButton-primary"]:hover:not(:disabled) {background-color: #0e7059; border-color: #0e7059;}
[data-testid="stBaseButton-primary"]:active:not(:disabled) {background-color: #094c3d; border-color: #094c3d;}
[data-testid="stSidebar"] [data-testid="stBaseButton-primary"] {color: #0e2a24; font-weight: 600;}
[data-testid="stSidebar"] [data-testid="stBaseButton-primary"]:hover:not(:disabled) {background-color: #e2c78f; border-color: #e2c78f;
  color: #0e2a24; box-shadow: 0 5px 14px rgba(0, 0, 0, 0.35);}
[data-testid="stSidebar"] [data-testid="stBaseButton-primary"]:active:not(:disabled) {background-color: #bd9d60; border-color: #bd9d60; color: #0e2a24;}

/* Heatmaps: where the chart is too narrow for its subtitle, the same text is shown below it, wrapped */
[class*="st-key-heat-"] {container-type: inline-size; gap: 0;}
[data-testid="stElementContainer"]:has(.chart-note) {display: none;}
.chart-note {margin: 0 0 0.5rem; font-size: 0.8125rem; line-height: 1.45; color: #56635f;}
@container (max-width: 480px) {
  [data-testid="stElementContainer"]:has(.chart-note) {display: block;}
  .gtitle tspan.line + tspan.line {display: none;}
}

/* Charts with a long title: where it does not fit, it is shown as wrapped text above the chart instead */
[class*="st-key-titled-"] {container-type: inline-size; gap: 0;}
[data-testid="stElementContainer"]:has(.chart-title) {display: none;}
.chart-title {margin: 0; font-family: "Source Serif", Georgia, serif; font-size: 1.0625rem; font-weight: 700; line-height: 1.35;
  color: #17211e;}
@container (max-width: 980px) {
  [data-testid="stElementContainer"]:has(.chart-title) {display: block;}
  [class*="st-key-titled-"] .gtitle {display: none;}
}

.fin-wrap {overflow-x: auto; margin: 0 0 0.25rem;}
.fin-wrap:focus-visible {outline: 2px solid #0b5d4b; outline-offset: 2px;}
.fin {border-collapse: collapse; width: 100%; font-size: 0.875rem; line-height: 1.4; color: #17211e;}
.fin caption {text-align: left; font-weight: 600; padding: 0 0 0.4rem;}
.fin th, .fin td {padding: 0.5rem 0.75rem; text-align: right; font-weight: 400; vertical-align: top;
  border: 0; border-bottom: 1px solid #e6ebe9; white-space: nowrap;}
.fin thead th {font-weight: 600; color: #4a5753; border-bottom: 1px solid #17211e; vertical-align: bottom;
  white-space: normal;}
.fin th:first-child, .fin td:first-child {padding-left: 0.25rem;}
.fin tbody th, .fin thead th:first-child, .fin .t {text-align: left;}
.fin .w {white-space: normal; min-width: 13rem; overflow-wrap: anywhere;}
.fin tbody tr:hover > * {background: #f1f4f3;}
.fin tr.total > * {font-weight: 600; border-top: 1px solid #17211e;}
.fin tr.hl > * {font-weight: 600; background: #eaf3f0;}
.fin tr.sec > th {font-family: "Source Serif", Georgia, serif; font-size: 1rem; font-weight: 600; color: #0b5d4b; padding-top: 1.1rem; border-bottom: 1px solid #b9c5c1;}
.fin tr.sec:hover > * {background: none;}
.fin tr.off > * {color: #5c6965;}
.fin a {color: #0b5d4b;}
@media (max-width: 640px) {
  [data-testid="stColumn"]:has([data-testid="stMetric"]) {min-width: calc(50% - 1rem); flex: 1 1 calc(50% - 1rem);}
  .fin tbody th {position: sticky; left: 0; background: #fff; white-space: normal; min-width: 8.5rem;}
  .fin tr.hl > th {background: #eaf3f0;}
  /* Football field: the price labels move above their bar, clear of the Bear / Bull triangles and the row
     names. The last label is the current price; it makes room. The white edge keeps them readable on the dashed line. */
  .st-key-football .annotation-text {paint-order: stroke; stroke: #fff; stroke-width: 4px;}
  .st-key-football .annotation:not(:last-child) {transform: translateY(-20px);}
  .st-key-football .annotation:last-child {transform: translateY(-10px);}
}
</style>"""


def style():
    st.html(CSS)


def table_html(df: pd.DataFrame, total=(), highlight=(), muted=(), sections: dict | None = None, text=(), wrap=(),
               links=(), index: bool = True, label: str = "", caption: str = "") -> str:
    """A table of already formatted values as HTML, laid out like a financial statement:
    numbers right-aligned, a rule above totals.

    total / highlight / muted: row labels; sections: {row label: heading shown above that row};
    text / wrap: columns with words (left-aligned; wrap = long text on several lines);
    links: columns holding URLs. label: description for screen readers."""
    sections = sections or {}
    words = set(text) | set(wrap) | set(links)

    def cls(col):
        c = " ".join(k for k, on in (("t", col in words), ("w", col in wrap)) if on)
        return f' class="{c}"' if c else ""

    def cell(col, v):
        v = "" if v is None else str(v)
        if col in links:
            return f'<a href="{escape(v)}" target="_blank" rel="noopener">SEC filing</a>' if v.startswith("https://") else ""
        return escape(v)

    head = f'<th scope="col">{escape(str(df.index.name or ""))}</th>' if index else ""
    head += "".join(f'<th scope="col"{cls(c)}>{escape(str(c))}</th>' for c in df.columns)
    body, span = [], len(df.columns) + int(index)
    for name, row in zip(df.index, df.itertuples(index=False, name=None)):
        if name in sections:
            body.append(f'<tr class="sec"><th colspan="{span}" scope="colgroup">{escape(sections[name])}</th></tr>')
        kind = " ".join(k for k, group in (("total", total), ("hl", highlight), ("off", muted)) if name in group)
        cells = f'<th scope="row">{escape(str(name))}</th>' if index else ""
        cells += "".join(f"<td{cls(c)}>{cell(c, v)}</td>" for c, v in zip(df.columns, row))
        body.append(f'<tr class="{kind}">{cells}</tr>' if kind else f"<tr>{cells}</tr>")
    cap = f"<caption>{escape(caption)}</caption>" if caption else ""
    return (f'<div class="fin-wrap" tabindex="0" role="region" aria-label="{escape(label or caption or "Table")}">'
            f'<table class="fin">{cap}<thead><tr>{head}</tr></thead><tbody>{"".join(body)}</tbody></table></div>')


def table(df: pd.DataFrame, where=st, **kwargs):
    where.html(table_html(df, **kwargs))


def heatmap(fig, key: str, where=st):
    """A heatmap whose subtitle moves below the chart when the chart is narrow."""
    box = where.container(key=f"heat-{key}")
    box.plotly_chart(fig, width="stretch")
    box.html(f'<p class="chart-note">{fig.layout.title.text.split("<sup>")[1].split("</sup>")[0]}</p>')


def titled_chart(fig, key: str):
    """A chart whose long title becomes wrapped text above it when the chart is narrow."""
    box = st.container(key=f"titled-{key}")
    box.html(f'<p class="chart-title">{escape(fig.layout.title.text)}</p>')
    box.plotly_chart(fig, width="stretch")


def vs_price(value, price, not_meaningful: bool = False) -> dict:
    """Arguments for st.metric: distance from the share price, blue above and red below (as in the charts)."""
    if not_meaningful:
        return {"delta": "not meaningful", "delta_color": "off", "delta_arrow": "off"}
    if value is None or value != value or not price or price != price:
        return {}
    up = value / price - 1
    return {"delta": f"{up:.1%} vs price", "delta_color": "blue" if up >= 0 else "red"}
