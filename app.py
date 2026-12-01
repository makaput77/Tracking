"""
Market Monitor : application Streamlit (point d'entrée).

Lancement local :  streamlit run app.py
Les calculs sont dans calculations.py, les accès Yahoo dans data.py,
le digest Telegram dans telegram_digest.py (indépendant de cette application).
"""

import pandas as pd
import streamlit as st

import charts
import components as ui
from calculations import construire_snapshot, evaluer_qualite, synthese
from config import GROUPES, SEUIL_ALERTE, TTL_CACHE_SECONDES

st.set_page_config(page_title="Market Monitor", page_icon="📊",
                   layout="wide", initial_sidebar_state="expanded")
ui.injecter_css()

PERIODES = {"1M": 31, "3M": 92, "6M": 183, "Max (~8M)": None}


# ------------------------------- données -----------------------------------
@st.cache_data(ttl=TTL_CACHE_SECONDES, show_spinner=False)
def charger_snapshot():
    """Une seule récupération complète, partagée entre tous les utilisateurs."""
    return construire_snapshot()


def obtenir_snapshot():
    with st.spinner("Fetching market data from Yahoo Finance (can take 1–2 min)…"):
        snap = charger_snapshot()
    resultats = [r for _, rs in snap["groupes"] for _, r in rs]
    if resultats and sum(r is None for r in resultats) > len(resultats) / 2:
        # Échec massif (ex : limitation de débit Yahoo) : on ne garde pas ce
        # résultat en cache, la prochaine actualisation relancera la récupération.
        charger_snapshot.clear()
    return snap


# ------------------------------- pages --------------------------------------
def page_overview(snap):
    groupes = snap["groupes"]
    actions, alertes, dates = synthese(groupes)
    tous = [(g, n, r) for g, rs in groupes for n, r in rs]
    dispo = sum(r is not None for _, _, r in tous)

    st.title("Market Overview")
    st.caption(f"Latest available session: {max(dates):%a %d %b %Y}" if dates
               else "No data available")

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        if actions:
            m = max(actions, key=lambda r: r["j"])
            ui.kpi("Best performer · 1D", ui.nom_affiche(m["nom"]),
                   ui.fmt_pct(m["j"]), ui.classe_perf(m["j"]))
        else:
            ui.kpi("Best performer · 1D", "–", "no data")
    with c2:
        if actions:
            p = min(actions, key=lambda r: r["j"])
            ui.kpi("Weakest performer · 1D", ui.nom_affiche(p["nom"]),
                   ui.fmt_pct(p["j"]), ui.classe_perf(p["j"]))
        else:
            ui.kpi("Weakest performer · 1D", "–", "no data")
    with c3:
        ui.kpi("Large moves", str(len(alertes)), f"|1D| ≥ {SEUIL_ALERTE:.0f}%",
               "neg" if alertes else "")
    with c4:
        ui.kpi("Data coverage", f"{dispo}/{len(tous)}", "assets with data",
               "" if dispo == len(tous) else "neg")
    st.caption("Best / weakest exclude Indices and Commodities & FX, as in the daily digest.")

    if alertes:
        detail = " · ".join(f"**{ui.nom_affiche(r['nom'])}** {ui.fmt_pct(r['j'])}"
                            for r in alertes)
        st.warning(f"🚨 Large moves (≥ {SEUIL_ALERTE:.0f}% in 1 day): {detail}")
    else:
        st.success(f"No 1-day move ≥ {SEUIL_ALERTE:.0f}% today.")

    st.subheader("Performance ranking")
    f1, f2 = st.columns([1, 2])
    horizon = f1.radio("Horizon", ["1D", "1M", "6M"], horizontal=True)
    titres = [g for g, _ in groupes]
    choix = f2.multiselect("Groups", titres, default=titres, format_func=ui.titre_en)
    cle = {"1D": "j", "1M": "m", "6M": "s"}[horizon]
    libs, vals = [], []
    for g, n, r in tous:
        if g in choix and r is not None:
            libs.append(ui.libelle(n, r))
            vals.append(r[cle])
    if libs:
        st.plotly_chart(charts.barres_performance(libs, vals, f"{horizon} performance (%)"))
    else:
        st.info("Select at least one group with available data.")
    indispo = [ui.nom_affiche(n) for g, n, r in tous if r is None and g in choix]
    n_sans = sum(1 for g, n, r in tous if g in choix and r is not None and r[cle] is None)
    if indispo:
        st.caption(f"Unavailable (not plotted): {', '.join(indispo)}")
    if n_sans:
        st.caption(f"{n_sans} asset(s) without {horizon} data are not plotted.")


def page_markets(snap):
    groupes = snap["groupes"]
    st.title("Markets")
    st.caption("Click a column header to sort. 1M ≈ 21 sessions · 6M ≈ 126 sessions · "
               "🚨 = |1D| ≥ %.0f%% · comp. = market-cap-weighted composite · "
               "“–” = data unavailable." % SEUIL_ALERTE)
    onglets = st.tabs(["All"] + [ui.titre_en(g) for g, _ in groupes])
    with onglets[0]:
        recherche = st.text_input("Search an asset", placeholder="e.g. Airbus, Gold…")
        tout, mapping = [], {}
        for g, rs in groupes:
            for n, r in rs:
                tout.append((n, r))
                mapping[n] = g
        if recherche:
            q = recherche.strip().lower()
            tout = [(n, r) for n, r in tout if q in ui.nom_affiche(n).lower()]
        if tout:
            ui.afficher_tableau(ui.tableau_resultats(tout, titre_groupe=mapping))
        else:
            st.info("No asset matches your search.")
    for onglet, (g, rs) in zip(onglets[1:], groupes):
        with onglet:
            ui.afficher_tableau(ui.tableau_resultats(rs))


def _choisir_actif(groupes, journal):
    """Sélecteurs groupe + actif ; renvoie (nom, résultat)."""
    c1, c2 = st.columns(2)
    titres = [g for g, _ in groupes]
    g = c1.selectbox("Group", titres, format_func=ui.titre_en)
    rs = dict(groupes)[g]
    noms = [n for n, _ in rs]
    n = c2.selectbox("Asset", noms,
                     format_func=lambda n: ui.libelle(n, dict(rs)[n]))
    return n, dict(rs)[n]


def page_explorer(snap):
    st.title("Asset Explorer")
    nom, r = _choisir_actif(snap["groupes"], snap["erreurs"])
    if r is None:
        st.error(f"No data available for {ui.nom_affiche(nom)}.")
        liees = [e for e in snap["erreurs"] if e["Symbol"] in _symboles_de(nom)]
        if liees:
            st.dataframe(pd.DataFrame(liees), hide_index=True)
        return

    k = st.columns(4)
    with k[0]:
        ui.kpi("Last", ui.fmt_prix(r["prix"], r["symbole"]), f"as of {r['date']:%d %b %Y}")
    for col, (lab, cle, d) in zip(k[1:], [("1D", "j", 1), ("1M", "m", 1), ("6M", "s", 1)]):
        with col:
            ui.kpi(lab, ui.fmt_pct(r[cle], d), "", ui.classe_perf(r[cle]))

    periode = st.radio("Period", list(PERIODES), horizontal=True, index=2)
    jours = PERIODES[periode]

    if r["composants"] is None:
        serie = charts.fenetre(r["serie"], jours)
        dec = 4 if r["symbole"] in ui.DECIMALES_PRIX else 2
        st.plotly_chart(charts.courbe_prix(serie, f"{ui.nom_affiche(nom)} · {r['symbole']}", dec))
        st.caption("Daily closing prices from Yahoo Finance. Prices are adjusted by yfinance "
                   "for splits and dividends (auto-adjust), so they may differ slightly from "
                   "quoted prices. BAE Systems is shown in £ (pence ÷ 100).")
        return

    # Composite
    comps = r["composants"]
    st.info("Composite = market-cap-weighted average of the **performances** of its components "
            "(local currency, no FX bias). It is not an index level, so no composite price "
            "series is plotted; component curves below are rebased to 100.")
    if r["manquants"]:
        st.warning("Components without data (excluded, weights renormalised): "
                   + ", ".join(r["manquants"]))
    series = {c["symbole"]: charts.fenetre(c["serie"], jours) for c in comps}
    st.plotly_chart(charts.courbes_base_100(series, "Components · rebased to 100"))
    g1, g2 = st.columns([2, 3])
    with g1:
        st.plotly_chart(charts.barres_poids([c["symbole"] for c in comps],
                                            [c["poids"] for c in comps],
                                            [c["cap_imputee"] for c in comps]))
        st.caption("Grey bars: market cap unavailable, median of known caps imputed.")
    with g2:
        df = pd.DataFrame([{
            "Symbol": c["symbole"],
            "Weight": c["poids"] * 100,
            "Mkt cap (USD bn)": (c["cap_usd"] / 1e9) if c["cap_usd"] else float("nan"),
            "Cap imputed": "yes" if c["cap_imputee"] else "",
            "1D": c["j"] if c["j"] is not None else float("nan"),
            "1M": c["m"] if c["m"] is not None else float("nan"),
            "6M": c["s"] if c["s"] is not None else float("nan"),
            "As of": c["date"],
        } for c in comps]).sort_values("Weight", ascending=False)
        styler = (df.style
                  .map(ui._couleur_cellule, subset=["1D", "1M", "6M"])
                  .format({"Weight": "{:.1f}%", "Mkt cap (USD bn)": "{:,.0f}",
                           "1D": lambda v: ui.fmt_pct(v, 1),
                           "1M": lambda v: ui.fmt_pct(v, 0),
                           "6M": lambda v: ui.fmt_pct(v, 0)}, na_rep="–"))
        st.dataframe(styler, hide_index=True)


def _symboles_de(nom):
    for _, actifs in GROUPES:
        for n, cible, _ in actifs:
            if n == nom:
                return cible if isinstance(cible, list) else [cible]
    return []


def page_compare(snap):
    st.title("Compare")
    st.caption("Individual assets only. Curves are rebased to 100 at the start of the period, "
               "in each asset's local currency (no FX adjustment).")
    dispo = {}
    for g, rs in snap["groupes"]:
        for n, r in rs:
            if r is not None and r["serie"] is not None:
                dispo[ui.nom_affiche(n)] = r["serie"]
    if not dispo:
        st.info("No price series available.")
        return
    defaut = [n for n in ("CAC 40", "S&P 500", "Nasdaq 100") if n in dispo]
    choix = st.multiselect("Assets", list(dispo), default=defaut)
    periode = st.radio("Period", list(PERIODES), horizontal=True, index=2)
    if not choix:
        st.info("Select at least one asset.")
        return
    jours = PERIODES[periode]
    fenetres = {n: charts.fenetre(dispo[n], jours) for n in choix}
    st.plotly_chart(charts.courbes_base_100(fenetres, f"Relative performance · {periode}"))
    lignes = []
    for n, s in fenetres.items():
        s = s.dropna()
        lignes.append({"Asset": n,
                       "Period return": (s.iloc[-1] / s.iloc[0] - 1) * 100 if len(s) > 1
                       else float("nan"),
                       "From": s.index[0].date() if len(s) else None,
                       "To": s.index[-1].date() if len(s) else None})
    df = pd.DataFrame(lignes).sort_values("Period return", ascending=False)
    st.dataframe(df.style.map(ui._couleur_cellule, subset=["Period return"])
                 .format({"Period return": lambda v: ui.fmt_pct(v, 1)}), hide_index=True)


def page_data(snap):
    st.title("Data & Methodology")
    q = pd.DataFrame(evaluer_qualite(snap["groupes"]))
    q["Group"] = q["Group"].map(ui.titre_en)
    q["Asset"] = q["Asset"].map(ui.nom_affiche)
    compte = q["Status"].value_counts()
    k = st.columns(4)
    for col, s in zip(k, ["OK", "Partial", "Stale", "Unavailable"]):
        with col:
            ui.kpi(s, str(int(compte.get(s, 0))), "",
                   "neg" if s != "OK" and compte.get(s, 0) else "")
    statuts = st.multiselect("Filter by status", ["OK", "Partial", "Stale", "Unavailable"],
                             default=["Partial", "Stale", "Unavailable"])
    st.dataframe(q[q["Status"].isin(statuts)] if statuts else q, hide_index=True)

    st.subheader("Fetch log")
    if snap["erreurs"]:
        st.dataframe(pd.DataFrame(snap["erreurs"]), hide_index=True)
    else:
        st.success("No error during the last fetch.")

    st.subheader("Methodology")
    st.markdown(f"""
- **Source**: Yahoo Finance through the unofficial `yfinance` library (8 months of daily history, 3 attempts per symbol).
- **1D / 1M / 6M**: variation between the last close and the close 1 / 21 / 126 trading sessions earlier.
- **Composites**: average of component performances (local currency) weighted by current market cap converted to USD. Missing components are dropped and weights renormalised per horizon; below 50 % coverage the horizon is shown as unavailable. A missing market cap is replaced by the median of known caps.
- **Alerts**: 🚨 when |1D| ≥ {SEUIL_ALERTE:.0f}%.
- **Cache**: data is refreshed at most every {TTL_CACHE_SECONDES // 60} minutes (or on demand with the Refresh button).

**Known limitations**
- `yfinance` is not an official Yahoo API: it can be rate-limited (frequent on shared hosting such as Streamlit Community Cloud), return partial data, or change without notice. Data is not guaranteed and is delayed.
- Prices are auto-adjusted for splits **and dividends**: 1M/6M for stocks are close to total return, while index values are price-only.
- US sessions may be still running when data is fetched: the last point can be an intraday value.
- Each asset uses its own last two bars: assets from different exchanges can refer to different dates (see “As of”).
- Market caps from Yahoo can be inconsistent (currency, pence vs pounds for LSE listings, share classes) and are based on *current* caps, not on caps at the start of the period.
- Some tickers may not map to the intended security on Yahoo (e.g. `ANT`, `SPCX`, `LUNR` labelled “Intuitive”): check the Fetch log and the “As of” dates.
""")


# ------------------------------- navigation ---------------------------------
PAGES = {
    "Overview": page_overview,
    "Markets": page_markets,
    "Asset Explorer": page_explorer,
    "Compare": page_compare,
    "Data & Methodology": page_data,
}

with st.sidebar:
    st.markdown("### 📊 Market Monitor")
    page = st.radio("Navigation", list(PAGES), label_visibility="collapsed")
    st.divider()
    if st.button("🔄 Refresh data", width="stretch"):
        st.cache_data.clear()
        st.rerun()

snapshot = obtenir_snapshot()

with st.sidebar:
    st.caption(f"Last update: {snapshot['horodatage']:%d %b %Y, %H:%M %Z}")
    st.caption(f"Data cached up to {TTL_CACHE_SECONDES // 60} min · source: Yahoo Finance")

if not any(r is not None for _, rs in snapshot["groupes"] for _, r in rs):
    st.error("No data could be retrieved from Yahoo Finance (connection issue or rate "
             "limit). Wait a few minutes, then click “Refresh data”.")
    if snapshot["erreurs"]:
        st.dataframe(pd.DataFrame(snapshot["erreurs"]), hide_index=True)
    st.stop()

PAGES[page](snapshot)
