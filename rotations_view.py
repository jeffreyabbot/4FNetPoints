import base64
import io
import json
import re
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from PIL import Image
from matplotlib.figure import Figure
from matplotlib.patches import FancyBboxPatch, Rectangle
from matplotlib.offsetbox import OffsetImage, AnnotationBbox

from translations import t


def _stint_palette(val, max_abs, is_pm=True):
    eps = 0.4 if is_pm else 0.08
    if abs(val) <= eps:
        return "#dcd7cc", "#1e2130"
    ratio = min(1.0, abs(val) / max(max_abs, 1.0))
    if val > 0:
        if ratio <= 0.35:
            return "#c3dbc7", "#1e2130"
        if ratio <= 0.70:
            return "#74b486", "#1e2130"
        return "#2e8b57", "#ffffff"
    else:
        if ratio <= 0.35:
            return "#e6c5bc", "#1e2130"
        if ratio <= 0.70:
            return "#d97c6b", "#ffffff"
        return "#c0392b", "#ffffff"


def _fmt_clock(abs_min, is_end=False):
    if abs_min <= 40.0:
        if is_end and abs_min in (10.0, 20.0, 30.0, 40.0):
            q = int(abs_min // 10)
            rem = 0.0
        else:
            q = min(4, int(abs_min // 10) + 1)
            rem = max(0.0, (q * 10.0) - abs_min)
        q_lbl = f"Q{q}"
    else:
        ot_off = abs_min - 40.0
        ot_num = int((ot_off - (0.001 if is_end and ot_off % 5 == 0 else 0)) // 5) + 1
        rem = max(0.0, (40.0 + ot_num * 5.0) - abs_min)
        q_lbl = f"OT{ot_num}"
    mins = int(rem)
    secs = int(round((rem - mins) * 60))
    if secs == 60:
        mins += 1
        secs = 0
    return f"{q_lbl} {mins:02d}:{secs:02d}"


def _resolve_team_rows(df_stints, t1_name, t2_name, norm_fn):
    st_teams = df_stints["Team"].dropna().unique().tolist()
    n1, n2 = norm_fn(t1_name), norm_fn(t2_name)

    def _pick(target_n, fallback_idx):
        for st_t in st_teams:
            if norm_fn(st_t) == target_n:
                return st_t
        for st_t in st_teams:
            nst = norm_fn(st_t)
            if target_n in nst or nst in target_n:
                return st_t
        return st_teams[fallback_idx] if fallback_idx < len(st_teams) else target_n

    st_t1 = _pick(n1, 0)
    st_t2 = _pick(n2, 1 if len(st_teams) > 1 else 0)
    return df_stints[df_stints["Team"] == st_t1].copy(), df_stints[df_stints["Team"] == st_t2].copy()


def _order_players(df_t, sort_mode):
    if df_t.empty:
        return []
    df_t = df_t.copy()
    df_t["_dur"] = df_t["End_Min"] - df_t["Start_Min"]
    agg = df_t.groupby("Player", as_index=False).agg(
        total_min=("_dur", "sum"),
        first_in=("Start_Min", "min"),
    )
    if sort_mode == "minutes":
        agg = agg.sort_values(["total_min", "first_in"], ascending=[False, True])
    else:
        agg = agg.sort_values(["first_in", "total_min"], ascending=[True, False])
    return agg["Player"].tolist()


def _build_plotly_team_rotations(df_t, team_name, accent_color, metric_col, is_pm, max_abs, game_end_min, sort_mode):
    players_order = _order_players(df_t, sort_mode)
    if not players_order:
        return None

    y_map = {p: idx for idx, p in enumerate(players_order)}
    df_t = df_t.copy()
    df_t["_dur"] = df_t["End_Min"] - df_t["Start_Min"]

    # Totals per jugador (minuts i suma del valor mostrat)
    p_totals = {}
    for p in players_order:
        sub = df_t[df_t["Player"] == p]
        tot_m = sub["_dur"].sum()
        tot_v = sub[metric_col].sum()
        p_totals[p] = (tot_m, tot_v)

    y_vals, widths, bases, colors, text_inside, text_colors, hovers = [], [], [], [], [], [], []
    for _, row in df_t.iterrows():
        p = row["Player"]
        dur = float(row["End_Min"] - row["Start_Min"])
        if dur <= 0.02:
            continue
        val = float(row[metric_col])
        bg, fg = _stint_palette(val, max_abs, is_pm=is_pm)
        val_txt = f"{int(round(val)):+d}" if (is_pm and round(val) != 0) else ("0" if is_pm else f"{val:+.1f}")

        y_vals.append(y_map[p])
        widths.append(dur)
        bases.append(float(row["Start_Min"]))
        colors.append(bg)
        text_colors.append(fg)
        text_inside.append(val_txt if dur >= 1.75 else "")

        t_start = _fmt_clock(float(row["Start_Min"]), is_end=False)
        t_end = _fmt_clock(float(row["End_Min"]), is_end=True)
        pm_v = int(round(float(row["Plus_Minus"])))
        l_np = float(row.get("Lineup_Total_NP", 0.0))
        i_np = float(row.get("Ind_Total_NP", 0.0))
        hovers.append(
            f"<b>{p}</b><br>{t_start} → {t_end} ({dur:.1f} {t('rot_min_short')})<br>"
            f"+/-: <b>{pm_v:+d}</b> | Lineup NP: <b>{l_np:+.2f}</b> | Ind NP: <b>{i_np:+.2f}</b>"
        )

    fig = go.Figure()
    fig.add_trace(go.Bar(
        y=y_vals,
        x=widths,
        base=bases,
        orientation="h",
        marker=dict(color=colors, line=dict(color="#faf8f5", width=1.2)),
        text=text_inside,
        textposition="inside",
        insidetextanchor="middle",
        textfont=dict(size=11, color=text_colors, weight="bold"),
        hovertext=hovers,
        hoverinfo="text",
        showlegend=False,
        width=0.68,
    ))

    # Línies verticals de quarts i mitja part
    q_marks = [0, 10, 20, 30, 40]
    if game_end_min > 40.5:
        n_ot = int(round((game_end_min - 40.0) / 5.0))
        for k in range(1, n_ot + 1):
            q_marks.append(40 + k * 5)

    for qm in q_marks:
        is_half = (qm == 20)
        fig.add_vline(
            x=qm,
            line_dash="dash" if is_half else "solid",
            line_color="#5c6670" if is_half else "#d8d2c7",
            line_width=1.5 if is_half else 1.0,
        )

    # Etiquetes Q1, Q2, Q3, Q4, OT...
    q_centers = [(5, "Q1"), (15, "Q2"), (25, "Q3"), (35, "Q4")]
    if game_end_min > 40.5:
        n_ot = int(round((game_end_min - 40.0) / 5.0))
        for k in range(1, n_ot + 1):
            q_centers.append((40 + (k - 0.5) * 5, f"OT{k}"))

    # Totals per jugador a la dreta
    annotations = []
    for p in players_order:
        tm_v, tv = p_totals[p]
        tv_txt = f"{int(round(tv)):+d}" if is_pm else f"{tv:+.1f}"
        annotations.append(dict(
            x=game_end_min + 0.6,
            y=y_map[p],
            text=f"<b>{tm_v:.0f}m</b> | {tv_txt}",
            showarrow=False,
            xanchor="left",
            font=dict(size=10, color="#4a5568"),
        ))

    row_h = 34
    fig_h = max(280, len(players_order) * row_h + 70)

    fig.update_layout(
        barmode="overlay",
        height=fig_h,
        margin=dict(l=140, r=85, t=22, b=36),
        plot_bgcolor="#faf8f5",
        paper_bgcolor="#faf8f5",
        xaxis=dict(
            range=[0, game_end_min + 5.0],
            tickvals=[c[0] for c in q_centers],
            ticktext=[c[1] for c in q_centers],
            tickfont=dict(size=11, color="#555", weight="bold"),
            showgrid=False,
            zeroline=False,
            fixedrange=True,
        ),
        yaxis=dict(
            tickvals=list(range(len(players_order))),
            ticktext=[f"<b>{p}</b>" for p in players_order],
            autorange="reversed",
            tickfont=dict(size=11, color="#1e2130"),
            showgrid=True,
            gridcolor="#ede8df",
            fixedrange=True,
        ),
        annotations=annotations,
        shapes=[
            dict(
                type="line", x0=0, x1=game_end_min, y0=-0.65, y1=-0.65,
                line=dict(color=accent_color, width=3),
            )
        ],
    )
    return fig


@st.cache_data(max_entries=10, ttl=600, show_spinner=False)
def _generate_rotations_pdf_bytes(payload_json):
    d = json.loads(payload_json)
    fig = Figure(figsize=(11.0, 14.5), dpi=150, facecolor="#f4f1ea")
    ax = fig.add_axes([0.0, 0.0, 1.0, 1.0])
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")

    def _pill(x, y, txt, bg, fg="white", fs=7.8, ha="left"):
        ax.text(
            x, y, txt, color=fg, fontsize=fs, fontweight="bold",
            ha=ha, va="center",
            bbox=dict(boxstyle="round,pad=0.28", facecolor=bg, edgecolor="none"),
        )

    # --- CAPÇALERA ---
    _pill(3.5, 96.2, f"{d['league'].upper()} {d['season']} · {d['round']}", "#e66c2c", fs=8.0)
    _pill(96.5, 96.2, d["metric_label"], "#1e2130", fs=8.0, ha="right")
    ax.text(3.5, 93.0, d["rot_title"], color="#1e2130", fontsize=18.0, fontweight="bold", va="center")
    ax.text(3.5, 90.6, d["rot_sub"], color="#555", fontsize=8.3, va="center")

    def _draw_team_panel(team_data, y_top, y_bot, accent_hex):
        players = team_data["players"]
        stints = team_data["stints"]
        totals = team_data["totals"]
        n_p = max(1, len(players))
        game_end = d["game_end_min"]
        is_pm = d["is_pm"]
        max_abs = d["max_abs"]

        # Header de l'equip
        if team_data.get("logo"):
            try:
                b64_data = team_data["logo"].split(",", 1)[-1]
                img = Image.open(io.BytesIO(base64.b64decode(b64_data))).convert("RGBA")
                im_box = OffsetImage(img, zoom=min(30.0 / max(img.size), 0.55))
                ax.add_artist(AnnotationBbox(im_box, (5.2, y_top - 1.5), frameon=False))
            except Exception:
                pass
        ax.text(8.2, y_top - 1.5, team_data["name"], color=accent_hex, fontsize=13.5, fontweight="bold", va="center")
        ax.text(96.5, y_top - 1.5, str(team_data["score"]), color=accent_hex, fontsize=15.0, fontweight="bold", va="center", ha="right")
        ax.plot([3.5, 96.5], [y_top - 3.3, y_top - 3.3], color=accent_hex, lw=2.2)

        # Caixa crema de rotacions
        box_y_top = y_top - 3.5
        box_y_bot = y_bot + 1.5
        ax.add_patch(FancyBboxPatch(
            (3.5, box_y_bot), 93.0, box_y_top - box_y_bot,
            boxstyle="round,pad=0.2,rounding_size=0.8",
            facecolor="#faf8f5", edgecolor="#ded8cc", lw=0.9,
        ))

        x_left = 18.0
        x_right = 88.5
        x_span = x_right - x_left
        row_step = (box_y_top - box_y_bot - 1.2) / n_p
        p_idx = {p: i for i, p in enumerate(players)}

        # Reixa vertical de quarts
        q_marks = [0, 10, 20, 30, 40]
        if game_end > 40.5:
            for k in range(1, int(round((game_end - 40.0) / 5.0)) + 1):
                q_marks.append(40 + k * 5)

        for qm in q_marks:
            qx = x_left + (qm / game_end) * x_span
            ax.plot([qx, qx], [box_y_bot, box_y_top], color="#6c757d" if qm == 20 else "#dcd6ca", ls="--" if qm == 20 else "-", lw=1.0 if qm == 20 else 0.7, zorder=2)

        q_centers = [(5, "Q1"), (15, "Q2"), (25, "Q3"), (35, "Q4")]
        if game_end > 40.5:
            for k in range(1, int(round((game_end - 40.0) / 5.0)) + 1):
                q_centers.append((40 + (k - 0.5) * 5, f"OT{k}"))
        for qc, ql in q_centers:
            ax.text(x_left + (qc / game_end) * x_span, box_y_bot - 1.0, ql, color="#555", fontsize=7.5, fontweight="bold", ha="center", va="center")

        # Files de jugadors
        for p in players:
            i = p_idx[p]
            cy = box_y_top - 0.6 - (i + 0.5) * row_step
            if i < n_p - 1:
                ly = cy - row_step / 2.0
                ax.plot([4.0, 96.0], [ly, ly], color="#ece7de", lw=0.6, zorder=1)
            ax.text(17.2, cy, p, color="#1e2130", fontsize=7.5, fontweight="bold", ha="right", va="center")
            tm_v, tv = totals[p]
            tv_txt = f"{int(round(tv)):+d}" if is_pm else f"{tv:+.1f}"
            ax.text(95.8, cy, f"{tm_v:.0f}m | {tv_txt}", color="#4a5568", fontsize=7.0, fontweight="bold", ha="right", va="center")

        # Barres de stints
        bar_h = min(row_step * 0.68, 2.2)
        for st_row in stints:
            p = st_row["player"]
            if p not in p_idx:
                continue
            cy = box_y_top - 0.6 - (p_idx[p] + 0.5) * row_step
            sx = x_left + (st_row["start"] / game_end) * x_span
            sw = ((st_row["end"] - st_row["start"]) / game_end) * x_span
            if sw <= 0.05:
                continue
            bg, fg = _stint_palette(st_row["val"], max_abs, is_pm=is_pm)
            ax.add_patch(Rectangle((sx, cy - bar_h / 2.0), sw, bar_h, facecolor=bg, edgecolor="#faf8f5", lw=0.7, zorder=4))
            if (st_row["end"] - st_row["start"]) >= 1.75:
                vt = f"{int(round(st_row['val'])):+d}" if (is_pm and round(st_row["val"]) != 0) else ("0" if is_pm else f"{st_row['val']:+.1f}")
                ax.text(sx + sw / 2.0, cy, vt, color=fg, fontsize=6.8, fontweight="bold", ha="center", va="center", zorder=5)

    _draw_team_panel(d["t1"], y_top=88.0, y_bot=46.8, accent_hex="#1e2130")
    _draw_team_panel(d["t2"], y_top=44.5, y_bot=3.8, accent_hex="#c0392b")

    ax.text(50.0, 1.4, f"4Factors Net Points · {d['t1']['name']} {d['t1']['score']} - {d['t2']['score']} {d['t2']['name']}", color="#7f8c8d", fontsize=7.5, ha="center", va="center")

    buf = io.BytesIO()
    fig.savefig(buf, format="pdf", facecolor=fig.get_facecolor())
    fig.clf()
    return buf.getvalue()


def render_rotations_view(df_stints, t1, t2, pts1, pts2, league, season, round_label, get_team_icon_fn, norm_fn):
    if df_stints is None or df_stints.empty:
        st.info(t("rot_no_data"))
        return

    st.markdown(f"#### {t('rot_title')}")
    st.caption(t("rot_sub"))

    c1, c2, c3 = st.columns([1.4, 1.3, 1.0])
    with c1:
        metric_key = st.selectbox(
            t("rot_metric"),
            ["pm", "tot_np", "shoot", "tov", "orb", "ft"],
            format_func=lambda k: {
                "pm": t("rot_m_pm"),
                "tot_np": t("rot_m_tot_np"),
                "shoot": t("rot_m_shoot"),
                "tov": t("rot_m_tov"),
                "orb": t("rot_m_orb"),
                "ft": t("rot_m_ft"),
            }[k],
            key="rot_metric_sel",
        )
    with c2:
        if metric_key != "pm":
            np_scope = st.radio(
                t("rot_scope"),
                ["Lineup", "Ind"],
                format_func=lambda x: t("rot_sc_lineup") if x == "Lineup" else t("rot_sc_ind"),
                horizontal=True,
                key="rot_scope_radio",
            )
        else:
            np_scope = "Lineup"
    with c3:
        sort_mode = st.selectbox(
            t("rot_sort"),
            ["minutes", "entry"],
            format_func=lambda x: t("rot_sort_min") if x == "minutes" else t("rot_sort_start"),
            key="rot_sort_sel",
        )

    col_map = {
        ("pm", "Lineup"): "Plus_Minus",
        ("pm", "Ind"): "Plus_Minus",
        ("tot_np", "Lineup"): "Lineup_Total_NP",
        ("tot_np", "Ind"): "Ind_Total_NP",
        ("shoot", "Lineup"): "Lineup_Shooting",
        ("shoot", "Ind"): "Ind_Shooting",
        ("tov", "Lineup"): "Lineup_TOV",
        ("tov", "Ind"): "Ind_TOV",
        ("orb", "Lineup"): "Lineup_ORB",
        ("orb", "Ind"): "Ind_ORB",
        ("ft", "Lineup"): "Lineup_FT",
        ("ft", "Ind"): "Ind_FT",
    }
    metric_col = col_map[(metric_key, np_scope)]
    is_pm = (metric_key == "pm")

    df_t1, df_t2 = _resolve_team_rows(df_stints, t1, t2, norm_fn)
    game_end_min = float(df_stints["Game_End_Min"].max()) if "Game_End_Min" in df_stints.columns else 40.0
    max_abs = max(1.0, float(pd.to_numeric(df_stints[metric_col], errors="coerce").abs().quantile(0.95) or 5.0))

    t1_icon = get_team_icon_fn(t1, league)
    t2_icon = get_team_icon_fn(t2, league)

    for df_team, t_name, t_pts, t_icon, accent in [
        (df_t1, t1, pts1, t1_icon, "#1e2130"),
        (df_t2, t2, pts2, t2_icon, "#c0392b"),
    ]:
        logo_img = f'<img src="{t_icon}" style="height:34px; width:auto; object-fit:contain;">' if t_icon else ""
        st.html(
            f"""
            <div style="display:flex; justify-content:space-between; align-items:center; padding:8px 14px; background:#faf8f5; border:1px solid #e2ddd3; border-bottom:3px solid {accent}; border-radius:8px 8px 0 0; margin-top:8px;">
                <div style="display:flex; align-items:center; gap:10px;">
                    {logo_img}
                    <span style="font-size:18px; font-weight:800; color:{accent};">{t_name}</span>
                </div>
                <span style="font-size:20px; font-weight:800; color:{accent};">{t_pts}</span>
            </div>
            """
        )
        fig = _build_plotly_team_rotations(df_team, t_name, accent, metric_col, is_pm, max_abs, game_end_min, sort_mode)
        if fig is not None:
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, key=f"rot_chart_{t_name}_{metric_col}_{sort_mode}")

    # --- EXPORTAR A PDF ---
    def _pack_team(df_t, name, score, icon):
        p_ord = _order_players(df_t, sort_mode)
        df_c = df_t.copy()
        df_c["_dur"] = df_c["End_Min"] - df_c["Start_Min"]
        tots = {}
        for p in p_ord:
            sub = df_c[df_c["Player"] == p]
            tots[p] = [float(sub["_dur"].sum()), float(sub[metric_col].sum())]
        st_list = [
            {"player": r["Player"], "start": float(r["Start_Min"]), "end": float(r["End_Min"]), "val": float(r[metric_col])}
            for _, r in df_c.iterrows()
        ]
        return {"name": name, "score": int(score), "logo": icon, "players": p_ord, "totals": tots, "stints": st_list}

    m_lbl_map = {
        "pm": t("rot_m_pm"), "tot_np": t("rot_m_tot_np"), "shoot": t("rot_m_shoot"),
        "tov": t("rot_m_tov"), "orb": t("rot_m_orb"), "ft": t("rot_m_ft"),
    }
    scope_txt = "" if is_pm else f" ({t('rot_sc_lineup') if np_scope == 'Lineup' else t('rot_sc_ind')})"
    pdf_payload = {
        "league": league,
        "season": season,
        "round": round_label,
        "rot_title": t("rot_title"),
        "rot_sub": t("rot_sub"),
        "metric_label": f"{m_lbl_map[metric_key]}{scope_txt}",
        "is_pm": is_pm,
        "max_abs": max_abs,
        "game_end_min": game_end_min,
        "t1": _pack_team(df_t1, t1, pts1, t1_icon),
        "t2": _pack_team(df_t2, t2, pts2, t2_icon),
    }

    rot_sig = f"{league}_{season}_{round_label}_{t1}_{t2}_{metric_col}_{sort_mode}_{st.session_state.get('lang', 'CA')}"
    safe_fname = re.sub(r"[^A-Za-z0-9_-]+", "_", f"Rotations_{t1}_vs_{t2}_{round_label}_{metric_key}").strip("_")

    st.markdown("---")
    c_dl1, c_dl2, c_dl3 = st.columns([1, 1, 1])
    with c_dl2:
        if st.button(t("rot_prep_pdf"), use_container_width=True, key="rot_prep_pdf_btn"):
            st.session_state["rot_pdf_ready"] = {
                "sig": rot_sig,
                "bytes": _generate_rotations_pdf_bytes(json.dumps(pdf_payload, sort_keys=True)),
                "fname": f"{safe_fname}.pdf",
            }
        ready_rot = st.session_state.get("rot_pdf_ready")
        if ready_rot and ready_rot["sig"] == rot_sig:
            st.download_button(
                label=t("rot_dl_pdf"),
                data=ready_rot["bytes"],
                file_name=ready_rot["fname"],
                mime="application/pdf",
                use_container_width=True,
                key="rot_dl_pdf_btn",
            )