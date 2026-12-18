import streamlit as st

LANG_OPTIONS = {
    "CA": "Català",
    "ES": "Castellano",
    "EN": "English",
}

TRANSLATIONS = {
    "CA": {
        "lang_label": "Idioma",
        "sidebar_league": "Lliga",
        "sidebar_season": "Temporada",
        "sidebar_title": "Scouting 4F",
        "sidebar_view_mode": "Mode de Visualització",
        "sidebar_analysis_cat": "Categoria d'Anàlisi",
        "sidebar_avg_divisor": "Divisor Estadístiques Jugador",

        "mode_home": "Inici",
        "mode_season_agg": "Agregats de Temporada",
        "mode_h2h": "Enfrontament Directe (H2H)",
        "mode_boxscores": "Estadística de Partit",
        "mode_team_perf": "Rendiment per Partit",
        "mode_standings": "Classificació de la Lliga",

        "cat_net_points": "4-Factors Net Points",
        "cat_classic": "4-Factors Clàssic",

        "avg_player_gp": "Scouting (PJ del Jugador)",
        "avg_team_gp": "Valor Temporada (PJ d'Equip)",

        "sys_benchmarks": "Sistema i Referències",
        "refresh_index": "Actualitzar Índex de Dades",
        "lg_benchmarks": "Referències de Lliga",
        "effic_label": "Efic:",
        "or_label": "RO%:",

        "home_title": "Bàsquet 4-Factors Scouting",
        "home_subtitle": "Eina d'Analítica Avançada i Rendiment Situacional",
        "home_get_started": "Començar",
        "home_get_started_body": """
1. **Selecciona una Lliga** i una **Temporada** a la barra lateral.
2. **Tria un Mode de Visualització**:
    * **Agregats de Temporada**: Compara un equip amb la mitjana de la lliga o un altre equip.
    * **Enfrontament Directe (H2H)**: Compara directament dos equips en els seus duels.
    * **Estadística de Partit**: Analitza en profunditat un partit concret.
    * **Rendiment per Partit**: Segueix l'evolució d'un equip jornada a jornada.
    * **Classificació de la Lliga**: Consulta el rànquing complet i el mapa de calor.
""",
        "home_categories": "Categories d'Anàlisi",
        "home_categories_body": """
* **4-Factors Net Points**: Impacte en punts de Tir, Pèrdues, Rebot i Tirs Lliures.
* **4-Factors Clàssic + Punts Situacionals**: Percentatges tradicionals dels 4 Factors i anotació situacional (Contraatac, 2a Oportunitat i Punts post-Pèrdua).
* **Estadístiques Individuals**: Segueix l'impacte dels jugadors partit a partit o a tota la lliga.
* **Vista Radar**: Dins la pestanya de jugadors, el radar desglossa els Net Points ofensius de tir en 5 zones: Aro, Pintura, Mitja Distància, Triple Cantonada i Triple Frontal/45°. També mostra l'impacte d'assistència i espaiament.
""",
        "home_glossary_title": "Metodologia i Glossari",
        "tab_gen": "Conceptes Generals",
        "tab_4f": "4-Factors Net Points",
        "tab_sit": "Estadístiques Situacionals",

        "gl_effic_title": "Eficiència de Lliga (Effic)",
        "gl_effic_desc": "Punts mitjans anotats per possessió a tota la lliga durant la temporada seleccionada. S'utilitza com a multiplicador del valor d'una possessió en Net Points. Pots veure el valor exacte a la barra lateral dins 'Sistema i Referències'.",
        "gl_or_title": "RO% (% Rebot Ofensiu)",
        "gl_or_desc": "Percentatge de rebots ofensius disponibles capturats per l'equip atacant. S'utilitza per calcular el valor esperat d'un rebot. El valor exacte és a la barra lateral dins 'Sistema i Referències'.",
        "gl_4f_info": "El model 4-Factors Net Points de Dean Oliver tradueix els percentatges en punts reals guanyats o perduts respecte a una actuació mitjana de la lliga.",
        "gl_shoot_title": "Tir Net (Shooting)",
        "gl_shoot_desc": "Mesura quants punts ha generat o estalviat un equip per encert en tirs de camp respecte a la mitjana de la lliga. En atac, el tirador rep el 60% del crèdit, l'assistent el 30% i la resta de companys a pista el 10%. En defensa, el taponador rep el 80% i els companys a pista el 20%.",
        "gl_tov_title": "Pèrdues Net (Turnovers)",
        "gl_tov_desc": "Calcula el cost en punts de les possessions perdudes. Cada pèrdua costa el valor mitjà d'una possessió (Lg. Effic). En atac, qui perd la pilota rep el 100% (en pèrdues d'equip, 20% cadascú en pista). En defensa, qui recupera rep el 90% i els companys el 10% (20% cadascú en pèrdues d'equip).",
        "gl_reb_title": "Rebot Net (Rebounding)",
        "gl_reb_desc": "Mesura l'impacte de les segones possessions ponderat per l'eficiència rebotejadora de la lliga. Tant en atac com en defensa, qui agafa el rebot rep el 40% del crèdit i els companys en pista es reparteixen el 60% restant.",
        "gl_ft_title": "Tirs Lliures Net (Free Throws)",
        "gl_ft_desc": "Diferència entre els punts reals anotats des del tir lliure i els esperats segons el volum i eficiència de la lliga. En atac el llançador rep el 100%, i en defensa es reparteix un 20% per jugador en pista.",
        "gl_top_title": "Punts post-Pèrdua (TO-P)",
        "gl_top_desc": "Punts anotats en qualsevol possessió iniciada després d'una pèrdua del rival.",
        "gl_2nd_title": "Punts de Segona Oportunitat (2nd-C)",
        "gl_2nd_desc": "Punts anotats en els 8 segons immediatament posteriors a un rebot ofensiu.",
        "gl_fb_title": "Punts al Contraatac (FB-P)",
        "gl_fb_desc": "Punts anotats en una jugada dins dels 8 segons posteriors a un rebot defensiu, recuperació o cistella rebuda. Inclou tirs lliures després de falta.",
        "gl_tiers_title": "Nivells de Referència (vs Mitjana Lliga)",
        "gl_tiers_desc": "Al tauler classifiquem el balanç situacional en 4 nivells:",
        "gl_tiers_code": "Elit (>+4 pts) | Per sobre Mitjana (>0 pts) | Per sota Mitjana (0 a -4 pts) | Cua (<-4 pts)",

        "factor_Shooting": "Tir",
        "factor_Rebounding": "Rebot",
        "factor_Turnovers": "Pèrdues",
        "factor_Free Throws": "Tirs Lliures",

        "sit_to_100": "Pts post-Pèrd. (Per 100)",
        "sit_2nd_100": "2a Oport. (Per 100)",
        "sit_fb_100": "Contraatac (Per 100)",
        "no_sit_pts": "NO HI HA PUNTS REGISTRATS EN AQUESTES CATEGORIES",

        "zone_rim": "Aro",
        "zone_paint": "Pintura",
        "zone_mr": "Mitja Distància",
        "zone_cor3": "Triple Cantonada",
        "zone_atb3": "Triple Frontal/45°",

        "no_player_data_for": "No s'han trobat dades de jugadors per a {title}",
        "rank_by": "Ordenar per:",
        "col_player": "Jugador",

        "league_average": "Mitjana de la Lliga",
        "select_team": "Selecciona Equip",
        "filter_opps": "Filtrar Rivals per Nivell (Victòries)",
        "tier_all": "Tots els Equips",
        "tier_top5": "Top 5 Equips",
        "tier_bot5": "5 Últims Equips",
        "tier_mid": "Equips Zona Mitjana",
        "compare_with": "Comparar amb",
        "season_profile": "Perfil de Temporada",
        "vs_prefix": "vs",

        "home_team": "Equip Local",
        "away_team": "Equip Visitant",
        "no_matchups_found": "**Sense Enfrontaments:** {t1} i {t2} no han jugat entre ells la temporada {season} ({league}).",
        "avail_h2h_rivals": "**Rivals H2H disponibles per a {t1}:**",
        "h2h_profile": "Perfil H2H",
        "avg_per_game": "Mitjana per Partit",
        "games_in_h2h": "**Partits inclosos en aquest agregat H2H:**",

        "phase_group": "Fase / Grup",
        "round_label": "Jornada",
        "game_label": "Partit",
        "game_load_err": "No s'han pogut carregar les dades del partit: {path}",
        "boxscore_title": "Impacte 4-Factors",

        "select_phase": "Selecciona Fase",
        "no_teams_phase": "No s'han trobat equips en aquesta fase.",
        "no_games_phase": "No s'han trobat partits per a aquest equip en la fase seleccionada.",
        "scouting_report": "Informe de Scouting",
        "season_label": "Temporada",
        "filter_games": "Filtrar Partits",
        "game_result": "Resultat",
        "venue_label": "Pista",
        "res_win": "Victòria",
        "res_loss": "Derrota",
        "venue_home": "Local",
        "venue_away": "Visitant",
        "round_range": "Rang de Jornades",
        "refine_rivals": "Filtrar Rivals Específics",
        "all_rivals": "Tots els Rivals",
        "specific_rivals": "Rivals concrets:",
        "no_games_filter": "Cap partit compleix aquesta combinació de filtres.",

        "tab_team_perf": "Rendiment d'Equip",
        "tab_player_perf": "Rendiment de Jugadors",
        "analysis_perspective": "Perspectiva d'Anàlisi",
        "persp_net": "Impacte Net",
        "persp_off": "Impacte Ofensiu",
        "persp_def": "Impacte Defensiu",
        "classic_pace_note": "**Nota:** Els punts situacionals (Contraatac, 2a Oportunitat, Pts post-Pèrdua) estan ajustats **Per 100 Possessions** per comparar partits amb ritmes diferents.",
        "select_player": "Selecciona Jugador",
        "show_off_def": "Mostrar Desglossament Atac/Defensa",
        "show_shoot_split": "Mostrar Divisió Tir 2P/3P",
        "no_player_game_data": "No hi ha dades per a {player} en el rang o filtres seleccionats.",
        "highlight_trend": "Ressaltar Tendència:",
        "no_player_logs": "No s'han trobat registres individuals per a aquests partits.",

        "overall_season": "Tota la Temporada",
        "metric_view": "Vista de Mètrica",
        "standings_toggle_note": "**Nota:** Aquest selector actualitza la taula de **Classificació d'Equips**. Utilitza les caselles dins **Rànquing de Jugadors** per ampliar les estadístiques individuals.",
        "tab_team_standings": "Classificació d'Equips",
        "tab_player_leaderboard": "Rànquing de Jugadors",
        "standings_net_caption": "Estandarditza els punts situacionals per 100 possessions.",
        "standings_classic_caption": "**Nota:** Els punts situacionals (Contraatac, 2a Oportunitat, Pts post-Pèrdua) estan ajustats **Per 100 Possessions** per a una comparació justa entre equips.",
        "calc_standings": "Calculant classificació d'equips...",
        "no_data_for": "No s'han trobat dades per a {phase}",
        "rank_teams_by": "Ordenar Equips per:",
        "min_gp_input": "Mín. Partits Jugats (PJ)",
        "min_gp_note": "Nota: Mostrant jugadors amb un mínim de {min_gp} partits jugats.",
        "gathering_players": "Recopilant dades de jugadors de tota la lliga...",
        "no_players_min_gp": "No s'han trobat jugadors amb almenys {min_gp} partits jugats.",
        "lb_title_net": "Rànquing de Jugadors - Net Points",
        "lb_title_classic": "Rànquing de Jugadors - Estadístiques Clàssiques",

        "view_perspective": "Vista d'Anàlisi",
        "tab_team_comp": "Comparativa d'Equips",
        "tab_player_impact": "Impacte de Jugadors",
        "matchup_bottom_line": "Resum del Duel (Net Points)",
        "total_edge": "Balanç Total de {team}",
        "pts_unit": "pts",
        "overall_advantage": "Avantatge Global",
        "key_driver": "Factor Clau",
        "team_vs_lg_baseline": "Equip vs Referència de Lliga (Net Points)",
        "net_impact_label": "Impacte Net de {team}",
        "strongest_area": "Punt Fort",
        "biggest_liability": "Punt Feble",
        "season_long_edge": "Balanç de Temporada (Net Points)",
        "key_difference": "Diferència Clau",

        "sit_edge_100": "Avantatge Situacional (Per 100 Possessions)",
        "sit_pts_100": "{team} Pts Sit./100",
        "sit_advantage": "Avantatge Situacional",
        "sit_profile_100": "Perfil Situacional (Per 100 Possessions)",
        "total_sit_100": "{team} Total Sit. (Per 100)",
        "vs_lg_avg": "vs Mitjana Lliga",
        "tier_elite": "Elit",
        "tier_above": "Per sobre mitjana",
        "tier_below": "- Per sota mitjana",
        "tier_bottom": "- Cua",

        "f4_season_profile": "Perfil dels 4-Factors (Temporada)",
        "off_identity": "Identitat Ofensiva",
        "def_identity": "Identitat Defensiva (Permès)",
        "f4_matchup_identity": "Identitat 4-Factors del Duel",
        "col_factor": "Factor",
        "col_advantage": "Avantatge",

        "min_gp_slider": "Mín. Partits Jugats",
        "select_team_profile": "Selecciona Perfil d'Equip",
        "metric_perspective": "Perspectiva Individual",
        "mview_table": "Taula d'Impacte",
        "mview_radar": "Radar de Tir",
        "mview_trend": "Tendència Temporada",
        "no_data_found": "No s'han trobat dades.",
        "player_gp_note": "**Nota:** Els jugadors amb menys partits poden tenir Net Points més volàtils. Fes servir el control lliscant per filtrar per partits jugats.",
        "no_radar_data": "No hi ha dades de jugador disponibles per al radar.",
        "off_attr_for": "Atribució Ofensiva per a {player}",
        "total_shot_net": "Tir Net Total",
        "finishing_radar": "Finalització (Suma Radar)",
        "spacing_creation": "Espaiament / Creació",
        "radar_empty": "Les dades de zones de tir per a {player} estan buides (0/0 tirs).",
        "radar_link_warn": "No s'han pogut enllaçar les zones de tir per a {player}.",
        "radar_err": "Error al Radar: {err}",

        "no_trend_data": "No hi ha dades de jugador disponibles per a la tendència.",
        "select_player_trend": "Selecciona Jugador per a la Tendència:",
        "extracting_metrics": "Extraient mètriques partit a partit...",
        "no_trend_games": "No s'han trobat dades partit a partit per a {player}.",
        "cumulative_plot": "Gràfic Acumulat",
        "perspective_label": "Perspectiva",
        "p_net": "Net",
        "p_off": "Atac",
        "p_def": "Defensa",
        "metric_label": "Mètrica",
        "stat_not_matched": "No s'ha trobat l'estadística '{metric}'.",
        "select_round_range": "Selecciona Rang de Jornades",
        "show_running_avg": "Mostrar Línia de Mitjana Mòbil",
        "color_by_outcome": "Acolorir Punts per Resultat",
        "trend_title": "{player} - Tendència {persp} {metric}",
        "trace_game_level": "Partit a partit: {metric}",
        "trace_cum_sum": "Suma Acumulada",
        "trace_running_avg": "Mitjana Mòbil",
        "trace_avg_pace": "Ritme Mitjà",
        "hover_value": "Valor",
        "hover_cum": "Acumulat",

        "scouting_interp": "Interpretació de Scouting",
        "team_impact_title": "Impacte de {team}",
        "word_contribution": "aportació",
        "word_cost": "cost",
        "word_advantage": "avantatge",
        "word_disadvantage": "desavantatge",
        "better_worse_than": " ({t1} és {diff:+.2f} pts millor/pitjor que {t2})",
        "pts_better": " ({team} ha estat {diff:+.2f} pts millor)",
        "vs_lg_avg_short": " vs Mitjana Lliga",
        "lg_baseline": "Referència de Lliga",
        "lg_baseline_desc": "La Mitjana de la Lliga és el referent 0.00. Els valors de l'esquerra mostren quant s'allunya aquest equip del rendiment típic de la lliga.",
        "final_match_summary": "Resum Final del Partit",
        "real_score_diff": "Diferència Real al Marcador",
        "f4_net_diff": "Diferència 4F Net Points",
        "f4_diff_note": "Nota: La diferència 4F Net reflecteix tir, rebots, pèrdues i tirs lliures respecte al valor esperat.",
        "off_def_breakdown": "Desglossament Net Atac vs Defensa",
        "home_tag": "Local",
        "away_tag": "Visitant",
        "lg_avg_zero_desc": "Per definició, la Mitjana de la Lliga té un Impacte Net de 0.00 perquè és la base de tots els càlculs.",
        "net_short": "Net",
        "off_short": "Atac",
        "def_short": "Def",
    },

    "ES": {
        "lang_label": "Idioma",
        "sidebar_league": "Liga",
        "sidebar_season": "Temporada",
        "sidebar_title": "Scouting 4F",
        "sidebar_view_mode": "Modo de Visualización",
        "sidebar_analysis_cat": "Categoría de Análisis",
        "sidebar_avg_divisor": "Divisor Estadísticas Jugador",

        "mode_home": "Inicio",
        "mode_season_agg": "Agregados de Temporada",
        "mode_h2h": "Cara a Cara (H2H)",
        "mode_boxscores": "Estadística de Partido",
        "mode_team_perf": "Rendimiento por Partido",
        "mode_standings": "Clasificación de la Liga",

        "cat_net_points": "4-Factors Net Points",
        "cat_classic": "4-Factors Clásico",

        "avg_player_gp": "Scouting (PJ del Jugador)",
        "avg_team_gp": "Valor Temporada (PJ de Equipo)",

        "sys_benchmarks": "Sistema y Referencias",
        "refresh_index": "Actualizar Índice de Datos",
        "lg_benchmarks": "Referencias de Liga",
        "effic_label": "Efic:",
        "or_label": "RO%:",

        "home_title": "Baloncesto 4-Factors Scouting",
        "home_subtitle": "Herramienta de Analítica Avanzada y Rendimiento Situacional",
        "home_get_started": "Empezar",
        "home_get_started_body": """
1. **Selecciona una Liga** y una **Temporada** en la barra lateral.
2. **Elige un Modo de Visualización**:
    * **Agregados de Temporada**: Compara un equipo contra la media de la liga u otro equipo.
    * **Cara a Cara (H2H)**: Compara directamente dos equipos en sus duelos.
    * **Estadística de Partido**: Analiza en detalle un partido pasado.
    * **Rendimiento por Partido**: Sigue la evolución de un equipo jornada a jornada.
    * **Clasificación de la Liga**: Consulta el ranking completo y su mapa de calor.
""",
        "home_categories": "Categorías de Análisis",
        "home_categories_body": """
* **4-Factors Net Points**: Impacto en puntos de Tiro, Pérdidas, Rebote y Tiros Libres.
* **4-Factors Clásico + Puntos Situacionales**: Porcentajes tradicionales de los 4 Factores y anotación situacional (Contraataque, 2ª Oportunidad y Puntos tras Pérdida).
* **Estadísticas Individuales**: Sigue el impacto de jugadores partido a partido o en toda la liga.
* **Vista Radar**: Dentro de la pestaña de jugadores, el radar desglosa los Net Points ofensivos de tiro en 5 zonas: Aro, Pintura, Media Distancia, Triple Esquina y Triple Frontal/45°. También muestra el impacto de asistencia y espaciado.
""",
        "home_glossary_title": "Metodología y Glosario",
        "tab_gen": "Conceptos Generales",
        "tab_4f": "4-Factors Net Points",
        "tab_sit": "Estadísticas Situacionales",

        "gl_effic_title": "Eficiencia de Liga (Effic)",
        "gl_effic_desc": "Puntos medios anotados por posesión en toda la liga durante la temporada seleccionada. Se usa como multiplicador del coste de una posesión en Net Points. Su valor exacto está en la barra lateral dentro de 'Sistema y Referencias'.",
        "gl_or_title": "RO% (% Rebote Ofensivo)",
        "gl_or_desc": "Porcentaje de rebotes ofensivos disponibles capturados por el ataque. Se usa para calcular el valor de un rebote. Su valor exacto está en la barra lateral dentro de 'Sistema y Referencias'.",
        "gl_4f_info": "El modelo 4-Factors Net Points de Dean Oliver traduce los porcentajes en puntos reales ganados o perdidos respecto a un rendimiento medio de la liga.",
        "gl_shoot_title": "Tiro Neto (Shooting)",
        "gl_shoot_desc": "Mide cuántos puntos generó o ahorró un equipo por acierto en tiros de campo frente a la media de la liga. En ataque, el tirador recibe el 60% del crédito, el asistente el 30% y el resto en pista el 10%. En defensa, el taponador recibe el 80% y los compañeros en pista el 20%.",
        "gl_tov_title": "Pérdidas Netas (Turnovers)",
        "gl_tov_desc": "Calcula el coste en puntos de las posesiones perdidas. Cada pérdida cuesta el valor medio de una posesión (Lg. Effic). En ataque, quien pierde el balón recibe el 100% (en pérdidas de equipo, 20% cada jugador en pista). En defensa, quien roba recibe el 90% y sus compañeros el 10% (20% cada uno en pérdidas de equipo).",
        "gl_reb_title": "Rebote Neto (Rebounding)",
        "gl_reb_desc": "Mide el impacto de las segundas posesiones ponderado por la eficiencia reboteadora de la liga. Tanto en ataque como en defensa, quien captura el rebote recibe el 40% y los compañeros en pista se reparten el 60% restante.",
        "gl_ft_title": "Tiros Libres Netos (Free Throws)",
        "gl_ft_desc": "Diferencia entre puntos reales anotados desde el tiro libre y los esperados según volumen y eficiencia de la liga. En ataque el lanzador recibe el 100%, y en defensa se reparte un 20% por jugador en pista.",
        "gl_top_title": "Puntos tras Pérdida (TO-P)",
        "gl_top_desc": "Puntos anotados en cualquier posesión iniciada tras una pérdida del rival.",
        "gl_2nd_title": "Puntos de Segunda Oportunidad (2nd-C)",
        "gl_2nd_desc": "Puntos anotados en los 8 segundos inmediatamente posteriores a un rebote ofensivo.",
        "gl_fb_title": "Puntos al Contraataque (FB-P)",
        "gl_fb_desc": "Puntos anotados en una jugada dentro de los 8 segundos posteriores a un rebote defensivo, robo o canasta recibida. Incluye tiros libres tras falta.",
        "gl_tiers_title": "Niveles de Referencia (vs Media Liga)",
        "gl_tiers_desc": "En el panel clasificamos el balance situacional en 4 niveles:",
        "gl_tiers_code": "Élite (>+4 pts) | Por encima Media (>0 pts) | Por debajo Media (0 a -4 pts) | Cola (<-4 pts)",

        "factor_Shooting": "Tiro",
        "factor_Rebounding": "Rebote",
        "factor_Turnovers": "Pérdidas",
        "factor_Free Throws": "Tiros Libres",

        "sit_to_100": "Pts tras Pérd. (Por 100)",
        "sit_2nd_100": "2ª Oport. (Por 100)",
        "sit_fb_100": "Contraataque (Por 100)",
        "no_sit_pts": "NO HAY PUNTOS REGISTRADOS EN ESTAS CATEGORÍAS",

        "zone_rim": "Aro",
        "zone_paint": "Pintura",
        "zone_mr": "Media Distancia",
        "zone_cor3": "Triple Esquina",
        "zone_atb3": "Triple Frontal/45°",

        "no_player_data_for": "No se encontraron datos de jugadores para {title}",
        "rank_by": "Ordenar por:",
        "col_player": "Jugador",

        "league_average": "Media de la Liga",
        "select_team": "Seleccionar Equipo",
        "filter_opps": "Filtrar Rivales por Nivel (Victorias)",
        "tier_all": "Todos los Equipos",
        "tier_top5": "Top 5 Equipos",
        "tier_bot5": "5 Últimos Equipos",
        "tier_mid": "Equipos Zona Media",
        "compare_with": "Comparar con",
        "season_profile": "Perfil de Temporada",
        "vs_prefix": "vs",

        "home_team": "Equipo Local",
        "away_team": "Equipo Visitante",
        "no_matchups_found": "**Sin Enfrentamientos:** {t1} y {t2} no han jugado entre sí en la temporada {season} ({league}).",
        "avail_h2h_rivals": "**Rivales H2H disponibles para {t1}:**",
        "h2h_profile": "Perfil H2H",
        "avg_per_game": "Media por Partido",
        "games_in_h2h": "**Partidos incluidos en este agregado H2H:**",

        "phase_group": "Fase / Grupo",
        "round_label": "Jornada",
        "game_label": "Partido",
        "game_load_err": "No se pudieron cargar los datos del partido: {path}",
        "boxscore_title": "Impacto 4-Factors",

        "select_phase": "Seleccionar Fase",
        "no_teams_phase": "No se encontraron equipos en esta fase.",
        "no_games_phase": "No se encontraron partidos para este equipo en la fase seleccionada.",
        "scouting_report": "Informe de Scouting",
        "season_label": "Temporada",
        "filter_games": "Filtrar Partidos",
        "game_result": "Resultado",
        "venue_label": "Pista",
        "res_win": "Victoria",
        "res_loss": "Derrota",
        "venue_home": "Local",
        "venue_away": "Visitante",
        "round_range": "Rango de Jornadas",
        "refine_rivals": "Filtrar Rivales Específicos",
        "all_rivals": "Todos los Rivales",
        "specific_rivals": "Rivales concretos:",
        "no_games_filter": "Ningún partido cumple esta combinación de filtros.",

        "tab_team_perf": "Rendimiento de Equipo",
        "tab_player_perf": "Rendimiento de Jugadores",
        "analysis_perspective": "Perspectiva de Análisis",
        "persp_net": "Impacto Neto",
        "persp_off": "Impacto Ofensivo",
        "persp_def": "Impacto Defensivo",
        "classic_pace_note": "**Nota:** Los puntos situacionales (Contraataque, 2ª Oportunidad, Pts tras Pérdida) están estandarizados **Por 100 Posesiones** para comparar partidos de distinto ritmo.",
        "select_player": "Seleccionar Jugador",
        "show_off_def": "Mostrar Desglose Ataque/Defensa",
        "show_shoot_split": "Mostrar División Tiro 2P/3P",
        "no_player_game_data": "No hay datos para {player} en el rango o filtros seleccionados.",
        "highlight_trend": "Resaltar Tendencia:",
        "no_player_logs": "No se encontraron registros individuales para estos partidos.",

        "overall_season": "Toda la Temporada",
        "metric_view": "Vista de Métrica",
        "standings_toggle_note": "**Nota:** Este selector actualiza la tabla de **Clasificación de Equipos**. Usa las casillas dentro de **Ranking de Jugadores** para ampliar las estadísticas individuales.",
        "tab_team_standings": "Clasificación de Equipos",
        "tab_player_leaderboard": "Ranking de Jugadores",
        "standings_net_caption": "Estandariza los puntos situacionales por 100 posesiones.",
        "standings_classic_caption": "**Nota:** Los puntos situacionales (Contraataque, 2ª Oportunidad, Pts tras Pérdida) están estandarizados **Por 100 Posesiones** para una comparación justa.",
        "calc_standings": "Calculando clasificación de equipos...",
        "no_data_for": "No se encontraron datos para {phase}",
        "rank_teams_by": "Ordenar Equipos por:",
        "min_gp_input": "Mín. Partidos Jugados (PJ)",
        "min_gp_note": "Nota: Mostrando jugadores con un mínimo de {min_gp} partidos jugados.",
        "gathering_players": "Recopilando datos de jugadores de toda la liga...",
        "no_players_min_gp": "No se encontraron jugadores con al menos {min_gp} partidos jugados.",
        "lb_title_net": "Ranking de Jugadores - Net Points",
        "lb_title_classic": "Ranking de Jugadores - Estadísticas Clásicas",

        "view_perspective": "Vista de Análisis",
        "tab_team_comp": "Comparativa de Equipos",
        "tab_player_impact": "Impacto de Jugadores",
        "matchup_bottom_line": "Resumen del Duelo (Net Points)",
        "total_edge": "Balance Total de {team}",
        "pts_unit": "pts",
        "overall_advantage": "Ventaja Global",
        "key_driver": "Factor Clave",
        "team_vs_lg_baseline": "Equipo vs Referencia de Liga (Net Points)",
        "net_impact_label": "Impacto Neto de {team}",
        "strongest_area": "Punto Fuerte",
        "biggest_liability": "Punto Débil",
        "season_long_edge": "Balance de Temporada (Net Points)",
        "key_difference": "Diferencia Clave",

        "sit_edge_100": "Ventaja Situacional (Por 100 Posesiones)",
        "sit_pts_100": "{team} Pts Sit./100",
        "sit_advantage": "Ventaja Situacional",
        "sit_profile_100": "Perfil Situacional (Por 100 Posesiones)",
        "total_sit_100": "{team} Total Sit. (Por 100)",
        "vs_lg_avg": "vs Media Liga",
        "tier_elite": "Élite",
        "tier_above": "Por encima media",
        "tier_below": "- Por debajo media",
        "tier_bottom": "- Cola",

        "f4_season_profile": "Perfil 4-Factors (Temporada)",
        "off_identity": "Identidad Ofensiva",
        "def_identity": "Identidad Defensiva (Permitido)",
        "f4_matchup_identity": "Identidad 4-Factors del Duelo",
        "col_factor": "Factor",
        "col_advantage": "Ventaja",

        "min_gp_slider": "Mín. Partidos Jugados",
        "select_team_profile": "Seleccionar Perfil de Equipo",
        "metric_perspective": "Perspectiva Individual",
        "mview_table": "Tabla de Impacto",
        "mview_radar": "Radar de Tiro",
        "mview_trend": "Tendencia Temporada",
        "no_data_found": "No se encontraron datos.",
        "player_gp_note": "**Nota:** Los jugadores con menos partidos pueden tener Net Points más volátiles. Usa el deslizador para filtrar por partidos jugados.",
        "no_radar_data": "No hay datos de jugador disponibles para el radar.",
        "off_attr_for": "Atribución Ofensiva para {player}",
        "total_shot_net": "Tiro Neto Total",
        "finishing_radar": "Finalización (Suma Radar)",
        "spacing_creation": "Espaciado / Creación",
        "radar_empty": "Los datos de zonas de tiro para {player} están vacíos (0/0 tiros).",
        "radar_link_warn": "No se pudieron enlazar las zonas de tiro para {player}.",
        "radar_err": "Error en el Radar: {err}",

        "no_trend_data": "No hay datos de jugador disponibles para la tendencia.",
        "select_player_trend": "Seleccionar Jugador para Tendencia:",
        "extracting_metrics": "Extrayendo métricas partido a partido...",
        "no_trend_games": "No se encontraron datos partido a partido para {player}.",
        "cumulative_plot": "Gráfico Acumulado",
        "perspective_label": "Perspectiva",
        "p_net": "Neto",
        "p_off": "Ataque",
        "p_def": "Defensa",
        "metric_label": "Métrica",
        "stat_not_matched": "No se encontró la estadística '{metric}'.",
        "select_round_range": "Seleccionar Rango de Jornadas",
        "show_running_avg": "Mostrar Línea de Media Móvil",
        "color_by_outcome": "Colorear Puntos por Resultado",
        "trend_title": "{player} - Tendencia {persp} {metric}",
        "trace_game_level": "Partido a partido: {metric}",
        "trace_cum_sum": "Suma Acumulada",
        "trace_running_avg": "Media Móvil",
        "trace_avg_pace": "Ritmo Medio",
        "hover_value": "Valor",
        "hover_cum": "Acumulado",

        "scouting_interp": "Interpretación de Scouting",
        "team_impact_title": "Impacto de {team}",
        "word_contribution": "aportación",
        "word_cost": "coste",
        "word_advantage": "ventaja",
        "word_disadvantage": "desventaja",
        "better_worse_than": " ({t1} es {diff:+.2f} pts mejor/peor que {t2})",
        "pts_better": " ({team} fue {diff:+.2f} pts mejor)",
        "vs_lg_avg_short": " vs Media Liga",
        "lg_baseline": "Referencia de Liga",
        "lg_baseline_desc": "La Media de la Liga es el referente 0.00. Los valores de la izquierda muestran cuánto se desvía este equipo del rendimiento típico de la liga.",
        "final_match_summary": "Resumen Final del Partido",
        "real_score_diff": "Diferencia Real en el Marcador",
        "f4_net_diff": "Diferencia 4F Net Points",
        "f4_diff_note": "Nota: La diferencia 4F Net refleja tiro, rebotes, pérdidas y tiros libres respecto al valor esperado.",
        "off_def_breakdown": "Desglose Neto Ataque vs Defensa",
        "home_tag": "Local",
        "away_tag": "Visitante",
        "lg_avg_zero_desc": "Por definición, la Media de la Liga tiene un Impacto Neto de 0.00 porque es la base de todos los cálculos.",
        "net_short": "Neto",
        "off_short": "Atq",
        "def_short": "Def",
    },

    "EN": {
        "lang_label": "Language",
        "sidebar_league": "League",
        "sidebar_season": "Season",
        "sidebar_title": "Scouting 4F",
        "sidebar_view_mode": "View Mode",
        "sidebar_analysis_cat": "Analysis Category",
        "sidebar_avg_divisor": "Player Stats Divisor",

        "mode_home": "Home",
        "mode_season_agg": "Season Aggregates per Team",
        "mode_h2h": "Head to Head Matchup",
        "mode_boxscores": "Games Boxscores",
        "mode_team_perf": "Team Performance by Game",
        "mode_standings": "Overall League Standings",

        "cat_net_points": "4-Factors Net Points",
        "cat_classic": "4-Factors Classic",

        "avg_player_gp": "Scouting (Player GP)",
        "avg_team_gp": "Season Value (Team GP)",

        "sys_benchmarks": "System & Benchmarks",
        "refresh_index": "Refresh Data Index",
        "lg_benchmarks": "League Benchmarks",
        "effic_label": "Effic:",
        "or_label": "OR%:",

        "home_title": "Basketball 4-Factors Scouting",
        "home_subtitle": "Advanced Analytics & Situational Performance Tool",
        "home_get_started": "Get Started",
        "home_get_started_body": """
1. **Select a League** and **Season** in the sidebar.
2. **Choose a View Mode**:
    * **Season Aggregate**: Compare a team against the averages in the league.
    * **Head to Head Matchup**: Directly compare two teams.
    * **Game Boxscore**: Deep dive into a specific past game.
    * **Team Performance**: Track a team's trends round-by-round.
    * **League Standings**: See the full league heatmap.
""",
        "home_categories": "Analysis Categories",
        "home_categories_body": """
* **4-Factors Net Points**: Point-value impact of Shooting, Turnovers, Rebounding, and FTs.
* **4F Classic + Situational Points**: Traditional 4-Factor percentages and situational scoring (Fast Break, 2nd Chance and Points off Turnovers).
* **Individual Stats**: Track player impact game-by-game or league-wide.
* **Radar View**: Inside the players tab, a radar view breaks down the Offensive Shooting Net Points added across 5 zones: Rim, Paint, Mid-Range, Corner 3, and Above Break 3. This helps identify if a player's shooting impact is concentrated in specific areas or more balanced across the court. It also shows their assisted / spacing impact.
""",
        "home_glossary_title": "Methodology & Glossary",
        "tab_gen": "General Concepts",
        "tab_4f": "4-Factors Net Points",
        "tab_sit": "Situational Stats",

        "gl_effic_title": "League Efficiency (Effic)",
        "gl_effic_desc": "The baseline points scored per possession across the entire league for the selected season. Used as the 'multiplier' for Net Point costs. The value for each league is located in the sidebar in the System & Benchmarks section.",
        "gl_or_title": "OR% (Offensive Rebound %)",
        "gl_or_desc": "The percentage of available offensive rebounds grabbed by the attacking team. Used to calculate the value of a single rebound. The value for each league is located in the sidebar in the System & Benchmarks section.",
        "gl_4f_info": "The 4-Factors Net Points model from Dean Oliver translates percentages into actual points won or lost relative to a league-average performance.",
        "gl_shoot_title": "Shooting Net",
        "gl_shoot_desc": "Measures how many points a team made/saved via field goal accuracy compared to a league-average shooter taking the same number of shots. On offense a shooter gets 60% of the credit, the assistant gets 30%, and on-court teammates share 10%. On defense, a blocker gets 80% and on-court teammates share 20%.",
        "gl_tov_title": "Turnovers Net",
        "gl_tov_desc": "Calculates the point cost of possessions lost. Each turnover 'costs' the team the average value of a possession (Lg. Effic). On offense, the player turning the ball over gets 100% (20% each on-court for team TOs). On defense, a stealer gets 90% and teammates share 10% (20% each on team TOs).",
        "gl_reb_title": "Rebounding Net",
        "gl_reb_desc": "Measures the impact of second possessions weighted by the league's overall rebounding efficiency. Both on offense and defense the rebounder gets 40% of the credit while on-court teammates divide the remaining 60%.",
        "gl_ft_title": "Free Throws Net",
        "gl_ft_desc": "The difference between actual points made at the line and expected points based on league average FT volume and efficiency. On offense the FT shooter gets 100%; on defense on-court players get 20% each.",
        "gl_top_title": "Points off Turnovers (TO-P)",
        "gl_top_desc": "Points scored on any possession that was initiated by an opponent's turnover.",
        "gl_2nd_title": "2nd Chance Points (2nd-C)",
        "gl_2nd_desc": "Points scored within 8 seconds immediately following an offensive rebound.",
        "gl_fb_title": "Fast Break Points (FB-P)",
        "gl_fb_desc": "Points scored on a play within 8 seconds of a defensive rebound, steal, or opponent's made basket. Includes points from FTs after a foul.",
        "gl_tiers_title": "Tier Benchmarks (vs League Avg)",
        "gl_tiers_desc": "In the dashboard, we categorize the Situational Edge into 4 tiers:",
        "gl_tiers_code": "Elite (>+4pts) | Above Avg (>0pts) | Below Avg (0 to -4pts) | Bottom Tier (<-4pts)",

        "factor_Shooting": "Shooting",
        "factor_Rebounding": "Rebounding",
        "factor_Turnovers": "Turnovers",
        "factor_Free Throws": "Free Throws",

        "sit_to_100": "Pts off TO (Per 100)",
        "sit_2nd_100": "2nd Chance (Per 100)",
        "sit_fb_100": "Fast Break (Per 100)",
        "no_sit_pts": "NO POINTS RECORDED IN THESE CATEGORIES",

        "zone_rim": "Rim",
        "zone_paint": "Paint",
        "zone_mr": "Mid-Range",
        "zone_cor3": "Corner 3",
        "zone_atb3": "Above Break 3",

        "no_player_data_for": "No player data found for {title}",
        "rank_by": "Rank By:",
        "col_player": "Player",

        "league_average": "League Average",
        "select_team": "Select Team",
        "filter_opps": "Filter Opponents by Win Quality",
        "tier_all": "All Teams",
        "tier_top5": "Top 5 Teams",
        "tier_bot5": "Bottom 5 Teams",
        "tier_mid": "Middle Teams",
        "compare_with": "Compare With",
        "season_profile": "Season Profile",
        "vs_prefix": "vs",

        "home_team": "Home Team",
        "away_team": "Away Team",
        "no_matchups_found": "**No Matchups Found:** {t1} and {t2} have not played against each other in the {season} {league} season.",
        "avail_h2h_rivals": "**Available H2H rivals for {t1}:**",
        "h2h_profile": "H2H Profile",
        "avg_per_game": "Average per Game",
        "games_in_h2h": "**Games included in this H2H aggregate:**",

        "phase_group": "Phase / Group",
        "round_label": "Round",
        "game_label": "Game",
        "game_load_err": "Game data could not be loaded for path: {path}",
        "boxscore_title": "4-Factors Impact",

        "select_phase": "Select Phase",
        "no_teams_phase": "No teams found for this phase.",
        "no_games_phase": "No games found for this team in the selected phase.",
        "scouting_report": "Scouting Report",
        "season_label": "Season",
        "filter_games": "Filter Games",
        "game_result": "Game Result",
        "venue_label": "Venue",
        "res_win": "Win",
        "res_loss": "Loss",
        "venue_home": "Home",
        "venue_away": "Away",
        "round_range": "Round Range",
        "refine_rivals": "Refine Rivals",
        "all_rivals": "All Rivals",
        "specific_rivals": "Specific Rivals:",
        "no_games_filter": "No games match this filter combination.",

        "tab_team_perf": "Team Performance",
        "tab_player_perf": "Player Performance",
        "analysis_perspective": "Analysis Perspective",
        "persp_net": "Net Impact",
        "persp_off": "Offensive Impact",
        "persp_def": "Defensive Impact",
        "classic_pace_note": "**Note:** Situational points (Fast Break, 2nd Chance, TO-Pts) are standardized to **Per 100 Possessions** to compare performance across different game paces.",
        "select_player": "Select Player",
        "show_off_def": "Show Offense/Defense Breakdown",
        "show_shoot_split": "Show 2P/3P Shooting Split",
        "no_player_game_data": "No game data recorded for {player} within the selected round range or filter combinations.",
        "highlight_trend": "Highlight Trend:",
        "no_player_logs": "No player logs found inside individual game files.",

        "overall_season": "Overall Season",
        "metric_view": "Metric View",
        "standings_toggle_note": "**Note:** This toggle updates the **Team Standings** table. Use the checkboxes inside the **Player Leaderboard** tab to expand individual stats.",
        "tab_team_standings": "Team Standings",
        "tab_player_leaderboard": "Player Leaderboard",
        "standings_net_caption": "Standardizes situational points to Per 100 Possessions.",
        "standings_classic_caption": "**Note:** Situational points (Fast Break, 2nd Chance, TO-Pts) are standardized to **Per 100 Possessions** for fair league-wide ranking.",
        "calc_standings": "Calculating team standings...",
        "no_data_for": "No data found for {phase}",
        "rank_teams_by": "Rank Teams By:",
        "min_gp_input": "Min. Games Played (GP)",
        "min_gp_note": "Note: Displaying players with a minimum of {min_gp} games played.",
        "gathering_players": "Gathering league-wide player data...",
        "no_players_min_gp": "No individual player data found with at least {min_gp} games played.",
        "lb_title_net": "Player Leaderboard - Net Points",
        "lb_title_classic": "Player Leaderboard - Classic Stats",

        "view_perspective": "View Perspective",
        "tab_team_comp": "Team Comparison",
        "tab_player_impact": "Player Impact",
        "matchup_bottom_line": "Matchup Bottom Line (Net Points)",
        "total_edge": "{team} Total Edge",
        "pts_unit": "pts",
        "overall_advantage": "Overall Advantage",
        "key_driver": "Key Driver",
        "team_vs_lg_baseline": "Team vs League Baseline (Net Points)",
        "net_impact_label": "{team} Net Impact",
        "strongest_area": "Strongest Area",
        "biggest_liability": "Biggest Liability",
        "season_long_edge": "Season-Long Net Points Edge",
        "key_difference": "Key Difference",

        "sit_edge_100": "Situational Scoring Edge (Per 100 Possessions)",
        "sit_pts_100": "{team} Sit. Pts/100",
        "sit_advantage": "Sit. Advantage",
        "sit_profile_100": "Situational Profile (Per 100 Possessions)",
        "total_sit_100": "{team} Total Sit. (Per 100)",
        "vs_lg_avg": "vs League Avg",
        "tier_elite": "Elite",
        "tier_above": "Above Avg",
        "tier_below": "- Below Avg",
        "tier_bottom": "- Bottom Tier",

        "f4_season_profile": "4-Factors Season Profile",
        "off_identity": "Offensive Identity",
        "def_identity": "Defensive Identity (Allowed)",
        "f4_matchup_identity": "4-Factors Matchup Identity",
        "col_factor": "Factor",
        "col_advantage": "Advantage",

        "min_gp_slider": "Min. Games Played",
        "select_team_profile": "Select Team Profile",
        "metric_perspective": "Metric Perspective",
        "mview_table": "Impact Table",
        "mview_radar": "Shot Radar",
        "mview_trend": "Season Trend",
        "no_data_found": "No data found.",
        "player_gp_note": "**Note:** Players with fewer games may have more volatile Net Points. Use the slider to filter by Games Played.",
        "no_radar_data": "No player data available for radar.",
        "off_attr_for": "Offensive Attribution for {player}",
        "total_shot_net": "Total Shot Net",
        "finishing_radar": "Finishing (Radar Sum)",
        "spacing_creation": "Spacing/Creation",
        "radar_empty": "Shot zone data for {player} is empty (0/0 shots).",
        "radar_link_warn": "Could not link shot zone data for {player}.",
        "radar_err": "Radar Error: {err}",

        "no_trend_data": "No player data available for season trend.",
        "select_player_trend": "Select Player for Trend:",
        "extracting_metrics": "Extracting performance metrics...",
        "no_trend_games": "No game-by-game data found for {player} in the current selection.",
        "cumulative_plot": "Cumulative Plot",
        "perspective_label": "Perspective",
        "p_net": "Net",
        "p_off": "Offense",
        "p_def": "Defense",
        "metric_label": "Metric",
        "stat_not_matched": "Stat '{metric}' could not be matched.",
        "select_round_range": "Select Round Range",
        "show_running_avg": "Show Running Average Line",
        "color_by_outcome": "Color Markers by Outcome",
        "trend_title": "{player} - {persp} {metric} Trend",
        "trace_game_level": "Game-level {metric}",
        "trace_cum_sum": "Cumulative Running Sum",
        "trace_running_avg": "Running Avg",
        "trace_avg_pace": "Average Pace",
        "hover_value": "Value",
        "hover_cum": "Cumulative",

        "scouting_interp": "Scouting Interpretation",
        "team_impact_title": "{team} Impact",
        "word_contribution": "contribution",
        "word_cost": "cost",
        "word_advantage": "advantage",
        "word_disadvantage": "disadvantage",
        "better_worse_than": " ({t1} is {diff:+.2f} pts better/worse than {t2})",
        "pts_better": " ({team} was {diff:+.2f} pts better)",
        "vs_lg_avg_short": " vs League Avg",
        "lg_baseline": "League Baseline",
        "lg_baseline_desc": "The League Average is the 0.00 benchmark. Values on the left show how much this team deviates from the typical league performance.",
        "final_match_summary": "Final Match Summary",
        "real_score_diff": "Real Score Difference",
        "f4_net_diff": "4F Net Points Difference",
        "f4_diff_note": "Note: The 4F Net Difference accounts for shooting, rebounding, and turnovers.",
        "off_def_breakdown": "Offense vs Defense Net Breakdown",
        "home_tag": "Home",
        "away_tag": "Away",
        "lg_avg_zero_desc": "By definition, the League Average has 0.00 Net Impact because it is the baseline for all calculations.",
        "net_short": "Net",
        "off_short": "Off",
        "def_short": "Def",
    },
}

COL_LABELS = {
    "CA": {
        "POS": "Pos", "PLAYER": "Jugador", "TEAM_NAME": "Equip", "TEAM": "Equip", "GP": "PJ",
        "TOTAL_NP": "Total NP", "OFF_NP": "Atac NP", "DEF_NP": "Def NP",
        "NET POINTS": "Net Points", "TOTAL NP": "Total NP",
        "SHOOTING": "Tir", "TURNOVERS": "Pèrdues", "REBOUNDING": "Rebot", "FREE THROWS": "Tirs Lliures",
        "NET_SHOOTING": "Net Tir", "OFF_SHOOTING": "Atac Tir", "DEF_SHOOTING": "Def Tir",
        "NET_TOV": "Net Pèrd.", "OFF_TOV": "Atac Pèrd.", "DEF_TOV": "Def Pèrd.",
        "NET_ORB": "Net Reb.", "OFF_ORB": "Atac Reb.", "DEF_ORB": "Def Reb.",
        "NET_FT": "Net TL", "OFF_FT": "Atac TL", "DEF_FT": "Def TL",
        "OFF_2P": "Atac 2P", "OFF_3P": "Atac 3P", "DEF_2P": "Def 2P", "DEF_3P": "Def 3P",
        "PTS": "PTS", "PLAYS": "Jugades", "PTS/PLAY": "Pts/Jugada",
        "PTS_OFF_TO": "Pts post-Pèrd.", "PTS OFF TO": "Pts post-Pèrd.",
        "2ND_CHANCE": "2a Oport.", "2ND CHANCE": "2a Oport.",
        "FAST_BREAK": "Contraatac", "FAST BREAK": "Contraatac",
        "ROUND": "Jornada", "MATCHUP": "Partit", "OPP_LOGO": "Rival",
        "OPP EFG%": "Riv eFG%", "OPP TO%": "Riv TO%", "OPP ORB%": "Riv ORB%", "OPP FTR": "Riv FTR",
        "DR%": "DR%",
    },
    "ES": {
        "POS": "Pos", "PLAYER": "Jugador", "TEAM_NAME": "Equipo", "TEAM": "Equipo", "GP": "PJ",
        "TOTAL_NP": "Total NP", "OFF_NP": "Atq NP", "DEF_NP": "Def NP",
        "NET POINTS": "Net Points", "TOTAL NP": "Total NP",
        "SHOOTING": "Tiro", "TURNOVERS": "Pérdidas", "REBOUNDING": "Rebote", "FREE THROWS": "Tiros Libres",
        "NET_SHOOTING": "Net Tiro", "OFF_SHOOTING": "Atq Tiro", "DEF_SHOOTING": "Def Tiro",
        "NET_TOV": "Net Pérd.", "OFF_TOV": "Atq Pérd.", "DEF_TOV": "Def Pérd.",
        "NET_ORB": "Net Reb.", "OFF_ORB": "Atq Reb.", "DEF_ORB": "Def Reb.",
        "NET_FT": "Net TL", "OFF_FT": "Atq TL", "DEF_FT": "Def TL",
        "OFF_2P": "Atq 2P", "OFF_3P": "Atq 3P", "DEF_2P": "Def 2P", "DEF_3P": "Def 3P",
        "PTS": "PTS", "PLAYS": "Jugadas", "PTS/PLAY": "Pts/Jugada",
        "PTS_OFF_TO": "Pts tras Pérd.", "PTS OFF TO": "Pts tras Pérd.",
        "2ND_CHANCE": "2ª Oport.", "2ND CHANCE": "2ª Oport.",
        "FAST_BREAK": "Contraataque", "FAST BREAK": "Contraataque",
        "ROUND": "Jornada", "MATCHUP": "Partido", "OPP_LOGO": "Rival",
        "OPP EFG%": "Riv eFG%", "OPP TO%": "Riv TO%", "OPP ORB%": "Riv ORB%", "OPP FTR": "Riv FTR",
        "DR%": "DR%",
    },
    "EN": {
        "TEAM_NAME": "Team",
        "PTS_OFF_TO": "Pts off TO",
        "2ND_CHANCE": "2nd Chance",
        "FAST_BREAK": "Fast Break",
        "DR%": "DR%",
    },
}


def t(key, **kwargs):
    lang = st.session_state.get("lang", "CA")
    text = TRANSLATIONS.get(lang, TRANSLATIONS["EN"]).get(key, TRANSLATIONS["EN"].get(key, key))
    if kwargs:
        try:
            return text.format(**kwargs)
        except Exception:
            return text
    return text


def col_label(col_name):
    lang = st.session_state.get("lang", "CA")
    c_str = str(col_name)
    return COL_LABELS.get(lang, {}).get(c_str.upper().strip(), c_str)

FOOTER_TRANSLATIONS = {
    "CA": {
        "footer_expander_title": "Guia de Metodologia i Càlcul d'aquesta Secció",

        "footer_team_net_points": """
**Com es llegeix aquest gràfic (4-Factors Net Points)**
* **Referència actual de la lliga:** Eficiència = `{lg_effic}` pts/possessió | Rebot Ofensiu (RO%) = `{lg_orb}`.
* **Significat del 0.00:**
  * *Agregats de Temporada:* el `0.00` és la mitjana de la lliga. Valors positius (`+`) sumen punts per sobre d'un equip mitjà; negatius (`-`) en resten. El valor total combina **Atac vs Lliga + Defensa vs Lliga**.
  * *Enfrontament Directe (H2H):* és un sistema de suma zero (`Atac Equip A vs Lliga - Atac Equip B vs Lliga`). El que guanya un ho perd l'altre.
  * *Estadística de Partit (Boxscore):* punts nets generats per cada equip en aquell partit concret respecte a l'eficiència base de la lliga.

**Fórmules exactes dels 4 Factors**
* **Tir (Shooting):** `Punts TC - (FGM × {lg_effic}) - ((1 - {lg_orb}) × Tirs_Fallats × {lg_effic})`. Premia l'encert i penalitza les fallades ponderades per la probabilitat de no agafar el rebot ofensiu.
* **Pèrdues (Turnovers):** `-{lg_effic} × TOV`. Cada pèrdua costa directament el valor d'una possessió mitjana.
* **Rebot (Rebounding):** `((1 - {lg_orb}) × ORB - {lg_orb} × DRB_Rival) × {lg_effic}`. Suma pel rebot ofensiu propi i resta pel rebot defensiu cedit al rival.
* **Tirs Lliures (Free Throws):** `FTM - (0.40 × FTA × {lg_effic}) + (0.06 × TL_Fallats × {lg_effic})`. Compara els punts anotats des del tir lliure amb el cost esperat d'aquestes possessions.
""",

        "footer_team_classic": """
**Com es llegeixen aquestes dades (4-Factors Clàssic i Situacionals)**
* **Ajust Per 100 Possessions (gràfic superior):** les possessions s'estimen com `FGA + 0.44 × FTA - ORB + TOV`. Estandarditzar a 100 possessions permet comparar equips de ritme alt i lent en igualtat de condicions.
  * *Nivells vs Lliga (línia grisa):* Elit (`> +4.0`), Per sobre mitjana (`0 a +4.0`), Per sota (`0 a -4.0`), Cua (`< -4.0`).
* **Identitat dels 4 Factors (taules inferiors):**
  * **`eFG%`** *(Effective FG%)*: `(FGM + 0.5 × 3PM) / FGA` *(Mitjana lliga: `{avg_efg}`)*. Valora els triples un 50% més.
  * **`TO%`** *(Turnover %)*: `TOV / (FGA + 0.44 × FTA + TOV)` *(Mitjana lliga: `{avg_to}`)*. % de possessions perdudes *(en atac, com més baix millor)*.
  * **`ORB%`** *(Offensive Rebound %)*: `ORB / (ORB + DRB_Rival)`. % de rebots ofensius disponibles capturats.
  * **`FTR`** *(Free Throw Rate)*: `FTM / FGA` *(Mitjana lliga: `{avg_ftr}`)*. Tirs lliures **anotats** per cada tir de camp intentat.
* **Colors d'Avantatge (`Gap`):** **Vermell** = avantatge favorable (en defensa, forçar més `Opp TO%` és vermell; permetre més `Opp eFG%`, `Opp ORB%` o `Opp FTR` és **Blau**).
""",

        "footer_player_table_net": """
**Com s'interpreta la Taula Individual (Net Points)**
* **Divisor seleccionat:** *Scouting (PJ del Jugador)* mostra la mitjana en els partits jugats pel jugador; *Valor Temporada (PJ d'Equip)* divideix pels partits totals de l'equip (reflecteix l'aportació global a la temporada penalitzant absències).
* **Repartiment de crèdit del model:**
  * *Tir:* en atac **60%** tirador, **30%** assistent, **10%** companys en pista; en defensa **80%** taponador, **20%** pista.
  * *Pèrdues:* en atac **100%** qui perd (o 20% cadascú en pèrdues d'equip); en defensa **90%** recuperador, **10%** pista.
  * *Rebot:* **40%** rebotejador, **60%** companys en pista (tant en atac com en defensa).
  * *Tirs Lliures:* **100%** llançador en atac; **20%** cada jugador en pista en defensa.
* **Codi de colors dels textos (Outliers d'aquesta vista):**
  * `Total_NP`, `Off_NP` i factors nets: **Vermell** `≥ {np_hi}` | **Blau** `≤ {np_lo}`.
  * `Def_NP`: **Vermell** `≥ {def_hi}` | **Blau** `≤ {def_lo}` *(marge més estricte perquè la defensa és col·lectiva)*.
""",

        "footer_player_table_classic": """
**Com s'interpreta la Taula Individual (Estadístiques Clàssiques)**
* **Divisor seleccionat:** *Scouting (PJ del Jugador)* fa la mitjana sobre els partits jugats pel jugador; *Valor Temporada (PJ d'Equip)* divideix pels partits de l'equip.
* **Fórmules principals:**
  * **`USG%`**: `((FGA + 0.44·FTA + TOV) × (Team_MP / 5)) / (MIN × (Team_FGA + 0.44·Team_FTA + Team_TOV))` — % de jugades finalitzades pel jugador mentre és a pista.
  * **`TS%`**: `PTS / (2 × (FGA + 0.44 × FTA))` — Eficiència real de tir incloent tirs lliures.
  * **`OR%`**: `(ORB × (Team_MP / 5)) / (MIN × (Team_ORB + Opp_DRB))` — % de rebots ofensius disponibles capturats mentre juga.
  * **`DR%`**: `(DRB × (Team_MP / 5)) / (MIN × (Team_DRB + Opp_ORB))` — % de rebots defensius disponibles capturats mentre juga (Vermell `≥ 22%` temporada / `≥ 28%` partit).
  * **`Pts/Play`**: Punts anotats dividits per jugades finalitzades (`Plays`).
* **Codi de colors (Outliers d'aquesta vista):**
  * **Vermell (Elit) / Blau (Risc):** `USG%` (`≥ {usg_hi}` / `≤ {usg_lo}`), `eFG%` (ref. lliga `{avg_efg}` ± `{efg_m}`), `TS%` (± `{efg_m}`), `TO%` (ref. `{avg_to}` ± `{to_m}`), `OR%` (`≥ {or_hi}`), `FTR` (`≥ {ftr_hi}`), `AST/TO` (`≥ {ast_hi}` / `≤ {ast_lo}`), `Pts/Play` (`≥ 1.20` / `≤ 0.85`), Situacionals (`≥ {sit_hi}` / `≤ 0.50`).
""",

        "footer_player_radar": """
**Com es llegeix el Radar de Tir i l'Atribució Ofensiva**
* **Càlcul per zona (`Aro`, `Pintura`, `Mitja Distància`, `Triple Cantonada`, `Triple Frontal/45°`):**
  Es calculen els Net Points de finalització a cada zona amb la fórmula de la lliga (`LgEffic = {lg_effic}`, `RO% = {lg_orb}`) i es multipliquen per **`0.60`** (el 60% del crèdit que correspon al tirador), dividits pels partits jugats (`GP`).
* **La línia grisa interior és el `0.00`:** els vèrtexs cap enfora sumen valor positiu; cap endins en resten.
* **Les 3 mètriques inferiors:**
  * **Tir Net Total:** suma d'`Atac 2P + Atac 3P` del model complet de Net Points.
  * **Finalització (Suma Radar):** suma exacta dels 5 radis del radar (valor pur d'anotar o fallar els propis tirs).
  * **Espaiament / Creació:** `Tir Net Total - Finalització`. Representa el valor que genera (o resta) sense tirar ell: **assistències (30%) + espaiament/presència en pista (10%)**.
""",

        "footer_player_trend": """
**Com es llegeix la Tendència de Temporada**
* **Mode partit a partit:** cada punt és l'actuació en aquella jornada. L'ombra vermella indica valors positius (`> 0`) i la blava negatius (`< 0`). Si actives *Acolorir Punts per Resultat*, **vermell = victòria** i **blau = derrota**.
* **Gràfic Acumulat:** suma progressiva de la mètrica al llarg del tram seleccionat.
* **Línia discontínua grisa:** en mode normal mostra la *Mitjana Mòbil* fins a cada jornada; en mode acumulat mostra el *Ritme Mitjà* constant per comparar si l'últim tram accelera o frena.
""",

        "footer_perf_team": """
**Com es llegeix Rendiment per Partit (Equip)**
* **Filtres superiors:** pots aïllar partits per resultat, pista (local/visitant), rang de jornades o rivals concrets per detectar patrons (ex: què canvia quan l'equip perd fora de casa).
* **Mode Net Points:** calcula els factors amb la referència de la lliga (`LgEffic = {lg_effic}`, `RO% = {lg_orb}`). En *Impacte Net* suma atac propi + defensa (`-Def`); en *Ofensiu* o *Defensiu* mostra cada vessant per separat.
* **Mode Clàssic:** els punts situacionals (`Pts post-Pèrd.`, `2a Oport.`, `Contraatac`) estan normalitzats **Per 100 Possessions** per poder comparar partits ràpids i lents.
""",

        "footer_perf_player": """
**Com es llegeix Rendiment per Partit (Jugador)**
* **Mostra de partit individual:** cada fila correspon a un únic partit del tram filtrat.
* **Ressaltar Tendència:** pinta de color la columna seleccionada per detectar ràpidament ratxes o caigudes de rendiment.
* **Outliers aplicats (llindars de partit únic):** `Total/Off NP` (**Vermell** `≥ {np_hi}` | **Blau** `≤ {np_lo}`), `Def NP` (`≥ {def_hi}` | `≤ {def_lo}`), `USG%` (`≥ {usg_hi}` | `≤ {usg_lo}`), `eFG%` (± `{efg_m}`), `TO%` (± `{to_m}`).
""",

        "footer_standings_team": """
**Com es llegeix la Classificació d'Equips**
* **Mode Net Points (`LgEffic = {lg_effic}`, `RO% = {lg_orb}`):** valora cada equip respecte a la mitjana de la lliga (`0.00`). En *Impacte Net* suma atac i defensa; la divisió `2P / 3P` desglossa el `Tir Net` entre tirs de 2 i triples.
* **Mode Clàssic:** tots els punts situacionals estan ajustats **Per 100 Possessions**. En *Impacte Net*, les columnes amb **`Δ`** mostren la diferència `Atac propi - Permès al rival`.
* **Ordenació intel·ligent:** si ordenes per pèrdues (`TO%`, `ΔTO%`) o per mètriques defensives permeses (`Opp eFG%`, `Opp ORB%`, `Opp FTR`, punts permesos), l'app ordena automàticament de menor a major perquè el **millor equip** surti sempre en posició `#1`.
""",

        "footer_standings_players": """
**Com es llegeix el Rànquing de Jugadors (Top 100)**
* **Filtre `Mín. PJ`:** evita que jugadors amb 1 o 2 partits excepcionals distorsionin el rànquing de tota la lliga.
* **Divisor (`Scouting` vs `Valor Temporada`):** tria a la barra lateral si vols ordenar per rendiment per partit jugat o per pes real en el total de la temporada de l'equip.
* **Outliers aplicats (llindars de temporada):** `Total/Off NP` (**Vermell** `≥ {np_hi}` | **Blau** `≤ {np_lo}`), `Def NP` (`≥ {def_hi}` | `≤ {def_lo}`), `USG%` (`≥ {usg_hi}` | `≤ {usg_lo}`), `eFG%` (± `{efg_m}`), `TO%` (± `{to_m}`).
""",
    },

    "ES": {
        "footer_expander_title": "Guía de Metodología y Cálculo de esta Sección",

        "footer_team_net_points": """
**Cómo se lee este gráfico (4-Factors Net Points)**
* **Referencia actual de la liga:** Eficiencia = `{lg_effic}` pts/posesión | Rebote Ofensivo (RO%) = `{lg_orb}`.
* **Significado del 0.00:**
  * *Agregados de Temporada:* el `0.00` es la media de la liga. Valores positivos (`+`) suman puntos por encima de un equipo medio; negativos (`-`) restan. El total combina **Ataque vs Liga + Defensa vs Liga**.
  * *Cara a Cara (H2H):* es un sistema de suma cero (`Ataque Equipo A vs Liga - Ataque Equipo B vs Liga`). Lo que gana uno lo pierde el otro.
  * *Estadística de Partido (Boxscore):* puntos netos generados por cada equipo en ese partido concreto respecto a la eficiencia base de la liga.

**Fórmulas exactas de los 4 Factores**
* **Tiro (Shooting):** `Puntos TC - (FGM × {lg_effic}) - ((1 - {lg_orb}) × Tiros_Fallados × {lg_effic})`. Premia el acierto y penaliza los fallos ponderados por la probabilidad de no capturar el rebote ofensivo.
* **Pérdidas (Turnovers):** `-{lg_effic} × TOV`. Cada pérdida cuesta directamente el valor de una posesión media.
* **Rebote (Rebounding):** `((1 - {lg_orb}) × ORB - {lg_orb} × DRB_Rival) × {lg_effic}`. Suma por rebote ofensivo propio y resta por rebote defensivo cedido al rival.
* **Tiros Libres (Free Throws):** `FTM - (0.40 × FTA × {lg_effic}) + (0.06 × TL_Fallados × {lg_effic})`. Compara los puntos anotados desde el tiro libre frente al coste esperado de esas posesiones.
""",

        "footer_team_classic": """
**Cómo se leen estos datos (4-Factors Clásico y Situacionales)**
* **Ajuste Por 100 Posesiones (gráfico superior):** las posesiones se estiman como `FGA + 0.44 × FTA - ORB + TOV`. Estandarizar a 100 posesiones permite comparar equipos de ritmo rápido y lento en igualdad de condiciones.
  * *Niveles vs Liga (línea gris):* Élite (`> +4.0`), Por encima media (`0 a +4.0`), Por debajo (`0 a -4.0`), Cola (`< -4.0`).
* **Identidad de los 4 Factores (tablas inferiores):**
  * **`eFG%`** *(Effective FG%)*: `(FGM + 0.5 × 3PM) / FGA` *(Media liga: `{avg_efg}`)*. Valora los triples un 50% más.
  * **`TO%`** *(Turnover %)*: `TOV / (FGA + 0.44 × FTA + TOV)` *(Media liga: `{avg_to}`)*. % de posesiones perdidas *(en ataque, cuanto más bajo mejor)*.
  * **`ORB%`** *(Offensive Rebound %)*: `ORB / (ORB + DRB_Rival)`. % de rebotes ofensivos disponibles capturados.
  * **`FTR`** *(Free Throw Rate)*: `FTM / FGA` *(Media liga: `{avg_ftr}`)*. Tiros libres **anotados** por cada tiro de campo intentado.
* **Colores de Ventaja (`Gap`):** **Rojo** = ventaja favorable (en defensa, forzar más `Opp TO%` es rojo; permitir más `Opp eFG%`, `Opp ORB%` o `Opp FTR` es **Azul**).
""",

        "footer_player_table_net": """
**Cómo se interpreta la Tabla Individual (Net Points)**
* **Divisor seleccionado:** *Scouting (PJ del Jugador)* muestra la media en los partidos jugados por el jugador; *Valor Temporada (PJ de Equipo)* divide entre los partidos totales del equipo (refleja la aportación global penalizando ausencias).
* **Reparto de crédito del modelo:**
  * *Tiro:* en ataque **60%** tirador, **30%** asistente, **10%** compañeros en pista; en defensa **80%** taponador, **20%** pista.
  * *Pérdidas:* en ataque **100%** quien pierde (o 20% cada uno en pérdidas de equipo); en defensa **90%** recuperador, **10%** pista.
  * *Rebote:* **40%** reboteador, **60%** compañeros en pista (tanto en ataque como en defensa).
  * *Tiros Libres:* **100%** lanzador en ataque; **20%** cada jugador en pista en defensa.
* **Código de colores de los textos (Outliers de esta vista):**
  * `Total_NP`, `Off_NP` y factores netos: **Rojo** `≥ {np_hi}` | **Azul** `≤ {np_lo}`.
  * `Def_NP`: **Rojo** `≥ {def_hi}` | **Azul** `≤ {def_lo}` *(margen más estricto porque la defensa es colectiva)*.
""",

        "footer_player_table_classic": """
**Cómo se interpreta la Tabla Individual (Estadísticas Clásicas)**
* **Divisor seleccionado:** *Scouting (PJ del Jugador)* promedia sobre los partidos jugados por el jugador; *Valor Temporada (PJ de Equipo)* divide entre los partidos del equipo.
* **Fórmulas principales:**
  * **`USG%`**: `((FGA + 0.44·FTA + TOV) × (Team_MP / 5)) / (MIN × (Team_FGA + 0.44·Team_FTA + Team_TOV))` — % de jugadas finalizadas por el jugador mientras está en pista.
  * **`TS%`**: `PTS / (2 × (FGA + 0.44 × FTA))` — Eficiencia real de tiro incluyendo tiros libres.
  * **`OR%`**: `(ORB × (Team_MP / 5)) / (MIN × (Team_ORB + Opp_DRB))` — % de rebotes ofensivos disponibles capturados mientras juega.
  * **`DR%`**: `(DRB × (Team_MP / 5)) / (MIN × (Team_DRB + Opp_ORB))` — % de rebotes defensivos disponibles capturados mientras juega (Rojo `≥ 22%` temporada / `≥ 28%` partido).
  * **`Pts/Play`**: Puntos anotados divididos por jugadas finalizadas (`Plays`).
* **Código de colores (Outliers de esta vista):**
  * **Rojo (Élite) / Azul (Riesgo):** `USG%` (`≥ {usg_hi}` / `≤ {usg_lo}`), `eFG%` (ref. liga `{avg_efg}` ± `{efg_m}`), `TS%` (± `{efg_m}`), `TO%` (ref. `{avg_to}` ± `{to_m}`), `OR%` (`≥ {or_hi}`), `FTR` (`≥ {ftr_hi}`), `AST/TO` (`≥ {ast_hi}` / `≤ {ast_lo}`), `Pts/Play` (`≥ 1.20` / `≤ 0.85`), Situacionales (`≥ {sit_hi}` / `≤ 0.50`).
""",

        "footer_player_radar": """
**Cómo se lee el Radar de Tiro y la Atribución Ofensiva**
* **Cálculo por zona (`Aro`, `Pintura`, `Media Distancia`, `Triple Esquina`, `Triple Frontal/45°`):**
  Se calculan los Net Points de finalización en cada zona con la fórmula de la liga (`LgEffic = {lg_effic}`, `RO% = {lg_orb}`) y se multiplican por **`0.60`** (el 60% de crédito que corresponde al tirador), divididos entre los partidos jugados (`GP`).
* **La línea gris interior es el `0.00`:** los vértices hacia fuera suman valor positivo; hacia dentro restan.
* **Las 3 métricas inferiores:**
  * **Tiro Neto Total:** suma de `Atq 2P + Atq 3P` del modelo completo de Net Points.
  * **Finalización (Suma Radar):** suma exacta de los 5 radios del radar (valor puro de anotar o fallar sus propios tiros).
  * **Espaciado / Creación:** `Tiro Neto Total - Finalización`. Representa el valor que genera (o resta) sin tirar él: **asistencias (30%) + espaciado/presencia en pista (10%)**.
""",

        "footer_player_trend": """
**Cómo se lee la Tendencia de Temporada**
* **Modo partido a partido:** cada punto es la actuación en esa jornada. El sombreado rojo indica valores positivos (`> 0`) y el azul negativos (`< 0`). Con *Colorear Puntos por Resultado*, **rojo = victoria** y **azul = derrota**.
* **Gráfico Acumulado:** suma progresiva de la métrica a lo largo del tramo seleccionado.
* **Línea discontinua gris:** en modo normal muestra la *Media Móvil* hasta cada jornada; en modo acumulado muestra el *Ritmo Medio* constante para ver si el último tramo acelera o frena.
""",

        "footer_perf_team": """
**Cómo se lee Rendimiento por Partido (Equipo)**
* **Filtros superiores:** permite aislar partidos por resultado, pista (local/visitante), rango de jornadas o rivales concretos para detectar patrones (ej. qué cambia cuando el equipo pierde fuera de casa).
* **Modo Net Points:** calcula los factores con la referencia de la liga (`LgEffic = {lg_effic}`, `RO% = {lg_orb}`). En *Impacto Neto* suma ataque propio + defensa (`-Def`); en *Ofensivo* o *Defensivo* muestra cada lado por separado.
* **Modo Clásico:** los puntos situacionales (`Pts tras Pérd.`, `2ª Oport.`, `Contraataque`) están normalizados **Por 100 Posesiones** para comparar partidos rápidos y lentos.
""",

        "footer_perf_player": """
**Cómo se lee Rendimiento por Partido (Jugador)**
* **Muestra de partido individual:** cada fila corresponde a un único partido del tramo filtrado.
* **Resaltar Tendencia:** aplica degradado de color a la columna elegida para detectar rachas o caídas de rendimiento.
* **Outliers aplicados (umbrales de partido único):** `Total/Atq NP` (**Rojo** `≥ {np_hi}` | **Azul** `≤ {np_lo}`), `Def NP` (`≥ {def_hi}` | `≤ {def_lo}`), `USG%` (`≥ {usg_hi}` | `≤ {usg_lo}`), `eFG%` (± `{efg_m}`), `TO%` (± `{to_m}`).
""",

        "footer_standings_team": """
**Cómo se lee la Clasificación de Equipos**
* **Modo Net Points (`LgEffic = {lg_effic}`, `RO% = {lg_orb}`):** valora cada equipo respecto a la media de la liga (`0.00`). En *Impacto Neto* suma ataque y defensa; la división `2P / 3P` desglosa el `Tiro Neto` entre tiros de 2 y triples.
* **Modo Clásico:** todos los puntos situacionales están ajustados **Por 100 Posesiones**. En *Impacto Neto*, las columnas con **`Δ`** muestran la diferencia `Ataque propio - Permitido al rival`.
* **Ordenación inteligente:** al ordenar por pérdidas (`TO%`, `ΔTO%`) o por métricas defensivas permitidas (`Opp eFG%`, `Opp ORB%`, `Opp FTR`, puntos permitidos), la app ordena automáticamente de menor a mayor para que el **mejor equipo** aparezca siempre en la posición `#1`.
""",

        "footer_standings_players": """
**Cómo se lee el Ranking de Jugadores (Top 100)**
* **Filtro `Mín. PJ`:** evita que jugadores con 1 o 2 partidos excepcionales distorsionen el ranking de toda la liga.
* **Divisor (`Scouting` vs `Valor Temporada`):** elige en la barra lateral si quieres ordenar por rendimiento por partido jugado o por peso real en el total de la temporada del equipo.
* **Outliers aplicados (umbrales de temporada):** `Total/Atq NP` (**Rojo** `≥ {np_hi}` | **Azul** `≤ {np_lo}`), `Def NP` (`≥ {def_hi}` | `≤ {def_lo}`), `USG%` (`≥ {usg_hi}` | `≤ {usg_lo}`), `eFG%` (± `{efg_m}`), `TO%` (± `{to_m}`).
""",
    },

    "EN": {
        "footer_expander_title": "Section Methodology & Calculation Guide",

        "footer_team_net_points": """
**How to Read This Chart (4-Factors Net Points)**
* **Current league benchmarks:** Efficiency = `{lg_effic}` pts/possession | Offensive Rebound % (OR%) = `{lg_orb}`.
* **Meaning of `0.00`:**
  * *Season Aggregates:* `0.00` represents the league average. Positive (`+`) values add points above an average team; negative (`-`) values cost points. Total Net combines **Offense vs League + Defense vs League**.
  * *Head to Head (H2H):* zero-sum comparison (`Team A Off vs League - Team B Off vs League`). What one team gains, the opponent loses.
  * *Game Boxscore:* raw net points generated by each team in that specific game relative to the league baseline efficiency.

**Exact Formulas for the 4 Factors**
* **Shooting:** `FG_Pts - (FGM × {lg_effic}) - ((1 - {lg_orb}) × Missed_FG × {lg_effic})`. Rewards scoring efficiency while charging missed shots weighted by the chance of not grabbing the offensive rebound.
* **Turnovers:** `-{lg_effic} × TOV`. Every turnover costs the average value of one league possession.
* **Rebounding:** `((1 - {lg_orb}) × ORB - {lg_orb} × Opp_DRB) × {lg_effic}`. Adds value for offensive rebounds gained and subtracts for defensive rebounds conceded.
* **Free Throws:** `FTM - (0.40 × FTA × {lg_effic}) + (0.06 × Missed_FT × {lg_effic})`. Compares free throw points made against the expected possession cost.
""",

        "footer_team_classic": """
**How to Read These Metrics (4-Factors Classic & Situational)**
* **Per 100 Possessions Adjustment (top chart):** possessions are estimated as `FGA + 0.44 × FTA - ORB + TOV`. Pace-adjusting allows fair comparison between fast and slow teams.
  * *Tiers vs League (dashed gray line):* Elite (`> +4.0`), Above Avg (`0 to +4.0`), Below Avg (`0 to -4.0`), Bottom Tier (`< -4.0`).
* **4-Factors Identity (bottom tables):**
  * **`eFG%`** *(Effective FG%)*: `(FGM + 0.5 × 3PM) / FGA` *(League avg: `{avg_efg}`)*. Weights 3-pointers 50% higher.
  * **`TO%`** *(Turnover %)*: `TOV / (FGA + 0.44 × FTA + TOV)` *(League avg: `{avg_to}`)*. Share of possessions ending in a turnover *(on offense, lower is better)*.
  * **`ORB%`** *(Offensive Rebound %)*: `ORB / (ORB + Opp_DRB)`. Share of available offensive rebounds grabbed.
  * **`FTR`** *(Free Throw Rate)*: `FTM / FGA` *(League avg: `{avg_ftr}`)*. Free throws **made** per field goal attempt.
* **Advantage Colors (`Gap`):** **Red** = favorable edge (on defense, forcing higher `Opp TO%` is red; allowing higher `Opp eFG%`, `Opp ORB%`, or `Opp FTR` is **Blue**).
""",

        "footer_player_table_net": """
**How to Read the Individual Table (Net Points)**
* **Selected divisor:** *Scouting (Player GP)* averages over games the player actually played; *Season Value (Team GP)* divides by total team games (reflecting total season impact including missed games).
* **Credit Attribution Weights:**
  * *Shooting:* Offense = **60%** shooter, **30%** assister, **10%** on-court teammates; Defense = **80%** blocker, **20%** on-court teammates.
  * *Turnovers:* Offense = **100%** player committing TO (or 20% each for team TOs); Defense = **90%** stealer, **10%** teammates.
  * *Rebounding:* **40%** rebounder, **60%** on-court teammates (both offense and defense).
  * *Free Throws:* **100%** FT shooter on offense; **20%** per on-court defender.
* **Text Outlier Colors (thresholds for this view):**
  * `Total_NP`, `Off_NP` & factor nets: **Red** `≥ {np_hi}` | **Blue** `≤ {np_lo}`.
  * `Def_NP`: **Red** `≥ {def_hi}` | **Blue** `≤ {def_lo}` *(tighter band since defense is shared)*.
""",

        "footer_player_table_classic": """
**How to Read the Individual Table (Classic Stats)**
* **Selected divisor:** *Scouting (Player GP)* averages over games played by the player; *Season Value (Team GP)* divides by total team games.
* **Key Formulas:**
  * **`USG%`**: `((FGA + 0.44·FTA + TOV) × (Team_MP / 5)) / (MIN × (Team_FGA + 0.44·Team_FTA + Team_TOV))` — Share of team plays used by the player while on court.
  * **`TS%`**: `PTS / (2 × (FGA + 0.44 × FTA))` — True shooting efficiency including 2s, 3s, and FTs.
  * **`OR%`**: `(ORB × (Team_MP / 5)) / (MIN × (Team_ORB + Opp_DRB))` — Share of available offensive rebounds grabbed while on court.
  * **`DR%`**: `(DRB × (Team_MP / 5)) / (MIN × (Team_DRB + Opp_ORB))` — Share of available defensive rebounds grabbed while on court (Red `≥ 22%` season / `≥ 28%` single game).
  * **`Pts/Play`**: Points scored divided by finished plays (`Plays`).
* **Text Outlier Colors (thresholds for this view):**
  * **Red (Elite) / Blue (Liability):** `USG%` (`≥ {usg_hi}` / `≤ {usg_lo}`), `eFG%` (lg ref `{avg_efg}` ± `{efg_m}`), `TS%` (± `{efg_m}`), `TO%` (lg ref `{avg_to}` ± `{to_m}`), `OR%` (`≥ {or_hi}`), `FTR` (`≥ {ftr_hi}`), `AST/TO` (`≥ {ast_hi}` / `≤ {ast_lo}`), `Pts/Play` (`≥ 1.20` / `≤ 0.85`), Situational (`≥ {sit_hi}` / `≤ 0.50`).
""",

        "footer_player_radar": """
**How to Read the Shot Radar & Offensive Attribution**
* **Zone Calculation (`Rim`, `Paint`, `Mid-Range`, `Corner 3`, `Above Break 3`):**
  Zone finishing Net Points are computed using league benchmarks (`LgEffic = {lg_effic}`, `OR% = {lg_orb}`), multiplied by **`0.60`** (the shooter's 60% finishing credit), and divided by games played (`GP`).
* **The inner gray ring marks `0.00`:** points extending outward add positive value; inward subtract value.
* **Bottom 3 Metrics:**
  * **Total Shot Net:** sum of `Off_2P + Off_3P` from the full Net Points model.
  * **Finishing (Radar Sum):** exact sum of the 5 radar zones (pure value from making/missing own shots).
  * **Spacing/Creation:** `Total Shot Net - Finishing`. Captures value added (or lost) without shooting: **assists (30%) + on-court spacing/presence (10%)**.
""",

        "footer_player_trend": """
**How to Read the Season Trend Plot**
* **Game-level mode:** each point shows a single game's output. Red shading indicates positive values (`> 0`) and blue shading negative (`< 0`). With *Color Markers by Outcome*, **red = win** and **blue = loss**.
* **Cumulative Plot:** running season sum over the selected round range.
* **Dashed gray line:** in game-level mode it tracks the *Running Average*; in cumulative mode it draws a steady *Average Pace* line to spot hot or cold stretches.
""",

        "footer_perf_team": """
**How to Read Team Performance by Game**
* **Top Filters:** isolate games by result, venue (Home/Away), round range, or specific opponents to spot tactical shifts (e.g., road losses vs home wins).
* **Net Points mode:** evaluates each game using league benchmarks (`LgEffic = {lg_effic}`, `OR% = {lg_orb}`). *Net Impact* sums offense + defense (`-Def`); *Offensive* and *Defensive* isolate each side.
* **Classic mode:** situational scoring (`Pts off TO`, `2nd Chance`, `Fast Break`) is pace-adjusted **Per 100 Possessions** to compare fast- and slow-paced games fairly.
""",

        "footer_perf_player": """
**How to Read Player Performance by Game**
* **Single-game log:** each row represents one game from the filtered range.
* **Highlight Trend:** applies a background color gradient to the selected metric to spot streaks or slumps immediately.
* **Applied Outliers (single-game thresholds):** `Total/Off NP` (**Red** `≥ {np_hi}` | **Blue** `≤ {np_lo}`), `Def NP` (`≥ {def_hi}` | `≤ {def_lo}`), `USG%` (`≥ {usg_hi}` | `≤ {usg_lo}`), `eFG%` (± `{efg_m}`), `TO%` (± `{to_m}`).
""",

        "footer_standings_team": """
**How to Read Team Standings**
* **Net Points mode (`LgEffic = {lg_effic}`, `OR% = {lg_orb}`):** ranks each team relative to the league average (`0.00`). *Net Impact* combines offense + defense; the `2P / 3P` split separates `Shooting` into 2-point and 3-point impact.
* **Classic mode:** all situational stats are standardized **Per 100 Possessions**. In *Net Impact*, **`Δ`** columns represent `Team Offense - Opponent Allowed`.
* **Smart Sorting:** when sorting by turnovers (`TO%`, `ΔTO%`) or defensive stats allowed (`Opp eFG%`, `Opp ORB%`, `Opp FTR`, points allowed), the table automatically sorts ascending so the **best team** always ranks `#1`.
""",

        "footer_standings_players": """
**How to Read the Player Leaderboard (Top 100)**
* **`Min. GP` Filter:** prevents small-sample 1–2 game outliers from distorting full-season league rankings.
* **Divisor (`Scouting` vs `Season Value`):** use the sidebar toggle to rank by per-game-played rate or total season-value impact across all team games.
* **Applied Outliers (season thresholds):** `Total/Off NP` (**Red** `≥ {np_hi}` | **Blue** `≤ {np_lo}`), `Def NP` (`≥ {def_hi}` | `≤ {def_lo}`), `USG%` (`≥ {usg_hi}` | `≤ {usg_lo}`), `eFG%` (± `{efg_m}`), `TO%` (± `{to_m}`).
""",
    },
}

for _lang_code, _entries in FOOTER_TRANSLATIONS.items():
    TRANSLATIONS[_lang_code].update(_entries)
PLAYER_CARD_TRANSLATIONS = {
    "CA": {
        "mode_player_card": "Fitxa de Jugador",
        "pc_badge": "FITXA DE SCOUTING",
        "pc_select_team": "Equip",
        "pc_select_player": "Jugador",
        "pc_min_gp_pool": "Mín. PJ per percentils",
        "pc_games": "partits",
        "pc_mpg": "min/p",
        "pc_where_shoots": "ON LLANÇA · ZONES DE TIR",
        "pc_court_sub": "Color = eFG% vs mitjana de lliga (Vermell = per sota · Groc = mitjana · Verd = elit)",
        "pc_zone": "Zona",
        "pc_share_shots": "% dels seus tirs (color = eFG%)",
        "pc_efg_rank": "eFG% · Tirs · Percentil",
        "pc_shooting_splits": "TIR (2P · 3P · TL)",
        "pc_att_game": "int/partit",
        "pc_efficiency": "eficiència",
        "pc_volume": "volum",
        "pc_radar_title": "PERFIL EN PERCENTILS VS LLIGA",
        "pc_radar_sub": "Línia blava = mediana de la lliga (P50) · Àrea taronja = jugador",
        "pc_player_pctl": "Jugador",
        "pc_lg_median": "Mediana Lliga (P50)",
        "pc_np_title": "IMPACTE 4-FACTORS NET POINTS",
        "pc_adv_sit_title": "MÈTRIQUES AVANÇADES I SITUACIONALS",
        "pc_no_np_data": "No s'han trobat dades individuals de Net Points per a aquest jugador.",
        "pc_no_data": "No s'han trobat dades per a aquesta selecció.",
        "pc_click_hint": "Consell: També pots fer clic a qualsevol jugador dins les taules per obrir la seva fitxa.",
        "pc_ax_pts": "Punts",
        "pc_ax_efg": "eFG%",
        "pc_ax_usg": "Usage%",
        "pc_ax_3pa": "Volum 3P",
        "pc_ax_ftr": "FTR (Faltes)",
        "pc_ax_tov": "Seguretat Pilota",
        "pc_ax_orb": "Rebot Of.",
        "pc_ax_drb": "Rebot Def.",
        "pc_tag_3p": "Amenaça Triple",
        "pc_tag_rim": "Finalitzador Aro",
        "pc_tag_eff": "Eficiència Elit",
        "pc_tag_usg": "Alt Usage",
        "pc_tag_foul": "Força Faltes",
        "pc_tag_reb": "Rebotejador",
        "pc_tag_ball": "Seguretat Pilota",
        "pc_tag_np": "Alt Impacte NP",
        "pc_tag_balanced": "Perfil Equilibrat",
        "pc_finishing": "Finalització (60%)",
        "pc_spacing": "Espaiament / Assist. (40%)",
        "pc_footer_note": "Percentils (P0–P99) calculats sobre jugadors de la lliga amb mínim {min_gp} PJ.",
    },
    "ES": {
        "mode_player_card": "Ficha de Jugador",
        "pc_badge": "FICHA DE SCOUTING",
        "pc_select_team": "Equipo",
        "pc_select_player": "Jugador",
        "pc_min_gp_pool": "Mín. PJ para percentiles",
        "pc_games": "partidos",
        "pc_mpg": "min/p",
        "pc_where_shoots": "DÓNDE TIRA · ZONAS DE TIRO",
        "pc_court_sub": "Color = eFG% vs media de liga (Rojo = por debajo · Amarillo = media · Verde = élite)",
        "pc_zone": "Zona",
        "pc_share_shots": "% de sus tiros (color = eFG%)",
        "pc_efg_rank": "eFG% · Tiros · Percentil",
        "pc_shooting_splits": "TIRO (2P · 3P · TL)",
        "pc_att_game": "int/partido",
        "pc_efficiency": "eficiencia",
        "pc_volume": "volumen",
        "pc_radar_title": "PERFIL EN PERCENTILES VS LIGA",
        "pc_radar_sub": "Línea azul = mediana de la liga (P50) · Área naranja = jugador",
        "pc_player_pctl": "Jugador",
        "pc_lg_median": "Mediana Liga (P50)",
        "pc_np_title": "IMPACTO 4-FACTORS NET POINTS",
        "pc_adv_sit_title": "MÉTRICAS AVANZADAS Y SITUACIONALES",
        "pc_no_np_data": "No se encontraron datos individuales de Net Points para este jugador.",
        "pc_no_data": "No se encontraron datos para esta selección.",
        "pc_click_hint": "Consejo: También puedes hacer clic en cualquier jugador dentro de las tablas para abrir su ficha.",
        "pc_ax_pts": "Puntos",
        "pc_ax_efg": "eFG%",
        "pc_ax_usg": "Usage%",
        "pc_ax_3pa": "Volumen 3P",
        "pc_ax_ftr": "FTR (Faltas)",
        "pc_ax_tov": "Seguridad Balón",
        "pc_ax_orb": "Rebote Of.",
        "pc_ax_drb": "Rebote Def.",
        "pc_tag_3p": "Amenaza Triple",
        "pc_tag_rim": "Finalizador Aro",
        "pc_tag_eff": "Eficiencia Élite",
        "pc_tag_usg": "Alto Usage",
        "pc_tag_foul": "Fuerza Faltas",
        "pc_tag_reb": "Reboteador",
        "pc_tag_ball": "Seguridad Balón",
        "pc_tag_np": "Alto Impacto NP",
        "pc_tag_balanced": "Perfil Equilibrado",
        "pc_finishing": "Finalización (60%)",
        "pc_spacing": "Espaciado / Asist. (40%)",
        "pc_footer_note": "Percentiles (P0–P99) calculados sobre jugadores de la liga con mínimo {min_gp} PJ.",
    },
    "EN": {
        "mode_player_card": "Player Card",
        "pc_badge": "SCOUTING CARD",
        "pc_select_team": "Team",
        "pc_select_player": "Player",
        "pc_min_gp_pool": "Min. GP for percentiles",
        "pc_games": "games",
        "pc_mpg": "mpg",
        "pc_where_shoots": "WHERE THEY SHOOT · SHOT ZONES",
        "pc_court_sub": "Colour = eFG% vs league average (Red = below · Yellow = avg · Green = elite)",
        "pc_zone": "Zone",
        "pc_share_shots": "Share of shots (colour = eFG%)",
        "pc_efg_rank": "eFG% · FGM/A · Rank",
        "pc_shooting_splits": "SHOOTING (2P · 3P · FT)",
        "pc_att_game": "att/game",
        "pc_efficiency": "efficiency",
        "pc_volume": "volume",
        "pc_radar_title": "LEAGUE PERCENTILE PROFILE",
        "pc_radar_sub": "Blue line = league median (P50) · Orange area = player",
        "pc_player_pctl": "Player",
        "pc_lg_median": "League Median (P50)",
        "pc_np_title": "4-FACTORS NET POINTS IMPACT",
        "pc_adv_sit_title": "ADVANCED & SITUATIONAL PROFILE",
        "pc_no_np_data": "No individual Net Points data linked for this player.",
        "pc_no_data": "No player data found for this selection.",
        "pc_click_hint": "Tip: You can also click any player row in the tables to open their card directly.",
        "pc_ax_pts": "Scoring",
        "pc_ax_efg": "eFG%",
        "pc_ax_usg": "Usage%",
        "pc_ax_3pa": "3P Volume",
        "pc_ax_ftr": "FTR (Fouls)",
        "pc_ax_tov": "Ball Security",
        "pc_ax_orb": "Off. Reb%",
        "pc_ax_drb": "Def. Reb%",
        "pc_tag_3p": "3PT Threat",
        "pc_tag_rim": "Rim Finisher",
        "pc_tag_eff": "Elite Efficiency",
        "pc_tag_usg": "High Usage",
        "pc_tag_foul": "Foul Drawer",
        "pc_tag_reb": "Glass Cleaner",
        "pc_tag_ball": "Low Turnovers",
        "pc_tag_np": "High Net Impact",
        "pc_tag_balanced": "Balanced Profile",
        "pc_finishing": "Finishing (60%)",
        "pc_spacing": "Spacing / Creation (40%)",
        "pc_footer_note": "Percentiles (P0–P99) computed across qualified league players with at least {min_gp} GP.",
    },
}

for _lang_code, _entries in PLAYER_CARD_TRANSLATIONS.items():
    TRANSLATIONS[_lang_code].update(_entries)
    TEAM_CARD_TRANSLATIONS = {
    "CA": {
        "mode_team_card": "Fitxa d'Equip",
        "tc_badge": "FITXA D'EQUIP",
        "tc_select_team": "Equip",
        "tc_click_hint": "Consell: També pots fer clic a qualsevol equip dins la Classificació d'Equips per obrir la seva fitxa.",
        "tc_record": "Balanç",
        "tc_ppg_for": "PF",
        "tc_ppg_ag": "PC",
        "tc_where_shoots": "ON LLANÇA L'EQUIP · ZONES DE TIR",
        "tc_radar_title": "PERFIL EN PERCENTILS VS LLIGA",
        "tc_radar_sub": "Línia blava = mediana lliga (P50) · Àrea taronja = equip (cap enfora = millor)",
        "tc_team_pctl": "Equip",
        "tc_ax_efg": "Atac: eFG%",
        "tc_ax_tov": "Atac: Seguretat",
        "tc_ax_orb": "Atac: ORB%",
        "tc_ax_ftr": "Atac: FTR",
        "tc_ax_opp_efg": "Def: Tirs Rivals",
        "tc_ax_opp_tov": "Def: Pèrd. Forçades",
        "tc_ax_drb": "Def: DRB%",
        "tc_ax_np": "Net Points",
        "tc_net_2p": "Tir 2P Net",
        "tc_net_3p": "Tir 3P Net",
        "tc_top_players": "JUGADORS CLAU DE L'EQUIP",
        "tc_footer_note": "Percentils (P0–P99) calculats entre tots els equips de la lliga.",
        "tc_tag_off": "Atac Elit",
        "tc_tag_def": "Defensa Elit",
        "tc_tag_3p": "Amenaça Triple",
        "tc_tag_rim": "Domini Pintura/Aro",
        "tc_tag_reb": "Domini del Rebot",
        "tc_tag_press": "Defensa Agressiva",
        "tc_tag_pace": "Ritme Alt",
        "tc_tag_np": "Equip Top Net Points",
        "tc_tag_balanced": "Equip Equilibrat",
        "tc_pace": "Ritme (Poss/p)",
        "tc_off_rtg": "Off Rtg (/100)",
        "tc_def_rtg": "Def Rtg (/100)",
        "tc_net_rtg": "Net Rtg (/100)",
        "tc_no_data": "No s'han trobat dades per a aquest equip.",
    },
    "ES": {
        "mode_team_card": "Ficha de Equipo",
        "tc_badge": "FICHA DE EQUIPO",
        "tc_select_team": "Equipo",
        "tc_click_hint": "Consejo: También puedes hacer clic en cualquier equipo dentro de la Clasificación de Equipos para abrir su ficha.",
        "tc_record": "Balance",
        "tc_ppg_for": "PF",
        "tc_ppg_ag": "PC",
        "tc_where_shoots": "DÓNDE TIRA EL EQUIPO · ZONAS DE TIRO",
        "tc_radar_title": "PERFIL EN PERCENTILES VS LIGA",
        "tc_radar_sub": "Línea azul = mediana liga (P50) · Área naranja = equipo (hacia fuera = mejor)",
        "tc_team_pctl": "Equipo",
        "tc_ax_efg": "Atq: eFG%",
        "tc_ax_tov": "Atq: Seguridad",
        "tc_ax_orb": "Atq: ORB%",
        "tc_ax_ftr": "Atq: FTR",
        "tc_ax_opp_efg": "Def: Tiros Rival",
        "tc_ax_opp_tov": "Def: Pérd. Forzadas",
        "tc_ax_drb": "Def: DRB%",
        "tc_ax_np": "Net Points",
        "tc_net_2p": "Tiro 2P Neto",
        "tc_net_3p": "Tiro 3P Neto",
        "tc_top_players": "JUGADORES CLAVE DEL EQUIPO",
        "tc_footer_note": "Percentiles (P0–P99) calculados entre todos los equipos de la liga.",
        "tc_tag_off": "Ataque Élite",
        "tc_tag_def": "Defensa Élite",
        "tc_tag_3p": "Amenaza Triple",
        "tc_tag_rim": "Dominio Pintura/Aro",
        "tc_tag_reb": "Dominio del Rebote",
        "tc_tag_press": "Defensa Agresiva",
        "tc_tag_pace": "Ritmo Alto",
        "tc_tag_np": "Equipo Top Net Points",
        "tc_tag_balanced": "Equipo Equilibrado",
        "tc_pace": "Ritmo (Pos/p)",
        "tc_off_rtg": "Off Rtg (/100)",
        "tc_def_rtg": "Def Rtg (/100)",
        "tc_net_rtg": "Net Rtg (/100)",
        "tc_no_data": "No se encontraron datos para este equipo.",
    },
    "EN": {
        "mode_team_card": "Team Card",
        "tc_badge": "TEAM SCOUTING CARD",
        "tc_select_team": "Team",
        "tc_click_hint": "Tip: You can also click any team row in Team Standings to open its card directly.",
        "tc_record": "Record",
        "tc_ppg_for": "PF",
        "tc_ppg_ag": "PA",
        "tc_where_shoots": "WHERE THE TEAM SHOOTS · SHOT ZONES",
        "tc_radar_title": "LEAGUE PERCENTILE PROFILE",
        "tc_radar_sub": "Blue line = league median (P50) · Orange area = team (outward = better)",
        "tc_team_pctl": "Team",
        "tc_ax_efg": "Off: eFG%",
        "tc_ax_tov": "Off: Security",
        "tc_ax_orb": "Off: ORB%",
        "tc_ax_ftr": "Off: FTR",
        "tc_ax_opp_efg": "Def: Opp eFG%",
        "tc_ax_opp_tov": "Def: Forced TO%",
        "tc_ax_drb": "Def: DRB%",
        "tc_ax_np": "Net Points",
        "tc_net_2p": "2P Net",
        "tc_net_3p": "3P Net",
        "tc_top_players": "TOP KEY PLAYERS",
        "tc_footer_note": "Percentiles (P0–P99) computed across all teams in the league.",
        "tc_tag_off": "Elite Offense",
        "tc_tag_def": "Elite Defense",
        "tc_tag_3p": "3PT Heavy",
        "tc_tag_rim": "Paint / Rim Force",
        "tc_tag_reb": "Rebounding Edge",
        "tc_tag_press": "Ball Pressure",
        "tc_tag_pace": "Fast Pace",
        "tc_tag_np": "Top Net Points",
        "tc_tag_balanced": "Balanced Team",
        "tc_pace": "Pace (Poss/g)",
        "tc_off_rtg": "Off Rtg (/100)",
        "tc_def_rtg": "Def Rtg (/100)",
        "tc_net_rtg": "Net Rtg (/100)",
        "tc_no_data": "No data found for this team.",
    },
}

for _lang_code, _entries in TEAM_CARD_TRANSLATIONS.items():
    TRANSLATIONS[_lang_code].update(_entries)
    TREND_AND_RELIABILITY_TRANSLATIONS = {
    "CA": {
        "rel_expander_title": "Fiabilitat Estadística de la Mostra ({sample}) i Fletxes de Tendència",
        "rel_chart_title": "Quantes jornades cal esperar per fiar-se de cada dada",
        "rel_chart_sub": "Tram intens: fiabilitat realista (65%) · Tram clar: fiabilitat total (85%) · Línia vertical: mostra actual ({sample})",
        "rel_cat_style": "Estil (el que es decideix)",
        "rel_cat_mixed": "Mixta (estil + execució)",
        "rel_cat_shooting": "Encert (el que entra)",
        "rel_verdict_low": "Mostra curta ({sample}): els percentatges d'encert i les zones encara són molt volàtils. Fixa't sobretot en l'estil (ritme, volum de tir, USG%).",
        "rel_verdict_mid": "Mostra intermèdia ({sample}): l'estil, el volum i les pèrdues ja tenen fiabilitat realista (≥65%), mentre que l'encert en triple i tir lliure encara pot variar.",
        "rel_verdict_high": "Mostra sòlida ({sample}): tant els hàbits d'estil com l'eficiència real i el rebot ja reflecteixen de manera fiable el nivell de temporada.",
        "rel_arrow_note": "**Fletxes últims 5 partits (`▲` / `▼`):** apareixen al costat d'una mètrica quan el percentil de temporada ha variat **≥ 12 punts** respecte a fa 5 partits (verd `▲` = millora, vermell `▼` = baixada). Requereix un mínim de 7 partits jugats.",
        "rel_unit_sg": "Partit",
        "rel_unit_pl": "Partits",
        "rel_m_pace": "Ritme (possessions)",
        "rel_m_usg": "Usage (USG%)",
        "rel_m_3par": "Volum de triples (3PA)",
        "rel_m_efg": "Tir efectiu (eFG%)",
        "rel_m_np": "Impacte Net (Net Rtg / NP)",
        "rel_m_tov": "Pèrdues (TO%)",
        "rel_m_ftr": "Tirs lliures provocats (FTR)",
        "rel_m_orb": "Rebot ofensiu (ORB% / OR%)",
        "rel_m_drb": "Rebot defensiu (DRB% / DR%)",
        "rel_m_ft_pct": "Encert en tirs lliures (TL%)",
        "rel_m_3p_pct": "Encert en triple (3P%)",
    },
    "ES": {
        "rel_expander_title": "Fiabilidad Estadística de la Muestra ({sample}) y Flechas de Tendencia",
        "rel_chart_title": "Cuántas jornadas hay que esperar para fiarse de cada dato",
        "rel_chart_sub": "Tramo intenso: fiabilidad realista (65%) · Tramo claro: fiabilidad total (85%) · Línea vertical: muestra actual ({sample})",
        "rel_cat_style": "Estilo (lo que se decide)",
        "rel_cat_mixed": "Mixta (estilo + ejecución)",
        "rel_cat_shooting": "Acierto (lo que entra)",
        "rel_verdict_low": "Muestra corta ({sample}): los porcentajes de acierto y las zonas aún son muy volátiles. Fíjate sobre todo en el estilo (ritmo, volumen de tiro, USG%).",
        "rel_verdict_mid": "Muestra intermedia ({sample}): el estilo, el volumen y las pérdidas ya tienen fiabilidad realista (≥65%), mientras que el acierto en triple y tiro libre aún puede oscilar.",
        "rel_verdict_high": "Muestra sólida ({sample}): tanto los hábitos de estilo como la eficiencia real y el rebote ya reflejan de forma fiable el nivel de la temporada.",
        "rel_arrow_note": "**Flechas últimos 5 partidos (`▲` / `▼`):** aparecen junto a una métrica cuando el percentil de temporada ha variado **≥ 12 puntos** respecto a hace 5 partidos (verde `▲` = mejora, rojo `▼` = caída). Requiere al menos 7 partidos jugados.",
        "rel_unit_sg": "Partido",
        "rel_unit_pl": "Partidos",
        "rel_m_pace": "Ritmo (posesiones)",
        "rel_m_usg": "Usage (USG%)",
        "rel_m_3par": "Volumen de triples (3PA)",
        "rel_m_efg": "Tiro efectivo (eFG%)",
        "rel_m_np": "Impacto Neto (Net Rtg / NP)",
        "rel_m_tov": "Pérdidas (TO%)",
        "rel_m_ftr": "Tiros libres lanzados (FTR)",
        "rel_m_orb": "Rebote ofensivo (ORB% / OR%)",
        "rel_m_drb": "Rebote defensivo (DRB% / DR%)",
        "rel_m_ft_pct": "Acierto en tiros libres (TL%)",
        "rel_m_3p_pct": "Acierto en triple (3P%)",
    },
     "EN": {
        "rel_expander_title": "Sample Statistical Reliability ({sample}) & Trend Arrows",
        "rel_chart_title": "How Many Games to Trust Each Metric",
        "rel_chart_sub": "Dark bar: realistic reliability (65%) · Light bar: full reliability (85%) · Dashed line: current sample ({sample})",
        "rel_cat_style": "Style (tactical choice)",
        "rel_cat_mixed": "Mixed (style + execution)",
        "rel_cat_shooting": "Shooting (shot making)",
        "rel_verdict_low": "Small sample ({sample}): shooting percentages and shot zones are still noisy. Focus mostly on style metrics (pace, 3P volume, USG%).",
        "rel_verdict_mid": "Mid sample ({sample}): style, volume, and turnovers already hold realistic reliability (≥65%), while 3P% and FT% can still swing.",
        "rel_verdict_high": "Solid sample ({sample}): style habits, true efficiency, and rebounding already reflect reliable season-level talent.",
        "rel_arrow_note": "**Last-5-games arrows (`▲` / `▼`):** shown next to a metric when its season percentile shifted by **≥ 12 points** over the last 5 games (green `▲` = rising, red `▼` = falling). Requires at least 7 games played.",
        "rel_unit_sg": "Game",
        "rel_unit_pl": "Games",
        "rel_m_pace": "Pace (possessions)",
        "rel_m_usg": "Usage (USG%)",
        "rel_m_3par": "3PT volume (3PA)",
        "rel_m_efg": "Effective FG% (eFG%)",
        "rel_m_np": "Net Impact (Net Rtg / NP)",
        "rel_m_tov": "Turnovers (TO%)",
        "rel_m_ftr": "Free throw rate (FTR)",
        "rel_m_orb": "Offensive reb% (ORB% / OR%)",
        "rel_m_drb": "Defensive reb% (DRB% / DR%)",
        "rel_m_ft_pct": "Free throw accuracy (FT%)",
        "rel_m_3p_pct": "3PT accuracy (3P%)",
    },
}

for _lang_code, _entries in TREND_AND_RELIABILITY_TRANSLATIONS.items():
    TRANSLATIONS[_lang_code].update(_entries)
    HOME_V2_TRANSLATIONS = {
    "CA": {
        "home_kpi_teams": "Equips a la lliga",
        "home_kpi_games": "Partits indexats",
        "home_kpi_effic": "Eficiència mitjana",
        "home_kpi_orb": "Rebot Ofensiu (RO%)",
        "home_quick_title": "Què vols analitzar?",
        "home_new_badge": "NOU",

        "home_c1_title": "Fitxa de Jugador",
        "home_c1_desc": "Pista FIBA per zones, radar de percentils P0–P99, tir 2P/3P/TL, Net Points, fletxes ▲/▼ dels últims 5 partits i exportació PDF d'1 pàgina.",
        "home_c1_btn": "Obrir Fitxa de Jugador →",

        "home_c2_title": "Fitxa d'Equip",
        "home_c2_desc": "Radiografia completa d'atac i defensa (Off/Def/Net Rtg, Ritme), mapa de zones de tir, Top 5 jugadors clau i PDF d'1 pàgina.",
        "home_c2_btn": "Obrir Fitxa d'Equip →",

        "home_c3_title": "Classificació de la Lliga",
        "home_c3_desc": "Rànquings ordenables d'equips i Top 100 jugadors amb escuts i mapes de calor. Clica qualsevol fila per obrir la seva fitxa.",
        "home_c3_btn": "Veure Classificació →",

        "home_c4_title": "Agregats de Temporada",
        "home_c4_desc": "Compara un equip contra la mitjana de la lliga o un rival concret, amb filtre de nivell de rivals (Top 5, Zona Mitjana o 5 Últims).",
        "home_c4_btn": "Comparar Temporada →",

        "home_c5_title": "Enfrontaments (H2H) i Partits",
        "home_c5_desc": "Analitza els duels directes acumulats entre dos equips (H2H) o entra al detall jornada a jornada de qualsevol partit disputat.",
        "home_c5_btn_h2h": "Cara a Cara (H2H) →",
        "home_c5_btn_box": "Boxscores →",

        "home_c6_title": "Rendiment per Partit",
        "home_c6_desc": "Segueix l'evolució jornada a jornada filtrant victòries/derrotes, pista local/visitant, rivals concrets i ratxes individuals.",
        "home_c6_btn": "Seguir Evolució →",

        "home_guide_title": "Guia Ràpida dels Models i les Fitxes",
        "home_g1_title": "4-Factors Net Points",
        "home_g1_body": "Tradueix els 4 Factors (Tir, Pèrdues, Rebot i Tirs Lliures) a **punts reals guanyats o perduts** respecte a la mitjana de la lliga (`0.00`). Positiu (`+`) suma valor; negatiu (`-`) en resta.",
        "home_g2_title": "4-Factors Clàssic + Situacionals",
        "home_g2_body": "Percentatges tradicionals (`eFG%`, `TO%`, `ORB%`, `DR%`, `FTR`) i anotació situacional (**Contraatac, 2a Oportunitat i Pts post-Pèrdua**) normalitzada **Per 100 Possessions**.",
        "home_g3_title": "Com llegir les Fitxes (`P0–P99` i `▲/▼`)",
        "home_g3_body": "Les pastilles **Verd (`P80+`) / Groc (`P40–59`) / Vermell (`P0–19`)** situen el jugador o equip dins la lliga (`—` si `0/0` intents). Les fletxes **`▲`/`▼`** avisen si el percentil ha variat **≥ 12 punts** als últims 5 partits.",

        "home_tab_adv": "Mètriques Clàssiques i Avançades",
        "home_tab_sit": "Situacionals i Zones de Tir",

        "gl_div_title": "Divisor de Jugador (Scouting vs Valor Temporada)",
        "gl_div_desc": "'Scouting (PJ del Jugador)' calcula la mitjana només en els partits que ha jugat. 'Valor Temporada (PJ d'Equip)' divideix pels partits totals de l'equip per reflectir l'aportació global incloent absències.",
        "gl_pctl_title": "Percentils (P0–P99), Tendència (▲/▼) i Fiabilitat",
        "gl_pctl_desc": "Els percentils ordenen de 0 a 99 dins la lliga (en pèrdues i mètriques defensives permeses s'inverteix perquè menys = millor). A sota de cada Fitxa trobaràs el gràfic de fiabilitat estadística segons les jornades jugades.",

        "gl_efg_title": "eFG% i TS% (Eficiència de Tir)",
        "gl_efg_desc": "eFG% = (FGM + 0.5×3PM) / FGA (valora els triples un 50% més). TS% = PTS / (2×(FGA + 0.44×FTA)) mesura l'eficiència global incloent els tirs lliures.",
        "gl_to_ftr_title": "TO% i FTR (Pèrdues i Tirs Lliures)",
        "gl_to_ftr_desc": "TO% = TOV / (FGA + 0.44×FTA + TOV) indica el % de possessions perdudes. FTR = FTM / FGA mesura els tirs lliures anotats per cada tir de camp intentat.",
        "gl_reb_pct_title": "ORB%, OR% i DR% (Rebot)",
        "gl_reb_pct_desc": "Percentatge de rebots disponibles capturats mentre s'està en pista (tant ofensius com defensius). En equips, el rebot defensiu equival a 100% - Opp ORB%.",
        "gl_rtg_usg_title": "USG%, Off/Def/Net Rtg i Ritme (Pace)",
        "gl_rtg_usg_desc": "USG% estima el % de jugades finalitzades pel jugador en pista. Off/Def Rtg són punts anotats/rebuts per 100 possessions, i Pace són les possessions mitjanes per partit.",

        "gl_zones_title": "Zones de Tir i Atribució (Finalització vs Espaiament)",
        "gl_zones_desc": "El mapa divideix la pista FIBA en 5 zones (Aro, Pintura, Mitja Distància, Triple Cantonada i Triple Frontal/45°) acolorides per eFG% vs mitjana de lliga. Al Radar, 'Finalització' és el 60% de crèdit del tirador i 'Espaiament/Creació' el 40% restant d'assistències i presència en pista.",
    },

    "ES": {
        "home_kpi_teams": "Equipos en la liga",
        "home_kpi_games": "Partidos indexados",
        "home_kpi_effic": "Eficiencia media",
        "home_kpi_orb": "Rebote Ofensivo (RO%)",
        "home_quick_title": "¿Qué quieres analizar?",
        "home_new_badge": "NUEVO",

        "home_c1_title": "Ficha de Jugador",
        "home_c1_desc": "Pista FIBA por zonas, radar de percentiles P0–P99, tiro 2P/3P/TL, Net Points, flechas ▲/▼ de los últimos 5 partidos y PDF de 1 página.",
        "home_c1_btn": "Abrir Ficha de Jugador →",

        "home_c2_title": "Ficha de Equipo",
        "home_c2_desc": "Radiografía completa de ataque y defensa (Off/Def/Net Rtg, Ritmo), mapa de zonas de tiro, Top 5 jugadores clave y PDF de 1 página.",
        "home_c2_btn": "Abrir Ficha de Equipo →",

        "home_c3_title": "Clasificación de la Liga",
        "home_c3_desc": "Rankings ordenables de equipos y Top 100 jugadores con escudos y mapas de calor. Haz clic en cualquier fila para abrir su ficha.",
        "home_c3_btn": "Ver Clasificación →",

        "home_c4_title": "Agregados de Temporada",
        "home_c4_desc": "Compara un equipo contra la media de la liga o un rival concreto, filtrando por nivel de rivales (Top 5, Zona Media o 5 Últimos).",
        "home_c4_btn": "Comparar Temporada →",

        "home_c5_title": "Cara a Cara (H2H) y Partidos",
        "home_c5_desc": "Analiza los duelos directos acumulados entre dos equipos (H2H) o entra al detalle jornada a jornada de cualquier partido.",
        "home_c5_btn_h2h": "Cara a Cara (H2H) →",
        "home_c5_btn_box": "Boxscores →",

        "home_c6_title": "Rendimiento por Partido",
        "home_c6_desc": "Sigue la evolución jornada a jornada filtrando victorias/derrotas, pista local/visitante, rivales concretos y rachas individuales.",
        "home_c6_btn": "Seguir Evolución →",

        "home_guide_title": "Guía Rápida de Modelos y Fichas",
        "home_g1_title": "4-Factors Net Points",
        "home_g1_body": "Traduce los 4 Factores (Tiro, Pérdidas, Rebote y Tiros Libres) a **puntos reales ganados o perdidos** respecto a la media de la liga (`0.00`). Positivo (`+`) suma; negativo (`-`) resta.",
        "home_g2_title": "4-Factors Clásico + Situacionales",
        "home_g2_body": "Porcentajes tradicionales (`eFG%`, `TO%`, `ORB%`, `DR%`, `FTR`) y anotación situacional (**Contraataque, 2ª Oportunidad y Pts tras Pérdida**) normalizada **Por 100 Posesiones**.",
        "home_g3_title": "Cómo leer las Fichas (`P0–P99` y `▲/▼`)",
        "home_g3_body": "Las pastillas **Verde (`P80+`) / Amarillo (`P40–59`) / Rojo (`P0–19`)** ubican al jugador o equipo en la liga (`—` si `0/0` intentos). Las flechas **`▲`/`▼`** avisan si el percentil varió **≥ 12 puntos** en los últimos 5 partidos.",

        "home_tab_adv": "Métricas Clásicas y Avanzadas",
        "home_tab_sit": "Situacionales y Zonas de Tiro",

        "gl_div_title": "Divisor de Jugador (Scouting vs Valor Temporada)",
        "gl_div_desc": "'Scouting (PJ del Jugador)' calcula la media solo en los partidos jugados por él. 'Valor Temporada (PJ de Equipo)' divide entre los partidos totales del equipo para reflejar el peso real incluyendo ausencias.",
        "gl_pctl_title": "Percentiles (P0–P99), Tendencia (▲/▼) y Fiabilidad",
        "gl_pctl_desc": "Los percentiles ordenan de 0 a 99 dentro de la liga (en pérdidas y métricas defensivas permitidas se invierte para que menos = mejor). Al pie de cada Ficha tienes la guía de fiabilidad estadística según las jornadas jugadas.",

        "gl_efg_title": "eFG% y TS% (Eficiencia de Tiro)",
        "gl_efg_desc": "eFG% = (FGM + 0.5×3PM) / FGA (valora los triples un 50% más). TS% = PTS / (2×(FGA + 0.44×FTA)) mide la eficiencia global incluyendo los tiros libres.",
        "gl_to_ftr_title": "TO% y FTR (Pérdidas y Tiros Libres)",
        "gl_to_ftr_desc": "TO% = TOV / (FGA + 0.44×FTA + TOV) indica el % de posesiones perdidas. FTR = FTM / FGA mide los tiros libres anotados por cada tiro de campo intentado.",
        "gl_reb_pct_title": "ORB%, OR% y DR% (Rebote)",
        "gl_reb_pct_desc": "Porcentaje de rebotes disponibles capturados mientras se está en pista (ofensivos y defensivos). En equipos, el rebote defensivo equivale a 100% - Opp ORB%.",
        "gl_rtg_usg_title": "USG%, Off/Def/Net Rtg y Ritmo (Pace)",
        "gl_rtg_usg_desc": "USG% estima el % de jugadas finalizadas por el jugador en pista. Off/Def Rtg son puntos anotados/recibidos por 100 posesiones, y Pace las posesiones medias por partido.",

        "gl_zones_title": "Zonas de Tiro y Atribución (Finalización vs Espaciado)",
        "gl_zones_desc": "El mapa divide la pista FIBA en 5 zonas (Aro, Pintura, Media Distancia, Triple Esquina y Triple Frontal/45°) coloreadas por eFG% frente a la media de liga. En el Radar, 'Finalización' es el 60% del crédito del tirador y 'Espaciado/Creación' el 40% restante de asistencias y presencia en pista.",
    },

    "EN": {
        "home_kpi_teams": "Teams in League",
        "home_kpi_games": "Indexed Games",
        "home_kpi_effic": "League Efficiency",
        "home_kpi_orb": "Off. Rebound % (OR%)",
        "home_quick_title": "What would you like to explore?",
        "home_new_badge": "NEW",

        "home_c1_title": "Player Card",
        "home_c1_desc": "FIBA zone shot chart, P0–P99 percentile radar, 2P/3P/FT splits, Net Points, last-5-games ▲/▼ arrows, and 1-page PDF export.",
        "home_c1_btn": "Open Player Card →",

        "home_c2_title": "Team Card",
        "home_c2_desc": "Complete offense & defense breakdown (Off/Def/Net Rtg, Pace), team shot zones, Top 5 key players, and 1-page PDF export.",
        "home_c2_btn": "Open Team Card →",

        "home_c3_title": "League Standings",
        "home_c3_desc": "Sortable team standings & Top 100 player leaderboard with club crests and heatmaps. Click any row to jump straight to its card.",
        "home_c3_btn": "View Standings →",

        "home_c4_title": "Season Aggregates",
        "home_c4_desc": "Compare a team against the league average or another team, with opponent win-quality filtering (Top 5, Middle, Bottom 5).",
        "home_c4_btn": "Compare Season →",

        "home_c5_title": "Head to Head & Boxscores",
        "home_c5_desc": "Inspect cumulative head-to-head matchups between two rivals (H2H) or dive into any single-game boxscore.",
        "home_c5_btn_h2h": "Head to Head →",
        "home_c5_btn_box": "Boxscores →",

        "home_c6_title": "Team Performance by Game",
        "home_c6_desc": "Track round-by-round trends filtering by Win/Loss, Home/Away, specific opponents, and individual player game logs.",
        "home_c6_btn": "Track Trends →",

        "home_guide_title": "Quick Guide to Models & Scouting Cards",
        "home_g1_title": "4-Factors Net Points",
        "home_g1_body": "Converts the 4 Factors (Shooting, Turnovers, Rebounding, Free Throws) into **actual points gained or lost** vs league average (`0.00`). Positive (`+`) adds value; negative (`-`) costs points.",
        "home_g2_title": "4-Factors Classic + Situational",
        "home_g2_body": "Traditional percentages (`eFG%`, `TO%`, `ORB%`, `DR%`, `FTR`) plus situational scoring (**Fast Break, 2nd Chance, Pts off TO**) pace-adjusted **Per 100 Possessions**.",
        "home_g3_title": "Reading Cards (`P0–P99` & `▲/▼`)",
        "home_g3_body": "Badges **Green (`P80+`) / Amber (`P40–59`) / Red (`P0–19`)** rank performance across the league (`—` when `0/0` attempts). Arrows **`▲`/`▼`** flag **≥ 12 percentile shifts** over the last 5 games.",

        "home_tab_adv": "Classic & Advanced Metrics",
        "home_tab_sit": "Situational & Shot Zones",

        "gl_div_title": "Player Stats Divisor (Scouting vs Season Value)",
        "gl_div_desc": "'Scouting (Player GP)' averages over games the player actually played. 'Season Value (Team GP)' divides by total team games to reflect full-season contribution including missed games.",
        "gl_pctl_title": "Percentiles (P0–P99), Trends (▲/▼) & Reliability",
        "gl_pctl_desc": "Percentiles rank from 0 to 99 across the league (turnovers and opponent stats allowed are inverted so lower = higher rank). At the bottom of each Card, check the sample stabilization guide by games played.",

        "gl_efg_title": "eFG% & TS% (Shooting Efficiency)",
        "gl_efg_desc": "eFG% = (FGM + 0.5×3PM) / FGA (weights 3-pointers 50% higher). TS% = PTS / (2×(FGA + 0.44×FTA)) captures overall scoring efficiency including free throws.",
        "gl_to_ftr_title": "TO% & FTR (Ball Security & Free Throws)",
        "gl_to_ftr_desc": "TO% = TOV / (FGA + 0.44×FTA + TOV) measures share of possessions lost. FTR = FTM / FGA measures free throws made per field goal attempt.",
        "gl_reb_pct_title": "ORB%, OR% & DR% (Rebounding)",
        "gl_reb_pct_desc": "Share of available rebounds grabbed while on court (both offensive and defensive). For teams, defensive rebounding equals 100% - Opp ORB%.",
        "gl_rtg_usg_title": "USG%, Off/Def/Net Rtg & Pace",
        "gl_rtg_usg_desc": "USG% estimates the share of team plays finished by a player on court. Off/Def Rtg are points scored/allowed per 100 possessions, and Pace is possessions per game.",

        "gl_zones_title": "Shot Zones & Attribution (Finishing vs Spacing)",
        "gl_zones_desc": "The FIBA court splits shooting into 5 zones (Rim, Paint, Mid-Range, Corner 3, Above Break 3) coloured by eFG% vs league average. On the Radar, 'Finishing' represents the shooter's 60% credit and 'Spacing/Creation' the remaining 40% from assists and on-court gravity.",
    },
}

for _lang_code, _entries in HOME_V2_TRANSLATIONS.items():
    TRANSLATIONS[_lang_code].update(_entries)
    TEAM_DEF_ZONES_TRANSLATIONS = {
    "CA": {
        "tc_zone_mode_off": "Atac (Tir propi)",
        "tc_zone_mode_def": "Defensa (Permès al rival)",
        "tc_where_shoots_def": "ON PERMET TIRAR · DEFENSA PER ZONES",
        "tc_court_sub_def": "Color = eFG% permès vs mitjana lliga (Verd = bona defensa · Groc = mitjana · Vermell = feble)",
        "tc_share_shots_def": "% tirs rivals (color = eFG% permès)",
        "tc_efg_rank_def": "Opp eFG% · Tirs · Rànquing Def",
        "tc_pdf_tag_off": "ZONES: ATAC",
        "tc_pdf_tag_def": "ZONES: DEFENSA",
        "tc_dl_pdf_off": "Descarregar Fitxa PDF (Atac)",
        "tc_dl_pdf_def": "Descarregar Fitxa PDF (Defensa)",
    },
    "ES": {
        "tc_zone_mode_off": "Ataque (Tiro propio)",
        "tc_zone_mode_def": "Defensa (Permitido al rival)",
        "tc_where_shoots_def": "DÓNDE PERMITE TIRAR · DEFENSA POR ZONAS",
        "tc_court_sub_def": "Color = eFG% permitido vs media liga (Verde = buena defensa · Amarillo = media · Rojo = débil)",
        "tc_share_shots_def": "% tiros rivales (color = eFG% permitido)",
        "tc_efg_rank_def": "Opp eFG% · Tiros · Ranking Def",
        "tc_pdf_tag_off": "ZONAS: ATAQUE",
        "tc_pdf_tag_def": "ZONAS: DEFENSA",
        "tc_dl_pdf_off": "Descargar Ficha PDF (Ataque)",
        "tc_dl_pdf_def": "Descargar Ficha PDF (Defensa)",
    },
    "EN": {
        "tc_zone_mode_off": "Offense (Team Shots)",
        "tc_zone_mode_def": "Defense (Opp Allowed)",
        "tc_where_shoots_def": "WHERE OPPONENTS SHOOT · DEFENSE ZONES",
        "tc_court_sub_def": "Colour = Opp eFG% vs league avg (Green = strong D · Yellow = avg · Red = leaky D)",
        "tc_share_shots_def": "Opp shot share (colour = Opp eFG%)",
        "tc_efg_rank_def": "Opp eFG% · FGM/A · Def Rank",
        "tc_pdf_tag_off": "ZONES: OFFENSE",
        "tc_pdf_tag_def": "ZONES: DEFENSE",
        "tc_dl_pdf_off": "Download PDF Card (Offense)",
        "tc_dl_pdf_def": "Download PDF Card (Defense)",
    },
}

for _lang_code, _entries in TEAM_DEF_ZONES_TRANSLATIONS.items():
    TRANSLATIONS[_lang_code].update(_entries)
    PDF_REPORTS_TRANSLATIONS = {
    "CA": {
        "pdf_adv_expander": "Exportació Avançada PDF (Tots els Jugadors / Zones de Tir)",
        "pdf_format_label": "Format d'informe",
        "pdf_fmt_zones_grid": "Només Zones de Tir (Graella 2×2 · 4 jugadors/pàgina)",
        "pdf_fmt_players": "Fitxes Completes de Jugadors (1 jugador/pàgina)",
        "pdf_fmt_full_pack": "Pack Complet d'Equip (Equip + Tots els Jugadors)",
        "pdf_min_gp": "Mín. PJ dels jugadors",
        "pdf_sort_by": "Ordenar jugadors per",
        "pdf_sort_min": "Minuts (MIN)",
        "pdf_sort_pts": "Punts (PTS)",
        "pdf_sort_np": "Total Net Points",
        "pdf_select_players": "Jugadors inclosos",
        "pdf_inc_def_team": "Incloure també Fitxa d'Equip en Defensa (pàg. 2)",
        "pdf_generate_btn": "Generar Informe PDF",
        "pdf_generating_msg": "Generant pàgina {cur}/{tot}...",
        "pdf_ready_msg": "PDF generat ({pages} pàgines) llest per descarregar!",
        "pdf_download_pack_btn": "Descarregar Informe PDF ({pages} pàgines)",
        "pdf_no_players_sel": "Selecciona com a mínim 1 jugador per generar l'informe.",
        "pdf_grid_header": "ZONES DE TIR INDIVIDUALS",
        "pdf_grid_page": "Pàg.",
    },
    "ES": {
        "pdf_adv_expander": "Exportación Avanzada PDF (Todos los Jugadores / Zonas de Tiro)",
        "pdf_format_label": "Formato de informe",
        "pdf_fmt_zones_grid": "Solo Zonas de Tiro (Cuadrícula 2×2 · 4 jugadores/página)",
        "pdf_fmt_players": "Fichas Completas de Jugadores (1 jugador/página)",
        "pdf_fmt_full_pack": "Pack Completo de Equipo (Equipo + Todos los Jugadores)",
        "pdf_min_gp": "Mín. PJ de los jugadores",
        "pdf_sort_by": "Ordenar jugadores por",
        "pdf_sort_min": "Minutos (MIN)",
        "pdf_sort_pts": "Puntos (PTS)",
        "pdf_sort_np": "Total Net Points",
        "pdf_select_players": "Jugadores incluidos",
        "pdf_inc_def_team": "Incluir también Ficha de Equipo en Defensa (pág. 2)",
        "pdf_generate_btn": "Generar Informe PDF",
        "pdf_generating_msg": "Generando página {cur}/{tot}...",
        "pdf_ready_msg": "¡PDF generado ({pages} páginas) listo para descargar!",
        "pdf_download_pack_btn": "Descargar Informe PDF ({pages} páginas)",
        "pdf_no_players_sel": "Selecciona al menos 1 jugador para generar el informe.",
        "pdf_grid_header": "ZONAS DE TIRO INDIVIDUALES",
        "pdf_grid_page": "Pág.",
    },
    "EN": {
        "pdf_adv_expander": "Advanced PDF Export (Full Roster / Shot Zones)",
        "pdf_format_label": "Report Format",
        "pdf_fmt_zones_grid": "Shot Zones Only (2×2 Grid · 4 players/page)",
        "pdf_fmt_players": "Full Player Cards (1 player/page)",
        "pdf_fmt_full_pack": "Full Team Pack (Team Card + All Players)",
        "pdf_min_gp": "Min. Player GP",
        "pdf_sort_by": "Sort players by",
        "pdf_sort_min": "Minutes (MIN)",
        "pdf_sort_pts": "Points (PTS)",
        "pdf_sort_np": "Total Net Points",
        "pdf_select_players": "Included Players",
        "pdf_inc_def_team": "Also include Team Defense Card (page 2)",
        "pdf_generate_btn": "Generate PDF Report",
        "pdf_generating_msg": "Generating page {cur}/{tot}...",
        "pdf_ready_msg": "PDF generated ({pages} pages) and ready to download!",
        "pdf_download_pack_btn": "Download PDF Report ({pages} pages)",
        "pdf_no_players_sel": "Select at least 1 player to generate the report.",
        "pdf_grid_header": "INDIVIDUAL SHOT ZONES",
        "pdf_grid_page": "Page",
    },
}

for _lang_code, _entries in PDF_REPORTS_TRANSLATIONS.items():
    TRANSLATIONS[_lang_code].update(_entries)
    PACE_PLAYS_TRANSLATIONS = {
    "CA": {
        "tc_plays": "Jugades (/p)",
        "tc_tag_slow_orb": "Ritme lent per alt RO%",
        "tc_tag_slow_style": "Ritme Pausat (Estil)",
    },
    "ES": {
        "tc_plays": "Jugadas (/p)",
        "tc_tag_slow_orb": "Ritmo lento por alto RO%",
        "tc_tag_slow_style": "Ritmo Pausado (Estilo)",
    },
    "EN": {
        "tc_plays": "Plays (/g)",
        "tc_tag_slow_orb": "Pace slowed by high ORB%",
        "tc_tag_slow_style": "Slow Pace (Style)",
    },
}

for _lang_code, _entries in PACE_PLAYS_TRANSLATIONS.items():
    TRANSLATIONS[_lang_code].update(_entries)
    FAST_TOV_TRANSLATIONS = {
    "CA": {"tc_tag_fast_tov": "Ritme alt per pèrdues"},
    "ES": {"tc_tag_fast_tov": "Ritmo alto por pérdidas"},
    "EN": {"tc_tag_fast_tov": "Pace inflated by TOs"},
}

for _lang_code, _entries in FAST_TOV_TRANSLATIONS.items():
    TRANSLATIONS[_lang_code].update(_entries) 
    WL_HA_FILTERS_TRANSLATIONS = {
    "CA": {
        "flt_result": "Filtrar per Resultat",
        "flt_venue": "Filtrar per Pista",
        "flt_all": "Tots",
        "flt_wins": "Victòries",
        "flt_losses": "Derrotes",
        "flt_home": "Local",
        "flt_away": "Visitant",
        "flt_no_games_team": "No hi ha partits per a **{team}** amb aquesta combinació de filtres.",
        "flt_low_sample_warn": "Mostra reduïda ({gp} partits): baixa significació estadística. Amb menys de 5 partits, un sol duel pot distorsionar les mitjanes (recomanat ≥ 5–7 partits).",
        "flt_low_sample_pdf": "AVÍS: Mostra reduïda ({gp} partits) · Baixa significació estadística",
    },
    "ES": {
        "flt_result": "Filtrar por Resultado",
        "flt_venue": "Filtrar por Pista",
        "flt_all": "Todos",
        "flt_wins": "Victorias",
        "flt_losses": "Derrotas",
        "flt_home": "Local",
        "flt_away": "Visitante",
        "flt_no_games_team": "No hay partidos para **{team}** con esta combinación de filtros.",
        "flt_low_sample_warn": "Muestra reducida ({gp} partidos): baja significación estadística. Con menos de 5 partidos, un solo encuentro puede distorsionar las medias (recomendado ≥ 5–7 partidos).",
        "flt_low_sample_pdf": "AVISO: Muestra reducida ({gp} partidos) · Baja significación estadística",
    },
    "EN": {
        "flt_result": "Filter by Result",
        "flt_venue": "Filter by Venue",
        "flt_all": "All",
        "flt_wins": "Wins",
        "flt_losses": "Losses",
        "flt_home": "Home",
        "flt_away": "Away",
        "flt_no_games_team": "No games found for **{team}** with this filter combination.",
        "flt_low_sample_warn": "Small sample ({gp} games): low statistical significance. With fewer than 5 games, a single outlier can skew averages (≥ 5–7 games recommended).",
        "flt_low_sample_pdf": "NOTE: Small sample ({gp} games) · Low statistical significance",
    },
}

for _lang_code, _entries in WL_HA_FILTERS_TRANSLATIONS.items():
    TRANSLATIONS[_lang_code].update(_entries)
WL_HA_FILTERS_TRANSLATIONS = {
    "CA": {
        "flt_result": "Filtrar per Resultat",
        "flt_venue": "Filtrar per Pista",
        "flt_all": "Tots",
        "flt_wins": "Victòries",
        "flt_losses": "Derrotes",
        "flt_home": "Local",
        "flt_away": "Visitant",
        "flt_no_games_team": "No hi ha partits per a **{team}** amb aquesta combinació de filtres.",
        "flt_low_sample_warn": "Mostra reduïda ({gp} partits): baixa significació estadística. Amb menys de 5 partits, un sol duel pot distorsionar les mitjanes (recomanat ≥ 5–7 partits).",
        "flt_low_sample_pdf": "AVÍS: Mostra reduïda ({gp} partits) · Baixa significació estadística",
    },
    "ES": {
        "flt_result": "Filtrar por Resultado",
        "flt_venue": "Filtrar por Pista",
        "flt_all": "Todos",
        "flt_wins": "Victorias",
        "flt_losses": "Derrotas",
        "flt_home": "Local",
        "flt_away": "Visitante",
        "flt_no_games_team": "No hay partidos para **{team}** con esta combinación de filtros.",
        "flt_low_sample_warn": "Muestra reducida ({gp} partidos): baja significación estadística. Con menos de 5 partidos, un solo encuentro puede distorsionar las medias (recomendado ≥ 5–7 partidos).",
        "flt_low_sample_pdf": "AVISO: Muestra reducida ({gp} partidos) · Baja significación estadística",
    },
    "EN": {
        "flt_result": "Filter by Result",
        "flt_venue": "Filter by Venue",
        "flt_all": "All",
        "flt_wins": "Wins",
        "flt_losses": "Losses",
        "flt_home": "Home",
        "flt_away": "Away",
        "flt_no_games_team": "No games found for **{team}** with this filter combination.",
        "flt_low_sample_warn": "Small sample ({gp} games): low statistical significance. With fewer than 5 games, a single outlier can skew averages (≥ 5–7 games recommended).",
        "flt_low_sample_pdf": "NOTE: Small sample ({gp} games) · Low statistical significance",
    },
}

for _lang_code, _entries in WL_HA_FILTERS_TRANSLATIONS.items():
    TRANSLATIONS[_lang_code].update(_entries)
    ZONE_PPS_TRANSLATIONS = {
    "CA": {
        "pc_efg_rank": "eFG% · PPS · Tirs · Pctl",
        "tc_efg_rank_def": "Opp eFG% · PPS · Tirs · Def",
    },
    "ES": {
        "pc_efg_rank": "eFG% · PPS · Tiros · Pctl",
        "tc_efg_rank_def": "Opp eFG% · PPS · Tiros · Def",
    },
    "EN": {
        "pc_efg_rank": "eFG% · PPS · FGM/A · Rank",
        "tc_efg_rank_def": "Opp eFG% · PPS · FGM/A · Def",
    },
}

for _lang_code, _entries in ZONE_PPS_TRANSLATIONS.items():
    TRANSLATIONS[_lang_code].update(_entries)
    ROTATIONS_TRANSLATIONS = {
    "CA": {
        "tab_rotations": "Rotacions (Stints)",
        "rot_title": "ROTACIONS I TRAMS EN PISTA",
        "rot_sub": "Cada barra és un tram en pista. Color i número: parcial o Net Points durant aquell tram.",
        "rot_metric": "Mètrica a mostrar",
        "rot_m_pm": "+/- Real (Parcial)",
        "rot_m_tot_np": "4F Net Points (Total)",
        "rot_m_shoot": "Tir (Shooting NP)",
        "rot_m_tov": "Pèrdues (TOV NP)",
        "rot_m_orb": "Rebot (ORB NP)",
        "rot_m_ft": "Tirs Lliures (FT NP)",
        "rot_scope": "Perspectiva Net Points",
        "rot_sc_lineup": "Quintet en pista (Lineup)",
        "rot_sc_ind": "Individual (Jugador)",
        "rot_sort": "Ordenar jugadors per",
        "rot_sort_min": "Minuts totals",
        "rot_sort_start": "Ordre d'entrada",
        "rot_no_data": "Encara no hi ha dades de rotacions (STINTS_*.parquet) per a aquest partit.",
        "rot_prep_pdf": "Preparar Rotacions en PDF",
        "rot_dl_pdf": "Descarregar Rotacions en PDF",
        "rot_dur": "Durada",
        "rot_min_short": "min",
    },
    "ES": {
        "tab_rotations": "Rotaciones (Stints)",
        "rot_title": "ROTACIONES Y TRAMOS EN PISTA",
        "rot_sub": "Cada barra es un tramo en pista. Color y número: parcial o Net Points durante ese tramo.",
        "rot_metric": "Métrica a mostrar",
        "rot_m_pm": "+/- Real (Parcial)",
        "rot_m_tot_np": "4F Net Points (Total)",
        "rot_m_shoot": "Tiro (Shooting NP)",
        "rot_m_tov": "Pérdidas (TOV NP)",
        "rot_m_orb": "Rebote (ORB NP)",
        "rot_m_ft": "Tiros Libres (FT NP)",
        "rot_scope": "Perspectiva Net Points",
        "rot_sc_lineup": "Quinteto en pista (Lineup)",
        "rot_sc_ind": "Individual (Jugador)",
        "rot_sort": "Ordenar jugadores por",
        "rot_sort_min": "Minutos totales",
        "rot_sort_start": "Orden de entrada",
        "rot_no_data": "Aún no hay datos de rotaciones (STINTS_*.parquet) para este partido.",
        "rot_prep_pdf": "Preparar Rotaciones en PDF",
        "rot_dl_pdf": "Descargar Rotaciones en PDF",
        "rot_dur": "Duración",
        "rot_min_short": "min",
    },
    "EN": {
        "tab_rotations": "Rotations (Stints)",
        "rot_title": "ROTATIONS & ON-COURT STINTS",
        "rot_sub": "Each bar is one stint on court. Colour and number: team +/- or Net Points during that stint.",
        "rot_metric": "Metric",
        "rot_m_pm": "Plus/Minus (+/-)",
        "rot_m_tot_np": "4F Net Points (Total)",
        "rot_m_shoot": "Shooting NP",
        "rot_m_tov": "Turnovers NP",
        "rot_m_orb": "Rebounding NP",
        "rot_m_ft": "Free Throws NP",
        "rot_scope": "Net Points Perspective",
        "rot_sc_lineup": "On-Court Lineup",
        "rot_sc_ind": "Individual Player",
        "rot_sort": "Sort players by",
        "rot_sort_min": "Total minutes",
        "rot_sort_start": "Entry order",
        "rot_no_data": "No rotation stint data (STINTS_*.parquet) found for this game yet.",
        "rot_prep_pdf": "Prepare Rotations PDF",
        "rot_dl_pdf": "Download Rotations PDF",
        "rot_dur": "Duration",
        "rot_min_short": "min",
    },
}

for _lang_code, _entries in ROTATIONS_TRANSLATIONS.items():
    TRANSLATIONS[_lang_code].update(_entries)
AGG_ROTATIONS_TRANSLATIONS = {
    "CA": {
        "rot_agg_title": "ROTACIONS AGREGADES I PATRONS D'ÚS",
        "rot_agg_sub": "Mostra de {n_games} partits{ot_txt}. Mapa en trams de 2 minuts (0'–40') i perfil de stints.",
        "rot_agg_ot_note": " ({n_ot} amb pròrroga)",
        "rot_agg_no_data": "No s'han trobat dades de rotacions (STINTS_*.parquet) per a aquest equip amb els filtres actuals.",
        "rot_agg_m_pres": "% Temps en pista (Presència)",
        "rot_agg_sort_start": "% Titularitats",
        "rot_agg_sort_clutch": "% Minuts Clutch (35'–40')",
        "rot_agg_heatmap_title": "Mapa de Rotació Típica (0' – 40')",
        "rot_agg_quarters_title": "Balanç de l'Equip per Quarts (Mitjana per Partit)",
        "rot_agg_table_title": "Perfil de Stints per Jugador",
        "rot_agg_col_min_tot": "MIN/P",
        "rot_agg_col_starter": "% Titular",
        "rot_agg_col_clutch": "% Clutch",
        "rot_agg_col_stints_pg": "Stints/P",
        "rot_agg_col_min_stint": "Min/Stint",
        "rot_agg_col_pm40": "+/- /40m",
        "rot_agg_col_lnp40": "Lineup NP /40m",
        "rot_agg_col_inp40": "Ind NP /40m",
        "rot_agg_col_q": "Quart",
        "rot_agg_prep_pdf": "Preparar Rotacions Agregades en PDF",
        "rot_agg_dl_pdf": "Descarregar Rotacions Agregades en PDF",
        "rot_agg_hover_pres": "Presència",
        "rot_agg_hover_pm2": "+/- (per 2m)",
        "rot_agg_hover_lnp2": "Lineup NP (per 2m)",
        "rot_agg_hover_inp2": "Ind NP (per 2m)",
        "rot_agg_hover_40m": "projecció /40m",
        "rot_agg_min_gp": "Mín. partits jugats (PJ)",
    },
    "ES": {
        "rot_agg_title": "ROTACIONES AGREGADAS Y PATRONES DE USO",
        "rot_agg_sub": "Muestra de {n_games} partidos{ot_txt}. Mapa en tramos de 2 minutos (0'–40') y perfil de stints.",
        "rot_agg_ot_note": " ({n_ot} con prórroga)",
        "rot_agg_no_data": "No se encontraron datos de rotaciones (STINTS_*.parquet) para este equipo con los filtros actuales.",
        "rot_agg_m_pres": "% Tiempo en pista (Presencia)",
        "rot_agg_sort_start": "% Titularidades",
        "rot_agg_sort_clutch": "% Minutos Clutch (35'–40')",
        "rot_agg_heatmap_title": "Mapa de Rotación Típica (0' – 40')",
        "rot_agg_quarters_title": "Balance del Equipo por Cuartos (Media por Partido)",
        "rot_agg_table_title": "Perfil de Stints por Jugador",
        "rot_agg_col_min_tot": "MIN/P",
        "rot_agg_col_starter": "% Titular",
        "rot_agg_col_clutch": "% Clutch",
        "rot_agg_col_stints_pg": "Stints/P",
        "rot_agg_col_min_stint": "Min/Stint",
        "rot_agg_col_pm40": "+/- /40m",
        "rot_agg_col_lnp40": "Lineup NP /40m",
        "rot_agg_col_inp40": "Ind NP /40m",
        "rot_agg_col_q": "Cuarto",
        "rot_agg_prep_pdf": "Preparar Rotaciones Agregadas en PDF",
        "rot_agg_dl_pdf": "Descargar Rotaciones Agregadas en PDF",
        "rot_agg_hover_pres": "Presencia",
        "rot_agg_hover_pm2": "+/- (por 2m)",
        "rot_agg_hover_lnp2": "Lineup NP (por 2m)",
        "rot_agg_hover_inp2": "Ind NP (por 2m)",
        "rot_agg_hover_40m": "proyección /40m",
        "rot_agg_min_gp": "Mín. partidos jugados (PJ)",
    },
    "EN": {
        "rot_agg_title": "AGGREGATED ROTATIONS & USAGE PATTERNS",
        "rot_agg_sub": "Sample of {n_games} games{ot_txt}. 2-minute bins (0'–40') and player stint profiles.",
        "rot_agg_ot_note": " ({n_ot} with OT)",
        "rot_agg_no_data": "No rotation stint data (STINTS_*.parquet) found for this team with the current filters.",
        "rot_agg_m_pres": "% Time on Court (Presence)",
        "rot_agg_sort_start": "Starter %",
        "rot_agg_sort_clutch": "Clutch Min % (35'–40')",
        "rot_agg_heatmap_title": "Typical Rotation Map (0' – 40')",
        "rot_agg_quarters_title": "Team Quarter Breakdown (Per Game Avg)",
        "rot_agg_table_title": "Player Stint Profiles",
        "rot_agg_col_min_tot": "MPG",
        "rot_agg_col_starter": "Start %",
        "rot_agg_col_clutch": "Clutch %",
        "rot_agg_col_stints_pg": "Stints/G",
        "rot_agg_col_min_stint": "Min/Stint",
        "rot_agg_col_pm40": "+/- /40m",
        "rot_agg_col_lnp40": "Lineup NP /40m",
        "rot_agg_col_inp40": "Ind NP /40m",
        "rot_agg_col_q": "Quarter",
        "rot_agg_prep_pdf": "Prepare Aggregated Rotations PDF",
        "rot_agg_dl_pdf": "Download Aggregated Rotations PDF",
        "rot_agg_hover_pres": "Presence",
        "rot_agg_hover_pm2": "+/- (per 2m)",
        "rot_agg_hover_lnp2": "Lineup NP (per 2m)",
        "rot_agg_hover_inp2": "Ind NP (per 2m)",
        "rot_agg_hover_40m": "per 40m",
        "rot_agg_min_gp": "Min. Games Played (GP)",
    },
}

for _lang_code, _entries in AGG_ROTATIONS_TRANSLATIONS.items():
    TRANSLATIONS[_lang_code].update(_entries)

LINEUPS_TRANSLATIONS = {
    "CA": {
        "lu_tab_rot": "Rotació i Ús (0'–40')",
        "lu_tab_combos": "Quintets, Parelles i On/Off",
        "lu_no_data": "Encara no hi ha fitxers de quintets (LINEUPS_*.parquet) per a aquests partits. Executa el generador de stints i torna a sincronitzar.",
        "lu_view_type": "Tipus d'Agrupació",
        "lu_v_5": "Quintets (5-Man)",
        "lu_v_2": "Parelles (2-Man)",
        "lu_v_3": "Trios (3-Man)",
        "lu_v_onoff": "On / Off per Jugador",
        "lu_min_mins": "Mín. minuts junts",
        "lu_min_on_mins": "Mín. minuts en pista",
        "lu_sort_by": "Ordenar per",
        "lu_col_combo": "Combinació",
        "lu_col_min": "MIN",
        "lu_col_min_pct": "% Min",
        "lu_col_off_rtg": "Off Rtg",
        "lu_col_def_rtg": "Def Rtg",
        "lu_col_net_rtg": "Net Rtg",
        "lu_col_np40": "Total NP /40m",
        "lu_col_min_on": "MIN On",
        "lu_col_min_off": "MIN Off",
        "lu_col_net_on": "Net Rtg ON",
        "lu_col_net_off": "Net Rtg OFF",
        "lu_col_diff_net": "Diff Net Rtg",
        "lu_col_efg_on": "eFG% ON",
        "lu_col_efg_off": "eFG% OFF",
        "lu_col_np_on": "NP/40m ON",
        "lu_col_np_off": "NP/40m OFF",
        "lu_col_diff_np": "Diff NP/40m",
        "lu_prep_pdf": "Preparar Quintets i On/Off en PDF",
        "lu_dl_pdf": "Descarregar Quintets i On/Off en PDF",
        "lu_pdf_title": "QUINTETS, PARELLES I ON/OFF",
        "lu_pdf_top5": "Top Quintets (5-Man)",
        "lu_pdf_top2": "Top Parelles (2-Man)",
        "lu_pdf_onoff": "Impacte On / Off per Jugador",
    },
    "ES": {
        "lu_tab_rot": "Rotación y Uso (0'–40')",
        "lu_tab_combos": "Quintetos, Parejas y On/Off",
        "lu_no_data": "Aún no hay archivos de quintetos (LINEUPS_*.parquet) para estos partidos. Ejecuta el generador de stints y vuelve a sincronizar.",
        "lu_view_type": "Tipo de Agrupación",
        "lu_v_5": "Quintetos (5-Man)",
        "lu_v_2": "Parejas (2-Man)",
        "lu_v_3": "Tríos (3-Man)",
        "lu_v_onoff": "On / Off por Jugador",
        "lu_min_mins": "Mín. minutos juntos",
        "lu_min_on_mins": "Mín. minutos en pista",
        "lu_sort_by": "Ordenar por",
        "lu_col_combo": "Combinación",
        "lu_col_min": "MIN",
        "lu_col_min_pct": "% Min",
        "lu_col_off_rtg": "Off Rtg",
        "lu_col_def_rtg": "Def Rtg",
        "lu_col_net_rtg": "Net Rtg",
        "lu_col_np40": "Total NP /40m",
        "lu_col_min_on": "MIN On",
        "lu_col_min_off": "MIN Off",
        "lu_col_net_on": "Net Rtg ON",
        "lu_col_net_off": "Net Rtg OFF",
        "lu_col_diff_net": "Diff Net Rtg",
        "lu_col_efg_on": "eFG% ON",
        "lu_col_efg_off": "eFG% OFF",
        "lu_col_np_on": "NP/40m ON",
        "lu_col_np_off": "NP/40m OFF",
        "lu_col_diff_np": "Diff NP/40m",
        "lu_prep_pdf": "Preparar Quintetos y On/Off en PDF",
        "lu_dl_pdf": "Descargar Quintetos y On/Off en PDF",
        "lu_pdf_title": "QUINTETOS, PAREJAS Y ON/OFF",
        "lu_pdf_top5": "Top Quintetos (5-Man)",
        "lu_pdf_top2": "Top Parejas (2-Man)",
        "lu_pdf_onoff": "Impacto On / Off por Jugador",
    },
    "EN": {
        "lu_tab_rot": "Rotation & Usage (0'–40')",
        "lu_tab_combos": "Lineups, Pairs & On/Off",
        "lu_no_data": "No lineup files (LINEUPS_*.parquet) found for these games yet. Run the stint generator and sync again.",
        "lu_view_type": "Grouping",
        "lu_v_5": "5-Man Lineups",
        "lu_v_2": "2-Man Pairs",
        "lu_v_3": "3-Man Trios",
        "lu_v_onoff": "Player On / Off",
        "lu_min_mins": "Min. Minutes Together",
        "lu_min_on_mins": "Min. Minutes On Court",
        "lu_sort_by": "Sort by",
        "lu_col_combo": "Lineup / Combo",
        "lu_col_min": "MIN",
        "lu_col_min_pct": "Min %",
        "lu_col_off_rtg": "Off Rtg",
        "lu_col_def_rtg": "Def Rtg",
        "lu_col_net_rtg": "Net Rtg",
        "lu_col_np40": "Total NP /40m",
        "lu_col_min_on": "MIN On",
        "lu_col_min_off": "MIN Off",
        "lu_col_net_on": "Net Rtg ON",
        "lu_col_net_off": "Net Rtg OFF",
        "lu_col_diff_net": "Diff Net Rtg",
        "lu_col_efg_on": "eFG% ON",
        "lu_col_efg_off": "eFG% OFF",
        "lu_col_np_on": "NP/40m ON",
        "lu_col_np_off": "NP/40m OFF",
        "lu_col_diff_np": "Diff NP/40m",
        "lu_prep_pdf": "Prepare Lineups & On/Off PDF",
        "lu_dl_pdf": "Download Lineups & On/Off PDF",
        "lu_pdf_title": "LINEUPS, PAIRS & ON/OFF",
        "lu_pdf_top5": "Top 5-Man Lineups",
        "lu_pdf_top2": "Top 2-Man Pairs",
        "lu_pdf_onoff": "Player On / Off Impact",
    },
}

for _lang_code, _entries in LINEUPS_TRANSLATIONS.items():
    TRANSLATIONS[_lang_code].update(_entries)

STINTS_OFF_DEF_TRANSLATIONS = {
    "CA": {
        "rot_phase": "Atac / Defensa",
        "rot_ph_net": "Net (Atac + Def)",
        "rot_ph_off": "Atac",
        "rot_ph_def": "Defensa",
        "rot_offdef_missing": "Aquests fitxers de stints encara no tenen el desglossament Atac/Defensa. Executa el generador i sincronitza per veure'l.",
    },
    "ES": {
        "rot_phase": "Ataque / Defensa",
        "rot_ph_net": "Neto (Atq + Def)",
        "rot_ph_off": "Ataque",
        "rot_ph_def": "Defensa",
        "rot_offdef_missing": "Estos archivos de stints aún no tienen el desglose Ataque/Defensa. Ejecuta el generador y sincroniza para verlo.",
    },
    "EN": {
        "rot_phase": "Offense / Defense",
        "rot_ph_net": "Net (Off + Def)",
        "rot_ph_off": "Offense",
        "rot_ph_def": "Defense",
        "rot_offdef_missing": "These stint files do not include the Offense/Defense split yet. Run the generator and sync to enable it.",
    },
}

for _lang_code, _entries in STINTS_OFF_DEF_TRANSLATIONS.items():
    TRANSLATIONS[_lang_code].update(_entries)
