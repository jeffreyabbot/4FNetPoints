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
from pdf_reports import render_advanced_pdf_exporter
from translations import t, col_label
from player_card import (
    _safe_float,
    _compute_percentile,
    _trend_arrow,
    _trend_html,
    _draw_pdf_trend,
    _pctl_color,
    _pctl_txt,
    _zone_fill_color,
    _zone_bar_color,
    _svg_arc_path,
    build_fiba_court_figure,
    render_reliability_expander,
)


def _build_team_radar(axes_labels, team_pctls):
    closed_labels = axes_labels + [axes_labels[0]]
    closed_vals = team_pctls + [team_pctls[0]]
    median_vals = [50] * len(closed_labels)

    fig = go.Figure()

    fig.add_trace(go.Scatterpolar(
        r=median_vals,
        theta=closed_labels,
        name=t("pc_lg_median"),
        line=dict(color="#2b7a78", width=2),
        fillcolor="rgba(43, 122, 120, 0.12)",
        fill="toself",
        hoverinfo="skip",
    ))

    fig.add_trace(go.Scatterpolar(
        r=closed_vals,
        theta=closed_labels,
        name=t("tc_team_pctl"),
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


def build_team_figure(d):
    lbl = d["labels"]
    is_def = d.get("is_def_view", False)

    fig = Figure(figsize=(11.0, 15.5), dpi=150, facecolor="#f4f1ea")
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
    _card(2.5, 87.2, 95.0, 10.6, fc="#faf8f5")
    _pill(4.2, 95.6, f"{d['league'].upper()} {d['season']}", "#e66c2c", fs=8.0, ha="left")
    ax.text(17.5, 95.6, lbl["tc_badge"], color="#7f8c8d", fontsize=8.0, fontweight="bold", va="center")
    mode_bg = "#8e2430" if is_def else "#2b7a78"
    _pill(31.0, 95.6, lbl["zone_mode_tag"], mode_bg, fs=7.5, ha="left")
    if lbl.get("filter_tag"):
        _pill(46.0, 95.6, lbl["filter_tag"], "#1e2130", fs=7.5, ha="left")

    ax.text(
        4.2, 92.6, d["team"], color="white", fontsize=17, fontweight="bold", va="center",
        bbox=dict(boxstyle="square,pad=0.35", facecolor="#1e2130", edgecolor="none"),
    )
    ax.text(
        4.2, 89.7,
        f"{lbl['tc_record']}: {d['wins']}-{d['losses']} ({d['gp']} {lbl['pc_games']})  ·  {lbl['tc_ppg_for']}: {d['ppg']:.1f}  ·  {lbl['tc_ppg_ag']}: {d['oppg']:.1f}",
        color="#4a5568", fontsize=9.2, fontweight="bold", va="center",
    )

    tx = 4.2
    for tg in d["tags"]:
        _pill(tx, 87.9, tg, "#2b7a78", fs=7.0, ha="left")
        tx += max(11.0, len(tg) * 0.95 + 2.5)

    if d.get("team_logo"):
        try:
            b64_data = d["team_logo"].split(",", 1)[-1]
            img = Image.open(io.BytesIO(base64.b64decode(b64_data))).convert("RGBA")
            im_box = OffsetImage(img, zoom=min(68.0 / max(img.size), 0.85))
            ab = AnnotationBbox(im_box, (92.0, 92.5), frameon=False)
            ax.add_artist(ab)
        except Exception:
            pass

    # --- 2. FILA SUPERIOR ESQUERRA: PISTA FIBA + ZONES (ATAC O DEFENSA) ---
    _card(2.5, 41.2, 46.2, 44.5, fc="#ffffff")
    ax.text(4.0, 84.1, lbl["zone_title"], color="#1e2130", fontsize=9.6, fontweight="bold", va="center")
    _pill(47.4, 84.1, lbl["zone_mode_tag"], mode_bg, fs=6.8, ha="right")
    ax.text(4.0, 82.6, lbl["zone_sub"], color="#7f8c8d", fontsize=6.6, va="center")

    ax_c = fig.add_axes([0.042, 0.562, 0.425, 0.252])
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
            ha="center", va="center", fontsize=6.8, fontweight="bold", color="#1e2130", zorder=8,
            bbox=dict(boxstyle="round,pad=0.22", facecolor="white", alpha=0.90, edgecolor="#999999", lw=0.6),
        )

    _c_lbl(0.0, 2.25, lbl["zone_rim"].upper(), z_map["Rim"])
    _c_lbl(0.0, 4.65, lbl["zone_paint"].upper(), z_map["Paint"])
    _c_lbl(0.0, 6.95, lbl["zone_mr"].upper(), z_map["Mid-Range"])
    _c_lbl(0.0, 9.85, lbl["zone_atb3"].upper(), z_map["Above Break 3"])
    c3 = z_map["Corner 3"]
    ax_c.text(
        -7.05, 1.50, f"C3 {c3['efg']:.0%}" if c3["fga"] > 0 else "C3 -",
        ha="center", va="center", rotation=90, fontsize=6.3, fontweight="bold", color="#1e2130", zorder=8,
        bbox=dict(boxstyle="round,pad=0.18", facecolor="white", alpha=0.90, edgecolor="#999999", lw=0.6),
    )
    ax_c.text(
        7.05, 1.50, f"{c3['fgm']}/{c3['fga']}",
        ha="center", va="center", rotation=-90, fontsize=6.3, fontweight="bold", color="#1e2130", zorder=8,
        bbox=dict(boxstyle="round,pad=0.18", facecolor="white", alpha=0.90, edgecolor="#999999", lw=0.6),
    )

    _card(3.7, 42.1, 43.8, 13.5, fc="#faf8f5", ec="#e6e0d4", lw=0.8)
    ax.text(4.5, 54.5, lbl["pc_zone"], color="#7f8c8d", fontsize=6.8, fontweight="bold", va="center")
    ax.text(15.5, 54.5, lbl["zone_share_col"], color="#7f8c8d", fontsize=6.8, fontweight="bold", va="center")
    ax.text(46.5, 54.5, lbl["zone_rank_col"], color="#7f8c8d", fontsize=6.8, fontweight="bold", va="center", ha="right")
    ax.plot([4.3, 46.8], [53.6, 53.6], color="#d9d2c5", lw=0.8)

    for idx, z in enumerate(d["zone_list"]):
        zy = 51.9 - idx * 2.25
        ax.text(4.5, zy, z["label"], color="#1e2130", fontsize=7.4, fontweight="bold", va="center")
        ax.add_patch(Rectangle((15.5, zy - 0.45), 11.5, 0.9, facecolor="#ece7de", edgecolor="none"))
        bw = max(0.3, min(11.5, z["share"] * 11.5 * 1.4)) if z["share"] > 0 else 0
        if bw > 0:
            ax.add_patch(Rectangle((15.5, zy - 0.45), bw, 0.9, facecolor=z["bar"], edgecolor="none"))
        ax.text(27.5, zy, f"{z['share']:.0%}", color="#555", fontsize=7.0, fontweight="bold", va="center")
        efg_t = f"{z['efg']:.0%}" if z["fga"] > 0 else "-"
        pps_t = f"{2.0 * z['efg']:.2f}" if z["fga"] > 0 else "-"
        ax.text(43.3, zy, f"{efg_t} · {pps_t}  {z['fgm']}/{z['fga']}", color="#1e2130", fontsize=6.9, fontweight="bold", va="center", ha="right")
        _pill(46.4, zy, _pctl_txt(z["pctl"]), _pctl_color(z["pctl"]), fs=6.5, ha="right")

    # --- 3. FILA SUPERIOR DRETA: RADAR + NET POINTS ---
    _card(51.3, 61.5, 46.2, 24.2, fc="#ffffff")
    ax.text(52.8, 84.1, lbl["tc_radar_title"], color="#1e2130", fontsize=10.0, fontweight="bold", va="center")
    ax.text(52.8, 82.6, lbl["tc_radar_sub"], color="#7f8c8d", fontsize=6.8, va="center")

    ax_r = fig.add_axes([0.565, 0.644, 0.36, 0.148], projection="polar", facecolor="#faf8f5")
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
    ax_r.scatter(angles, d["radar_pctls"], color="#e66c2c", s=20, zorder=5)
    ax_r.set_ylim(0, 100)
    ax_r.set_yticks([25, 50, 75, 100])
    ax_r.set_yticklabels(["25", "50", "75", "100"], fontsize=6.2, color="#7f8c8d")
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
        ax_r.text(ang, r_pos, r_lbl, ha=ha, va=va, fontsize=7.2, fontweight="bold", color="#1e2130", clip_on=False)

    _card(51.3, 41.2, 46.2, 19.0, fc="#ffffff")
    ax.text(52.8, 58.7, lbl["pc_np_title"], color="#1e2130", fontsize=10.0, fontweight="bold", va="center")
    npd = d["np_data"]
    top_boxes = [
        ("Total NP", npd["tot_np"], npd["p_np_tot"], npd.get("tr_tot", "")),
        (lbl["off_np_lbl"], npd["off_np"], npd["p_off_np"], npd.get("tr_off", "")),
        (lbl["def_np_lbl"], npd["def_np"], npd["p_def_np"], npd.get("tr_def", "")),
    ]
    for idx, (b_lbl, b_val, b_p, b_tr) in enumerate(top_boxes):
        bx = 52.8 + idx * 14.8
        _card(bx, 53.0, 13.6, 4.3, fc="#faf8f5", ec="#e6e0d4", lw=0.7)
        ax.text(bx + 0.8, 56.2, b_lbl, color="#7f8c8d", fontsize=6.8, fontweight="bold", va="center")
        ax.text(bx + 0.8, 54.3, f"{b_val:+.2f}", color="#1e2130", fontsize=9.8, fontweight="bold", va="center")
        _pill(bx + 11.8, 54.3, f"P{b_p}", _pctl_color(b_p), fs=6.2, ha="right")
        _draw_pdf_trend(ax, bx + 12.7, 54.3, b_tr, ms=4.0)

    _card(52.5, 42.1, 43.8, 10.2, fc="#faf8f5", ec="#e6e0d4", lw=0.8)
    for idx, (f_lbl, f_val, f_pctl, f_tr) in enumerate(npd["factors"]):
        fy = 50.6 - idx * 2.0
        fc_bar = "#2e8b57" if f_val >= 0 else "#d9534f"
        ax.text(53.3, fy, f_lbl, color="#1e2130", fontsize=7.5, fontweight="bold", va="center")
        ax.add_patch(Rectangle((64.5, fy - 0.40), 18.0, 0.80, facecolor="#ece7de", edgecolor="none"))
        bw = min(18.0, abs(f_val) * 1.4)
        if bw > 0:
            ax.add_patch(Rectangle((64.5, fy - 0.40), bw, 0.80, facecolor=fc_bar, edgecolor="none"))
        ax.text(90.2, fy, f"{f_val:+.2f}", color=fc_bar, fontsize=7.5, fontweight="bold", va="center", ha="right")
        _pill(94.4, fy, f"P{f_pctl}", _pctl_color(f_pctl), fs=6.4, ha="right")
        _draw_pdf_trend(ax, 95.4, fy, f_tr, ms=4.0)

    ax.text(53.3, 42.9, f"{lbl['tc_net_2p']}: {npd['net_2p']:+.2f}", color="#4a5568", fontsize=7.0, fontweight="bold", va="center")
    ax.text(95.4, 42.9, f"{lbl['tc_net_3p']}: {npd['net_3p']:+.2f}", color="#4a5568", fontsize=7.0, fontweight="bold", va="center", ha="right")

    # --- 4. FILA MITJA ---
    _card(2.5, 16.2, 46.2, 23.6, fc="#ffffff")
    ax.text(4.0, 38.2, lbl["pc_shooting_splits"], color="#1e2130", fontsize=10.0, fontweight="bold", va="center")
    _card(3.7, 17.2, 43.8, 19.6, fc="#faf8f5", ec="#e6e0d4", lw=0.8)

    for idx, sp in enumerate(d["splits_data"]):
        sy = 33.4 - idx * 6.4
        ax.text(5.0, sy, sp["lbl"], color="#555", fontsize=10.5, fontweight="bold", va="center")
        ax.text(9.5, sy, f"{sp['pct']:.0%}", color="#1e2130", fontsize=13.5, fontweight="bold", va="center")
        ax.text(17.5, sy, f"{sp['att_g']:.1f} {lbl['pc_att_game']} ({sp['m']}/{sp['a']})", color="#333", fontsize=8.3, fontweight="bold", va="center")
        ax.text(41.8, sy + 1.2, lbl["pc_efficiency"], color="#777", fontsize=6.6, va="center", ha="right")
        _pill(45.5, sy + 1.2, _pctl_txt(sp["p_eff"]), _pctl_color(sp["p_eff"]), fs=6.5, ha="right")
        _draw_pdf_trend(ax, 46.5, sy + 1.2, sp.get("tr_eff", ""), ms=4.0)
        ax.text(41.8, sy - 1.2, lbl["pc_volume"], color="#777", fontsize=6.6, va="center", ha="right")
        _pill(45.5, sy - 1.2, _pctl_txt(sp["p_vol"]), _pctl_color(sp["p_vol"]), fs=6.5, ha="right")
        _draw_pdf_trend(ax, 46.5, sy - 1.2, sp.get("tr_vol", ""), ms=4.0)
        if idx < 2:
            ax.plot([4.3, 46.8], [sy - 3.1, sy - 3.1], color="#ece7de", lw=0.8)

    _card(51.3, 16.2, 46.2, 23.6, fc="#ffffff")
    ax.text(52.8, 38.2, lbl["pc_adv_sit_title"], color="#1e2130", fontsize=10.0, fontweight="bold", va="center")

    for idx, am in enumerate(d["adv_metrics"]):
        r_i = idx // 3
        c_i = idx % 3
        mx = 52.8 + c_i * 14.8
        my = 33.4 - r_i * 4.05
        _card(mx, my, 13.6, 3.3, fc="#faf8f5", ec="#e6e0d4", lw=0.7)
        ax.text(mx + 0.7, my + 2.4, am["lbl"], color="#7f8c8d", fontsize=6.4, fontweight="bold", va="center")
        ax.text(mx + 0.7, my + 0.9, am["val"], color="#1e2130", fontsize=8.6, fontweight="bold", va="center")
        _pill(mx + 11.8, my + 1.6, f"P{am['pctl']}", _pctl_color(am["pctl"]), fs=6.1, ha="right")
        _draw_pdf_trend(ax, mx + 12.7, my + 1.6, am.get("tr", ""), ms=4.0)

    # --- 5. TOP 5 JUGADORS CLAU ---
    _card(2.5, 3.5, 95.0, 11.4, fc="#ffffff")
    ax.text(4.0, 13.5, lbl["tc_top_players"], color="#1e2130", fontsize=9.8, fontweight="bold", va="center")
    _card(3.7, 4.3, 92.6, 8.2, fc="#faf8f5", ec="#e6e0d4", lw=0.8)

    cols_x = [5.0, 38.0, 48.0, 58.0, 68.0, 79.0, 91.5]
    headers = [lbl["col_player"], lbl["gp_lbl"], "MIN", "PTS", "eFG%", "USG%", "Total NP"]
    for hx, htxt in zip(cols_x, headers):
        ha = "left" if hx < 10 else "right"
        ax.text(hx, 11.5, htxt, color="#7f8c8d", fontsize=7.0, fontweight="bold", va="center", ha=ha)
    ax.plot([4.3, 95.5], [10.8, 10.8], color="#d9d2c5", lw=0.8)

    for idx, prow in enumerate(d["top_players"][:5]):
        py = 9.7 - idx * 1.25
        vals = [prow["player"], str(prow["gp"]), f"{prow['min']:.1f}", f"{prow['pts']:.1f}", f"{prow['efg']:.1%}", f"{prow['usg']:.1%}", prow["np_txt"]]
        for px, pval in zip(cols_x, vals):
            ha = "left" if px < 10 else "right"
            fw = "bold" if px < 10 or px > 85 else "normal"
            ax.text(px, py, pval, color="#1e2130", fontsize=7.5, fontweight=fw, va="center", ha=ha)

    ax.text(50.0, 1.5, f"4Factors Net Points  ·  {lbl['tc_footer_note']}", color="#7f8c8d", fontsize=7.5, ha="center", va="center")
    if lbl.get("low_sample_note"):
        ax.text(50.0, 1.5, f"{lbl['low_sample_note']}  ·  {lbl['tc_footer_note']}", color="#b03a2e", fontsize=7.5, fontweight="bold", ha="center", va="center")
    else:
        ax.text(50.0, 1.5, f"4Factors Net Points  ·  {lbl['tc_footer_note']}", color="#7f8c8d", fontsize=7.5, ha="center", va="center")
    return fig


@st.cache_data(max_entries=10, ttl=600, show_spinner=False)
def _generate_team_pdf_bytes(payload_json):
    fig = build_team_figure(json.loads(payload_json))
    buf = io.BytesIO()
    fig.savefig(buf, format="pdf", facecolor=fig.get_facecolor())
    fig.clf()
    return buf.getvalue()


def render_team_card(
    league,
    season,
    teams_list,
    df_teams_summary,
    df_league_classic,
    df_league_net,
    get_team_icon_fn,
    robust_match_fn,
    lg_effic,
    lg_orb_pct,
    get_team_prev5_fn=None,
    team_def_zones=None,
    get_player_prev5_fn=None,
    get_filtered_team_fn=None,
    
):

    if df_teams_summary is None or df_teams_summary.empty or not teams_list:
        st.warning(t("tc_no_data"))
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

    st.caption(t("tc_click_hint"))

    if "pending_tc_team" in st.session_state:
        pt = st.session_state.pop("pending_tc_team")
        if pt in teams_list:
            st.session_state["tc_team_box"] = pt
    if "tc_team_box" not in st.session_state or st.session_state["tc_team_box"] not in teams_list:
        st.session_state["tc_team_box"] = teams_list[0]

    tc_c1, tc_c2, tc_c3 = st.columns([2, 1, 1])
    with tc_c1:
        sel_team = st.selectbox(t("tc_select_team"), teams_list, key="tc_team_box")
    with tc_c2:
        res_map = {"All": t("flt_all"), "Win": t("flt_wins"), "Loss": t("flt_losses")}
        sel_res_tc = st.selectbox(
            t("flt_result"), ["All", "Win", "Loss"],
            format_func=lambda x: res_map[x], key="tc_res_box",
        )
    with tc_c3:
        ven_map = {"All": t("flt_all"), "Home": t("flt_home"), "Away": t("flt_away")}
        sel_ven_tc = st.selectbox(
            t("flt_venue"), ["All", "Home", "Away"],
            format_func=lambda x: ven_map[x], key="tc_ven_box",
        )

    try:
        if (
            st.query_params.get("view") != "team_card"
            or st.query_params.get("league") != league
            or st.query_params.get("season") != season
            or st.query_params.get("team") != sel_team
        ):
            st.query_params.update({
                "view": "team_card",
                "league": league,
                "season": season,
                "team": sel_team,
            })
    except Exception:
        pass

    is_filtered = (sel_res_tc != "All") or (sel_ven_tc != "All")
    flt_parts = []
    if sel_res_tc != "All":
        flt_parts.append(res_map[sel_res_tc].upper())
    if sel_ven_tc != "All":
        flt_parts.append(ven_map[sel_ven_tc].upper())
    filter_tag_str = " · ".join(flt_parts)

    flt_data = None
    if is_filtered and get_filtered_team_fn:
        flt_data = get_filtered_team_fn(sel_team, league, season, result_filter=sel_res_tc, venue_filter=sel_ven_tc)
        if flt_data is None:
            st.info(t("flt_no_games_team", team=sel_team))
            return
        row_t = flt_data["row_t"]
        prev5 = None
    else:
        row_t_df = df_teams_summary[df_teams_summary["Team"] == sel_team]
        if row_t_df.empty:
            st.warning(t("tc_no_data"))
            return
        row_t = row_t_df.iloc[0]
        prev5 = get_team_prev5_fn(sel_team, league, season) if get_team_prev5_fn else None

    gp = max(1, int(round(_safe_float(row_t.get("GP", 1), 1.0))))
    wins = int(round(_safe_float(row_t.get("W", 0))))
    losses = int(round(_safe_float(row_t.get("L", 0))))
    ppg = _safe_float(row_t.get("Pts_For", 0))
    oppg = _safe_float(row_t.get("Pts_Against", 0))

    f2m_g, f2a_g = _safe_float(row_t.get("f2m", 0)), _safe_float(row_t.get("f2a", 0))
    f3m_g, f3a_g = _safe_float(row_t.get("f3m", 0)), _safe_float(row_t.get("f3a", 0))
    ftm_g, fta_g = _safe_float(row_t.get("ftm", 0)), _safe_float(row_t.get("fta", 0))

    f2m_tot, f2a_tot = int(round(f2m_g * gp)), int(round(f2a_g * gp))
    f3m_tot, f3a_tot = int(round(f3m_g * gp)), int(round(f3a_g * gp))
    ftm_tot, fta_tot = int(round(ftm_g * gp)), int(round(fta_g * gp))

    f2_pct = f2m_g / f2a_g if f2a_g > 0 else 0.0
    f3_pct = f3m_g / f3a_g if f3a_g > 0 else 0.0
    ft_pct = ftm_g / fta_g if fta_g > 0 else 0.0

    df_pool = df_teams_summary.copy()
    df_pool["2P%"] = df_pool.apply(lambda x: x["f2m"] / x["f2a"] if _safe_float(x.get("f2a", 0)) > 0 else float("nan"), axis=1)
    df_pool["3P%"] = df_pool.apply(lambda x: x["f3m"] / x["f3a"] if _safe_float(x.get("f3a", 0)) > 0 else float("nan"), axis=1)
    df_pool["FT%"] = df_pool.apply(lambda x: x["ftm"] / x["fta"] if _safe_float(x.get("fta", 0)) > 0 else float("nan"), axis=1)

    pctl_2p_eff = _compute_percentile(df_pool["2P%"], f2_pct) if f2a_tot >= 1 else None
    pctl_2p_vol = _compute_percentile(df_pool["f2a"], f2a_g)
    pctl_3p_eff = _compute_percentile(df_pool["3P%"], f3_pct) if f3a_tot >= 1 else None
    pctl_3p_vol = _compute_percentile(df_pool["f3a"], f3a_g)
    pctl_ft_eff = _compute_percentile(df_pool["FT%"], ft_pct) if fta_tot >= 1 else None
    pctl_ft_vol = _compute_percentile(df_pool["fta"], fta_g)

    def _tr(col, p_now, higher=True):
        if not prev5 or col not in prev5 or pd.isna(prev5[col]):
            return "", 0, None
        p_prev = _compute_percentile(df_pool[col], prev5[col], higher_is_better=higher)
        return _trend_arrow(p_now, p_prev)

    # --- 5 ZONES (ATAC I DEFENSA) ---
    zone_defs = [
        ("Rim", t("zone_rim"), "RIM FGM", "RIM FGA", 1.0),
        ("Paint", t("zone_paint"), "PAINT FGM", "PAINT FGA", 1.0),
        ("Mid-Range", t("zone_mr"), "MR FGM", "MR FGA", 1.0),
        ("Corner 3", t("zone_cor3"), "COR3 FGM", "COR3 FGA", 1.5),
        ("Above Break 3", t("zone_atb3"), "ATB3 FGM", "ATB3 FGA", 1.5),
    ]

    team_zone_totals = {t_name: {} for t_name in teams_list}
    if df_league_classic is not None and not df_league_classic.empty:
        df_c_tot = df_league_classic.copy()
        df_c_tot["_gp"] = pd.to_numeric(df_c_tot.get("GP", 1), errors="coerce").fillna(1)
        for t_name, grp in df_c_tot.groupby("Team_Name"):
            if t_name not in team_zone_totals:
                team_zone_totals[t_name] = {}
            for z_key, _, m_col, a_col, _ in zone_defs:
                zm = (pd.to_numeric(grp.get(m_col, 0), errors="coerce").fillna(0) * grp["_gp"]).sum()
                za = (pd.to_numeric(grp.get(a_col, 0), errors="coerce").fillna(0) * grp["_gp"]).sum()
                team_zone_totals[t_name][z_key] = (int(round(zm)), int(round(za)))

    def _build_zone_dict(totals_map, is_defense=False):
        sel_z = totals_map.get(sel_team, {})
        tot_fga = sum(sel_z.get(zk, (0, 0))[1] for zk, _, _, _, _ in zone_defs)
        res_z = {}
        for z_key, z_label, _, _, efg_mult in zone_defs:
            zm_tot, za_tot = sel_z.get(z_key, (0, 0))
            z_fg_pct = zm_tot / za_tot if za_tot > 0 else 0.0
            z_efg = z_fg_pct * efg_mult
            z_share = za_tot / tot_fga if tot_fga > 0 else 0.0

            all_m = sum(totals_map[tn].get(z_key, (0, 0))[0] for tn in totals_map)
            all_a = sum(totals_map[tn].get(z_key, (0, 0))[1] for tn in totals_map)
            lg_z_efg = (all_m * efg_mult / all_a) if all_a > 0 else (0.50 if efg_mult == 1.0 else 0.52)

            team_z_efgs = [
                (totals_map[tn][z_key][0] * efg_mult / totals_map[tn][z_key][1])
                for tn in totals_map
                if z_key in totals_map[tn] and totals_map[tn][z_key][1] > 0
            ]
            z_pctl = (
                _compute_percentile(pd.Series(team_z_efgs), z_efg, higher_is_better=not is_defense)
                if (za_tot > 0 and team_z_efgs)
                else None
            )

            # En defensa invertim l'ordre (lg_z_efg - z_efg) perquè menys encert rival = verd
            c_a, c_b = (lg_z_efg, z_efg) if is_defense else (z_efg, lg_z_efg)
            res_z[z_key] = {
                "label": z_label,
                "fgm": zm_tot,
                "fga": za_tot,
                "fg_pct": z_fg_pct,
                "efg": z_efg,
                "lg_efg": lg_z_efg,
                "share": z_share,
                "pctl": z_pctl,
                "fill": _zone_fill_color(c_a, c_b, za_tot),
                "bar": _zone_bar_color(c_a, c_b, za_tot),
            }
        return res_z

    if flt_data is not None:
        off_map_use = dict(team_zone_totals)
        off_map_use[sel_team] = flt_data["off_zones"]
        def_map_use = dict(team_def_zones) if team_def_zones else {}
        def_map_use[sel_team] = flt_data["def_zones"]
    else:
        off_map_use = team_zone_totals
        def_map_use = team_def_zones if team_def_zones else {}

    off_zone_stats = _build_zone_dict(off_map_use, is_defense=False)
    def_zone_stats = _build_zone_dict(def_map_use, is_defense=True)

    # --- PERCENTILS D'EQUIP ---
    p_efg = _compute_percentile(df_pool["eFG%"], row_t["eFG%"])
    p_tov = _compute_percentile(df_pool["TO%"], row_t["TO%"], higher_is_better=False)
    p_orb = _compute_percentile(df_pool["ORB%"], row_t["ORB%"])
    p_ftr = _compute_percentile(df_pool["FTR"], row_t["FTR"])
    p_opp_efg = _compute_percentile(df_pool["Opp eFG%"], row_t["Opp eFG%"], higher_is_better=False)
    p_opp_tov = _compute_percentile(df_pool["Opp TO%"], row_t["Opp TO%"])
    p_drb = _compute_percentile(df_pool["DRB%"], row_t["DRB%"])
    p_np_tot = _compute_percentile(df_pool["Total_NP"], row_t["Total_NP"])
    p_off_np = _compute_percentile(df_pool["Off_NP"], row_t["Off_NP"])
    p_def_np = _compute_percentile(df_pool["Def_NP"], row_t["Def_NP"])
    p_off_rtg = _compute_percentile(df_pool["Off_Rtg"], row_t["Off_Rtg"])
    p_def_rtg = _compute_percentile(df_pool["Def_Rtg"], row_t["Def_Rtg"], higher_is_better=False)
    p_net_rtg = _compute_percentile(df_pool["Net_Rtg"], row_t["Net_Rtg"])
    p_pace = _compute_percentile(df_pool["Pace"], row_t["Pace"])
    p_plays = _compute_percentile(df_pool["Plays"], row_t["Plays"]) if "Plays" in df_pool.columns else 50
    p_plays_poss = _compute_percentile(df_pool["Plays_Poss"], row_t["Plays_Poss"]) if "Plays_Poss" in df_pool.columns else 50

    tags = []
    if p_off_rtg >= 75: tags.append(t("tc_tag_off"))
    if p_def_rtg >= 75: tags.append(t("tc_tag_def"))
    if p_pace >= 75:
        if p_tov <= 30:
            tags.append(t("tc_tag_fast_tov"))
        else:
            tags.append(t("tc_tag_pace"))
    elif p_pace <= 35:
        if p_plays_poss >= 70 and p_plays >= 35:
            tags.append(t("tc_tag_slow_orb"))
        else:
            tags.append(t("tc_tag_slow_style"))
    if pctl_3p_eff is not None and pctl_3p_vol >= 70 and pctl_3p_eff >= 60: tags.append(t("tc_tag_3p"))
    if off_zone_stats["Rim"]["pctl"] is not None and off_zone_stats["Rim"]["pctl"] >= 75: tags.append(t("tc_tag_rim"))
    if p_orb >= 75 or p_drb >= 75: tags.append(t("tc_tag_reb"))
    if p_opp_tov >= 75: tags.append(t("tc_tag_press"))
    if p_np_tot >= 80: tags.append(t("tc_tag_np"))
    if not tags: tags.append(t("tc_tag_balanced"))
    tags = tags[:4]


    # --- CAPÇALERA ---
    team_logo = get_team_icon_fn(sel_team, league)
    logo_html = f'<img src="{team_logo}" style="height: 76px; max-width: 115px; width: auto; object-fit: contain;">' if team_logo else ""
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
                    <span style="color:#7f8c8d; font-weight:700; font-size:12px; letter-spacing:1px;">{t("tc_badge")}</span>
                    {flt_pill_html}
                </div>
                <div style="display:inline-block; background:#1e2130; color:white; font-size:26px; font-weight:800; padding:6px 16px; border-radius:4px; line-height:1.15;">
                    {sel_team}
                </div>
                <div style="color:#4a5568; font-size:15px; font-weight:600; margin-top:8px;">
                    {t("tc_record")}: <b>{wins}-{losses}</b> ({gp} {t("pc_games")}) &nbsp;·&nbsp; {t("tc_ppg_for")}: <b>{ppg:.1f}</b> &nbsp;·&nbsp; {t("tc_ppg_ag")}: <b>{oppg:.1f}</b>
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

    # --- COS PRINCIPAL ---
    left_col, right_col = st.columns([1.05, 1.0], gap="medium")

    with left_col:
        with st.container(border=True):
            zone_side = st.radio(
                "Zone Side",
                ["offense", "defense"],
                format_func=lambda x: t("tc_zone_mode_off") if x == "offense" else t("tc_zone_mode_def"),
                horizontal=True,
                label_visibility="collapsed",
                key="tc_zone_side_radio",
            )
            is_def_view = (zone_side == "defense")
            active_zones = def_zone_stats if is_def_view else off_zone_stats

            z_title = t("tc_where_shoots_def") if is_def_view else t("tc_where_shoots")
            z_sub = t("tc_court_sub_def") if is_def_view else t("pc_court_sub")
            z_col_share = t("tc_share_shots_def") if is_def_view else t("pc_share_shots")
            z_col_rank = t("tc_efg_rank_def") if is_def_view else t("pc_efg_rank")

            st.markdown(f"#### {z_title}")
            st.caption(z_sub)
            st.plotly_chart(build_fiba_court_figure(active_zones), use_container_width=True, config={"displayModeBar": False}, key=f"tc_court_{sel_team}_{zone_side}")

            rows_html = ""
            for z_key, _, _, _, _ in zone_defs:
                z = active_zones[z_key]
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
                    <div>{z_col_share}</div>
                    <div style="text-align:right;">{z_col_rank}</div>
                </div>
                {rows_html}
            </div>
            """
            st.html(zones_table_html)

        with st.container(border=True):
            st.markdown(f"#### {t('pc_shooting_splits')}")
            splits_raw = [
                ("2P", f2_pct, f2a_g, f2m_tot, f2a_tot, pctl_2p_eff, pctl_2p_vol, "2P%", "f2a"),
                ("3P", f3_pct, f3a_g, f3m_tot, f3a_tot, pctl_3p_eff, pctl_3p_vol, "3P%", "f3a"),
                ("FT", ft_pct, fta_g, ftm_tot, fta_tot, pctl_ft_eff, pctl_ft_vol, "FT%", "fta"),
            ]
            splits_html = ""
            pdf_splits = []
            for s_lbl, s_pct, s_att_g, s_m, s_a, p_eff, p_vol, pk_e, pk_v in splits_raw:
                tr_e, d_e, pv_e = _tr(pk_e, p_eff)
                tr_v, d_v, pv_v = _tr(pk_v, p_vol)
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
            st.markdown(f"#### {t('tc_radar_title')}")
            st.caption(t("tc_radar_sub"))
            radar_labels = [
                t("tc_ax_efg"), t("tc_ax_tov"), t("tc_ax_orb"), t("tc_ax_ftr"),
                t("tc_ax_opp_efg"), t("tc_ax_opp_tov"), t("tc_ax_drb"), t("tc_ax_np"),
            ]
            radar_pctls = [p_efg, p_tov, p_orb, p_ftr, p_opp_efg, p_opp_tov, p_drb, p_np_tot]
            st.plotly_chart(_build_team_radar(radar_labels, radar_pctls), use_container_width=True, config={"displayModeBar": False})

        with st.container(border=True):
            st.markdown(f"#### {t('pc_np_title')}")
            tot_np = _safe_float(row_t["Total_NP"])
            off_np = _safe_float(row_t["Off_NP"])
            def_np = _safe_float(row_t["Def_NP"])

            tr_tot, d_tot, pv_tot = _tr("Total_NP", p_np_tot)
            tr_off, d_off, pv_off = _tr("Off_NP", p_off_np)
            tr_def, d_def, pv_def = _tr("Def_NP", p_def_np)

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
                (t("factor_Shooting"), _safe_float(row_t["Net_Shooting"]), "Net_Shooting"),
                (t("factor_Turnovers"), _safe_float(row_t["Net_TOV"]), "Net_TOV"),
                (t("factor_Rebounding"), _safe_float(row_t["Net_ORB"]), "Net_ORB"),
                (t("factor_Free Throws"), _safe_float(row_t["Net_FT"]), "Net_FT"),
            ]
            np_rows_html = ""
            pdf_np_factors = []
            for f_lbl, f_val, f_col in np_factors:
                f_pctl = _compute_percentile(df_pool[f_col], f_val)
                tr_f, d_f, pv_f = _tr(f_col, f_pctl)
                pdf_np_factors.append((f_lbl, f_val, f_pctl, tr_f))
                f_color = "#2e8b57" if f_val >= 0 else "#d9534f"
                bar_w = min(100, abs(f_val) * 7.5)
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

            net_2p = _safe_float(row_t.get("Net_2P", 0))
            net_3p = _safe_float(row_t.get("Net_3P", 0))
            attr_html = f"""
            <div style="display:flex; justify-content:space-between; margin-top:8px; padding-top:6px; font-size:12px; color:#4a5568;">
                <span><b>{t("tc_net_2p")}:</b> {net_2p:+.2f}</span>
                <span><b>{t("tc_net_3p")}:</b> {net_3p:+.2f}</span>
            </div>
            """
            st.html(f'<div style="background:#faf8f5; padding:10px 12px; border-radius:8px; border:1px solid #e6e0d4;">{np_rows_html}{attr_html}</div>')

        with st.container(border=True):
            st.markdown(f"#### {t('pc_adv_sit_title')}")
            adv_defs = [
                (t("tc_off_rtg"), f"{_safe_float(row_t['Off_Rtg']):.1f}", p_off_rtg, "Off_Rtg", True),
                (t("tc_def_rtg"), f"{_safe_float(row_t['Def_Rtg']):.1f}", p_def_rtg, "Def_Rtg", False),
                (t("tc_net_rtg"), f"{_safe_float(row_t['Net_Rtg']):+.1f}", p_net_rtg, "Net_Rtg", True),
                (t("tc_pace"), f"{_safe_float(row_t['Pace']):.1f}", p_pace, "Pace", True),
                (t("tc_plays"), f"{_safe_float(row_t.get('Plays', 0)):.1f}", p_plays, "Plays", True),
                ("eFG%", f"{_safe_float(row_t['eFG%']):.1%}", p_efg, "eFG%", True),
                ("TO%", f"{_safe_float(row_t['TO%']):.1%}", p_tov, "TO%", False),
                ("ORB%", f"{_safe_float(row_t['ORB%']):.1%}", p_orb, "ORB%", True),
                ("FTR", f"{_safe_float(row_t['FTR']):.3f}", p_ftr, "FTR", True),
                (col_label("Opp eFG%"), f"{_safe_float(row_t['Opp eFG%']):.1%}", p_opp_efg, "Opp eFG%", False),
                (col_label("Opp TO%"), f"{_safe_float(row_t['Opp TO%']):.1%}", p_opp_tov, "Opp TO%", True),
                (col_label("Opp ORB%"), f"{_safe_float(row_t['Opp ORB%']):.1%}", _compute_percentile(df_pool["Opp ORB%"], row_t["Opp ORB%"], higher_is_better=False), "Opp ORB%", False),
                (f"{col_label('Fast Break')} /100", f"{_safe_float(row_t['FB_100']):.1f}", _compute_percentile(df_pool["FB_100"], row_t["FB_100"]), "FB_100", True),
                (f"{col_label('2nd Chance')} /100", f"{_safe_float(row_t['2nd_100']):.1f}", _compute_percentile(df_pool["2nd_100"], row_t["2nd_100"]), "2nd_100", True),
                (f"{col_label('Pts off TO')} /100", f"{_safe_float(row_t['TO_Pts_100']):.1f}", _compute_percentile(df_pool["TO_Pts_100"], row_t["TO_Pts_100"]), "TO_Pts_100", True),
            ]
            cards_html = ""
            pdf_adv_metrics = []
            for m_lbl, m_val, m_pctl, pk, is_hi in adv_defs:
                tr_m, d_m, pv_m = _tr(pk, m_pctl, higher=is_hi)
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

    # --- TOP 5 JUGADORS CLAU ---
    top_players_list = []
    tp_c_source = flt_data["players_c"] if (flt_data is not None and flt_data["players_c"] is not None) else df_league_classic
    tp_n_source = flt_data["players_n"] if (flt_data is not None and flt_data["players_n"] is not None) else df_league_net

    if tp_c_source is not None and not tp_c_source.empty:
        p_col_c = next((c for c in tp_c_source.columns if c.upper() == "PLAYER"), "Player")
        df_tp = tp_c_source[tp_c_source["Team_Name"] == sel_team].copy()
        df_tp["_gp"] = pd.to_numeric(df_tp.get("GP", 0), errors="coerce").fillna(0)
        df_tp_qual = df_tp[df_tp["_gp"] >= max(1, gp // 3)]
        if df_tp_qual.empty:
            df_tp_qual = df_tp
        df_tp_qual = df_tp_qual.sort_values("PTS", ascending=False).head(5)

        df_tn = pd.DataFrame()
        if tp_n_source is not None and not tp_n_source.empty:
            p_col_n = next((c for c in tp_n_source.columns if c.upper() == "PLAYER"), "Player")
            df_tn = tp_n_source[tp_n_source["Team_Name"] == sel_team]

        for _, prow in df_tp_qual.iterrows():
            pname = str(prow[p_col_c])
            np_txt = "-"
            if not df_tn.empty:
                m_np = df_tn[df_tn[p_col_n].apply(lambda x: robust_match_fn(x, pname))]
                if not m_np.empty and "Total_NP" in m_np.columns:
                    np_txt = f"{_safe_float(m_np.iloc[0]['Total_NP']):+.2f}"
            top_players_list.append({
                "player": pname,
                "gp": int(round(_safe_float(prow.get("GP", 0)))),
                "min": _safe_float(prow.get("MIN", 0)),
                "pts": _safe_float(prow.get("PTS", 0)),
                "efg": _safe_float(prow.get("eFG%", 0)),
                "usg": _safe_float(prow.get("USG%", 0)),
                "np_txt": np_txt,
            })

    if top_players_list:
        with st.container(border=True):
            st.markdown(f"#### {t('tc_top_players')}")
            tp_rows_html = ""
            for tp in top_players_list:
                tp_rows_html += f"""
                <div style="display:grid; grid-template-columns: 2fr 0.6fr 0.8fr 0.8fr 0.9fr 0.9fr 1fr; align-items:center; padding:6px 8px; border-bottom:1px solid #ece7de; font-size:13px;">
                    <div style="font-weight:700; color:#1e2130;">{tp['player']}</div>
                    <div style="text-align:right; color:#555;">{tp['gp']}</div>
                    <div style="text-align:right; color:#555;">{tp['min']:.1f}</div>
                    <div style="text-align:right; font-weight:700; color:#1e2130;">{tp['pts']:.1f}</div>
                    <div style="text-align:right; color:#1e2130;">{tp['efg']:.1%}</div>
                    <div style="text-align:right; color:#1e2130;">{tp['usg']:.1%}</div>
                    <div style="text-align:right; font-weight:700; color:#1e2130;">{tp['np_txt']}</div>
                </div>
                """
            tp_html = f"""
            <div style="background:#faf8f5; padding:8px 12px; border-radius:8px; border:1px solid #e6e0d4;">
                <div style="display:grid; grid-template-columns: 2fr 0.6fr 0.8fr 0.8fr 0.9fr 0.9fr 1fr; padding:4px 8px; border-bottom:1px solid #d9d2c5; font-size:11px; color:#7f8c8d; font-weight:700;">
                    <div>{t("col_player")}</div>
                    <div style="text-align:right;">{col_label("GP")}</div>
                    <div style="text-align:right;">MIN</div>
                    <div style="text-align:right;">PTS</div>
                    <div style="text-align:right;">eFG%</div>
                    <div style="text-align:right;">USG%</div>
                    <div style="text-align:right;">Total NP</div>
                </div>
                {tp_rows_html}
            </div>
            """
            st.html(tp_html)

    # --- EXPORTAR A PDF (REFLECTINT ATAC O DEFENSA) ---
    def _make_team_pdf_payload(def_flag):
        sel_z_map = def_zone_stats if def_flag else off_zone_stats
        p_z_list = [
            {
                "key": z_key,
                "label": sel_z_map[z_key]["label"],
                "fgm": sel_z_map[z_key]["fgm"],
                "fga": sel_z_map[z_key]["fga"],
                "efg": sel_z_map[z_key]["efg"],
                "share": sel_z_map[z_key]["share"],
                "pctl": sel_z_map[z_key]["pctl"],
                "bar": sel_z_map[z_key]["bar"],
                "fill_rgba": sel_z_map[z_key]["fill"],
            }
            for z_key, _, _, _, _ in zone_defs
        ]
        for pz in p_z_list:
            nums = [float(x) for x in re.findall(r"[\d.]+", pz["fill_rgba"])]
            pz["fill_rgba"] = [nums[0] / 255.0, nums[1] / 255.0, nums[2] / 255.0, nums[3]] if len(nums) == 4 else [0.85, 0.85, 0.85, 0.5]

        return {
            "league": league,
            "season": season,
            "team": sel_team,
            "gp": gp,
            "wins": wins,
            "losses": losses,
            "ppg": ppg,
            "oppg": oppg,
            "tags": tags,
            "team_logo": team_logo,
            "is_def_view": def_flag,
            "zone_list": p_z_list,
            "splits_data": pdf_splits,
            "radar_labels": radar_labels,
            "radar_pctls": radar_pctls,
            "np_data": {
                "tot_np": tot_np, "p_np_tot": p_np_tot, "tr_tot": tr_tot,
                "off_np": off_np, "p_off_np": p_off_np, "tr_off": tr_off,
                "def_np": def_np, "p_def_np": p_def_np, "tr_def": tr_def,
                "factors": pdf_np_factors,
                "net_2p": net_2p,
                "net_3p": net_3p,
            },
            "adv_metrics": pdf_adv_metrics,
            "top_players": top_players_list,
            "labels": {
                "tc_badge": t("tc_badge"), "tc_record": t("tc_record"), "pc_games": t("pc_games"),
                "tc_ppg_for": t("tc_ppg_for"), "tc_ppg_ag": t("tc_ppg_ag"),
                "zone_title": t("tc_where_shoots_def") if def_flag else t("tc_where_shoots"),
                "zone_sub": t("tc_court_sub_def") if def_flag else t("pc_court_sub"),
                "zone_share_col": t("tc_share_shots_def") if def_flag else t("pc_share_shots"),
                "zone_rank_col": t("tc_efg_rank_def") if def_flag else t("pc_efg_rank"),
                "zone_mode_tag": t("tc_pdf_tag_def") if def_flag else t("tc_pdf_tag_off"),
                "pc_zone": t("pc_zone"),
                "pc_shooting_splits": t("pc_shooting_splits"), "pc_att_game": t("pc_att_game"),
                "pc_efficiency": t("pc_efficiency"), "pc_volume": t("pc_volume"),
                "tc_radar_title": t("tc_radar_title"), "tc_radar_sub": t("tc_radar_sub"),
                "pc_np_title": t("pc_np_title"), "pc_adv_sit_title": t("pc_adv_sit_title"),
                "tc_net_2p": t("tc_net_2p"), "tc_net_3p": t("tc_net_3p"),
                "tc_top_players": t("tc_top_players"), "tc_footer_note": t("tc_footer_note"),
                "off_np_lbl": col_label("Off_NP"), "def_np_lbl": col_label("Def_NP"),
                "col_player": t("col_player"), "gp_lbl": col_label("GP"),
                "zone_rim": t("zone_rim"), "zone_paint": t("zone_paint"), "zone_mr": t("zone_mr"),
                "zone_cor3": t("zone_cor3"), "zone_atb3": t("zone_atb3"),
                "filter_tag": filter_tag_str,
                "low_sample_note": low_sample_note,
            },
        }

    pdf_payload = _make_team_pdf_payload(is_def_view)
    dl_lbl = t("tc_dl_pdf_def") if is_def_view else t("tc_dl_pdf_off")
    prep_lbl_t = {"CA": "Preparar Fitxa d'Equip en PDF", "ES": "Preparar Ficha de Equipo en PDF", "EN": "Prepare Team PDF Card"}.get(
        st.session_state.get("lang", "CA"), "Prepare Team PDF Card"
    )
    side_suffix = "Defensa" if is_def_view else "Atac"
    flt_fname = f"_{sel_res_tc}_{sel_ven_tc}" if is_filtered else ""
    safe_fname = re.sub(r"[^A-Za-z0-9_-]+", "_", f"{sel_team}_{league}_{season}_{side_suffix}{flt_fname}").strip("_")
    tc_pdf_sig = f"{league}_{season}_{sel_team}_{side_suffix}_{sel_res_tc}_{sel_ven_tc}_{st.session_state.get('lang', 'CA')}"

    st.markdown("---")
    c_dl1, c_dl2, c_dl3 = st.columns([1, 1, 1])
    with c_dl2:
        if st.button(prep_lbl_t, use_container_width=True, key="tc_prep_pdf_btn"):
            st.session_state["tc_pdf_ready"] = {
                "sig": tc_pdf_sig,
                "bytes": _generate_team_pdf_bytes(json.dumps(pdf_payload, sort_keys=True)),
                "fname": f"{safe_fname}.pdf",
            }
        ready_tc = st.session_state.get("tc_pdf_ready")
        if ready_tc and ready_tc["sig"] == tc_pdf_sig:
            st.download_button(
                label=dl_lbl, data=ready_tc["bytes"], file_name=ready_tc["fname"],
                mime="application/pdf", use_container_width=True, key="tc_download_pdf_btn",
            )
    render_advanced_pdf_exporter(
        league=league,
        season=season,
        sel_team=sel_team,
        team_gp=gp,
        team_logo=team_logo,
        df_league_classic=df_league_classic,
        df_league_net=df_league_net,
        lg_effic=lg_effic,
        lg_orb_pct=lg_orb_pct,
        robust_match_fn=robust_match_fn,
        build_team_payload_fn=_make_team_pdf_payload,
        build_team_figure_fn=build_team_figure,
        get_player_prev5_fn=get_player_prev5_fn,
    )

    st.caption(t("tc_footer_note"))
    render_reliability_expander(gp, is_team=True)