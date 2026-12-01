"""
Digest Telegram : mise en forme du message et envoi.

Indépendant de Streamlit. À lancer avec :  python telegram_digest.py
(variables d'environnement TELEGRAM_TOKEN et TELEGRAM_CHAT_ID).
Le message produit est identique à celui du script d'origine.
"""

import html
import os

import requests

from calculations import construire_snapshot, synthese, trier_resultats
from config import DECIMALES_PRIX, SEUIL_ALERTE

JOURS = ["lun.", "mar.", "mer.", "jeu.", "ven.", "sam.", "dim."]
MOIS = ["janv.", "févr.", "mars", "avr.", "mai", "juin",
        "juil.", "août", "sept.", "oct.", "nov.", "déc."]


def nombre_fr(valeur, decimales):
    texte = f"{valeur:,.{decimales}f}"
    return texte.replace(",", " ").replace(".", ",")


def prix_fr(valeur, symbole=None):
    if symbole in DECIMALES_PRIX:
        return nombre_fr(valeur, DECIMALES_PRIX[symbole])
    return nombre_fr(valeur, 0 if valeur >= 1000 else 2)


def pct_fr(valeur, decimales=1):
    if valeur is None:
        return "–"
    if round(valeur, decimales) == 0:
        valeur = 0.0  # évite "-0,0%"
    return f"{valeur:+.{decimales}f}%".replace(".", ",")


def ligne(resultat, nom):
    if resultat is None:
        return f"  {nom:<11} indisponible"
    j = resultat["j"]
    fleche = "•" if j is None else ("▲" if round(j, 1) >= 0 else "▼")
    prix = "comp." if resultat["prix"] is None else prix_fr(resultat["prix"], resultat["symbole"])
    texte = (
        f"{fleche} {resultat['nom']:<11} {prix:>7} "
        f"{pct_fr(j):>6} {pct_fr(resultat['m'], 0):>4} "
        f"{pct_fr(resultat['s'], 0):>5}"
    )
    if j is not None and abs(j) >= SEUIL_ALERTE:
        texte += " 🚨"
    return texte


def date_fr(d):
    return f"{JOURS[d.weekday()]} {d.day} {MOIS[d.month - 1]}"


def construire_message(snapshot=None):
    """Construit le message HTML Telegram (récupère les données si besoin)."""
    if snapshot is None:
        snapshot = construire_snapshot()
    groupes = snapshot["groupes"]
    actions, alertes, dates = synthese(groupes)

    blocs = []
    en_tete_colonnes = f"  {'':<11} {'':>7} {'1J':>6} {'1M':>4} {'6M':>5}"
    for titre, resultats in groupes:
        triés = trier_resultats(resultats)
        lignes = [en_tete_colonnes] + [ligne(r, nom) for nom, r in triés]
        corps = html.escape("\n".join(lignes))
        blocs.append(f"<b>{html.escape(titre)}</b>\n<pre>{corps}</pre>")

    # Bandeau du haut
    date_ref = date_fr(max(dates)) if dates else "date inconnue"
    entete = f"<b>📊 Marchés · {date_ref}</b>"
    if actions:
        meilleur = max(actions, key=lambda r: r["j"])
        pire = min(actions, key=lambda r: r["j"])
        entete += (
            f"\n<i>Meilleur : {html.escape(meilleur['nom'])} {pct_fr(meilleur['j'])}"
            f" · Moins bon : {html.escape(pire['nom'])} {pct_fr(pire['j'])}</i>"
        )
    if alertes:
        detail = " · ".join(
            f"{html.escape(r['nom'])} {pct_fr(r['j'])}" for r in alertes
        )
        entete += f"\n🚨 <b>Mouvement fort :</b> {detail}"

    pied = (
        "<i>1J = vs veille · 1M ≈ 21 séances · 6M ≈ 126 séances\n"
        f"🚨 = variation du jour ≥ {SEUIL_ALERTE:.0f}%\n"
        "comp. = indicateur composite pondéré par capitalisation\n"
        "BAE en £, valeurs US/Or/Brent/MSCI EM en $, le reste en €\n"
        "* US : séance encore en cours à cette heure</i>"
    )

    return entete + "\n\n" + "\n".join(blocs) + "\n" + pied


def envoyer_telegram(message):
    token = os.environ.get("TELEGRAM_TOKEN")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        print("\n(Telegram non configuré : affichage terminal uniquement)")
        return
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    reponse = requests.post(
        url,
        data={"chat_id": chat_id, "text": message, "parse_mode": "HTML"},
        timeout=30,
    )
    if reponse.ok:
        print("\n✅ Message envoyé sur Telegram")
    else:
        print(f"\n❌ Échec Telegram : {reponse.text}")
        raise SystemExit(1)  # fait apparaître l'échec en rouge dans GitHub Actions


def main():
    message = construire_message()
    print(message)
    envoyer_telegram(message)


if __name__ == "__main__":
    main()
