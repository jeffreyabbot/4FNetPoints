import base64
import io
import itertools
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

def _resolve_np_col(metric_key, np_scope, np_phase):
    if metric_key == "presence":
        return "Plus_Minus"
    if metric_key == "pm":
        return "Plus_Minus"
    base_scope = "Lineup" if np_scope == "Lineup" else "Ind"
    phase_mid = {"Net": "", "Off": "_Off", "Def": "_Def"}[np_phase]
    m_suffix = {
        "tot_np": "Total_NP" if np_phase == "Net" else "NP",
        "shoot": "Shooting",
        "tov": "TOV",
        "orb": "ORB",
        "ft": "FT",
    }[metric_key]
    return f"{base_scope}{phase_mid}_{m_suffix}"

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
        l_off = float(row.get("Lineup_Off_NP", 0.0))
        l_def = float(row.get("Lineup_Def_NP", 0.0))
        i_np = float(row.get("Ind_Total_NP", 0.0))
        i_off = float(row.get("Ind_Off_NP", 0.0))
        i_def = float(row.get("Ind_Def_NP", 0.0))
        hovers.append(
            f"<b>{p}</b><br>{t_start} → {t_end} ({dur:.1f} {t('rot_min_short')})<br>"
            f"+/-: <b>{pm_v:+d}</b><br>"
            f"Lineup NP: <b>{l_np:+.2f}</b> ({t('rot_ph_off')}: {l_off:+.2f} | {t('rot_ph_def')}: {l_def:+.2f})<br>"
            f"Ind NP: <b>{i_np:+.2f}</b> ({t('rot_ph_off')}: {i_off:+.2f} | {t('rot_ph_def')}: {i_def:+.2f})"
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

    c1, c2, c3, c4 = st.columns([1.25, 1.1, 1.15, 0.9])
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
        if metric_key != "pm":
            np_phase = st.radio(
                t("rot_phase"),
                ["Net", "Off", "Def"],
                format_func=lambda x: {"Net": t("rot_ph_net"), "Off": t("rot_ph_off"), "Def": t("rot_ph_def")}[x],
                horizontal=True,
                key="rot_phase_radio",
            )
        else:
            np_phase = "Net"
    with c4:
        sort_mode = st.selectbox(
            t("rot_sort"),
            ["minutes", "entry"],
            format_func=lambda x: t("rot_sort_min") if x == "minutes" else t("rot_sort_start"),
            key="rot_sort_sel",
        )

    is_pm = (metric_key == "pm")
    metric_col = _resolve_np_col(metric_key, np_scope, np_phase)
    if np_phase != "Net" and metric_col not in df_stints.columns:
        st.info(t("rot_offdef_missing"))
        np_phase = "Net"
        metric_col = _resolve_np_col(metric_key, np_scope, "Net")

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
    ph_lbl = {"Net": "Net", "Off": t("rot_ph_off"), "Def": t("rot_ph_def")}[np_phase]
    scope_txt = "" if is_pm else f" ({t('rot_sc_lineup') if np_scope == 'Lineup' else t('rot_sc_ind')} · {ph_lbl})"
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
def _presence_palette(pres):
    if pres < 0.05:
        return "#f0ede6", "#999999"
    if pres < 0.25:
        return "#d8eae8", "#1e2130"
    if pres < 0.50:
        return "#93cbc6", "#1e2130"
    if pres < 0.75:
        return "#3d918c", "#ffffff"
    return "#1e5c59", "#ffffff"


def _compute_agg_player_profiles(df_stints, np_phase="Net"):
    l_col = "Lineup_Total_NP" if np_phase == "Net" else f"Lineup_{np_phase}_NP"
    i_col = "Ind_Total_NP" if np_phase == "Net" else f"Ind_{np_phase}_NP"
    has_l_col = l_col in df_stints.columns
    has_i_col = i_col in df_stints.columns

    rows = []
    for player, df_p in df_stints.groupby("Player"):
        if not player or any(k in str(player).upper() for k in ["TEAM", "EQUIP", "TOTAL"]):
            continue
        gp = int(df_p["Game_Idx"].nunique())
        if gp == 0:
            continue

        total_min = 0.0
        starter_games = 0
        clutch_ov_tot = 0.0
        clutch_avail_tot = 0.0
        real_stints_tot = 0
        pm_tot = 0.0
        lnp_tot = 0.0
        inp_tot = 0.0

        for _, df_g in df_p.groupby("Game_Idx"):
            df_g = df_g.sort_values("Start_Min")
            g_end = max(40.0, float(df_g["Game_End_Min"].iloc[0]))
            clutch_avail_tot += max(5.0, g_end - 35.0)

            intervals = []
            has_start = False
            for _, r in df_g.iterrows():
                s = float(r["Start_Min"])
                e = float(r["End_Min"])
                dur = e - s
                if dur <= 0.02:
                    continue
                total_min += dur
                pm_tot += float(r["Plus_Minus"])
                lnp_tot += float(r[l_col]) if has_l_col else float(r["Lineup_Total_NP"])
                inp_tot += float(r[i_col]) if has_i_col else float(r["Ind_Total_NP"])
                if s <= 0.15:
                    has_start = True
                clutch_ov_tot += max(0.0, min(e, g_end) - max(s, 35.0))
                intervals.append([s, e])

            if has_start:
                starter_games += 1

            if intervals:
                merged = [intervals[0]]
                for s, e in intervals[1:]:
                    if s - merged[-1][1] <= 0.15:
                        merged[-1][1] = max(merged[-1][1], e)
                    else:
                        merged.append([s, e])
                real_stints_tot += len(merged)

        if total_min <= 0.1:
            continue

        rows.append({
            "Player": player,
            "GP": gp,
            "Total_Min": total_min,
            "MPG": total_min / gp,
            "Starter_Pct": starter_games / gp,
            "Clutch_Pct": (clutch_ov_tot / clutch_avail_tot) if clutch_avail_tot > 0 else 0.0,
            "Stints_PG": real_stints_tot / gp,
            "Min_Per_Stint": (total_min / real_stints_tot) if real_stints_tot > 0 else 0.0,
            "PM_40": (pm_tot / total_min) * 40.0,
            "Lineup_NP_40": (lnp_tot / total_min) * 40.0,
            "Ind_NP_40": (inp_tot / total_min) * 40.0,
        })

    return pd.DataFrame(rows)


def _compute_agg_quarters(df_stints, n_games, n_ot_games, np_phase="Net"):
    quarters = [("Q1", 0.0, 10.0, False), ("Q2", 10.0, 20.0, False), ("Q3", 20.0, 30.0, False), ("Q4", 30.0, 40.0, False)]
    if n_ot_games > 0:
        quarters.append((f"OT ({n_ot_games})", 40.0, 999.0, True))

    ph_prefix = {"Net": "Lineup", "Off": "Lineup_Off", "Def": "Lineup_Def"}[np_phase]
    tot_col = "Lineup_Total_NP" if np_phase == "Net" else f"{ph_prefix}_NP"
    metric_cols = ["Plus_Minus", tot_col, f"{ph_prefix}_Shooting", f"{ph_prefix}_TOV", f"{ph_prefix}_ORB", f"{ph_prefix}_FT"]
    out = []

    for q_lbl, q_s, q_e, is_ot in quarters:
        acc = {m: 0.0 for m in metric_cols}
        denom_games = n_ot_games if is_ot else n_games
        if denom_games <= 0:
            continue

        for _, df_g in df_stints.groupby("Game_Idx"):
            g_end = float(df_g["Game_End_Min"].iloc[0])
            if is_ot and g_end <= 40.5:
                continue
            q_end_g = g_end if is_ot else q_e
            q_len = max(0.5, q_end_g - q_s)

            durs = (df_g["End_Min"] - df_g["Start_Min"]).values
            starts = df_g["Start_Min"].values
            ends = df_g["End_Min"].values

            ovs = []
            tot_ov = 0.0
            for s, e, dur in zip(starts, ends, durs):
                if dur <= 0.02:
                    ovs.append(0.0)
                else:
                    ov = max(0.0, min(e, q_end_g) - max(s, q_s))
                    ovs.append(ov)
                    tot_ov += ov

            if tot_ov <= 0.1:
                continue
            avg_on_court = max(1.0, tot_ov / q_len)

            for m in metric_cols:
                if m not in df_g.columns:
                    continue
                vals = df_g[m].values
                q_sum = sum(ov * (v / dur) for ov, v, dur in zip(ovs, vals, durs) if ov > 0 and dur > 0.02)
                acc[m] += q_sum / avg_on_court

        out.append({
            "Quarter": q_lbl,
            "Plus_Minus": acc["Plus_Minus"] / denom_games,
            "Total_NP": acc[tot_col] / denom_games,
            "Shooting": acc[f"{ph_prefix}_Shooting"] / denom_games,
            "TOV": acc[f"{ph_prefix}_TOV"] / denom_games,
            "ORB": acc[f"{ph_prefix}_ORB"] / denom_games,
            "FT": acc[f"{ph_prefix}_FT"] / denom_games,
        })

    return pd.DataFrame(out)


def _compute_agg_bins(df_stints, players_order, n_games, metric_col, is_presence, is_pm, is_ind, np_phase="Net"):
    l_np_col = "Lineup_Total_NP" if np_phase == "Net" else f"Lineup_{np_phase}_NP"
    i_np_col = "Ind_Total_NP" if np_phase == "Net" else f"Ind_{np_phase}_NP"
    has_lnp = l_np_col in df_stints.columns
    has_inp = i_np_col in df_stints.columns
    bins_data = []
    max_rates = []

    for p in players_order:
        df_p = df_stints[df_stints["Player"] == p]
        p_bins = []
        for b in range(20):
            b_s = b * 2.0
            b_e = b_s + 2.0
            sum_ov = 0.0
            games_set = set()
            w_metric = 0.0
            w_pm = 0.0
            w_lnp = 0.0
            w_inp = 0.0

            for _, r in df_p.iterrows():
                dur = float(r["End_Min"] - r["Start_Min"])
                if dur <= 0.02:
                    continue
                ov = max(0.0, min(float(r["End_Min"]), b_e) - max(float(r["Start_Min"]), b_s))
                if ov > 0.0:
                    sum_ov += ov
                    if ov > 0.05:
                        games_set.add(int(r["Game_Idx"]))
                    frac = ov / dur
                    w_pm += float(r["Plus_Minus"]) * frac
                    w_lnp += float(r[l_np_col] if has_lnp else r["Lineup_Total_NP"]) * frac
                    w_inp += float(r[i_np_col] if has_inp else r["Ind_Total_NP"]) * frac
                    if not is_presence:
                        w_metric += float(r[metric_col]) * frac

            pres = min(1.0, sum_ov / (2.0 * max(1, n_games)))
            rate_m = (w_metric / sum_ov) * 2.0 if (not is_presence and sum_ov > 0.1) else 0.0
            rate_pm = (w_pm / sum_ov) * 2.0 if sum_ov > 0.1 else 0.0
            rate_lnp = (w_lnp / sum_ov) * 2.0 if sum_ov > 0.1 else 0.0
            rate_inp = (w_inp / sum_ov) * 2.0 if sum_ov > 0.1 else 0.0

            if not is_presence and pres >= 0.08:
                max_rates.append(abs(rate_m))

            p_bins.append({
                "b": b, "b_s": b_s, "b_e": b_e,
                "pres": pres, "games_cnt": len(games_set),
                "rate_m": rate_m, "rate_pm": rate_pm,
                "rate_lnp": rate_lnp, "rate_inp": rate_inp,
            })
        bins_data.append((p, p_bins))

    if is_presence:
        max_abs = 1.0
    else:
        floor_v = 0.50 if is_pm else (0.12 if is_ind else 0.35)
        if max_rates:
            s_r = sorted(max_rates)
            p95 = s_r[min(len(s_r) - 1, int(len(s_r) * 0.95))]
            max_abs = max(floor_v, p95)
        else:
            max_abs = floor_v

    return bins_data, max_abs


def _agg_cell_style(cell, is_presence, is_pm, is_ind, max_abs):
    if is_presence:
        bg, fg = _presence_palette(cell["pres"])
        txt = f"{int(round(cell['pres'] * 100))}%" if cell["pres"] >= 0.05 else ""
        return bg, fg, txt

    if cell["pres"] < 0.08:
        return "#ece8df", "#999999", ""

    val = cell["rate_m"]
    eps = 0.06 if is_pm else (0.015 if is_ind else 0.04)
    if abs(val) <= eps:
        bg, fg = "#dcd7cc", "#1e2130"
    else:
        ratio = min(1.0, abs(val) / max(max_abs, 0.05))
        if val > 0:
            if ratio <= 0.35:
                bg, fg = "#c3dbc7", "#1e2130"
            elif ratio <= 0.70:
                bg, fg = "#74b486", "#1e2130"
            else:
                bg, fg = "#2e8b57", "#ffffff"
        else:
            if ratio <= 0.35:
                bg, fg = "#e6c5bc", "#1e2130"
            elif ratio <= 0.70:
                bg, fg = "#d97c6b", "#ffffff"
            else:
                bg, fg = "#c0392b", "#ffffff"

    txt = f"{val:+.2f}" if is_ind else f"{val:+.1f}"
    return bg, fg, txt


def _build_agg_rotations_plotly(bins_data, profiles_map, n_games, is_presence, is_pm, is_ind, max_abs):
    if not bins_data:
        return None

    players_order = [p for p, _ in bins_data]
    y_map = {p: idx for idx, p in enumerate(players_order)}

    y_vals, widths, bases, colors, text_inside, text_colors, hovers = [], [], [], [], [], [], []
    for p, p_bins in bins_data:
        for cell in p_bins:
            bg, fg, txt = _agg_cell_style(cell, is_presence, is_pm, is_ind, max_abs)
            y_vals.append(y_map[p])
            widths.append(2.0)
            bases.append(cell["b_s"])
            colors.append(bg)
            text_colors.append(fg)
            text_inside.append(txt)

            q_num = int(cell["b_s"] // 10) + 1
            m0 = int(cell["b_s"] % 10)
            m1 = m0 + 2
            hovers.append(
                f"<b>{p}</b> · Q{q_num} ({m0}'–{m1}')<br>"
                f"{t('rot_agg_hover_pres')}: <b>{cell['pres']:.0%}</b> ({cell['games_cnt']}/{n_games})<br>"
                f"{t('rot_agg_hover_pm2')}: <b>{cell['rate_pm']:+.2f}</b> ({cell['rate_pm']*20:+.1f} {t('rot_agg_hover_40m')})<br>"
                f"{t('rot_agg_hover_lnp2')}: <b>{cell['rate_lnp']:+.2f}</b> | {t('rot_agg_hover_inp2')}: <b>{cell['rate_inp']:+.2f}</b>"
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
        textfont=dict(size=9.5, color=text_colors, weight="bold"),
        hovertext=hovers,
        hoverinfo="text",
        showlegend=False,
        width=0.72,
    ))

    for qm in [0, 10, 20, 30, 40]:
        is_half = (qm == 20)
        fig.add_vline(
            x=qm,
            line_dash="dash" if is_half else "solid",
            line_color="#5c6670" if is_half else "#b8b1a4",
            line_width=1.6 if is_half else 1.1,
        )

    annotations = []
    for p in players_order:
        pr = profiles_map[p]
        annotations.append(dict(
            x=40.6,
            y=y_map[p],
            text=f"<b>{pr['MPG']:.1f}m</b> | {pr['Starter_Pct']:.0%}",
            showarrow=False,
            xanchor="left",
            font=dict(size=10, color="#4a5568"),
        ))

    fig_h = max(300, len(players_order) * 34 + 72)
    fig.update_layout(
        barmode="overlay",
        height=fig_h,
        margin=dict(l=145, r=90, t=22, b=36),
        plot_bgcolor="#faf8f5",
        paper_bgcolor="#faf8f5",
        xaxis=dict(
            range=[0, 45.5],
            tickvals=[5, 15, 25, 35],
            ticktext=["Q1", "Q2", "Q3", "Q4"],
            tickfont=dict(size=12, color="#1e2130", weight="bold"),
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
    )
    return fig


@st.cache_data(max_entries=10, ttl=600, show_spinner=False)
def _generate_agg_rotations_pdf_bytes(payload_json):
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
    _pill(3.5, 96.2, f"{d['league'].upper()} {d['season']}", "#e66c2c", fs=8.0)
    if d.get("filter_label"):
        _pill(17.5, 96.2, d["filter_label"], "#2b7a78", fs=7.5)
    _pill(96.5, 96.2, d["metric_label"], "#1e2130", fs=8.0, ha="right")

    if d.get("logo"):
        try:
            b64_data = d["logo"].split(",", 1)[-1]
            img = Image.open(io.BytesIO(base64.b64decode(b64_data))).convert("RGBA")
            im_box = OffsetImage(img, zoom=min(42.0 / max(img.size), 0.70))
            ax.add_artist(AnnotationBbox(im_box, (6.0, 91.6), frameon=False))
        except Exception:
            pass

    ax.text(10.0, 92.6, f"{d['team']} — {d['title']}", color="#1e2130", fontsize=16.0, fontweight="bold", va="center")
    ax.text(10.0, 90.2, d["subtitle"], color="#555", fontsize=8.3, va="center")

    # --- BLOC A: MAPA DE ROTACIÓ 0'-40' ---
    ax.text(3.5, 87.2, d["heatmap_title"], color="#1e2130", fontsize=10.2, fontweight="bold", va="center")
    ax.add_patch(FancyBboxPatch(
        (3.5, 49.0), 93.0, 36.8,
        boxstyle="round,pad=0.2,rounding_size=0.8",
        facecolor="#faf8f5", edgecolor="#ded8cc", lw=0.9,
    ))

    players_bins = d["bins"]
    n_p = max(1, len(players_bins))
    x_left, x_right = 19.0, 88.5
    bin_w = (x_right - x_left) / 20.0
    row_step = 34.8 / n_p
    y_top_grid = 84.8

    for qm in [0, 10, 20, 30, 40]:
        qx = x_left + (qm / 40.0) * (x_right - x_left)
        ax.plot([qx, qx], [49.4, 85.4], color="#5c6670" if qm == 20 else "#c8c1b4", ls="--" if qm == 20 else "-", lw=1.1 if qm == 20 else 0.8, zorder=5)
    for qc, ql in [(5, "Q1"), (15, "Q2"), (25, "Q3"), (35, "Q4")]:
        ax.text(x_left + (qc / 40.0) * (x_right - x_left), 48.0, ql, color="#1e2130", fontsize=8.0, fontweight="bold", ha="center", va="center")

    bar_h = min(row_step * 0.72, 2.2)
    for i, item in enumerate(players_bins):
        cy = y_top_grid - (i + 0.5) * row_step
        ax.text(18.2, cy, item["player"], color="#1e2130", fontsize=7.3, fontweight="bold", ha="right", va="center")
        ax.text(95.8, cy, f"{item['mpg']:.1f}m | {item['start_pct']:.0%}", color="#4a5568", fontsize=6.9, fontweight="bold", ha="right", va="center")
        for cell in item["cells"]:
            cx = x_left + cell["b"] * bin_w
            ax.add_patch(Rectangle((cx, cy - bar_h / 2.0), bin_w, bar_h, facecolor=cell["bg"], edgecolor="#faf8f5", lw=0.6, zorder=3))
            if cell["txt"]:
                ax.text(cx + bin_w / 2.0, cy, cell["txt"], color=cell["fg"], fontsize=5.6, fontweight="bold", ha="center", va="center", zorder=4)

    # --- BLOC B: BALANÇ PER QUARTS ---
    ax.text(3.5, 45.4, d["quarters_title"], color="#1e2130", fontsize=10.2, fontweight="bold", va="center")
    ax.add_patch(FancyBboxPatch(
        (3.5, 31.2), 93.0, 12.8,
        boxstyle="round,pad=0.2,rounding_size=0.8",
        facecolor="#faf8f5", edgecolor="#ded8cc", lw=0.9,
    ))
    q_xs = [5.5, 23.0, 38.0, 53.0, 68.0, 81.5, 94.5]
    q_hdrs = [d["lbl_q"], "+/-", "Total NP", d["lbl_shoot"], d["lbl_tov"], d["lbl_orb"], d["lbl_ft"]]
    for hx, ht in zip(q_xs, q_hdrs):
        ax.text(hx, 42.4, ht, color="#7f8c8d", fontsize=7.4, fontweight="bold", ha="left" if hx < 10 else "right", va="center")
    ax.plot([4.5, 95.5], [41.2, 41.2], color="#d9d2c5", lw=0.8)

    for qi, qr in enumerate(d["quarters"]):
        qy = 39.4 - qi * 1.9
        vals = [qr["Quarter"], f"{qr['Plus_Minus']:+.2f}", f"{qr['Total_NP']:+.2f}", f"{qr['Shooting']:+.2f}", f"{qr['TOV']:+.2f}", f"{qr['ORB']:+.2f}", f"{qr['FT']:+.2f}"]
        for qx, qv in zip(q_xs, vals):
            col_c = "#1e2130"
            if qx > 10:
                num_v = float(qv)
                col_c = "#2e8b57" if num_v > 0.05 else ("#c0392b" if num_v < -0.05 else "#1e2130")
            ax.text(qx, qy, qv, color=col_c, fontsize=7.8, fontweight="bold" if qx < 10 or qx == 23.0 else "normal", ha="left" if qx < 10 else "right", va="center")

    # --- BLOC C: PERFIL DE STINTS PER JUGADOR (TOP 12) ---
    ax.text(3.5, 28.6, d["table_title"], color="#1e2130", fontsize=10.2, fontweight="bold", va="center")
    ax.add_patch(FancyBboxPatch(
        (3.5, 3.6), 93.0, 23.6,
        boxstyle="round,pad=0.2,rounding_size=0.8",
        facecolor="#faf8f5", edgecolor="#ded8cc", lw=0.9,
    ))
    p_xs = [5.0, 31.0, 38.5, 47.0, 55.5, 64.0, 72.5, 81.5, 95.0]
    p_hdrs = [d["lbl_player"], "PJ", d["lbl_mpg"], d["lbl_start"], d["lbl_clutch"], d["lbl_stints"], d["lbl_mst"], d["lbl_pm40"], d["lbl_lnp40"]]
    for hx, ht in zip(p_xs, p_hdrs):
        ax.text(hx, 25.8, ht, color="#7f8c8d", fontsize=6.9, fontweight="bold", ha="left" if hx < 10 else "right", va="center")
    ax.plot([4.5, 95.5], [24.8, 24.8], color="#d9d2c5", lw=0.8)

    for pi, pr in enumerate(d["profiles"][:12]):
        py = 23.4 - pi * 1.68
        vals = [
            pr["Player"][:22], str(pr["GP"]), f"{pr['MPG']:.1f}", f"{pr['Starter_Pct']:.0%}",
            f"{pr['Clutch_Pct']:.0%}", f"{pr['Stints_PG']:.1f}", f"{pr['Min_Per_Stint']:.1f}",
            f"{pr['PM_40']:+.1f}", f"{pr['Lineup_NP_40']:+.1f}",
        ]
        for px, pv in zip(p_xs, vals):
            ax.text(px, py, pv, color="#1e2130", fontsize=7.2, fontweight="bold" if px < 10 or px > 75 else "normal", ha="left" if px < 10 else "right", va="center")

    ax.text(50.0, 1.4, f"4Factors Net Points · {d['team']} ({d['league']} {d['season']})", color="#7f8c8d", fontsize=7.5, ha="center", va="center")

    buf = io.BytesIO()
    fig.savefig(buf, format="pdf", facecolor=fig.get_facecolor())
    fig.clf()
    return buf.getvalue()


def render_aggregated_rotations_view(df_stints, n_games, n_ot_games, team_name, league, season, filter_label, get_team_icon_fn, df_lineups=None):
    if df_stints is None or df_stints.empty or n_games == 0:
        st.info(t("rot_agg_no_data"))
        return

    tab_rot, tab_lu = st.tabs([t("lu_tab_rot"), t("lu_tab_combos")])
    with tab_lu:
        _render_lineups_section(df_lineups, n_games, team_name, league, season, filter_label, get_team_icon_fn)

    with tab_rot:
        _render_agg_rot_tab(df_stints, n_games, n_ot_games, team_name, league, season, filter_label, get_team_icon_fn)


def _render_agg_rot_tab(df_stints, n_games, n_ot_games, team_name, league, season, filter_label, get_team_icon_fn):
    ot_txt = t("rot_agg_ot_note", n_ot=n_ot_games) if n_ot_games > 0 else ""
    st.markdown(f"#### {t('rot_agg_title')}")
    st.caption(t("rot_agg_sub", n_games=n_games, ot_txt=ot_txt))

    c1, c2, c3 = st.columns([1.4, 1.0, 0.9])
    with c1:
        metric_key = st.selectbox(
            t("rot_metric"),
            ["presence", "pm", "tot_np", "shoot", "tov", "orb", "ft"],
            format_func=lambda k: {
                "presence": t("rot_agg_m_pres"),
                "pm": t("rot_m_pm"),
                "tot_np": t("rot_m_tot_np"),
                "shoot": t("rot_m_shoot"),
                "tov": t("rot_m_tov"),
                "orb": t("rot_m_orb"),
                "ft": t("rot_m_ft"),
            }[k],
            key=f"agg_rot_metric_{team_name}",
        )
    with c2:
        sort_mode = st.selectbox(
            t("rot_sort"),
            ["minutes", "starter", "clutch"],
            format_func=lambda x: {
                "minutes": t("rot_sort_min"),
                "starter": t("rot_agg_sort_start"),
                "clutch": t("rot_agg_sort_clutch"),
            }[x],
            key=f"agg_rot_sort_{team_name}",
        )
    with c3:
        max_gp_p = max(1, int(df_stints.groupby("Player")["Game_Idx"].nunique().max() or 1))
        min_gp_rot = st.number_input(
            t("rot_agg_min_gp"),
            min_value=1,
            max_value=max_gp_p,
            value=1,
            step=1,
            key=f"agg_rot_mingp_{team_name}",
        )

    if metric_key not in ("presence", "pm"):
        c_sc, c_ph = st.columns(2)
        with c_sc:
            np_scope = st.radio(
                t("rot_scope"),
                ["Lineup", "Ind"],
                format_func=lambda x: t("rot_sc_lineup") if x == "Lineup" else t("rot_sc_ind"),
                horizontal=True,
                key=f"agg_rot_scope_{team_name}",
            )
        with c_ph:
            np_phase = st.radio(
                t("rot_phase"),
                ["Net", "Off", "Def"],
                format_func=lambda x: {"Net": t("rot_ph_net"), "Off": t("rot_ph_off"), "Def": t("rot_ph_def")}[x],
                horizontal=True,
                key=f"agg_rot_phase_{team_name}",
            )
    else:
        np_scope = "Lineup"
        np_phase = "Net"

    is_presence = (metric_key == "presence")
    is_pm = (metric_key == "pm")
    metric_col = _resolve_np_col(metric_key, np_scope, np_phase)

    if np_phase != "Net" and (metric_col not in df_stints.columns or float(df_stints["Lineup_Off_NP"].abs().sum()) == 0 and float(df_stints["Lineup_Def_NP"].abs().sum()) == 0):
        st.info(t("rot_offdef_missing"))
        np_phase = "Net"
        metric_col = _resolve_np_col(metric_key, np_scope, "Net")

    is_ind = (np_scope == "Ind") and not (is_presence or is_pm)

    df_profiles = _compute_agg_player_profiles(df_stints, np_phase=np_phase)
    if df_profiles.empty:
        st.info(t("rot_agg_no_data"))
        return

    df_filt = df_profiles[df_profiles["GP"] >= min_gp_rot].copy()
    if df_filt.empty:
        df_filt = df_profiles.copy()

    if sort_mode == "starter":
        df_filt = df_filt.sort_values(["Starter_Pct", "MPG"], ascending=[False, False])
    elif sort_mode == "clutch":
        df_filt = df_filt.sort_values(["Clutch_Pct", "MPG"], ascending=[False, False])
    else:
        df_filt = df_filt.sort_values(["MPG", "GP"], ascending=[False, False])

    players_order = df_filt["Player"].tolist()
    profiles_map = {r["Player"]: r for _, r in df_filt.iterrows()}
    bins_data, max_abs = _compute_agg_bins(df_stints, players_order, n_games, metric_col, is_presence, is_pm, is_ind, np_phase=np_phase)

    team_icon = get_team_icon_fn(team_name, league)
    logo_img = f'<img src="{team_icon}" style="height:36px; width:auto; object-fit:contain;">' if team_icon else ""
    flt_badge = f'<span style="background:#2b7a78; color:white; font-size:11px; font-weight:700; padding:2px 8px; border-radius:4px; margin-left:8px;">{filter_label}</span>' if filter_label else ""

    st.html(
        f"""
        <div style="display:flex; justify-content:space-between; align-items:center; padding:10px 14px; background:#faf8f5; border:1px solid #e2ddd3; border-bottom:3px solid #1e2130; border-radius:8px 8px 0 0; margin-top:8px;">
            <div style="display:flex; align-items:center; gap:10px;">
                {logo_img}
                <span style="font-size:18px; font-weight:800; color:#1e2130;">{team_name} · {t("rot_agg_heatmap_title")}</span>
                {flt_badge}
            </div>
            <span style="font-size:14px; font-weight:700; color:#4a5568;">{n_games} {t("pc_games")}</span>
        </div>
        """
    )

    fig = _build_agg_rotations_plotly(bins_data, profiles_map, n_games, is_presence, is_pm, is_ind, max_abs)
    if fig is not None:
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, key=f"agg_rot_chart_{team_name}_{metric_col}_{sort_mode}_{min_gp_rot}")

    # --- BLOC B: BALANÇ PER QUARTS ---
    df_quarters = _compute_agg_quarters(df_stints, n_games, n_ot_games, np_phase=np_phase)
    if not df_quarters.empty:
        st.markdown(f"#### {t('rot_agg_quarters_title')}")
        q_fmt = {c: "{:+.2f}" for c in ["Plus_Minus", "Total_NP", "Shooting", "TOV", "ORB", "FT"]}
        q_styler = df_quarters.style.format(q_fmt).map(
            lambda v: "color: #2e8b57; font-weight: bold;" if isinstance(v, (int, float)) and v > 0.05 else ("color: #c0392b; font-weight: bold;" if isinstance(v, (int, float)) and v < -0.05 else ""),
            subset=["Plus_Minus", "Total_NP", "Shooting", "TOV", "ORB", "FT"],
        )
        q_cfg = {
            "Quarter": st.column_config.TextColumn(t("rot_agg_col_q"), width="small"),
            "Plus_Minus": st.column_config.NumberColumn("+/-", width="small"),
            "Total_NP": st.column_config.NumberColumn("Total NP", width="small"),
            "Shooting": st.column_config.NumberColumn(t("factor_Shooting"), width="small"),
            "TOV": st.column_config.NumberColumn(t("factor_Turnovers"), width="small"),
            "ORB": st.column_config.NumberColumn(t("factor_Rebounding"), width="small"),
            "FT": st.column_config.NumberColumn(t("factor_Free Throws"), width="small"),
        }
        st.dataframe(q_styler, hide_index=True, use_container_width=False, column_config=q_cfg)

    # --- BLOC C: PERFIL DE STINTS PER JUGADOR ---
    st.markdown(f"#### {t('rot_agg_table_title')}")
    disp_cols = ["Player", "GP", "MPG", "Starter_Pct", "Clutch_Pct", "Stints_PG", "Min_Per_Stint", "PM_40", "Lineup_NP_40", "Ind_NP_40"]
    df_tbl = df_filt[disp_cols].copy()
    tbl_fmt = {
        "GP": "{:.0f}",
        "MPG": "{:.1f}",
        "Starter_Pct": "{:.0%}",
        "Clutch_Pct": "{:.0%}",
        "Stints_PG": "{:.1f}",
        "Min_Per_Stint": "{:.1f}",
        "PM_40": "{:+.1f}",
        "Lineup_NP_40": "{:+.1f}",
        "Ind_NP_40": "{:+.1f}",
    }
    tbl_styler = df_tbl.style.format(tbl_fmt).map(
        lambda v: "color: #2e8b57; font-weight: bold;" if isinstance(v, (int, float)) and v >= 3.0 else ("color: #c0392b; font-weight: bold;" if isinstance(v, (int, float)) and v <= -3.0 else ""),
        subset=["PM_40", "Lineup_NP_40"],
    )
    tbl_cfg = {
        "Player": st.column_config.TextColumn(t("col_player"), width="medium"),
        "GP": st.column_config.NumberColumn("PJ", width="small"),
        "MPG": st.column_config.NumberColumn(t("rot_agg_col_min_tot"), width="small"),
        "Starter_Pct": st.column_config.NumberColumn(t("rot_agg_col_starter"), width="small"),
        "Clutch_Pct": st.column_config.NumberColumn(t("rot_agg_col_clutch"), width="small"),
        "Stints_PG": st.column_config.NumberColumn(t("rot_agg_col_stints_pg"), width="small"),
        "Min_Per_Stint": st.column_config.NumberColumn(t("rot_agg_col_min_stint"), width="small"),
        "PM_40": st.column_config.NumberColumn(t("rot_agg_col_pm40"), width="small"),
        "Lineup_NP_40": st.column_config.NumberColumn(t("rot_agg_col_lnp40"), width="small"),
        "Ind_NP_40": st.column_config.NumberColumn(t("rot_agg_col_inp40"), width="small"),
    }
    st.dataframe(tbl_styler, hide_index=True, use_container_width=False, height=(len(df_tbl) * 36) + 45, column_config=tbl_cfg)

    # --- BLOC D: EXPORTAR A PDF ---
    m_lbl_map = {
        "presence": t("rot_agg_m_pres"), "pm": t("rot_m_pm"), "tot_np": t("rot_m_tot_np"),
        "shoot": t("rot_m_shoot"), "tov": t("rot_m_tov"), "orb": t("rot_m_orb"), "ft": t("rot_m_ft"),
    }
    ph_lbl = {"Net": "Net", "Off": t("rot_ph_off"), "Def": t("rot_ph_def")}[np_phase]
    scope_txt = "" if (is_presence or is_pm) else f" ({t('rot_sc_lineup') if np_scope == 'Lineup' else t('rot_sc_ind')} · {ph_lbl})"

    pdf_bins = []
    for p, p_bins in bins_data[:16]:
        pr = profiles_map[p]
        cells_pdf = []
        for cell in p_bins:
            bg, fg, txt = _agg_cell_style(cell, is_presence, is_pm, is_ind, max_abs)
            cells_pdf.append({"b": cell["b"], "bg": bg, "fg": fg, "txt": txt})
        pdf_bins.append({
            "player": p,
            "mpg": float(pr["MPG"]),
            "start_pct": float(pr["Starter_Pct"]),
            "cells": cells_pdf,
        })

    pdf_payload = {
        "league": league,
        "season": season,
        "team": team_name,
        "logo": team_icon,
        "filter_label": filter_label,
        "title": t("rot_agg_title"),
        "subtitle": t("rot_agg_sub", n_games=n_games, ot_txt=ot_txt),
        "metric_label": f"{m_lbl_map[metric_key]}{scope_txt}",
        "heatmap_title": t("rot_agg_heatmap_title"),
        "quarters_title": t("rot_agg_quarters_title"),
        "table_title": t("rot_agg_table_title"),
        "bins": pdf_bins,
        "quarters": df_quarters.to_dict("records"),
        "profiles": df_tbl.to_dict("records"),
        "lbl_q": t("rot_agg_col_q"),
        "lbl_shoot": t("factor_Shooting"),
        "lbl_tov": t("factor_Turnovers"),
        "lbl_orb": t("factor_Rebounding"),
        "lbl_ft": t("factor_Free Throws"),
        "lbl_player": t("col_player"),
        "lbl_mpg": t("rot_agg_col_min_tot"),
        "lbl_start": t("rot_agg_col_starter"),
        "lbl_clutch": t("rot_agg_col_clutch"),
        "lbl_stints": t("rot_agg_col_stints_pg"),
        "lbl_mst": t("rot_agg_col_min_stint"),
        "lbl_pm40": t("rot_agg_col_pm40"),
        "lbl_lnp40": t("rot_agg_col_lnp40"),
    }

    agg_sig = f"{league}_{season}_{team_name}_{filter_label}_{metric_col}_{sort_mode}_{min_gp_rot}_{np_phase}_{st.session_state.get('lang', 'CA')}"
    safe_fname = re.sub(r"[^A-Za-z0-9_-]+", "_", f"Rotacions_Agregades_{team_name}_{league}_{season}_{metric_key}").strip("_")

    st.markdown("---")
    c_dl1, c_dl2, c_dl3 = st.columns([1, 1, 1])
    with c_dl2:
        if st.button(t("rot_agg_prep_pdf"), use_container_width=True, key=f"agg_rot_prep_pdf_{team_name}"):
            st.session_state["agg_rot_pdf_ready"] = {
                "sig": agg_sig,
                "bytes": _generate_agg_rotations_pdf_bytes(json.dumps(pdf_payload, sort_keys=True)),
                "fname": f"{safe_fname}.pdf",
            }
        ready_agg = st.session_state.get("agg_rot_pdf_ready")
        if ready_agg and ready_agg["sig"] == agg_sig:
            st.download_button(
                label=t("rot_agg_dl_pdf"),
                data=ready_agg["bytes"],
                file_name=ready_agg["fname"],
                mime="application/pdf",
                use_container_width=True,
                key=f"agg_rot_dl_pdf_{team_name}",
            )
_LU_SUM_COLS = [
    "Plus_Minus", "Pts_For", "Pts_Against",
    "Lineup_Total_NP", "Lineup_Shooting", "Lineup_TOV", "Lineup_ORB", "Lineup_FT",
    "Lineup_Off_NP", "Lineup_Off_Shooting", "Lineup_Off_TOV", "Lineup_Off_ORB", "Lineup_Off_FT",
    "Lineup_Def_NP", "Lineup_Def_Shooting", "Lineup_Def_TOV", "Lineup_Def_ORB", "Lineup_Def_FT",
    "FGA_Off", "FGM_Off", "F3A_Off", "F3M_Off", "FTA_Off", "FTM_Off", "ORB_Off", "DRB_Off", "TOV_Off",
    "FGA_Def", "FGM_Def", "F3A_Def", "F3M_Def", "FTA_Def", "FTM_Def", "ORB_Def", "DRB_Def", "TOV_Def",
]

def _finalize_lu_metrics(acc, total_team_min, np_phase="Net"):
    mins = acc["MIN"]
    poss_off = acc["FGA_Off"] + 0.44 * acc["FTA_Off"] - acc["ORB_Off"] + acc["TOV_Off"]
    poss_def = acc["FGA_Def"] + 0.44 * acc["FTA_Def"] - acc["ORB_Def"] + acc["TOV_Def"]
    off_rtg = (100.0 * acc["Pts_For"] / poss_off) if poss_off > 0.5 else 0.0
    def_rtg = (100.0 * acc["Pts_Against"] / poss_def) if poss_def > 0.5 else 0.0
    tov_den = acc["FGA_Off"] + 0.44 * acc["FTA_Off"] + acc["TOV_Off"]
    orb_den = acc["ORB_Off"] + acc["DRB_Def"]

    pre = {"Net": "Lineup", "Off": "Lineup_Off", "Def": "Lineup_Def"}[np_phase]
    tot_k = "Lineup_Total_NP" if np_phase == "Net" else f"{pre}_NP"
    return {
        "GP": len(acc["games"]),
        "MIN": mins,
        "Min_Pct": (mins / total_team_min) if total_team_min > 0 else 0.0,
        "Plus_Minus": acc["Plus_Minus"],
        "Off_Rtg": off_rtg,
        "Def_Rtg": def_rtg,
        "Net_Rtg": off_rtg - def_rtg,
        "eFG%": ((acc["FGM_Off"] + 0.5 * acc["F3M_Off"]) / acc["FGA_Off"]) if acc["FGA_Off"] > 0 else 0.0,
        "Opp_eFG%": ((acc["FGM_Def"] + 0.5 * acc["F3M_Def"]) / acc["FGA_Def"]) if acc["FGA_Def"] > 0 else 0.0,
        "TO%": (acc["TOV_Off"] / tov_den) if tov_den > 0 else 0.0,
        "ORB%": (acc["ORB_Off"] / orb_den) if orb_den > 0 else 0.0,
        "NP_40": (acc.get(tot_k, 0.0) / mins * 40.0) if mins > 0.1 else 0.0,
        "Shoot_40": (acc.get(f"{pre}_Shooting", 0.0) / mins * 40.0) if mins > 0.1 else 0.0,
        "TOV_40": (acc.get(f"{pre}_TOV", 0.0) / mins * 40.0) if mins > 0.1 else 0.0,
        "ORB_40": (acc.get(f"{pre}_ORB", 0.0) / mins * 40.0) if mins > 0.1 else 0.0,
        "FT_40": (acc.get(f"{pre}_FT", 0.0) / mins * 40.0) if mins > 0.1 else 0.0,
    }


def _aggregate_combos(df_lu, combo_size, np_phase="Net"):
    df_5 = df_lu[df_lu["Num_Players"] == 5].copy()
    if df_5.empty:
        return pd.DataFrame()
    df_5["_dur"] = df_5["End_Min"] - df_5["Start_Min"]
    df_5 = df_5[df_5["_dur"] > 0.01]
    total_team_min = float(df_5["_dur"].sum())

    buckets = {}
    for _, r in df_5.iterrows():
        players = [p.strip() for p in str(r["Lineup"]).split("|") if p.strip()]
        if len(players) < combo_size:
            continue
        dur = float(r["_dur"])
        g_id = int(r["Game_Idx"])
        for comb in itertools.combinations(players, combo_size):
            b = buckets.get(comb)
            if b is None:
                b = {"MIN": 0.0, "games": set()}
                for c in _LU_SUM_COLS:
                    b[c] = 0.0
                buckets[comb] = b
            b["MIN"] += dur
            b["games"].add(g_id)
            for c in _LU_SUM_COLS:
                if c in r:
                    b[c] += float(r[c])

    out = []
    for comb, acc in buckets.items():
        row_m = _finalize_lu_metrics(acc, total_team_min, np_phase=np_phase)
        row_m["Combo"] = " + ".join(comb)
        out.append(row_m)
    return pd.DataFrame(out)


def _compute_on_off(df_lu, np_phase="Net"):
    df_v = df_lu.copy()
    df_v["_dur"] = df_v["End_Min"] - df_v["Start_Min"]
    df_v = df_v[df_v["_dur"] > 0.01]
    if df_v.empty:
        return pd.DataFrame()

    tot = {"MIN": float(df_v["_dur"].sum()), "games": set(df_v["Game_Idx"].astype(int).tolist())}
    for c in _LU_SUM_COLS:
        tot[c] = float(df_v[c].sum()) if c in df_v.columns else 0.0

    on_buckets = {}
    for _, r in df_v.iterrows():
        players = [p.strip() for p in str(r["Lineup"]).split("|") if p.strip()]
        dur = float(r["_dur"])
        g_id = int(r["Game_Idx"])
        for p in players:
            b = on_buckets.get(p)
            if b is None:
                b = {"MIN": 0.0, "games": set()}
                for c in _LU_SUM_COLS:
                    b[c] = 0.0
                on_buckets[p] = b
            b["MIN"] += dur
            b["games"].add(g_id)
            for c in _LU_SUM_COLS:
                if c in r:
                    b[c] += float(r[c])

    rows = []
    for p, on_acc in on_buckets.items():
        off_acc = {"MIN": max(0.0, tot["MIN"] - on_acc["MIN"]), "games": tot["games"]}
        for c in _LU_SUM_COLS:
            off_acc[c] = tot[c] - on_acc[c]

        m_on = _finalize_lu_metrics(on_acc, tot["MIN"], np_phase=np_phase)
        m_off = _finalize_lu_metrics(off_acc, tot["MIN"], np_phase=np_phase)
        has_off = off_acc["MIN"] >= 1.0

        rows.append({
            "Player": p,
            "GP": m_on["GP"],
            "MIN_On": m_on["MIN"],
            "MIN_Off": m_off["MIN"],
            "Net_On": m_on["Net_Rtg"],
            "Net_Off": m_off["Net_Rtg"] if has_off else 0.0,
            "Diff_Net": (m_on["Net_Rtg"] - m_off["Net_Rtg"]) if has_off else 0.0,
            "eFG_On": m_on["eFG%"],
            "eFG_Off": m_off["eFG%"] if has_off else 0.0,
            "Opp_eFG_On": m_on["Opp_eFG%"],
            "Opp_eFG_Off": m_off["Opp_eFG%"] if has_off else 0.0,
            "NP_On": m_on["NP_40"],
            "NP_Off": m_off["NP_40"] if has_off else 0.0,
            "Diff_NP": (m_on["NP_40"] - m_off["NP_40"]) if has_off else 0.0,
        })
    return pd.DataFrame(rows)

@st.cache_data(max_entries=10, ttl=600, show_spinner=False)
def _generate_lineups_pdf_bytes(payload_json):
    d = json.loads(payload_json)
    fig = Figure(figsize=(11.0, 14.5), dpi=150, facecolor="#f4f1ea")
    ax = fig.add_axes([0.0, 0.0, 1.0, 1.0])
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")

    def _pill(x, y, txt, bg, fg="white", fs=7.8, ha="left"):
        ax.text(x, y, txt, color=fg, fontsize=fs, fontweight="bold", ha=ha, va="center",
                bbox=dict(boxstyle="round,pad=0.28", facecolor=bg, edgecolor="none"))

    _pill(3.5, 96.2, f"{d['league'].upper()} {d['season']}", "#e66c2c", fs=8.0)
    if d.get("filter_label"):
        _pill(17.5, 96.2, d["filter_label"], "#2b7a78", fs=7.5)
    _pill(96.5, 96.2, d["games_badge"], "#1e2130", fs=8.0, ha="right")

    if d.get("logo"):
        try:
            b64_data = d["logo"].split(",", 1)[-1]
            img = Image.open(io.BytesIO(base64.b64decode(b64_data))).convert("RGBA")
            ax.add_artist(AnnotationBbox(OffsetImage(img, zoom=min(42.0 / max(img.size), 0.70)), (6.0, 91.6), frameon=False))
        except Exception:
            pass

    ax.text(10.0, 92.6, f"{d['team']} — {d['title']}", color="#1e2130", fontsize=16.0, fontweight="bold", va="center")
    ax.text(10.0, 90.2, d["subtitle"], color="#555", fontsize=8.3, va="center")

    def _draw_combo_panel(title, rows, y_top, y_bot, max_rows):
        ax.text(3.5, y_top + 1.2, title, color="#1e2130", fontsize=10.2, fontweight="bold", va="center")
        ax.add_patch(FancyBboxPatch((3.5, y_bot), 93.0, y_top - y_bot,
                                    boxstyle="round,pad=0.2,rounding_size=0.8",
                                    facecolor="#faf8f5", edgecolor="#ded8cc", lw=0.9))
        xs = [4.8, 52.0, 58.0, 64.5, 71.0, 77.5, 84.0, 90.0, 95.5]
        hdrs = [d["lbl_combo"], "PJ", "MIN", "+/-", "Off", "Def", "Net", "eFG%", "NP/40"]
        hy = y_top - 1.4
        for hx, ht in zip(xs, hdrs):
            ax.text(hx, hy, ht, color="#7f8c8d", fontsize=7.0, fontweight="bold", ha="left" if hx < 10 else "right", va="center")
        ax.plot([4.3, 95.7], [hy - 1.0, hy - 1.0], color="#d9d2c5", lw=0.8)

        step = (hy - 1.8 - y_bot) / max(1, max_rows)
        for idx, r in enumerate(rows[:max_rows]):
            ry = hy - 2.0 - idx * step
            vals = [
                r["Combo"][:46], str(r["GP"]), f"{r['MIN']:.1f}", f"{r['Plus_Minus']:+.0f}",
                f"{r['Off_Rtg']:.1f}", f"{r['Def_Rtg']:.1f}", f"{r['Net_Rtg']:+.1f}",
                f"{r['eFG%']:.1%}", f"{r['NP_40']:+.1f}",
            ]
            for px, pv in zip(xs, vals):
                col = "#1e2130"
                if px in (64.5, 84.0, 95.5):
                    nv = float(pv)
                    col = "#2e8b57" if nv > 0.2 else ("#c0392b" if nv < -0.2 else "#1e2130")
                ax.text(px, ry, pv, color=col, fontsize=7.0, fontweight="bold" if px < 10 or px in (64.5, 84.0, 95.5) else "normal",
                        ha="left" if px < 10 else "right", va="center")

    _draw_combo_panel(d["lbl_top5"], d["top5"], y_top=86.2, y_bot=61.0, max_rows=9)
    _draw_combo_panel(d["lbl_top2"], d["top2"], y_top=57.2, y_bot=33.0, max_rows=9)

    # Panel On / Off
    ax.text(3.5, 30.4, d["lbl_onoff"], color="#1e2130", fontsize=10.2, fontweight="bold", va="center")
    ax.add_patch(FancyBboxPatch((3.5, 3.6), 93.0, 25.4,
                                boxstyle="round,pad=0.2,rounding_size=0.8",
                                facecolor="#faf8f5", edgecolor="#ded8cc", lw=0.9))
    oxs = [4.8, 30.0, 38.0, 47.0, 56.0, 65.5, 75.5, 85.5, 95.5]
    ohdrs = [d["lbl_player"], "MIN On", "MIN Off", "Net ON", "Net OFF", "Diff Net", "NP ON", "NP OFF", "Diff NP"]
    ohy = 27.6
    for hx, ht in zip(oxs, ohdrs):
        ax.text(hx, ohy, ht, color="#7f8c8d", fontsize=6.9, fontweight="bold", ha="left" if hx < 10 else "right", va="center")
    ax.plot([4.3, 95.7], [26.6, 26.6], color="#d9d2c5", lw=0.8)

    for idx, r in enumerate(d["onoff"][:12]):
        ry = 25.1 - idx * 1.78
        vals = [
            r["Player"][:22], f"{r['MIN_On']:.1f}", f"{r['MIN_Off']:.1f}",
            f"{r['Net_On']:+.1f}", f"{r['Net_Off']:+.1f}", f"{r['Diff_Net']:+.1f}",
            f"{r['NP_On']:+.1f}", f"{r['NP_Off']:+.1f}", f"{r['Diff_NP']:+.1f}",
        ]
        for px, pv in zip(oxs, vals):
            col = "#1e2130"
            if px in (65.5, 95.5):
                nv = float(pv)
                col = "#2e8b57" if nv > 0.2 else ("#c0392b" if nv < -0.2 else "#1e2130")
            ax.text(px, ry, pv, color=col, fontsize=7.0, fontweight="bold" if px < 10 or px in (65.5, 95.5) else "normal",
                    ha="left" if px < 10 else "right", va="center")

    ax.text(50.0, 1.4, f"4Factors Net Points · {d['team']} ({d['league']} {d['season']})", color="#7f8c8d", fontsize=7.5, ha="center", va="center")
    buf = io.BytesIO()
    fig.savefig(buf, format="pdf", facecolor=fig.get_facecolor())
    fig.clf()
    return buf.getvalue()


def _render_lineups_section(df_lineups, n_games, team_name, league, season, filter_label, get_team_icon_fn):
    if df_lineups is None or df_lineups.empty:
        st.info(t("lu_no_data"))
        return

    c1, c2, c3 = st.columns([1.4, 1.0, 1.2])
    with c1:
        view_type = st.radio(
            t("lu_view_type"),
            ["5man", "2man", "3man", "onoff"],
            format_func=lambda k: {"5man": t("lu_v_5"), "2man": t("lu_v_2"), "3man": t("lu_v_3"), "onoff": t("lu_v_onoff")}[k],
            horizontal=True,
            key=f"lu_view_type_{team_name}",
        )
    lu_phase = st.radio(
        t("rot_phase"),
        ["Net", "Off", "Def"],
        format_func=lambda x: {"Net": t("rot_ph_net"), "Off": t("rot_ph_off"), "Def": t("rot_ph_def")}[x],
        horizontal=True,
        key=f"lu_phase_{team_name}",
    )
    if lu_phase != "Net" and (float(df_lineups.get("Lineup_Off_NP", pd.Series([0])).abs().sum()) == 0 and float(df_lineups.get("Lineup_Def_NP", pd.Series([0])).abs().sum()) == 0):
        st.info(t("rot_offdef_missing"))
        lu_phase = "Net"
    if view_type in ("5man", "2man", "3man"):
        sz = {"5man": 5, "2man": 2, "3man": 3}[view_type]
        df_c = _aggregate_combos(df_lineups, sz, np_phase=lu_phase)
        if df_c.empty:
            st.info(t("lu_no_data"))
            return

        max_m = max(1, int(df_c["MIN"].max()))
        def_m = min(max_m, 8 if sz == 5 else (20 if sz == 2 else 12))
        with c2:
            min_mins = st.number_input(t("lu_min_mins"), min_value=1, max_value=max_m, value=def_m, step=1, key=f"lu_minm_{team_name}_{sz}")
        with c3:
            sort_col = st.selectbox(
                t("lu_sort_by"),
                ["MIN", "Net_Rtg", "Plus_Minus", "NP_40", "Off_Rtg", "Def_Rtg", "eFG%"],
                format_func=lambda x: {"MIN": t("lu_col_min"), "Net_Rtg": t("lu_col_net_rtg"), "Plus_Minus": "+/-", "NP_40": t("lu_col_np40"), "Off_Rtg": t("lu_col_off_rtg"), "Def_Rtg": t("lu_col_def_rtg"), "eFG%": "eFG%"}[x],
                key=f"lu_sort_{team_name}_{sz}",
            )

        df_show = df_c[df_c["MIN"] >= min_mins].copy()
        if df_show.empty:
            df_show = df_c.copy()
        df_show = df_show.sort_values(sort_col, ascending=(sort_col == "Def_Rtg")).head(40).copy()
        df_show.insert(0, "Pos", range(1, len(df_show) + 1))

        cols = ["Pos", "Combo", "GP", "MIN", "Min_Pct", "Plus_Minus", "Off_Rtg", "Def_Rtg", "Net_Rtg", "eFG%", "Opp_eFG%", "TO%", "ORB%", "NP_40", "Shoot_40", "TOV_40", "ORB_40", "FT_40"]
        fmt = {
            "Pos": "{:.0f}", "GP": "{:.0f}", "MIN": "{:.1f}", "Min_Pct": "{:.1%}", "Plus_Minus": "{:+.0f}",
            "Off_Rtg": "{:.1f}", "Def_Rtg": "{:.1f}", "Net_Rtg": "{:+.1f}",
            "eFG%": "{:.1%}", "Opp_eFG%": "{:.1%}", "TO%": "{:.1%}", "ORB%": "{:.1%}",
            "NP_40": "{:+.1f}", "Shoot_40": "{:+.1f}", "TOV_40": "{:+.1f}", "ORB_40": "{:+.1f}", "FT_40": "{:+.1f}",
        }
        styler = df_show[cols].style.format(fmt).map(
            lambda v: "color: #2e8b57; font-weight: bold;" if isinstance(v, (int, float)) and v > 0.2 else ("color: #c0392b; font-weight: bold;" if isinstance(v, (int, float)) and v < -0.2 else ""),
            subset=["Plus_Minus", "Net_Rtg", "NP_40"],
        )
        cfg = {
            "Pos": st.column_config.NumberColumn("Pos", width="small"),
            "Combo": st.column_config.TextColumn(t("lu_col_combo"), width="large"),
            "GP": st.column_config.NumberColumn("PJ", width="small"),
            "MIN": st.column_config.NumberColumn(t("lu_col_min"), width="small"),
            "Min_Pct": st.column_config.NumberColumn(t("lu_col_min_pct"), width="small"),
            "Plus_Minus": st.column_config.NumberColumn("+/-", width="small"),
            "Off_Rtg": st.column_config.NumberColumn(t("lu_col_off_rtg"), width="small"),
            "Def_Rtg": st.column_config.NumberColumn(t("lu_col_def_rtg"), width="small"),
            "Net_Rtg": st.column_config.NumberColumn(t("lu_col_net_rtg"), width="small"),
            "NP_40": st.column_config.NumberColumn(t("lu_col_np40"), width="small"),
            "Shoot_40": st.column_config.NumberColumn(f"{t('factor_Shooting')} /40", width="small"),
            "TOV_40": st.column_config.NumberColumn(f"{t('factor_Turnovers')} /40", width="small"),
            "ORB_40": st.column_config.NumberColumn(f"{t('factor_Rebounding')} /40", width="small"),
            "FT_40": st.column_config.NumberColumn(f"{t('factor_Free Throws')} /40", width="small"),
        }
        st.dataframe(styler, hide_index=True, use_container_width=False, height=(len(df_show) * 36) + 45, column_config=cfg)

    else:
        df_oo = _compute_on_off(df_lineups, np_phase=lu_phase)
        if df_oo.empty:
            st.info(t("lu_no_data"))
            return

        max_m = max(1, int(df_oo["MIN_On"].max()))
        with c2:
            min_on = st.number_input(t("lu_min_on_mins"), min_value=1, max_value=max_m, value=min(20, max_m), step=1, key=f"lu_minon_{team_name}")
        with c3:
            sort_oo = st.selectbox(
                t("lu_sort_by"),
                ["Diff_Net", "Diff_NP", "MIN_On", "Net_On"],
                format_func=lambda x: {"Diff_Net": t("lu_col_diff_net"), "Diff_NP": t("lu_col_diff_np"), "MIN_On": t("lu_col_min_on"), "Net_On": t("lu_col_net_on")}[x],
                key=f"lu_sort_oo_{team_name}",
            )

        df_show = df_oo[df_oo["MIN_On"] >= min_on].copy()
        if df_show.empty:
            df_show = df_oo.copy()
        df_show = df_show.sort_values(sort_oo, ascending=False).copy()

        cols = ["Player", "GP", "MIN_On", "MIN_Off", "Net_On", "Net_Off", "Diff_Net", "eFG_On", "eFG_Off", "Opp_eFG_On", "Opp_eFG_Off", "NP_On", "NP_Off", "Diff_NP"]
        fmt = {
            "GP": "{:.0f}", "MIN_On": "{:.1f}", "MIN_Off": "{:.1f}",
            "Net_On": "{:+.1f}", "Net_Off": "{:+.1f}", "Diff_Net": "{:+.1f}",
            "eFG_On": "{:.1%}", "eFG_Off": "{:.1%}", "Opp_eFG_On": "{:.1%}", "Opp_eFG_Off": "{:.1%}",
            "NP_On": "{:+.1f}", "NP_Off": "{:+.1f}", "Diff_NP": "{:+.1f}",
        }
        styler = df_show[cols].style.format(fmt).map(
            lambda v: "color: #2e8b57; font-weight: bold;" if isinstance(v, (int, float)) and v > 0.2 else ("color: #c0392b; font-weight: bold;" if isinstance(v, (int, float)) and v < -0.2 else ""),
            subset=["Diff_Net", "Diff_NP"],
        )
        cfg = {
            "Player": st.column_config.TextColumn(t("col_player"), width="medium"),
            "GP": st.column_config.NumberColumn("PJ", width="small"),
            "MIN_On": st.column_config.NumberColumn(t("lu_col_min_on"), width="small"),
            "MIN_Off": st.column_config.NumberColumn(t("lu_col_min_off"), width="small"),
            "Net_On": st.column_config.NumberColumn(t("lu_col_net_on"), width="small"),
            "Net_Off": st.column_config.NumberColumn(t("lu_col_net_off"), width="small"),
            "Diff_Net": st.column_config.NumberColumn(t("lu_col_diff_net"), width="small"),
            "eFG_On": st.column_config.NumberColumn(t("lu_col_efg_on"), width="small"),
            "eFG_Off": st.column_config.NumberColumn(t("lu_col_efg_off"), width="small"),
            "NP_On": st.column_config.NumberColumn(t("lu_col_np_on"), width="small"),
            "NP_Off": st.column_config.NumberColumn(t("lu_col_np_off"), width="small"),
            "Diff_NP": st.column_config.NumberColumn(t("lu_col_diff_np"), width="small"),
        }
        st.dataframe(styler, hide_index=True, use_container_width=False, height=(len(df_show) * 36) + 45, column_config=cfg)

    # --- EXPORTAR QUINTETS I ON/OFF A PDF ---
    df5_all = _aggregate_combos(df_lineups, 5, np_phase=lu_phase)
    df2_all = _aggregate_combos(df_lineups, 2, np_phase=lu_phase)
    dfoo_all = _compute_on_off(df_lineups, np_phase=lu_phase)

    top5 = df5_all.sort_values("MIN", ascending=False).head(9).to_dict("records") if not df5_all.empty else []
    top2 = df2_all.sort_values("MIN", ascending=False).head(9).to_dict("records") if not df2_all.empty else []
    onoff_pdf = dfoo_all.sort_values("Diff_Net", ascending=False).head(12).to_dict("records") if not dfoo_all.empty else []

    ph_lbl = {"Net": "Net", "Off": t("rot_ph_off"), "Def": t("rot_ph_def")}[lu_phase]
    lu_payload = {
        "league": league, "season": season, "team": team_name,
        "logo": get_team_icon_fn(team_name, league),
        "filter_label": filter_label,
        "games_badge": f"{n_games} {t('pc_games')}",
        "title": t("lu_pdf_title"),
        "subtitle": f"{t('lu_pdf_top5')} · {t('lu_pdf_top2')} · {t('lu_pdf_onoff')} ({ph_lbl})",
        "lbl_top5": t("lu_pdf_top5"), "lbl_top2": t("lu_pdf_top2"), "lbl_onoff": t("lu_pdf_onoff"),
        "lbl_combo": t("lu_col_combo"), "lbl_player": t("col_player"),
        "top5": top5, "top2": top2, "onoff": onoff_pdf,
    }
    lu_sig = f"{league}_{season}_{team_name}_{filter_label}_{n_games}_{lu_phase}_{st.session_state.get('lang', 'CA')}"
    safe_fname = re.sub(r"[^A-Za-z0-9_-]+", "_", f"Quintets_OnOff_{team_name}_{league}_{season}_{lu_phase}").strip("_")

    st.markdown("---")
    c_dl1, c_dl2, c_dl3 = st.columns([1, 1, 1])
    with c_dl2:
        if st.button(t("lu_prep_pdf"), use_container_width=True, key=f"lu_prep_pdf_{team_name}"):
            st.session_state["lu_pdf_ready"] = {
                "sig": lu_sig,
                "bytes": _generate_lineups_pdf_bytes(json.dumps(lu_payload, sort_keys=True)),
                "fname": f"{safe_fname}.pdf",
            }
        ready_lu = st.session_state.get("lu_pdf_ready")
        if ready_lu and ready_lu["sig"] == lu_sig:
            st.download_button(
                label=t("lu_dl_pdf"),
                data=ready_lu["bytes"],
                file_name=ready_lu["fname"],
                mime="application/pdf",
                use_container_width=True,
                key=f"lu_dl_pdf_{team_name}",
            )