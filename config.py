"""
Configuration partagée par l'application Streamlit et le digest Telegram.

C'est ici que tu modifies ta liste d'actifs.
Format d'une ligne individuelle : (nom affiché, symbole Yahoo, diviseur)
  Le diviseur sert à convertir : 100 pour BAE (pence -> livres), sinon 1.
Format d'une ligne composite    : (nom affiché, [symboles Yahoo], 1)
  Une seule ligne est affichée ; les composants ne sont jamais listés
  dans le digest Telegram (ils sont visibles dans l'application web).
Garde les noms à 11 caractères maximum pour l'alignement du digest Telegram.

Ce module ne dépend d'aucune bibliothèque externe.
"""

DEFENSE_US = ["LMT", "NOC", "RTX", "GD", "BA"]
SEMI_CONDUCTEURS = ["ASML.AS", "TSM", "AVGO", "AMD", "005930.KS"]
SANTE_PHARMA = ["LLY", "JNJ", "NOVO-B.CO", "SAN.PA", "AZN"]
FINANCE = ["JPM", "GS", "BRK-B", "BNP.PA", "ALV.DE", "HSBA.L", "SAN.MC"]

GROUPES = [
    ("Indices", [
        ("CAC 40", "^FCHI", 1),
        ("DAX", "^GDAXI", 1),
        ("S&P 500*", "^GSPC", 1),
        ("Nasdaq 100*", "^NDX", 1),
        ("MSCI EM", "EEM", 1),
    ]),
    ("Aérospatial & défense", [
        ("Airbus", "AIR.PA", 1),
        ("Safran", "SAF.PA", 1),
        ("Thales", "HO.PA", 1),
        ("Rheinmetall", "RHM.DE", 1),
        ("Leonardo", "LDO.MI", 1),
        ("BAE Systems", "BA.L", 100),
        ("Eutelsat", "ETL.PA", 1),
        ("OHB", "OHB.DE", 1),
        ("Avio", "AVIO.MI", 1),
        ("SES", "SESG.PA", 1),
        ("Défense US", DEFENSE_US, 1),
    ]),
    ("Big Tech", [
        ("Apple", "AAPL", 1),
        ("Microsoft", "MSFT", 1),
        ("Nvidia", "NVDA", 1),
        ("Amazon", "AMZN", 1),
        ("Alphabet", "GOOGL", 1),
        ("Anthropic", "ANT", 1),
        ("Meta", "META", 1),
    ]),
    ("Spatial US", [
        ("Rocket Lab", "RKLB", 1),
        ("SpaceX", "SPCX", 1),
        ("Planet Labs", "PL", 1),
        ("AST Mobile", "ASTS", 1),
        ("Intuitive", "LUNR", 1),
        ("Iridium", "IRDM", 1),
    ]),
    ("Matières premières & devises", [
        ("Or", "GC=F", 1),
        ("Brent", "BZ=F", 1),
        ("EUR/USD", "EURUSD=X", 1),
    ]),
    ("Secteurs", [
        ("Semi-cond.", SEMI_CONDUCTEURS, 1),
        ("Santé", SANTE_PHARMA, 1),
        ("Finance", FINANCE, 1),
    ]),
]

# Groupes exclus du "Meilleur / Moins bon" du bandeau
GROUPES_HORS_CLASSEMENT = {"Indices", "Matières premières & devises"}

# Symboles dont le prix doit s'afficher avec un nombre de décimales spécifique
DECIMALES_PRIX = {"EURUSD=X": 4}

SEUIL_ALERTE = 5.0   # en %, mouvement sur 1 jour qui déclenche le 🚨

# Paramètres de récupération (identiques au script d'origine)
PERIODE_HISTORIQUE = "8mo"
ESSAIS = 3
PAUSE_ENTRE_ESSAIS = 2          # secondes
HORIZONS_SEANCES = {"j": 1, "m": 21, "s": 126}

# Paramètres de l'application web
FUSEAU = "Europe/Paris"
TTL_CACHE_SECONDES = 15 * 60    # les données sont gardées 15 min en cache

# Libellés anglais pour l'application web (le digest Telegram reste en français)
TITRES_EN = {
    "Indices": "Indices",
    "Aérospatial & défense": "Aerospace & Defense",
    "Big Tech": "Big Tech",
    "Spatial US": "US Space",
    "Matières premières & devises": "Commodities & FX",
    "Secteurs": "Sectors",
}
NOMS_EN = {
    "Défense US": "US Defense",
    "Semi-cond.": "Semiconductors",
    "Santé": "Healthcare",
    "Or": "Gold",
}
