"""Graphiques Plotly. Aucune donnée n'est simulée ni interpolée."""

import pandas as pd
import plotly.graph_objects as go

VERT = "#16a34a"
ROUGE = "#dc2626"
BLEU = "#2563eb"
GRIS = "#94a3b8"

_MARGES = dict(l=8, r=8, t=36, b=8)


def fenetre(serie, jours):
    """Restreint une série aux `jours` derniers jours calendaires (None = tout)."""
    if jours is None or serie is None or serie.empty:
        return serie
    return serie[serie.index >= serie.index[-1] - pd.Timedelta(days=jours)]


def barres_performance(libelles, valeurs, titre):
    """Barres horizontales triées, vert/rouge. Les valeurs None sont exclues."""
    paires = [(l, v) for l, v in zip(libelles, valeurs) if v is not None and not pd.isna(v)]
    paires.sort(key=lambda p: p[1])
    fig = go.Figure(go.Bar(
        x=[v for _, v in paires],
        y=[l for l, _ in paires],
        orientation="h",
        marker_color=[VERT if v >= 0 else ROUGE for _, v in paires],
        hovertemplate="%{y}: %{x:+.2f}%<extra></extra>",
    ))
    fig.update_layout(
        title=titre, margin=_MARGES, height=max(260, 22 * len(paires) + 80),
        xaxis=dict(ticksuffix="%", zeroline=True), yaxis=dict(automargin=True),
        showlegend=False,
    )
    return fig


def courbe_prix(serie, titre, decimales=2):
    """Courbe de cours d'un actif (cours de clôture, données réelles)."""
    fig = go.Figure(go.Scatter(
        x=serie.index, y=serie.values, mode="lines",
        line=dict(color=BLEU, width=2),
        hovertemplate=f"%{{x|%d %b %Y}}<br>%{{y:,.{decimales}f}}<extra></extra>",
    ))
    fig.update_layout(title=titre, margin=_MARGES, height=380, showlegend=False,
                      hovermode="x", xaxis=dict(rangeslider=dict(visible=False)))
    return fig


def courbes_base_100(series, titre):
    """
    Courbes rebasées à 100 au premier point commun disponible de chaque série
    (comparaison de performance relative, sans conversion de devise).
    """
    fig = go.Figure()
    for nom, s in series.items():
        s = s.dropna()
        if s.empty:
            continue
        fig.add_trace(go.Scatter(
            x=s.index, y=s / s.iloc[0] * 100, mode="lines", name=nom,
            connectgaps=True,
            hovertemplate=f"{nom}: %{{y:.1f}}<extra></extra>",
        ))
    fig.add_hline(y=100, line_dash="dot", line_color=GRIS)
    fig.update_layout(title=titre, margin=_MARGES, height=420, hovermode="x unified",
                      legend=dict(orientation="h", y=-0.15))
    return fig


def barres_poids(symboles, poids, imputees):
    """Poids nominaux des composants ; les capitalisations imputées sont grisées."""
    ordre = sorted(zip(symboles, poids, imputees), key=lambda t: t[1])
    fig = go.Figure(go.Bar(
        x=[p * 100 for _, p, _ in ordre], y=[s for s, _, _ in ordre],
        orientation="h",
        marker_color=[GRIS if imp else BLEU for _, _, imp in ordre],
        hovertemplate="%{y}: %{x:.1f}%<extra></extra>",
    ))
    fig.update_layout(title="Weights (current market cap)", margin=_MARGES,
                      height=max(240, 30 * len(ordre) + 80),
                      xaxis=dict(ticksuffix="%"), showlegend=False)
    return fig
