"""
Accès aux données (Yahoo Finance via yfinance) : AUCUN calcul ici.

Ce module n'importe pas Streamlit : il est utilisable tel quel par le
digest Telegram (GitHub Actions) comme par l'application web.
"""

import time

import yfinance as yf

from config import ESSAIS, PAUSE_ENTRE_ESSAIS, PERIODE_HISTORIQUE


class Session:
    """
    Contexte d'une récupération complète (un « snapshot »).
    - series : évite de télécharger deux fois le même symbole
    - taux   : cache des taux de change (valable pour ce snapshot seulement,
               contrairement au cache global du script d'origine qui aurait
               persisté indéfiniment dans un serveur Streamlit)
    - journal: erreurs rencontrées, affichées dans l'onglet Data & Methodology
    """

    def __init__(self):
        self.series = {}
        self.taux = {}
        self.journal = []

    def noter(self, symbole, message):
        self.journal.append({"Symbol": symbole, "Issue": message})


def telecharger_cours(symbole, ctx):
    """Série des cours de clôture (8 mois), ou None. 3 essais comme avant."""
    if symbole in ctx.series:
        return ctx.series[symbole]

    cours = None
    derniere_erreur = None
    for _ in range(ESSAIS):  # Yahoo échoue parfois ponctuellement
        try:
            df = yf.Ticker(symbole).history(period=PERIODE_HISTORIQUE)
            if "Close" not in df:
                raise ValueError("aucune donnée renvoyée par Yahoo")
            serie = df["Close"].dropna()
            if len(serie) >= 2:
                cours = serie
                break
            derniere_erreur = f"historique insuffisant ({len(serie)} point(s))"
        except Exception as exc:
            derniere_erreur = f"{type(exc).__name__}: {exc}"
        time.sleep(PAUSE_ENTRE_ESSAIS)

    if cours is None:
        ctx.noter(symbole, derniere_erreur or "données indisponibles")
    ctx.series[symbole] = cours
    return cours


def taux_vers_usd(devise, ctx):
    """Taux de conversion devise -> USD (None si indisponible)."""
    if not devise or devise == "USD":
        return 1.0 if devise == "USD" else None
    if devise in ("GBp", "GBX"):          # pence sterling
        taux_gbp = taux_vers_usd("GBP", ctx)
        return taux_gbp / 100 if taux_gbp else None
    if devise in ctx.taux:
        return ctx.taux[devise]

    taux = None
    derniere_erreur = None
    for _ in range(ESSAIS):
        try:
            serie = yf.Ticker(f"{devise}USD=X").history(period="5d")["Close"].dropna()
            if len(serie) >= 1:
                taux = float(serie.iloc[-1])
                break
            derniere_erreur = "aucun taux renvoyé"
        except Exception as exc:
            derniere_erreur = f"{type(exc).__name__}: {exc}"
        time.sleep(PAUSE_ENTRE_ESSAIS)
    if taux is None:
        ctx.noter(f"{devise}USD=X", f"taux de change indisponible ({derniere_erreur})")
    ctx.taux[devise] = taux
    return taux


def capitalisation_usd(symbole, ctx):
    """Capitalisation boursière convertie en USD, ou None si indisponible."""
    derniere_erreur = None
    for _ in range(ESSAIS):
        try:
            ticker = yf.Ticker(symbole)
            info = ticker.info or {}
            cap = info.get("marketCap")
            devise = info.get("currency")
            if not cap or not devise:
                fast = ticker.fast_info
                cap = cap or fast["market_cap"]
                devise = devise or fast["currency"]
            taux = taux_vers_usd(devise, ctx)
            if cap and taux:
                return float(cap) * taux
            derniere_erreur = "capitalisation ou taux de change manquant"
        except Exception as exc:
            derniere_erreur = f"{type(exc).__name__}: {exc}"
        time.sleep(PAUSE_ENTRE_ESSAIS)
    ctx.noter(symbole, f"capitalisation indisponible, médiane imputée ({derniere_erreur})")
    return None
