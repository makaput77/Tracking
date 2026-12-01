"""
Calculs : variations, indicateurs composites pondérés par capitalisation,
classements et alertes. La logique est celle du script d'origine ; les
résultats contiennent en plus les séries de cours et le détail des
composants (pour les graphiques et la transparence des pondérations).

Ce module n'importe pas Streamlit.
"""

import statistics
from datetime import datetime
from zoneinfo import ZoneInfo

from config import FUSEAU, GROUPES, GROUPES_HORS_CLASSEMENT, HORIZONS_SEANCES, SEUIL_ALERTE
from data import Session, capitalisation_usd, telecharger_cours


def variation(cours, jours):
    """Variation en % entre le dernier cours et celui d'il y a jours séances."""
    if len(cours) <= jours:
        return None  # historique trop court (ex : société récemment cotée)
    return (cours.iloc[-1] / cours.iloc[-1 - jours] - 1) * 100


def _serie_propre(serie):
    """Série sans fuseau horaire, une valeur par jour (pour les graphiques)."""
    idx = serie.index
    if getattr(idx, "tz", None) is not None:
        idx = idx.tz_localize(None)
    propre = serie.copy()
    propre.index = idx.normalize()
    return propre[~propre.index.duplicated(keep="last")]


def recuperer(nom, symbole, diviseur, ctx):
    """Renvoie un dictionnaire de résultats, ou None si les données manquent."""
    cours = telecharger_cours(symbole, ctx)
    if cours is None:
        return None

    return {
        "nom": nom,
        "symbole": symbole,
        "prix": cours.iloc[-1] / diviseur,
        "j": variation(cours, HORIZONS_SEANCES["j"]),     # 1 jour
        "m": variation(cours, HORIZONS_SEANCES["m"]),     # ~1 mois
        "s": variation(cours, HORIZONS_SEANCES["s"]),     # ~6 mois
        "date": cours.index[-1].date(),
        "serie": _serie_propre(cours / diviseur),
        "composants": None,
    }


def recuperer_composite(nom, symboles, ctx):
    """
    Performance composite pondérée par capitalisation.
    - Les performances sont des pourcentages calculés en devise locale de
      chaque titre : aucun biais de change. Seules les pondérations sont
      converties en USD pour être comparables entre elles.
    - Les pondérations sont recalculées à chaque exécution.
    - Pour chaque horizon, les composants sans donnée sont écartés et les
      poids renormalisés. Sous 50 % de couverture, l'horizon est indisponible.
    """
    composants = []
    for symbole in symboles:
        r = recuperer(symbole, symbole, 1, ctx)
        if r is not None:
            composants.append((r, capitalisation_usd(symbole, ctx)))

    if not composants:
        return None

    # Capitalisation manquante : on impute la médiane des capitalisations
    # connues ; si aucune n'est connue, pondération égale.
    caps_connues = [c for _, c in composants if c]
    cap_defaut = statistics.median(caps_connues) if caps_connues else 1.0
    poids = [(r, c if c else cap_defaut) for r, c in composants]

    resultat = {
        "nom": nom,
        "symbole": None,
        "prix": None,
        "date": max(r["date"] for r, _ in poids),
        "serie": None,
    }
    for horizon in ("j", "m", "s"):
        valides = [(r[horizon], p) for r, p in poids if r[horizon] is not None]
        if len(valides) * 2 < len(symboles):
            resultat[horizon] = None
            continue
        total = sum(p for _, p in valides)
        resultat[horizon] = sum(v * p for v, p in valides) / total

    # Détail des composants (ajout : transparence des pondérations)
    total_cap = sum(p for _, p in poids)
    recuperes = {r["symbole"] for r, _ in poids}
    resultat["composants"] = [
        {
            "symbole": r["symbole"],
            "cap_usd": c,                    # None = imputée
            "cap_imputee": not c,
            "poids": p / total_cap,          # poids nominal (tous composants)
            "j": r["j"], "m": r["m"], "s": r["s"],
            "date": r["date"],
            "serie": r["serie"],
        }
        for (r, c), (_, p) in zip(composants, poids)
    ]
    resultat["manquants"] = [s for s in symboles if s not in recuperes]
    resultat["n_symboles"] = len(symboles)
    return resultat


def recuperer_entree(nom, cible, diviseur, ctx):
    """Aiguille vers une ligne individuelle ou un indicateur composite."""
    if isinstance(cible, list):
        return recuperer_composite(nom, cible, ctx)
    return recuperer(nom, cible, diviseur, ctx)


def construire_snapshot(groupes=GROUPES):
    """
    Récupère et calcule tout. Renvoie :
    {"groupes": [(titre, [(nom, resultat|None), ...]), ...],
     "horodatage": datetime (fuseau FUSEAU),
     "erreurs": [{"Symbol":..., "Issue":...}, ...]}
    L'ordre des groupes et des lignes est celui de la configuration.
    """
    ctx = Session()
    sortie = []
    for titre, actifs in groupes:
        resultats = [
            (nom, recuperer_entree(nom, cible, diviseur, ctx))
            for nom, cible, diviseur in actifs
        ]
        sortie.append((titre, resultats))
    return {
        "groupes": sortie,
        "horodatage": datetime.now(ZoneInfo(FUSEAU)),
        "erreurs": ctx.journal,
    }


def trier_resultats(resultats):
    """Tri du meilleur au moins bon (les indisponibles à la fin)."""
    return sorted(resultats, key=lambda x: (
        x[1] is None or x[1]["j"] is None,
        -(x[1]["j"] if x[1] and x[1]["j"] is not None else 0),
    ))


def synthese(groupes):
    """
    Renvoie (actions, alertes, dates) comme le script d'origine :
    - actions : résultats avec variation 1J, hors groupes exclus du classement
    - alertes : résultats dont |1J| >= SEUIL_ALERTE (tous groupes)
    - dates   : dates des dernières séances disponibles
    """
    actions, alertes, dates = [], [], []
    for titre, resultats in groupes:
        for _, r in resultats:
            if r:
                dates.append(r["date"])
                if r["j"] is not None:
                    if titre not in GROUPES_HORS_CLASSEMENT:
                        actions.append(r)
                    if abs(r["j"]) >= SEUIL_ALERTE:
                        alertes.append(r)
    return actions, alertes, dates


def evaluer_qualite(groupes):
    """
    Contrôle de qualité par actif (ajout pour l'onglet Data & Methodology).
    Statuts : OK, Partial, Stale, Unavailable. Rien n'est inventé : un actif
    sans donnée est signalé comme tel, jamais comptabilisé comme 0 %.
    """
    _, _, dates = synthese(groupes)
    date_ref = max(dates) if dates else None
    lignes = []
    for titre, resultats in groupes:
        for nom, r in resultats:
            if r is None:
                statut, detail = "Unavailable", "No data returned"
            else:
                manquants = [h for h in ("j", "m", "s") if r[h] is None]
                comp = r.get("composants")
                if comp is not None and r.get("manquants"):
                    statut = "Partial"
                    detail = ("Components without data: "
                              + ", ".join(r["manquants"]))
                elif manquants:
                    statut = "Partial"
                    labels = {"j": "1D", "m": "1M", "s": "6M"}
                    detail = "Missing horizon(s): " + ", ".join(labels[h] for h in manquants)
                elif date_ref and (date_ref - r["date"]).days >= 4:
                    statut = "Stale"
                    detail = f"Last data {r['date']:%Y-%m-%d} vs latest {date_ref:%Y-%m-%d}"
                else:
                    statut, detail = "OK", ""
            lignes.append({
                "Group": titre, "Asset": nom, "Status": statut, "Detail": detail,
                "As of": r["date"] if r else None,
            })
    return lignes
