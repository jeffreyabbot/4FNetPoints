import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import os
import json
import re
import base64
import unicodedata
from difflib import SequenceMatcher
from matplotlib.colors import LinearSegmentedColormap
from translations import LANG_OPTIONS, t, col_label
from player_card import render_player_card
from team_card import render_team_card
from rotations_view import render_rotations_view, render_aggregated_rotations_view

#python -m streamlit run app.py   (para hacerlo funcionar)

def render_section_footer(footer_key, **kwargs):
    st.markdown("---")
    with st.expander(t("footer_expander_title"), expanded=False):
        st.markdown(t(footer_key, **kwargs))
# --- CONFIGURATION ---
DATA_BASE_PATH = "informes_data"
LOGOS_PATH = "logos"

LEAGUE_CONFIG = {
    "ACB": {"games_per_round": 9, "logo": "acb.png"},
    "Euroleague": {"games_per_round": 10, "logo": "EL.png"},
    "Primera FEB": {"games_per_round": 8, "logo": "FEB.png"},
    "Segunda FEB": {"games_per_round": 7, "logo": "FEB.png"},
    "Tercera FEB": {"games_per_round": 7, "logo": "FEB.png"},
    "Liga U": {"games_per_round": 7, "logo": "LigaU.png"},  
}


# 1. Blue-White-Red (Thermal: Red is Hot/Good, Blue is Cold/Bad)
custom_bluered = LinearSegmentedColormap.from_list("bluered", ["#6fa8dc", "#ffffff", "#e06666"])

# 2. Red-White-Blue (Inverted: For Turnovers - High TOs is Red/Danger)
custom_redblue = LinearSegmentedColormap.from_list("redblue", ["#e06666", "#ffffff", "#6fa8dc"])

# 3. White-Red (For Volumes: Shows intensity without "bad" blue)
custom_wred = LinearSegmentedColormap.from_list("wred", ["#ffffff", "#e06666"])
st.set_page_config(page_title="4Factors Net Points", layout="wide")
def clean_num(val):
    if pd.isna(val) or val == "" or val == "-": return 0.0
    try: return float(val)
    except: return 0.0

def read_table(file_path, header=None, nrows=None):
    if not file_path:
        return None
    file_path = str(file_path).replace('\\', '/')
    if not os.path.exists(file_path) and "informes_data" in file_path:
        file_path = file_path[file_path.find("informes_data"):]

    pq_path = file_path[:-5] + ".parquet" if file_path.lower().endswith(".xlsx") else file_path
    
    # 1. Try reading .parquet if it exists and is not empty
    if os.path.exists(pq_path) and os.path.getsize(pq_path) > 0:
        try:
            df = pd.read_parquet(pq_path)
            if header is None:
                df.columns = [int(c) if str(c).isdigit() else c for c in df.columns]
            if nrows is not None:
                df = df.iloc[:nrows]
            return df
        except Exception:
            # If parquet is corrupted, remove it and fall back to Excel
            try: os.remove(pq_path)
            except Exception: pass

    # 2. Safe fallback: Read the original .xlsx file
    orig_xlsx = file_path[:-8] + ".xlsx" if file_path.lower().endswith(".parquet") else file_path
    if os.path.exists(orig_xlsx):
        try:
            if header is None:
                return pd.read_excel(orig_xlsx, header=None, nrows=nrows)
            return pd.read_excel(orig_xlsx, nrows=nrows)
        except Exception:
            return None

    return None
def clean_player_name(text):
    if not text or pd.isna(text):
        return ""
    text = str(text).strip().upper()
    
    # 1. Remove jersey patterns: #0, #00, 12., 05 -, etc. at the start
    text = re.sub(r'^(#?\d+[\s\.\-]*)+', '', text)
    
    # 2. Fix missing spaces after initials (M.CALANCHE -> M. CALANCHE)
    text = re.sub(r'([A-Z])\.(?=[A-Z])', r'\1. ', text)
    
    # 3. Strip accents to prevent duplicates (GONZÁLEZ -> GONZALEZ)
    import unicodedata
    text = unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode('utf-8')
    
    return text.strip()
# --- HELPERS ---

# --- GLOBAL TREND PLOT HELPERS ---

def robust_player_match(n_in_game, n_target):
    """
    Combines direct normalized matching and fuzzy surname splitting.
    Ensures players are linked accurately across games despite minor format changes.
    """
    if not n_in_game or not n_target:
        return False
    
    # 1. Exact jersey-less match
    def sn(t):
        clean = clean_player_name(t)
        return re.sub(r'[\s\.]+', '', normalize_str(clean))
    
    if sn(n_in_game) == sn(n_target):
        return True
        
    # 2. Fuzzy / Shared Surname Match Fallback
    def deep_clean_name(name):
        n = re.sub(r'\.(?=[A-Za-z])', '. ', str(name))
        n = re.sub(r'[\d\.\#\-\,]+', '', n.upper())
        n = normalize_str(n)
        words = [w for w in n.split() if len(w) > 1]
        return " ".join(words), set(words)
        
    target_clean, target_words = deep_clean_name(n_target)
    raw_clean, raw_words = deep_clean_name(n_in_game)
    
    if not target_words or not raw_words:
        return SequenceMatcher(None, target_clean, raw_clean).ratio() > 0.8
        
    if not target_words.isdisjoint(raw_words):
        return True
        
    return SequenceMatcher(None, target_clean, raw_clean).ratio() > 0.7


@st.cache_data(max_entries=30, show_spinner=False)
def get_player_season_trend_data(player_name, team_name, league, season, analysis_type, game_metadata_list):
    """
    Iterates sequentially through games, extracting individual player records.
    Cached via Streamlit to guarantee instant interactive load speeds.
    """
    trend_records = []
    
    for g in game_metadata_list:
        df_game_ind = (
            load_single_game_individual(g['path'], team_name)
            if analysis_type == "net_points"
            else load_single_game_classic_individual(g['path'], team_name)
        )
        
        if df_game_ind is not None and not df_game_ind.empty:
            g_p_col = next((c for c in df_game_ind.columns if c.upper() == 'PLAYER'), None)
            if g_p_col:
                match_mask = [robust_player_match(name, player_name) for name in df_game_ind[g_p_col]]
                p_game_row = df_game_ind[match_mask]
                
                if not p_game_row.empty:
                    p_stats = p_game_row.iloc[0].to_dict()
                    
                    is_t1 = g['t1'] == team_name
                    opp_team = g['t2'] if is_t1 else g['t1']
                    pts_self = g['pts1'] if is_t1 else g['pts2']
                    pts_opp = g['pts2'] if is_t1 else g['pts1']
                    is_win = pts_self > pts_opp
                    
                    record = {
                        "Round": g['round'],
                        "Opponent": opp_team,
                        "Matchup": f"{g['round']} vs {opp_team} ({'W' if is_win else 'L'} {pts_self}-{pts_opp})",
                        "Is_Win": is_win
                    }
                    record.update(p_stats)
                    trend_records.append(record)
                    
    return pd.DataFrame(trend_records)

def highlight_scouting_outliers(val, col_name, actual_sort_col=None, is_large_sample=False):
    """Global scouting thresholds for Bold Red (Elite) and Bold Blue (Liability).
    Adapts thresholds depending on whether it's a large sample (season) or small sample (single game/H2H)."""
    if actual_sort_col and col_name == actual_sort_col:
        return ''
    try:
        v = float(val)
        c_norm = str(col_name).upper().strip()

        if is_large_sample:
            np_elite, np_poor = 1.50, -1.00
            usg_elite, usg_poor = 0.25, 0.15
            efg_margin = 0.08
            to_margin = 0.05
            or_elite = 0.10
            ftr_elite = 0.40
            sit_elite, sit_poor = 1.5, 0.5
        else:
            np_elite, np_poor = 3.00, -2.00
            usg_elite, usg_poor = 0.30, 0.12
            efg_margin = 0.15
            to_margin = 0.08
            or_elite = 0.15
            ftr_elite = 0.50
            sit_elite, sit_poor = 3.0, 0.5

        # 1. DEF_NP Special Check
        if 'DEF_NP' in c_norm:
            def_elite = 0.50 if is_large_sample else 1.00
            def_poor = -0.50 if is_large_sample else -1.00
            if v >= def_elite: return 'color: #e06666; font-weight: bold;'
            if v <= def_poor: return 'color: #6fa8dc; font-weight: bold;'

        # 2. Situational Volumes (Checked before OFF_/DEF_ so PTS_OFF_TO matches here)
        elif any(x in c_norm for x in ['PTS_OFF_TO', 'PTSS_OFF_TO', '2ND_CHANCE', 'FAST_BREAK']):
            if v >= sit_elite: return 'color: #e06666; font-weight: bold;'
            if v <= sit_poor: return 'color: #6fa8dc; font-weight: bold;'

        # 3. General Net Points Thresholds
        elif any(x in c_norm for x in ['NET_', 'TOTAL_NP', 'OFF_', 'DEF_']):
            if v >= np_elite: return 'color: #e06666; font-weight: bold;'
            if v <= np_poor: return 'color: #6fa8dc; font-weight: bold;'

        # 4. USG%
        if 'USG' in c_norm:
            if v >= usg_elite: return 'color: #e06666; font-weight: bold;'
            if v <= usg_poor: return 'color: #6fa8dc; font-weight: bold;'

        # 5. eFG% & TS%
        if 'EFG' in c_norm:
            ref = globals().get('avg_efg', 0.52)
            if v >= ref + efg_margin: return 'color: #e06666; font-weight: bold;'
            if v <= ref - efg_margin: return 'color: #6fa8dc; font-weight: bold;'

        if 'TS%' in c_norm:
            ref = globals().get('avg_efg', 0.52) + 0.03
            if v >= ref + efg_margin: return 'color: #e06666; font-weight: bold;'
            if v <= ref - efg_margin: return 'color: #6fa8dc; font-weight: bold;'

        # 6. TO%
        if 'TO%' in c_norm or 'TOV%' in c_norm:
            ref = globals().get('avg_to', 0.16)
            if v <= ref - to_margin: return 'color: #e06666; font-weight: bold;'
            if v >= ref + to_margin: return 'color: #6fa8dc; font-weight: bold;'

        # 7. OR%
        if 'OR%' in c_norm or 'ORB%' in c_norm:
            if v >= or_elite: return 'color: #e06666; font-weight: bold;'
            
        # 7b. DR%
        if 'DR%' in c_norm or 'DRB%' in c_norm:
            dr_elite = 0.22 if is_large_sample else 0.28
            if v >= dr_elite: return 'color: #e06666; font-weight: bold;'

        # 8. FTR
        if 'FTR' in c_norm:
            if v >= ftr_elite: return 'color: #e06666; font-weight: bold;'

        # 9. AST/TO
        if 'AST/TO' in c_norm:
            ast_to_elite = 2.5 if is_large_sample else 3.0
            ast_to_poor = 0.8 if is_large_sample else 0.5
            if v >= ast_to_elite: return 'color: #e06666; font-weight: bold;'
            if v <= ast_to_poor: return 'color: #6fa8dc; font-weight: bold;'

        # 10. Points per Play
        if 'PLAY' in c_norm and 'PTS' in c_norm:
            if v >= 1.20: return 'color: #e06666; font-weight: bold;'
            if v <= 0.85: return 'color: #6fa8dc; font-weight: bold;'
    except:
        pass
    return ''

@st.cache_data(max_entries=10, ttl=3600, show_spinner=False)
def get_league_player_leaderboard(league, season, phase_ui, avg_mode):
    """Gathers every player from every team in the league into one table."""
    all_teams = get_teams_in_league(league, season)
    all_players_list = []
    
    if phase_ui == "Overall Season":
        season_dir = os.path.join(DATA_BASE_PATH, league, season)
        reg_dir = os.path.join(season_dir, "Regular_Season", "aggregate_individual")
        if os.path.exists(reg_dir):
            actual_phase = "Regular_Season"
        elif os.path.exists(season_dir):
            cand = [
                d for d in sorted(os.listdir(season_dir))
                if os.path.exists(os.path.join(season_dir, d, "aggregate_individual"))
            ]
            actual_phase = cand[0] if cand else "Regular_Season"
        else:
            actual_phase = "Regular_Season"
    else:
        actual_phase = phase_ui.split(" - ")[0].replace(" ", "_")
    
    for team in all_teams:
        df_team = load_individual_aggregate(team, league, season, actual_phase, avg_mode=avg_mode)
        if df_team is not None and not df_team.empty:
            df_team['Team_Name'] = team 
            all_players_list.append(df_team)

    if not all_players_list:
        return pd.DataFrame()
        
    final_df = pd.concat(all_players_list, ignore_index=True)

    # --- THE IMPROVED FILTER ---
    # We filter out anything that looks like a Team or a Total row
    # This catches "TEAM Valencia", "Team Events", "TOTAL", etc.
    keywords = ['TEAM', 'EQUIP', 'EQUIPO', 'TOTAL', '--- TOTAL ---']
    pattern = '|'.join(keywords)
    
    # We find the 'Player' column (regardless of case)
    p_col = next((c for c in final_df.columns if c.upper() == 'PLAYER'), 'Player')
    
    mask_human = ~final_df[p_col].str.contains(pattern, case=False, na=False)
    final_df = final_df[mask_human].copy()

    return final_df
def normalize_str(text):
    if not text: return ""
    import unicodedata
    import re
    # 1. Basic cleaning
    s = str(text).strip().upper()
    
    # 2. Handle all types of apostrophes specifically
    # Replace straight ('), curly (’), and backtick (`) with a space
    s = s.replace("'", " ").replace("’", " ").replace("`", " ")
    
    # 3. Remove accents (SANDÁ -> SANDA)
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode('utf-8')
    
    # 4. Remove dots and everything that isn't a letter or a number
    s = re.sub(r'[^A-Z0-9 ]', ' ', s)
    
    # 5. Collapse multiple spaces into one
    s = re.sub(r'\s+', ' ', s).strip()
    return s
@st.cache_data(max_entries=5, show_spinner=False)
def get_logo_filename_map(last_mod_time):
    """Creates a dictionary mapping NORMALIZED team names to actual filenames.
    Supports PNG and JPG/JPEG.
    """
    folder_path = os.path.join(LOGOS_PATH, "teams")
    if not os.path.exists(folder_path):
        return {}
    
    mapping = {}
    valid_extensions = (".png", ".jpg", ".jpeg")
    
    for f in os.listdir(folder_path):
        if f.lower().endswith(valid_extensions):
            # Get name without any extension
            name_part = os.path.splitext(f)[0]
            team_key = normalize_str(name_part)
            mapping[team_key] = f
    return mapping

@st.cache_data(max_entries=80, show_spinner=False)
def get_team_icon(team_name, current_league=None):
    """Finds logo using normalized matching. 
    If 'League Average', returns the logo for the specific league.
    """
    if not team_name:
        return None
        
    # --- NEW: Handle League Average Case ---
    if team_name == "League Average" and current_league in LEAGUE_CONFIG:
        logo_filename = LEAGUE_CONFIG[current_league].get("logo", "FEB.png")
        os_path = os.path.join(LOGOS_PATH, logo_filename)
        mime_type = "image/png" # League logos are usually png
    else:
        # --- Existing Team Logo Logic ---
        folder_path = os.path.join(LOGOS_PATH, "teams")
        mtime = os.path.getmtime(folder_path) if os.path.exists(folder_path) else 0
        logo_map = get_logo_filename_map(mtime)
        
        search_name = normalize_str(team_name)
        actual_filename = logo_map.get(search_name)
        
        # Fuzzy Fallback
        if not actual_filename:
            for key, filename in logo_map.items():
                if key in search_name or search_name in key:
                    actual_filename = filename
                    break
        
        if actual_filename:
            os_path = os.path.join(LOGOS_PATH, "teams", actual_filename)
            ext = os.path.splitext(actual_filename)[1].lower().replace(".", "")
            mime_type = f"image/{ext if ext != 'jpg' else 'jpeg'}"
        else:
            os_path = os.path.join(LOGOS_PATH, "FEB.png")
            mime_type = "image/png"
        
    if os.path.exists(os_path):
        try:
            with open(os_path, "rb") as f:
                data = base64.b64encode(f.read()).decode("utf-8")
                return f"data:{mime_type};base64,{data}"
        except Exception:
            return None
    return None
def get_sig_words(text):
    s = normalize_str(text)
    ignore = {'THE', 'CLUB', 'BASQUET', 'BASKET', 'BALONCESTO', 'DEPORTIVA', 'U.E.', 'C.B.', 'CB'}
    return {w for w in s.split() if len(w) > 2 and w not in ignore}

@st.cache_data(max_entries=20, show_spinner=False)
def get_team_win_counts(league, season, target_team=None):
    mask = (df_index['league'] == league) & (df_index['season'] == season)
    df_ls = df_index[mask]
    
    target_phase = None
    if target_team:
        t_games = df_ls[(df_ls['t1'] == target_team) | (df_ls['t2'] == target_team)]
        reg_phases = []
        for p in t_games['phase'].unique():
            p_lower = str(p).lower()
            if not any(x in p_lower for x in ["playoff", "post", "final", "f4", "semifinal", "cuartos"]):
                reg_phases.append(p)
        if reg_phases:
            target_phase = reg_phases[0]
            
    if target_phase:
        df_ls = df_ls[df_ls['phase'] == target_phase]
    else:
        def is_not_post(p):
            p_lower = str(p).lower()
            return not any(x in p_lower for x in ["playoff", "post", "final", "f4", "semifinal", "cuartos"])
        df_ls = df_ls[df_ls['phase'].apply(is_not_post)]

    all_teams_in_set = set(df_ls['t1'].unique()) | set(df_ls['t2'].unique())
    win_counts = {t: 0 for t in all_teams_in_set}
        
    for _, row in df_ls.iterrows():
        t1, t2 = row['t1'], row['t2']
        p1, p2 = row['pts1'], row['pts2']
        
        norm_t1 = next((team for team in all_teams_in_set if len(get_sig_words(team) & get_sig_words(t1)) > 0), t1)
        norm_t2 = next((team for team in all_teams_in_set if len(get_sig_words(team) & get_sig_words(t2)) > 0), t2)
        
        if p1 > p2:
            win_counts[norm_t1] = win_counts.get(norm_t1, 0) + 1
        elif p2 > p1:
            win_counts[norm_t2] = win_counts.get(norm_t2, 0) + 1
            
    return win_counts

@st.cache_data(max_entries=20, show_spinner=False)
def get_opponent_tiers(league, season, target_team=None):
    win_counts = get_team_win_counts(league, season, target_team)
    sorted_teams = sorted(win_counts.keys(), key=lambda x: win_counts[x], reverse=True)
    n = len(sorted_teams)
    
    top_n = min(5, n)
    top_5 = sorted_teams[:top_n]
    
    if n > top_n:
        bot_n = min(5, n - top_n)
        bottom_5 = sorted_teams[-bot_n:] if bot_n > 0 else []
    else:
        bottom_5 = []
        
    rest = [t for t in sorted_teams if t not in top_5 and t not in bottom_5]
    
    return {
        "Top 5 Teams": tuple(top_5),
        "Bottom 5 Teams": tuple(bottom_5),
        "Middle Teams": tuple(rest),
        "All Teams": tuple(sorted_teams)
    }

@st.cache_data(max_entries=30, show_spinner=False)
@st.cache_data(max_entries=30, show_spinner=False)
def get_dynamic_team_volumes_filtered(team_name, league, season, allowed_opponents_tuple=None, result_filter="All", venue_filter="All"):
    mask = (df_index['league'] == league) & (df_index['season'] == season) & \
           ((df_index['t1'] == team_name) | (df_index['t2'] == team_name))
    games = df_index[mask]

    stats_acc = {
        "pts": 0, "f2m": 0, "f2a": 0, "f3m": 0, "f3a": 0, "ftm": 0, "fta": 0,
        "drb": 0, "orb": 0, "tov": 0, "pts_off_to": 0, "pts_2nd_ch": 0, "pts_fb": 0
    }
    rival_stats_acc = stats_acc.copy()
    total_gp = 0

    for _, row in games.iterrows():
        is_t1 = row['t1'] == team_name
        if venue_filter == "Home" and not is_t1:
            continue
        if venue_filter == "Away" and is_t1:
            continue

        pts_self = row['pts1'] if is_t1 else row['pts2']
        pts_opp = row['pts2'] if is_t1 else row['pts1']
        if result_filter == "Win" and not (pts_self > pts_opp):
            continue
        if result_filter == "Loss" and not (pts_self < pts_opp):
            continue

        opp_team = row['t2'] if is_t1 else row['t1']

        if allowed_opponents_tuple is not None:
            opp_words = get_sig_words(opp_team)
            match_found = False
            for allowed_opp in allowed_opponents_tuple:
                allowed_words = get_sig_words(allowed_opp)
                if len(opp_words & allowed_words) > 0:
                    match_found = True
                    break
            if not match_found:
                continue

        game_data = get_raw_game_data_custom(row['path'])
        if not game_data:
            continue

        total_gp += 1
        raw_self = game_data['t1_stats'] if is_t1 else game_data['t2_stats']
        raw_opp = game_data['t2_stats'] if is_t1 else game_data['t1_stats']

        for k in stats_acc:
            stats_acc[k] += float(raw_self.get(k, 0))
            rival_stats_acc[k] += float(raw_opp.get(k, 0))

    if total_gp == 0:
        empty = {k: 0.0 for k in stats_acc}
        empty['gp'] = 0
        return empty, empty

    avg_self = {k: v / total_gp for k, v in stats_acc.items()}
    avg_self['gp'] = total_gp
    avg_opp = {k: v / total_gp for k, v in rival_stats_acc.items()}
    avg_opp['gp'] = total_gp

    return avg_self, avg_opp

@st.cache_data(max_entries=30, show_spinner=False)
def load_filtered_player_aggregate_net(target_team, league, season, allowed_opponents_tuple=None, avg_mode="Scouting (Player GP)", result_filter="All", venue_filter="All"):
    mask = (df_index['league'] == league) & (df_index['season'] == season)
    df_ls = df_index[mask]

    all_game_stats = []
    for _, row in df_ls.iterrows():
        is_t1 = row['t1'] == target_team
        is_t2 = row['t2'] == target_team
        if not (is_t1 or is_t2):
            continue
        if venue_filter == "Home" and not is_t1:
            continue
        if venue_filter == "Away" and is_t1:
            continue

        pts_self = row['pts1'] if is_t1 else row['pts2']
        pts_opp = row['pts2'] if is_t1 else row['pts1']
        if result_filter == "Win" and not (pts_self > pts_opp):
            continue
        if result_filter == "Loss" and not (pts_self < pts_opp):
            continue

        opp_team = row['t2'] if is_t1 else row['t1']
        if allowed_opponents_tuple is not None:
            opp_words = get_sig_words(opp_team)
            if not any(len(opp_words & get_sig_words(allowed)) > 0 for allowed in allowed_opponents_tuple):
                continue

        df_game = load_single_game_individual(row['path'], target_team)
        if df_game is not None and not df_game.empty:
            all_game_stats.append(df_game)
            
    if not all_game_stats:
        return None
        
    combined = pd.concat(all_game_stats, ignore_index=True)
    cols_to_sum = combined.select_dtypes(include=['number']).columns.tolist()
    
    h2h_totals = combined.groupby('Player', as_index=False)[cols_to_sum].sum()
    
    if avg_mode == "Season Value (Team GP)":
        divisor = float(len(all_game_stats))
    else:
        divisor = h2h_totals['GP'].replace(0, 1)
        
    for col in h2h_totals.columns:
        if col in ['Player', 'Team_Name', 'GP']:
            continue
        h2h_totals[col] = h2h_totals[col] / divisor
        
    h2h_totals['Team_Name'] = target_team
    return h2h_totals

@st.cache_data(max_entries=30, show_spinner=False)
def load_filtered_player_aggregate_classic(target_team, league, season, allowed_opponents_tuple=None, avg_mode="Scouting (Player GP)", result_filter="All", venue_filter="All"):
    mask = (df_index['league'] == league) & (df_index['season'] == season)
    df_ls = df_index[mask]

    all_game_stats = []
    for _, row in df_ls.iterrows():
        is_t1 = row['t1'] == target_team
        is_t2 = row['t2'] == target_team
        if not (is_t1 or is_t2):
            continue
        if venue_filter == "Home" and not is_t1:
            continue
        if venue_filter == "Away" and is_t1:
            continue

        pts_self = row['pts1'] if is_t1 else row['pts2']
        pts_opp = row['pts2'] if is_t1 else row['pts1']
        if result_filter == "Win" and not (pts_self > pts_opp):
            continue
        if result_filter == "Loss" and not (pts_self < pts_opp):
            continue

        opp_team = row['t2'] if is_t1 else row['t1']
        if allowed_opponents_tuple is not None:
            opp_words = get_sig_words(opp_team)
            if not any(len(opp_words & get_sig_words(allowed)) > 0 for allowed in allowed_opponents_tuple):
                continue

        df_game = load_single_game_classic_individual(row['path'], target_team)
        if df_game is not None and not df_game.empty:
            all_game_stats.append(df_game)

    if not all_game_stats:
        return None

    combined = pd.concat(all_game_stats, ignore_index=True)
    cols_to_sum = [
        "PTS", "F2M", "F2A", "F3M", "F3A", "FTM", "FTA", "AS", "ORB", "DRB", "TOV",
        "Pts_off_TO", "2nd_Chance", "Fast_Break", "FGA", "FGM", "GP", "MIN",
        "Team_FGA", "Team_FTA", "Team_TOV", "Team_ORB", "Opp_DRB", "Team_DRB", "Opp_ORB", "Team_MP",
        "RIM FGA", "RIM FGM", "PAINT FGA", "PAINT FGM", "MR FGA", "MR FGM",
        "COR3 FGA", "COR3 FGM", "ATB3 FGA", "ATB3 FGM", "Plays",
    ]

    valid_cols = [c for c in cols_to_sum if c in combined.columns]
    h2h_totals = combined.groupby('Player', as_index=False)[valid_cols].sum()

    if avg_mode == "Season Value (Team GP)":
        divisor = float(len(all_game_stats))
    else:
        divisor = h2h_totals['GP'].replace(0, 1)

    skip_cols = {'Player', 'Team_Name', 'GP', 'Team_FGA', 'Team_FTA', 'Team_TOV', 'Team_ORB', 'Opp_DRB', 'Team_DRB', 'Opp_ORB', 'Team_MP'}
    for col in h2h_totals.columns:
        if col in skip_cols:
            continue
        h2h_totals[col] = h2h_totals[col] / divisor

    h2h_totals['eFG%'] = h2h_totals.apply(lambda x: (x.get('FGM', 0) + 0.5 * x.get('F3M', 0)) / x['FGA'] if x.get('FGA', 0) > 0 else 0, axis=1)
    h2h_totals['TO%'] = h2h_totals.apply(lambda x: x.get('TOV', 0) / (x.get('FGA', 0) + 0.44 * x.get('FTA', 0) + x.get('TOV', 0)) if (x.get('FGA', 0) + 0.44 * x.get('FTA', 0) + x.get('TOV', 0)) > 0 else 0, axis=1)
    h2h_totals['FTR'] = h2h_totals.apply(lambda x: x.get('FTM', 0) / x['FGA'] if x.get('FGA', 0) > 0 else 0, axis=1)
    h2h_totals['TS%'] = h2h_totals.apply(lambda x: x.get('PTS', 0) / (2 * (x.get('FGA', 0) + 0.44 * x.get('FTA', 0))) if (x.get('FGA', 0) + 0.44 * x.get('FTA', 0)) > 0 else 0, axis=1)
    h2h_totals['Pts/Play'] = h2h_totals.apply(lambda x: x.get('PTS', 0) / x.get('Plays', 1) if x.get('Plays', 0) > 0 else 0, axis=1)
    h2h_totals['AST/TO'] = h2h_totals.apply(lambda x: x.get('AS', 0) / x.get('TOV', 1) if x.get('TOV', 0) > 0 else 0, axis=1)
    h2h_totals['USG%'] = h2h_totals.apply(lambda x: ((x.get('FGA', 0) + 0.44 * x.get('FTA', 0) + x.get('TOV', 0)) * (x.get('Team_MP', 200) / 5)) / (x.get('MIN', 1) * (x.get('Team_FGA', 1) + 0.44 * x.get('Team_FTA', 0) + x.get('Team_TOV', 0))) if (x.get('MIN', 0) > 0 and (x.get('Team_FGA', 0) + 0.44 * x.get('Team_FTA', 0) + x.get('Team_TOV', 0)) > 0) else 0, axis=1)
    h2h_totals['OR%'] = h2h_totals.apply(lambda x: (x.get('ORB', 0) * (x.get('Team_MP', 200) / 5)) / (x.get('MIN', 1) * (x.get('Team_ORB', 1) + x.get('Opp_DRB', 0))) if (x.get('MIN', 0) > 0 and (x.get('Team_ORB', 0) + x.get('Opp_DRB', 0)) > 0) else 0, axis=1)
    h2h_totals['DR%'] = h2h_totals.apply(lambda x: (x.get('DRB', 0) * (x.get('Team_MP', 200) / 5)) / (x.get('MIN', 1) * (x.get('Team_DRB', 1) + x.get('Opp_ORB', 0))) if (x.get('MIN', 0) > 0 and (x.get('Team_DRB', 0) + x.get('Opp_ORB', 0)) > 0) else 0, axis=1)
    h2h_totals['Team_Name'] = target_team

    return h2h_totals


@st.cache_data(max_entries=80, show_spinner=False)
def load_single_game_individual(file_path, target_team):
    try:
        file_path = str(file_path).replace('\\', '/')
        if not os.path.exists(file_path) and "informes_data" in file_path:
            file_path = file_path[file_path.find("informes_data"):]

        phase_folder = os.path.dirname(os.path.dirname(file_path))
        individual_dir = os.path.join(phase_folder, "individual")
        
        if not os.path.exists(individual_dir):
            return None

        raw_name = os.path.basename(file_path)
        match = re.search(r'(\d+)', raw_name)
        if not match: 
            return None
        target_id = str(match.group(1))

        matching_file = None
        for f in sorted(os.listdir(individual_dir), key=lambda x: 0 if x.endswith(".parquet") else 1):
            if not f.startswith("NP_") or not (f.endswith(".parquet") or f.endswith(".xlsx")): 
                continue
            nums_in_file = re.findall(r'\d+', f)
            if nums_in_file and target_id == nums_in_file[0]:
                matching_file = f
                break
        
        if not matching_file:
            return None

        full_path = os.path.join(individual_dir, matching_file)
        df = read_table(full_path, header=0)
        if df is None or df.empty:
            return None
        
        p_col = next((c for c in df.columns if c.upper() == 'PLAYER'), 'Player')
        if p_col != 'Player':
            df = df.rename(columns={p_col: 'Player'})
            
        df = df[~df['Player'].astype(str).str.contains('TOTAL|EQUIP|TEAM', na=False, case=False)]

        def make_match_key(text):
            if not text or pd.isna(text): return ""
            s = normalize_str(str(text))
            return re.sub(r'[\s\.]+', '', s)

        nk_target = make_match_key(target_team)

        team_col = None
        for col in df.columns:
            if col.strip().upper() in ['TEAM', 'EQUIP', 'EQUIPO', 'CLUB', 'EQUIPOS']:
                team_col = col
                break
        
        if not team_col:
            return None

        def is_team_match(row_val):
            nk_row = make_match_key(row_val)
            if not nk_row or not nk_target: return False
            return (nk_row == nk_target) or (nk_row in nk_target and len(nk_row) > 4) or (nk_target in nk_row)

        mask = df[team_col].apply(is_team_match)
        df_filtered = df[mask].copy()

        df_filtered['Player'] = df_filtered['Player'].apply(clean_player_name)

        for col in df_filtered.columns:
            if col.strip().upper() == 'GP':
                df_filtered = df_filtered.rename(columns={col: 'GP'})
                break
        
        if 'GP' not in df_filtered.columns:
            df_filtered['GP'] = 1

        return df_filtered
        
    except Exception:
        return None
@st.cache_data(max_entries=100, ttl=1800, show_spinner=False)
def load_single_game_stints(file_path):
    try:
        file_path = str(file_path).replace('\\', '/')
        if not os.path.exists(file_path) and "informes_data" in file_path:
            file_path = file_path[file_path.find("informes_data"):]

        phase_folder = os.path.dirname(os.path.dirname(file_path))
        stints_dir = os.path.join(phase_folder, "stints")
        if not os.path.exists(stints_dir):
            return None

        raw_name = os.path.basename(file_path)
        match = re.search(r'(\d+)', raw_name)
        if not match:
            return None
        target_id = str(match.group(1))

        matching_file = None
        for f in sorted(os.listdir(stints_dir)):
            if not f.startswith("STINTS_") or not f.endswith(".parquet"):
                continue
            nums_in_file = re.findall(r'\d+', f)
            if nums_in_file and target_id == nums_in_file[0]:
                matching_file = f
                break

        if not matching_file:
            return None

        full_path = os.path.join(stints_dir, matching_file)
        df = pd.read_parquet(full_path)
        return df if df is not None and not df.empty else None
    except Exception:
        return None
@st.cache_data(max_entries=30, ttl=1800, show_spinner=False)
def get_filtered_team_stints(team_name, league, season, allowed_opponents_tuple=None, result_filter="All", venue_filter="All"):
    mask = (df_index['league'] == league) & (df_index['season'] == season) & \
           ((df_index['t1'] == team_name) | (df_index['t2'] == team_name))
    games = df_index[mask]

    all_frames = []
    n_games = 0
    n_ot_games = 0
    team_words = get_sig_words(team_name)
    team_norm = normalize_str(team_name)

    for g_idx, (_, row) in enumerate(games.iterrows()):
        is_t1 = row['t1'] == team_name
        if venue_filter == "Home" and not is_t1:
            continue
        if venue_filter == "Away" and is_t1:
            continue

        pts_self = row['pts1'] if is_t1 else row['pts2']
        pts_opp = row['pts2'] if is_t1 else row['pts1']
        if result_filter == "Win" and not (pts_self > pts_opp):
            continue
        if result_filter == "Loss" and not (pts_self < pts_opp):
            continue

        opp_team = row['t2'] if is_t1 else row['t1']
        if allowed_opponents_tuple is not None:
            opp_words = get_sig_words(opp_team)
            if not any(len(opp_words & get_sig_words(allowed)) > 0 for allowed in allowed_opponents_tuple):
                continue

        df_st = load_single_game_stints(row['path'])
        if df_st is None or df_st.empty:
            continue

        st_teams = df_st["Team"].dropna().unique().tolist()
        matched_st_team = None
        for st_t in st_teams:
            if normalize_str(st_t) == team_norm:
                matched_st_team = st_t
                break
        if not matched_st_team:
            opp_norm = normalize_str(opp_team)
            for st_t in st_teams:
                nst = normalize_str(st_t)
                if (team_norm in nst or nst in team_norm) and nst != opp_norm:
                    matched_st_team = st_t
                    break
        if not matched_st_team and team_words:
            best_ov = 0
            for st_t in st_teams:
                ov = len(team_words & get_sig_words(st_t))
                if ov > best_ov:
                    best_ov = ov
                    matched_st_team = st_t

        if not matched_st_team:
            continue

        df_t = df_st[df_st["Team"] == matched_st_team].copy()
        if df_t.empty:
            continue

        n_games += 1
        g_end = float(pd.to_numeric(df_st.get("Game_End_Min", 40.0), errors="coerce").max() or 40.0)
        if g_end > 40.5:
            n_ot_games += 1

        df_t["Game_Idx"] = g_idx
        df_t["Game_End_Min"] = g_end
        df_t["Player"] = df_t["Player"].apply(clean_player_name)

        num_cols = [
            "Start_Min", "End_Min", "Plus_Minus",
            "Lineup_Total_NP", "Lineup_Shooting", "Lineup_TOV", "Lineup_ORB", "Lineup_FT",
            "Lineup_Off_NP", "Lineup_Off_Shooting", "Lineup_Off_TOV", "Lineup_Off_ORB", "Lineup_Off_FT",
            "Lineup_Def_NP", "Lineup_Def_Shooting", "Lineup_Def_TOV", "Lineup_Def_ORB", "Lineup_Def_FT",
            "Ind_Total_NP", "Ind_Shooting", "Ind_TOV", "Ind_ORB", "Ind_FT",
            "Ind_Off_NP", "Ind_Off_Shooting", "Ind_Off_TOV", "Ind_Off_ORB", "Ind_Off_FT",
            "Ind_Def_NP", "Ind_Def_Shooting", "Ind_Def_TOV", "Ind_Def_ORB", "Ind_Def_FT",
        ]
        for nc in num_cols:
            if nc in df_t.columns:
                df_t[nc] = pd.to_numeric(df_t[nc], errors="coerce").fillna(0.0)
            else:
                df_t[nc] = 0.0

        all_frames.append(df_t)

    if not all_frames:
        return None, 0, 0

    return pd.concat(all_frames, ignore_index=True), n_games, n_ot_games
@st.cache_data(max_entries=100, ttl=1800, show_spinner=False)
def load_single_game_lineups(file_path):
    try:
        file_path = str(file_path).replace('\\', '/')
        if not os.path.exists(file_path) and "informes_data" in file_path:
            file_path = file_path[file_path.find("informes_data"):]

        phase_folder = os.path.dirname(os.path.dirname(file_path))
        stints_dir = os.path.join(phase_folder, "stints")
        if not os.path.exists(stints_dir):
            return None

        raw_name = os.path.basename(file_path)
        match = re.search(r'(\d+)', raw_name)
        if not match:
            return None
        target_id = str(match.group(1))

        matching_file = None
        for f in sorted(os.listdir(stints_dir)):
            if not f.startswith("LINEUPS_") or not f.endswith(".parquet"):
                continue
            nums_in_file = re.findall(r'\d+', f)
            if nums_in_file and target_id == nums_in_file[0]:
                matching_file = f
                break

        if not matching_file:
            return None

        df = pd.read_parquet(os.path.join(stints_dir, matching_file))
        return df if df is not None and not df.empty else None
    except Exception:
        return None


@st.cache_data(max_entries=30, ttl=1800, show_spinner=False)
def get_filtered_team_lineups(team_name, league, season, allowed_opponents_tuple=None, result_filter="All", venue_filter="All"):
    mask = (df_index['league'] == league) & (df_index['season'] == season) & \
           ((df_index['t1'] == team_name) | (df_index['t2'] == team_name))
    games = df_index[mask]

    all_frames = []
    team_words = get_sig_words(team_name)
    team_norm = normalize_str(team_name)

    for g_idx, (_, row) in enumerate(games.iterrows()):
        is_t1 = row['t1'] == team_name
        if venue_filter == "Home" and not is_t1:
            continue
        if venue_filter == "Away" and is_t1:
            continue

        pts_self = row['pts1'] if is_t1 else row['pts2']
        pts_opp = row['pts2'] if is_t1 else row['pts1']
        if result_filter == "Win" and not (pts_self > pts_opp):
            continue
        if result_filter == "Loss" and not (pts_self < pts_opp):
            continue

        opp_team = row['t2'] if is_t1 else row['t1']
        if allowed_opponents_tuple is not None:
            opp_words = get_sig_words(opp_team)
            if not any(len(opp_words & get_sig_words(allowed)) > 0 for allowed in allowed_opponents_tuple):
                continue

        df_lu = load_single_game_lineups(row['path'])
        if df_lu is None or df_lu.empty:
            continue

        lu_teams = df_lu["Team"].dropna().unique().tolist()
        matched_team = None
        for lt in lu_teams:
            if normalize_str(lt) == team_norm:
                matched_team = lt
                break
        if not matched_team:
            opp_norm = normalize_str(opp_team)
            for lt in lu_teams:
                nlt = normalize_str(lt)
                if (team_norm in nlt or nlt in team_norm) and nlt != opp_norm:
                    matched_team = lt
                    break
        if not matched_team and team_words:
            best_ov = 0
            for lt in lu_teams:
                ov = len(team_words & get_sig_words(lt))
                if ov > best_ov:
                    best_ov = ov
                    matched_team = lt

        if not matched_team:
            continue

        df_t = df_lu[df_lu["Team"] == matched_team].copy()
        if df_t.empty:
            continue

        for lu_c in [
            "Lineup_Off_NP", "Lineup_Off_Shooting", "Lineup_Off_TOV", "Lineup_Off_ORB", "Lineup_Off_FT",
            "Lineup_Def_NP", "Lineup_Def_Shooting", "Lineup_Def_TOV", "Lineup_Def_ORB", "Lineup_Def_FT",
        ]:
            if lu_c not in df_t.columns:
                df_t[lu_c] = 0.0
            else:
                df_t[lu_c] = pd.to_numeric(df_t[lu_c], errors="coerce").fillna(0.0)
        df_t["Game_Idx"] = g_idx
        all_frames.append(df_t)

    if not all_frames:
        return None
    return pd.concat(all_frames, ignore_index=True)
    
@st.cache_data(max_entries=40, ttl=3600, show_spinner=False)
def get_h2h_stats(t1, t2, league, season):
    def make_match_key(text):
        if not text: return ""
        return re.sub(r'[\s\.]+', '', normalize_str(text))

    nk1, nk2 = make_match_key(t1), make_match_key(t2)
    
    mask_ls = (df_index['league'] == league) & (df_index['season'] == season)
    df_ls = df_index[mask_ls].copy()
    if df_ls.empty: return {}, {}

    def is_match(row):
        ik1, ik2 = make_match_key(row['t1']), make_match_key(row['t2'])
        # Fuzzy Match
        m1 = (nk1 in ik1 or ik1 in nk1) and (nk2 in ik2 or ik2 in nk2)
        m2 = (nk1 in ik2 or ik2 in nk1) and (nk2 in ik1 or ik1 in nk2)
        return m1 or m2

    h2h_games = df_ls[df_ls.apply(is_match, axis=1)]

    keys = ['pts', 'f2m', 'f2a', 'f3m', 'f3a', 'ftm', 'fta', 'orb', 'drb', 'tov', 'pts_off_to', 'pts_2nd_ch', 'pts_fb']
    t1_sum = {k: 0.0 for k in keys}
    t2_sum = {k: 0.0 for k in keys}
    t1_sum['gp'] = 0

    # We normalize the sidebar names once before the loop
    n_t1 = normalize_str(t1)

    for _, row in h2h_games.iterrows():
        game_data = get_raw_game_data_custom(row['path'])
        if not game_data: continue

        # --- THE FIX: Use normalized names to identify which stats are which ---
        # We compare the normalized name from the index to the normalized sidebar name
        if normalize_str(row['t1']) == n_t1:
            raw_s1, raw_s2 = game_data['t1_stats'], game_data['t2_stats']
        else:
            raw_s1, raw_s2 = game_data['t2_stats'], game_data['t1_stats']
        
        t1_sum['gp'] += 1
        for k in keys:
            # We use float() and .get() to ensure we never pass a None or String to the sum
            t1_sum[k] += float(raw_s1.get(k, 0))
            t2_sum[k] += float(raw_s2.get(k, 0))

    return t1_sum, t2_sum

@st.cache_data(max_entries=40, ttl=3600, show_spinner=False)
def load_h2h_individual_data(target_team, opponent_team, league, season):
    # 1. Significant Words for matching
    def get_sig_words(text):
        s = normalize_str(text)
        ignore = {'THE', 'CLUB', 'BASQUET', 'BASKET', 'BALONCESTO', 'DEPORTIVA', 'U.E.', 'C.B.'}
        return {w for w in s.split() if len(w) > 2 and w not in ignore}

    target_words = get_sig_words(target_team)
    opponent_words = get_sig_words(opponent_team)

    # 2. Filter Index
    mask_ls = (df_index['league'] == league) & (df_index['season'] == season)
    df_ls = df_index[mask_ls].copy()
    if df_ls.empty: return None
    
    # 3. Matchup Search
    def is_matchup(row):
        t1_w, t2_w = get_sig_words(row['t1']), get_sig_words(row['t2'])
        m1 = len(target_words & t1_w) > 0 and len(opponent_words & t2_w) > 0
        m2 = len(target_words & t2_w) > 0 and len(opponent_words & t1_w) > 0
        return m1 or m2

    matchup_games = df_ls[df_ls.apply(is_matchup, axis=1)]
    
    
    # 4. Load stats if games exist... (Keep rest of the code as is)
    all_game_stats = []
    for _, row in matchup_games.iterrows():
        df_game = load_single_game_individual(row['path'], target_team)
        if df_game is not None and not df_game.empty:
            df_game.columns = [c.strip().upper() for c in df_game.columns]
            all_game_stats.append(df_game)

    if not all_game_stats: return None
    combined = pd.concat(all_game_stats, ignore_index=True)
    cols_to_sum = combined.select_dtypes(include=['number']).columns.tolist()
    h2h_totals = combined.groupby('PLAYER')[cols_to_sum].sum().reset_index().rename(columns={'PLAYER': 'Player'})
    
    # Average the stats
    for col in h2h_totals.columns:
        if col not in ['Player', 'Team', 'GP']:
            h2h_totals[col] = h2h_totals[col] / len(matchup_games)
        
    return h2h_totals
@st.cache_data(max_entries=120, ttl=3600, show_spinner=False)
def get_per_game_volumes_by_phase(team_name, league, season, phase, row_label="TOTAL"):
    folder_phase = phase.split(" - ")[0].replace(" ", "_")
    target_path = os.path.join(DATA_BASE_PATH, league, season, folder_phase, "aggregate")
    pq_path = os.path.join(target_path, f"AGGREGATE_{team_name}.parquet")
    xlsx_path = os.path.join(target_path, f"AGGREGATE_{team_name}.xlsx")
    file_path = pq_path if os.path.exists(pq_path) else xlsx_path
    
    empty_stats = {"gp": 1, "pts": 0, "f2m": 0, "f2a": 0, "f3m": 0, "f3a": 0, "ftm": 0, "fta": 0, "drb": 0, "orb": 0, "tov": 0,"pts_off_to": 0, "pts_2nd_ch": 0, "pts_fb": 0}

    if os.path.exists(file_path):
        try:
            df = read_table(file_path, header=None)
            row_t = df[df[0] == row_label].iloc[0]
            gp = clean_num(row_t[1])
            
            if gp == 0: return empty_stats
            
            return {
                "gp": gp, 
                "pts": clean_num(row_t[2])/gp, "f2m": clean_num(row_t[3])/gp,
                "f2a": clean_num(row_t[4])/gp, "f3m": clean_num(row_t[5])/gp, 
                "f3a": clean_num(row_t[6])/gp, "ftm": clean_num(row_t[7])/gp, 
                "fta": clean_num(row_t[8])/gp, "drb": clean_num(row_t[10])/gp,
                "orb": clean_num(row_t[11])/gp, "tov": clean_num(row_t[15])/gp,
                "pts_off_to": clean_num(row_t[20])/gp,
                "pts_2nd_ch": clean_num(row_t[21])/gp,
                "pts_fb": clean_num(row_t[22])/gp
            }
        except: 
            return empty_stats
    return empty_stats

@st.cache_data(max_entries=120, ttl=3600, show_spinner=False)
def get_per_game_volumes(team_name, league, season, row_label="TOTAL"):
    total_gp = 0
    stats_acc = {
        "pts": 0, "f2m": 0, "f2a": 0, "f3m": 0, "f3a": 0, "ftm": 0, "fta": 0, 
        "drb": 0, "orb": 0, "tov": 0,
        "pts_off_to": 0, "pts_2nd_ch": 0, "pts_fb": 0
    }
    found_any = False

    season_path = os.path.join(DATA_BASE_PATH, league, season)
    pq_filename = f"AGGREGATE_{team_name}.parquet"
    xlsx_filename = f"AGGREGATE_{team_name}.xlsx"
    
    for root, dirs, files in os.walk(season_path):
        if os.path.basename(root).lower() == "aggregate":
            chosen_file = pq_filename if pq_filename in files else (xlsx_filename if xlsx_filename in files else None)
            if chosen_file:
                try:
                    df = read_table(os.path.join(root, chosen_file), header=None)
                    matching_rows = df[df[0] == row_label]
                    if matching_rows.empty:
                        continue
                    
                    row_t = matching_rows.iloc[0]
                    gp = clean_num(row_t[1])
                    
                    if gp > 0:
                        found_any = True
                        total_gp += gp
                        stats_acc["pts"] += clean_num(row_t[2])
                        stats_acc["f2m"] += clean_num(row_t[3])
                        stats_acc["f2a"] += clean_num(row_t[4])
                        stats_acc["f3m"] += clean_num(row_t[5])
                        stats_acc["f3a"] += clean_num(row_t[6])
                        stats_acc["ftm"] += clean_num(row_t[7])
                        stats_acc["fta"] += clean_num(row_t[8])
                        stats_acc["drb"] += clean_num(row_t[10])
                        stats_acc["orb"] += clean_num(row_t[11])
                        stats_acc["tov"] += clean_num(row_t[15])
                        stats_acc["pts_off_to"] += clean_num(row_t[20])
                        stats_acc["pts_2nd_ch"] += clean_num(row_t[21])
                        stats_acc["pts_fb"] += clean_num(row_t[22])
                except:
                    continue

    if not found_any or total_gp == 0:
        return {"gp": 1, "pts": 0, "f2m": 0, "f2a": 0, "f3m": 0, "f3a": 0, "ftm": 0, "fta": 0, "drb": 0, "orb": 0, "tov": 0, "pts_off_to": 0, "pts_2nd_ch": 0, "pts_fb": 0}

    return {
        "gp": total_gp,
        "pts": stats_acc["pts"] / total_gp,
        "f2m": stats_acc["f2m"] / total_gp,
        "f2a": stats_acc["f2a"] / total_gp,
        "f3m": stats_acc["f3m"] / total_gp,
        "f3a": stats_acc["f3a"] / total_gp,
        "ftm": stats_acc["ftm"] / total_gp,
        "fta": stats_acc["fta"] / total_gp,
        "drb": stats_acc["drb"] / total_gp,
        "orb": stats_acc["orb"] / total_gp,
        "tov": stats_acc["tov"] / total_gp,
        "pts_off_to": stats_acc["pts_off_to"] / total_gp,
        "pts_2nd_ch": stats_acc["pts_2nd_ch"] / total_gp,
        "pts_fb": stats_acc["pts_fb"] / total_gp
    }
    
@st.cache_data(max_entries=80, show_spinner=False)
def load_individual_aggregate(team_name, league, season, phase=None, avg_mode="Scouting (Player GP)"):
    if phase is None or not isinstance(phase, str) or phase == "":
        folder_phase = "Regular_Season"
    else:
        folder_phase = phase.split(" - ")[0].replace(" ", "_")
    
    base_ind_dir = os.path.join(
        DATA_BASE_PATH, league, season, folder_phase, "aggregate_individual"
    )
    pq_path = os.path.join(base_ind_dir, f"AGG_IND_{team_name.strip()}.parquet")
    xlsx_path = os.path.join(base_ind_dir, f"AGG_IND_{team_name.strip()}.xlsx")
    file_path = pq_path if os.path.exists(pq_path) else xlsx_path

    if not os.path.exists(file_path):
        return None

    try:
        df = read_table(file_path, header=0)
        if df is None or df.empty:
            return None
        p_col = next((c for c in df.columns if c.upper() == 'PLAYER'), 'Player')
        all_teams = get_teams_in_league(league, season)
        
        def is_valid_player_row(val):
            val_str = str(val).upper().strip()
            if any(term in val_str for term in ['TOTAL', '---', 'EQUIP', 'TEAM', 'ENTRENADOR']): return False
            if any(team.upper() == val_str for team in all_teams): return False
            if len(val_str) < 2: return False # Changed to 2 to allow "LO"
            return True

        df = df[df[p_col].apply(is_valid_player_row)].copy()
        
        # --- THE FIX: CLEAN NAMES AND MERGE DUPLICATES ---
        df[p_col] = df[p_col].apply(clean_player_name)
        
        numeric_cols = df.select_dtypes(include=['number']).columns.tolist()
        if 'GP' in df.columns and 'GP' not in numeric_cols:
            df['GP'] = pd.to_numeric(df['GP'], errors='coerce').fillna(0)
            numeric_cols.append('GP')
            
        # Group by the newly cleaned player name to combine their stats!
        df = df.groupby(p_col, as_index=False)[numeric_cols].sum()
        
        # --- Divisor logic ---
        if avg_mode == "Season Value (Team GP)":
            team_stats = get_per_game_volumes(team_name, league, season)
            divisor = float(team_stats.get('gp', 1))
        else:
            divisor = df['GP'].replace(0, 1)

        numeric_cols = df.select_dtypes(include=['number']).columns
        for col in numeric_cols:
            if col != 'GP': 
                df[col] = df[col] / divisor
                
        return df
        
    except Exception as e:
        st.write(f"DEBUG: Error loading {team_name}: {e}")
        return None
    
@st.cache_data(max_entries=80, ttl=1800, show_spinner=False)
def load_single_game_classic_individual(file_path, target_team):
    try:
        df = read_table(file_path, header=None)
        if df is None or df.empty: return None

        mask = df[0].astype(str).str.upper().str.strip().str.startswith("TOTAL")
        total_rows = df[mask].index
        if len(total_rows) < 2: return None

        t1_name = str(df.iloc[1, 0]).strip()
        t2_name = str(df.iloc[2, 0]).strip()

        def make_match_key(text):
            if not text or pd.isna(text): return ""
            return re.sub(r'[\s\.]+', '', normalize_str(str(text)))

        nk_target = make_match_key(target_team)
        nk_t1 = make_match_key(t1_name)
        nk_t2 = make_match_key(t2_name)

        if nk_target == nk_t1 or nk_target in nk_t1 or nk_t1 in nk_target:
            start_idx = 3
            end_idx = total_rows[0]
            t_row, o_row = df.iloc[total_rows[0]], df.iloc[total_rows[1]]
        elif nk_target == nk_t2 or nk_target in nk_t2 or nk_t2 in nk_target:
            start_idx = total_rows[0] + 2
            end_idx = total_rows[1]
            t_row, o_row = df.iloc[total_rows[1]], df.iloc[total_rows[0]]
        else:
            return None

        df_players = df.iloc[start_idx:end_idx].copy()
        if 38 not in df_players.columns: df_players[38] = "0:00"

        def parse_min(val):
            if pd.isna(val): return 0.0
            if hasattr(val, 'hour') and hasattr(val, 'minute'): return val.hour * 60 + val.minute + (getattr(val, 'second', 0) / 60.0)
            val_str = str(val).strip()
            if ':' in val_str:
                parts = val_str.split(':')
                try: return float(parts[0]) + float(parts[1])/60.0
                except: return 0.0
            try: return float(val_str)
            except: return 0.0

        df_players['Team_FGA'] = clean_num(t_row[3]) + clean_num(t_row[5])
        df_players['Team_FTA'] = clean_num(t_row[7])
        df_players['Team_TOV'] = clean_num(t_row[14])
        df_players['Team_ORB'] = clean_num(t_row[10])
        df_players['Opp_DRB'] = clean_num(o_row[9])
        df_players['Team_DRB'] = clean_num(t_row[9])
        df_players['Opp_ORB'] = clean_num(o_row[10])

        t_mp = parse_min(t_row.get(38, "200:00"))
        df_players['Team_MP'] = t_mp if t_mp > 0 else 200.0

        rename_dict = {
            0: "Player", 1: "PTS", 2: "F2M", 3: "F2A", 4: "F3M", 5: "F3A",
            6: "FTM", 7: "FTA", 8: "AS", 9: "DRB", 10: "ORB", 14: "TOV",
            19: "Pts_off_TO", 20: "2nd_Chance", 21: "Fast_Break",
            23: "RIM FGM", 24: "RIM FGA", 26: "PAINT FGM", 27: "PAINT FGA",
            29: "MR FGM", 30: "MR FGA", 32: "COR3 FGM", 33: "COR3 FGA",
            35: "ATB3 FGM", 36: "ATB3 FGA", 38: "MIN_STR",
            39: "Plays", 40: "eFG%", 41: "TS%", 42: "Pts/Play", 44: "FTR", 45: "AST/TO",
        }

        df_players = df_players.rename(columns=rename_dict)
        df_players['Player'] = df_players['Player'].apply(clean_player_name)
        df_players['MIN'] = df_players['MIN_STR'].apply(parse_min)

        cols_to_keep = [
            "Player", "PTS", "F2M", "F2A", "F3M", "F3A", "FTM", "FTA", "AS", "ORB", "DRB", "TOV",
            "Pts_off_TO", "2nd_Chance", "Fast_Break", "MIN", "Team_FGA", "Team_FTA", "Team_TOV",
            "Team_ORB", "Opp_DRB", "Team_DRB", "Opp_ORB", "Team_MP",
            "RIM FGA", "RIM FGM", "PAINT FGA", "PAINT FGM", "MR FGA", "MR FGM",
            "COR3 FGA", "COR3 FGM", "ATB3 FGA", "ATB3 FGM",
            "FTR", "AST/TO", "Plays", "eFG%", "TS%", "Pts/Play",
        ]

        valid_cols = [c for c in cols_to_keep if c in df_players.columns]
        df_players = df_players[valid_cols]

        df_players = df_players[df_players['MIN'] > 0].copy()
        if not df_players.empty and df_players['Team_MP'].iloc[0] < 150:
            total_player_min = df_players['MIN'].sum()
            if total_player_min > 0:
                df_players['Team_MP'] = total_player_min

        df_players['PTS'] = pd.to_numeric(df_players['PTS'], errors='coerce').fillna(0.0)

        for c in valid_cols:
            if c not in ["Player", "MIN", "PTS"]:
                df_players[c] = pd.to_numeric(df_players[c], errors='coerce').fillna(0.0)

        df_players['Team_Name'] = target_team
        df_players['GP'] = 1
        df_players['FGA'] = df_players['F2A'] + df_players['F3A']
        df_players['FGM'] = df_players['F2M'] + df_players['F3M']

        fga = df_players['FGA']
        fgm = df_players['FGM']
        f3m = df_players['F3M']
        ftm = df_players['FTM']
        fta = df_players['FTA']
        tov = df_players['TOV']
        orb = df_players['ORB']
        drb = df_players['DRB']
        mins = df_players['MIN']
        t_mp = df_players['Team_MP']

        df_players['eFG%'] = ((fgm + 0.5 * f3m) / fga.replace(0, float('nan'))).fillna(0.0)
        tov_den = fga + 0.44 * fta + tov
        df_players['TO%'] = (tov / tov_den.replace(0, float('nan'))).fillna(0.0)
        df_players['FTR'] = (ftm / fga.replace(0, float('nan'))).fillna(0.0)
        usg_den = mins * (df_players['Team_FGA'] + 0.44 * df_players['Team_FTA'] + df_players['Team_TOV'])
        df_players['USG%'] = ((tov_den * (t_mp / 5.0)) / usg_den.replace(0, float('nan'))).fillna(0.0)
        or_den = mins * (df_players['Team_ORB'] + df_players['Opp_DRB'])
        df_players['OR%'] = ((orb * (t_mp / 5.0)) / or_den.replace(0, float('nan'))).fillna(0.0)
        dr_den = mins * (df_players['Team_DRB'] + df_players['Opp_ORB'])
        df_players['DR%'] = ((drb * (t_mp / 5.0)) / dr_den.replace(0, float('nan'))).fillna(0.0)

        return df_players
    except Exception:
        return None


@st.cache_data(max_entries=40, ttl=1800, show_spinner=False)
def load_aggregated_classic_individual_data(target_team, league, season, phase=None, opponent_team=None, avg_mode="Scouting (Player GP)"):
    def get_sig_words(text):
        s = normalize_str(text)
        ignore = {'THE', 'CLUB', 'BASQUET', 'BASKET', 'BALONCESTO', 'DEPORTIVA', 'U.E.', 'C.B.'}
        return {w for w in s.split() if len(w) > 2 and w not in ignore}

    target_words = get_sig_words(target_team)
    mask_ls = (df_index['league'] == league) & (df_index['season'] == season)
    if phase and phase != "Overall Season":
        mask_ls = mask_ls & (df_index['phase'] == phase)

    df_ls = df_index[mask_ls].copy()
    if df_ls.empty: return None

    def is_matchup(row):
        t1_w, t2_w = get_sig_words(row['t1']), get_sig_words(row['t2'])
        has_target = len(target_words & t1_w) > 0 or len(target_words & t2_w) > 0
        if not has_target: return False
        if opponent_team:
            opp_words = get_sig_words(opponent_team)
            return (len(opp_words & t1_w) > 0 or len(opp_words & t2_w) > 0)
        return True

    matchup_games = df_ls[df_ls.apply(is_matchup, axis=1)]
    all_game_stats = []

    for _, row in matchup_games.iterrows():
        df_game = load_single_game_classic_individual(row['path'], target_team)
        if df_game is not None and not df_game.empty:
            all_game_stats.append(df_game)

    if not all_game_stats: return None
    combined = pd.concat(all_game_stats, ignore_index=True)

    cols_to_sum = [
        "PTS", "F2M", "F2A", "F3M", "F3A", "FTM", "FTA", "AS", "ORB", "DRB", "TOV",
        "Pts_off_TO", "2nd_Chance", "Fast_Break", "FGA", "FGM", "GP", "MIN",
        "Team_FGA", "Team_FTA", "Team_TOV", "Team_ORB", "Opp_DRB", "Team_DRB", "Opp_ORB", "Team_MP",
        "RIM FGA", "RIM FGM", "PAINT FGA", "PAINT FGM", "MR FGA", "MR FGM",
        "COR3 FGA", "COR3 FGM", "ATB3 FGA", "ATB3 FGM", "Plays",
    ]

    valid_cols = [c for c in cols_to_sum if c in combined.columns]
    h2h_totals = combined.groupby('Player', as_index=False)[valid_cols].sum()

    if avg_mode == "Season Value (Team GP)":
        if opponent_team or (phase and phase != "Overall Season"):
            divisor = float(len(all_game_stats))
        else:
            team_stats = get_per_game_volumes(target_team, league, season)
            divisor = float(team_stats.get('gp', 1))
    else:
        divisor = h2h_totals['GP'].replace(0, 1)

    skip_cols = {'Player', 'Team_Name', 'GP', 'Team_FGA', 'Team_FTA', 'Team_TOV', 'Team_ORB', 'Opp_DRB', 'Team_DRB', 'Opp_ORB', 'Team_MP'}
    for col in h2h_totals.columns:
        if col in skip_cols:
            continue
        h2h_totals[col] = h2h_totals[col] / divisor

    h2h_totals['eFG%'] = h2h_totals.apply(lambda x: (x.get('FGM', 0) + 0.5 * x.get('F3M', 0)) / x['FGA'] if x.get('FGA', 0) > 0 else 0, axis=1)
    h2h_totals['TO%'] = h2h_totals.apply(lambda x: x.get('TOV', 0) / (x.get('FGA', 0) + 0.44 * x.get('FTA', 0) + x.get('TOV', 0)) if (x.get('FGA', 0) + 0.44 * x.get('FTA', 0) + x.get('TOV', 0)) > 0 else 0, axis=1)
    h2h_totals['FTR'] = h2h_totals.apply(lambda x: x.get('FTM', 0) / x['FGA'] if x.get('FGA', 0) > 0 else 0, axis=1)
    h2h_totals['TS%'] = h2h_totals.apply(lambda x: x.get('PTS', 0) / (2 * (x.get('FGA', 0) + 0.44 * x.get('FTA', 0))) if (x.get('FGA', 0) + 0.44 * x.get('FTA', 0)) > 0 else 0, axis=1)
    h2h_totals['Pts/Play'] = h2h_totals.apply(lambda x: x.get('PTS', 0) / x.get('Plays', 1) if x.get('Plays', 0) > 0 else 0, axis=1)
    h2h_totals['AST/TO'] = h2h_totals.apply(lambda x: x.get('AS', 0) / x.get('TOV', 1) if x.get('TOV', 0) > 0 else 0, axis=1)
    h2h_totals['USG%'] = h2h_totals.apply(lambda x: ((x.get('FGA', 0) + 0.44 * x.get('FTA', 0) + x.get('TOV', 0)) * (x.get('Team_MP', 200) / 5)) / (x.get('MIN', 1) * (x.get('Team_FGA', 1) + 0.44 * x.get('Team_FTA', 0) + x.get('Team_TOV', 0))) if (x.get('MIN', 0) > 0 and (x.get('Team_FGA', 0) + 0.44 * x.get('Team_FTA', 0) + x.get('Team_TOV', 0)) > 0) else 0, axis=1)
    h2h_totals['OR%'] = h2h_totals.apply(lambda x: (x.get('ORB', 0) * (x.get('Team_MP', 200) / 5)) / (x.get('MIN', 1) * (x.get('Team_ORB', 1) + x.get('Opp_DRB', 0))) if (x.get('MIN', 0) > 0 and (x.get('Team_ORB', 0) + x.get('Opp_DRB', 0)) > 0) else 0, axis=1)
    h2h_totals['DR%'] = h2h_totals.apply(lambda x: (x.get('DRB', 0) * (x.get('Team_MP', 200) / 5)) / (x.get('MIN', 1) * (x.get('Team_DRB', 1) + x.get('Opp_ORB', 0))) if (x.get('MIN', 0) > 0 and (x.get('Team_DRB', 0) + x.get('Opp_ORB', 0)) > 0) else 0, axis=1)

    h2h_totals['Team_Name'] = target_team

    return h2h_totals
@st.cache_data(max_entries=10, ttl=3600, show_spinner=False)
def get_league_player_leaderboard_classic_v4(league, season, phase_ui, avg_mode):
    all_teams = get_teams_in_league(league, season)
    all_players_list = []
    
    for team in all_teams:
        df_team = load_aggregated_classic_individual_data(team, league, season, phase=phase_ui, avg_mode=avg_mode)
        if df_team is not None and not df_team.empty:
            df_team['Team_Name'] = team
            all_players_list.append(df_team)
            
    if not all_players_list: 
        return pd.DataFrame()
        
    final_df = pd.concat(all_players_list, ignore_index=True)
    
    keywords = ['TEAM', 'EQUIP', 'EQUIPO', 'TOTAL', '--- TOTAL ---']
    pattern = '|'.join(keywords)
    p_col = next((c for c in final_df.columns if c.upper() == 'PLAYER'), 'Player')
    mask_human = ~final_df[p_col].str.contains(pattern, case=False, na=False)
    
    return final_df[mask_human].copy()
def load_h2h_classic_individual_data(target_team, opponent_team, league, season):
    def get_sig_words(text):
        s = normalize_str(text)
        ignore = {'THE', 'CLUB', 'BASQUET', 'BASKET', 'BALONCESTO', 'DEPORTIVA', 'U.E.', 'C.B.'}
        return {w for w in s.split() if len(w) > 2 and w not in ignore}

    target_words = get_sig_words(target_team)
    opponent_words = get_sig_words(opponent_team)

    mask_ls = (df_index['league'] == league) & (df_index['season'] == season)
    df_ls = df_index[mask_ls].copy()
    if df_ls.empty: return None

    def is_matchup(row):
        t1_w, t2_w = get_sig_words(row['t1']), get_sig_words(row['t2'])
        m1 = len(target_words & t1_w) > 0 and len(opponent_words & t2_w) > 0
        m2 = len(target_words & t2_w) > 0 and len(opponent_words & t1_w) > 0
        return m1 or m2

    matchup_games = df_ls[df_ls.apply(is_matchup, axis=1)]

    all_game_stats = []
    for _, row in matchup_games.iterrows():
        df_game = load_single_game_classic_individual(row['path'], target_team)
        if df_game is not None and not df_game.empty:
            all_game_stats.append(df_game)

    if not all_game_stats: return None
    combined = pd.concat(all_game_stats, ignore_index=True)
    cols_to_sum = combined.select_dtypes(include=['number']).columns.tolist()
    for c in ['eFG%', 'TO%', 'FTR']:
        if c in cols_to_sum: cols_to_sum.remove(c)

    h2h_totals = combined.groupby('Player')[cols_to_sum].sum().reset_index()

    n_games = len(matchup_games)
    for col in h2h_totals.columns:
        if col not in ['Player', 'Team_Name', 'GP']:
            h2h_totals[col] = h2h_totals[col] / n_games

    h2h_totals['eFG%'] = h2h_totals.apply(lambda x: (x.get('FGM',0) + 0.5 * x.get('F3M',0)) / x['FGA'] if x.get('FGA', 0) > 0 else 0, axis=1)
    h2h_totals['TO%'] = h2h_totals.apply(lambda x: x.get('TOV',0) / (x.get('FGA',0) + 0.44 * x.get('FTA',0) + x.get('TOV',0)) if (x.get('FGA',0) + 0.44 * x.get('FTA',0) + x.get('TOV',0)) > 0 else 0, axis=1)
    h2h_totals['FTR'] = h2h_totals.apply(lambda x: x.get('FTM',0) / x['FGA'] if x.get('FGA', 0) > 0 else 0, axis=1)
    # NEW ADDS:
    h2h_totals['TS%'] = h2h_totals.apply(lambda x: x.get('PTS', 0) / (2 * (x.get('FGA', 0) + 0.44 * x.get('FTA', 0))) if (x.get('FGA', 0) + 0.44 * x.get('FTA', 0)) > 0 else 0, axis=1)
    h2h_totals['Pts/Play'] = h2h_totals.apply(lambda x: x.get('PTS', 0) / x.get('Plays', 1) if x.get('Plays', 0) > 0 else 0, axis=1)
    h2h_totals['AST/TO'] = h2h_totals.apply(lambda x: x.get('AS', 0) / x.get('TOV', 1) if x.get('TOV', 0) > 0 else 0, axis=1)
    h2h_totals['Team_Name'] = target_team

    return h2h_totals

def display_player_table(df, title, show_off_def=False, show_shooting=False, is_large_sample=False):
    if df is None or df.empty:
        st.warning(t("no_player_data_for", title=title))
        return

    # --- UNIVERSAL HEADER FORMATTER ---
    def format_header(col):
        parts = [p.capitalize() for p in col.split('_')]
        new_name = "_".join(parts)
        # Added .replace('Np', 'NP') to format Off_NP and Def_NP properly
        return new_name.replace('Pt', 'PT').replace('Ft', 'FT').replace('Tp', 'TP').replace('Tov', 'TOV').replace('Np', 'NP')

    df = df.rename(columns=format_header)

    # 1. SETUP COLUMN MAPPING
    col_map = {c.upper(): c for c in df.columns}
    def get_col(name): return col_map.get(name.upper())
    
    # Force p_col to be defined for the whole function
    p_col = get_col('PLAYER') or 'Player'

    # Define metrics using the NEW formatted names (with Off_NP and Def_NP added for sorting)
    rankable_metrics = ['Total_NP', 'Off_NP', 'Def_NP', 'Net_Shooting', 'Net_TOV', 'Net_ORB', 'Net_FT', 'PTS', 'USG%', 'eFG%', 'TS%', 'TO%', 'OR%', 'DR%', 'FTR', 'AST/TO', 'Plays', 'Pts/Play', 'Pts_off_TO', '2nd_Chance', 'Fast_Break']
    available_sorts = [s for s in rankable_metrics if get_col(s) is not None]

    # 2. SELECT SORTING
    sort_key = f"sort_box_{title.replace(' ', '_')}"
    sel_c1, sel_c2 = st.columns([1, 3])
    with sel_c1:
        chosen_sort = st.selectbox(t("rank_by"), available_sorts, format_func=col_label, key=sort_key)

    actual_sort_col = get_col(chosen_sort)
    is_ascending = True if chosen_sort == 'TO%' else False
    df_sorted = df.sort_values(actual_sort_col, ascending=is_ascending).copy()

    # 3. ROW MANAGEMENT
    is_team_mask = df_sorted[p_col].astype(str).str.contains('TEAM|EQUIP|TOTAL|--- TOTAL ---', case=False, na=False)
    df_humans = df_sorted[~is_team_mask].copy()
    df_team_row = df_sorted[is_team_mask].copy()
    df_humans.insert(0, 'Pos', range(1, len(df_humans) + 1))
    df_team_row.insert(0, 'Pos', 0)
    df_final = pd.concat([df_humans, df_team_row])

    # 4. BUILD COLUMN LIST
    cols_to_show = ['Pos']
    if get_col('Team_Logo'): cols_to_show.append(get_col('Team_Logo'))
    cols_to_show.append(p_col)
    if get_col('Team_Name'): cols_to_show.append(get_col('Team_Name'))
    if get_col('GP'): cols_to_show.append(get_col('GP'))
    if get_col('Total_NP'): cols_to_show.append(get_col('Total_NP'))

    # Added Off_NP and Def_NP to display right after Total_NP
    if get_col('Off_NP'): cols_to_show.append(get_col('Off_NP'))
    if get_col('Def_NP'): cols_to_show.append(get_col('Def_NP'))

    classic_cols = ['PTS', 'USG%', 'eFG%', 'TS%', 'TO%', 'OR%', 'DR%', 'FTR', 'AST/TO', 'Plays', 'Pts/Play', 'Pts_off_TO', '2nd_Chance', 'Fast_Break']
    for c in classic_cols:
        actual_c = get_col(c)
        if actual_c and actual_c not in cols_to_show:
            cols_to_show.append(actual_c)

    def add_factor_group(factor_name):
        net, off, dfn = get_col(f'Net_{factor_name}'), get_col(f'Off_{factor_name}'), get_col(f'Def_{factor_name}')
        if net and net not in cols_to_show: cols_to_show.append(net)
        if show_off_def:
            if off: cols_to_show.append(off)
            if dfn: cols_to_show.append(dfn)
        if factor_name == 'Shooting' and show_shooting:
            for shot in ['Off_2P', 'Off_3P', 'Def_2P', 'Def_3P']:
                c = get_col(shot)
                if c: cols_to_show.append(c)

    for f in ['Shooting', 'TOV', 'ORB', 'FT']:
        add_factor_group(f)

    cols_to_show = [c for i, c in enumerate(cols_to_show) if c in df_final.columns and c not in cols_to_show[:i]]
    text_cols = ['Pos', get_col('Team_Logo'), p_col, get_col('Team_Name'), get_col('Team'), get_col('GP')]
    numeric_cols = [c for c in cols_to_show if c not in text_cols]

    # 5. FORMATTING MAP
    format_map = {'Pos': "{:.0f}"}
    for col in numeric_cols:
        c_upper = col.upper().strip()
        
        # Percentages and standard ratios
        if '%' in col or c_upper in ['FTR', 'AST/TO', 'TS%']:
            if '%' in col:
                format_map[col] = "{:.1%}"       # Displays as 55.4%
            elif c_upper == 'AST/TO':
                format_map[col] = "{:.2f}"       # Displays as 2.15
            else:
                format_map[col] = "{:.3f}"       # FTR displays as 0.250
                
        # Handle Plays and Pts/Play (ignoring header capitalization)
        elif 'PLAY' in c_upper:
            if 'PTS' in c_upper:
                format_map[col] = "{:.2f}"       # Pts/Play displays as 1.12
            else:
                format_map[col] = "{:.1f}"       # Plays average displays as 8.4
                
        # Default Classic Columns
        elif c_upper in [c.upper() for c in classic_cols]:
            format_map[col] = "{:.2f}"
            
        # RESTORED: Default fallback for Net Points (e.g. +1.45 or -0.80)
        else:
            format_map[col] = "{:+.2f}"

    # Keep this override immediately after the loop to make GP a whole number
    if get_col('GP') in df_final.columns: 
        format_map[get_col('GP')] = "{:.0f}"
    # 6. INITIALIZE STYLER
    styler = df_final[cols_to_show].style.format(format_map)
    styler = styler.map(lambda x: 'color: transparent;' if x == 0 else '', subset=['Pos'])
    styler = styler.apply(lambda row: ['background-color: rgba(255,255,255,0.08);'] * len(row) if 'TEAM' in str(row[p_col]).upper() else [''] * len(row), axis=1)

    # 7. OUTLIER TEXT HIGHLIGHTING
    for col in numeric_cols:
        styler = styler.map(lambda x, c=col: highlight_scouting_outliers(x, c, actual_sort_col, is_large_sample), subset=[col])

    # 8. BACKGROUND GRADIENTS
    for col in numeric_cols:
        if col == actual_sort_col:
            c_min = df_final[col].min()
            c_max = df_final[col].max()
            
            if pd.isna(c_min) or pd.isna(c_max) or c_min >= c_max:
                c_min = -0.01
                c_max = 0.01

            if col.upper() in [c.upper() for c in classic_cols]:
                if col.upper() == 'TO%':
                    styler = styler.background_gradient(cmap=custom_redblue, subset=[col], vmin=c_min, vmax=c_max)
                elif col.upper() in ['PTS', 'USG%', 'PTS_OFF_TO', '2ND_CHANCE', 'FAST_BREAK', 'F2M', 'F2A', 'F3M', 'F3A']:
                    styler = styler.background_gradient(cmap=custom_wred, subset=[col], vmin=0, vmax=max(c_max, 1.0))
                else:
                    styler = styler.background_gradient(cmap=custom_bluered, subset=[col], vmin=c_min, vmax=c_max)
            else:
                v_max = max(df_final[col].abs().max(), 1.0)
                styler = styler.background_gradient(cmap=custom_bluered, subset=[col], vmin=-v_max, vmax=v_max)
                
    # 9. RENDER
    dynamic_height = (len(df_final) * 36) + 45
    col_config = {
     "Pos": st.column_config.NumberColumn(col_label("Pos"), width="small"),
     p_col: st.column_config.TextColumn(t("col_player"), width="medium"),
 }
    if get_col('Team_Logo'):
        col_config[get_col('Team_Logo')] = st.column_config.ImageColumn(" ", width="small")
    if get_col('Team_Name'):
        col_config[get_col('Team_Name')] = st.column_config.TextColumn(col_label("Team_Name"), width="small")
    for col in numeric_cols:
        col_config[col] = st.column_config.NumberColumn(col_label(col), width="small")

    table_key = f"tbl_{re.sub(r'[^A-Za-z0-9_]', '_', title)}"
    last_sel_key = f"last_sel_{table_key}"
    try:
        event = st.dataframe(
            styler,
            use_container_width=False,
            hide_index=True,
            height=dynamic_height,
            column_config=col_config,
            on_select="rerun",
            selection_mode="single-row",
            key=table_key,
        )
        sel_rows = event.selection.rows if (event and hasattr(event, "selection")) else []
        if not sel_rows:
            st.session_state[last_sel_key] = []
        elif sel_rows != st.session_state.get(last_sel_key, []):
            sel_idx = sel_rows[0]
            if 0 <= sel_idx < len(df_final):
                row_clicked = df_final.iloc[sel_idx]
                clicked_player = str(row_clicked[p_col]).strip()
                is_team_row = (row_clicked.get("Pos", 0) == 0) or any(
                    k in clicked_player.upper() for k in ["TEAM", "EQUIP", "TOTAL", "---"]
                )
                if not is_team_row:
                    t_col = get_col("Team_Name")
                    clicked_team = (
                        str(row_clicked[t_col]).strip()
                        if (t_col and t_col in row_clicked and pd.notna(row_clicked[t_col]))
                        else title
                    )
                    st.session_state[last_sel_key] = list(sel_rows)
                    st.session_state["pc_team"] = clicked_team
                    st.session_state["pc_player"] = clicked_player
                    st.session_state["pc_return_mode"] = st.session_state.get("mode_radio", "standings")
                    st.session_state["pending_mode"] = "player_card"
                    st.rerun()
    except TypeError:
        st.dataframe(styler, use_container_width=False, hide_index=True, height=dynamic_height, column_config=col_config)

@st.cache_data(max_entries=30, ttl=3600, show_spinner=False)    
def get_teams_in_league(league, season):
    teams = set()
    season_path = os.path.join(DATA_BASE_PATH, league, season)
    if not os.path.exists(season_path): return []
    for root, dirs, files in os.walk(season_path):
        if os.path.basename(root) == "aggregate":
            for f in files:
                if f.startswith('AGGREGATE_') and (f.endswith('.parquet') or f.endswith('.xlsx')):
                    teams.add(f.replace("AGGREGATE_", "").replace(".parquet", "").replace(".xlsx", ""))
    return sorted(list(teams))


def get_4f_percentages(stats, opp_stats=None):
    fga = stats['f2a'] + stats['f3a']
    fgm = stats['f2m'] + stats['f3m']
    efg = (fgm + 0.5 * stats['f3m']) / fga if fga > 0 else 0
    tov_pct = stats['tov'] / (fga + 0.44 * stats['fta'] + stats['tov']) if (fga + 0.44 * stats['fta'] + stats['tov']) > 0 else 0
    ft_rate = stats['ftm'] / fga if fga > 0 else 0
    orb_pct = 0
    if opp_stats:
        denom = stats['orb'] + opp_stats['drb']
        orb_pct = stats['orb'] / denom if denom > 0 else 0
    
    # Return raw numbers, not strings
    return {
        "eFG%": efg, 
        "TO%": tov_pct, 
        "ORB%": orb_pct, 
        "FTR": ft_rate  # Standardized key name
    }
def to_per_100(stats):
    """Pace-adjusts situational stats to Per 100 Possessions"""
    if not stats: return {}
    
    # Calculate estimated possessions
    fga = stats.get('f2a', 0) + stats.get('f3a', 0)
    poss = fga + 0.44 * stats.get('fta', 0) - stats.get('orb', 0) + stats.get('tov', 0)
    
    if poss <= 0: return stats # Safety fallback
    
    # Create a copy and apply the multiplier to the situational fields
    multiplier = 100 / poss
    adj = stats.copy()
    adj['pts_off_to'] = stats.get('pts_off_to', 0) * multiplier
    adj['pts_2nd_ch'] = stats.get('pts_2nd_ch', 0) * multiplier
    adj['pts_fb'] = stats.get('pts_fb', 0) * multiplier
    
    return adj

@st.cache_data(max_entries=80, show_spinner=False)
def get_raw_game_data_custom(file_path):
    try:
        df = read_table(file_path, header=None)
        if df is None or df.empty: return None
        total_rows = df[df[0] == "TOTAL"]
        if len(total_rows) < 2: return None
        t1_row, t2_row = total_rows.iloc[0], total_rows.iloc[1]
        def parse_row(row):
            return {"pts": clean_num(row[1]), "f2m": clean_num(row[2]), "f2a": clean_num(row[3]),
                    "f3m": clean_num(row[4]), "f3a": clean_num(row[5]), "ftm": clean_num(row[6]),
                    "fta": clean_num(row[7]), "drb": clean_num(row[9]), "orb": clean_num(row[10]), "tov": clean_num(row[14]),
                    "pts_off_to": clean_num(row[19]),
                    "pts_2nd_ch": clean_num(row[20]),
                    "pts_fb": clean_num(row[21]) }
        return {"t1_name": str(df.iloc[1, 0]), "t2_name": str(df.iloc[2, 0]),
                "t1_stats": parse_row(t1_row), "t2_stats": parse_row(t2_row)}
    except Exception:
        return None
    
def build_game_index():
    raw_data = []
    print("\n--- [START DYNAMIC INDEXING] ---")
    
    # 1. SCAN FILES
    for root, dirs, files in os.walk(DATA_BASE_PATH):
        if os.path.basename(root).lower() == "raw":
            rel_path = os.path.relpath(root, DATA_BASE_PATH)
            parts = rel_path.split(os.sep)
            if len(parts) >= 3:
                league, season, phase = parts[0], parts[1], parts[2]
                
                # Prefer .parquet if both .parquet and .xlsx exist
                picked_files = {}
                for filename in files:
                    if filename.startswith("~$"): continue
                    if filename.endswith(".parquet"):
                        picked_files[filename[:-8]] = filename
                    elif filename.endswith(".xlsx") and filename[:-5] not in picked_files:
                        picked_files[filename[:-5]] = filename

                for filename in picked_files.values():
                    match = re.search(r'(\d+)', filename)
                    if match:
                        game_id = int(match.group(1))
                        
                        phase_lower = phase.lower()
                        is_post = any(x in phase_lower for x in ["playoff", "post", "final", "f4", "semifinal", "cuartos"])
                        
                        if is_post and league in ["ACB", "Euroleague"]:
                            phase_unified = "Playoffs"
                            group_name = "Main"
                        else:
                            phase_unified = phase
                            group_part = filename.split(str(game_id))[-1].replace(".parquet", "").replace(".xlsx", "").strip("_")
                            group_part = group_part.replace("LIGAREGULAR", "")
                            group_name = group_part if group_part else "Main"
                        
                        file_path = os.path.join(root, filename).replace('\\', '/')
                        try:
                            df_names = read_table(file_path, header=None, nrows=3)
                            if df_names is None or len(df_names) < 3:
                                continue
                            t1_raw = str(df_names.iloc[1, 0]).strip()
                            t2_raw = str(df_names.iloc[2, 0]).strip()
                            
                            raw_data.append({
                                "league": league, "season": season, "phase_orig": phase_unified,
                                "group": group_name, "game_id": game_id, 
                                "t1": t1_raw, "t2": t2_raw, "path": file_path
                            })
                        except: continue

    if not raw_data:
        print("!!! NO FILES FOUND !!!")
        return

    df_all = pd.DataFrame(raw_data)
    df_all = df_all.drop_duplicates(subset=['league', 'season', 'game_id', 't1', 't2'])
    final_data = []

    # 2. PROCESS EACH SUBGROUP
    for (lg, sn, ph_orig, gp), df_group in df_all.groupby(['league', 'season', 'phase_orig', 'group']):
        
        is_postseason = any(x in ph_orig.lower() for x in ["playoff", "post", "final", "f4"])
        
        if is_postseason:
            df_group = df_group.copy().sort_values('game_id')
            df_group['matchup'] = df_group.apply(lambda x: "-".join(sorted([x['t1'], x['t2']])), axis=1)
            
            if lg == "ACB":
                matchup_earliest_id = {}
                for _, row in df_group.iterrows():
                    m_key = row['matchup']
                    if m_key not in matchup_earliest_id:
                        matchup_earliest_id[m_key] = row['game_id']
                sorted_matchups = sorted(matchup_earliest_id.keys(), key=lambda k: matchup_earliest_id[k])
                matchup_round_name = {}
                for idx, m_key in enumerate(sorted_matchups):
                    if idx < 4: matchup_round_name[m_key] = "Quarterfinals"
                    elif idx < 6: matchup_round_name[m_key] = "Semifinals"
                    else: matchup_round_name[m_key] = "Finals"
                seen_counts = {}
                for _, row in df_group.iterrows():
                    m_key = row['matchup']
                    seen_counts[m_key] = seen_counts.get(m_key, 0) + 1
                    stage_name = matchup_round_name.get(m_key, "Playoffs")
                    round_label = f"{stage_name} G{seen_counts[m_key]}"
                    det = extract_game_details(row, lg, sn, ph_orig, gp, round_label)
                    if det: final_data.append(det)
                    
            elif lg == "Euroleague":
                matchup_counts = df_group['matchup'].value_counts()
                matchup_earliest_id, matchup_latest_id = {}, {}
                for _, row in df_group.iterrows():
                    m_key = row['matchup']
                    if m_key not in matchup_earliest_id:
                        matchup_earliest_id[m_key] = row['game_id']
                    matchup_latest_id[m_key] = max(matchup_latest_id.get(m_key, 0), row['game_id'])

                playoff_ids = []
                for m_key, count in matchup_counts.items():
                    if count >= 2:
                        playoff_ids.append(matchup_earliest_id[m_key])
                        playoff_ids.append(matchup_latest_id[m_key])
                playoff_start = min(playoff_ids) if playoff_ids else 999999

                matchup_round_name = {}
                for m_key, count in matchup_counts.items():
                    if count >= 2: matchup_round_name[m_key] = "Playoffs"
                    elif matchup_earliest_id[m_key] < playoff_start: matchup_round_name[m_key] = "Play-In"
                    else: matchup_round_name[m_key] = "Final Four"

                f4_rows = sorted([(row['game_id'], idx) for idx, row in df_group.iterrows() if matchup_round_name.get(row['matchup']) == "Final Four"], key=lambda x: x[0])
                f4_labels = {idx: ("Final Four Semifinal" if rank < 2 else "Final Four Final") for rank, (gid, idx) in enumerate(f4_rows)}

                seen_counts = {}
                for idx, row in df_group.iterrows():
                    m_key = row['matchup']
                    stage_name = matchup_round_name.get(m_key, "Playoffs")
                    if stage_name == "Playoffs":
                        seen_counts[m_key] = seen_counts.get(m_key, 0) + 1
                        round_label = f"Playoffs G{seen_counts[m_key]}"
                    elif stage_name == "Play-In":
                        round_label = "Play-In"
                    else:
                        round_label = f4_labels.get(idx, "Final Four")
                    det = extract_game_details(row, lg, sn, ph_orig, gp, round_label)
                    if det: final_data.append(det)
            else:
                seen_counts = {}
                for _, row in df_group.iterrows():
                    m_key = row['matchup']
                    seen_counts[m_key] = seen_counts.get(m_key, 0) + 1
                    round_label = f"Playoffs G{seen_counts[m_key]}"
                    det = extract_game_details(row, lg, sn, ph_orig, gp, round_label)
                    if det: final_data.append(det)
        else:
            # Chronological per-team round assignment
            df_group = df_group.sort_values('game_id').copy()
            team_game_counts = {}
            for _, row in df_group.iterrows():
                t1, t2 = row['t1'], row['t2']
                current_rnd = max(team_game_counts.get(t1, 0), team_game_counts.get(t2, 0)) + 1
                team_game_counts[t1] = current_rnd
                team_game_counts[t2] = current_rnd
                round_label = f"Round {current_rnd:02d}"
                det = extract_game_details(row, lg, sn, ph_orig, gp, round_label)
                if det: final_data.append(det)

    with open("game_index.json", "w") as f:
        json.dump(final_data, f, indent=4)
    print(f"--- [INDEXING COMPLETE] ---\n")

def extract_game_details(row, lg, sn, ph_orig, gp, round_label):
    """Helper to read the actual scores from the file for the final index."""
    try:
        clean_path = str(row['path']).replace('\\', '/')
        df = read_table(clean_path, header=None)
        if df is None or df.empty: return None
        mask = df[0].astype(str).str.upper().str.strip().str.startswith("TOTAL")
        total_rows = df[mask]
        
        t1_pts = int(clean_num(total_rows.iloc[0, 1]))
        t2_pts = int(clean_num(total_rows.iloc[1, 1]))
        
        clean_ph = ph_orig.replace("_", " ")
        display_phase = f"{clean_ph} - {gp}" if gp != "Main" else clean_ph

        return {
            "league": lg, "season": sn, "phase": display_phase,
            "round": round_label, "t1": row['t1'], "t2": row['t2'],
            "pts1": t1_pts, "pts2": t2_pts, "path": clean_path
        }
    except:
        return None
    
@st.cache_data(max_entries=20, show_spinner=False)
def get_league_benchmarks(league, season):
    target_path = os.path.join(DATA_BASE_PATH, league, season)
    all_aggregate_files = []
    
    for root, dirs, filenames in os.walk(target_path):
        if os.path.basename(root) == "aggregate":
            picked = {}
            for f in filenames:
                if f.startswith('AGGREGATE_') and (f.endswith('.parquet') or f.endswith('.xlsx')):
                    base = os.path.splitext(f)[0]
                    if f.endswith('.parquet') or base not in picked:
                        picked[base] = os.path.join(root, f)
            all_aggregate_files.extend(picked.values())

    total_stats = {"pts": 0, "poss": 0, "f2m": 0, "f2a": 0, "f3m": 0, "f3a": 0, "ftm": 0, "fta": 0, "orb": 0, "drb": 0, "tov": 0, "gp": 0,"pts_off_to": 0, "pts_2nd_ch": 0, "pts_fb": 0}
    for f in all_aggregate_files:
        try:
            df = read_table(f, header=None)
            if df is None or df.empty: continue
            row_t = df[df[0] == "TOTAL"].iloc[0]
            total_stats["gp"] += clean_num(row_t[1]); total_stats["pts"] += clean_num(row_t[2])
            total_stats["f2m"] += clean_num(row_t[3]); total_stats["f2a"] += clean_num(row_t[4])
            total_stats["f3m"] += clean_num(row_t[5]); total_stats["f3a"] += clean_num(row_t[6])
            total_stats["ftm"] += clean_num(row_t[7]); total_stats["fta"] += clean_num(row_t[8])
            total_stats["drb"] += clean_num(row_t[10]); total_stats["orb"] += clean_num(row_t[11])
            total_stats["tov"] += clean_num(row_t[15]); total_stats["poss"] += clean_num(df.iloc[1][2])
            total_stats["pts_off_to"] += clean_num(row_t[20])
            total_stats["pts_2nd_ch"] += clean_num(row_t[21])
            total_stats["pts_fb"] += clean_num(row_t[22]) 
        except: continue
    lg_effic = total_stats["pts"] / total_stats["poss"] if total_stats["poss"] > 0 else 1.13
    lg_orb_pct = total_stats["orb"] / (total_stats["orb"] + total_stats["drb"]) if (total_stats["orb"] + total_stats["drb"]) > 0 else 0.30
    lg_games = total_stats["gp"] if total_stats["gp"] > 0 else 1
    lg_data = {k: v / lg_games for k, v in total_stats.items() if k not in["gp", "poss"]}
    return lg_effic, lg_orb_pct, lg_data


def calc_raw_factors(data, opp_drb, lg_effic, lg_orb_pct):
    fg_pts = data['pts'] - data['ftm']
    fgm = data['f2m'] + data['f3m']
    fga = data['f2a'] + data['f3a']
    fgx = fga - fgm
    shooting = fg_pts - (fgm * lg_effic) - ((1 - lg_orb_pct) * fgx * lg_effic)
    turnovers = -lg_effic * data['tov']
    rebounding = ((1 - lg_orb_pct) * data['orb'] - (lg_orb_pct * opp_drb)) * lg_effic
    free_throws = data['ftm'] - (0.4 * data['fta'] * lg_effic) + (0.06 * (data['fta'] - data['ftm']) * lg_effic)
    return {"Shooting": shooting, "Turnovers": turnovers, "Rebounding": rebounding, "Free Throws": free_throws}
@st.cache_data(max_entries=10, ttl=1800, show_spinner=False)
def get_all_teams_card_summary(league, season):
    teams = get_teams_in_league(league, season)
    if not teams:
        return pd.DataFrame()

    lg_effic, lg_orb_pct, lg_data = get_league_benchmarks(league, season)
    lg_raw = calc_raw_factors(lg_data, lg_data['drb'], lg_effic, lg_orb_pct)

    def _calc_2p3p(d):
        f2m, f2a = clean_num(d.get('f2m', 0)), clean_num(d.get('f2a', 0))
        f3m, f3a = clean_num(d.get('f3m', 0)), clean_num(d.get('f3a', 0))
        n2 = (f2m * 2) - (f2m * lg_effic) - ((1 - lg_orb_pct) * (f2a - f2m) * lg_effic)
        n3 = (f3m * 3) - (f3m * lg_effic) - ((1 - lg_orb_pct) * (f3a - f3m) * lg_effic)
        return n2, n3

    lg_2p, lg_3p = _calc_2p3p(lg_data)

    mask_ls = (df_index['league'] == league) & (df_index['season'] == season)
    df_ls = df_index[mask_ls]
    wins_map = {tm: 0 for tm in teams}
    losses_map = {tm: 0 for tm in teams}
    norm_map = {normalize_str(tm): tm for tm in teams}

    def _resolve_team(raw_name):
        if raw_name in wins_map:
            return raw_name
        nr = normalize_str(raw_name)
        if nr in norm_map:
            return norm_map[nr]
        rw = get_sig_words(raw_name)
        best_tm, best_score = None, 0
        for tm in teams:
            overlap = len(rw & get_sig_words(tm))
            if overlap > best_score:
                best_score = overlap
                best_tm = tm
        return best_tm if best_score > 0 else None

    for _, r in df_ls.iterrows():
        p1_n, p2_n = r['pts1'], r['pts2']
        m1 = _resolve_team(r['t1'])
        m2 = _resolve_team(r['t2'])
        if p1_n > p2_n:
            if m1: wins_map[m1] += 1
            if m2: losses_map[m2] += 1
        elif p2_n > p1_n:
            if m2: wins_map[m2] += 1
            if m1: losses_map[m1] += 1
    rows = []
    for tm in teams:
        t_off = get_per_game_volumes(tm, league, season, "TOTAL")
        t_def = get_per_game_volumes(tm, league, season, "Rival")
        if t_off['pts'] == 0:
            continue

        t_off_raw = calc_raw_factors(t_off, t_def['drb'], lg_effic, lg_orb_pct)
        t_def_raw = calc_raw_factors(t_def, t_off['drb'], lg_effic, lg_orb_pct)
        off_i = {k: t_off_raw[k] - lg_raw[k] for k in lg_raw}
        def_i = {k: lg_raw[k] - t_def_raw[k] for k in lg_raw}
        net_i = {k: off_i[k] + def_i[k] for k in lg_raw}

        o2, o3 = _calc_2p3p(t_off)
        d2, d3 = _calc_2p3p(t_def)
        net_2p = (o2 - lg_2p) + (lg_2p - d2)
        net_3p = (o3 - lg_3p) + (lg_3p - d3)

        p_off = get_4f_percentages(t_off, t_def)
        p_def = get_4f_percentages(t_def, t_off)
        drb_pct = t_off['drb'] / (t_off['drb'] + t_def['orb']) if (t_off['drb'] + t_def['orb']) > 0 else 0.0

        poss = (t_off['f2a'] + t_off['f3a']) + 0.44 * t_off['fta'] - t_off['orb'] + t_off['tov']
        opp_poss = (t_def['f2a'] + t_def['f3a']) + 0.44 * t_def['fta'] - t_def['orb'] + t_def['tov']
        pace = 0.5 * (poss + opp_poss)
        plays = (t_off['f2a'] + t_off['f3a']) + 0.44 * t_off['fta'] + t_off['tov']
        plays_poss = (plays / poss) if poss > 0 else 1.0
        off_rtg = (100.0 * t_off['pts'] / poss) if poss > 0 else 0.0
        def_rtg = (100.0 * t_def['pts'] / opp_poss) if opp_poss > 0 else 0.0
        t_adj = to_per_100(t_off)

        rows.append({
            "Team": tm,
            "GP": t_off["gp"],
            "W": wins_map.get(tm, 0),
            "L": losses_map.get(tm, 0),
            "Pts_For": t_off["pts"],
            "Pts_Against": t_def["pts"],
            "f2m": t_off["f2m"], "f2a": t_off["f2a"],
            "f3m": t_off["f3m"], "f3a": t_off["f3a"],
            "ftm": t_off["ftm"], "fta": t_off["fta"],
            "Total_NP": sum(net_i.values()),
            "Off_NP": sum(off_i.values()),
            "Def_NP": sum(def_i.values()),
            "Net_Shooting": net_i["Shooting"],
            "Net_TOV": net_i["Turnovers"],
            "Net_ORB": net_i["Rebounding"],
            "Net_FT": net_i["Free Throws"],
            "Net_2P": net_2p,
            "Net_3P": net_3p,
            "eFG%": p_off["eFG%"],
            "TO%": p_off["TO%"],
            "ORB%": p_off["ORB%"],
            "FTR": p_off["FTR"],
            "Opp eFG%": p_def["eFG%"],
            "Opp TO%": p_def["TO%"],
            "Opp ORB%": p_def["ORB%"],
            "DRB%": drb_pct,
            "Poss": poss,
            "Opp_Poss": opp_poss,
            "Pace": pace,
            "Plays": plays,
            "Plays_Poss": plays_poss,
            "Off_Rtg": off_rtg,
            "Def_Rtg": def_rtg,
            "Net_Rtg": off_rtg - def_rtg,
            "FB_100": t_adj.get("pts_fb", 0),
            "2nd_100": t_adj.get("pts_2nd_ch", 0),
            "TO_Pts_100": t_adj.get("pts_off_to", 0),
        })

    return pd.DataFrame(rows)
@st.cache_data(max_entries=10, ttl=1800, show_spinner=False)
def get_all_teams_def_zones(league, season):
    teams = get_teams_in_league(league, season)
    if not teams:
        return {}

    norm_map = {normalize_str(tm): tm for tm in teams}

    def _resolve_tm(raw_name):
        if raw_name in teams:
            return raw_name
        nr = normalize_str(raw_name)
        if nr in norm_map:
            return norm_map[nr]
        rw = get_sig_words(raw_name)
        best_tm, best_score = None, 0
        for tm in teams:
            ov = len(rw & get_sig_words(tm))
            if ov > best_score:
                best_score = ov
                best_tm = tm
        return best_tm if best_score > 0 else None

    zone_cols = [
        ("Rim", "RIM FGM", "RIM FGA"),
        ("Paint", "PAINT FGM", "PAINT FGA"),
        ("Mid-Range", "MR FGM", "MR FGA"),
        ("Corner 3", "COR3 FGM", "COR3 FGA"),
        ("Above Break 3", "ATB3 FGM", "ATB3 FGA"),
    ]
    def_zones = {tm: {z: [0, 0] for z, _, _ in zone_cols} for tm in teams}

    mask_ls = (df_index['league'] == league) & (df_index['season'] == season)
    for _, row in df_index[mask_ls].iterrows():
        t1_res = _resolve_tm(row['t1'])
        t2_res = _resolve_tm(row['t2'])

        if t1_res:
            df_g2 = load_single_game_classic_individual(row['path'], row['t2'])
            if df_g2 is not None and not df_g2.empty:
                for z, m_c, a_c in zone_cols:
                    if m_c in df_g2.columns and a_c in df_g2.columns:
                        def_zones[t1_res][z][0] += int(round(pd.to_numeric(df_g2[m_c], errors='coerce').fillna(0).sum()))
                        def_zones[t1_res][z][1] += int(round(pd.to_numeric(df_g2[a_c], errors='coerce').fillna(0).sum()))

        if t2_res:
            df_g1 = load_single_game_classic_individual(row['path'], row['t1'])
            if df_g1 is not None and not df_g1.empty:
                for z, m_c, a_c in zone_cols:
                    if m_c in df_g1.columns and a_c in df_g1.columns:
                        def_zones[t2_res][z][0] += int(round(pd.to_numeric(df_g1[m_c], errors='coerce').fillna(0).sum()))
                        def_zones[t2_res][z][1] += int(round(pd.to_numeric(df_g1[a_c], errors='coerce').fillna(0).sum()))

    return {tm: {z: (vals[0], vals[1]) for z, vals in zdict.items()} for tm, zdict in def_zones.items()}

@st.cache_data(max_entries=30, ttl=1800, show_spinner=False)
def get_filtered_team_card_data(team_name, league, season, result_filter="All", venue_filter="All"):
    t_off, t_def = get_dynamic_team_volumes_filtered(
        team_name, league, season, None, result_filter=result_filter, venue_filter=venue_filter
    )
    gp = int(t_off.get("gp", 0))
    if gp == 0:
        return None

    lg_effic, lg_orb_pct, lg_data = get_league_benchmarks(league, season)
    lg_raw = calc_raw_factors(lg_data, lg_data["drb"], lg_effic, lg_orb_pct)

    def _calc_2p3p(d):
        f2m, f2a = clean_num(d.get("f2m", 0)), clean_num(d.get("f2a", 0))
        f3m, f3a = clean_num(d.get("f3m", 0)), clean_num(d.get("f3a", 0))
        n2 = (f2m * 2) - (f2m * lg_effic) - ((1 - lg_orb_pct) * (f2a - f2m) * lg_effic)
        n3 = (f3m * 3) - (f3m * lg_effic) - ((1 - lg_orb_pct) * (f3a - f3m) * lg_effic)
        return n2, n3

    lg_2p, lg_3p = _calc_2p3p(lg_data)

    t_off_raw = calc_raw_factors(t_off, t_def["drb"], lg_effic, lg_orb_pct)
    t_def_raw = calc_raw_factors(t_def, t_off["drb"], lg_effic, lg_orb_pct)
    off_i = {k: t_off_raw[k] - lg_raw[k] for k in lg_raw}
    def_i = {k: lg_raw[k] - t_def_raw[k] for k in lg_raw}
    net_i = {k: off_i[k] + def_i[k] for k in lg_raw}

    o2, o3 = _calc_2p3p(t_off)
    d2, d3 = _calc_2p3p(t_def)
    net_2p = (o2 - lg_2p) + (lg_2p - d2)
    net_3p = (o3 - lg_3p) + (lg_3p - d3)

    p_off = get_4f_percentages(t_off, t_def)
    p_def = get_4f_percentages(t_def, t_off)
    drb_pct = t_off["drb"] / (t_off["drb"] + t_def["orb"]) if (t_off["drb"] + t_def["orb"]) > 0 else 0.0

    poss = (t_off["f2a"] + t_off["f3a"]) + 0.44 * t_off["fta"] - t_off["orb"] + t_off["tov"]
    opp_poss = (t_def["f2a"] + t_def["f3a"]) + 0.44 * t_def["fta"] - t_def["orb"] + t_def["tov"]
    pace = 0.5 * (poss + opp_poss)
    plays = (t_off["f2a"] + t_off["f3a"]) + 0.44 * t_off["fta"] + t_off["tov"]
    plays_poss = (plays / poss) if poss > 0 else 1.0
    off_rtg = (100.0 * t_off["pts"] / poss) if poss > 0 else 0.0
    def_rtg = (100.0 * t_def["pts"] / opp_poss) if opp_poss > 0 else 0.0
    t_adj = to_per_100(t_off)

    # Comptar W-L exactes i zones defensives sobre els partits filtrats
    mask_ls = (df_index["league"] == league) & (df_index["season"] == season) & (
        (df_index["t1"] == team_name) | (df_index["t2"] == team_name)
    )
    zone_cols = [
        ("Rim", "RIM FGM", "RIM FGA"),
        ("Paint", "PAINT FGM", "PAINT FGA"),
        ("Mid-Range", "MR FGM", "MR FGA"),
        ("Corner 3", "COR3 FGM", "COR3 FGA"),
        ("Above Break 3", "ATB3 FGM", "ATB3 FGA"),
    ]
    def_zones = {z: [0, 0] for z, _, _ in zone_cols}
    wins, losses = 0, 0

    for _, r in df_index[mask_ls].iterrows():
        is_t1 = r["t1"] == team_name
        if venue_filter == "Home" and not is_t1:
            continue
        if venue_filter == "Away" and is_t1:
            continue
        pts_s = r["pts1"] if is_t1 else r["pts2"]
        pts_o = r["pts2"] if is_t1 else r["pts1"]
        if result_filter == "Win" and not (pts_s > pts_o):
            continue
        if result_filter == "Loss" and not (pts_s < pts_o):
            continue

        if pts_s > pts_o:
            wins += 1
        elif pts_s < pts_o:
            losses += 1

        opp_name = r["t2"] if is_t1 else r["t1"]
        df_opp_g = load_single_game_classic_individual(r["path"], opp_name)
        if df_opp_g is not None and not df_opp_g.empty:
            for z, m_c, a_c in zone_cols:
                if m_c in df_opp_g.columns and a_c in df_opp_g.columns:
                    def_zones[z][0] += int(round(pd.to_numeric(df_opp_g[m_c], errors="coerce").fillna(0).sum()))
                    def_zones[z][1] += int(round(pd.to_numeric(df_opp_g[a_c], errors="coerce").fillna(0).sum()))

    df_c_filt = load_filtered_player_aggregate_classic(
        team_name, league, season, None, avg_mode="Scouting (Player GP)",
        result_filter=result_filter, venue_filter=venue_filter,
    )
    df_n_filt = load_filtered_player_aggregate_net(
        team_name, league, season, None, avg_mode="Scouting (Player GP)",
        result_filter=result_filter, venue_filter=venue_filter,
    )

    off_zones = {z: [0, 0] for z, _, _ in zone_cols}
    if df_c_filt is not None and not df_c_filt.empty:
        gp_ser = pd.to_numeric(df_c_filt.get("GP", 1), errors="coerce").fillna(1)
        for z, m_c, a_c in zone_cols:
            if m_c in df_c_filt.columns and a_c in df_c_filt.columns:
                off_zones[z][0] = int(round((pd.to_numeric(df_c_filt[m_c], errors="coerce").fillna(0) * gp_ser).sum()))
                off_zones[z][1] = int(round((pd.to_numeric(df_c_filt[a_c], errors="coerce").fillna(0) * gp_ser).sum()))

    row_dict = {
        "Team": team_name, "GP": gp, "W": wins, "L": losses,
        "Pts_For": t_off["pts"], "Pts_Against": t_def["pts"],
        "f2m": t_off["f2m"], "f2a": t_off["f2a"],
        "f3m": t_off["f3m"], "f3a": t_off["f3a"],
        "ftm": t_off["ftm"], "fta": t_off["fta"],
        "Total_NP": sum(net_i.values()), "Off_NP": sum(off_i.values()), "Def_NP": sum(def_i.values()),
        "Net_Shooting": net_i["Shooting"], "Net_TOV": net_i["Turnovers"],
        "Net_ORB": net_i["Rebounding"], "Net_FT": net_i["Free Throws"],
        "Net_2P": net_2p, "Net_3P": net_3p,
        "eFG%": p_off["eFG%"], "TO%": p_off["TO%"], "ORB%": p_off["ORB%"], "FTR": p_off["FTR"],
        "Opp eFG%": p_def["eFG%"], "Opp TO%": p_def["TO%"], "Opp ORB%": p_def["ORB%"], "DRB%": drb_pct,
        "Poss": poss, "Opp_Poss": opp_poss, "Pace": pace, "Plays": plays, "Plays_Poss": plays_poss,
        "Off_Rtg": off_rtg, "Def_Rtg": def_rtg, "Net_Rtg": off_rtg - def_rtg,
        "FB_100": t_adj.get("pts_fb", 0), "2nd_100": t_adj.get("pts_2nd_ch", 0), "TO_Pts_100": t_adj.get("pts_off_to", 0),
    }

    return {
        "row_t": pd.Series(row_dict),
        "off_zones": {z: (v[0], v[1]) for z, v in off_zones.items()},
        "def_zones": {z: (v[0], v[1]) for z, v in def_zones.items()},
        "players_c": df_c_filt,
        "players_n": df_n_filt,
    }

@st.cache_data(max_entries=30, ttl=1800, show_spinner=False)
def get_filtered_player_card_data(player_name, team_name, league, season, result_filter="All", venue_filter="All"):
    df_c_flt = load_filtered_player_aggregate_classic(
        team_name, league, season, None, avg_mode="Scouting (Player GP)",
        result_filter=result_filter, venue_filter=venue_filter,
    )
    if df_c_flt is None or df_c_flt.empty:
        return None

    p_col_c = next((c for c in df_c_flt.columns if c.upper() == "PLAYER"), "Player")
    m_c = df_c_flt[df_c_flt[p_col_c] == player_name]
    if m_c.empty:
        m_c = df_c_flt[df_c_flt[p_col_c].apply(lambda x: robust_player_match(x, player_name))]
    if m_c.empty:
        return None
    row_c = m_c.iloc[0]

    row_np = None
    df_n_flt = load_filtered_player_aggregate_net(
        team_name, league, season, None, avg_mode="Scouting (Player GP)",
        result_filter=result_filter, venue_filter=venue_filter,
    )
    if df_n_flt is not None and not df_n_flt.empty:
        p_col_n = next((c for c in df_n_flt.columns if c.upper() == "PLAYER"), "Player")
        m_n = df_n_flt[df_n_flt[p_col_n].apply(lambda x: robust_player_match(x, player_name))]
        if not m_n.empty:
            row_np = m_n.iloc[0]

    return {"row_c": row_c, "row_np": row_np}
@st.cache_data(max_entries=20, ttl=1800, show_spinner=False)
def get_team_prev5_stats(team_name, league, season):
    mask = (
        (df_index['league'] == league)
        & (df_index['season'] == season)
        & ((df_index['t1'] == team_name) | (df_index['t2'] == team_name))
    )
    games = df_index[mask].copy()
    if len(games) < 7:
        return None

    def _gid(p):
        m = re.search(r'(\d+)', os.path.basename(str(p)))
        return int(m.group(1)) if m else 0

    games['_gid'] = games['path'].apply(_gid)
    games = games.sort_values('_gid')
    prev_games = games.iloc[:-5]
    n_prev = len(prev_games)
    if n_prev == 0:
        return None

    keys = ['pts', 'f2m', 'f2a', 'f3m', 'f3a', 'ftm', 'fta', 'drb', 'orb', 'tov', 'pts_off_to', 'pts_2nd_ch', 'pts_fb']
    acc_self = {k: 0.0 for k in keys}
    acc_opp = {k: 0.0 for k in keys}
    n_team = normalize_str(team_name)
    loaded = 0

    for _, row in prev_games.iterrows():
        gd = get_raw_game_data_custom(row['path'])
        if not gd:
            continue
        is_t1 = normalize_str(row['t1']) == n_team
        raw_s = gd['t1_stats'] if is_t1 else gd['t2_stats']
        raw_o = gd['t2_stats'] if is_t1 else gd['t1_stats']
        loaded += 1
        for k in keys:
            acc_self[k] += float(raw_s.get(k, 0))
            acc_opp[k] += float(raw_o.get(k, 0))

    if loaded == 0:
        return None

    t_off = {k: v / loaded for k, v in acc_self.items()}
    t_def = {k: v / loaded for k, v in acc_opp.items()}

    lg_effic, lg_orb_pct, lg_data = get_league_benchmarks(league, season)
    lg_raw = calc_raw_factors(lg_data, lg_data['drb'], lg_effic, lg_orb_pct)
    t_off_raw = calc_raw_factors(t_off, t_def['drb'], lg_effic, lg_orb_pct)
    t_def_raw = calc_raw_factors(t_def, t_off['drb'], lg_effic, lg_orb_pct)
    off_i = {k: t_off_raw[k] - lg_raw[k] for k in lg_raw}
    def_i = {k: lg_raw[k] - t_def_raw[k] for k in lg_raw}
    net_i = {k: off_i[k] + def_i[k] for k in lg_raw}

    p_off = get_4f_percentages(t_off, t_def)
    p_def = get_4f_percentages(t_def, t_off)
    drb_pct = t_off['drb'] / (t_off['drb'] + t_def['orb']) if (t_off['drb'] + t_def['orb']) > 0 else 0.0

    poss = (t_off['f2a'] + t_off['f3a']) + 0.44 * t_off['fta'] - t_off['orb'] + t_off['tov']
    opp_poss = (t_def['f2a'] + t_def['f3a']) + 0.44 * t_def['fta'] - t_def['orb'] + t_def['tov']
    pace = 0.5 * (poss + opp_poss)
    plays = (t_off['f2a'] + t_off['f3a']) + 0.44 * t_off['fta'] + t_off['tov']
    off_rtg = (100.0 * t_off['pts'] / poss) if poss > 0 else 0.0
    def_rtg = (100.0 * t_def['pts'] / opp_poss) if opp_poss > 0 else 0.0
    t_adj = to_per_100(t_off)

    return {
        "2P%": t_off["f2m"] / t_off["f2a"] if t_off["f2a"] > 0 else float("nan"),
        "f2a": t_off["f2a"],
        "3P%": t_off["f3m"] / t_off["f3a"] if t_off["f3a"] > 0 else float("nan"),
        "f3a": t_off["f3a"],
        "FT%": t_off["ftm"] / t_off["fta"] if t_off["fta"] > 0 else float("nan"),
        "fta": t_off["fta"],
        "Total_NP": sum(net_i.values()),
        "Off_NP": sum(off_i.values()),
        "Def_NP": sum(def_i.values()),
        "Net_Shooting": net_i["Shooting"],
        "Net_TOV": net_i["Turnovers"],
        "Net_ORB": net_i["Rebounding"],
        "Net_FT": net_i["Free Throws"],
        "eFG%": p_off["eFG%"],
        "TO%": p_off["TO%"],
        "ORB%": p_off["ORB%"],
        "FTR": p_off["FTR"],
        "Opp eFG%": p_def["eFG%"],
        "Opp TO%": p_def["TO%"],
        "Opp ORB%": p_def["ORB%"],
        "DRB%": drb_pct,
        "Pace": pace,
        "Plays": plays,
        "Off_Rtg": off_rtg,
        "Def_Rtg": def_rtg,
        "Net_Rtg": off_rtg - def_rtg,
        "FB_100": t_adj.get("pts_fb", 0),
        "2nd_100": t_adj.get("pts_2nd_ch", 0),
        "TO_Pts_100": t_adj.get("pts_off_to", 0),
    }


@st.cache_data(max_entries=30, ttl=1800, show_spinner=False)
def get_player_prev5_stats(player_name, team_name, league, season):
    mask = (
        (df_index['league'] == league)
        & (df_index['season'] == season)
        & ((df_index['t1'] == team_name) | (df_index['t2'] == team_name))
    )
    games = df_index[mask].copy()
    if len(games) < 7:
        return None

    def _gid(p):
        m = re.search(r'(\d+)', os.path.basename(str(p)))
        return int(m.group(1)) if m else 0

    games['_gid'] = games['path'].apply(_gid)
    games = games.sort_values('_gid')

    c_rows = []
    np_rows = []
    for _, row in games.iterrows():
        df_c = load_single_game_classic_individual(row['path'], team_name)
        if df_c is not None and not df_c.empty:
            p_col = next((c for c in df_c.columns if c.upper() == 'PLAYER'), 'Player')
            m_c = df_c[df_c[p_col].apply(lambda x: robust_player_match(x, player_name))]
            if not m_c.empty:
                c_rows.append(m_c.iloc[0].to_dict())

                df_n = load_single_game_individual(row['path'], team_name)
                if df_n is not None and not df_n.empty:
                    p_col_n = next((c for c in df_n.columns if c.upper() == 'PLAYER'), 'Player')
                    m_n = df_n[df_n[p_col_n].apply(lambda x: robust_player_match(x, player_name))]
                    if not m_n.empty:
                        np_rows.append(m_n.iloc[0].to_dict())

    if len(c_rows) < 7:
        return None

    prev_c = pd.DataFrame(c_rows[:-5])
    n_prev = len(prev_c)

    def _sum(col):
        return pd.to_numeric(prev_c.get(col, 0), errors='coerce').fillna(0).sum()

    pts_s, f2m_s, f2a_s, f3m_s, f3a_s = _sum("PTS"), _sum("F2M"), _sum("F2A"), _sum("F3M"), _sum("F3A")
    ftm_s, fta_s, as_s, orb_s, drb_s, tov_s = _sum("FTM"), _sum("FTA"), _sum("AS"), _sum("ORB"), _sum("DRB"), _sum("TOV")
    fga_s, fgm_s, min_s, plays_s = _sum("FGA"), _sum("FGM"), _sum("MIN"), _sum("Plays")
    fb_s, ch2_s, pot_s = _sum("Fast_Break"), _sum("2nd_Chance"), _sum("Pts_off_TO")

    t_fga_s, t_fta_s, t_tov_s = _sum("Team_FGA"), _sum("Team_FTA"), _sum("Team_TOV")
    t_orb_s, o_drb_s, t_drb_s, o_orb_s, t_mp_s = _sum("Team_ORB"), _sum("Opp_DRB"), _sum("Team_DRB"), _sum("Opp_ORB"), _sum("Team_MP")

    denom_tov = fga_s + 0.44 * fta_s + tov_s
    denom_ts = 2 * (fga_s + 0.44 * fta_s)
    denom_usg = min_s * (t_fga_s + 0.44 * t_fta_s + t_tov_s)

    res = {
        "PTS": pts_s / n_prev,
        "2P%": f2m_s / f2a_s if f2a_s > 0 else float("nan"),
        "F2A": f2a_s / n_prev,
        "3P%": f3m_s / f3a_s if f3a_s > 0 else float("nan"),
        "F3A": f3a_s / n_prev,
        "FT%": ftm_s / fta_s if fta_s > 0 else float("nan"),
        "FTA": fta_s / n_prev,
        "eFG%": (fgm_s + 0.5 * f3m_s) / fga_s if fga_s > 0 else 0.0,
        "TS%": pts_s / denom_ts if denom_ts > 0 else 0.0,
        "TO%": tov_s / denom_tov if denom_tov > 0 else 0.0,
        "FTR": ftm_s / fga_s if fga_s > 0 else 0.0,
        "AST/TO": as_s / tov_s if tov_s > 0 else 0.0,
        "Pts/Play": pts_s / plays_s if plays_s > 0 else 0.0,
        "USG%": (denom_tov * (t_mp_s / 5.0)) / denom_usg if denom_usg > 0 else 0.0,
        "OR%": (orb_s * (t_mp_s / 5.0)) / (min_s * (t_orb_s + o_drb_s)) if (min_s * (t_orb_s + o_drb_s)) > 0 else 0.0,
        "DR%": (drb_s * (t_mp_s / 5.0)) / (min_s * (t_drb_s + o_orb_s)) if (min_s * (t_drb_s + o_orb_s)) > 0 else 0.0,
        "Fast_Break": fb_s / n_prev,
        "2nd_Chance": ch2_s / n_prev,
        "Pts_off_TO": pot_s / n_prev,
    }

    if len(np_rows) >= 6:
        prev_n = pd.DataFrame(np_rows[:-5] if len(np_rows) >= 7 else np_rows[:-min(5, len(np_rows)-1)])
        up_map = {str(c).upper(): c for c in prev_n.columns}
        for k in ["TOTAL_NP", "OFF_NP", "DEF_NP", "NET_SHOOTING", "NET_TOV", "NET_ORB", "NET_FT"]:
            if k in up_map:
                res[k] = pd.to_numeric(prev_n[up_map[k]], errors='coerce').fillna(0).mean()

    return res

def plot_4f_comparison(data_l, data_r, team_l, team_r):
    labels = ["Shooting", "Rebounding", "Turnovers", "Free Throws"]
    display_labels = [t(f"factor_{k}") for k in labels]
    vals_l, vals_r = [data_l[k] for k in labels], [data_r[k] for k in labels]

    name_l = t("league_average") if team_l == "League Average" else team_l
    name_r = t("league_average") if team_r == "League Average" else team_r

    fig = go.Figure()

    fig.add_trace(go.Bar(
        y=display_labels, x=vals_l, orientation='h', name=name_l,
        marker_color="#1e2130", text=[f"{v:+.1f}" for v in vals_l],
        textposition='auto', insidetextfont=dict(color='white', size=11),
        cliponaxis=False
    ))

    fig.add_trace(go.Bar(
        y=display_labels, x=vals_r, orientation='h', name=name_r,
        marker_color="#FF0000", text=[f"{v:+.1f}" for v in vals_r],
        textposition='auto', insidetextfont=dict(color='white', size=11),
        cliponaxis=False
    ))

    fig.update_layout(
        barmode='group',
        height=400,
        margin=dict(l=150, r=180, t=40, b=40),
        xaxis=dict(
            showgrid=True, gridcolor='#E5E7E9', griddash='dot',
            zeroline=True, zerolinecolor='#34495e', zerolinewidth=1.5
        ),
        yaxis=dict(autorange="reversed", showgrid=False, automargin=True),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=0.8),
        plot_bgcolor='white'
    )
    return fig


def plot_situational_comparison(t1_stats, t2_stats, t1_name, t2_name, lg_stats):
    labels = [t("sit_to_100"), t("sit_2nd_100"), t("sit_fb_100")]
    name_1 = t("league_average") if t1_name == "League Average" else t1_name
    name_2 = t("league_average") if t2_name == "League Average" else t2_name

    def safe_get(d, key):
        try:
            val = d.get(key, 0)
            return float(val) if val is not None else 0.0
        except:
            return 0.0

    vals_t1 = [safe_get(t1_stats, "pts_off_to"), safe_get(t1_stats, "pts_2nd_ch"), safe_get(t1_stats, "pts_fb")]
    vals_t2 = [safe_get(t2_stats, "pts_off_to"), safe_get(t2_stats, "pts_2nd_ch"), safe_get(t2_stats, "pts_fb")]

    is_empty = (sum(vals_t1) + sum(vals_t2)) == 0

    fig = go.Figure()

    fig.add_trace(go.Bar(
        y=labels,
        x=vals_t1,
        orientation='h',
        name=name_1,
        marker_color='#1e2130',
        text=[f"{v:.1f}" for v in vals_t1],
        textposition='outside',
        cliponaxis=False
    ))

    fig.add_trace(go.Bar(
        y=labels,
        x=vals_t2,
        orientation='h',
        name=name_2,
        marker_color="#F00000",
        text=[f"{v:.1f}" for v in vals_t2],
        textposition='outside',
        cliponaxis=False
    ))

    if not is_empty:
        avg_vals = [safe_get(lg_stats, "pts_off_to"), safe_get(lg_stats, "pts_2nd_ch"), safe_get(lg_stats, "pts_fb")]
        for i, avg in enumerate(avg_vals):
            fig.add_shape(type="line", x0=avg, x1=avg, y0=i-0.4, y1=i+0.4,
                          line=dict(color="Gray", width=2, dash="dash"))

    if is_empty:
        fig.add_annotation(
            x=0.5, y=0.5, xref="paper", yref="paper",
            text=t("no_sit_pts"),
            showarrow=False, font=dict(size=14, color="gray")
        )

    fig.update_layout(
        barmode='group',
        height=400,
        margin=dict(l=150, r=180, t=40, b=40),
        xaxis=dict(
            showgrid=True, gridcolor='#E5E7E9', griddash='dot',
            zeroline=True, zerolinecolor='#34495e', zerolinewidth=1.5
        ),
        yaxis=dict(autorange="reversed", showgrid=False, automargin=True),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=0.8),
        plot_bgcolor='white'
    )

    return fig


def plot_precision_component_radar(net_values, name):
    categories = [t("zone_rim"), t("zone_paint"), t("zone_mr"), t("zone_cor3"), t("zone_atb3")]

    rounded_values = [round(float(v), 2) for v in net_values]
    plot_values = rounded_values + [rounded_values[0]]
    plot_cats = categories + [categories[0]]

    limit = max([abs(v) for v in net_values] + [0.3]) * 1.4

    fig = go.Figure()

    fig.add_trace(go.Scatterpolar(
        r=plot_values,
        theta=plot_cats,
        fill='toself',
        name=name,
        line_color='#e06666',
        fillcolor='rgba(224, 102, 102, 0.4)',
        marker=dict(size=6),
        hovertemplate='%{theta}: %{r:+.2f} NP<extra></extra>'
    ))

    fig.add_trace(go.Scatterpolar(
        r=[0] * len(plot_cats),
        theta=plot_cats,
        line=dict(color='#888888', width=1),
        showlegend=False,
        hoverinfo='skip'
    ))

    fig.update_layout(
        polar=dict(
            domain=dict(x=[0, 1], y=[0, 0.85]),
            radialaxis=dict(
                visible=True,
                range=[-limit, limit],
                tickfont=dict(size=9),
                gridcolor="#E5E7E9",
                showline=True,
                linewidth=1,
                linecolor="rgba(0,0,0,0.1)"
            ),
            angularaxis=dict(
                tickfont=dict(size=10, weight="bold"),
                rotation=90,
                direction="clockwise"
            ),
            bgcolor="rgba(255, 255, 255, 0)"
        ),
        showlegend=False,
        height=450,
        margin=dict(l=50, r=50, t=20, b=20)
    )
    return fig
# --- MAIN APP ----
# --- CUSTOM THEMING (THE ULTIMATE VERSION) ---
st.markdown("""
<style>
        /* PHASE 1: SIDEBAR SPACING (Relaxed) */
        [data-testid="stSidebar"] [data-testid="stVerticalBlock"] {
            gap: 1.2rem !important; /* Increased from 0.5 for breathing room */
        }

        /* PHASE 2: MAIN PAGE LAYOUT (Restored) */
        [data-testid="stAppViewContainer"] [data-testid="stVerticalBlock"] {
            gap: 1.5rem !important; 
        }
        .block-container {
            padding-top: 3rem !important;
            padding-bottom: 3rem !important;
        }

        /* PHASE 3: SIDEBAR CORE THEME */
        [data-testid="stSidebar"] {
            background-color: #1e2130 !important;
        }
        
        /* PHASE 4: TEXT COLOR LOGIC (Fixes "Blank" bug) */
        /* Target generic text, but NOT text inside buttons or expander headers */
        [data-testid="stSidebar"] p, 
        [data-testid="stSidebar"] label, 
        [data-testid="stSidebar"] h1, 
        [data-testid="stSidebar"] h2,
        [data-testid="stSidebar"] h3,
        [data-testid="stSidebar"] span {
            color: #ffffff !important;
        }

        /* PHASE 5: LABELS & TITLES */
        [data-testid="stSidebar"] label {
            margin-bottom: 5px !important;
            font-size: 0.95rem !important;
            font-weight: 600 !important;
        }
        [data-testid="stSidebar"] h1 {
            margin-top: 0rem !important;
            font-size: 1.8rem !important;
        }

        /* PHASE 6: INFO BOXES (ALERTS) */
        [data-testid="stSidebar"] .stAlert {
            background-color: rgba(255, 255, 255, 0.07) !important;
            border: 1px solid #3f445e !important;
            border-left: 5px solid #FF4B4B !important;
        }
        [data-testid="stSidebar"] .stAlert p {
            color: #cbd5e1 !important;
        }

        /* PHASE 7: DIVIDERS */
        [data-testid="stSidebar"] hr {
            margin: 1rem 0 !important;
            border-color: rgba(255,255,255,0.1) !important;
        }

        /* PHASE 8: SELECTBOXES & MULTISELECT */
        [data-testid="stSidebar"] .stMultiSelect div[data-baseweb="select"] > div,
        [data-testid="stSidebar"] .stSelectbox div[data-baseweb="select"] > div {
            background-color: #2d324a !important;
            border: 1px solid #3f445e !important;
        }
        [data-testid="stSidebar"] div[data-baseweb="select"] * {
            color: #ffffff !important;
        }

        /* PHASE 9: BENCHMARK CHIPS */
        [data-testid="stSidebar"] code {
            background-color: #2d324a !important;
            color: #ffffff !important;
            border: 1px solid #3f445e !important;
            padding: 2px 6px !important;
        }

        /* PHASE 10: SLIDERS */
        [data-testid="stSidebar"] [data-baseweb="slider"] div[role="slider"] {
            background-color: #FF4B4B !important;
            border: 2px solid #ffffff !important;
        }
        [data-testid="stSidebar"] [data-baseweb="slider"] div[role="presentation"] > div:first-child > div {
            background: #FF4B4B !important;
        }

        /* PHASE 11: BUTTONS (Hover fix for Cloud) */
        [data-testid="stSidebar"] button {
            background-color: #2d324a !important;
            border: 1px solid #FF4B4B !important;
            color: #ffffff !important;
        }
        [data-testid="stSidebar"] button:hover {
            background-color: #FF4B4B !important;
            color: #ffffff !important;
            border: 1px solid #ffffff !important;
        }
        /* Fix for button text disappearing on hover */
        [data-testid="stSidebar"] button p {
            color: white !important;
        }
        
        /* PHASE 12: EXPANDERS (The specific fix for your screenshot) */
        /* This forces the header of the expander to NOT turn white on hover */
        [data-testid="stSidebar"] [data-testid="stExpander"] {
            background-color: #2d324a !important;
            border: 1px solid #3f445e !important;
        }
        /* PHASE 13: PREVENT MOBILE KEYBOARD ON DROPDOWNS */
        /* Disables touch-focus on the internal search box input. 
           This allows the dropdown container to open cleanly on mobile 
           without triggering the device's virtual keyboard. */
        div[data-baseweb="select"] input {
            pointer-events: none !important;
        }
        
        /* The clickable header part */
        [data-testid="stSidebar"] [data-testid="stExpander"] summary {
            background-color: #2d324a !important;
            color: white !important;
        }

        [data-testid="stSidebar"] [data-testid="stExpander"] summary:hover {
            background-color: #3f445e !important;
        }

        /* Forces the text inside the header to remain visible */
        [data-testid="stSidebar"] [data-testid="stExpander"] summary p {
            color: white !important;
        }
        
        /* The content area inside the expander */
        [data-testid="stSidebar"] [data-testid="stExpander"] [data-testid="stVerticalBlock"] {
            background-color: #1e2130 !important;
            padding: 15px !important;
            border-top: 1px solid #3f445e !important;
        }
    </style>
""", unsafe_allow_html=True)

@st.cache_data(max_entries=2, show_spinner=False)
def load_cached_index(data_sig):
    if os.path.exists("game_index.json"):
        return pd.read_json("game_index.json")
    return pd.DataFrame()

def get_data_signature():
    """Comprova la marca de sincronització i el recompte de fitxers (.parquet i .xlsx)."""
    total_files = 0
    sync_stamp = "0"

    if not os.path.exists(DATA_BASE_PATH):
        return "0_0"

    ts_file = os.path.join(DATA_BASE_PATH, "sync_timestamp.txt")
    if os.path.exists(ts_file):
        try:
            with open(ts_file, "r", encoding="utf-8") as f:
                sync_stamp = f.read().strip()
        except OSError:
            pass

    for root, _, files in os.walk(DATA_BASE_PATH):
        folder = os.path.basename(root).lower()
        if folder in ["raw", "aggregate", "individual", "aggregate_individual", "stints"]:
            for f in files:
                if f.endswith((".xlsx", ".parquet")) and not f.startswith("~$"):
                    total_files += 1

    return f"{sync_stamp}_{total_files}"
def is_local_environment():
    try:
        host = str(st.context.headers.get("Host", "")).lower()
        if host:
            return host.startswith("localhost") or host.startswith("127.0.0.1") or host.startswith("0.0.0.0")
    except Exception:
        pass
    if os.path.exists("/mount/src"):
        return False
    return os.name == "nt"

def auto_sync_index_and_caches():
    """Detecta dades noves, neteja cachés si cal i carrega game_index.json en caché."""
    sig_file = "data_sig.txt"
    index_file = "game_index.json"
    current_sig = get_data_signature()

    last_sig = ""
    if os.path.exists(sig_file):
        try:
            with open(sig_file, "r", encoding="utf-8") as f:
                last_sig = f.read().strip()
        except Exception:
            pass

    if last_sig != current_sig or not os.path.exists(index_file):
        st.cache_data.clear()
        st.cache_resource.clear()
        build_game_index()
        try:
            with open(sig_file, "w", encoding="utf-8") as f:
                f.write(current_sig)
        except Exception:
            pass

    return load_cached_index(current_sig)

df_index = auto_sync_index_and_caches()

# --- 0. NAVIGATION STATE & URL QUERY PARAMS ---
if "qp_initialized" not in st.session_state:
    st.session_state["qp_initialized"] = True
    qp = st.query_params
    if qp.get("view") in ["player_card", "team_card"]:
        lg_qp = qp.get("league")
        sn_qp = qp.get("season")
        if lg_qp in df_index["league"].unique():
            st.session_state["league_select"] = lg_qp
            if sn_qp and sn_qp in df_index[df_index["league"] == lg_qp]["season"].unique():
                st.session_state["season_sel"] = sn_qp
        if qp.get("view") == "player_card":
         if qp.get("team"):
             st.session_state["pending_pc_team"] = qp.get("team")
         if qp.get("player"):
             st.session_state["pending_pc_player"] = qp.get("player")
         st.session_state["mode_radio"] = "player_card"
        else:
            if qp.get("team"):
                st.session_state["pending_tc_team"] = qp.get("team")
            st.session_state["mode_radio"] = "team_card"

if "pending_mode" in st.session_state:
    st.session_state["mode_radio"] = st.session_state.pop("pending_mode")

# --- 0B. LANGUAGE SELECTOR ---
st.sidebar.radio(
    t("lang_label"),
    list(LANG_OPTIONS.keys()),
    format_func=lambda code: LANG_OPTIONS[code],
    horizontal=True,
    key="lang",
)

# --- 1. GLOBAL SETUP ---
league = st.sidebar.selectbox(t("sidebar_league"), sorted(df_index['league'].unique()), key="league_select")

df_league = df_index[df_index['league'] == league]
season = st.sidebar.selectbox(t("sidebar_season"), sorted(df_league['season'].unique(), reverse=True), key="season_sel")
df_season = df_league[df_league['season'] == season]

st.sidebar.markdown("---")
# --- 2. NAVIGATION ---
st.sidebar.title(t("sidebar_title"))
mode = st.sidebar.radio(
    t("sidebar_view_mode"),
    ["home", "season_agg", "h2h", "boxscores", "team_perf", "standings", "player_card", "team_card"],
    format_func=lambda k: t(f"mode_{k}"),
    key="mode_radio",
)
if mode not in ["player_card", "team_card"] and st.query_params.get("view") in ["player_card", "team_card"]:
    st.query_params.clear()
analysis_type = st.sidebar.selectbox(
    t("sidebar_analysis_cat"),
    ["net_points", "classic"],
    format_func=lambda k: t("cat_net_points") if k == "net_points" else t("cat_classic"),
    key="analysis_type",
)

# --- PLAYER AVERAGE LOGIC ---
st.sidebar.markdown("---")
avg_mode = st.sidebar.radio(
    t("sidebar_avg_divisor"),
    ["Scouting (Player GP)", "Season Value (Team GP)"],
    format_func=lambda x: t("avg_player_gp") if x == "Scouting (Player GP)" else t("avg_team_gp"),
    key="avg_mode_radio",
)
sidebar_filters = st.sidebar.container()

st.sidebar.markdown("---")

# --- 3. THE MATH (Invisible - no st. calls here) ---
t1_off, t2_off = None, None
i1_tot, i2_tot, i1_raw, i2_raw, t1, t2, header_title = None, None, None, None, "", "", ""

lg_effic, lg_orb_pct, lg_data = get_league_benchmarks(league, season)
lg_fga = lg_data['f2a'] + lg_data['f3a']
lg_fgm = lg_data['f2m'] + lg_data['f3m']
avg_efg = (lg_fgm + 0.5 * lg_data['f3m']) / lg_fga if lg_fga > 0 else 0.52
avg_to = lg_data['tov'] / (lg_fga + 0.44 * lg_data['fta'] + lg_data['tov']) if (lg_fga + 0.44 * lg_data['fta'] + lg_data['tov']) > 0 else 0.16
avg_ftr = lg_data['ftm'] / lg_fga if lg_fga > 0 else 0.25
avg_orb = lg_orb_pct

# --- 4. SYSTEM UTILITIES ---
with st.sidebar.expander(t("sys_benchmarks"), expanded=False):
    if is_local_environment():
        if st.button(t("refresh_index")):
            build_game_index()
            st.cache_data.clear()
            st.rerun()
        st.markdown("---")

    st.markdown(f"**{t('lg_benchmarks')}**")
    col_lg1, col_lg2 = st.columns(2)
    with col_lg1:
        st.markdown(f"**{t('effic_label')}** `{lg_effic:.2f}`")
    with col_lg2:
        st.markdown(f"**{t('or_label')}** `{lg_orb_pct:.1%}`")

if mode == "home":
    ingame_logo_path = os.path.join(LOGOS_PATH, "InGame.png")
    logo_base64 = ""
    if os.path.exists(ingame_logo_path):
        try:
            with open(ingame_logo_path, "rb") as f:
                logo_base64 = base64.b64encode(f.read()).decode()
        except Exception:
            pass

    lg_icon_src = get_team_icon("League Average", league)
    ingame_img = f'<img src="data:image/png;base64,{logo_base64}" style="height:64px; width:auto; object-fit:contain;">' if logo_base64 else ""
    lg_img = f'<img src="{lg_icon_src}" style="height:60px; width:auto; object-fit:contain;">' if lg_icon_src else ""

    hero_html = f"""
    <div style="background:#faf8f5; border:1px solid #e2ddd3; border-radius:14px; padding:20px 26px; margin-bottom:14px;">
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:16px;">
            <div style="display:flex; align-items:center; gap:18px; flex-wrap:wrap;">
                {ingame_img}
                <div>
                    <div style="display:inline-block; background:#e66c2c; color:white; font-weight:800; font-size:11px; padding:2px 10px; border-radius:4px; letter-spacing:0.7px; margin-bottom:6px;">
                        {league.upper()} · {season}
                    </div>
                    <h1 style="font-size:2.1rem; margin:0; line-height:1.1; font-weight:800; color:#1e2130;">{t("home_title")}</h1>
                    <p style="font-size:1.0rem; color:#555; margin:6px 0 0 0;">{t("home_subtitle")}</p>
                </div>
            </div>
            <div>{lg_img}</div>
        </div>
    </div>
    """
    st.html(hero_html)

    # --- POLS EN VIU DE LA LLIGA ---
    teams_home = get_teams_in_league(league, season)
    k1, k2, k3, k4 = st.columns(4)
    k1.metric(t("home_kpi_teams"), f"{len(teams_home)}")
    k2.metric(t("home_kpi_games"), f"{len(df_season)}")
    k3.metric(t("home_kpi_effic"), f"{lg_effic:.2f}")
    k4.metric(t("home_kpi_orb"), f"{lg_orb_pct:.1%}")

    st.markdown("---")
    st.markdown(f"### {t('home_quick_title')}")

    new_badge = f'<span style="background:#e66c2c; color:white; font-size:10px; font-weight:800; padding:2px 7px; border-radius:4px; margin-left:6px; vertical-align:middle;">{t("home_new_badge")}</span>'

    # Fila 1: Fitxa Jugador, Fitxa Equip, Classificació
    r1_c1, r1_c2, r1_c3 = st.columns(3, gap="medium")
    with r1_c1:
        with st.container(border=True):
            st.markdown(f"#### {t('home_c1_title')} {new_badge}", unsafe_allow_html=True)
            st.caption(t("home_c1_desc"))
            if st.button(t("home_c1_btn"), use_container_width=True, key="home_btn_pc"):
                st.session_state["pending_mode"] = "player_card"
                st.rerun()

    with r1_c2:
        with st.container(border=True):
            st.markdown(f"#### {t('home_c2_title')} {new_badge}", unsafe_allow_html=True)
            st.caption(t("home_c2_desc"))
            if st.button(t("home_c2_btn"), use_container_width=True, key="home_btn_tc"):
                st.session_state["pending_mode"] = "team_card"
                st.rerun()

    with r1_c3:
        with st.container(border=True):
            st.markdown(f"#### {t('home_c3_title')}")
            st.caption(t("home_c3_desc"))
            if st.button(t("home_c3_btn"), use_container_width=True, key="home_btn_st"):
                st.session_state["pending_mode"] = "standings"
                st.rerun()

    # Fila 2: Agregats Temporada, H2H / Partits, Rendiment per Partit
    r2_c1, r2_c2, r2_c3 = st.columns(3, gap="medium")
    with r2_c1:
        with st.container(border=True):
            st.markdown(f"#### {t('home_c4_title')}")
            st.caption(t("home_c4_desc"))
            if st.button(t("home_c4_btn"), use_container_width=True, key="home_btn_agg"):
                st.session_state["pending_mode"] = "season_agg"
                st.rerun()

    with r2_c2:
        with st.container(border=True):
            st.markdown(f"#### {t('home_c5_title')}")
            st.caption(t("home_c5_desc"))
            b_h2h, b_box = st.columns(2)
            with b_h2h:
                if st.button(t("home_c5_btn_h2h"), use_container_width=True, key="home_btn_h2h"):
                    st.session_state["pending_mode"] = "h2h"
                    st.rerun()
            with b_box:
                if st.button(t("home_c5_btn_box"), use_container_width=True, key="home_btn_box"):
                    st.session_state["pending_mode"] = "boxscores"
                    st.rerun()

    with r2_c3:
        with st.container(border=True):
            st.markdown(f"#### {t('home_c6_title')}")
            st.caption(t("home_c6_desc"))
            if st.button(t("home_c6_btn"), use_container_width=True, key="home_btn_perf"):
                st.session_state["pending_mode"] = "team_perf"
                st.rerun()

    # --- GUIA VISUAL RÀPIDA ---
    st.markdown("---")
    st.markdown(f"### {t('home_guide_title')}")
    g1, g2, g3 = st.columns(3, gap="medium")
    with g1:
        st.info(f"**{t('home_g1_title')}**\n\n{t('home_g1_body')}")
    with g2:
        st.success(f"**{t('home_g2_title')}**\n\n{t('home_g2_body')}")
    with g3:
        st.warning(f"**{t('home_g3_title')}**\n\n{t('home_g3_body')}")

    # --- GLOSSARI ACTUALITZAT EN 4 PESTANYES ---
    st.markdown("---")
    st.markdown(f"### {t('home_glossary_title')}")

    tab_gen, tab_4f, tab_adv, tab_sit = st.tabs([t("tab_gen"), t("tab_4f"), t("home_tab_adv"), t("home_tab_sit")])

    with tab_gen:
        col_g1, col_g2 = st.columns(2)
        with col_g1:
            st.markdown(f"**{t('gl_effic_title')}**")
            st.caption(t("gl_effic_desc"))
            st.markdown(f"**{t('gl_or_title')}**")
            st.caption(t("gl_or_desc"))
        with col_g2:
            st.markdown(f"**{t('gl_div_title')}**")
            st.caption(t("gl_div_desc"))
            st.markdown(f"**{t('gl_pctl_title')}**")
            st.caption(t("gl_pctl_desc"))

    with tab_4f:
        st.info(t("gl_4f_info"))
        col_f1, col_f2 = st.columns(2)
        with col_f1:
            st.markdown(f"**{t('gl_shoot_title')}**")
            st.caption(t("gl_shoot_desc"))
            st.markdown(f"**{t('gl_tov_title')}**")
            st.caption(t("gl_tov_desc"))
        with col_f2:
            st.markdown(f"**{t('gl_reb_title')}**")
            st.caption(t("gl_reb_desc"))
            st.markdown(f"**{t('gl_ft_title')}**")
            st.caption(t("gl_ft_desc"))

    with tab_adv:
        col_a1, col_a2 = st.columns(2)
        with col_a1:
            st.markdown(f"**{t('gl_efg_title')}**")
            st.caption(t("gl_efg_desc"))
            st.markdown(f"**{t('gl_to_ftr_title')}**")
            st.caption(t("gl_to_ftr_desc"))
        with col_a2:
            st.markdown(f"**{t('gl_reb_pct_title')}**")
            st.caption(t("gl_reb_pct_desc"))
            st.markdown(f"**{t('gl_rtg_usg_title')}**")
            st.caption(t("gl_rtg_usg_desc"))

    with tab_sit:
        col_s1, col_s2 = st.columns(2)
        with col_s1:
            st.markdown(f"**{t('gl_top_title')}**")
            st.caption(t("gl_top_desc"))
            st.markdown(f"**{t('gl_2nd_title')}**")
            st.caption(t("gl_2nd_desc"))
            st.markdown(f"**{t('gl_fb_title')}**")
            st.caption(t("gl_fb_desc"))
        with col_s2:
            st.markdown(f"**{t('gl_zones_title')}**")
            st.caption(t("gl_zones_desc"))
            st.markdown(f"**{t('gl_tiers_title')}**")
            st.caption(t("gl_tiers_desc"))
            st.code(t("gl_tiers_code"))

    st.stop()

# --- NEW LOGIC FOR TEAM VS LEAGUE (NOW SUPPORTS TEAM VS TEAM) ---
if mode == "season_agg":
    teams = get_teams_in_league(league, season)

    t1 = sidebar_filters.selectbox(t("select_team"), teams, index=0, key="t1_agg")

    opponent_tiers = get_opponent_tiers(league, season, target_team=t1)
    tier_options = ["All Teams", "Top 5 Teams", "Bottom 5 Teams", "Middle Teams"]
    tier_label_map = {
        "All Teams": t("tier_all"),
        "Top 5 Teams": t("tier_top5"),
        "Bottom 5 Teams": t("tier_bot5"),
        "Middle Teams": t("tier_mid"),
    }
    selected_tier = sidebar_filters.selectbox(
        t("filter_opps"),
        tier_options,
        index=0,
        format_func=lambda x: tier_label_map[x],
        key="tier_filter_sel",
    )
    allowed_opps = opponent_tiers[selected_tier] if selected_tier != "All Teams" else None

    res_label_map = {"All": t("flt_all"), "Win": t("flt_wins"), "Loss": t("flt_losses")}
    ven_label_map = {"All": t("flt_all"), "Home": t("flt_home"), "Away": t("flt_away")}

    sel_res_agg = sidebar_filters.selectbox(
        t("flt_result"), ["All", "Win", "Loss"], index=0,
        format_func=lambda x: res_label_map[x], key="agg_res_sel",
    )
    sel_ven_agg = sidebar_filters.selectbox(
        t("flt_venue"), ["All", "Home", "Away"], index=0,
        format_func=lambda x: ven_label_map[x], key="agg_ven_sel",
    )

    t2_options = ["League Average"] + [team for team in teams if team != t1]
    t2 = sidebar_filters.selectbox(
        t("compare_with"),
        t2_options,
        index=0,
        format_func=lambda x: t("league_average") if x == "League Average" else x,
        key="t2_agg",
    )

    t1_off, t1_def = get_dynamic_team_volumes_filtered(
        t1, league, season, allowed_opps, result_filter=sel_res_agg, venue_filter=sel_ven_agg
    )
    if t1_off.get('gp', 0) == 0:
        st.info(t("flt_no_games_team", team=t1))
        st.stop()

    max_gp_possible = int(t1_off.get('gp', 1))

    lg_raw = calc_raw_factors(lg_data, lg_data['drb'], lg_effic, lg_orb_pct)
    t1_off_raw = calc_raw_factors(t1_off, t1_def['drb'], lg_effic, lg_orb_pct)
    t1_def_raw = calc_raw_factors(t1_def, t1_off['drb'], lg_effic, lg_orb_pct)

    t1_off_imp = {k: t1_off_raw[k] - lg_raw[k] for k in lg_raw}
    t1_def_imp = {k: lg_raw[k] - t1_def_raw[k] for k in lg_raw}
    i1_tot = {k: t1_off_imp[k] + t1_def_imp[k] for k in lg_raw}

    filter_parts = []
    if selected_tier != "All Teams":
        filter_parts.append(f"{t('vs_prefix')} {tier_label_map[selected_tier]}")
    if sel_res_agg != "All":
        filter_parts.append(res_label_map[sel_res_agg])
    if sel_ven_agg != "All":
        filter_parts.append(ven_label_map[sel_ven_agg])
    filter_suffix = f" ({' · '.join(filter_parts)})" if filter_parts else ""

    if t2 == "League Average":
        t2_off, t2_def = lg_data.copy(), lg_data.copy()
        i2_tot = {k: 0.0 for k in lg_raw}
        i1_raw = (t1_off_imp, t1_def_imp)
        i2_raw = ({k: 0.0 for k in lg_raw}, {k: 0.0 for k in lg_raw})
        header_title = f"{t('season_profile')}: {t1} {t('vs_prefix')} {t('league_average')}{filter_suffix}"
    else:
        t2_off, t2_def = get_dynamic_team_volumes_filtered(
            t2, league, season, allowed_opps, result_filter=sel_res_agg, venue_filter=sel_ven_agg
        )
        if t2_off.get('gp', 0) == 0:
            st.info(t("flt_no_games_team", team=t2))
            st.stop()

        t2_off_raw = calc_raw_factors(t2_off, t2_def['drb'], lg_effic, lg_orb_pct)
        t2_def_raw = calc_raw_factors(t2_def, t2_off['drb'], lg_effic, lg_orb_pct)

        t2_off_imp = {k: t2_off_raw[k] - lg_raw[k] for k in lg_raw}
        t2_def_imp = {k: lg_raw[k] - t2_def_raw[k] for k in lg_raw}
        i2_tot = {k: t2_off_imp[k] + t2_def_imp[k] for k in lg_raw}
        i1_raw, i2_raw = (t1_off_imp, t1_def_imp), (t2_off_imp, t2_def_imp)
        header_title = f"{t('season_profile')}: {t1} {t('vs_prefix')} {t2}{filter_suffix}"

# --- 2. MODE: HEAD TO HEAD MATCHUP (Team A vs Team B Sum) ---
elif mode == "h2h":
    teams = get_teams_in_league(league, season)
    t1 = sidebar_filters.selectbox(t("home_team"), teams, index=0, key="t1_h2h")
    away_options = [team for team in teams if team != t1] if len(teams) > 1 else teams
    t2 = sidebar_filters.selectbox(t("away_team"), away_options, index=0, key="t2_h2h")

    t1_sum, t2_sum = get_h2h_stats(t1, t2, league, season)
    n_games = t1_sum.get('gp', 0)

    if n_games == 0:
        st.markdown("---")
        st.info(t("no_matchups_found", t1=t1, t2=t2, season=season, league=league))

        def get_sig_words(text):
            s = normalize_str(text)
            return {w for w in s.split() if len(w) > 2}

        target_words = get_sig_words(t1)
        mask_ls = (df_index['league'] == league) & (df_index['season'] == season)
        df_ls = df_index[mask_ls]
        t1_games = df_ls[df_ls.apply(lambda r: len(target_words & get_sig_words(r['t1'])) > 0 or len(target_words & get_sig_words(r['t2'])) > 0, axis=1)]

        if not t1_games.empty:
            rivals = sorted(list((set(t1_games['t1']) | set(t1_games['t2'])) - {t1}))
            st.write(t("avail_h2h_rivals", t1=t1))
            st.caption(", ".join(rivals))

        st.stop()

    t1_sum, t2_sum = get_h2h_stats(t1, t2, league, season)
    n_games = t1_sum.get('gp', 1) or 1

    lg_raw_one = calc_raw_factors(lg_data, lg_data['drb'], lg_effic, lg_orb_pct)

    t1_off_vs_lg = {k: (calc_raw_factors(t1_sum, t2_sum['drb'], lg_effic, lg_orb_pct)[k] / n_games) - lg_raw_one[k] for k in lg_raw_one}
    t2_off_vs_lg = {k: (calc_raw_factors(t2_sum, t1_sum['drb'], lg_effic, lg_orb_pct)[k] / n_games) - lg_raw_one[k] for k in lg_raw_one}

    i1_tot = {k: t1_off_vs_lg[k] - t2_off_vs_lg[k] for k in t1_off_vs_lg}
    i2_tot = {k: t2_off_vs_lg[k] - t1_off_vs_lg[k] for k in t1_off_vs_lg}

    t1_h2h_avg = {k: v / n_games for k, v in t1_sum.items() if k != 'gp'}
    t2_h2h_avg = {k: v / n_games for k, v in t2_sum.items() if k != 'gp'}

    t1_off, t2_off = t1_h2h_avg, t2_h2h_avg
    i1_raw = (t1_off_vs_lg, {k: -v for k, v in t2_off_vs_lg.items()})
    i2_raw = (t2_off_vs_lg, {k: -v for k, v in t1_off_vs_lg.items()})
    header_title = f"{t('h2h_profile')}: {t1} {t('vs_prefix')} {t2} ({t('avg_per_game')})"

elif mode == "team_perf":
    phases_avail = sorted(df_season['phase'].unique())
    sel_phase = sidebar_filters.selectbox(t("select_phase"), phases_avail, key="perf_phase_sel")

    df_phase_indexed = df_season[df_season['phase'] == sel_phase]
    teams_in_phase = sorted(list(set(df_phase_indexed['t1'].unique()) | set(df_phase_indexed['t2'].unique())))

    if not teams_in_phase:
        st.sidebar.warning(t("no_teams_phase"))
    else:
        target_team = sidebar_filters.selectbox(t("select_team"), teams_in_phase, key="perf_team_sel")

        df_team = df_season[
            (df_season['season'] == season)
            & (df_season['phase'] == sel_phase)
            & ((df_season['t1'] == target_team) | (df_season['t2'] == target_team))
        ].copy()

        if df_team.empty:
            st.error(t("no_games_phase"))
        else:
            df_team['is_win'] = df_team.apply(lambda x: (x['pts1'] > x['pts2'] if x['t1'] == target_team else x['pts2'] > x['pts1']), axis=1)
            df_team['venue'] = df_team.apply(lambda x: "Home" if x['t1'] == target_team else "Away", axis=1)
            df_team['opponent'] = df_team.apply(lambda x: x['t2'] if x['t1'] == target_team else x['t1'], axis=1)

            def get_chrono_id_local(path_str):
                if not path_str: return 0
                filename = os.path.basename(str(path_str))
                match = re.search(r'(\d+)', filename)
                return int(match.group(1)) if match else 0

            df_team['chrono_sort'] = df_team['path'].apply(get_chrono_id_local)
            df_team = df_team.sort_values('chrono_sort').copy()

            all_opponents = sorted(list(set(df_team['opponent'].unique())))

            current_context = f"{league}_{season}_{sel_phase}_{target_team}"
            if st.session_state.get("last_context") != current_context:
                st.session_state["perf_res_choice"] = ["Win", "Loss"]
                st.session_state["perf_venue_choice"] = ["Home", "Away"]
                if "perf_range_rnds" in st.session_state: del st.session_state["perf_range_rnds"]
                if "perf_rival_choice" in st.session_state: del st.session_state["perf_rival_choice"]
                st.session_state["sel_all_rivals"] = True
                st.session_state["last_context"] = current_context
                st.rerun()

            st.markdown("---")
            perf_header_col1, perf_header_col2 = st.columns([1, 5])
            with perf_header_col1:
                team_logo = get_team_icon(target_team, league)
                if team_logo: st.image(team_logo, width=120)
            with perf_header_col2:
                cat_disp = t("cat_net_points") if analysis_type == "net_points" else t("cat_classic")
                st.markdown(f'<h2 style="margin: 0; font-size: 1.6rem; line-height: 1.2; color: #1e2130;">{t("scouting_report")}: {target_team}</h2>', unsafe_allow_html=True)
                st.markdown(f"### {cat_disp} | **{sel_phase}**")
                st.caption(f"{t('season_label')}: {season}")

            with st.expander(t("filter_games"), expanded=True):
                f_col1, f_col2 = st.columns(2)
                with f_col1:
                    res_choice = st.multiselect(
                        t("game_result"),
                        ["Win", "Loss"],
                        default=["Win", "Loss"],
                        format_func=lambda x: t("res_win") if x == "Win" else t("res_loss"),
                        key="perf_res_choice",
                    )
                with f_col2:
                    venue_choice = st.multiselect(
                        t("venue_label"),
                        ["Home", "Away"],
                        default=["Home", "Away"],
                        format_func=lambda x: t("venue_home") if x == "Home" else t("venue_away"),
                        key="perf_venue_choice",
                    )

                all_rnds = list(df_team['round'].unique())
                range_rnds = st.select_slider(t("round_range"), options=all_rnds, value=(all_rnds[0], all_rnds[-1]), key="perf_range_rnds")

                with st.expander(t("refine_rivals"), expanded=False):
                    select_all = st.checkbox(t("all_rivals"), value=True, key="sel_all_rivals")

                    if select_all or "perf_rival_choice" not in st.session_state:
                        st.session_state["perf_rival_choice"] = list(all_opponents)
                    else:
                        st.session_state["perf_rival_choice"] = [
                            r for r in st.session_state["perf_rival_choice"] if r in all_opponents
                        ]

                    rival_choice = st.multiselect(
                        t("specific_rivals"),
                        options=all_opponents,
                        disabled=select_all,
                        key="perf_rival_choice",
                    )
            st.markdown("---")

            actual_res_choice = res_choice if res_choice else ["Win", "Loss"]
            actual_venue_choice = venue_choice if venue_choice else ["Home", "Away"]
            actual_rival_choice = all_opponents if select_all else (rival_choice if rival_choice else all_opponents)

            allowed_wins = [True if r == "Win" else False for r in actual_res_choice]

            try:
                start_idx, end_idx = all_rnds.index(range_rnds[0]), all_rnds.index(range_rnds[1])
                allowed_range = all_rnds[start_idx : end_idx+1]
            except Exception:
                allowed_range = all_rnds

            df_filtered = df_team[
                (df_team['is_win'].isin(allowed_wins))
                & (df_team['venue'].isin(actual_venue_choice))
                & (df_team['round'].isin(allowed_range))
                & (df_team['opponent'].isin(actual_rival_choice))
            ].copy()

            if df_filtered.empty:
                st.error(t("no_games_filter"))
            else:
                tab_team_view, tab_player_view = st.tabs([t("tab_team_perf"), t("tab_player_perf")])
                with tab_team_view:
                    view_type = st.radio(
                        t("analysis_perspective"),
                        ["Net Impact", "Offensive Impact", "Defensive Impact"],
                        horizontal=True,
                        format_func=lambda x: {"Net Impact": t("persp_net"), "Offensive Impact": t("persp_off"), "Defensive Impact": t("persp_def")}[x],
                        key="perf_view_type_team",
                    )
                    if analysis_type == "classic":
                        st.caption(t("classic_pace_note"))
                    performance_data = []
                    for _, row in df_filtered.sort_values('chrono_sort').iterrows():
                        g = get_raw_game_data_custom(row['path'])
                        if not g: continue
                        is_t1 = row['t1'] == target_team
                        stats_self, stats_opp = (g['t1_stats'], g['t2_stats']) if is_t1 else (g['t2_stats'], g['t1_stats'])

                        res_tag = t("res_win")[0] if row['is_win'] else t("res_loss")[0]
                        ven_tag = t("venue_home")[0] if row['venue'] == "Home" else t("venue_away")[0]
                        entry = {
                            "Round": row['round'],
                            "Opp_Logo": get_team_icon(row['opponent'], league),
                            "Matchup": f"{res_tag} ({ven_tag}) {row['pts1'] if is_t1 else row['pts2']}-{row['pts2'] if is_t1 else row['pts1']} {t('vs_prefix')} {row['opponent']}",
                            "Outcome": "W" if row['is_win'] else "L",
                        }

                        f_off = calc_raw_factors(stats_self, stats_opp['drb'], lg_effic, lg_orb_pct)
                        f_def = calc_raw_factors(stats_opp, stats_self['drb'], lg_effic, lg_orb_pct)
                        f_def_inv = {k: -v for k, v in f_def.items()}
                        for f in ["Shooting", "Rebounding", "Turnovers", "Free Throws"]:
                            entry[f"{f}_Net"], entry[f"{f}_Off"], entry[f"{f}_Def"] = f_off[f] + f_def_inv[f], f_off[f], f_def_inv[f]

                        if analysis_type == "net_points":
                            display_vals = f_off if view_type == "Offensive Impact" else (f_def_inv if view_type == "Defensive Impact" else {k: f_off[k] + f_def_inv[k] for k in f_off})
                            entry.update({"Shooting": display_vals['Shooting'], "Turnovers": display_vals['Turnovers'], "Rebounding": display_vals['Rebounding'], "Free Throws": display_vals['Free Throws'], "Total NP": sum(display_vals.values())})
                        else:
                            def get_adj_stats(s):
                                fga = s.get('f2a', 0) + s.get('f3a', 0)
                                poss = fga + 0.44*s.get('fta', 0) + s.get('tov', 0) - s.get('orb', 0)
                                mult = 100/poss if poss > 0 else 1
                                return {
                                    "Pts off TO": s.get('pts_off_to', 0) * mult,
                                    "2nd Chance": s.get('pts_2nd_ch', 0) * mult,
                                    "Fast Break": s.get('pts_fb', 0) * mult,
                                }

                            p_self, p_opp = get_4f_percentages(stats_self, stats_opp), get_4f_percentages(stats_opp, stats_self)
                            s_adj = get_adj_stats(stats_self)
                            o_adj = get_adj_stats(stats_opp)

                            if view_type == "Offensive Impact":
                                entry.update({**s_adj, **p_self})
                            elif view_type == "Defensive Impact":
                                entry.update({**o_adj, **p_opp})
                            else:
                                entry.update({
                                    "Pts off TO": s_adj['Pts off TO'] - o_adj['Pts off TO'],
                                    "2nd Chance": s_adj['2nd Chance'] - o_adj['2nd Chance'],
                                    "Fast Break": s_adj['Fast Break'] - o_adj['Fast Break'],
                                })
                                entry.update({k: p_self[k] - p_opp[k] for k in p_self})
                        performance_data.append(entry)

                    perf_df = pd.DataFrame(performance_data)

                    if analysis_type == "net_points":
                        cols_visible = ["Round", "Opp_Logo", "Matchup", "Total NP", "Shooting", "Turnovers", "Rebounding", "Free Throws"]
                        format_dict = {k: "{:+.2f}" for k in ["Shooting", "Turnovers", "Rebounding", "Free Throws", "Total NP"]}
                    else:
                        cols_visible = ["Round", "Opp_Logo", "Matchup", "Pts off TO", "2nd Chance", "Fast Break", "eFG%", "TO%", "ORB%", "FTR"]
                        if view_type == "Net Impact":
                            format_dict = {k: "{:+.2f}" for k in ["Pts off TO", "2nd Chance", "Fast Break"]}
                            format_dict.update({k: "{:+.1%}" for k in ["eFG%", "TO%", "ORB%"]})
                            format_dict["FTR"] = "{:+.3f}"
                        else:
                            format_dict = {k: "{:.2f}" for k in ["Pts off TO", "2nd Chance", "Fast Break"]}
                            format_dict.update({k: "{:.1%}" for k in ["eFG%", "TO%", "ORB%"]})
                            format_dict["FTR"] = "{:.3f}"

                    styler = perf_df.style.format(format_dict).map(
                        lambda x: 'color: #27ae60; font-weight: bold;' if x == "W" else ('color: #c0392b; font-weight: bold;' if x == "L" else ''),
                        subset=['Outcome'],
                    )

                    if analysis_type == "net_points":
                        if perf_df['Total NP'].min() != perf_df['Total NP'].max():
                            styler = styler.background_gradient(subset=['Total NP'], cmap=custom_bluered, vmin=-15, vmax=15)
                    else:
                        if view_type == "Net Impact":
                            cols_to_grade = ['Pts off TO', '2nd Chance', 'Fast Break']
                            for col in cols_to_grade:
                                if perf_df[col].min() != perf_df[col].max():
                                    styler = styler.background_gradient(subset=[col], cmap=custom_bluered, vmin=-15, vmax=15)
                        else:
                            cols_to_grade = ['Pts off TO', '2nd Chance', 'Fast Break']
                            for col in cols_to_grade:
                                if perf_df[col].min() != perf_df[col].max():
                                    styler = styler.background_gradient(subset=[col], cmap=custom_wred, vmin=0, vmax=30)

                    dynamic_height_team = (len(perf_df) * 36) + 45
                    col_config_team = {
                        "Opp_Logo": st.column_config.ImageColumn(col_label("Opp_Logo"), width="small"),
                        "Round": st.column_config.TextColumn(col_label("Round"), width="small"),
                        "Matchup": st.column_config.TextColumn(col_label("Matchup"), width="medium"),
                    }
                    for col in cols_visible:
                        if col not in ["Round", "Opp_Logo", "Matchup"]:
                            col_config_team[col] = st.column_config.NumberColumn(col_label(col), width="small")

                    st.dataframe(styler, use_container_width=False, hide_index=True, height=dynamic_height_team, column_order=cols_visible, column_config=col_config_team)
                    render_section_footer("footer_perf_team", lg_effic=f"{lg_effic:.2f}", lg_orb=f"{lg_orb_pct:.1%}")

                with tab_player_view:
                    if analysis_type == "net_points":
                        df_ind_agg = load_individual_aggregate(target_team, league, season, sel_phase, avg_mode=avg_mode)
                    else:
                        df_ind_agg = load_aggregated_classic_individual_data(target_team, league, season, sel_phase, avg_mode=avg_mode)

                    player_list = []
                    if df_ind_agg is not None and not df_ind_agg.empty:
                        agg_p_col = next((c for c in df_ind_agg.columns if c.upper() == 'PLAYER'), 'Player')
                        def clean_p_name(txt): return re.sub(r'^\d+[\s\.\-]*', '', str(txt).strip())
                        player_list = sorted(list(set([
                            clean_p_name(p) for p in df_ind_agg[agg_p_col].unique()
                            if not any(x in str(p).upper() for x in ['TEAM', 'TOTAL', 'EQUIP', 'ENTRENADOR'])
                        ])))

                    if not player_list:
                        dynamic_players = set()
                        for _, row in df_filtered.iterrows():
                            df_game_ind = (
                                load_single_game_individual(row['path'], target_team)
                                if analysis_type == "net_points"
                                else load_single_game_classic_individual(row['path'], target_team)
                            )
                            if df_game_ind is not None and not df_game_ind.empty:
                                p_col = next((c for c in df_game_ind.columns if c.upper() == 'PLAYER'), 'Player')
                                for p in df_game_ind[p_col].unique():
                                    p_str = str(p).upper().strip()
                                    clean_name = re.sub(r'^\d+[\s\.\-]*', '', p_str)
                                    if clean_name and not any(x in clean_name for x in ['TOTAL', 'TEAM', 'EQUIP', 'ENTRENADOR']):
                                        dynamic_players.add(clean_name)
                        player_list = sorted(list(dynamic_players))

                    if player_list:
                        col_sel, col_view = st.columns([1, 3])
                        with col_sel:
                            selected_player = st.selectbox(t("select_player"), player_list, key=f"p_sel_{target_team}_{sel_phase}")
                        with col_view:
                            if analysis_type == "net_points":
                                player_view_type = st.radio(
                                    t("analysis_perspective"),
                                    ["Net Impact", "Offensive Impact", "Defensive Impact"],
                                    horizontal=True,
                                    format_func=lambda x: {"Net Impact": t("persp_net"), "Offensive Impact": t("persp_off"), "Defensive Impact": t("persp_def")}[x],
                                    key=f"p_view_{target_team}",
                                )

                        cb_col1, cb_col2 = st.columns(2)
                        with cb_col1:
                            expand_off_def_perf = st.checkbox(t("show_off_def"), value=False, key=f"cb_offdef_perf_{target_team}_{sel_phase}") if analysis_type == "net_points" else False
                        with cb_col2:
                            expand_shoot_perf = st.checkbox(t("show_shoot_split"), value=False, key=f"cb_shoot_perf_{target_team}_{sel_phase}")

                        def is_player_match(n_in_game, n_target):
                            if not n_in_game or not n_target: return False
                            def sn(txt):
                                clean = clean_player_name(txt)
                                return re.sub(r'[\s\.]+', '', normalize_str(clean))
                            return sn(n_in_game) == sn(n_target)

                        player_perf_data = []
                        for _, row in df_filtered.sort_values('chrono_sort').iterrows():
                            df_game_ind = (
                                load_single_game_individual(row['path'], target_team)
                                if analysis_type == "net_points"
                                else load_single_game_classic_individual(row['path'], target_team)
                            )
                            if df_game_ind is not None and not df_game_ind.empty:
                                g_p_col = next((c for c in df_game_ind.columns if c.upper() == 'PLAYER'), None)
                                if g_p_col:
                                    match_mask = [is_player_match(name, selected_player) for name in df_game_ind[g_p_col]]
                                    p_game_row = df_game_ind[match_mask]
                                    if not p_game_row.empty:
                                        p_stats = p_game_row.iloc[0].to_dict()
                                        res_tag = t("res_win")[0] if row['is_win'] else t("res_loss")[0]
                                        p_stats['Round'], p_stats['Opp_Logo'], p_stats['Matchup'] = row['round'], get_team_icon(row['opponent'], league), f"{res_tag} {row['opponent']}"
                                        player_perf_data.append(p_stats)

                        player_df = pd.DataFrame(player_perf_data)

                        if player_df.empty:
                            st.warning(t("no_player_game_data", player=selected_player))
                        else:
                            p_cols = ["Round", "Opp_Logo", "Matchup"]

                            if analysis_type == "net_points":
                                prefix = {"Net Impact": "Net_", "Offensive Impact": "Off_", "Defensive Impact": "Def_"}[player_view_type]
                                main_np_col = "Total_NP" if player_view_type == "Net Impact" else f"{prefix}NP"
                                p_numeric = []

                                if main_np_col in player_df.columns:
                                    p_numeric.append(main_np_col)

                                for f in ["Shooting", "TOV", "ORB", "FT"]:
                                    col_name = f"{prefix}{f}"
                                    if col_name in player_df.columns:
                                        p_numeric.append(col_name)

                                exp_off = st.session_state.get(f"cb_offdef_perf_{target_team}_{sel_phase}", False)
                                exp_shoot = st.session_state.get(f"cb_shoot_perf_{target_team}_{sel_phase}", False)

                                if exp_off:
                                    for np_col in ["Off_NP", "Def_NP"]:
                                        if np_col in player_df.columns and np_col not in p_numeric:
                                            p_numeric.append(np_col)
                                    for f in ["Shooting", "TOV", "ORB", "FT"]:
                                        if f"Off_{f}" in player_df.columns and f"Off_{f}" not in p_numeric: p_numeric.append(f"Off_{f}")
                                        if f"Def_{f}" in player_df.columns and f"Def_{f}" not in p_numeric: p_numeric.append(f"Def_{f}")

                                if exp_shoot:
                                    for shot in ['Off_2P', 'Off_3P', 'Def_2P', 'Def_3P']:
                                        if shot in player_df.columns and shot not in p_numeric: p_numeric.append(shot)
                            else:
                                p_numeric = ["PTS", "USG%", "eFG%", "TO%", "OR%", "DR%", "FTR", "Pts_off_TO", "2nd_Chance", "Fast_Break"]
                                exp_shoot = st.session_state.get(f"cb_shoot_perf_{target_team}_{sel_phase}", False)
                                if exp_shoot:
                                    for shot in ['F2M', 'F2A', 'F3M', 'F3A']:
                                        if shot in player_df.columns and shot not in p_numeric: p_numeric.append(shot)

                            p_cols += [c for c in p_numeric if c in player_df.columns]

                            focus_col, _ = st.columns([1, 3])
                            with focus_col:
                                p_focus = st.selectbox(t("highlight_trend"), p_numeric, format_func=col_label, key=f"focus_p_{target_team}_{selected_player}")

                            def get_col_format(col_name):
                                if '%' in col_name: return "{:.1%}"
                                if col_name == 'FTR': return "{:.3f}"
                                if col_name in ['F2M', 'F2A', 'F3M', 'F3A']: return "{:.0f}"
                                if analysis_type == "classic": return "{:.2f}"
                                return "{:+.2f}"

                            p_format = {k: get_col_format(k) for k in p_numeric}
                            styler_p = player_df[p_cols].style.format(p_format)

                            for col in [c for c in p_numeric if c in player_df.columns]:
                                styler_p = styler_p.map(
                                    lambda x, c=col: highlight_scouting_outliers(x, c, p_focus, is_large_sample=False),
                                    subset=[col],
                                )

                                if col == p_focus:
                                    if player_df[col].min() != player_df[col].max():
                                        if 'TO%' in col: cmap = custom_redblue
                                        elif any(x in col for x in ['PTS', 'USG%', 'Pts_off_TO', '2nd_Chance', 'Fast_Break', 'F2M', 'F2A', 'F3M', 'F3A']):
                                            cmap = custom_wred
                                        else: cmap = custom_bluered

                                        styler_p = styler_p.background_gradient(subset=[col], cmap=cmap)

                            dynamic_height_p = (len(player_df) * 36) + 45
                            col_config_p = {
                                "Opp_Logo": st.column_config.ImageColumn(col_label("Opp_Logo"), width="small"),
                                "Round": st.column_config.TextColumn(col_label("Round"), width="small"),
                                "Matchup": st.column_config.TextColumn(col_label("Matchup"), width="medium"),
                            }
                            for c in p_numeric:
                                col_config_p[c] = st.column_config.NumberColumn(col_label(c), width="small")
                            st.dataframe(styler_p, use_container_width=False, hide_index=True, height=dynamic_height_p, column_config=col_config_p)
                            render_section_footer(
                                "footer_perf_player",
                                np_hi="+3.00", np_lo="-2.00", def_hi="+1.00", def_lo="-1.00",
                                usg_hi="30%", usg_lo="12%", efg_m="15%", to_m="8%",
                            )
                    else:
                        st.warning(t("no_player_logs"))

elif mode == "standings":
    phases_in_index = sorted(df_season['phase'].unique())
    phase_options = ["Overall Season"] + phases_in_index
    selected_phase = sidebar_filters.selectbox(
        t("phase_group"),
        phase_options,
        format_func=lambda x: t("overall_season") if x == "Overall Season" else x,
        key="standings_phase",
    )
    phase_disp = t("overall_season") if selected_phase == "Overall Season" else selected_phase

    st.subheader(f"{league} {season} - {phase_disp}")

    view_type = st.radio(
        t("metric_view"),
        ["Net Impact", "Offensive Impact", "Defensive Impact"],
        horizontal=True,
        format_func=lambda x: {"Net Impact": t("persp_net"), "Offensive Impact": t("persp_off"), "Defensive Impact": t("persp_def")}[x],
    )
    st.info(t("standings_toggle_note"))
    st.markdown("---")

    if selected_phase == "Overall Season":
        teams_to_analyze = sorted(list(set(df_season['t1'].unique()) | set(df_season['t2'].unique())))
    else:
        df_ph = df_season[df_season['phase'] == selected_phase]
        teams_to_analyze = sorted(list(set(df_ph['t1'].unique()) | set(df_ph['t2'].unique())))

    tab_standings_team, tab_standings_players = st.tabs([t("tab_team_standings"), t("tab_player_leaderboard")])

    with tab_standings_team:
        def to_per_100_standings(stats):
            if not stats: return stats
            fga = stats.get('f2a', 0) + stats.get('f3a', 0)
            poss = fga + 0.44 * stats.get('fta', 0) - stats.get('orb', 0) + stats.get('tov', 0)
            mult = 100 / poss if poss > 0 else 1
            res = stats.copy()
            for k in ['pts_off_to', 'pts_2nd_ch', 'pts_fb']:
                res[k] = res.get(k, 0) * mult
            return res

        def calc_shooting_splits(data, lg_effic, lg_orb_pct):
            f2m, f2a = clean_num(data.get('f2m', 0)), clean_num(data.get('f2a', 0))
            f3m, f3a = clean_num(data.get('f3m', 0)), clean_num(data.get('f3a', 0))

            pts_2p = f2m * 2
            fgx_2p = f2a - f2m
            net_2p = pts_2p - (f2m * lg_effic) - ((1 - lg_orb_pct) * fgx_2p * lg_effic)

            pts_3p = f3m * 3
            fgx_3p = f3a - f3m
            net_3p = pts_3p - (f3m * lg_effic) - ((1 - lg_orb_pct) * fgx_3p * lg_effic)

            return {"2P": net_2p, "3P": net_3p}

        expand_shooting_standings = False
        if analysis_type == "net_points":
            expand_shooting_standings = st.checkbox(t("show_shoot_split"), value=False, key="standings_shoot_split_cb")
            st.caption(t("standings_net_caption"))
        elif analysis_type == "classic":
            st.caption(t("standings_classic_caption"))

        league_results = []
        with st.spinner(t("calc_standings")):
            for team in teams_to_analyze:
                if selected_phase == "Overall Season":
                    t_off = get_per_game_volumes(team, league, season, "TOTAL")
                    t_def = get_per_game_volumes(team, league, season, "Rival")
                else:
                    t_off = get_per_game_volumes_by_phase(team, league, season, selected_phase, "TOTAL")
                    t_def = get_per_game_volumes_by_phase(team, league, season, selected_phase, "Rival")

                if t_off['pts'] == 0: continue

                t_off_adj = to_per_100_standings(t_off)
                t_def_adj = to_per_100_standings(t_def)

                entry = {"Team_Logo": get_team_icon(team, league), "Team": team}

                if analysis_type == "net_points":
                    lg_raw = calc_raw_factors(lg_data, lg_data['drb'], lg_effic, lg_orb_pct)
                    t_off_raw = calc_raw_factors(t_off, t_def['drb'], lg_effic, lg_orb_pct)
                    t_def_raw = calc_raw_factors(t_def, t_off['drb'], lg_effic, lg_orb_pct)

                    off_i = {k: (t_off_raw[k] - lg_raw[k]) for k in lg_raw}
                    def_i = {k: (lg_raw[k] - t_def_raw[k]) for k in lg_raw}
                    net_i = {k: off_i[k] + def_i[k] for k in lg_raw}

                    disp = off_i if view_type == "Offensive Impact" else (def_i if view_type == "Defensive Impact" else net_i)
                    entry.update({
                        "Net Points": sum(disp.values()), "Shooting": disp['Shooting'], "Turnovers": disp['Turnovers'],
                        "Rebounding": disp['Rebounding'], "Free Throws": disp['Free Throws'],
                    })

                    lg_splits = calc_shooting_splits(lg_data, lg_effic, lg_orb_pct)
                    t_off_splits = calc_shooting_splits(t_off, lg_effic, lg_orb_pct)
                    t_def_splits = calc_shooting_splits(t_def, lg_effic, lg_orb_pct)

                    off_s = {k: (t_off_splits[k] - lg_splits[k]) for k in lg_splits}
                    def_s = {k: (lg_splits[k] - t_def_splits[k]) for k in lg_splits}
                    net_s = {k: off_s[k] + def_s[k] for k in lg_splits}

                    disp_s = off_s if view_type == "Offensive Impact" else (def_s if view_type == "Defensive Impact" else net_s)
                    entry.update({"2P": disp_s["2P"], "3P": disp_s["3P"]})
                else:
                    p_off = get_4f_percentages(t_off, t_def)
                    p_def = get_4f_percentages(t_def, t_off)

                    if view_type == "Offensive Impact":
                        entry.update({"Pts off TO": t_off_adj['pts_off_to'], "2nd Chance": t_off_adj['pts_2nd_ch'], "Fast Break": t_off_adj['pts_fb']})
                        entry.update(p_off)
                    elif view_type == "Defensive Impact":
                        entry.update({"Pts off TO": t_def_adj['pts_off_to'], "2nd Chance": t_def_adj['pts_2nd_ch'], "Fast Break": t_def_adj['pts_fb']})
                        p_def_labeled = {f"Opp {k}": v for k, v in p_def.items()}
                        entry.update(p_def_labeled)
                    else:
                        entry.update({
                            "Pts off TO": t_off_adj['pts_off_to'] - t_def_adj['pts_off_to'],
                            "2nd Chance": t_off_adj['pts_2nd_ch'] - t_def_adj['pts_2nd_ch'],
                            "Fast Break": t_off_adj['pts_fb'] - t_def_adj['pts_fb'],
                        })
                        p_net = {f"Δ{k}": p_off[k] - p_def[k] for k in p_off}
                        entry.update(p_net)
                league_results.append(entry)

        if not league_results:
            st.error(t("no_data_for", phase=phase_disp))
        else:
            standings_df = pd.DataFrame(league_results)

            if analysis_type == "net_points":
                if expand_shooting_standings:
                    rank_cols = ["Net Points", "Shooting", "2P", "3P", "Turnovers", "Rebounding", "Free Throws"]
                else:
                    rank_cols = ["Net Points", "Shooting", "Turnovers", "Rebounding", "Free Throws"]
            else:
                if view_type == "Net Impact":
                    rank_cols = ["Pts off TO", "2nd Chance", "Fast Break", "ΔeFG%", "ΔTO%", "ΔORB%", "ΔFTR"]
                elif view_type == "Offensive Impact":
                    rank_cols = ["Pts off TO", "2nd Chance", "Fast Break", "eFG%", "TO%", "ORB%", "FTR"]
                else:
                    rank_cols = ["Pts off TO", "2nd Chance", "Fast Break", "Opp eFG%", "Opp TO%", "Opp ORB%", "Opp FTR"]

            available_ranks = [c for c in rank_cols if c in standings_df.columns]

            rank_c1, rank_c2 = st.columns([1, 3])
            with rank_c1:
                chosen_team_rank = st.selectbox(t("rank_teams_by"), available_ranks, format_func=col_label, key="team_rank_sel")

            is_ascending = False
            if chosen_team_rank in ["TO%", "ΔTO%"] and view_type in ["Offensive Impact", "Net Impact"]:
                is_ascending = True
            if view_type == "Defensive Impact" and any(x in chosen_team_rank for x in ["Pts", "2nd Chance", "Fast Break", "Opp eFG%", "Opp ORB%", "Opp FTR"]):
                is_ascending = True

            standings_df = standings_df.sort_values(by=chosen_team_rank, ascending=is_ascending).copy()

            if "Pos" in standings_df.columns:
                standings_df = standings_df.drop(columns=["Pos"])
            standings_df.insert(0, "Pos", range(1, len(standings_df) + 1))

            if analysis_type == "net_points":
                if expand_shooting_standings:
                    cols_visible = ["Pos", "Team_Logo", "Team", "Net Points", "Shooting", "2P", "3P", "Turnovers", "Rebounding", "Free Throws"]
                    format_dict = {k: "{:+.2f}" for k in ["Net Points", "Shooting", "2P", "3P", "Turnovers", "Rebounding", "Free Throws"]}
                    grad_cols = ["Net Points", "Shooting", "2P", "3P", "Turnovers", "Rebounding", "Free Throws"]
                else:
                    cols_visible = ["Pos", "Team_Logo", "Team", "Net Points", "Shooting", "Turnovers", "Rebounding", "Free Throws"]
                    format_dict = {k: "{:+.2f}" for k in ["Net Points", "Shooting", "Turnovers", "Rebounding", "Free Throws"]}
                    grad_cols = ["Net Points", "Shooting", "Turnovers", "Rebounding", "Free Throws"]
            else:
                if view_type == "Net Impact":
                    cols_visible = ["Pos", "Team_Logo", "Team", "Pts off TO", "2nd Chance", "Fast Break", "ΔeFG%", "ΔTO%", "ΔORB%", "ΔFTR"]
                    format_dict = {
                        "Pts off TO": "{:+.2f}", "2nd Chance": "{:+.2f}", "Fast Break": "{:+.2f}",
                        "ΔeFG%": "{:+.1%}", "ΔTO%": "{:+.1%}", "ΔORB%": "{:+.1%}", "ΔFTR": "{:+.3f}",
                    }
                    grad_cols = ["Pts off TO", "2nd Chance", "Fast Break", "ΔeFG%", "ΔTO%", "ΔORB%", "ΔFTR"]
                elif view_type == "Offensive Impact":
                    cols_visible = ["Pos", "Team_Logo", "Team", "Pts off TO", "2nd Chance", "Fast Break", "eFG%", "TO%", "ORB%", "FTR"]
                    format_dict = {
                        "Pts off TO": "{:.2f}", "2nd Chance": "{:.2f}", "Fast Break": "{:.2f}",
                        "eFG%": "{:.1%}", "TO%": "{:.1%}", "ORB%": "{:.1%}", "FTR": "{:.3f}",
                    }
                    grad_cols = ["Pts off TO", "2nd Chance", "Fast Break", "eFG%", "TO%", "ORB%", "FTR"]
                else:
                    cols_visible = ["Pos", "Team_Logo", "Team", "Pts off TO", "2nd Chance", "Fast Break", "Opp eFG%", "Opp TO%", "Opp ORB%", "Opp FTR"]
                    format_dict = {
                        "Pts off TO": "{:.2f}", "2nd Chance": "{:.2f}", "Fast Break": "{:.2f}",
                        "Opp eFG%": "{:.1%}", "Opp TO%": "{:.1%}", "Opp ORB%": "{:.1%}", "Opp FTR": "{:.3f}",
                    }
                    grad_cols = ["Pts off TO", "2nd Chance", "Fast Break", "Opp eFG%", "Opp TO%", "Opp ORB%", "Opp FTR"]

            format_dict["Pos"] = "{:.0f}"

            styler = standings_df[cols_visible].style.format(format_dict)

            for col in grad_cols:
                if col == chosen_team_rank:
                    is_delta = (
                        col.startswith("Δ")
                        or col in ["Net Points", "Shooting", "2P", "3P", "Turnovers", "Rebounding", "Free Throws"]
                        or (view_type == "Net Impact" and col in ["Pts off TO", "2nd Chance", "Fast Break"])
                    )

                    if is_delta:
                        v_max = standings_df[col].abs().max()
                        v_max = max(v_max, 0.01)
                        vmin, vmax = -v_max, v_max
                        cmap = custom_redblue if col in ["TO%", "ΔTO%"] else custom_bluered
                    else:
                        vmin, vmax = standings_df[col].min(), standings_df[col].max()
                        if pd.isna(vmin) or pd.isna(vmax) or vmin >= vmax:
                            vmin, vmax = -0.01, 0.01
                        cmap = custom_redblue if col in ["TO%", "Opp TO%"] else custom_bluered

                    styler = styler.background_gradient(cmap=cmap, subset=[col], vmin=vmin, vmax=vmax)

            dynamic_height_standings = (len(standings_df) * 36) + 45
            col_config_standings = {
                "Team_Logo": st.column_config.ImageColumn(" ", width="small"),
                "Pos": st.column_config.NumberColumn(col_label("Pos"), width="small"),
                "Team": st.column_config.TextColumn(col_label("Team"), width="medium"),
            }
            for col in cols_visible:
                if col not in ["Pos", "Team_Logo", "Team"]:
                    col_config_standings[col] = st.column_config.NumberColumn(col_label(col), width="small")

            standings_tbl_key = "tbl_team_standings"
            last_team_sel_key = "last_sel_team_standings"
            try:
                event_t = st.dataframe(
                    styler,
                    use_container_width=False,
                    height=dynamic_height_standings,
                    hide_index=True,
                    column_order=cols_visible,
                    column_config=col_config_standings,
                    on_select="rerun",
                    selection_mode="single-row",
                    key=standings_tbl_key,
                )
                sel_rows_t = event_t.selection.rows if (event_t and hasattr(event_t, "selection")) else []
                if not sel_rows_t:
                    st.session_state[last_team_sel_key] = []
                elif sel_rows_t != st.session_state.get(last_team_sel_key, []):
                    sel_idx_t = sel_rows_t[0]
                    if 0 <= sel_idx_t < len(standings_df):
                        clicked_team = str(standings_df.iloc[sel_idx_t]["Team"]).strip()
                        st.session_state[last_team_sel_key] = list(sel_rows_t)
                        st.session_state["tc_team"] = clicked_team
                        st.session_state["tc_return_mode"] = "standings"
                        st.session_state["pending_mode"] = "team_card"
                        st.rerun()
            except TypeError:
                st.dataframe(
                    styler,
                    use_container_width=False,
                    height=dynamic_height_standings,
                    hide_index=True,
                    column_order=cols_visible,
                    column_config=col_config_standings,
                )
            render_section_footer("footer_standings_team", lg_effic=f"{lg_effic:.2f}", lg_orb=f"{lg_orb_pct:.1%}")

    with tab_standings_players:
        col_ctrl_l1, col_ctrl_l2, col_ctrl_l3 = st.columns([1, 1, 1])
        with col_ctrl_l1:
            exp_ld_offdef = st.checkbox(t("show_off_def"), value=False, key="cb_offdef_ld")
        with col_ctrl_l2:
            exp_ld_shoot = st.checkbox(t("show_shoot_split"), value=False, key="cb_shoot_ld")
        with col_ctrl_l3:
            min_gp_ld = st.number_input(t("min_gp_input"), min_value=1, value=5, step=1, key="gp_filter_ld")

        st.info(t("min_gp_note", min_gp=min_gp_ld))
        st.markdown("---")

        with st.spinner(t("gathering_players")):
            if analysis_type == "net_points":
                df_league_players = get_league_player_leaderboard(league, season, selected_phase, avg_mode)
            else:
                df_league_players = get_league_player_leaderboard_classic_v4(league, season, selected_phase, avg_mode)

            if df_league_players is not None and not df_league_players.empty:
                df_league_players = df_league_players[df_league_players['Team_Name'].isin(teams_to_analyze)]

                gp_col = next((c for c in df_league_players.columns if c.upper() == 'GP'), 'GP')
                if gp_col in df_league_players.columns:
                    df_league_players[gp_col] = pd.to_numeric(df_league_players[gp_col], errors='coerce').fillna(0)
                    df_league_players = df_league_players[df_league_players[gp_col] >= min_gp_ld]

            if df_league_players is None or df_league_players.empty:
                st.warning(t("no_players_min_gp", min_gp=min_gp_ld))
            else:
                if analysis_type == "net_points":
                    sort_col = 'Total_NP'
                    title_prefix = t("lb_title_net")
                else:
                    sort_col = 'PTS'
                    title_prefix = t("lb_title_classic")

                if sort_col not in df_league_players.columns:
                    numeric_cols = df_league_players.select_dtypes(include=['number']).columns
                    sort_col = numeric_cols[0] if not numeric_cols.empty else df_league_players.columns[0]

                df_leaderboard = df_league_players.sort_values(sort_col, ascending=False).head(100).copy()
                df_leaderboard['Team_Logo'] = df_leaderboard['Team_Name'].apply(lambda tm: get_team_icon(tm, league))

                st.markdown(f"### {title_prefix} ({phase_disp})")
                display_player_table(df_leaderboard, "League Leaderboard", exp_ld_offdef, exp_ld_shoot, is_large_sample=True)
                render_section_footer(
                    "footer_standings_players",
                    np_hi="+1.50", np_lo="-1.00", def_hi="+0.50", def_lo="-0.50",
                    usg_hi="25%", usg_lo="15%", efg_m="8%", to_m="5%",
                )
elif mode == "player_card":
    ret_mode = st.session_state.get("pc_return_mode")
    if ret_mode and ret_mode != "player_card":
        back_lbl = {"CA": "← Tornar a la taula", "ES": "← Volver a la tabla", "EN": "← Back to table"}.get(
            st.session_state.get("lang", "CA"), "← Back"
        )
        if st.button(back_lbl, key="pc_back_btn"):
            st.session_state["pending_mode"] = st.session_state.pop("pc_return_mode")
            st.query_params.clear()
            st.rerun()

    with st.spinner(t("gathering_players")):
        teams_in_lg = get_teams_in_league(league, season)
        df_lg_c = get_league_player_leaderboard_classic_v4(league, season, "Overall Season", "Scouting (Player GP)")
        df_lg_n = get_league_player_leaderboard(league, season, "Overall Season", "Scouting (Player GP)")


    render_player_card(
        league=league,
        season=season,
        teams_list=teams_in_lg,
        df_league_classic=df_lg_c,
        df_league_net=df_lg_n,
        get_team_icon_fn=get_team_icon,
        robust_match_fn=robust_player_match,
        lg_effic=lg_effic,
        lg_orb_pct=lg_orb_pct,
        get_player_prev5_fn=get_player_prev5_stats,
        get_filtered_player_fn=get_filtered_player_card_data,
    )
elif mode == "team_card":
    ret_mode_t = st.session_state.get("tc_return_mode")
    if ret_mode_t and ret_mode_t != "team_card":
        back_lbl_t = {"CA": "← Tornar a la taula", "ES": "← Volver a la tabla", "EN": "← Back to table"}.get(
            st.session_state.get("lang", "CA"), "← Back"
        )
        if st.button(back_lbl_t, key="tc_back_btn"):
            st.session_state["pending_mode"] = st.session_state.pop("tc_return_mode")
            st.query_params.clear()
            st.rerun()

    with st.spinner(t("calc_standings")):
        teams_in_lg = get_teams_in_league(league, season)
        df_teams_sum = get_all_teams_card_summary(league, season)
        df_lg_c = get_league_player_leaderboard_classic_v4(league, season, "Overall Season", "Scouting (Player GP)")
        df_lg_n = get_league_player_leaderboard(league, season, "Overall Season", "Scouting (Player GP)")
        def_zones_map = get_all_teams_def_zones(league, season)

    render_team_card(
        league=league,
        season=season,
        teams_list=teams_in_lg,
        df_teams_summary=df_teams_sum,
        df_league_classic=df_lg_c,
        df_league_net=df_lg_n,
        get_team_icon_fn=get_team_icon,
        robust_match_fn=robust_player_match,
        get_team_prev5_fn=get_team_prev5_stats,
        lg_effic=lg_effic,
        lg_orb_pct=lg_orb_pct,
        team_def_zones=def_zones_map,
        get_player_prev5_fn=get_player_prev5_stats,
        get_filtered_team_fn=get_filtered_team_card_data,
    )
# --- 5. MODE: GAMES BOXSCORES (Single Game) ---
else:
    df_f = df_league[df_league['season'] == season].copy()
    phase_options = sorted(df_f['phase'].unique())
    phase = sidebar_filters.selectbox(t("phase_group"), phase_options, key="phase_sel")
    df_f = df_f[df_f['phase'] == phase].copy()

    round_val = sidebar_filters.selectbox(t("round_label"), sorted(df_f['round'].unique()), key="round_sel")
    df_f = df_f[df_f['round'] == round_val].copy()

    df_f['display'] = df_f.apply(
        lambda x: f"{x['round']} | {x['t1']} ({x['pts1']}) {t('vs_prefix')} {x['t2']} ({x['pts2']})",
        axis=1,
    )
    game_display = sidebar_filters.selectbox(t("game_label"), df_f['display'].unique(), key="game_sel")
    game_record = df_f[df_f['display'] == game_display].iloc[0]

    g_path = str(game_record['path']).replace('\\', '/')
    g = get_raw_game_data_custom(g_path)
    if not g:
        st.warning(t("game_load_err", path=g_path))
        st.stop()

    t1, t2 = g['t1_name'], g['t2_name']
    t1_off, t2_off = g['t1_stats'], g['t2_stats']

    i1_tot = calc_raw_factors(t1_off, t2_off['drb'], lg_effic, lg_orb_pct)
    i2_tot = calc_raw_factors(t2_off, t1_off['drb'], lg_effic, lg_orb_pct)
    i1_raw, i2_raw = (i1_tot, i1_tot), (i2_tot, i2_tot)

    g_rnd = game_record['round']
    g_pts1 = game_record['pts1']
    g_pts2 = game_record['pts2']
    header_title = f"{t('boxscore_title')}: {g_rnd} - {t1} ({g_pts1}) {t('vs_prefix')} {t2} ({g_pts2})"

# --- DISPLAY ---
if mode in ["season_agg", "h2h", "boxscores"]:

    t1_icon = get_team_icon(t1, league)
    t2_icon = get_team_icon(t2, league)

    icon1_img = f'<img src="{t1_icon}" style="max-height: 80px; width: auto;">' if t1_icon else ""
    icon2_img = f'<img src="{t2_icon}" style="max-height: 80px; width: auto;">' if t2_icon else ""

    header_html = f"""
    <div style="display: flex; align-items: center; justify-content: space-between; width: 100%; margin-bottom: 10px;">
        <div style="flex: 1; text-align: left; min-width: 100px;">{icon1_img}</div>
        <div style="flex: 3; text-align: center;">
            <h1 style="margin: 0; font-size: 1.5rem; line-height: 1.2;">{header_title}</h1>
        </div>
        <div style="flex: 1; text-align: right; min-width: 100px;">{icon2_img}</div>
    </div>
    <hr style="margin-top: 5px; margin-bottom: 25px; border: 0; border-top: 1px solid #eee;">
    """
    st.markdown(header_html, unsafe_allow_html=True)
    if mode == "season_agg":
        gp1_agg = int(t1_off.get("gp", 0))
        if 0 < gp1_agg < 5:
            st.warning(f"**{t1}:** " + t("flt_low_sample_warn", gp=gp1_agg))
        if t2 != "League Average":
            gp2_agg = int(t2_off.get("gp", 0))
            if 0 < gp2_agg < 5:
                st.warning(f"**{t2}:** " + t("flt_low_sample_warn", gp=gp2_agg))

    if mode == "h2h":
        mask_h2h = (
            (df_index['league'] == league)
            & (df_index['season'] == season)
            & (
                ((df_index['t1'] == t1) & (df_index['t2'] == t2))
                | ((df_index['t1'] == t2) & (df_index['t2'] == t1))
            )
        )
        h2h_games_list = df_index[mask_h2h].sort_values('round')

        if not h2h_games_list.empty:
            game_strings = []
            for _, row in h2h_games_list.iterrows():
                game_strings.append(f"**{row['round']}**: {row['t1']} {row['pts1']}-{row['pts2']} {row['t2']}")

            with st.container():
                st.markdown(t("games_in_h2h"))
                st.write(" • " + " | ".join(game_strings))
                st.markdown("---")

    nav_opts = ["Team Comparison", "Player Impact", "Rotations"] if mode in ["boxscores", "season_agg"] else ["Team Comparison", "Player Impact"]
    if st.session_state.get("main_scouting_navigation") not in nav_opts:
        st.session_state["main_scouting_navigation"] = "Team Comparison"

    active_tab = st.radio(
        t("view_perspective"),
        nav_opts,
        horizontal=True,
        format_func=lambda x: {
            "Team Comparison": t("tab_team_comp"),
            "Player Impact": t("tab_player_impact"),
            "Rotations": t("tab_rotations"),
        }[x],
        key="main_scouting_navigation",
    )

    if active_tab == "Team Comparison":
        if analysis_type == "net_points":
            if mode in ["h2h", "boxscores"]:
                st.markdown(f"#### {t('matchup_bottom_line')}")
                t1_total_net = sum(i1_tot.values())
                t2_total_net = sum(i2_tot.values())
                diff = t1_total_net - t2_total_net
                winner = t1 if diff > 0 else t2
                winning_stats = i1_tot if diff > 0 else i2_tot
                best_factor = max(winning_stats, key=winning_stats.get)

                m_col1, m_col2, m_col3, m_col4 = st.columns(4)
                with m_col1: st.metric(label=t("total_edge", team=t1), value=f"{t1_total_net:+.2f} {t('pts_unit')}")
                with m_col2: st.metric(label=t("total_edge", team=t2), value=f"{t2_total_net:+.2f} {t('pts_unit')}")
                with m_col3: st.metric(label=t("overall_advantage"), value=f"{abs(diff):+.2f} {t('pts_unit')}", delta=winner)
                with m_col4: st.metric(label=t("key_driver"), value=t(f"factor_{best_factor}"))
                st.markdown("---")

            elif mode == "season_agg":
                if t2 == "League Average":
                    st.markdown(f"#### {t('team_vs_lg_baseline')}")
                    t1_total_net = sum(i1_tot.values())
                    best_factor = max(i1_tot, key=i1_tot.get)
                    worst_factor = min(i1_tot, key=i1_tot.get)

                    m_col1, m_col2, m_col3 = st.columns(3)
                    with m_col1: st.metric(label=t("net_impact_label", team=t1), value=f"{t1_total_net:+.2f} {t('pts_unit')}")
                    with m_col2: st.metric(label=t("strongest_area"), value=t(f"factor_{best_factor}"), delta=f"{i1_tot[best_factor]:+.2f}")
                    with m_col3: st.metric(label=t("biggest_liability"), value=t(f"factor_{worst_factor}"), delta=f"{i1_tot[worst_factor]:+.2f}")
                    st.markdown("---")
                else:
                    st.markdown(f"#### {t('season_long_edge')}")
                    t1_total_net = sum(i1_tot.values())
                    t2_total_net = sum(i2_tot.values())
                    diff = t1_total_net - t2_total_net
                    winner = t1 if diff > 0 else t2

                    diff_stats = {k: i1_tot[k] - i2_tot[k] for k in i1_tot}
                    best_driver = max(diff_stats, key=lambda k: abs(diff_stats[k]))

                    m_col1, m_col2, m_col3, m_col4 = st.columns(4)
                    with m_col1: st.metric(label=t("net_impact_label", team=t1), value=f"{t1_total_net:+.2f} {t('pts_unit')}")
                    with m_col2: st.metric(label=t("net_impact_label", team=t2), value=f"{t2_total_net:+.2f} {t('pts_unit')}")
                    with m_col3: st.metric(label=t("overall_advantage"), value=f"{abs(diff):+.2f} {t('pts_unit')}", delta=winner)
                    with m_col4: st.metric(label=t("key_difference"), value=t(f"factor_{best_driver}"))
                    st.markdown("---")
        else:
            if mode == "boxscores": s1_plot, s2_plot = g['t1_stats'], g['t2_stats']
            elif mode == "h2h": s1_plot, s2_plot = t1_h2h_avg, t2_h2h_avg
            else: s1_plot, s2_plot = t1_off, t2_off

            s1_adj = to_per_100(s1_plot)
            s2_adj = to_per_100(s2_plot)
            lg_adj = to_per_100(lg_data)

            if mode in ["h2h", "boxscores"]:
                st.markdown(f"#### {t('sit_edge_100')}")

                t1_sit_total = s1_adj.get('pts_off_to', 0) + s1_adj.get('pts_2nd_ch', 0) + s1_adj.get('pts_fb', 0)
                t2_sit_total = s2_adj.get('pts_off_to', 0) + s2_adj.get('pts_2nd_ch', 0) + s2_adj.get('pts_fb', 0)
                sit_diff = t1_sit_total - t2_sit_total
                sit_winner = t1 if sit_diff > 0 else t2

                m_col1, m_col2, m_col3 = st.columns(3)
                with m_col1: st.metric(label=t("sit_pts_100", team=t1), value=f"{t1_sit_total:.1f}")
                with m_col2: st.metric(label=t("sit_pts_100", team=t2), value=f"{t2_sit_total:.1f}")
                with m_col3: st.metric(label=t("sit_advantage"), value=f"{abs(sit_diff):+.1f} {t('pts_unit')}", delta=sit_winner)
                st.markdown("---")

            elif mode == "season_agg":
                st.markdown(f"#### {t('sit_profile_100')}")

                t1_sit_total = s1_adj.get('pts_off_to', 0) + s1_adj.get('pts_2nd_ch', 0) + s1_adj.get('pts_fb', 0)

                if t2 == "League Average":
                    lg_sit_total = lg_adj.get('pts_off_to', 0) + lg_adj.get('pts_2nd_ch', 0) + lg_adj.get('pts_fb', 0)

                    sit_diff = t1_sit_total - lg_sit_total
                    if sit_diff >= 4.0: tier_tag = t("tier_elite")
                    elif sit_diff >= 0: tier_tag = t("tier_above")
                    elif sit_diff >= -4.0: tier_tag = t("tier_below")
                    else: tier_tag = t("tier_bottom")

                    m_col1, m_col2 = st.columns(2)
                    with m_col1: st.metric(label=t("total_sit_100", team=t1), value=f"{t1_sit_total:.1f}")
                    with m_col2: st.metric(label=t("vs_lg_avg"), value=f"{sit_diff:+.1f}", delta=tier_tag)
                else:
                    t2_sit_total = s2_adj.get('pts_off_to', 0) + s2_adj.get('pts_2nd_ch', 0) + s2_adj.get('pts_fb', 0)
                    sit_diff = t1_sit_total - t2_sit_total
                    sit_winner = t1 if sit_diff > 0 else t2

                    m_col1, m_col2, m_col3 = st.columns(3)
                    with m_col1: st.metric(label=t("total_sit_100", team=t1), value=f"{t1_sit_total:.1f}")
                    with m_col2: st.metric(label=t("total_sit_100", team=t2), value=f"{t2_sit_total:.1f}")
                    with m_col3: st.metric(label=t("sit_advantage"), value=f"{abs(sit_diff):+.1f} {t('pts_unit')}", delta=sit_winner)
                st.markdown("---")

        with st.container(border=True):
            if analysis_type == "net_points":
                st.plotly_chart(plot_4f_comparison(i1_tot, i2_tot, t1, t2), use_container_width=True, key=f"chart_4f_final_{t1}_{t2}")
            else:
                st.plotly_chart(plot_situational_comparison(s1_adj, s2_adj, t1, t2, lg_adj), use_container_width=True, key=f"chart_sit_final_{t1}_{t2}")

                def style_gap(val, factor_name):
                    negative_is_good = ["TO%", "Opp eFG%", "Opp ORB%", "Opp FTR"]
                    if factor_name in negative_is_good:
                        color = "#6fa8dc" if val > 0 else "#e06666"
                    else:
                        color = "#e06666" if val > 0 else "#6fa8dc"
                    return f'color: {color}; font-weight: bold;' if abs(val) > 0.001 else ''

                t2_disp = f"{t2} (2)" if t1 == t2 else t2
                t2_header_label = t("league_average") if t2 == "League Average" else t2_disp

                def build_4f_styler(df, is_defense=False):
                    styler = df.style.format({t1: "{:.1%}", t2_disp: "{:.1%}", 'Gap': "{:+.1%}"})

                    ftr_idx = 'Opp FTR' if is_defense else 'FTR'
                    styler = styler.format(subset=pd.IndexSlice[[ftr_idx], ['Gap']], formatter="{:+.3f}")
                    styler = styler.format(subset=pd.IndexSlice[[ftr_idx], [t1, t2_disp]], formatter="{:.3f}")

                    styler = styler.apply(lambda x: [style_gap(v, x.name) for v in x], axis=1, subset=['Gap'])

                    if not is_defense:
                        styler = styler.background_gradient(cmap=custom_bluered, subset=pd.IndexSlice[['eFG%', 'ORB%', 'FTR'], ['Gap']], vmin=-0.05, vmax=0.05)
                        styler = styler.background_gradient(cmap=custom_redblue, subset=pd.IndexSlice[['TO%'], ['Gap']], vmin=-0.05, vmax=0.05)
                    else:
                        styler = styler.background_gradient(cmap=custom_redblue, subset=pd.IndexSlice[['Opp eFG%', 'Opp ORB%', 'Opp FTR'], ['Gap']], vmin=-0.05, vmax=0.05)
                        styler = styler.background_gradient(cmap=custom_bluered, subset=pd.IndexSlice[['Opp TO%'], ['Gap']], vmin=-0.05, vmax=0.05)

                    return styler

                col_cfg = {
                    "index": st.column_config.TextColumn(t("col_factor"), width="small"),
                    t1: st.column_config.NumberColumn(width="small"),
                    t2_disp: st.column_config.NumberColumn(label=t2_header_label, width="small"),
                    "Gap": st.column_config.NumberColumn(t("col_advantage"), width="small"),
                }

                if mode == "season_agg":
                    st.markdown(f"### {t('f4_season_profile')}")
                    c_off, c_def = st.columns(2)

                    p1_off = get_4f_percentages(t1_off, t1_def)
                    p2_off = get_4f_percentages(t2_off, t2_def)
                    df_off = pd.DataFrame([p1_off, p2_off], index=[t1, t2_disp]).T
                    df_off['Gap'] = df_off[t1] - df_off[t2_disp]

                    p1_def = get_4f_percentages(t1_def, t1_off)
                    p2_def = get_4f_percentages(t2_def, t2_off)
                    p1_def = {f"Opp {k}": v for k, v in p1_def.items()}
                    p2_def = {f"Opp {k}": v for k, v in p2_def.items()}
                    df_def = pd.DataFrame([p1_def, p2_def], index=[t1, t2_disp]).T
                    df_def['Gap'] = df_def[t1] - df_def[t2_disp]

                    with c_off:
                        st.markdown(f"**{t('off_identity')}**")
                        st.dataframe(build_4f_styler(df_off, False), use_container_width=True, height=175, column_config=col_cfg)
                    with c_def:
                        st.markdown(f"**{t('def_identity')}**")
                        st.dataframe(build_4f_styler(df_def, True), use_container_width=True, height=175, column_config=col_cfg)
                else:
                    st.markdown(f"### {t('f4_matchup_identity')}")

                    p1 = get_4f_percentages(s1_plot, s2_plot)
                    p2 = get_4f_percentages(s2_plot, s1_plot)

                    df_4f = pd.DataFrame([p1, p2], index=[t1, t2_disp]).T
                    df_4f['Gap'] = df_4f[t1] - df_4f[t2_disp]

                    c_left, c_mid, c_right = st.columns([1, 2, 1])
                    with c_mid:
                        st.dataframe(build_4f_styler(df_4f, False), use_container_width=True, height=175, column_config=col_cfg)
        if analysis_type == "net_points":
            render_section_footer("footer_team_net_points", lg_effic=f"{lg_effic:.2f}", lg_orb=f"{lg_orb_pct:.1%}")
        else:
            render_section_footer(
                "footer_team_classic",
                avg_efg=f"{avg_efg:.1%}", avg_to=f"{avg_to:.1%}", avg_ftr=f"{avg_ftr:.3f}",
            )
    elif active_tab == "Rotations" and mode == "boxscores":
        st.markdown("---")
        df_stints_game = load_single_game_stints(game_record["path"])
        render_rotations_view(
            df_stints=df_stints_game,
            t1=t1,
            t2=t2,
            pts1=g_pts1,
            pts2=g_pts2,
            league=league,
            season=season,
            round_label=g_rnd,
            get_team_icon_fn=get_team_icon,
            norm_fn=normalize_str,
        )
    elif active_tab == "Rotations" and mode == "season_agg":
        st.markdown("---")
        is_h2h_agg = (t2 != "League Average") and (t1 != t2)
        if is_h2h_agg:
            rot_team = st.radio(
                t("select_team_profile"),
                [t1, t2],
                horizontal=True,
                key=f"agg_rot_team_sel_{t1}_{t2}",
            )
        else:
            rot_team = t1

        cur_allowed = allowed_opps if "allowed_opps" in locals() else None
        df_agg_stints, n_stint_games, n_ot_games = get_filtered_team_stints(
            rot_team,
            league,
            season,
            allowed_opponents_tuple=cur_allowed,
            result_filter=sel_res_agg,
            venue_filter=sel_ven_agg,
        )
        df_agg_lineups = get_filtered_team_lineups(
            rot_team,
            league,
            season,
            allowed_opponents_tuple=cur_allowed,
            result_filter=sel_res_agg,
            venue_filter=sel_ven_agg,
        )
        render_aggregated_rotations_view(
            df_stints=df_agg_stints,
            n_games=n_stint_games,
            n_ot_games=n_ot_games,
            team_name=rot_team,
            league=league,
            season=season,
            filter_label=filter_suffix.strip(),
            get_team_icon_fn=get_team_icon,
            df_lineups=df_agg_lineups,
        )
    elif active_tab == "Player Impact":
        st.markdown("---")

        min_gp_filter = 1
        if mode in ["season_agg", "h2h"]:
            if mode == "season_agg":
                max_gp_possible = int(t1_off.get('gp', 1))
            else:
                t_vol = get_per_game_volumes(t1, league, season)
                max_gp_possible = int(t_vol.get('gp', 1))
            if max_gp_possible > 1:
                min_gp_filter = st.slider(t("min_gp_slider"), 1, max_gp_possible, 1, key="min_gp_slider")

        is_large_sample_mode = (mode == "season_agg") and (int(t1_off.get('gp', 1)) >= 7)


        def apply_gp_filter(df, target_min):
            if df is None or df.empty: return df
            gp_col = next((c for c in df.columns if c.upper() == 'GP'), None)
            p_col = next((c for c in df.columns if c.upper() == 'PLAYER'), 'Player')
            if gp_col:
                df[gp_col] = pd.to_numeric(df[gp_col], errors='coerce').fillna(0)
                mask = (df[gp_col] >= target_min) | (df[p_col].astype(str).str.contains('TEAM|EQUIP|TOTAL|--- TOTAL ---', case=False, na=False))
                return df[mask].copy()
            return df

        def render_table_and_radar(df_table, df_zones, team_name, suffix):
            if df_table is None or df_table.empty:
                st.warning(t("no_data_found"))
                return

            show_trend = (mode == "season_agg")
            metric_options = ["Impact Table", "Shot Radar", "Season Trend"] if show_trend else ["Impact Table", "Shot Radar"]

            active_metric_view = st.radio(
                t("metric_perspective"),
                metric_options,
                horizontal=True,
                format_func=lambda x: {"Impact Table": t("mview_table"), "Shot Radar": t("mview_radar"), "Season Trend": t("mview_trend")}[x],
                key=f"active_metric_view_sel_{suffix}",
            )

            if active_metric_view == "Impact Table":
                if analysis_type == "net_points":
                    expand_off_def = st.checkbox(t("show_off_def"), value=False, key=f"cb_offdef_{suffix}")
                    expand_shooting = st.checkbox(t("show_shoot_split"), value=False, key=f"cb_shoot_{suffix}")
                else:
                    expand_off_def, expand_shooting = False, False

                display_player_table(df_table, f"{team_name}", expand_off_def, expand_shooting, is_large_sample_mode)
                st.markdown(t("player_gp_note"))
                if analysis_type == "net_points":
                    render_section_footer(
                        "footer_player_table_net",
                        np_hi="+1.50" if is_large_sample_mode else "+3.00",
                        np_lo="-1.00" if is_large_sample_mode else "-2.00",
                        def_hi="+0.50" if is_large_sample_mode else "+1.00",
                        def_lo="-0.50" if is_large_sample_mode else "-1.00",
                    )
                else:
                    render_section_footer(
                        "footer_player_table_classic",
                        usg_hi="25%" if is_large_sample_mode else "30%",
                        usg_lo="15%" if is_large_sample_mode else "12%",
                        efg_m="8%" if is_large_sample_mode else "15%",
                        to_m="5%" if is_large_sample_mode else "8%",
                        or_hi="10%" if is_large_sample_mode else "15%",
                        ftr_hi="0.400" if is_large_sample_mode else "0.500",
                        ast_hi="2.50" if is_large_sample_mode else "3.00",
                        ast_lo="0.80" if is_large_sample_mode else "0.50",
                        sit_hi="1.50" if is_large_sample_mode else "3.00",
                        avg_efg=f"{avg_efg:.1%}", avg_to=f"{avg_to:.1%}",
                    )

            elif active_metric_view == "Shot Radar":
                try:
                    def deep_clean_name(name):
                        if not name or pd.isna(name): return "", set()
                        n = re.sub(r'\.(?=[A-Za-z])', '. ', str(name))
                        n = re.sub(r'[\d\.\#\-\,]+', '', n.upper())
                        n = normalize_str(n)
                        words = [w for w in n.split() if len(w) > 1]
                        return " ".join(words), set(words)

                    p_col_t = next((c for c in df_table.columns if c.upper() == 'PLAYER'), 'Player')

                    valid_players = []
                    for p in df_table[p_col_t].unique():
                        p_str = str(p).upper().strip()
                        if len(p_str) >= 2 and not any(x in p_str for x in ["TOTAL", "TEAM", "EQUIP"]):
                            valid_players.append(p)

                    if not valid_players:
                        st.info(t("no_radar_data"))
                    else:
                        sel_p = st.selectbox(t("select_player"), sorted(valid_players), key=f"rad_sel_{suffix}")

                        eff = float(lg_effic)
                        orb_p = float(lg_orb_pct)

                        row_t = df_table[df_table[p_col_t] == sel_p].iloc[0]
                        div = float(row_t.get('GP', 1))

                        if df_zones is not None and not df_zones.empty:
                            p_col_z = next((c for c in df_zones.columns if c.upper() == 'PLAYER'), 'Player')
                            target_clean, target_words = deep_clean_name(sel_p)

                            def is_match(raw_val):
                                raw_clean, raw_words = deep_clean_name(raw_val)
                                if not raw_words or not target_words:
                                    return SequenceMatcher(None, target_clean, raw_clean).ratio() > 0.8
                                if not target_words.isdisjoint(raw_words):
                                    return True
                                return SequenceMatcher(None, target_clean, raw_clean).ratio() > 0.7

                            matches = df_zones[df_zones[p_col_z].apply(is_match)]

                            if not matches.empty:
                                p_row_z = matches.iloc[0]
                                pgp = float(p_row_z.get('GP', 1))

                                def get_t(k):
                                    upper_cols = {str(c).upper().strip(): c for c in p_row_z.index}
                                    actual_key = upper_cols.get(k.upper())
                                    val = p_row_z[actual_key] if actual_key else 0.0
                                    return float(val) * pgp

                                def calc_z_net(m_key, a_key, p_val):
                                    m, a = get_t(m_key), get_t(a_key)
                                    if div == 0: return 0.0
                                    net = (m * p_val) - (m * eff) - ((a - m) * (1 - orb_p) * eff)
                                    return (net * 0.60) / div

                                radar_nets = [
                                    calc_z_net('RIM FGM', 'RIM FGA', 2),
                                    calc_z_net('PAINT FGM', 'PAINT FGA', 2),
                                    calc_z_net('MR FGM', 'MR FGA', 2),
                                    calc_z_net('COR3 FGM', 'COR3 FGA', 3),
                                    calc_z_net('ATB3 FGM', 'ATB3 FGA', 3),
                                ]

                                if sum([abs(x) for x in radar_nets]) > 0.01:
                                    st.plotly_chart(plot_precision_component_radar(radar_nets, sel_p), use_container_width=True)

                                    row_t_upper = {str(k).upper(): v for k, v in row_t.items()}
                                    val_2p = float(row_t_upper.get('OFF_2P', 0))
                                    val_3p = float(row_t_upper.get('OFF_3P', 0))
                                    st.markdown("---")
                                    st.markdown(f"**{t('off_attr_for', player=sel_p)}**")
                                    c1, c2, c3 = st.columns(3)
                                    c1.metric(t("total_shot_net"), f"{(val_2p+val_3p):+.2f}")
                                    c2.metric(t("finishing_radar"), f"{sum(radar_nets):+.2f}")
                                    c3.metric(t("spacing_creation"), f"{(val_2p+val_3p-sum(radar_nets)):+.2f}")
                                    render_section_footer("footer_player_radar", lg_effic=f"{lg_effic:.2f}", lg_orb=f"{lg_orb_pct:.1%}")
                                else:
                                    st.info(t("radar_empty", player=sel_p))
                            else:
                                st.warning(t("radar_link_warn", player=sel_p))
                except Exception as e:
                    st.error(t("radar_err", err=e))

            elif active_metric_view == "Season Trend" and show_trend:
                p_col_t = next((c for c in df_table.columns if c.upper() == 'PLAYER'), 'Player')
                valid_players = []
                for p in df_table[p_col_t].unique():
                    p_str = str(p).upper().strip()
                    if len(p_str) >= 2 and not any(x in p_str for x in ["TOTAL", "TEAM", "EQUIP"]):
                        valid_players.append(p)

                if not valid_players:
                    st.info(t("no_trend_data"))
                else:
                    sel_p_trend = st.selectbox(t("select_player_trend"), sorted(valid_players), key=f"trend_p_sel_{suffix}")

                    def get_chrono_id(path_str):
                        if not path_str: return 0
                        filename = os.path.basename(str(path_str))
                        match = re.search(r'(\d+)', filename)
                        return int(match.group(1)) if match else 0

                    game_metadata = []
                    mask_games = (
                        (df_index['league'] == league)
                        & (df_index['season'] == season)
                        & ((df_index['t1'] == team_name) | (df_index['t2'] == team_name))
                    )

                    team_games = df_index[mask_games].copy()
                    team_games['chrono_sort'] = team_games['path'].apply(get_chrono_id)
                    team_games = team_games.sort_values('chrono_sort')

                    for _, row in team_games.iterrows():
                        game_metadata.append({
                            'path': row['path'], 'round': row['round'],
                            't1': row['t1'], 't2': row['t2'],
                            'pts1': row['pts1'], 'pts2': row['pts2'],
                        })

                    with st.spinner(t("extracting_metrics")):
                        df_trend = get_player_season_trend_data(sel_p_trend, team_name, league, season, analysis_type, game_metadata)

                    if df_trend is None or df_trend.empty:
                        st.warning(t("no_trend_games", player=sel_p_trend))
                    else:
                        trend_cols_map = {c.upper().strip(): c for c in df_trend.columns}

                        ctrl_c1, ctrl_c2, ctrl_c3 = st.columns([1, 1, 1])

                        with ctrl_c1:
                            plot_mode = st.toggle(t("cumulative_plot"), value=False, key=f"trend_cum_toggle_{suffix}")

                        if analysis_type == "net_points":
                            with ctrl_c2:
                                perspective = st.selectbox(
                                    t("perspective_label"),
                                    ["Net", "Offense", "Defense"],
                                    format_func=lambda x: {"Net": t("p_net"), "Offense": t("p_off"), "Defense": t("p_def")}[x],
                                    key=f"trend_persp_sel_{suffix}",
                                )
                            with ctrl_c3:
                                metric_sel = st.selectbox(
                                    t("metric_label"),
                                    ["Total NP", "Shooting", "Turnovers", "Rebounding", "Free Throws"],
                                    format_func=col_label,
                                    key=f"trend_metric_sel_{suffix}",
                                )

                            col_map = {
                                ("Net", "Total NP"): "Total_NP",
                                ("Net", "Shooting"): "Net_Shooting",
                                ("Net", "Turnovers"): "Net_TOV",
                                ("Net", "Rebounding"): "Net_ORB",
                                ("Net", "Free Throws"): "Net_FT",
                                ("Offense", "Total NP"): "Off_NP",
                                ("Offense", "Shooting"): "Off_Shooting",
                                ("Offense", "Turnovers"): "Off_TOV",
                                ("Offense", "Rebounding"): "Off_ORB",
                                ("Offense", "Free Throws"): "Off_FT",
                                ("Defense", "Total NP"): "Def_NP",
                                ("Defense", "Shooting"): "Def_Shooting",
                                ("Defense", "Turnovers"): "Def_TOV",
                                ("Defense", "Rebounding"): "Def_ORB",
                                ("Defense", "Free Throws"): "Def_FT",
                            }
                            actual_col_key = col_map.get((perspective, metric_sel))
                            matched_col = trend_cols_map.get(actual_col_key.upper().strip()) if actual_col_key else None
                        else:
                            classic_metrics = ["PTS", "USG%", "eFG%", "TS%", "TO%", "OR%", "DR%", "FTR", "AST/TO", "Plays", "Pts/Play", "Pts_off_TO", "2nd_Chance", "Fast_Break"]
                            with ctrl_c2:
                                metric_sel = st.selectbox(
                                    t("metric_label"),
                                    [m for m in classic_metrics if m.upper() in trend_cols_map],
                                    format_func=col_label,
                                    key=f"trend_metric_classic_{suffix}",
                                )
                            perspective = "Classic"
                            matched_col = trend_cols_map.get(metric_sel.upper())

                        if not matched_col:
                            st.error(t("stat_not_matched", metric=col_label(metric_sel)))
                        else:
                            rounds_list = df_trend['Round'].tolist()
                            if len(rounds_list) > 1:
                                selected_range = st.select_slider(
                                    t("select_round_range"),
                                    options=rounds_list,
                                    value=(rounds_list[0], rounds_list[-1]),
                                    key=f"trend_range_slider_{suffix}",
                                )
                                start_idx = rounds_list.index(selected_range[0])
                                end_idx = rounds_list.index(selected_range[1])
                                df_plot = df_trend.iloc[start_idx:end_idx+1].copy()
                            else:
                                df_plot = df_trend.copy()

                            opt_c1, opt_c2 = st.columns(2)
                            with opt_c1:
                                show_running_avg = st.checkbox(t("show_running_avg"), value=False, key=f"trend_show_avg_{suffix}")
                            with opt_c2:
                                show_outcome_markers = st.checkbox(t("color_by_outcome"), value=True, key=f"trend_show_outcome_{suffix}")

                            x_vals = df_plot['Round'].tolist()
                            y_vals = pd.to_numeric(df_plot[matched_col], errors='coerce').fillna(0).tolist()
                            matchups = df_plot['Matchup'].tolist()
                            outcomes = df_plot['Is_Win'].tolist()
                            metric_disp = col_label(metric_sel)

                            fig = go.Figure()

                            if not plot_mode:
                                min_val = min(y_vals)
                                max_val = max(y_vals)

                                if min_val >= 0:
                                    colorscale = [[0.0, 'rgba(224, 102, 102, 0.20)'], [1.0, 'rgba(224, 102, 102, 0.20)']]
                                elif max_val <= 0:
                                    colorscale = [[0.0, 'rgba(111, 168, 220, 0.20)'], [1.0, 'rgba(111, 168, 220, 0.20)']]
                                else:
                                    span = max_val - min_val
                                    zero_pos = (0 - min_val) / span
                                    colorscale = [
                                        [0.0, 'rgba(111, 168, 220, 0.20)'],
                                        [zero_pos, 'rgba(111, 168, 220, 0.20)'],
                                        [zero_pos, 'rgba(224, 102, 102, 0.20)'],
                                        [1.0, 'rgba(224, 102, 102, 0.20)'],
                                    ]

                                hover_fmt = "%{y:+.2f}" if analysis_type == "net_points" else "%{y:.2f}"
                                fig.add_trace(go.Scatter(
                                    x=x_vals, y=y_vals, mode='lines+markers',
                                    name=t("trace_game_level", metric=metric_disp),
                                    line=dict(color='#2c3e50', width=2.5, shape='spline'),
                                    fill='tozeroy',
                                    fillgradient=dict(type='vertical', start=min_val, stop=max_val, colorscale=colorscale),
                                    marker=dict(
                                        size=8,
                                        color=['#e06666' if w else '#6fa8dc' for w in outcomes] if show_outcome_markers else '#2c3e50',
                                        line=dict(width=1.5, color='#ffffff'),
                                    ),
                                    text=matchups,
                                    hovertemplate=f"<b>%{{text}}</b><br>{t('hover_value')}: {hover_fmt}<extra></extra>",
                                ))
                            else:
                                cumulative_y = []
                                running_total = 0.0
                                for v in y_vals:
                                    running_total += v
                                    cumulative_y.append(running_total)

                                min_val_cum = min(cumulative_y)
                                max_val_cum = max(cumulative_y)

                                if min_val_cum >= 0:
                                    colorscale_cum = [[0.0, 'rgba(224, 102, 102, 0.20)'], [1.0, 'rgba(224, 102, 102, 0.20)']]
                                elif max_val_cum <= 0:
                                    colorscale_cum = [[0.0, 'rgba(111, 168, 220, 0.20)'], [1.0, 'rgba(111, 168, 220, 0.20)']]
                                else:
                                    span_cum = max_val_cum - min_val_cum
                                    zero_pos_cum = (0 - min_val_cum) / span_cum
                                    colorscale_cum = [
                                        [0.0, 'rgba(111, 168, 220, 0.20)'],
                                        [zero_pos_cum, 'rgba(111, 168, 220, 0.20)'],
                                        [zero_pos_cum, 'rgba(224, 102, 102, 0.20)'],
                                        [1.0, 'rgba(224, 102, 102, 0.20)'],
                                    ]

                                hover_fmt = "%{y:+.2f}" if analysis_type == "net_points" else "%{y:.2f}"
                                fig.add_trace(go.Scatter(
                                    x=x_vals, y=cumulative_y, mode='lines+markers',
                                    name=t("trace_cum_sum"),
                                    line=dict(color='#e06666', width=3, shape='spline'),
                                    fill='tozeroy',
                                    fillgradient=dict(type='vertical', start=min_val_cum, stop=max_val_cum, colorscale=colorscale_cum),
                                    marker=dict(size=8, color='#e06666', line=dict(width=1.5, color='#ffffff')),
                                    text=matchups,
                                    hovertemplate=f"<b>%{{text}}</b><br>{t('hover_cum')}: {hover_fmt}<extra></extra>",
                                ))

                            if show_running_avg:
                                if not plot_mode:
                                    running_avgs = []
                                    total_sum = 0.0
                                    for idx, v in enumerate(y_vals):
                                        total_sum += v
                                        running_avgs.append(total_sum / (idx + 1))
                                    y_plot = running_avgs
                                    line_name = t("trace_running_avg")
                                else:
                                    overall_avg = sum(y_vals) / len(y_vals) if len(y_vals) > 0 else 0.0
                                    y_plot = [overall_avg * (idx + 1) for idx in range(len(y_vals))]
                                    line_name = t("trace_avg_pace")

                                fig.add_trace(go.Scatter(
                                    x=x_vals, y=y_plot, mode='lines',
                                    name=line_name,
                                    line=dict(color='#7f8c8d', width=2, dash='dash'),
                                    hoverinfo='skip',
                                ))

                            persp_disp = {"Net": t("p_net"), "Offense": t("p_off"), "Defense": t("p_def")}.get(perspective, "") if analysis_type == "net_points" else ""
                            fig.update_layout(
                                title=dict(
                                    text=t("trend_title", player=sel_p_trend, persp=persp_disp, metric=metric_disp),
                                    font=dict(size=14, color="#1e2130", weight="bold"),
                                    x=0.5, xanchor="center",
                                ),
                                xaxis=dict(showgrid=True, gridcolor='#E5E7E9', griddash='dot', tickangle=45, categoryorder='array', categoryarray=x_vals),
                                yaxis=dict(showgrid=True, gridcolor='#E5E7E9', griddash='dot', zeroline=True, zerolinecolor='#2c3e50', zerolinewidth=1.5),
                                plot_bgcolor='white',
                                margin=dict(l=50, r=50, t=55, b=80),
                                height=450,
                                showlegend=True,
                                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
                            )

                            st.plotly_chart(
                                fig,
                                use_container_width=True,
                                key=f"trend_plotly_chart_{suffix}_{'cum' if plot_mode else 'level'}",
                            )
                            render_section_footer("footer_player_trend")
                            

        # --- DATA ROUTING ---
        is_h2h = (t2 != "League Average") and (t1 != t2)
        c_phase = phase if 'phase' in locals() else None

        cur_res_flt = sel_res_agg if mode == "season_agg" else "All"
        cur_ven_flt = sel_ven_agg if mode == "season_agg" else "All"
        cur_allowed_opps = allowed_opps if (mode == "season_agg" and 'allowed_opps' in locals()) else None

        has_tier_filter = (
            mode == "season_agg"
            and (
                ('selected_tier' in locals() and selected_tier != "All Teams")
                or cur_res_flt != "All"
                or cur_ven_flt != "All"
            )
        )

        if is_h2h:
            active_player_team = st.radio(
                t("select_team_profile"),
                [t1, t2],
                horizontal=True,
                key=f"active_player_team_selector_{t1}_{t2}",
            )
            if active_player_team == t1:
                if has_tier_filter:
                    if analysis_type == "net_points":
                        d_t = load_filtered_player_aggregate_net(t1, league, season, cur_allowed_opps, avg_mode=avg_mode, result_filter=cur_res_flt, venue_filter=cur_ven_flt)
                        d_z = load_filtered_player_aggregate_classic(t1, league, season, cur_allowed_opps, avg_mode=avg_mode, result_filter=cur_res_flt, venue_filter=cur_ven_flt)
                    else:
                        d_t = load_filtered_player_aggregate_classic(t1, league, season, cur_allowed_opps, avg_mode=avg_mode, result_filter=cur_res_flt, venue_filter=cur_ven_flt)
                        d_z = d_t
                else:
                    if analysis_type == "net_points":
                        if mode == "boxscores": d_t, d_z = load_single_game_individual(game_record['path'], t1), load_single_game_classic_individual(game_record['path'], t1)
                        elif mode == "h2h": d_t, d_z = load_h2h_individual_data(t1, t2, league, season), load_aggregated_classic_individual_data(t1, league, season, c_phase, opponent_team=t2, avg_mode=avg_mode)
                        else: d_t, d_z = load_individual_aggregate(t1, league, season, c_phase, avg_mode=avg_mode), load_aggregated_classic_individual_data(t1, league, season, c_phase, avg_mode=avg_mode)
                    else:
                        if mode == "boxscores": d_t = load_single_game_classic_individual(game_record['path'], t1)
                        elif mode == "h2h": d_t = load_aggregated_classic_individual_data(t1, league, season, c_phase, opponent_team=t2, avg_mode=avg_mode)
                        else: d_t = load_aggregated_classic_individual_data(t1, league, season, c_phase, avg_mode=avg_mode)
                        d_z = d_t
                render_table_and_radar(apply_gp_filter(d_t, min_gp_filter), apply_gp_filter(d_z, min_gp_filter), t1, "t1_h2h")

            elif active_player_team == t2:
                if has_tier_filter:
                    if analysis_type == "net_points":
                        d_t = load_filtered_player_aggregate_net(t2, league, season, cur_allowed_opps, avg_mode=avg_mode, result_filter=cur_res_flt, venue_filter=cur_ven_flt)
                        d_z = load_filtered_player_aggregate_classic(t2, league, season, cur_allowed_opps, avg_mode=avg_mode, result_filter=cur_res_flt, venue_filter=cur_ven_flt)
                    else:
                        d_t = load_filtered_player_aggregate_classic(t2, league, season, cur_allowed_opps, avg_mode=avg_mode, result_filter=cur_res_flt, venue_filter=cur_ven_flt)
                        d_z = d_t
                else:
                    if analysis_type == "net_points":
                        if mode == "boxscores": d_t, d_z = load_single_game_individual(game_record['path'], t2), load_single_game_classic_individual(game_record['path'], t2)
                        elif mode == "h2h": d_t, d_z = load_h2h_individual_data(t2, t1, league, season), load_aggregated_classic_individual_data(t2, league, season, c_phase, opponent_team=t1, avg_mode=avg_mode)
                        else: d_t, d_z = load_individual_aggregate(t2, league, season, c_phase, avg_mode=avg_mode), load_aggregated_classic_individual_data(t2, league, season, c_phase, avg_mode=avg_mode)
                    else:
                        if mode == "boxscores": d_t = load_single_game_classic_individual(game_record['path'], t2)
                        elif mode == "h2h": d_t = load_aggregated_classic_individual_data(t2, league, season, c_phase, opponent_team=t1, avg_mode=avg_mode)
                        else: d_t = load_aggregated_classic_individual_data(t2, league, season, c_phase, avg_mode=avg_mode)
                        d_z = d_t
                render_table_and_radar(apply_gp_filter(d_t, min_gp_filter), apply_gp_filter(d_z, min_gp_filter), t2, "t2_h2h")
        else:
            if has_tier_filter:
                if analysis_type == "net_points":
                    d_t = load_filtered_player_aggregate_net(t1, league, season, cur_allowed_opps, avg_mode=avg_mode, result_filter=cur_res_flt, venue_filter=cur_ven_flt)
                    d_z = load_filtered_player_aggregate_classic(t1, league, season, cur_allowed_opps, avg_mode=avg_mode, result_filter=cur_res_flt, venue_filter=cur_ven_flt)
                else:
                    d_t = load_filtered_player_aggregate_classic(t1, league, season, cur_allowed_opps, avg_mode=avg_mode, result_filter=cur_res_flt, venue_filter=cur_ven_flt)
                    d_z = d_t
            else:
                if analysis_type == "net_points":
                    if mode == "boxscores": d_t, d_z = load_single_game_individual(game_record['path'], t1), load_single_game_classic_individual(game_record['path'], t1)
                    else: d_t, d_z = load_individual_aggregate(t1, league, season, c_phase, avg_mode=avg_mode), load_aggregated_classic_individual_data(t1, league, season, c_phase, avg_mode=avg_mode)
                else:
                    if mode == "boxscores":
                        d_t = load_single_game_classic_individual(game_record['path'], t1)
                    else:
                        d_t = load_aggregated_classic_individual_data(t1, league, season, c_phase, avg_mode=avg_mode)
                    d_z = d_t
            render_table_and_radar(apply_gp_filter(d_t, min_gp_filter), apply_gp_filter(d_z, min_gp_filter), t1, "t1_single")

# --- GLOSSARY / INTERPRETATION ---
if mode in ["season_agg", "h2h", "boxscores"] and analysis_type == "net_points" and active_tab != "Rotations":
    st.markdown("---")
    st.subheader(t("scouting_interp"))
    factors = ["Shooting", "Rebounding", "Turnovers", "Free Throws"]

    c1, c2 = st.columns(2)

    with c1:
        st.markdown(f"#### {t('team_impact_title', team=t1)}")
        for f in factors:
            val = i1_tot[f]
            label = t("word_contribution") if val >= 0 else t("word_cost")
            advantage_text = ""

            if t2 != "League Average":
                if mode == "h2h":
                    diff = val
                    label = t("word_advantage") if diff >= 0 else t("word_disadvantage")
                    advantage_text = t("better_worse_than", t1=t1, t2=t2, diff=abs(diff))
                else:
                    if i1_tot[f] > i2_tot[f]:
                        diff = i1_tot[f] - i2_tot[f]
                        advantage_text = t("pts_better", team=t1, diff=diff)
            else:
                advantage_text = t("vs_lg_avg_short")

            st.write(f"• **{t(f'factor_{f}')}**: {val:+.2f} {t('pts_unit')} {label}{advantage_text}")

    with c2:
        if t2 == "League Average":
            st.markdown(f"#### {t('lg_baseline')}")
            st.info(t("lg_baseline_desc"))
        else:
            st.markdown(f"#### {t('team_impact_title', team=t2)}")
            for f in factors:
                val = i2_tot[f]
                label = t("word_contribution") if val >= 0 else t("word_cost")
                advantage_text = ""
                if i2_tot[f] > i1_tot[f]:
                    diff = i2_tot[f] - i1_tot[f]
                    advantage_text = t("pts_better", team=t2, diff=diff)
                st.write(f"• **{t(f'factor_{f}')}**: {val:+.2f} {t('pts_unit')} {label}{advantage_text}")

    if mode == "boxscores":
        st.markdown("---")
        st.subheader(t("final_match_summary"))
        real_score_diff = game_record['pts1'] - game_record['pts2']
        total_4f_home = sum(i1_tot.values())
        total_4f_away = sum(i2_tot.values())
        net_4f_diff = total_4f_home - total_4f_away
        col_a, col_b = st.columns(2)
        col_a.metric(t("real_score_diff"), f"{real_score_diff:+}")
        col_b.metric(t("f4_net_diff"), f"{net_4f_diff:+.2f}")
        if abs(real_score_diff - net_4f_diff) > 10:
            st.info(t("f4_diff_note"))

    if mode in ["season_agg", "h2h"]:
        with st.expander(t("off_def_breakdown")):
            ec1, ec2 = st.columns(2)
            with ec1:
                st.write(f"### {t1} ({t('home_tag')})")
                for f in factors:
                    st.markdown(f"**{t(f'factor_{f}')} {t('net_short')}: {i1_tot[f]:+.2f}** | {t('off_short')}: {i1_raw[0][f]:+.2f} | {t('def_short')}: {i1_raw[1][f]:+.2f}")
            with ec2:
                if t2 == "League Average":
                    st.write(f"### {t('league_average')}")
                    st.write(t("lg_avg_zero_desc"))
                else:
                    st.write(f"### {t2} ({t('away_tag')})")
                    for f in factors:
                        st.markdown(f"**{t(f'factor_{f}')} {t('net_short')}: {i2_tot[f]:+.2f}** | {t('off_short')}: {i2_raw[0][f]:+.2f} | {t('def_short')}: {i2_raw[1][f]:+.2f}")

# --- MOBILE KEYBOARD SUPPRESSION ENGINE ---
# Captures touch, click, and focus events synchronously on the parent document. 
# This intercepts React's programmatic focus pipeline instantly before the browser 
# can raise the virtual keyboard on mobile screens.
st.components.v1.html(
    """
    <script>
        const parentWin = window.parent;
        if (!parentWin.__kbLockInstalled) {
            parentWin.__kbLockInstalled = true;

            const lockInput = (input) => {
                if (input && input.getAttribute('inputmode') !== 'none') {
                    input.setAttribute('inputmode', 'none');
                    input.setAttribute('readonly', 'true');
                    input.style.caretColor = 'transparent';
                }
            };

            const lockAllInputs = () => {
                const inputs = parentWin.document.querySelectorAll('div[data-baseweb="select"] input');
                inputs.forEach(lockInput);
            };

            parentWin.document.addEventListener('touchstart', lockAllInputs, { passive: true });
            parentWin.document.addEventListener('mousedown', lockAllInputs, { passive: true });
            parentWin.document.addEventListener('focusin', function(e) {
                if (e.target && e.target.tagName === 'INPUT' && e.target.closest('div[data-baseweb="select"]')) {
                    lockInput(e.target);
                }
            }, true);

            parentWin.setInterval(lockAllInputs, 500);
        }
    </script>
    """,
    height=0,
    width=0
)