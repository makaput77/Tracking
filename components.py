"""Éléments visuels réutilisables (CSS, cartes KPI, tableaux, formats)."""

import html
import math

import pandas as pd
import streamlit as st

from config import DECIMALES_PRIX, NOMS_EN, SEUIL_ALERTE, TITRES_EN
from calculations import trier_resultats

NAN = math.nan

CSS = """
<style>
.block-container {padding-top: 2rem; max-width: 1400px;}
.kpi {border: 1px solid rgba(128,128,128,.28); border-radius: 8px;
      padding: 12px 14px; margin-bottom: 8px;}
.kpi-label {font-size: .72rem; text-transform: uppercase; letter-spacing: .05em;
            opacity: .65;}
.kpi-value {font-size: 1.4rem; font-weight: 600; line-height: 1.35;}
.kpi-sub {font-size: .8rem; opacity: .65; min-height: 1.1em;}
.pos {color: #16a34a;} .neg {color: #dc2626;}
</style>
"""


def injecter_css():
    st.markdown(CSS, unsafe_allow_html=True)


# ----------------------------- libellés -----------------------------------
def titre_en(titre):
    return TITRES_EN.get(titre, titre)


def nom_affiche(nom):
    """Nom lisible : astérisque US retiré, libellé anglais si défini."""
    return NOMS_EN.get(nom, nom).rstrip("*")


def libelle(nom, r):
    """Libellé d'un actif ; les composites sont marqués (comp.)."""
    suffixe = " (comp.)" if r is not None and r.get("composants") is not None else ""
    return nom_affiche(nom) + suffixe


# ------------------------------ formats -----------------------------------
def fmt_pct(v, decimales=1):
    if v is None or pd.isna(v):
        return "–"
    if round(v, decimales) == 0:
        v = 0.0  # évite "-0.0%"
    return f"{v:+,.{decimales}f}%"


def fmt_prix(valeur, symbole=None):
    if valeur is None:
        return "comp."
    if symbole in DECIMALES_PRIX:
        d = DECIMALES_PRIX[symbole]
    else:
        d = 0 if valeur >= 1000 else 2
    return f"{valeur:,.{d}f}"


def classe_perf(v):
    if v is None or pd.isna(v) or round(v, 1) == 0:
        return ""
    return "pos" if v > 0 else "neg"


def _couleur_cellule(v):
    if v is None or pd.isna(v):
        return "color: #94a3b8"
    if v > 0:
        return "color: #16a34a; font-weight: 600"
    if v < 0:
        return "color: #dc2626; font-weight: 600"
    return ""


# ------------------------------ composants --------------------------------
def kpi(label, valeur, sous_titre="", classe=""):
    st.markdown(
        f'<div class="kpi"><div class="kpi-label">{html.escape(label)}</div>'
        f'<div class="kpi-value {classe}">{html.escape(valeur)}</div>'
        f'<div class="kpi-sub">{html.escape(sous_titre)}</div></div>',
        unsafe_allow_html=True,
    )


def tableau_resultats(resultats, titre_groupe=None):
    """
    DataFrame d'affichage à partir de [(nom, resultat|None)].
    Les valeurs manquantes restent NaN (affichées « – »), jamais 0.
    `titre_groupe` : dict nom -> groupe pour ajouter une colonne Group.
    """
    lignes = []
    for nom, r in trier_resultats(resultats):
        base = {"Asset": libelle(nom, r)}
        if titre_groupe is not None:
            base["Group"] = titre_en(titre_groupe[nom])
        if r is None:
            lignes.append({**base, "Last": "unavailable", "1D": NAN, "1M": NAN,
                           "6M": NAN, "Alert": "", "As of": None})
            continue
        j = r["j"]
        lignes.append({
            **base,
            "Last": fmt_prix(r["prix"], r["symbole"]),
            "1D": NAN if j is None else j,
            "1M": NAN if r["m"] is None else r["m"],
            "6M": NAN if r["s"] is None else r["s"],
            "Alert": "🚨" if (j is not None and abs(j) >= SEUIL_ALERTE) else "",
            "As of": r["date"],
        })
    return pd.DataFrame(lignes)


def afficher_tableau(df):
    """Tableau interactif (triable par clic sur l'en-tête), perf colorées."""
    styler = (
        df.style
        .map(_couleur_cellule, subset=["1D", "1M", "6M"])
        .format({"1D": lambda v: fmt_pct(v, 1),
                 "1M": lambda v: fmt_pct(v, 0),
                 "6M": lambda v: fmt_pct(v, 0)})
    )
    hauteur = min(38 * (len(df) + 1) + 3, 640)
    st.dataframe(styler, hide_index=True, height=hauteur)
