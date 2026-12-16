import base64
import io
import math
import re
import pandas as pd
import streamlit as st
from PIL import Image
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.figure import Figure
from matplotlib.patches import FancyBboxPatch, Polygon, Rectangle, Arc, Circle
from matplotlib.offsetbox import OffsetImage, AnnotationBbox

from translations import t
from player_card import (
    _safe_float,
    _pctl_color,
    _pctl_txt,
    _svg_arc_path,
    build_player_figure,
    compute_player_payload,
)


def build_zones_grid_figure(league, season, team_name, team_logo, players_chunk, page_num, total_pages):
    """
    Dibuixa una pàgina apaïsada (Landscape) amb fins a 4 jugadors en graella 2x2:
    cada quadrant mostra resum de tir, pista FIBA i les 5 barres de zona.
    """
    fig = Figure(figsize=(14.0, 9.8), dpi=150, facecolor="#f4f1ea")
    ax = fig.add_axes([0.0, 0.0, 1.0, 1.0])
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")

    def _card(x, y, w, h, fc="#faf8f5", ec="#ded8cc", lw=1.0):
        p = FancyBboxPatch(
            (x, y), w, h,
            boxstyle="round,pad=0.25,rounding_size=0.9",
            facecolor=fc, edgecolor=ec, linewidth=lw,
        )
        ax.add_patch(p)

    def _pill(x, y, txt, bg, fg="white", fs=7.2, ha="center"):
        ax.text(
            x, y, txt, color=fg, fontsize=fs, fontweight="bold",
            ha=ha, va="center",
            bbox=dict(boxstyle="round,pad=0.24", facecolor=bg, edgecolor="none"),
        )

    # --- CAPÇALERA DE PÀGINA ---
    _card(2.0, 91.8, 96.0, 6.2, fc="#faf8f5")
    _pill(3.2, 94.9, f"{league.upper()} {season}", "#e66c2c", fs=8.0, ha="left")
    ax.text(15.2, 94.9, f"{team_name}  ·  {t('pdf_grid_header')}", color="#1e2130", fontsize=12.5, fontweight="bold", va="center")
    ax.text(90.5, 94.9, f"{t('pdf_grid_page')} {page_num}/{total_pages}", color="#555", fontsize=9.0, fontweight="bold", va="center", ha="right")

    if team_logo:
        try:
            b64_data = team_logo.split(",", 1)[-1]
            img = Image.open(io.BytesIO(base64.b64decode(b64_data))).convert("RGBA")
            im_box = OffsetImage(img, zoom=min(40.0 / max(img.size), 0.65))
            ab = AnnotationBbox(im_box, (94.8, 94.9), frameon=False)
            ax.add_artist(ab)
        except Exception:
            pass

    # --- GRAELLA 2x2 ---
    r_3pt, y_hoop, x_cor = 6.75, 1.575, 6.60
    theta_r = math.acos(x_cor / r_3pt)
    theta_l = math.pi - theta_r
    y_trans = y_hoop + r_3pt * math.sin(theta_r)
    arc_3 = _svg_arc_path(0.0, y_hoop, r_3pt, theta_l, theta_r, n=42)
    mid_poly = [(-x_cor, 0.0), (-x_cor, y_trans)] + arc_3 + [(x_cor, y_trans), (x_cor, 0.0)]
    rim_poly = _svg_arc_path(0.0, y_hoop, 1.65, 0.0, 2 * math.pi, n=36, clamp_y0=True)

    quad_coords = [
        (2.0, 47.0),   # Dalt esquerra
        (51.0, 47.0),  # Dalt dreta
        (2.0, 2.0),    # Baix esquerra
        (51.0, 2.0),   # Baix dreta
    ]
    qw, qh = 47.0, 43.0

    for idx, p in enumerate(players_chunk[:4]):
        qx, qy = quad_coords[idx]
        _card(qx, qy, qw, qh, fc="#ffffff")

        # Capçalera del jugador
        _card(qx + 0.9, qy + 36.2, qw - 1.8, 5.8, fc="#faf8f5", ec="#e6e0d4", lw=0.8)
        ax.text(
            qx + 1.8, qy + 40.1, p["player"], color="white", fontsize=10.0, fontweight="bold", va="center",
            bbox=dict(boxstyle="square,pad=0.28", facecolor="#1e2130", edgecolor="none"),
        )
        ax.text(
            qx + 1.8, qy + 37.4,
            f"{p['gp']} {p['labels']['pc_games']}  ·  {p['mpg']:.1f} {p['labels']['pc_mpg']}  ·  {p['pts_g']:.1f} PTS",
            color="#4a5568", fontsize=7.6, fontweight="bold", va="center",
        )

        splits_str = "   |   ".join(f"{sp['lbl']}: {sp['pct']:.0%} ({sp['m']}/{sp['a']})" for sp in p["splits_data"])
        ax.text(qx + qw - 1.8, qy + 38.9, splits_str, color="#1e2130", fontsize=7.3, fontweight="bold", va="center", ha="right")

        # Pista FIBA a l'esquerra del quadrant
        ax_c = fig.add_axes([(qx + 0.8) / 100.0, (qy + 3.8) / 100.0, 0.228, 0.305])
        ax_c.set_xlim(-7.6, 7.6)
        ax_c.set_ylim(-0.1, 11.6)
        ax_c.set_aspect("equal")
        ax_c.axis("off")

        z_map = {z["key"]: z for z in p["zone_list"]}
        ax_c.add_patch(Rectangle((-7.5, 0.0), 15.0, 11.5, facecolor=z_map["Above Break 3"]["fill_rgba"], edgecolor="none", zorder=1))
        ax_c.add_patch(Rectangle((-7.5, 0.0), 0.90, y_trans, facecolor=z_map["Corner 3"]["fill_rgba"], edgecolor="none", zorder=2))
        ax_c.add_patch(Rectangle((x_cor, 0.0), 0.90, y_trans, facecolor=z_map["Corner 3"]["fill_rgba"], edgecolor="none", zorder=2))
        ax_c.add_patch(Polygon(mid_poly, closed=True, facecolor="#faf8f5", edgecolor="none", zorder=3))
        ax_c.add_patch(Polygon(mid_poly, closed=True, facecolor=z_map["Mid-Range"]["fill_rgba"], edgecolor="none", zorder=3))
        ax_c.add_patch(Rectangle((-2.45, 0.0), 4.90, 5.80, facecolor="#faf8f5", edgecolor="none", zorder=4))
        ax_c.add_patch(Rectangle((-2.45, 0.0), 4.90, 5.80, facecolor=z_map["Paint"]["fill_rgba"], edgecolor="none", zorder=4))
        ax_c.add_patch(Polygon(rim_poly, closed=True, facecolor="#faf8f5", edgecolor="none", zorder=5))
        ax_c.add_patch(Polygon(rim_poly, closed=True, facecolor=z_map["Rim"]["fill_rgba"], edgecolor="none", zorder=5))

        ax_c.add_patch(Rectangle((-7.5, 0.0), 15.0, 11.5, facecolor="none", edgecolor="#1e2130", lw=1.1, zorder=6))
        ax_c.add_patch(Rectangle((-2.45, 0.0), 4.90, 5.80, facecolor="none", edgecolor="#1e2130", lw=1.0, zorder=6))
        ax_c.add_patch(Arc((0.0, 5.80), 3.60, 3.60, theta1=0, theta2=180, edgecolor="#1e2130", lw=0.9, zorder=6))
        ax_c.add_patch(Arc((0.0, y_hoop), 2 * r_3pt, 2 * r_3pt, theta1=math.degrees(theta_r), theta2=math.degrees(theta_l), edgecolor="#1e2130", lw=1.1, zorder=6))
        ax_c.plot([-x_cor, -x_cor], [0.0, y_trans], color="#1e2130", lw=1.1, zorder=6)
        ax_c.plot([x_cor, x_cor], [0.0, y_trans], color="#1e2130", lw=1.1, zorder=6)
        ax_c.add_patch(Arc((0.0, y_hoop), 2.50, 2.50, theta1=0, theta2=180, edgecolor="#1e2130", lw=0.8, zorder=6))
        ax_c.plot([-0.9, 0.9], [1.20, 1.20], color="#1e2130", lw=1.3, zorder=6)
        ax_c.add_patch(Circle((0.0, y_hoop), 0.225, facecolor="none", edgecolor="#e66c2c", lw=1.2, zorder=7))

        def _qlbl(cx, cy, z_title, z):
            pct_t = f"{z['efg']:.0%}" if z["fga"] > 0 else "-"
            ax_c.text(
                cx, cy, f"{z_title} {pct_t}\n{z['fgm']}/{z['fga']}",
                ha="center", va="center", fontsize=5.3, fontweight="bold", color="#1e2130", zorder=8,
                bbox=dict(boxstyle="round,pad=0.16", facecolor="white", alpha=0.88, edgecolor="#999999", lw=0.5),
            )

        _qlbl(0.0, 2.25, p["labels"]["zone_rim"].upper(), z_map["Rim"])
        _qlbl(0.0, 4.65, p["labels"]["zone_paint"].upper(), z_map["Paint"])
        _qlbl(0.0, 6.95, p["labels"]["zone_mr"].upper(), z_map["Mid-Range"])
        _qlbl(0.0, 9.85, p["labels"]["zone_atb3"].upper(), z_map["Above Break 3"])
        c3 = z_map["Corner 3"]
        ax_c.text(
            -7.05, 1.50, f"C3 {c3['efg']:.0%}" if c3["fga"] > 0 else "C3 -",
            ha="center", va="center", rotation=90, fontsize=5.0, fontweight="bold", color="#1e2130", zorder=8,
            bbox=dict(boxstyle="round,pad=0.14", facecolor="white", alpha=0.88, edgecolor="#999999", lw=0.5),
        )
        ax_c.text(
            7.05, 1.50, f"{c3['fgm']}/{c3['fga']}",
            ha="center", va="center", rotation=-90, fontsize=5.0, fontweight="bold", color="#1e2130", zorder=8,
            bbox=dict(boxstyle="round,pad=0.14", facecolor="white", alpha=0.88, edgecolor="#999999", lw=0.5),
        )

        # Barres per zona a la dreta del quadrant
        bx = qx + 24.3
        bw_box = 21.8
        _card(bx, qy + 1.8, bw_box, 33.2, fc="#faf8f5", ec="#e6e0d4", lw=0.7)
        ax.text(bx + 0.7, qy + 33.5, p["labels"]["pc_zone"], color="#7f8c8d", fontsize=6.5, fontweight="bold", va="center")
        ax.text(bx + bw_box - 0.7, qy + 33.5, p["labels"]["pc_efg_rank"], color="#7f8c8d", fontsize=6.5, fontweight="bold", va="center", ha="right")
        ax.plot([bx + 0.6, bx + bw_box - 0.6], [qy + 32.3, qy + 32.3], color="#d9d2c5", lw=0.7)

        for z_idx, z in enumerate(p["zone_list"]):
            ry = qy + 29.8 - z_idx * 5.9
            ax.text(bx + 0.7, ry, z["label"], color="#1e2130", fontsize=7.4, fontweight="bold", va="center")
            efg_t = f"{z['efg']:.0%}" if z["fga"] > 0 else "-"
            ax.text(bx + bw_box - 3.6, ry, f"{efg_t} · {z['fgm']}/{z['fga']}", color="#1e2130", fontsize=7.1, fontweight="bold", va="center", ha="right")
            _pill(bx + bw_box - 0.7, ry, _pctl_txt(z["pctl"]), _pctl_color(z["pctl"]), fs=6.2, ha="right")

            # Barra de volum a sota + % volum i PPS
            bar_x = bx + 0.7
            bar_max_w = bw_box - 8.8
            ax.add_patch(Rectangle((bar_x, ry - 2.3), bar_max_w, 1.05, facecolor="#ece7de", edgecolor="none"))
            fill_w = max(0.3, min(bar_max_w, z["share"] * bar_max_w * 1.35)) if z["share"] > 0 else 0
            if fill_w > 0:
                ax.add_patch(Rectangle((bar_x, ry - 2.3), fill_w, 1.05, facecolor=z["bar"], edgecolor="none"))
            pps_t = f"{2.0 * z['efg']:.2f}" if z["fga"] > 0 else "-"
            ax.text(bx + bw_box - 0.7, ry - 1.78, f"{z['share']:.0%} · {pps_t} PPS", color="#2b7a78", fontsize=6.8, fontweight="bold", va="center", ha="right")

    return fig


def render_advanced_pdf_exporter(
    league,
    season,
    sel_team,
    team_gp,
    team_logo,
    df_league_classic,
    df_league_net,
    lg_effic,
    lg_orb_pct,
    robust_match_fn,
    build_team_payload_fn,
    build_team_figure_fn,
    get_player_prev5_fn=None,
):
    with st.expander(t("pdf_adv_expander"), expanded=False):
        if df_league_classic is None or df_league_classic.empty:
            st.warning(t("pc_no_data"))
            return

        p_col_c = next((c for c in df_league_classic.columns if c.upper() == "PLAYER"), "Player")
        df_team_c = df_league_classic[df_league_classic["Team_Name"] == sel_team].copy()
        if df_team_c.empty:
            st.warning(t("pc_no_data"))
            return

        c1, c2, c3 = st.columns([2.2, 1, 1.2])
        with c1:
            fmt = st.radio(
                t("pdf_format_label"),
                ["zones_grid", "players_full", "full_pack"],
                format_func=lambda x: {
                    "zones_grid": t("pdf_fmt_zones_grid"),
                    "players_full": t("pdf_fmt_players"),
                    "full_pack": t("pdf_fmt_full_pack"),
                }[x],
                key=f"pdf_fmt_radio_{sel_team}",
            )
        with c2:
            min_p_gp = st.number_input(
                t("pdf_min_gp"),
                min_value=1,
                max_value=max(1, team_gp),
                value=min(3, max(1, team_gp // 4)),
                step=1,
                key=f"pdf_min_gp_{sel_team}",
            )
        with c3:
            sort_opts = ["MIN", "PTS", "Total_NP"]
            sort_by = st.selectbox(
                t("pdf_sort_by"),
                sort_opts,
                format_func=lambda x: {"MIN": t("pdf_sort_min"), "PTS": t("pdf_sort_pts"), "Total_NP": t("pdf_sort_np")}[x],
                key=f"pdf_sort_by_{sel_team}",
            )

        inc_def_team = False
        if fmt == "full_pack":
            inc_def_team = st.checkbox(t("pdf_inc_def_team"), value=True, key=f"pdf_inc_def_{sel_team}")

        # Preparar llista ordenada de jugadors de l'equip
        df_team_c["_gp"] = pd.to_numeric(df_team_c.get("GP", 0), errors="coerce").fillna(0)
        df_filt = df_team_c[df_team_c["_gp"] >= min_p_gp].copy()
        if df_filt.empty:
            df_filt = df_team_c.copy()

        # Enllaçar Total_NP per si ordenem per Net Points
        np_scores = {}
        if df_league_net is not None and not df_league_net.empty:
            p_col_n = next((c for c in df_league_net.columns if c.upper() == "PLAYER"), "Player")
            df_tn = df_league_net[df_league_net["Team_Name"] == sel_team]
            for _, r_c in df_filt.iterrows():
                pn = str(r_c[p_col_c])
                m_np = df_tn[df_tn[p_col_n].apply(lambda x: robust_match_fn(x, pn))]
                if not m_np.empty and "Total_NP" in m_np.columns:
                    np_scores[pn] = _safe_float(m_np.iloc[0]["Total_NP"], -999.0)

        df_filt["_sort_np"] = df_filt[p_col_c].map(lambda x: np_scores.get(str(x), -999.0))
        sort_col = "_sort_np" if sort_by == "Total_NP" else sort_by
        df_filt = df_filt.sort_values(sort_col, ascending=False)
        avail_players = df_filt[p_col_c].tolist()

        sel_players = st.multiselect(
            t("pdf_select_players"),
            options=avail_players,
            default=avail_players,
            key=f"pdf_ms_players_{sel_team}_{min_p_gp}_{sort_by}",
        )

        if st.button(t("pdf_generate_btn"), type="primary", use_container_width=True, key=f"pdf_gen_btn_{sel_team}"):
            if not sel_players:
                st.warning(t("pdf_no_players_sel"))
                return

            max_gp_league = int(pd.to_numeric(df_league_classic.get("GP", 1), errors="coerce").max() or 1)
            min_gp_pool = min(5, max(1, max_gp_league // 3))

            df_pool = df_league_classic.copy()
            df_pool["GP"] = pd.to_numeric(df_pool["GP"], errors="coerce").fillna(0)
            df_pool = df_pool[df_pool["GP"] >= min_gp_pool].copy()
            if df_pool.empty:
                df_pool = df_league_classic.copy()

            df_pool["2P%"] = df_pool.apply(lambda x: x["F2M"] / x["F2A"] if _safe_float(x.get("F2A", 0)) > 0 else float("nan"), axis=1)
            df_pool["3P%"] = df_pool.apply(lambda x: x["F3M"] / x["F3A"] if _safe_float(x.get("F3A", 0)) > 0 else float("nan"), axis=1)
            df_pool["FT%"] = df_pool.apply(lambda x: x["FTM"] / x["FTA"] if _safe_float(x.get("FTA", 0)) > 0 else float("nan"), axis=1)

            df_np_pool = pd.DataFrame()
            if df_league_net is not None and not df_league_net.empty:
                df_np_pool = df_league_net.copy()
                if "GP" in df_np_pool.columns:
                    df_np_pool["GP"] = pd.to_numeric(df_np_pool["GP"], errors="coerce").fillna(0)
                    df_np_pool = df_np_pool[df_np_pool["GP"] >= min_gp_pool]
                if df_np_pool.empty:
                    df_np_pool = df_league_net.copy()

            # Calcular nombre total de pàgines
            if fmt == "zones_grid":
                n_pages = math.ceil(len(sel_players) / 4)
            elif fmt == "players_full":
                n_pages = len(sel_players)
            else:
                n_pages = (2 if inc_def_team else 1) + len(sel_players)

            prog_bar = st.progress(0.0, text=t("pdf_generating_msg", cur=1, tot=n_pages))
            buf = io.BytesIO()
            cur_page = 0

            with PdfPages(buf) as pdf:
                if fmt == "full_pack":
                    cur_page += 1
                    prog_bar.progress(cur_page / n_pages, text=t("pdf_generating_msg", cur=cur_page, tot=n_pages))
                    fig_t_off = build_team_figure_fn(build_team_payload_fn(False))
                    pdf.savefig(fig_t_off, facecolor=fig_t_off.get_facecolor())
                    fig_t_off.clf()

                    if inc_def_team:
                        cur_page += 1
                        prog_bar.progress(cur_page / n_pages, text=t("pdf_generating_msg", cur=cur_page, tot=n_pages))
                        fig_t_def = build_team_figure_fn(build_team_payload_fn(True))
                        pdf.savefig(fig_t_def, facecolor=fig_t_def.get_facecolor())
                        fig_t_def.clf()

                # Construir payloads dels jugadors seleccionats
                player_payloads = []
                for p_name in sel_players:
                    prev5 = get_player_prev5_fn(p_name, sel_team, league, season) if get_player_prev5_fn else None
                    pl = compute_player_payload(
                        sel_player=p_name,
                        sel_team=sel_team,
                        league=league,
                        season=season,
                        df_league_classic=df_league_classic,
                        df_league_net=df_league_net,
                        df_pool=df_pool,
                        df_np_pool=df_np_pool,
                        min_gp_pool=min_gp_pool,
                        max_gp_league=max_gp_league,
                        team_logo=team_logo,
                        lg_effic=lg_effic,
                        lg_orb_pct=lg_orb_pct,
                        robust_match_fn=robust_match_fn,
                        prev5=prev5,
                    )
                    if pl:
                        player_payloads.append(pl)

                if fmt == "zones_grid":
                    chunks = [player_payloads[i:i + 4] for i in range(0, len(player_payloads), 4)]
                    tot_grid_pages = len(chunks)
                    for g_idx, ch in enumerate(chunks, start=1):
                        cur_page += 1
                        prog_bar.progress(cur_page / n_pages, text=t("pdf_generating_msg", cur=cur_page, tot=n_pages))
                        fig_g = build_zones_grid_figure(league, season, sel_team, team_logo, ch, g_idx, tot_grid_pages)
                        pdf.savefig(fig_g, facecolor=fig_g.get_facecolor())
                        fig_g.clf()
                else:
                    for pl in player_payloads:
                        cur_page += 1
                        prog_bar.progress(cur_page / n_pages, text=t("pdf_generating_msg", cur=cur_page, tot=n_pages))
                        fig_p = build_player_figure(pl)
                        pdf.savefig(fig_p, facecolor=fig_p.get_facecolor())
                        fig_p.clf()

            prog_bar.empty()
            safe_tm = re.sub(r"[^A-Za-z0-9_-]+", "_", f"{sel_team}_{league}_{season}_{fmt}").strip("_")
            st.session_state["pdf_pack_ready"] = {
                "league": league,
                "season": season,
                "team": sel_team,
                "pages": cur_page,
                "filename": f"{safe_tm}.pdf",
                "bytes": buf.getvalue(),
            }

        ready = st.session_state.get("pdf_pack_ready")
        if ready and (ready["league"], ready["season"], ready["team"]) == (league, season, sel_team):
            st.success(t("pdf_ready_msg", pages=ready["pages"]))
            st.download_button(
                label=t("pdf_download_pack_btn", pages=ready["pages"]),
                data=ready["bytes"],
                file_name=ready["filename"],
                mime="application/pdf",
                use_container_width=True,
                key=f"pdf_dl_pack_btn_{sel_team}",
            )