"""Plotly figures in the prospectus colours (one palette that reads on light and dark)."""
from __future__ import annotations

import math

import pandas as pd
import plotly.graph_objects as go

# One palette that reads on both the light and the dark theme (Streamlit's theme detection can lag a
# rerun behind a theme switch, so colours must not depend on it). Hues follow design-tokens.md; the navy
# is lifted one step so it keeps >= 3:1 contrast on the dark background too.
PALETTE = dict(muted="rgba(128,138,155,1)", strategy="#3A76BE", b1="#C08A2B", b2="#8A94A6", b3="#3F8A78",
               loss="#B4474A", ok="#237A52", grid="rgba(128,138,155,0.22)", paper="rgba(0,0,0,0)",
               assets=["#2E68A8", "#5B93C8", "#8DB6DA", "#3F8A78", "#C08A2B", "#D9B256"], cash="rgba(150,165,185,0.45)")
FONT = "Inter, -apple-system, Segoe UI, sans-serif"
# Chart TEXT (ticks, titles, end labels) in darker shades of the line colours: >= 4.5:1 on the white page (the
# default theme) and >= 3:1 on the dark one. One palette serves both themes, so both cannot reach 4.5:1.
TEXT = "#646E80"
INK = {"#C08A2B": "#8A6116", "#8A94A6": "#636D7C", "#3F8A78": "#357A66", "#2E8B62": "#237A52"}


def _ink(col: str) -> str:
    return INK.get(col, col)


def _layout(fig: go.Figure, p: dict, ytitle: str, height: int = 380, yfmt: str | None = None, log: bool = False):
    fig.update_layout(
        height=height, margin=dict(l=18, r=22, t=46, b=14),
        paper_bgcolor=p["paper"], plot_bgcolor=p["paper"],
        font=dict(family=FONT, size=12),
        hovermode="x unified",
        hoverlabel=dict(font=dict(family=FONT, size=12), bordercolor=p["grid"]),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0, bgcolor="rgba(0,0,0,0)",
                    entrywidth=168, entrywidthmode="pixels", font=dict(size=12), itemwidth=40),
    )
    fig.update_xaxes(showgrid=False, showline=True, linecolor=p["grid"], linewidth=1, ticks="outside",
                     tickcolor=p["grid"], ticklen=4, tickfont=dict(color=TEXT, size=11))
    fig.update_yaxes(title=dict(text=ytitle, font=dict(color=TEXT, size=11), standoff=8), showgrid=True,
                     gridcolor=p["grid"], griddash="dot", zeroline=False, tickformat=yfmt,
                     tickfont=dict(color=TEXT, size=11), type="log" if log else "linear")
    return fig


def cumulative(wealth: dict[str, pd.Series], styles: dict[str, dict], p: dict, log: bool = False) -> go.Figure:
    fig = go.Figure()
    for name, w in wealth.items():
        st = styles[name]
        fig.add_trace(go.Scatter(x=w.index, y=w.values, name=name, mode="lines",
                                 line=dict(color=st["color"], width=st.get("width", 2), dash=st.get("dash")),
                                 hovertemplate="%{y:.2f}"))
    # Factsheet-style end labels: each series' last value in its own colour, right of the line, nudged apart so
    # close values do not overlap (positions in axis units; a log axis takes log10 coordinates).
    tf = (lambda v: math.log10(v)) if log else (lambda v: v)
    lo = min(tf(w.min()) for w in wealth.values())
    hi = max(tf(w.max()) for w in wealth.values())
    gap = 0.085 * (hi - lo or 1)   # about one label height, also in the 340 px bull-market chart
    ends = sorted(((tf(w.iloc[-1]), w.iloc[-1], styles[n]["color"], w.index[-1]) for n, w in wealth.items()),
                  reverse=True)
    prev = None
    for y, v, col, x in ends:
        y = y if prev is None else min(y, prev - gap)
        prev = y
        fig.add_annotation(x=x, y=y, text=f"<b>{v:.2f}</b>", showarrow=False, xanchor="left", xshift=6,
                           font=dict(color=_ink(col), size=11))
    fig.add_hline(y=1.0, line=dict(color=p["muted"], width=1, dash="dot"))
    fig = _layout(fig, p, "Growth of 1 (start = 1.00)", log=log)
    fig.update_layout(margin=dict(r=58))
    if log:   # labelled ticks only (as in the notebook's F1), no unlabelled minor ticks such as "7 8 9 1 2"
        inside = lambda grid: [v for v in grid if 10 ** lo / 1.1 <= v <= 10 ** hi * 1.1]
        vals = inside((0.5, 0.75, 1, 1.5, 2, 3, 4, 6, 8, 12, 16))
        if len(vals) < 3:   # a short period: a finer grid, so the axis never has a single tick
            vals = inside((0.6, 0.7, 0.8, 0.9, 1, 1.1, 1.2, 1.3, 1.4, 1.5, 1.7, 2))
        fig.update_yaxes(tickvals=vals, ticktext=[f"{v:g}" for v in vals], minor=dict(showgrid=False))
    return fig


def drawdowns(dd: dict[str, pd.Series], styles: dict[str, dict], p: dict, target: float, ceiling: float,
              bands: list | None = None) -> go.Figure:
    """Fall from the previous high of every portfolio (notebook F2): the strategy filled, the client's target and
    ceiling as lines, the notebook's crisis windows shaded."""
    fig = go.Figure()
    for a, b, _lbl in bands or []:   # the windows are named in the caption above the chart (labels collided on phones)
        fig.add_vrect(x0=a, x1=b, fillcolor="rgba(192,138,43,0.09)", line_width=0, layer="below")
    for lvl, txt, col, dash in ((ceiling, "ceiling", p["loss"], "solid"), (target, "client target", p["ok"], "dash")):
        fig.add_trace(go.Scatter(x=[None], y=[None], name=f"{txt} -{lvl:.0%}", mode="lines", hoverinfo="skip",
                                 line=dict(color=col, width=1, dash=dash)))   # legend entry only, the line is an hline
    first = next(iter(dd))
    for name, s in reversed(list(dd.items())):
        st = styles[name]
        is_s = name == first
        fig.add_trace(go.Scatter(x=s.index, y=s.values, name=name, mode="lines",
                                 line=dict(color=st["color"], width=2.4 if is_s else 1.4, dash=st.get("dash")),
                                 fill="tozeroy" if is_s else None, fillcolor=_rgba(st["color"], 0.16) if is_s else None,
                                 hovertemplate="%{y:.1%}"))
    for lvl, txt, col, dash in ((target, "client target", p["ok"], "dash"), (ceiling, "ceiling", p["loss"], "solid")):
        fig.add_hline(y=-lvl, line=dict(color=col, width=1, dash=dash))   # named in the legend, not on the line
    fig = _layout(fig, p, "Fall from previous high", height=400, yfmt=".0%")
    floor = min(min(float(s.min()) for s in dd.values()), -ceiling) * 1.08
    fig.update_yaxes(range=[floor, -0.09 * floor])   # a strip above 0% keeps the lines clear of the legend
    fig.update_xaxes(type="date")   # the legend-only traces come first and would make plotly guess a numeric axis
    fig.update_layout(legend=dict(traceorder="reversed"), margin=dict(t=64))
    return fig


def weights_area(w: pd.DataFrame, names: dict[str, str], p: dict) -> go.Figure:
    fig = go.Figure()
    cols = [c for c in w.columns if c != "CASH"]
    for i, c in enumerate(cols):
        col = p["assets"][i % len(p["assets"])]
        fig.add_trace(go.Scatter(x=w.index, y=w[c], name=f"{c} · {names.get(c, c).split(' (')[0]}", stackgroup="one",
                                 mode="lines", line=dict(width=0, color=col, shape="hv"), fillcolor=col,
                                 hovertemplate="%{y:.0%}"))
    fig.add_trace(go.Scatter(x=w.index, y=w["CASH"], name="Cash", stackgroup="one", mode="lines",
                             line=dict(width=0, color=p["cash"], shape="hv"), fillcolor=p["cash"],
                             hovertemplate="%{y:.0%}"))
    fig = _layout(fig, p, "Share of portfolio held during the month", height=360, yfmt=".0%")
    fig.update_layout(showlegend=False, margin=dict(t=16))   # the page draws the legend in HTML below (wraps on phones)
    fig.update_yaxes(range=[0, 1.0001], showgrid=False)
    return fig


def cost_curve(grid: pd.DataFrame, chosen: float, breakevens: dict, styles: dict[str, dict], labels: dict[str, str],
               p: dict, ytitle: str = "Final value of 1 EUR invested", yfmt: str = ".2f") -> go.Figure:
    """Notebook F5 extended to 100 bps: the final value of 1 EUR for every portfolio when all pay the same cost
    per trade (B3 is one fund and never trades, so its line is flat)."""
    fig = go.Figure()
    for k in reversed(list(grid.columns)):
        st = styles[labels[k]]
        fig.add_trace(go.Scatter(x=grid.index, y=grid[k], name=labels[k], mode="lines",
                                 line=dict(color=st["color"], width=2.6 if k == "Strategy" else 1.6, dash=st.get("dash")),
                                 hovertemplate="%{y:" + yfmt + "}"))
    fig.add_vline(x=chosen, line=dict(color=p["muted"], width=1, dash="dot"),
                  annotation_text="your setting", annotation_position="top left", annotation_font_color=TEXT)
    for b, be in breakevens.items():   # cost at which the strategy's CAGR falls to that benchmark's (F5)
        if be is not None and be <= grid.index.max():
            col = styles[labels[b]]["color"]
            fig.add_vline(x=be, line=dict(color=col, width=1.2, dash="dash"),
                          annotation_text=f"breakeven vs {b}: {be:.0f} bps", annotation_position="bottom right",
                          annotation_font_color=_ink(col))
    fig = _layout(fig, p, ytitle, height=380, yfmt=yfmt)
    lo_, hi_ = float(grid.min().min()), float(grid.max().max())
    fig.update_yaxes(range=[lo_ - 0.05 * (hi_ - lo_), hi_ + 0.16 * (hi_ - lo_)])   # room for "your setting" on top
    fig.update_layout(legend=dict(traceorder="reversed"), margin=dict(t=64))
    fig.update_xaxes(title=dict(text="One-way trading cost (basis points)", font=dict(color=TEXT, size=12)))
    return fig


def annual_heatmap(annual: pd.DataFrame, labels: list[str], p: dict) -> go.Figure:
    """Calendar-year returns of every portfolio as a grid of colours: one row per year, one column per portfolio,
    green for gains and red for losses, the value in each cell (reads on a phone as well as on a desk)."""
    z = annual.to_numpy()
    lim = max(0.05, float(abs(z).max()))
    txt = [[f"{0.0 if abs(v) < 0.0005 else v:+.1%}" for v in row] for row in z]
    scale = [[0, "#9B3A40"], [0.5, "#EEF0F3"], [1, "#1F6B4A"]]   # opaque: reads the same on the light and dark theme
    ys = [str(y) for y in annual.index]
    fig = go.Figure(go.Heatmap(z=z, x=labels, y=ys, zmin=-lim, zmax=lim, colorscale=scale, text=txt, showscale=False,
                               xgap=3, ygap=3, hovertemplate="%{y}, %{x}: %{text}<extra></extra>"))
    # the value in each cell in white or navy, whichever contrasts more with that cell's colour
    for i in range(len(ys)):
        for j in range(len(labels)):
            lum = _lum(_mix(scale, 0.5 + 0.5 * max(-1.0, min(1.0, z[i][j] / lim))))
            white = (1.05 / (lum + 0.05)) >= ((lum + 0.05) / (_lum((20, 33, 61)) + 0.05))
            fig.add_annotation(x=j, y=i, text=txt[i][j], showarrow=False,   # category axes: positions are indices
                               font=dict(size=12, color="#FFFFFF" if white else "#14213D"))
    fig = _layout(fig, p, "", height=60 + 28 * len(annual))
    fig.update_layout(hovermode="closest", margin=dict(l=8, r=8, t=48, b=8))
    fig.update_xaxes(side="top", showline=False, ticks="", tickfont=dict(size=12, color=TEXT),
                     tickvals=list(labels), ticktext=[l.replace(" ", "<br>", 1) for l in labels])   # 2 lines
    fig.update_yaxes(autorange="reversed", showgrid=False, ticks="", type="category")
    return fig


def fan_chart(bands: dict, labels: dict, colors: dict, p: dict, lo: str, hi: str, initial: float) -> go.Figure:
    """Monte Carlo outcome ranges over time: outer band lo-hi, inner band p25-p75, median line."""
    fig = go.Figure()
    for k, (name, b) in enumerate(bands.items()):
        col = colors[name]
        x = b.index / 12.0
        if k == 0:   # the strategy: filled bands
            fig.add_trace(go.Scatter(x=x, y=b[hi], mode="lines", line=dict(width=0), showlegend=False, hoverinfo="skip"))
            fig.add_trace(go.Scatter(x=x, y=b[lo], mode="lines", line=dict(width=0), fill="tonexty",
                                     fillcolor=_rgba(col, 0.13), name=f"{labels[name]}: 10th to 90th pct.",
                                     hoverinfo="skip"))
            fig.add_trace(go.Scatter(x=x, y=b["p75"], mode="lines", line=dict(width=0), showlegend=False, hoverinfo="skip"))
            fig.add_trace(go.Scatter(x=x, y=b["p25"], mode="lines", line=dict(width=0), fill="tonexty",
                                     fillcolor=_rgba(col, 0.28), name=f"{labels[name]}: middle 50%", hoverinfo="skip"))
        else:        # the comparison: its 10th and 90th percentiles as dashed lines
            for q, show in ((hi, True), (lo, False)):
                fig.add_trace(go.Scatter(x=x, y=b[q], mode="lines", line=dict(color=col, width=1.2, dash="dash"),
                                         name=f"{labels[name]}: 10th and 90th pct.", legendgroup=name,
                                         showlegend=show, hovertemplate="%{y:,.0f}"))
        fig.add_trace(go.Scatter(x=x, y=b["p50"], mode="lines", name=f"{labels[name]}: median",
                                 line=dict(color=col, width=2.4), hovertemplate="%{y:,.0f}"))
    fig.add_hline(y=initial, line=dict(color=p["muted"], width=1, dash="dot"))
    fig = _layout(fig, p, "Value of the investment", height=380, yfmt=",.0f")
    fig.update_layout(legend=dict(entrywidth=0))   # each entry as wide as its own text: long names never overlap
    fig.update_yaxes(title=dict(standoff=16), automargin=True)   # the axis title clear of "25,000"
    fig.update_xaxes(title=dict(text="Years from today", font=dict(color=TEXT, size=12)), dtick=1)
    return fig


def _hex(c: str) -> tuple:
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def _mix(scale: list, f: float) -> tuple:
    """The RGB colour at position f of a colour scale, interpolated as plotly does."""
    for (a, ca), (b, cb) in zip(scale, scale[1:]):
        if f <= b:
            t = (f - a) / ((b - a) or 1)
            return tuple(x + (y - x) * t for x, y in zip(_hex(ca), _hex(cb)))
    return _hex(scale[-1][1])


def _lum(rgb: tuple) -> float:
    """WCAG relative luminance."""
    ch = [v / 255 for v in rgb]
    ch = [v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in ch]
    return 0.2126 * ch[0] + 0.7152 * ch[1] + 0.0722 * ch[2]


def _rgba(hex_color: str, alpha: float) -> str:
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r},{g},{b},{alpha})"


def rolling_lines(roll: pd.DataFrame, roll_b: pd.DataFrame, p: dict, bench: str, bcol: str) -> go.Figure:
    """Notebook F4: rolling 36-month Sharpe ratio of the strategy and of the benchmark, and the strategy's beta
    against it (fm_lean.rolling), one panel each."""
    from plotly.subplots import make_subplots
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.14,
                        subplot_titles=("Sharpe ratio, rolling 36 months", f"Beta vs {bench}, rolling 36 months"))
    fig.add_trace(go.Scatter(x=roll_b.index, y=roll_b["sharpe"], mode="lines", name=bench,
                             line=dict(color=bcol, width=1.5), hovertemplate="%{y:.2f}"), row=1, col=1)
    fig.add_trace(go.Scatter(x=roll.index, y=roll["sharpe"], mode="lines", name="Strategy",
                             line=dict(color=p["strategy"], width=2.4), hovertemplate="%{y:.2f}"), row=1, col=1)
    fig.add_trace(go.Scatter(x=roll.index, y=roll["beta"], mode="lines", name="Beta", showlegend=False,
                             line=dict(color=p["strategy"], width=2.4), fill="tozeroy",
                             fillcolor=_rgba(p["strategy"], 0.10), hovertemplate="%{y:.2f}"), row=2, col=1)
    fig.add_hline(y=0, line=dict(color=p["muted"], width=1, dash="dot"), row=1, col=1)
    fig.add_hline(y=1, line=dict(color=bcol, width=1, dash="dot"), row=2, col=1)
    fig = _layout(fig, p, "", height=480)
    fig.update_yaxes(range=[min(0.0, float(roll["beta"].min()) - 0.1), max(1.15, float(roll["beta"].max()) + 0.1)],
                     row=2, col=1)
    fig.update_annotations(font=dict(size=12, color=TEXT), x=0, xanchor="left")
    fig.update_layout(margin=dict(t=78), legend=dict(y=1.1, traceorder="reversed"))   # Strategy first
    return fig
