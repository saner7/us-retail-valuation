"""The HTML tables: values are escaped and shown unchanged, rows get the right emphasis."""

import pandas as pd

import ui


def test_table_shows_every_value_and_marks_rows():
    df = pd.DataFrame({"Year 1": ["1.00bn", "2.00bn"]}, index=["Debt", "Total"])
    html = ui.table_html(df, total=["Total"], sections={"Debt": "Balances"}, label="Debt table")
    assert "<td>1.00bn</td>" in html and "<td>2.00bn</td>" in html
    assert '<tr class="total"><th scope="row">Total</th>' in html
    assert html.index("Balances") < html.index(">Debt<")
    assert 'aria-label="Debt table"' in html


def test_table_escapes_text_and_only_links_https():
    # uploaded precedent files end up in this table
    df = pd.DataFrame({"Name": ["<script>x</script>"] * 2, "Source": ["javascript:alert(1)", 'https://a.b/?q="x"']})
    html = ui.table_html(df, index=False, text=["Name"], links=["Source"])
    assert "<script>" not in html and "javascript:" not in html
    assert 'href="https://a.b/?q=&quot;x&quot;"' in html


def test_vs_price_color_follows_the_sign():
    assert ui.vs_price(110.0, 100.0) == {"delta": "10.0% vs price", "delta_color": "blue"}
    assert ui.vs_price(90.0, 100.0)["delta_color"] == "red"
    assert ui.vs_price(float("nan"), 100.0) == {}
