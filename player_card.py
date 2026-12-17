
import base64
import io
import json
import math
import re
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from PIL import Image
from matplotlib.figure import Figure
from matplotlib.patches import FancyBboxPatch, Polygon, Rectangle, Arc, Circle
from matplotlib.offsetbox import OffsetImage, AnnotationBbox

from translations import t, col_label


def _safe_float(val, default=0.0):
    try:
        return float(val) if pd.notna(val) else default
    except (TypeError, ValueError):
        return default


def _compute_percentile(series, val, higher_is_better=True):
    s = pd.to_numeric(series, errors="coerce").dropna()
    v = _safe_float(val, default=float("nan"))
    if s.empty or pd.isna(v):
        return 50
    if higher_is_better:
        p = ((s < v).sum() + 0.5 * (s == v).sum()) / len(s) * 100.0
    else:
        p = ((s > v).sum() + 0.5 * (s == v).sum()) / len(s) * 100.0
    return max(0, min(99, int(round(p))))


def _trend_arrow(p_now, p_prev, threshold=12):
    if p_now is None or p_prev is None:
        return "", 0, None
    diff = int(p_now) - int(p_prev)
    if diff >= threshold:
        return "up", diff, int(p_prev)
    if diff <= -threshold:
        return "down", diff, int(p_prev)
    return "", diff, int(p_prev)


def _trend_html(p_now, trend, diff, p_prev):
    if trend == "up":
        tip = f"P{p_prev} → P{p_now} ({diff:+d})"
        return f'<span title="{tip}" style="color:#1e8449; font-weight:900; font-size:12px; margin-left:3px; cursor:help;">&#9650;</span>'
    if trend == "down":
        tip = f"P{p_prev} → P{p_now} ({diff:+d})"
        return f'<span title="{tip}" style="color:#c0392b; font-weight:900; font-size:12px; margin-left:3px; cursor:help;">&#9660;</span>'
    return ""


def _draw_pdf_trend(ax, x, y, trend, ms=4.6):
    if trend == "up":
        ax.plot([x], [y], marker="^", color="#1e8449", markersize=ms, markeredgewidth=0, zorder=10)
    elif trend == "down":
        ax.plot([x], [y], marker="v", color="#c0392b", markersize=ms, markeredgewidth=0, zorder=10)


def _pctl_color(pctl):
    if pctl is None:
        return "#95a5a6"
    if pctl >= 80:
        return "#2e8b57"
    if pctl >= 60:
        return "#7ab344"
    if pctl >= 40:
        return "#d9a426"
    if pctl >= 20:
        return "#e67e22"
    return "#d9534f"

def _pctl_txt(pctl):
    return f"P{pctl}" if pctl is not None else "—"

def _zone_fill_color(efg, lg_efg, fga):
    if fga <= 0:
        return "rgba(225, 225, 225, 0.55)"
    diff = efg - lg_efg
    if diff >= 0.08:
        return "rgba(46, 139, 87, 0.68)"
    if diff >= 0.02:
        return "rgba(122, 179, 68, 0.58)"
    if diff >= -0.02:
        return "rgba(235, 195, 60, 0.55)"
    if diff >= -0.08:
        return "rgba(230, 126, 34, 0.58)"
    return "rgba(217, 83, 79, 0.65)"


def _zone_bar_color(efg, lg_efg, fga):
    if fga <= 0:
        return "#bdc3c7"
    diff = efg - lg_efg
    if diff >= 0.08:
        return "#2e8b57"
    if diff >= 0.02:
        return "#7ab344"
    if diff >= -0.02:
        return "#d9a426"
    if diff >= -0.08:
        return "#e67e22"
    return "#d9534f"


def _svg_arc_path(cx, cy, r, start_angle, end_angle, n=40, clamp_y0=False):
    pts = []
    for i in range(n + 1):
        a = start_angle + (end_angle - start_angle) * (i / n)
        x = cx + r * math.cos(a)
        y = cy + r * math.sin(a)
        if clamp_y0:
            y = max(0.0, y)
        pts.append((x, y))
    return pts


def _pts_to_svg(pts):
    cmd = f"M {pts[0][0]:.3f},{pts[0][1]:.3f} "
    cmd += " ".join(f"L {x:.3f},{y:.3f}" for x, y in pts[1:])
    return cmd + " Z"


def build_fiba_court_figure(zone_stats):
    fig = go.Figure()

    r_3pt = 6.75
    y_hoop = 1.575
    x_corner = 6.60
    theta_r = math.acos(x_corner / r_3pt)
    theta_l = math.pi - theta_r
    y_trans = y_hoop + r_3pt * math.sin(theta_r)

    arc_3pt = _svg_arc_path(0.0, y_hoop, r_3pt, theta_l, theta_r, n=48)
    arc_line_3pt = (
        f"M {-x_corner:.3f},0 L {-x_corner:.3f},{y_trans:.3f} "
        + " ".join(f"L {x:.3f},{y:.3f}" for x, y in arc_3pt)
        + f" L {x_corner:.3f},0"
    )

    mid_pts = [(-x_corner, 0.0), (-x_corner, y_trans)] + arc_3pt + [(x_corner, y_trans), (x_corner, 0.0)]
    rim_pts = _svg_arc_path(0.0, y_hoop, 1.65, 0.0, 2 * math.pi, n=40, clamp_y0=True)
    ft_arc = _svg_arc_path(0.0, 5.80, 1.80, 0.0, math.pi, n=36)
    ft_arc_svg = f"M {ft_arc[0][0]:.3f},{ft_arc[0][1]:.3f} " + " ".join(f"L {x:.3f},{y:.3f}" for x, y in ft_arc[1:])
    ra_arc = _svg_arc_path(0.0, y_hoop, 1.25, 0.0, math.pi, n=28)
    ra_arc_svg = f"M {ra_arc[0][0]:.3f},{ra_arc[0][1]:.3f} " + " ".join(f"L {x:.3f},{y:.3f}" for x, y in ra_arc[1:])
    hoop_pts = _svg_arc_path(0.0, y_hoop, 0.225, 0.0, 2 * math.pi, n=24)

    z_rim = zone_stats["Rim"]
    z_paint = zone_stats["Paint"]
    z_mr = zone_stats["Mid-Range"]
    z_cor3 = zone_stats["Corner 3"]
    z_atb3 = zone_stats["Above Break 3"]

    shapes = [
        dict(type="rect", x0=-7.5, y0=0.0, x1=7.5, y1=11.5, fillcolor=z_atb3["fill"], line=dict(width=0), layer="below"),
        dict(type="rect", x0=-7.5, y0=0.0, x1=-x_corner, y1=y_trans, fillcolor=z_cor3["fill"], line=dict(width=0), layer="below"),
        dict(type="rect", x0=x_corner, y0=0.0, x1=7.5, y1=y_trans, fillcolor=z_cor3["fill"], line=dict(width=0), layer="below"),
        dict(type="path", path=_pts_to_svg(mid_pts), fillcolor="#faf8f5", line=dict(width=0), layer="below"),
        dict(type="path", path=_pts_to_svg(mid_pts), fillcolor=z_mr["fill"], line=dict(width=0), layer="below"),
        dict(type="rect", x0=-2.45, y0=0.0, x1=2.45, y1=5.80, fillcolor="#faf8f5", line=dict(width=0), layer="below"),
        dict(type="rect", x0=-2.45, y0=0.0, x1=2.45, y1=5.80, fillcolor=z_paint["fill"], line=dict(width=0), layer="below"),
        dict(type="path", path=_pts_to_svg(rim_pts), fillcolor="#faf8f5", line=dict(width=0), layer="below"),
        dict(type="path", path=_pts_to_svg(rim_pts), fillcolor=z_rim["fill"], line=dict(width=0), layer="below"),
        dict(type="rect", x0=-7.5, y0=0.0, x1=7.5, y1=11.5, line=dict(color="#1e2130", width=2), fillcolor="rgba(0,0,0,0)"),
        dict(type="rect", x0=-2.45, y0=0.0, x1=2.45, y1=5.80, line=dict(color="#1e2130", width=1.8), fillcolor="rgba(0,0,0,0)"),
        dict(type="path", path=ft_arc_svg, line=dict(color="#1e2130", width=1.6), fillcolor="rgba(0,0,0,0)"),
        dict(type="path", path=arc_line_3pt, line=dict(color="#1e2130", width=2), fillcolor="rgba(0,0,0,0)"),
        dict(type="path", path=ra_arc_svg, line=dict(color="#1e2130", width=1.4), fillcolor="rgba(0,0,0,0)"),
        dict(type="line", x0=-0.9, y0=1.20, x1=0.9, y1=1.20, line=dict(color="#1e2130", width=2.5)),
        dict(type="path", path=_pts_to_svg(hoop_pts), line=dict(color="#e66c2c", width=2), fillcolor="rgba(0,0,0,0)"),
    ]

    def _pill_label(x, y, title, z):
        pct_txt = f"{z['efg']:.0%}" if z["fga"] > 0 else "-"
        sub_txt = f"{z['fgm']}/{z['fga']}" if z["fga"] > 0 else "0/0"
        return dict(
            x=x, y=y,
            text=f"<b>{title} {pct_txt}</b><br><span style='font-size:10px'>{sub_txt}</span>",
            showarrow=False,
            font=dict(size=11, color="#1e2130"),
            bgcolor="rgba(255, 255, 255, 0.90)",
            bordercolor="rgba(30, 33, 48, 0.35)",
            borderwidth=1,
            borderpad=3,
        )

    annotations = [
        _pill_label(0.0, 2.25, t("zone_rim").upper(), z_rim),
        _pill_label(0.0, 4.65, t("zone_paint").upper(), z_paint),
        _pill_label(0.0, 6.95, t("zone_mr").upper(), z_mr),
        _pill_label(0.0, 9.85, t("zone_atb3").upper(), z_atb3),
        dict(
            x=-7.05, y=1.50,
            text=f"<b>C3 {z_cor3['efg']:.0%}</b>" if z_cor3["fga"] > 0 else "<b>C3 -</b>",
            showarrow=False, textangle=-90,
            font=dict(size=10, color="#1e2130"),
            bgcolor="rgba(255, 255, 255, 0.90)",
            bordercolor="rgba(30, 33, 48, 0.35)",
            borderwidth=1, borderpad=2,
        ),
        dict(
            x=7.05, y=1.50,
            text=f"<b>{z_cor3['fgm']}/{z_cor3['fga']}</b>",
            showarrow=False, textangle=90,
            font=dict(size=10, color="#1e2130"),
            bgcolor="rgba(255, 255, 255, 0.90)",
            bordercolor="rgba(30, 33, 48, 0.35)",
            borderwidth=1, borderpad=2,
        ),
    ]

    fig.update_layout(
        shapes=shapes,
        annotations=annotations,
        xaxis=dict(range=[-7.6, 7.6], visible=False, fixedrange=True),
        yaxis=dict(range=[-0.1, 11.6], visible=False, scaleanchor="x", scaleratio=1, fixedrange=True),
        margin=dict(l=4, r=4, t=4, b=4),
        height=430,
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
    )
    return fig


def build_percentile_radar(axes_labels, player_pctls):
    closed_labels = axes_labels + [axes_labels[0]]
    closed_vals = player_pctls + [player_pctls[0]]
    median_vals = [50] * len(closed_labels)

    fig = go.Figure()

    fig.add_trace(go.Scatterpolar(
        r=median_vals,
        theta=closed_labels,
        name=t("pc_lg_median"),
        line=dict(color="#2b7a78", width=2, dash="solid"),
        fillcolor="rgba(43, 122, 120, 0.12)",
        fill="toself",
        hoverinfo="skip",
    ))

    fig.add_trace(go.Scatterpolar(
        r=closed_vals,
        theta=closed_labels,
        name=t("pc_player_pctl"),
        line=dict(color="#e66c2c", width=2.8),
        fillcolor="rgba(230, 108, 44, 0.30)",
        fill="toself",
        marker=dict(size=6, color="#e66c2c"),
        hovertemplate="%{theta}: <b>P%{r}</b><extra></extra>",
    ))

    fig.update_layout(
        polar=dict(
            radialaxis=dict(
                visible=True,
                range=[0, 100],
                tickvals=[25, 50, 75, 100],
                ticktext=["25", "50", "75", "100"],
                tickfont=dict(size=10, color="#7f8c8d"),
                gridcolor="#e5e0d8",
            ),
            angularaxis=dict(
                tickfont=dict(size=11, color="#1e2130", weight="bold"),
                rotation=90,
                direction="clockwise",
            ),
            bgcolor="#faf8f5",
        ),
        legend=dict(orientation="h", yanchor="bottom", y=1.06, xanchor="center", x=0.5, font=dict(size=11)),
        margin=dict(l=55, r=55, t=45, b=30),
        height=430,
        paper_bgcolor="rgba(0,0,0,0)",
    )
    return fig


def render_reliability_expander(gp, is_team=True):
    unit = t("rel_unit_sg") if gp == 1 else t("rel_unit_pl")
    unit_pl = t("rel_unit_pl").lower()
    sample_lbl = f"{gp} {unit}"
    with st.expander(t("rel_expander_title", sample=sample_lbl), expanded=False):
        if gp < 7:
            st.warning(t("rel_verdict_low", sample=sample_lbl))
        elif gp < 15:
            st.info(t("rel_verdict_mid", sample=sample_lbl))
        else:
            st.success(t("rel_verdict_high", sample=sample_lbl))

        st.markdown(t("rel_arrow_note"))

        if is_team:
            rows = [
                (t("rel_m_pace"), 7, 16, "style"),
                (t("rel_m_3par"), 7, 17, "style"),
                (t("rel_m_tov"), 10, 18, "mixed"),
                (t("rel_m_np"), 10, 25, "shooting"),
                (t("rel_m_ftr"), 11, 18, "mixed"),
                (t("rel_m_efg"), 12, 24, "shooting"),
                (t("rel_m_orb"), 16, 23, "mixed"),
                (t("rel_m_drb"), 17, 26, "mixed"),
                (t("rel_m_ft_pct"), 18, 25, "shooting"),
                (t("rel_m_3p_pct"), 21, 28, "shooting"),
            ]
        else:
            rows = [
                (t("rel_m_usg"), 6, 14, "style"),
                (t("rel_m_3par"), 7, 17, "style"),
                (t("rel_m_tov"), 10, 18, "mixed"),
                (t("rel_m_np"), 10, 25, "shooting"),
                (t("rel_m_ftr"), 11, 18, "mixed"),
                (t("rel_m_efg"), 12, 24, "shooting"),
                (t("rel_m_orb"), 16, 23, "mixed"),
                (t("rel_m_drb"), 17, 26, "mixed"),
                (t("rel_m_ft_pct"), 18, 25, "shooting"),
                (t("rel_m_3p_pct"), 21, 28, "shooting"),
            ]

        cat_colors = {
            "style": ("#e65100", "rgba(230, 81, 0, 0.25)", t("rel_cat_style")),
            "mixed": ("#f4a261", "rgba(244, 162, 97, 0.28)", t("rel_cat_mixed")),
            "shooting": ("#a6a69d", "rgba(166, 166, 157, 0.28)", t("rel_cat_shooting")),
        }

        fig = go.Figure()
        shown_cats = set()

        for cat_key, (c_dark, c_light, c_lbl) in cat_colors.items():
            cat_rows = [r for r in rows if r[3] == cat_key]
            if not cat_rows:
                continue
            y_c = [r[0] for r in cat_rows]
            x65 = [r[1] for r in cat_rows]
            x_diff = [r[2] - r[1] for r in cat_rows]

            fig.add_trace(go.Bar(
                y=y_c, x=x65, orientation="h", name=c_lbl,
                marker_color=c_dark, legendgroup=cat_key,
                showlegend=(cat_key not in shown_cats),
                hovertemplate=f"%{{y}}<br>65%: %{{x}} {unit_pl}<extra></extra>",
            ))
            fig.add_trace(go.Bar(
                y=y_c, x=x_diff, orientation="h", name=c_lbl,
                marker_color=c_light, legendgroup=cat_key,
                showlegend=False,
                customdata=[r[2] for r in cat_rows],
                hovertemplate=f"%{{y}}<br>85%: %{{customdata}} {unit_pl}<extra></extra>",
            ))
            shown_cats.add(cat_key)

        fig.add_trace(go.Scatter(
            y=[r[0] for r in rows],
            x=[r[2] + 0.6 for r in rows],
            mode="text",
            text=[f"<b>{r[1]}</b> <span style='color:#888'>· {r[2]}</span>" for r in rows],
            textposition="middle right",
            textfont=dict(size=11, color="#1e2130"),
            showlegend=False,
            hoverinfo="skip",
        ))

        fig.add_vline(
            x=gp, line_dash="dash", line_color="#1e2130", line_width=1.8,
            annotation_text=f"<b>{sample_lbl}</b>", annotation_position="top",
        )

        x_max = max(35, gp + 5)
        fig.update_layout(
            barmode="stack",
            title=dict(text=f"<b>{t('rel_chart_title')}</b><br><span style='font-size:11px;color:#666'>{t('rel_chart_sub', sample=sample_lbl)}</span>", x=0.0, font=dict(size=14)),
            yaxis=dict(categoryorder="array", categoryarray=[r[0] for r in rows][::-1], showgrid=False),
            xaxis=dict(range=[0, x_max], tickvals=[0, 10, 20, 30], ticktext=["0", "10", "20", "30"], showgrid=True, gridcolor="#eee"),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1.0),
            height=410,
            margin=dict(l=180, r=65, t=75, b=35),
            plot_bgcolor="white",
            paper_bgcolor="white",
        )
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})


def build_player_figure(d):
    lbl = d["labels"]

    fig = Figure(figsize=(11.0, 14.2), dpi=150, facecolor="#f4f1ea")
    ax = fig.add_axes([0.0, 0.0, 1.0, 1.0])
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")

    def _card(x, y, w, h, fc="#faf8f5", ec="#ded8cc", lw=1.0):
        p = FancyBboxPatch(
            (x, y), w, h,
            boxstyle="round,pad=0.3,rounding_size=1.0",
            facecolor=fc, edgecolor=ec, linewidth=lw,
        )
        ax.add_patch(p)

    def _pill(x, y, txt, bg, fg="white", fs=7.5, ha="center"):
        ax.text(
            x, y, txt, color=fg, fontsize=fs, fontweight="bold",
            ha=ha, va="center",
            bbox=dict(boxstyle="round,pad=0.28", facecolor=bg, edgecolor="none"),
        )

    # --- 1. CAPÇALERA ---
    _card(2.5, 86.2, 95.0, 11.4, fc="#faf8f5")
    _pill(4.2, 95.2, f"{d['league'].upper()} {d['season']}", "#e66c2c", fs=8.0, ha="left")
    ax.text(17.5, 95.2, lbl["pc_badge"], color="#7f8c8d", fontsize=8.0, fontweight="bold", va="center")
    if lbl.get("filter_tag"):
        _pill(31.5, 95.2, lbl["filter_tag"], "#1e2130", fs=7.5, ha="left")
    ax.text(
        4.2, 92.0, d["player"], color="white", fontsize=17, fontweight="bold", va="center",
        bbox=dict(boxstyle="square,pad=0.35", facecolor="#1e2130", edgecolor="none"),
    )
    ax.text(
        4.2, 88.9, f"{d['team']}  ·  {d['gp']} {lbl['pc_games']}  ·  {d['mpg']:.1f} {lbl['pc_mpg']}",
        color="#4a5568", fontsize=9.5, fontweight="bold", va="center",
    )

    tx = 4.2
    for tg in d["tags"]:
        _pill(tx, 87.0, tg, "#2b7a78", fs=7.2, ha="left")
        tx += max(11.0, len(tg) * 0.95 + 2.5)

    if d.get("team_logo"):
        try:
            b64_data = d["team_logo"].split(",", 1)[-1]
            img = Image.open(io.BytesIO(base64.b64decode(b64_data))).convert("RGBA")
            im_box = OffsetImage(img, zoom=min(68.0 / max(img.size), 0.85))
            ab = AnnotationBbox(im_box, (92.0, 91.9), frameon=False)
            ax.add_artist(ab)
        except Exception:
            pass

    # --- 2. COLUMNA ESQUERRA: PISTA FIBA + BARRES + SPLITS ---
    _card(2.5, 33.0, 46.2, 51.5, fc="#ffffff")
    ax.text(4.0, 82.8, lbl["pc_where_shoots"], color="#1e2130", fontsize=10.0, fontweight="bold", va="center")
    ax.text(4.0, 81.1, lbl["pc_court_sub"], color="#7f8c8d", fontsize=7.0, va="center")

    ax_c = fig.add_axes([0.042, 0.515, 0.425, 0.278])
    ax_c.set_xlim(-7.6, 7.6)
    ax_c.set_ylim(-0.1, 11.6)
    ax_c.set_aspect("equal")
    ax_c.axis("off")

    r_3pt, y_hoop, x_cor = 6.75, 1.575, 6.60
    theta_r = math.acos(x_cor / r_3pt)
    theta_l = math.pi - theta_r
    y_trans = y_hoop + r_3pt * math.sin(theta_r)
    arc_3 = _svg_arc_path(0.0, y_hoop, r_3pt, theta_l, theta_r, n=48)
    mid_poly = [(-x_cor, 0.0), (-x_cor, y_trans)] + arc_3 + [(x_cor, y_trans), (x_cor, 0.0)]
    rim_poly = _svg_arc_path(0.0, y_hoop, 1.65, 0.0, 2 * math.pi, n=40, clamp_y0=True)

    z_map = {z["key"]: z for z in d["zone_list"]}
    ax_c.add_patch(Rectangle((-7.5, 0.0), 15.0, 11.5, facecolor=z_map["Above Break 3"]["fill_rgba"], edgecolor="none", zorder=1))
    ax_c.add_patch(Rectangle((-7.5, 0.0), 0.90, y_trans, facecolor=z_map["Corner 3"]["fill_rgba"], edgecolor="none", zorder=2))
    ax_c.add_patch(Rectangle((x_cor, 0.0), 0.90, y_trans, facecolor=z_map["Corner 3"]["fill_rgba"], edgecolor="none", zorder=2))
    ax_c.add_patch(Polygon(mid_poly, closed=True, facecolor="#faf8f5", edgecolor="none", zorder=3))
    ax_c.add_patch(Polygon(mid_poly, closed=True, facecolor=z_map["Mid-Range"]["fill_rgba"], edgecolor="none", zorder=3))
    ax_c.add_patch(Rectangle((-2.45, 0.0), 4.90, 5.80, facecolor="#faf8f5", edgecolor="none", zorder=4))
    ax_c.add_patch(Rectangle((-2.45, 0.0), 4.90, 5.80, facecolor=z_map["Paint"]["fill_rgba"], edgecolor="none", zorder=4))
    ax_c.add_patch(Polygon(rim_poly, closed=True, facecolor="#faf8f5", edgecolor="none", zorder=5))
    ax_c.add_patch(Polygon(rim_poly, closed=True, facecolor=z_map["Rim"]["fill_rgba"], edgecolor="none", zorder=5))

    ax_c.add_patch(Rectangle((-7.5, 0.0), 15.0, 11.5, facecolor="none", edgecolor="#1e2130", lw=1.4, zorder=6))
    ax_c.add_patch(Rectangle((-2.45, 0.0), 4.90, 5.80, facecolor="none", edgecolor="#1e2130", lw=1.2, zorder=6))
    ax_c.add_patch(Arc((0.0, 5.80), 3.60, 3.60, theta1=0, theta2=180, edgecolor="#1e2130", lw=1.1, zorder=6))
    ax_c.add_patch(Arc((0.0, y_hoop), 2 * r_3pt, 2 * r_3pt, theta1=math.degrees(theta_r), theta2=math.degrees(theta_l), edgecolor="#1e2130", lw=1.4, zorder=6))
    ax_c.plot([-x_cor, -x_cor], [0.0, y_trans], color="#1e2130", lw=1.4, zorder=6)
    ax_c.plot([x_cor, x_cor], [0.0, y_trans], color="#1e2130", lw=1.4, zorder=6)
    ax_c.add_patch(Arc((0.0, y_hoop), 2.50, 2.50, theta1=0, theta2=180, edgecolor="#1e2130", lw=1.0, zorder=6))
    ax_c.plot([-0.9, 0.9], [1.20, 1.20], color="#1e2130", lw=1.8, zorder=6)
    ax_c.add_patch(Circle((0.0, y_hoop), 0.225, facecolor="none", edgecolor="#e66c2c", lw=1.5, zorder=7))

    def _c_lbl(cx, cy, z_title, z):
        pct_t = f"{z['efg']:.0%}" if z["fga"] > 0 else "-"
        ax_c.text(
            cx, cy, f"{z_title} {pct_t}\n{z['fgm']}/{z['fga']}",
            ha="center", va="center", fontsize=7.0, fontweight="bold", color="#1e2130", zorder=8,
            bbox=dict(boxstyle="round,pad=0.22", facecolor="white", alpha=0.90, edgecolor="#999999", lw=0.6),
        )

    _c_lbl(0.0, 2.25, lbl["zone_rim"].upper(), z_map["Rim"])
    _c_lbl(0.0, 4.65, lbl["zone_paint"].upper(), z_map["Paint"])
    _c_lbl(0.0, 6.95, lbl["zone_mr"].upper(), z_map["Mid-Range"])
    _c_lbl(0.0, 9.85, lbl["zone_atb3"].upper(), z_map["Above Break 3"])
    c3 = z_map["Corner 3"]
    ax_c.text(
        -7.05, 1.50, f"C3 {c3['efg']:.0%}" if c3["fga"] > 0 else "C3 -",
        ha="center", va="center", rotation=90, fontsize=6.5, fontweight="bold", color="#1e2130", zorder=8,
        bbox=dict(boxstyle="round,pad=0.18", facecolor="white", alpha=0.90, edgecolor="#999999", lw=0.6),
    )
    ax_c.text(
        7.05, 1.50, f"{c3['fgm']}/{c3['fga']}",
        ha="center", va="center", rotation=-90, fontsize=6.5, fontweight="bold", color="#1e2130", zorder=8,
        bbox=dict(boxstyle="round,pad=0.18", facecolor="white", alpha=0.90, edgecolor="#999999", lw=0.6),
    )

    _card(3.7, 34.0, 43.8, 16.5, fc="#faf8f5", ec="#e6e0d4", lw=0.8)
    ax.text(4.5, 49.3, lbl["pc_zone"], color="#7f8c8d", fontsize=7.0, fontweight="bold", va="center")
    ax.text(15.5, 49.3, lbl["pc_share_shots"], color="#7f8c8d", fontsize=7.0, fontweight="bold", va="center")
    ax.text(46.5, 49.3, lbl["pc_efg_rank"], color="#7f8c8d", fontsize=7.0, fontweight="bold", va="center", ha="right")
    ax.plot([4.3, 46.8], [48.3, 48.3], color="#d9d2c5", lw=0.8)

    for idx, z in enumerate(d["zone_list"]):
        zy = 46.3 - idx * 2.75
        ax.text(4.5, zy, z["label"], color="#1e2130", fontsize=7.6, fontweight="bold", va="center")
        ax.add_patch(Rectangle((15.5, zy - 0.55), 11.5, 1.1, facecolor="#ece7de", edgecolor="none"))
        bw = max(0.3, min(11.5, z["share"] * 11.5 * 1.35)) if z["share"] > 0 else 0
        if bw > 0:
            ax.add_patch(Rectangle((15.5, zy - 0.55), bw, 1.1, facecolor=z["bar"], edgecolor="none"))
        ax.text(27.5, zy, f"{z['share']:.0%}", color="#555", fontsize=7.2, fontweight="bold", va="center")
        efg_t = f"{z['efg']:.0%}" if z["fga"] > 0 else "-"
        pps_t = f"{2.0 * z['efg']:.2f}" if z["fga"] > 0 else "-"
        ax.text(43.3, zy, f"{efg_t} · {pps_t}  {z['fgm']}/{z['fga']}", color="#1e2130", fontsize=7.0, fontweight="bold", va="center", ha="right")
        _pill(46.4, zy, _pctl_txt(z["pctl"]), _pctl_color(z["pctl"]), fs=6.8, ha="right")

    # Splits 2P / 3P / FT
    _card(2.5, 4.0, 46.2, 27.3, fc="#ffffff")
    ax.text(4.0, 29.6, lbl["pc_shooting_splits"], color="#1e2130", fontsize=10.0, fontweight="bold", va="center")
    _card(3.7, 5.2, 43.8, 22.8, fc="#faf8f5", ec="#e6e0d4", lw=0.8)

    for idx, sp in enumerate(d["splits_data"]):
        sy = 24.0 - idx * 7.5
        ax.text(5.0, sy, sp["lbl"], color="#555", fontsize=11.0, fontweight="bold", va="center")
        ax.text(9.5, sy, f"{sp['pct']:.0%}", color="#1e2130", fontsize=14.0, fontweight="bold", va="center")
        ax.text(17.5, sy, f"{sp['att_g']:.1f} {lbl['pc_att_game']} ({sp['m']}/{sp['a']})", color="#333", fontsize=8.5, fontweight="bold", va="center")
        ax.text(41.8, sy + 1.4, lbl["pc_efficiency"], color="#777", fontsize=6.8, va="center", ha="right")
        _pill(45.5, sy + 1.4, _pctl_txt(sp["p_eff"]), _pctl_color(sp["p_eff"]), fs=6.8, ha="right")
        _draw_pdf_trend(ax, 46.5, sy + 1.4, sp.get("tr_eff", ""))
        ax.text(41.8, sy - 1.4, lbl["pc_volume"], color="#777", fontsize=6.8, va="center", ha="right")
        _pill(45.5, sy - 1.4, _pctl_txt(sp["p_vol"]), _pctl_color(sp["p_vol"]), fs=6.8, ha="right")
        _draw_pdf_trend(ax, 46.5, sy - 1.4, sp.get("tr_vol", ""))
        if idx < 2:
            ax.plot([4.3, 46.8], [sy - 3.7, sy - 3.7], color="#ece7de", lw=0.8)

    # --- 3. COLUMNA DRETA: RADAR + NET POINTS + AVANÇADES ---
    _card(51.3, 56.5, 46.2, 28.0, fc="#ffffff")
    ax.text(52.8, 82.8, lbl["pc_radar_title"], color="#1e2130", fontsize=10.0, fontweight="bold", va="center")
    ax.text(52.8, 81.1, lbl["pc_radar_sub"], color="#7f8c8d", fontsize=7.0, va="center")

    ax_r = fig.add_axes([0.565, 0.599, 0.36, 0.172], projection="polar", facecolor="#faf8f5")
    n_ax = len(d["radar_labels"])
    angles = [2 * math.pi * i / n_ax for i in range(n_ax)]
    angles_c = angles + [angles[0]]
    pctls_c = d["radar_pctls"] + [d["radar_pctls"][0]]
    med_c = [50] * len(angles_c)

    ax_r.set_theta_offset(math.pi / 2)
    ax_r.set_theta_direction(-1)
    ax_r.plot(angles_c, med_c, color="#2b7a78", lw=1.5)
    ax_r.fill(angles_c, med_c, color="#2b7a78", alpha=0.12)
    ax_r.plot(angles_c, pctls_c, color="#e66c2c", lw=2.2)
    ax_r.fill(angles_c, pctls_c, color="#e66c2c", alpha=0.28)
    ax_r.scatter(angles, d["radar_pctls"], color="#e66c2c", s=22, zorder=5)
    ax_r.set_ylim(0, 100)
    ax_r.set_yticks([25, 50, 75, 100])
    ax_r.set_yticklabels(["25", "50", "75", "100"], fontsize=6.5, color="#7f8c8d")
    ax_r.set_rlabel_position(22.5)
    ax_r.set_xticks(angles)
    ax_r.set_xticklabels([])
    ax_r.spines["polar"].set_color("#c9c2b4")
    ax_r.spines["polar"].set_linewidth(1.1)
    ax_r.grid(color="#e5e0d8", lw=0.7)

    for ang, r_lbl in zip(angles, d["radar_labels"]):
        x_dir = math.sin(ang)
        y_dir = math.cos(ang)
        ha = "center" if abs(x_dir) < 0.2 else ("left" if x_dir > 0 else "right")
        va = "center" if abs(y_dir) < 0.2 else ("bottom" if y_dir > 0 else "top")
        r_pos = 109 if abs(x_dir) > 0.9 else 107
        ax_r.text(ang, r_pos, r_lbl, ha=ha, va=va, fontsize=7.5, fontweight="bold", color="#1e2130", clip_on=False)

    # Net Points
    _card(51.3, 33.0, 46.2, 22.0, fc="#ffffff")
    ax.text(52.8, 53.3, lbl["pc_np_title"], color="#1e2130", fontsize=10.0, fontweight="bold", va="center")
    if not d["np_data"]:
        ax.text(74.4, 43.0, lbl["pc_no_np_data"], color="#555", fontsize=8.5, ha="center", va="center")
    else:
        npd = d["np_data"]
        top_boxes = [
            ("Total NP", npd["tot_np"], npd["p_np_tot"], npd.get("tr_tot", "")),
            (lbl["off_np_lbl"], npd["off_np"], npd["p_off_np"], npd.get("tr_off", "")),
            (lbl["def_np_lbl"], npd["def_np"], npd["p_def_np"], npd.get("tr_def", "")),
        ]
        for idx, (b_lbl, b_val, b_p, b_tr) in enumerate(top_boxes):
            bx = 52.8 + idx * 14.8
            _card(bx, 47.0, 13.6, 4.6, fc="#faf8f5", ec="#e6e0d4", lw=0.7)
            ax.text(bx + 0.9, 50.4, b_lbl, color="#7f8c8d", fontsize=7.0, fontweight="bold", va="center")
            ax.text(bx + 0.9, 48.3, f"{b_val:+.2f}", color="#1e2130", fontsize=10.2, fontweight="bold", va="center")
            _pill(bx + 11.8, 48.3, f"P{b_p}", _pctl_color(b_p), fs=6.4, ha="right")
            _draw_pdf_trend(ax, bx + 12.7, 48.3, b_tr, ms=4.2)

        _card(52.5, 34.0, 43.8, 12.2, fc="#faf8f5", ec="#e6e0d4", lw=0.8)
        for idx, (f_lbl, f_val, f_pctl, f_tr) in enumerate(npd["factors"]):
            fy = 44.3 - idx * 2.35
            fc_bar = "#2e8b57" if f_val >= 0 else "#d9534f"
            ax.text(53.3, fy, f_lbl, color="#1e2130", fontsize=7.8, fontweight="bold", va="center")
            ax.add_patch(Rectangle((64.5, fy - 0.45), 18.0, 0.9, facecolor="#ece7de", edgecolor="none"))
            bw = min(18.0, abs(f_val) * 4.8)
            if bw > 0:
                ax.add_patch(Rectangle((64.5, fy - 0.45), bw, 0.9, facecolor=fc_bar, edgecolor="none"))
            ax.text(90.2, fy, f"{f_val:+.2f}", color=fc_bar, fontsize=7.8, fontweight="bold", va="center", ha="right")
            _pill(94.4, fy, f"P{f_pctl}", _pctl_color(f_pctl), fs=6.6, ha="right")
            _draw_pdf_trend(ax, 95.4, fy, f_tr, ms=4.2)

        ax.text(53.3, 35.0, f"{lbl['pc_finishing']}: {npd['finishing']:+.2f}", color="#4a5568", fontsize=7.2, fontweight="bold", va="center")
        ax.text(95.4, 35.0, f"{lbl['pc_spacing']}: {npd['spacing']:+.2f}", color="#4a5568", fontsize=7.2, fontweight="bold", va="center", ha="right")

    # Mètriques Avançades i Situacionals
    _card(51.3, 4.0, 46.2, 27.3, fc="#ffffff")
    ax.text(52.8, 29.6, lbl["pc_adv_sit_title"], color="#1e2130", fontsize=10.0, fontweight="bold", va="center")

    for idx, am in enumerate(d["adv_metrics"]):
        r_i = idx // 3
        c_i = idx % 3
        mx = 52.8 + c_i * 14.8
        my = 24.0 - r_i * 4.7
        _card(mx, my, 13.6, 3.8, fc="#faf8f5", ec="#e6e0d4", lw=0.7)
        ax.text(mx + 0.8, my + 2.8, am["lbl"], color="#7f8c8d", fontsize=6.6, fontweight="bold", va="center")
        ax.text(mx + 0.8, my + 1.1, am["val"], color="#1e2130", fontsize=9.2, fontweight="bold", va="center")
        _pill(mx + 11.8, my + 1.8, f"P{am['pctl']}", _pctl_color(am["pctl"]), fs=6.3, ha="right")
        _draw_pdf_trend(ax, mx + 12.7, my + 1.8, am.get("tr", ""), ms=4.2)

    ax.text(50.0, 1.8, f"4Factors Net Points  ·  {lbl['pc_footer_note']}", color="#7f8c8d", fontsize=7.5, ha="center", va="center")

    return fig


@st.cache_data(max_entries=8, ttl=600, show_spinner=False)
def _generate_player_pdf_bytes(payload_json):
    fig = build_player_figure(json.loads(payload_json))
    buf = io.BytesIO()
    fig.savefig(buf, format="pdf", facecolor=fig.get_facecolor())
    fig.clf()
    return buf.getvalue()


def render_player_card(
    league,
    season,
    teams_list,
    df_league_classic,
    df_league_net,
    get_team_icon_fn,
    robust_match_fn,
    lg_effic,
    lg_orb_pct,
    get_player_prev5_fn=None,
    get_filtered_player_fn=None,
):
    if df_league_classic is None or df_league_classic.empty:
        st.warning(t("pc_no_data"))
        return

    st.markdown(
        """
        <style>
            [data-testid="stMainBlockContainer"], .block-container {
                max-width: 1320px !important;
                margin: 0 auto !important;
            }
        </style>
        """,
        unsafe_allow_html=True,
    )

    st.caption(t("pc_click_hint"))

    c_sel1, c_sel2, c_sel3, c_sel4, c_sel5 = st.columns([2, 2, 1.1, 1.1, 0.9])

    if "pending_pc_team" in st.session_state:
        pt = st.session_state.pop("pending_pc_team")
        if pt in teams_list:
            st.session_state["pc_team_box"] = pt
    if "pc_team_box" not in st.session_state or st.session_state["pc_team_box"] not in teams_list:
        st.session_state["pc_team_box"] = teams_list[0] if teams_list else ""

    with c_sel1:
        sel_team = st.selectbox(t("pc_select_team"), teams_list, key="pc_team_box")

    p_col_c = next((c for c in df_league_classic.columns if c.upper() == "PLAYER"), "Player")
    df_team_c = df_league_classic[df_league_classic["Team_Name"] == sel_team].copy()

    players_in_team = sorted(df_team_c[p_col_c].dropna().unique().tolist())
    if not players_in_team:
        st.warning(t("pc_no_data"))
        return

    if "pending_pc_player" in st.session_state:
        pp = st.session_state.pop("pending_pc_player")
        if pp in players_in_team:
            st.session_state["pc_player_box"] = pp
        else:
            st.session_state["pc_player_box"] = next(
                (p for p in players_in_team if robust_match_fn(p, pp)), players_in_team[0]
            )
    if "pc_player_box" not in st.session_state or st.session_state["pc_player_box"] not in players_in_team:
        st.session_state["pc_player_box"] = players_in_team[0]

    with c_sel2:
        sel_player = st.selectbox(t("pc_select_player"), players_in_team, key="pc_player_box")

    with c_sel3:
        res_map = {"All": t("flt_all"), "Win": t("flt_wins"), "Loss": t("flt_losses")}
        sel_res_pc = st.selectbox(
            t("flt_result"), ["All", "Win", "Loss"],
            format_func=lambda x: res_map[x], key="pc_res_box",
        )

    with c_sel4:
        ven_map = {"All": t("flt_all"), "Home": t("flt_home"), "Away": t("flt_away")}
        sel_ven_pc = st.selectbox(
            t("flt_venue"), ["All", "Home", "Away"],
            format_func=lambda x: ven_map[x], key="pc_ven_box",
        )

    max_gp_league = int(pd.to_numeric(df_league_classic.get("GP", 1), errors="coerce").max() or 1)
    default_min_gp = min(5, max(1, max_gp_league // 3))
    with c_sel5:
        min_gp_pool = st.number_input(
            t("pc_min_gp_pool"),
            min_value=1,
            max_value=max(1, max_gp_league),
            value=default_min_gp,
            step=1,
            key="pc_min_gp_input",
        )

    try:
        if (
            st.query_params.get("view") != "player_card"
            or st.query_params.get("league") != league
            or st.query_params.get("season") != season
            or st.query_params.get("team") != sel_team
            or st.query_params.get("player") != sel_player
        ):
            st.query_params.update({
                "view": "player_card",
                "league": league,
                "season": season,
                "team": sel_team,
                "player": sel_player,
            })
    except Exception:
        pass

    is_filtered = (sel_res_pc != "All") or (sel_ven_pc != "All")
    flt_parts = []
    if sel_res_pc != "All":
        flt_parts.append(res_map[sel_res_pc].upper())
    if sel_ven_pc != "All":
        flt_parts.append(ven_map[sel_ven_pc].upper())
    filter_tag_str = " · ".join(flt_parts)

    flt_p = None
    if is_filtered and get_filtered_player_fn:
        flt_p = get_filtered_player_fn(sel_player, sel_team, league, season, result_filter=sel_res_pc, venue_filter=sel_ven_pc)
        if flt_p is None:
            st.info(t("flt_no_games_team", team=sel_player))
            return
        row_c = flt_p["row_c"]
        prev5 = None
    else:
        row_c = df_team_c[df_team_c[p_col_c] == sel_player].iloc[0]
        prev5 = get_player_prev5_fn(sel_player, sel_team, league, season) if get_player_prev5_fn else None

    gp = max(1, int(round(_safe_float(row_c.get("GP", 1), 1.0))))
    mpg = _safe_float(row_c.get("MIN", 0))

    df_pool = df_league_classic.copy()
    df_pool["GP"] = pd.to_numeric(df_pool["GP"], errors="coerce").fillna(0)
    df_pool = df_pool[df_pool["GP"] >= min_gp_pool].copy()
    if df_pool.empty:
        df_pool = df_league_classic.copy()

    f2m_g, f2a_g = _safe_float(row_c.get("F2M", 0)), _safe_float(row_c.get("F2A", 0))
    f3m_g, f3a_g = _safe_float(row_c.get("F3M", 0)), _safe_float(row_c.get("F3A", 0))
    ftm_g, fta_g = _safe_float(row_c.get("FTM", 0)), _safe_float(row_c.get("FTA", 0))

    f2m_tot, f2a_tot = int(round(f2m_g * gp)), int(round(f2a_g * gp))
    f3m_tot, f3a_tot = int(round(f3m_g * gp)), int(round(f3a_g * gp))
    ftm_tot, fta_tot = int(round(ftm_g * gp)), int(round(fta_g * gp))

    f2_pct = f2m_g / f2a_g if f2a_g > 0 else 0.0
    f3_pct = f3m_g / f3a_g if f3a_g > 0 else 0.0
    ft_pct = ftm_g / fta_g if fta_g > 0 else 0.0

    df_pool["2P%"] = df_pool.apply(lambda x: x["F2M"] / x["F2A"] if _safe_float(x.get("F2A", 0)) > 0 else float("nan"), axis=1)
    df_pool["3P%"] = df_pool.apply(lambda x: x["F3M"] / x["F3A"] if _safe_float(x.get("F3A", 0)) > 0 else float("nan"), axis=1)
    df_pool["FT%"] = df_pool.apply(lambda x: x["FTM"] / x["FTA"] if _safe_float(x.get("FTA", 0)) > 0 else float("nan"), axis=1)

    min_att_23 = min(10, max(3, max_gp_league * 2))
    min_att_ft = min(10, max(2, max_gp_league))

    def _qual_series(att_col, pct_col, min_att):
        sub = df_pool[df_pool[att_col] * df_pool["GP"] >= min_att][pct_col]
        if sub.dropna().empty:
            sub = df_pool[df_pool[att_col] * df_pool["GP"] >= 1][pct_col]
        return sub

    s_2p = _qual_series("F2A", "2P%", min_att_23)
    s_3p = _qual_series("F3A", "3P%", min_att_23)
    s_ft = _qual_series("FTA", "FT%", min_att_ft)

    pctl_2p_eff = _compute_percentile(s_2p, f2_pct) if f2a_tot >= 1 else None
    pctl_2p_vol = _compute_percentile(df_pool["F2A"], f2a_g)
    pctl_3p_eff = _compute_percentile(s_3p, f3_pct) if f3a_tot >= 1 else None
    pctl_3p_vol = _compute_percentile(df_pool["F3A"], f3a_g)
    pctl_ft_eff = _compute_percentile(s_ft, ft_pct) if fta_tot >= 1 else None
    pctl_ft_vol = _compute_percentile(df_pool["FTA"], fta_g)


    def _split_trend(series, prev_key, p_now, higher=True):
        if not prev5 or prev_key not in prev5 or pd.isna(prev5[prev_key]):
            return "", 0, None
        p_prev = _compute_percentile(series, prev5[prev_key], higher_is_better=higher)
        return _trend_arrow(p_now, p_prev)

    # --- DADES PER ZONES ---
    zone_defs = [
        ("Rim", t("zone_rim"), "RIM FGM", "RIM FGA", 1.0),
        ("Paint", t("zone_paint"), "PAINT FGM", "PAINT FGA", 1.0),
        ("Mid-Range", t("zone_mr"), "MR FGM", "MR FGA", 1.0),
        ("Corner 3", t("zone_cor3"), "COR3 FGM", "COR3 FGA", 1.5),
        ("Above Break 3", t("zone_atb3"), "ATB3 FGM", "ATB3 FGA", 1.5),
    ]

    total_zone_fga = sum(_safe_float(row_c.get(a_col, 0)) for _, _, _, a_col, _ in zone_defs)
    zone_stats = {}
    min_z_att = min(5, max(2, max_gp_league))

    for z_key, z_label, m_col, a_col, efg_mult in zone_defs:
        zm_g = _safe_float(row_c.get(m_col, 0))
        za_g = _safe_float(row_c.get(a_col, 0))
        zm_tot = int(round(zm_g * gp))
        za_tot = int(round(za_g * gp))
        z_fg_pct = zm_g / za_g if za_g > 0 else 0.0
        z_efg = z_fg_pct * efg_mult
        z_share = za_g / total_zone_fga if total_zone_fga > 0 else 0.0

        pool_m_tot = (pd.to_numeric(df_pool.get(m_col, 0), errors="coerce").fillna(0) * df_pool["GP"]).sum()
        pool_a_tot = (pd.to_numeric(df_pool.get(a_col, 0), errors="coerce").fillna(0) * df_pool["GP"]).sum()
        lg_z_efg = (pool_m_tot * efg_mult / pool_a_tot) if pool_a_tot > 0 else (0.50 if efg_mult == 1.0 else 0.52)

        df_z_qual = df_pool[(pd.to_numeric(df_pool.get(a_col, 0), errors="coerce").fillna(0) * df_pool["GP"]) >= min_z_att]
        if df_z_qual.empty:
            df_z_qual = df_pool[(pd.to_numeric(df_pool.get(a_col, 0), errors="coerce").fillna(0) * df_pool["GP"]) >= 1]
        if not df_z_qual.empty and za_tot > 0:
            z_series = (df_z_qual[m_col] * efg_mult) / df_z_qual[a_col]
            z_pctl = _compute_percentile(z_series, z_efg)
        else:
         z_pctl = None

        zone_stats[z_key] = {
            "label": z_label,
            "fgm": zm_tot,
            "fga": za_tot,
            "fg_pct": z_fg_pct,
            "efg": z_efg,
            "lg_efg": lg_z_efg,
            "share": z_share,
            "pctl": z_pctl,
            "fill": _zone_fill_color(z_efg, lg_z_efg, za_tot),
            "bar": _zone_bar_color(z_efg, lg_z_efg, za_tot),
        }

    # --- DADES DE NET POINTS ---
    row_np = None
    df_np_pool = pd.DataFrame()
    if df_league_net is not None and not df_league_net.empty:
        if flt_p is not None:
            row_np = flt_p["row_np"]
        else:
            p_col_n = next((c for c in df_league_net.columns if c.upper() == "PLAYER"), "Player")
            df_np_team = df_league_net[df_league_net["Team_Name"] == sel_team]
            matches_np = df_np_team[df_np_team[p_col_n].apply(lambda x: robust_match_fn(x, sel_player))]
            if matches_np.empty:
                matches_np = df_league_net[df_league_net[p_col_n].apply(lambda x: robust_match_fn(x, sel_player))]
            if not matches_np.empty:
                row_np = matches_np.iloc[0]

        df_np_pool = df_league_net.copy()
        if "GP" in df_np_pool.columns:
            df_np_pool["GP"] = pd.to_numeric(df_np_pool["GP"], errors="coerce").fillna(0)
            df_np_pool = df_np_pool[df_np_pool["GP"] >= min_gp_pool]
        if df_np_pool.empty:
            df_np_pool = df_league_net.copy()

    # --- ETIQUETES DE PERFIL ---
    p_pts = _compute_percentile(df_pool["PTS"], row_c.get("PTS", 0))
    p_efg = _compute_percentile(df_pool["eFG%"], row_c.get("eFG%", 0))
    p_usg = _compute_percentile(df_pool["USG%"], row_c.get("USG%", 0))
    p_ftr = _compute_percentile(df_pool["FTR"], row_c.get("FTR", 0))
    p_tov = _compute_percentile(df_pool["TO%"], row_c.get("TO%", 0), higher_is_better=False)
    p_orb = _compute_percentile(df_pool["OR%"], row_c.get("OR%", 0))
    p_drb = _compute_percentile(df_pool["DR%"], row_c.get("DR%", 0)) if "DR%" in df_pool.columns else 50
    p_np_tot = _compute_percentile(df_np_pool["Total_NP"], row_np.get("Total_NP", 0)) if (row_np is not None and "Total_NP" in df_np_pool.columns) else 50

    tags = []
    if pctl_3p_eff is not None and pctl_3p_vol >= 75 and pctl_3p_eff >= 65:
     tags.append(t("pc_tag_3p"))
    if zone_stats["Rim"]["pctl"] is not None and zone_stats["Rim"]["share"] >= 0.30 and zone_stats["Rim"]["pctl"] >= 70:
     tags.append(t("pc_tag_rim"))
    if p_efg >= 80:
        tags.append(t("pc_tag_eff"))
    if p_usg >= 80:
        tags.append(t("pc_tag_usg"))
    if p_ftr >= 80:
        tags.append(t("pc_tag_foul"))
    if p_orb >= 80 or p_drb >= 80:
        tags.append(t("pc_tag_reb"))
    if p_tov >= 80 and p_usg >= 50:
        tags.append(t("pc_tag_ball"))
    if row_np is not None and p_np_tot >= 80:
        tags.append(t("pc_tag_np"))
    if not tags:
        tags.append(t("pc_tag_balanced"))
    tags = tags[:4]

    # --- CAPÇALERA ---
    team_logo = get_team_icon_fn(sel_team, league)
    logo_html = f'<img src="{team_logo}" style="height: 72px; max-width: 110px; width: auto; object-fit: contain;">' if team_logo else ""
    pills_html = "".join(
        f'<span style="display:inline-block; background:#2b7a78; color:white; font-size:12px; font-weight:600; padding:3px 10px; border-radius:4px; margin-right:6px; margin-top:6px;">{tg}</span>'
        for tg in tags
    )
    flt_pill_html = (
        f'<span style="background:#1e2130; color:white; font-weight:800; font-size:11px; padding:3px 9px; border-radius:4px; letter-spacing:0.6px;">{filter_tag_str}</span>'
        if filter_tag_str else ""
    )

    header_html = f"""
    <div style="box-sizing:border-box; width:100%; background:#faf8f5; border:1px solid #e2ddd3; border-radius:12px; padding:16px 22px; margin-bottom:14px;">
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px;">
            <div>
                <div style="display:flex; align-items:center; gap:10px; margin-bottom:8px;">
                    <span style="background:#e66c2c; color:white; font-weight:800; font-size:12px; padding:3px 10px; border-radius:4px; letter-spacing:0.6px;">{league.upper()} {season}</span>
                    <span style="color:#7f8c8d; font-weight:700; font-size:12px; letter-spacing:1px;">{t("pc_badge")}</span>
                    {flt_pill_html}
                </div>
                <div style="display:inline-block; background:#1e2130; color:white; font-size:26px; font-weight:800; padding:6px 16px; border-radius:4px; line-height:1.15;">
                    {sel_player}
                </div>
                <div style="color:#4a5568; font-size:15px; font-weight:600; margin-top:8px;">
                    {sel_team} &nbsp;·&nbsp; {gp} {t("pc_games")} &nbsp;·&nbsp; {mpg:.1f} {t("pc_mpg")}
                </div>
                <div>{pills_html}</div>
            </div>
            <div style="display:flex; align-items:center; padding-right:4px;">
                {logo_html}
            </div>
        </div>
    </div>
    """
    st.html(header_html)

    low_sample_note = ""
    if gp < 5:
        st.warning(t("flt_low_sample_warn", gp=gp))
        low_sample_note = t("flt_low_sample_pdf", gp=gp)

    # --- COS PRINCIPAL EN 2 COLUMNES ---
    left_col, right_col = st.columns([1.05, 1.0], gap="medium")

    with left_col:
        with st.container(border=True):
            st.markdown(f"#### {t('pc_where_shoots')}")
            st.caption(t("pc_court_sub"))
            st.plotly_chart(build_fiba_court_figure(zone_stats), use_container_width=True, config={"displayModeBar": False})

            rows_html = ""
            for z_key, _, _, _, _ in zone_defs:
                z = zone_stats[z_key]
                w_pct = max(2, min(100, z["share"] * 100 * 1.4)) if z["share"] > 0 else 0
                p_bg = _pctl_color(z["pctl"])
                efg_txt = f"{z['efg']:.0%}" if z["fga"] > 0 else "-"
                pps_txt = f"{2.0 * z['efg']:.2f}" if z["fga"] > 0 else "-"
                rows_html += f"""
                <div style="display:grid; grid-template-columns: 125px 1fr 205px; align-items:center; gap:10px; padding:5px 0; border-bottom:1px solid #ece7de; font-size:13px;">
                    <div style="font-weight:700; color:#1e2130;">{z["label"]}</div>
                    <div style="display:flex; align-items:center; gap:8px;">
                        <div style="flex:1; background:#ece7de; height:12px; border-radius:3px; overflow:hidden;">
                            <div style="width:{w_pct:.1f}%; background:{z['bar']}; height:100%;"></div>
                        </div>
                        <span style="min-width:34px; text-align:right; color:#555; font-weight:600;">{z['share']:.0%}</span>
                    </div>
                    <div style="text-align:right; font-weight:600; color:#1e2130;">
                        {efg_txt} <span style="color:#2b7a78; font-weight:700;">({pps_txt})</span> <span style="color:#666; font-weight:400;">{z['fgm']}/{z['fga']}</span>
                        <span style="display:inline-block; background:{p_bg}; color:white; font-weight:700; font-size:11px; padding:1px 6px; border-radius:4px; margin-left:4px;">{_pctl_txt(z['pctl'])}</span>
                    </div>
                </div>
                """

            zones_table_html = f"""
            <div style="background:#faf8f5; padding:10px 12px; border-radius:8px; border:1px solid #e6e0d4;">
                <div style="display:grid; grid-template-columns: 125px 1fr 205px; gap:10px; font-size:11px; color:#7f8c8d; font-weight:700; padding-bottom:4px; border-bottom:1px solid #d9d2c5;">
                    <div>{t("pc_zone")}</div>
                    <div>{t("pc_share_shots")}</div>
                    <div style="text-align:right;">{t("pc_efg_rank")}</div>
                </div>
                {rows_html}
            </div>
            """
            st.html(zones_table_html)

        with st.container(border=True):
            st.markdown(f"#### {t('pc_shooting_splits')}")
            splits_raw = [
                ("2P", f2_pct, f2a_g, f2m_tot, f2a_tot, pctl_2p_eff, pctl_2p_vol, s_2p, "2P%", df_pool["F2A"], "F2A"),
                ("3P", f3_pct, f3a_g, f3m_tot, f3a_tot, pctl_3p_eff, pctl_3p_vol, s_3p, "3P%", df_pool["F3A"], "F3A"),
                ("FT", ft_pct, fta_g, ftm_tot, fta_tot, pctl_ft_eff, pctl_ft_vol, s_ft, "FT%", df_pool["FTA"], "FTA"),
            ]
            splits_html = ""
            pdf_splits = []
            for s_lbl, s_pct, s_att_g, s_m, s_a, p_eff, p_vol, ser_e, pk_e, ser_v, pk_v in splits_raw:
                tr_e, d_e, pv_e = _split_trend(ser_e, pk_e, p_eff)
                tr_v, d_v, pv_v = _split_trend(ser_v, pk_v, p_vol)
                pdf_splits.append({
                    "lbl": s_lbl, "pct": s_pct, "att_g": s_att_g, "m": s_m, "a": s_a,
                    "p_eff": p_eff, "p_vol": p_vol, "tr_eff": tr_e, "tr_vol": tr_v,
                })
                splits_html += f"""
                <div style="display:flex; justify-content:space-between; align-items:center; padding:8px 4px; border-bottom:1px solid #ece7de;">
                    <div style="display:flex; align-items:baseline; gap:14px;">
                        <span style="font-size:17px; font-weight:800; color:#555; min-width:28px;">{s_lbl}</span>
                        <span style="font-size:22px; font-weight:800; color:#1e2130; min-width:56px;">{s_pct:.0%}</span>
                        <span style="font-size:14px; font-weight:700; color:#1e2130;">{s_att_g:.1f} <span style="font-weight:400; color:#666; font-size:12px;">{t("pc_att_game")} ({s_m}/{s_a})</span></span>
                    </div>
                    <div style="display:flex; flex-direction:column; gap:3px; align-items:flex-end; font-size:11px;">
                        <div><span style="color:#777; margin-right:5px;">{t("pc_efficiency")}</span><span style="background:{_pctl_color(p_eff)}; color:white; font-weight:700; padding:1px 7px; border-radius:4px;">{_pctl_txt(p_eff)}</span>{_trend_html(p_eff, tr_e, d_e, pv_e)}</div>
                        <div><span style="color:#777; margin-right:5px;">{t("pc_volume")}</span><span style="background:{_pctl_color(p_vol)}; color:white; font-weight:700; padding:1px 7px; border-radius:4px;">{_pctl_txt(p_vol)}</span>{_trend_html(p_vol, tr_v, d_v, pv_v)}</div>
                    </div>
                </div>
                """
            st.html(f'<div style="background:#faf8f5; padding:8px 12px; border-radius:8px; border:1px solid #e6e0d4;">{splits_html}</div>')

    with right_col:
        with st.container(border=True):
            st.markdown(f"#### {t('pc_radar_title')}")
            st.caption(t("pc_radar_sub"))
            radar_labels = [
                t("pc_ax_pts"), t("pc_ax_efg"), t("pc_ax_usg"), t("pc_ax_3pa"),
                t("pc_ax_ftr"), t("pc_ax_tov"), t("pc_ax_orb"), t("pc_ax_drb"),
            ]
            radar_pctls = [p_pts, p_efg, p_usg, pctl_3p_vol, p_ftr, p_tov, p_orb, p_drb]
            st.plotly_chart(build_percentile_radar(radar_labels, radar_pctls), use_container_width=True, config={"displayModeBar": False})

        with st.container(border=True):
            st.markdown(f"#### {t('pc_np_title')}")
            pdf_np_data = None
            if row_np is None:
                st.info(t("pc_no_np_data"))
            else:
                np_upper = {str(k).upper(): _safe_float(v) for k, v in row_np.items()}
                tot_np = np_upper.get("TOTAL_NP", 0.0)
                off_np = np_upper.get("OFF_NP", 0.0)
                def_np = np_upper.get("DEF_NP", 0.0)

                p_off_np = _compute_percentile(df_np_pool["Off_NP"], off_np) if "Off_NP" in df_np_pool.columns else 50
                p_def_np = _compute_percentile(df_np_pool["Def_NP"], def_np) if "Def_NP" in df_np_pool.columns else 50

                tr_tot, d_tot, pv_tot = _split_trend(df_np_pool.get("Total_NP"), "TOTAL_NP", p_np_tot) if "Total_NP" in df_np_pool.columns else ("", 0, None)
                tr_off, d_off, pv_off = _split_trend(df_np_pool.get("Off_NP"), "OFF_NP", p_off_np) if "Off_NP" in df_np_pool.columns else ("", 0, None)
                tr_def, d_def, pv_def = _split_trend(df_np_pool.get("Def_NP"), "DEF_NP", p_def_np) if "Def_NP" in df_np_pool.columns else ("", 0, None)

                np_top_html = f"""
                <div style="display:grid; grid-template-columns: repeat(3, 1fr); gap:8px; margin-bottom:10px;">
                    <div style="background:#faf8f5; border:1px solid #e6e0d4; border-radius:8px; padding:8px 10px;">
                        <div style="font-size:11px; color:#7f8c8d; font-weight:700;">Total NP</div>
                        <div style="display:flex; justify-content:space-between; align-items:center; margin-top:2px;">
                            <span style="font-size:20px; font-weight:800; color:#1e2130;">{tot_np:+.2f}</span>
                            <span><span style="background:{_pctl_color(p_np_tot)}; color:white; font-weight:700; font-size:11px; padding:2px 6px; border-radius:4px;">P{p_np_tot}</span>{_trend_html(p_np_tot, tr_tot, d_tot, pv_tot)}</span>
                        </div>
                    </div>
                    <div style="background:#faf8f5; border:1px solid #e6e0d4; border-radius:8px; padding:8px 10px;">
                        <div style="font-size:11px; color:#7f8c8d; font-weight:700;">{col_label("Off_NP")}</div>
                        <div style="display:flex; justify-content:space-between; align-items:center; margin-top:2px;">
                            <span style="font-size:20px; font-weight:800; color:#1e2130;">{off_np:+.2f}</span>
                            <span><span style="background:{_pctl_color(p_off_np)}; color:white; font-weight:700; font-size:11px; padding:2px 6px; border-radius:4px;">P{p_off_np}</span>{_trend_html(p_off_np, tr_off, d_off, pv_off)}</span>
                        </div>
                    </div>
                    <div style="background:#faf8f5; border:1px solid #e6e0d4; border-radius:8px; padding:8px 10px;">
                        <div style="font-size:11px; color:#7f8c8d; font-weight:700;">{col_label("Def_NP")}</div>
                        <div style="display:flex; justify-content:space-between; align-items:center; margin-top:2px;">
                            <span style="font-size:20px; font-weight:800; color:#1e2130;">{def_np:+.2f}</span>
                            <span><span style="background:{_pctl_color(p_def_np)}; color:white; font-weight:700; font-size:11px; padding:2px 6px; border-radius:4px;">P{p_def_np}</span>{_trend_html(p_def_np, tr_def, d_def, pv_def)}</span>
                        </div>
                    </div>
                </div>
                """
                st.html(np_top_html)

                np_factors = [
                    (t("factor_Shooting"), np_upper.get("NET_SHOOTING", 0.0), "Net_Shooting", "NET_SHOOTING"),
                    (t("factor_Turnovers"), np_upper.get("NET_TOV", 0.0), "Net_TOV", "NET_TOV"),
                    (t("factor_Rebounding"), np_upper.get("NET_ORB", 0.0), "Net_ORB", "NET_ORB"),
                    (t("factor_Free Throws"), np_upper.get("NET_FT", 0.0), "Net_FT", "NET_FT"),
                ]
                np_rows_html = ""
                pdf_np_factors = []
                for f_lbl, f_val, f_col, f_pk in np_factors:
                    f_pctl = _compute_percentile(df_np_pool[f_col], f_val) if f_col in df_np_pool.columns else 50
                    tr_f, d_f, pv_f = _split_trend(df_np_pool[f_col], f_pk, f_pctl) if f_col in df_np_pool.columns else ("", 0, None)
                    pdf_np_factors.append((f_lbl, f_val, f_pctl, tr_f))
                    f_color = "#2e8b57" if f_val >= 0 else "#d9534f"
                    bar_w = min(100, abs(f_val) * 28)
                    np_rows_html += f"""
                    <div style="display:grid; grid-template-columns: 110px 1fr 128px; align-items:center; gap:8px; padding:4px 0; border-bottom:1px solid #ece7de; font-size:13px;">
                        <div style="font-weight:700; color:#1e2130;">{f_lbl}</div>
                        <div style="background:#ece7de; height:10px; border-radius:3px; overflow:hidden;">
                            <div style="width:{bar_w:.1f}%; background:{f_color}; height:100%;"></div>
                        </div>
                        <div style="text-align:right; font-weight:700; color:{f_color};">
                            {f_val:+.2f}
                            <span style="display:inline-block; background:{_pctl_color(f_pctl)}; color:white; font-size:11px; padding:1px 6px; border-radius:4px; margin-left:4px;">P{f_pctl}</span>{_trend_html(f_pctl, tr_f, d_f, pv_f)}
                        </div>
                    </div>
                    """

                off_2p = np_upper.get("OFF_2P", 0.0)
                off_3p = np_upper.get("OFF_3P", 0.0)
                tot_shot = off_2p + off_3p
                finishing_sum = 0.0
                for _, _, m_col, a_col, _ in zone_defs:
                    zm = _safe_float(row_c.get(m_col, 0)) * gp
                    za = _safe_float(row_c.get(a_col, 0)) * gp
                    pts_v = 3.0 if ("3" in m_col) else 2.0
                    z_net = (zm * pts_v) - (zm * lg_effic) - ((za - zm) * (1.0 - lg_orb_pct) * lg_effic)
                    finishing_sum += (z_net * 0.60) / gp
                spacing_val = tot_shot - finishing_sum

                attr_html = f"""
                <div style="display:flex; justify-content:space-between; margin-top:8px; padding-top:6px; font-size:12px; color:#4a5568;">
                    <span><b>{t("pc_finishing")}:</b> {finishing_sum:+.2f}</span>
                    <span><b>{t("pc_spacing")}:</b> {spacing_val:+.2f}</span>
                </div>
                """
                st.html(f'<div style="background:#faf8f5; padding:10px 12px; border-radius:8px; border:1px solid #e6e0d4;">{np_rows_html}{attr_html}</div>')

                pdf_np_data = {
                    "tot_np": tot_np, "p_np_tot": p_np_tot, "tr_tot": tr_tot,
                    "off_np": off_np, "p_off_np": p_off_np, "tr_off": tr_off,
                    "def_np": def_np, "p_def_np": p_def_np, "tr_def": tr_def,
                    "factors": pdf_np_factors,
                    "finishing": finishing_sum,
                    "spacing": spacing_val,
                }

        with st.container(border=True):
            st.markdown(f"#### {t('pc_adv_sit_title')}")
            adv_defs = [
                ("PTS", f"{_safe_float(row_c.get('PTS', 0)):.1f}", p_pts, "PTS", True),
                ("TS%", f"{_safe_float(row_c.get('TS%', 0)):.1%}", _compute_percentile(df_pool["TS%"], row_c.get("TS%", 0)), "TS%", True),
                ("eFG%", f"{_safe_float(row_c.get('eFG%', 0)):.1%}", p_efg, "eFG%", True),
                ("USG%", f"{_safe_float(row_c.get('USG%', 0)):.1%}", p_usg, "USG%", True),
                ("TO%", f"{_safe_float(row_c.get('TO%', 0)):.1%}", p_tov, "TO%", False),
                ("OR%", f"{_safe_float(row_c.get('OR%', 0)):.1%}", p_orb, "OR%", True),
                ("DR%", f"{_safe_float(row_c.get('DR%', 0)):.1%}", p_drb, "DR%", True),
                ("FTR", f"{_safe_float(row_c.get('FTR', 0)):.3f}", p_ftr, "FTR", True),
                ("AST/TO", f"{_safe_float(row_c.get('AST/TO', 0)):.2f}", _compute_percentile(df_pool["AST/TO"], row_c.get("AST/TO", 0)), "AST/TO", True),
                ("Pts/Play", f"{_safe_float(row_c.get('Pts/Play', 0)):.2f}", _compute_percentile(df_pool["Pts/Play"], row_c.get("Pts/Play", 0)), "Pts/Play", True),
                (col_label("Fast_Break"), f"{_safe_float(row_c.get('Fast_Break', 0)):.1f}", _compute_percentile(df_pool["Fast_Break"], row_c.get("Fast_Break", 0)), "Fast_Break", True),
                (col_label("2nd_Chance"), f"{_safe_float(row_c.get('2nd_Chance', 0)):.1f}", _compute_percentile(df_pool["2nd_Chance"], row_c.get("2nd_Chance", 0)), "2nd_Chance", True),
                (col_label("Pts_off_TO"), f"{_safe_float(row_c.get('Pts_off_TO', 0)):.1f}", _compute_percentile(df_pool["Pts_off_TO"], row_c.get("Pts_off_TO", 0)), "Pts_off_TO", True),
            ]
            cards_html = ""
            pdf_adv_metrics = []
            for m_lbl, m_val, m_pctl, pk, is_hi in adv_defs:
                tr_m, d_m, pv_m = _split_trend(df_pool[pk], pk, m_pctl, higher=is_hi) if pk in df_pool.columns else ("", 0, None)
                pdf_adv_metrics.append({"lbl": m_lbl, "val": m_val, "pctl": m_pctl, "tr": tr_m})
                cards_html += f"""
                <div style="background:#faf8f5; border:1px solid #e6e0d4; border-radius:6px; padding:6px 8px; display:flex; justify-content:space-between; align-items:center;">
                    <div>
                        <div style="font-size:11px; color:#7f8c8d; font-weight:700;">{m_lbl}</div>
                        <div style="font-size:15px; color:#1e2130; font-weight:800;">{m_val}</div>
                    </div>
                    <span><span style="background:{_pctl_color(m_pctl)}; color:white; font-weight:700; font-size:11px; padding:2px 6px; border-radius:4px;">P{m_pctl}</span>{_trend_html(m_pctl, tr_m, d_m, pv_m)}</span>
                </div>
                """
            st.html(f'<div style="display:grid; grid-template-columns: repeat(3, 1fr); gap:8px;">{cards_html}</div>')

    # --- EXPORTAR A PDF ---
    pdf_zone_list = [
        {
            "key": z_key,
            "label": zone_stats[z_key]["label"],
            "fgm": zone_stats[z_key]["fgm"],
            "fga": zone_stats[z_key]["fga"],
            "efg": zone_stats[z_key]["efg"],
            "share": zone_stats[z_key]["share"],
            "pctl": zone_stats[z_key]["pctl"],
            "bar": zone_stats[z_key]["bar"],
            "fill_rgba": zone_stats[z_key]["fill"],
        }
        for z_key, _, _, _, _ in zone_defs
    ]
    for pz in pdf_zone_list:
        nums = [float(x) for x in re.findall(r"[\d.]+", pz["fill_rgba"])]
        pz["fill_rgba"] = [nums[0] / 255.0, nums[1] / 255.0, nums[2] / 255.0, nums[3]] if len(nums) == 4 else [0.85, 0.85, 0.85, 0.5]

    pdf_payload = {
        "league": league,
        "season": season,
        "player": sel_player,
        "team": sel_team,
        "gp": gp,
        "mpg": mpg,
        "tags": tags,
        "team_logo": team_logo,
        "zone_list": pdf_zone_list,
        "splits_data": pdf_splits,
        "radar_labels": radar_labels,
        "radar_pctls": radar_pctls,
        "np_data": pdf_np_data,
        "adv_metrics": pdf_adv_metrics,
        "labels": {
            "pc_badge": t("pc_badge"), "pc_games": t("pc_games"), "pc_mpg": t("pc_mpg"),
            "pc_where_shoots": t("pc_where_shoots"), "pc_court_sub": t("pc_court_sub"),
            "pc_zone": t("pc_zone"), "pc_share_shots": t("pc_share_shots"), "pc_efg_rank": t("pc_efg_rank"),
            "pc_shooting_splits": t("pc_shooting_splits"), "pc_att_game": t("pc_att_game"),
            "pc_efficiency": t("pc_efficiency"), "pc_volume": t("pc_volume"),
            "pc_radar_title": t("pc_radar_title"), "pc_radar_sub": t("pc_radar_sub"),
            "pc_np_title": t("pc_np_title"), "pc_no_np_data": t("pc_no_np_data"),
            "pc_adv_sit_title": t("pc_adv_sit_title"),
            "pc_finishing": t("pc_finishing"), "pc_spacing": t("pc_spacing"),
            "pc_footer_note": t("pc_footer_note", min_gp=min_gp_pool),
            "off_np_lbl": col_label("Off_NP"), "def_np_lbl": col_label("Def_NP"),
            "zone_rim": t("zone_rim"), "zone_paint": t("zone_paint"), "zone_mr": t("zone_mr"),
            "zone_cor3": t("zone_cor3"), "zone_atb3": t("zone_atb3"),
            "filter_tag": filter_tag_str,
            "low_sample_note": low_sample_note,
        },
    }

    dl_lbl = {"CA": "Descarregar Fitxa en PDF", "ES": "Descargar Ficha en PDF", "EN": "Download PDF Card"}.get(
        st.session_state.get("lang", "CA"), "Download PDF Card"
    )
    safe_fname = re.sub(r"[^A-Za-z0-9_-]+", "_", f"{sel_player}_{league}_{season}").strip("_")
    prep_lbl = {"CA": "Preparar Fitxa en PDF", "ES": "Preparar Ficha en PDF", "EN": "Prepare PDF Card"}.get(
        st.session_state.get("lang", "CA"), "Prepare PDF Card"
    )
    flt_fname = f"_{sel_res_pc}_{sel_ven_pc}" if is_filtered else ""
    safe_fname = re.sub(r"[^A-Za-z0-9_-]+", "_", f"{sel_player}_{league}_{season}{flt_fname}").strip("_")
    pc_pdf_sig = f"{league}_{season}_{sel_team}_{sel_player}_{sel_res_pc}_{sel_ven_pc}_{min_gp_pool}_{st.session_state.get('lang', 'CA')}"

    st.markdown("---")
    c_dl1, c_dl2, c_dl3 = st.columns([1, 1, 1])
    with c_dl2:
        if st.button(prep_lbl, use_container_width=True, key="pc_prep_pdf_btn"):
            st.session_state["pc_pdf_ready"] = {
                "sig": pc_pdf_sig,
                "bytes": _generate_player_pdf_bytes(json.dumps(pdf_payload, sort_keys=True)),
                "fname": f"{safe_fname}.pdf",
            }
        ready_pc = st.session_state.get("pc_pdf_ready")
        if ready_pc and ready_pc["sig"] == pc_pdf_sig:
            st.download_button(
                label=dl_lbl, data=ready_pc["bytes"], file_name=ready_pc["fname"],
                mime="application/pdf", use_container_width=True, key="pc_download_pdf_btn",
            )

    st.caption(t("pc_footer_note", min_gp=min_gp_pool))
    render_reliability_expander(gp, is_team=False)
def compute_player_payload(
    sel_player,
    sel_team,
    league,
    season,
    df_league_classic,
    df_league_net,
    df_pool,
    df_np_pool,
    min_gp_pool,
    max_gp_league,
    team_logo,
    lg_effic,
    lg_orb_pct,
    robust_match_fn,
    prev5=None,
):
    p_col_c = next((c for c in df_league_classic.columns if c.upper() == "PLAYER"), "Player")
    df_team_c = df_league_classic[df_league_classic["Team_Name"] == sel_team]
    matches_c = df_team_c[df_team_c[p_col_c] == sel_player]
    if matches_c.empty:
        return None
    row_c = matches_c.iloc[0]

    gp = max(1, int(round(_safe_float(row_c.get("GP", 1), 1.0))))
    mpg = _safe_float(row_c.get("MIN", 0))

    f2m_g, f2a_g = _safe_float(row_c.get("F2M", 0)), _safe_float(row_c.get("F2A", 0))
    f3m_g, f3a_g = _safe_float(row_c.get("F3M", 0)), _safe_float(row_c.get("F3A", 0))
    ftm_g, fta_g = _safe_float(row_c.get("FTM", 0)), _safe_float(row_c.get("FTA", 0))

    f2m_tot, f2a_tot = int(round(f2m_g * gp)), int(round(f2a_g * gp))
    f3m_tot, f3a_tot = int(round(f3m_g * gp)), int(round(f3a_g * gp))
    ftm_tot, fta_tot = int(round(ftm_g * gp)), int(round(fta_g * gp))

    f2_pct = f2m_g / f2a_g if f2a_g > 0 else 0.0
    f3_pct = f3m_g / f3a_g if f3a_g > 0 else 0.0
    ft_pct = ftm_g / fta_g if fta_g > 0 else 0.0

    min_att_23 = min(10, max(3, max_gp_league * 2))
    min_att_ft = min(10, max(2, max_gp_league))

    def _qual_series(att_col, pct_col, min_att):
        sub = df_pool[df_pool[att_col] * df_pool["GP"] >= min_att][pct_col]
        if sub.dropna().empty:
            sub = df_pool[df_pool[att_col] * df_pool["GP"] >= 1][pct_col]
        return sub

    s_2p = _qual_series("F2A", "2P%", min_att_23)
    s_3p = _qual_series("F3A", "3P%", min_att_23)
    s_ft = _qual_series("FTA", "FT%", min_att_ft)

    pctl_2p_eff = _compute_percentile(s_2p, f2_pct) if f2a_tot >= 1 else None
    pctl_2p_vol = _compute_percentile(df_pool["F2A"], f2a_g)
    pctl_3p_eff = _compute_percentile(s_3p, f3_pct) if f3a_tot >= 1 else None
    pctl_3p_vol = _compute_percentile(df_pool["F3A"], f3a_g)
    pctl_ft_eff = _compute_percentile(s_ft, ft_pct) if fta_tot >= 1 else None
    pctl_ft_vol = _compute_percentile(df_pool["FTA"], fta_g)

    def _st(series, pk, p_now, higher=True):
        if not prev5 or pk not in prev5 or pd.isna(prev5[pk]):
            return "", 0, None
        p_prev = _compute_percentile(series, prev5[pk], higher_is_better=higher)
        return _trend_arrow(p_now, p_prev)

    zone_defs = [
        ("Rim", t("zone_rim"), "RIM FGM", "RIM FGA", 1.0),
        ("Paint", t("zone_paint"), "PAINT FGM", "PAINT FGA", 1.0),
        ("Mid-Range", t("zone_mr"), "MR FGM", "MR FGA", 1.0),
        ("Corner 3", t("zone_cor3"), "COR3 FGM", "COR3 FGA", 1.5),
        ("Above Break 3", t("zone_atb3"), "ATB3 FGM", "ATB3 FGA", 1.5),
    ]

    total_zone_fga = sum(_safe_float(row_c.get(a_col, 0)) for _, _, _, a_col, _ in zone_defs)
    zone_stats = {}
    min_z_att = min(5, max(2, max_gp_league))

    for z_key, z_label, m_col, a_col, efg_mult in zone_defs:
        zm_g = _safe_float(row_c.get(m_col, 0))
        za_g = _safe_float(row_c.get(a_col, 0))
        zm_tot = int(round(zm_g * gp))
        za_tot = int(round(za_g * gp))
        z_fg_pct = zm_g / za_g if za_g > 0 else 0.0
        z_efg = z_fg_pct * efg_mult
        z_share = za_g / total_zone_fga if total_zone_fga > 0 else 0.0

        pool_m_tot = (pd.to_numeric(df_pool.get(m_col, 0), errors="coerce").fillna(0) * df_pool["GP"]).sum()
        pool_a_tot = (pd.to_numeric(df_pool.get(a_col, 0), errors="coerce").fillna(0) * df_pool["GP"]).sum()
        lg_z_efg = (pool_m_tot * efg_mult / pool_a_tot) if pool_a_tot > 0 else (0.50 if efg_mult == 1.0 else 0.52)

        df_z_qual = df_pool[(pd.to_numeric(df_pool.get(a_col, 0), errors="coerce").fillna(0) * df_pool["GP"]) >= min_z_att]
        if df_z_qual.empty:
            df_z_qual = df_pool[(pd.to_numeric(df_pool.get(a_col, 0), errors="coerce").fillna(0) * df_pool["GP"]) >= 1]
        if not df_z_qual.empty and za_tot > 0:
            z_series = (df_z_qual[m_col] * efg_mult) / df_z_qual[a_col]
            z_pctl = _compute_percentile(z_series, z_efg)
        else:
            z_pctl = None

        zone_stats[z_key] = {
            "label": z_label, "fgm": zm_tot, "fga": za_tot, "fg_pct": z_fg_pct,
            "efg": z_efg, "lg_efg": lg_z_efg, "share": z_share, "pctl": z_pctl,
            "fill": _zone_fill_color(z_efg, lg_z_efg, za_tot),
            "bar": _zone_bar_color(z_efg, lg_z_efg, za_tot),
        }

    row_np = None
    if df_league_net is not None and not df_league_net.empty:
        p_col_n = next((c for c in df_league_net.columns if c.upper() == "PLAYER"), "Player")
        df_np_team = df_league_net[df_league_net["Team_Name"] == sel_team]
        matches_np = df_np_team[df_np_team[p_col_n].apply(lambda x: robust_match_fn(x, sel_player))]
        if matches_np.empty:
            matches_np = df_league_net[df_league_net[p_col_n].apply(lambda x: robust_match_fn(x, sel_player))]
        if not matches_np.empty:
            row_np = matches_np.iloc[0]

    p_pts = _compute_percentile(df_pool["PTS"], row_c.get("PTS", 0))
    p_efg = _compute_percentile(df_pool["eFG%"], row_c.get("eFG%", 0))
    p_usg = _compute_percentile(df_pool["USG%"], row_c.get("USG%", 0))
    p_ftr = _compute_percentile(df_pool["FTR"], row_c.get("FTR", 0))
    p_tov = _compute_percentile(df_pool["TO%"], row_c.get("TO%", 0), higher_is_better=False)
    p_orb = _compute_percentile(df_pool["OR%"], row_c.get("OR%", 0))
    p_drb = _compute_percentile(df_pool["DR%"], row_c.get("DR%", 0)) if "DR%" in df_pool.columns else 50
    p_np_tot = _compute_percentile(df_np_pool["Total_NP"], row_np.get("Total_NP", 0)) if (row_np is not None and "Total_NP" in df_np_pool.columns) else 50

    tags = []
    if pctl_3p_eff is not None and pctl_3p_vol >= 75 and pctl_3p_eff >= 65:
        tags.append(t("pc_tag_3p"))
    if zone_stats["Rim"]["pctl"] is not None and zone_stats["Rim"]["share"] >= 0.30 and zone_stats["Rim"]["pctl"] >= 70:
        tags.append(t("pc_tag_rim"))
    if p_efg >= 80: tags.append(t("pc_tag_eff"))
    if p_usg >= 80: tags.append(t("pc_tag_usg"))
    if p_ftr >= 80: tags.append(t("pc_tag_foul"))
    if p_orb >= 80 or p_drb >= 80: tags.append(t("pc_tag_reb"))
    if p_tov >= 80 and p_usg >= 50: tags.append(t("pc_tag_ball"))
    if row_np is not None and p_np_tot >= 80: tags.append(t("pc_tag_np"))
    if not tags: tags.append(t("pc_tag_balanced"))
    tags = tags[:4]

    splits_raw = [
        ("2P", f2_pct, f2a_g, f2m_tot, f2a_tot, pctl_2p_eff, pctl_2p_vol, s_2p, "2P%", df_pool["F2A"], "F2A"),
        ("3P", f3_pct, f3a_g, f3m_tot, f3a_tot, pctl_3p_eff, pctl_3p_vol, s_3p, "3P%", df_pool["F3A"], "F3A"),
        ("FT", ft_pct, fta_g, ftm_tot, fta_tot, pctl_ft_eff, pctl_ft_vol, s_ft, "FT%", df_pool["FTA"], "FTA"),
    ]
    pdf_splits = []
    for s_lbl, s_pct, s_att_g, s_m, s_a, p_eff, p_vol, ser_e, pk_e, ser_v, pk_v in splits_raw:
        tr_e, _, _ = _st(ser_e, pk_e, p_eff)
        tr_v, _, _ = _st(ser_v, pk_v, p_vol)
        pdf_splits.append({
            "lbl": s_lbl, "pct": s_pct, "att_g": s_att_g, "m": s_m, "a": s_a,
            "p_eff": p_eff, "p_vol": p_vol, "tr_eff": tr_e, "tr_vol": tr_v,
        })

    radar_labels = [
        t("pc_ax_pts"), t("pc_ax_efg"), t("pc_ax_usg"), t("pc_ax_3pa"),
        t("pc_ax_ftr"), t("pc_ax_tov"), t("pc_ax_orb"), t("pc_ax_drb"),
    ]
    radar_pctls = [p_pts, p_efg, p_usg, pctl_3p_vol, p_ftr, p_tov, p_orb, p_drb]

    pdf_np_data = None
    if row_np is not None:
        np_upper = {str(k).upper(): _safe_float(v) for k, v in row_np.items()}
        tot_np = np_upper.get("TOTAL_NP", 0.0)
        off_np = np_upper.get("OFF_NP", 0.0)
        def_np = np_upper.get("DEF_NP", 0.0)
        p_off_np = _compute_percentile(df_np_pool["Off_NP"], off_np) if "Off_NP" in df_np_pool.columns else 50
        p_def_np = _compute_percentile(df_np_pool["Def_NP"], def_np) if "Def_NP" in df_np_pool.columns else 50
        tr_tot, _, _ = _st(df_np_pool.get("Total_NP"), "TOTAL_NP", p_np_tot) if "Total_NP" in df_np_pool.columns else ("", 0, None)
        tr_off, _, _ = _st(df_np_pool.get("Off_NP"), "OFF_NP", p_off_np) if "Off_NP" in df_np_pool.columns else ("", 0, None)
        tr_def, _, _ = _st(df_np_pool.get("Def_NP"), "DEF_NP", p_def_np) if "Def_NP" in df_np_pool.columns else ("", 0, None)

        np_factors = [
            (t("factor_Shooting"), np_upper.get("NET_SHOOTING", 0.0), "Net_Shooting", "NET_SHOOTING"),
            (t("factor_Turnovers"), np_upper.get("NET_TOV", 0.0), "Net_TOV", "NET_TOV"),
            (t("factor_Rebounding"), np_upper.get("NET_ORB", 0.0), "Net_ORB", "NET_ORB"),
            (t("factor_Free Throws"), np_upper.get("NET_FT", 0.0), "Net_FT", "NET_FT"),
        ]
        pdf_np_factors = []
        for f_lbl, f_val, f_col, f_pk in np_factors:
            f_pctl = _compute_percentile(df_np_pool[f_col], f_val) if f_col in df_np_pool.columns else 50
            tr_f, _, _ = _st(df_np_pool[f_col], f_pk, f_pctl) if f_col in df_np_pool.columns else ("", 0, None)
            pdf_np_factors.append((f_lbl, f_val, f_pctl, tr_f))

        tot_shot = np_upper.get("OFF_2P", 0.0) + np_upper.get("OFF_3P", 0.0)
        finishing_sum = 0.0
        for _, _, m_col, a_col, _ in zone_defs:
            zm = _safe_float(row_c.get(m_col, 0)) * gp
            za = _safe_float(row_c.get(a_col, 0)) * gp
            pts_v = 3.0 if ("3" in m_col) else 2.0
            z_net = (zm * pts_v) - (zm * lg_effic) - ((za - zm) * (1.0 - lg_orb_pct) * lg_effic)
            finishing_sum += (z_net * 0.60) / gp
        pdf_np_data = {
            "tot_np": tot_np, "p_np_tot": p_np_tot, "tr_tot": tr_tot,
            "off_np": off_np, "p_off_np": p_off_np, "tr_off": tr_off,
            "def_np": def_np, "p_def_np": p_def_np, "tr_def": tr_def,
            "factors": pdf_np_factors,
            "finishing": finishing_sum,
            "spacing": tot_shot - finishing_sum,
        }

    adv_defs = [
        ("PTS", f"{_safe_float(row_c.get('PTS', 0)):.1f}", p_pts, "PTS", True),
        ("TS%", f"{_safe_float(row_c.get('TS%', 0)):.1%}", _compute_percentile(df_pool["TS%"], row_c.get("TS%", 0)), "TS%", True),
        ("eFG%", f"{_safe_float(row_c.get('eFG%', 0)):.1%}", p_efg, "eFG%", True),
        ("USG%", f"{_safe_float(row_c.get('USG%', 0)):.1%}", p_usg, "USG%", True),
        ("TO%", f"{_safe_float(row_c.get('TO%', 0)):.1%}", p_tov, "TO%", False),
        ("OR%", f"{_safe_float(row_c.get('OR%', 0)):.1%}", p_orb, "OR%", True),
        ("DR%", f"{_safe_float(row_c.get('DR%', 0)):.1%}", p_drb, "DR%", True),
        ("FTR", f"{_safe_float(row_c.get('FTR', 0)):.3f}", p_ftr, "FTR", True),
        ("AST/TO", f"{_safe_float(row_c.get('AST/TO', 0)):.2f}", _compute_percentile(df_pool["AST/TO"], row_c.get("AST/TO", 0)), "AST/TO", True),
        ("Pts/Play", f"{_safe_float(row_c.get('Pts/Play', 0)):.2f}", _compute_percentile(df_pool["Pts/Play"], row_c.get("Pts/Play", 0)), "Pts/Play", True),
        (col_label("Fast_Break"), f"{_safe_float(row_c.get('Fast_Break', 0)):.1f}", _compute_percentile(df_pool["Fast_Break"], row_c.get("Fast_Break", 0)), "Fast_Break", True),
        (col_label("2nd_Chance"), f"{_safe_float(row_c.get('2nd_Chance', 0)):.1f}", _compute_percentile(df_pool["2nd_Chance"], row_c.get("2nd_Chance", 0)), "2nd_Chance", True),
        (col_label("Pts_off_TO"), f"{_safe_float(row_c.get('Pts_off_TO', 0)):.1f}", _compute_percentile(df_pool["Pts_off_TO"], row_c.get("Pts_off_TO", 0)), "Pts_off_TO", True),
    ]
    pdf_adv_metrics = []
    for m_lbl, m_val, m_pctl, pk, is_hi in adv_defs:
        tr_m, _, _ = _st(df_pool[pk], pk, m_pctl, higher=is_hi) if pk in df_pool.columns else ("", 0, None)
        pdf_adv_metrics.append({"lbl": m_lbl, "val": m_val, "pctl": m_pctl, "tr": tr_m})

    pdf_zone_list = [
        {
            "key": z_key, "label": zone_stats[z_key]["label"],
            "fgm": zone_stats[z_key]["fgm"], "fga": zone_stats[z_key]["fga"],
            "efg": zone_stats[z_key]["efg"], "share": zone_stats[z_key]["share"],
            "pctl": zone_stats[z_key]["pctl"], "bar": zone_stats[z_key]["bar"],
            "fill_rgba": zone_stats[z_key]["fill"],
        }
        for z_key, _, _, _, _ in zone_defs
    ]
    for pz in pdf_zone_list:
        nums = [float(x) for x in re.findall(r"[\d.]+", pz["fill_rgba"])]
        pz["fill_rgba"] = [nums[0] / 255.0, nums[1] / 255.0, nums[2] / 255.0, nums[3]] if len(nums) == 4 else [0.85, 0.85, 0.85, 0.5]

    return {
        "league": league, "season": season, "player": sel_player, "team": sel_team,
        "gp": gp, "mpg": mpg, "pts_g": _safe_float(row_c.get("PTS", 0)),
        "tags": tags, "team_logo": team_logo, "zone_list": pdf_zone_list,
        "splits_data": pdf_splits, "radar_labels": radar_labels, "radar_pctls": radar_pctls,
        "np_data": pdf_np_data, "adv_metrics": pdf_adv_metrics,
        "labels": {
            "pc_badge": t("pc_badge"), "pc_games": t("pc_games"), "pc_mpg": t("pc_mpg"),
            "pc_where_shoots": t("pc_where_shoots"), "pc_court_sub": t("pc_court_sub"),
            "pc_zone": t("pc_zone"), "pc_share_shots": t("pc_share_shots"), "pc_efg_rank": t("pc_efg_rank"),
            "pc_shooting_splits": t("pc_shooting_splits"), "pc_att_game": t("pc_att_game"),
            "pc_efficiency": t("pc_efficiency"), "pc_volume": t("pc_volume"),
            "pc_radar_title": t("pc_radar_title"), "pc_radar_sub": t("pc_radar_sub"),
            "pc_np_title": t("pc_np_title"), "pc_no_np_data": t("pc_no_np_data"),
            "pc_adv_sit_title": t("pc_adv_sit_title"),
            "pc_finishing": t("pc_finishing"), "pc_spacing": t("pc_spacing"),
            "pc_footer_note": t("pc_footer_note", min_gp=min_gp_pool),
            "off_np_lbl": col_label("Off_NP"), "def_np_lbl": col_label("Def_NP"),
            "zone_rim": t("zone_rim"), "zone_paint": t("zone_paint"), "zone_mr": t("zone_mr"),
            "zone_cor3": t("zone_cor3"), "zone_atb3": t("zone_atb3"),
        },
    }