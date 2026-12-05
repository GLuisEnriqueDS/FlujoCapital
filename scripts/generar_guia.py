r"""Genera la guía PDF de FlujoCapital. Uso: .\run.ps1 guia [--corte AAAA-MM-DD] [--salida RUTA]

La guía es un CASO DE ESTUDIO con fecha de corte fija: todos los datos se recortan a esa fecha,
así que regenerarla siempre reproduce el mismo análisis. Las partes I y III son generales, pero
el resumen y la Parte II (lectura guiada) tienen texto interpretativo escrito para el corte por
defecto (4-dic-2026). Con otro --corte los números se recalculan y ese texto puede dejar de ser
cierto: para una lectura nueva usa la hoja de trabajo de la sección 13.

Requiere Windows (fuentes Arial de C:\Windows\Fonts) y el grupo de dependencias 'guia'.
"""

import argparse
from pathlib import Path

from core.config import RAIZ

_args = argparse.ArgumentParser(description=__doc__.splitlines()[0])
_args.add_argument("--corte", default="2026-12-04", help="fecha de corte del caso de estudio")
_args.add_argument("--salida", default=str(RAIZ / "FlujoCapital_Guia.pdf"))
ARGS = _args.parse_args()
SALIDA = Path(ARGS.salida)

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from reportlab.lib import colors  # noqa: E402
from reportlab.lib.enums import TA_CENTER  # noqa: E402
from reportlab.lib.pagesizes import letter  # noqa: E402
from reportlab.lib.styles import ParagraphStyle  # noqa: E402
from reportlab.lib.units import cm  # noqa: E402
from reportlab.pdfbase import pdfmetrics  # noqa: E402
from reportlab.pdfbase.ttfonts import TTFont  # noqa: E402
from reportlab.platypus import (  # noqa: E402
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from analisis import flujos, fuerza_relativa, indice_rotacion, radar  # noqa: E402
from core import cache, config  # noqa: E402

CORTE = pd.Timestamp(ARGS.corte)

# ---------- Fuentes y estilos ----------
F = Path("C:/Windows/Fonts")
pdfmetrics.registerFont(TTFont("Arial", str(F / "arial.ttf")))
pdfmetrics.registerFont(TTFont("Arial-B", str(F / "arialbd.ttf")))
pdfmetrics.registerFont(TTFont("Arial-I", str(F / "ariali.ttf")))
pdfmetrics.registerFont(TTFont("Arial-BI", str(F / "arialbi.ttf")))
pdfmetrics.registerFontFamily(
    "Arial", normal="Arial", bold="Arial-B", italic="Arial-I", boldItalic="Arial-BI"
)

AZUL = colors.HexColor("#1f4e79")
AZUL_CLARO = colors.HexColor("#e8f0f8")
GRIS = colors.HexColor("#555555")
AMBAR = colors.HexColor("#fff4e0")

base = ParagraphStyle("base", fontName="Arial", fontSize=10, leading=14.5, spaceAfter=6)
S = {
    "titulo": ParagraphStyle(
        "t",
        parent=base,
        fontName="Arial-B",
        fontSize=28,
        leading=34,
        textColor=AZUL,
        alignment=TA_CENTER,
        spaceAfter=10,
    ),
    "subt": ParagraphStyle(
        "st", parent=base, fontSize=13, leading=18, textColor=GRIS, alignment=TA_CENTER
    ),
    "h1": ParagraphStyle(
        "h1",
        parent=base,
        fontName="Arial-B",
        fontSize=17,
        leading=22,
        textColor=AZUL,
        spaceBefore=6,
        spaceAfter=10,
    ),
    "h2": ParagraphStyle(
        "h2",
        parent=base,
        fontName="Arial-B",
        fontSize=12.5,
        leading=17,
        textColor=AZUL,
        spaceBefore=10,
        spaceAfter=5,
        keepWithNext=1,
    ),
    "p": base,
    "bul": ParagraphStyle("bul", parent=base, leftIndent=14, bulletIndent=4, spaceAfter=3),
    "cel": ParagraphStyle("cel", parent=base, fontSize=8.8, leading=11.5, spaceAfter=0),
    "celb": ParagraphStyle(
        "celb",
        parent=base,
        fontName="Arial-B",
        fontSize=8.8,
        leading=11.5,
        spaceAfter=0,
        textColor=colors.white,
    ),
    "formula": ParagraphStyle(
        "f",
        parent=base,
        fontName="Courier",
        fontSize=9.5,
        leading=13,
        leftIndent=14,
        textColor=colors.HexColor("#222222"),
    ),
    "nota": ParagraphStyle("n", parent=base, fontSize=8.5, leading=11.5, textColor=GRIS),
}

story = []


def h1(t):
    story.append(Paragraph(t, S["h1"]))


def h2(t):
    story.append(Paragraph(t, S["h2"]))


def p(t):
    story.append(Paragraph(t, S["p"]))


def bullets(items):
    for it in items:
        story.append(Paragraph(it, S["bul"], bulletText="•"))
    story.append(Spacer(1, 4))


def formula(t):
    story.append(Paragraph(t, S["formula"]))


def tabla(filas, anchos, cabecera=True, zebra=True):
    datos = []
    for i, fila in enumerate(filas):
        est = S["celb"] if (cabecera and i == 0) else S["cel"]
        datos.append([Paragraph(str(c), est) for c in fila])
    t = Table(datos, colWidths=[a * cm for a in anchos], repeatRows=1 if cabecera else 0)
    estilo = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#c8d2dc")),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]
    if cabecera:
        estilo.append(("BACKGROUND", (0, 0), (-1, 0), AZUL))
    if zebra:
        for r in range(1 if cabecera else 0, len(filas)):
            if r % 2 == 0:
                estilo.append(("BACKGROUND", (0, r), (-1, r), AZUL_CLARO))
    t.setStyle(TableStyle(estilo))
    story.append(t)
    story.append(Spacer(1, 8))


def caja(texto, fondo=AMBAR):
    t = Table([[Paragraph(texto, S["p"])]], colWidths=[17 * cm])
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), fondo),
                (
                    "BOX",
                    (0, 0),
                    (-1, -1),
                    0.6,
                    colors.HexColor("#e0b060") if fondo == AMBAR else AZUL,
                ),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(t)


# =====================================================================================
# DATOS
# =====================================================================================
import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from reportlab.platypus import Image  # noqa: E402

from core.metricas import correlacion_movil  # noqa: E402
from fuentes.bolsa import aum as aum_mod  # noqa: E402

MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]


def fd(ts):
    ts = pd.Timestamp(ts)
    return f"{ts.day}-{MESES[ts.month - 1]}-{ts.year}"


def m(v, dec=0):
    """Millones con signo → texto en $M o $B."""
    if abs(v) >= 1000:
        return f"{v / 1000:+,.1f} mil M".replace("+", "+$").replace("-", "−$")
    return f"{v:+,.{dec}f} M".replace("+", "+$").replace("-", "−$")


precios = cache.leer("precios")
precios = precios[precios.index <= CORTE]
canastas = config.canastas()
nombres = {k: c.nombre for k, c in canastas.items()}
col = {k: c.color for k, c in canastas.items()}
dias = fuerza_relativa.dias_bolsa(precios, config.referencia_calendario())
cierres = fuerza_relativa.cierres(precios, dias)
indices = fuerza_relativa.indices(cierres, canastas)
presion = flujos.presion(precios, canastas, dias, 20)
btcf, ethf = cache.leer("etf_flows_btc").loc[:CORTE], cache.leer("etf_flows_eth").loc[:CORTE]
etf = flujos.etf_cripto(btcf, ethf)
stab = flujos.stablecoins_cambio(cache.leer("stablecoins")["stablecoins_usd"].loc[:CORTE])
ret = fuerza_relativa.retornos_ventanas(indices)
fecha_datos = CORTE
hoy_bolsa = indices.index[-1]

btc = precios.loc[precios["ticker"] == "BTC-USD", "close"]
eth = precios.loc[precios["ticker"] == "ETH-USD", "close"]
btc_max, btc_max_f = btc.max(), btc.idxmax()
btc_dd = (btc.iloc[-1] / btc_max - 1) * 100
eth_dd = (eth.iloc[-1] / eth.max() - 1) * 100
btc_r7 = (btc.iloc[-1] / btc.iloc[-8] - 1) * 100
btc_r30 = (btc.iloc[-1] / btc.iloc[-31] - 1) * 100

semanal = etf["total"].resample("W-FRI").sum()
racha_sem = 0
for v in semanal[::-1]:
    if v < 0:
        racha_sem += 1
    else:
        break
mensual = etf["total"].resample("ME").sum()
nov = mensual.loc["2026-11"].iloc[0]
rank_nov = int((mensual < nov).sum()) + 1  # 1 = peor mes
ult15 = etf["total"].tail(15)
dias_neg15 = int((ult15 < 0).sum())
flujo20 = etf["total"].tail(20).sum()
btc20 = btcf.tail(20).drop(columns="Total").sum()
ibit20 = btc20["IBIT"]
acum_total = etf[["btc", "eth"]].sum().sum()

st_ = stab["oferta_b"]
st_max, st_max_f = st_.max(), st_.idxmax()
st30 = (st_.iloc[-1] - st_.iloc[-31]) * 1e3
st60 = (st_.iloc[-1] - st_.iloc[-61]) * 1e3

pres_hoy, pres_21 = presion.iloc[-1], presion.iloc[-22]
dd1a = (indices.iloc[-1] / indices.tail(252).max() - 1) * 100

rots = {}
for dest in ["ia", "acciones", "oro", "bonos", "cash", "puente"]:
    rots[dest] = indice_rotacion.calcular(indices, presion, "cripto", dest, 20, etf["total"])
rot_ia = rots["ia"]
rot_ia_v = rot_ia["indice"].dropna()
rel_ia_v = rot_ia["relativo"].dropna()
CHEQUEOS = indice_rotacion.CONFIRMACIONES
comp_ia = rot_ia.iloc[-1]
rets = indices.pct_change()
corr_ca = correlacion_movil(rets["cripto"], rets["acciones"], 60)
corr_ci = correlacion_movil(rets["cripto"], rets["ia"], 60)
ratio_ia_cr = indices["ia"] / indices["cripto"]
ratio_ia_1m = (ratio_ia_cr.iloc[-1] / ratio_ia_cr.iloc[-22] - 1) * 100
ret1m_tk = (cierres.iloc[-1] / cierres.iloc[-22] - 1) * 100

fotos = cache.leer("aum_fotos")
fotos = fotos[aum_mod.dia_habil(fotos["fecha"]) <= CORTE]
f_aum = aum_mod.flujos_implicitos(fotos)
aum_estado, aum_tabla = flujos.validar_aum(f_aum, btcf, ethf)
_orden = {"IBIT": 0, "FBTC": 1, "ETHA": 2}
aum_tabla = aum_tabla.sort_values("ticker", key=lambda t: t.map(_orden).fillna(9))
comparar = [(r.ticker, r.implicito_m, r.farside_m) for r in aum_tabla.itertuples()]
f1 = pd.Timestamp(f_aum["fecha"].max())
f0 = pd.Timestamp(f_aum.loc[f_aum["fecha"] == f1, "fecha_previa"].min())
aum_canasta = flujos.aum_por_canasta(f_aum, canastas)

rad = radar.evaluar(
    precios, indices, canastas, dias, "cripto", 20, {"BTC-USD": etf["btc"], "ETH-USD": etf["eth"]}
)
rad_n = rad["veredicto"].value_counts()
rad_destinos = list(rad.index[rad["veredicto"] == radar.DESTINO_PROBABLE])


def rv(tk, c):
    return rad.loc[tk, c]


def marcas(tk):
    return " · ".join(
        "Sí" if rv(tk, c) == 1 else "No" if rv(tk, c) == 0 else "—" for c in radar.CHEQUEOS
    )


# =====================================================================================
# GRÁFICOS
# =====================================================================================
GRAF = SALIDA.parent / "graf"
GRAF.mkdir(parents=True, exist_ok=True)
AZ, RO, TXT, GR = "#257de0", "#ec4647", "#333333", "#8a8a8a"
plt.rcParams.update(
    {
        "font.family": "Arial",
        "font.size": 8.5,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": "#b0b0b0",
        "axes.grid": True,
        "grid.color": "#ececec",
        "grid.linewidth": 0.6,
        "axes.axisbelow": True,
        "xtick.color": "#555",
        "ytick.color": "#555",
        "axes.labelcolor": "#555",
        "axes.titlesize": 9.5,
        "axes.titleweight": "bold",
        "axes.titlecolor": TXT,
        "axes.titlelocation": "left",
        "legend.frameon": False,
        "legend.fontsize": 8,
    }
)
ANCHO_IN = 6.7


def fmt_fechas(ax):
    ax.xaxis.set_major_locator(mdates.MonthLocator())
    ax.xaxis.set_major_formatter(
        matplotlib.ticker.FuncFormatter(lambda x, _: MESES[mdates.num2date(x).month - 1])
    )
    ax.grid(axis="x", visible=False)


def figura(nombre, fig, alto_in):
    ruta = GRAF / f"{nombre}.png"
    fig.savefig(ruta, dpi=200)
    plt.close(fig)
    story.append(Image(str(ruta), width=17 * cm, height=17 * cm * alto_in / ANCHO_IN))
    story.append(Spacer(1, 4))


def nota(t):
    story.append(Paragraph(t, S["nota"]))
    story.append(Spacer(1, 6))


def g_cripto():
    desde = hoy_bolsa - pd.DateOffset(months=6)
    fig, (a1, a2) = plt.subplots(
        2, 1, figsize=(ANCHO_IN, 4.2), sharex=True, layout="constrained", height_ratios=[1, 1]
    )
    b = btc.loc[btc.index >= desde]
    a1.plot(b.index, b.values / 1e3, color=col["cripto"], lw=1.8)
    a1.set_title("Precio de BTC (miles de USD)")
    a1.annotate(
        f"${b.iloc[-1] / 1e3:,.1f}k",
        (b.index[-1], b.iloc[-1] / 1e3),
        xytext=(4, 0),
        textcoords="offset points",
        va="center",
        color=TXT,
        fontsize=8,
    )
    w = semanal.loc[semanal.index >= desde]
    a2.bar(w.index, w.values / 1e3, width=5, color=[AZ if v >= 0 else RO for v in w.values])
    a2.axhline(0, color=GR, lw=0.8)
    a2.set_title("Flujo neto semanal de ETFs spot BTC + ETH (miles de millones USD)")
    fmt_fechas(a2)
    return fig, 4.2


def g_stables():
    desde = st_.index[-1] - pd.DateOffset(years=2)
    s = st_.loc[st_.index >= desde]
    fig, ax = plt.subplots(figsize=(ANCHO_IN, 2.3), layout="constrained")
    ax.plot(s.index, s.values, color="#00b894", lw=1.8)
    ax.scatter([st_max_f], [st_max], s=22, color="#00b894", zorder=3)
    ax.annotate(
        f"Máximo {fd(st_max_f)}: ${st_max:,.0f}B",
        (st_max_f, st_max),
        xytext=(-10, 6),
        textcoords="offset points",
        ha="right",
        fontsize=8,
        color=TXT,
    )
    ax.annotate(
        f"Hoy: ${s.iloc[-1]:,.0f}B",
        (s.index[-1], s.iloc[-1]),
        xytext=(-4, -14),
        textcoords="offset points",
        ha="right",
        fontsize=8,
        color=TXT,
    )
    ax.set_title("Oferta total de stablecoins (miles de millones USD)")
    ax.set_ylim(s.min() * 0.97, st_max * 1.06)
    fmt_fechas(ax)
    ax.xaxis.set_major_locator(mdates.MonthLocator(interval=3))
    return fig, 2.3


def g_indices():
    sel = ["cripto", "ia", "acciones", "oro", "bonos", "cash"]
    base = fuerza_relativa.rebase(indices[sel], indices.index[-64])
    fig, ax = plt.subplots(figsize=(ANCHO_IN, 3.1), layout="constrained")
    finales = base.iloc[-1].sort_values()
    for k in sel:
        ax.plot(base.index, base[k], color=col[k], lw=1.7, label=nombres[k])
    # etiquetas directas separadas para que no choquen
    ys, minimo = [], 6
    for k, y in finales.items():
        y2 = max(y, ys[-1] + minimo) if ys else y
        ys.append(y2)
        ax.annotate(
            f"{nombres[k]} {y - 100:+.0f}%",
            (base.index[-1], y2),
            xytext=(6, 0),
            textcoords="offset points",
            va="center",
            fontsize=7.5,
            color=TXT,
            annotation_clip=False,
        )
    ax.axhline(100, color=GR, lw=0.8)
    ax.set_title("Evolución de las canastas en los últimos 3 meses (base 100)")
    ax.set_xlim(base.index[0], base.index[-1] + pd.Timedelta(days=24))
    ax.legend(ncol=6, loc="upper left", bbox_to_anchor=(0, -0.09), fontsize=7.5)
    fmt_fechas(ax)
    return fig, 3.1


def g_presion():
    orden = pres_hoy.drop("puente").sort_values()
    fig, ax = plt.subplots(figsize=(ANCHO_IN, 2.5), layout="constrained")
    y = range(len(orden))
    ax.barh(
        y,
        orden.values,
        height=0.55,
        color=[AZ if v >= 0 else RO for v in orden.values],
        label="Hoy",
    )
    ax.scatter(
        pres_21[orden.index].values,
        y,
        s=26,
        facecolor="white",
        edgecolor=TXT,
        lw=1,
        zorder=3,
        label="Hace 1 mes",
    )
    ax.set_yticks(list(y), [nombres[k] for k in orden.index])
    ax.axvline(0, color=GR, lw=0.8)
    for xv in (-0.1, 0.1):
        ax.axvline(xv, color=GR, lw=0.6, ls=":")
    ax.grid(axis="y", visible=False)
    ax.set_title("Presión compradora a 20 días (−1 vende · +1 compra; ±0.1 ya es notable)")
    ax.legend(loc="lower right")
    return fig, 2.5


def g_trampa():
    desde = hoy_bolsa - pd.DateOffset(months=6)
    r = rot_ia_v.loc[rot_ia_v.index >= desde]
    rel = rel_ia_v.loc[rel_ia_v.index >= desde]
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(ANCHO_IN, 4.5), sharex=True, layout="constrained")
    a1.axhspan(20, 50, color=AZ, alpha=0.06, lw=0)
    a1.axhspan(50, 100, color=AZ, alpha=0.12, lw=0)
    a1.axhspan(-50, -20, color=RO, alpha=0.06, lw=0)
    a1.axhspan(-100, -50, color=RO, alpha=0.12, lw=0)
    a1.plot(rel.index, rel.values, color=GR, lw=1.3, ls=":", label="Relativo (sin confirmar)")
    a1.plot(r.index, r.values, color="#1f4e79", lw=1.8, label="Índice confirmado (v2)")
    a1.axhline(0, color=GR, lw=0.8)
    a1.set_ylim(-100, 100)
    a1.set_title("Índice de rotación Cripto → IA / Semis (20 días): relativo vs confirmado")
    for serie, dy in ((rel, 7), (r, -7)):
        a1.annotate(
            f"{serie.iloc[-1]:+.0f}",
            (serie.index[-1], serie.iloc[-1]),
            xytext=(4, dy),
            textcoords="offset points",
            va="center",
            fontsize=8,
            color=TXT,
        )
    a1.legend(loc="lower left", fontsize=7.5)
    base = fuerza_relativa.rebase(indices[["cripto", "ia"]], r.index[0])
    sube = base.iloc[-1].idxmax()
    for k in ("ia", "cripto"):
        a2.plot(base.index, base[k], color=col[k], lw=1.7, label=nombres[k])
        a2.annotate(
            f"{nombres[k]} {base[k].iloc[-1] - 100:+.0f}%",
            (base.index[-1], base[k].iloc[-1]),
            xytext=(4, 7 if k == sube else -7),
            textcoords="offset points",
            va="center",
            fontsize=8,
            color=TXT,
        )
    a2.axhline(100, color=GR, lw=0.8)
    a2.set_title("Las dos canastas en valor absoluto (base 100 hace 6 meses)")
    a2.legend(loc="lower left")
    a2.set_xlim(base.index[0], base.index[-1] + pd.Timedelta(days=28))
    fmt_fechas(a2)
    return fig, 4.5


def g_rot_todos():
    ult = pd.DataFrame({d: rots[d].iloc[-1] for d in rots}).T
    ult = ult.sort_values("relativo")
    fig, ax = plt.subplots(figsize=(ANCHO_IN, 2.9), layout="constrained")
    y = np.arange(len(ult))
    ax.barh(
        y + 0.19, ult["relativo"], height=0.36, color="#c9c9c9", label="Relativo (sin confirmar)"
    )
    ax.barh(
        y - 0.19,
        ult["indice"],
        height=0.36,
        color=[AZ if v >= 0 else RO for v in ult["indice"]],
        label="Índice confirmado (v2)",
    )
    et = {**nombres, "puente": "Mineras (puente)"}
    ax.set_yticks(y, [f"Cripto → {et[k]}" for k in ult.index])
    for yi, (_, fila) in zip(y, ult.iterrows(), strict=True):
        ax.annotate(
            f"{fila['relativo']:+.0f}",
            (fila["relativo"], yi + 0.19),
            xytext=(4, 0),
            textcoords="offset points",
            va="center",
            fontsize=7.5,
            color=GR,
        )
        ax.annotate(
            f"{fila['indice']:+.0f}  ({fila['confirmacion'] * 3:.0f}/3 chequeos)",
            (max(fila["indice"], 0), yi - 0.19),
            xytext=(4, 0),
            textcoords="offset points",
            va="center",
            fontsize=7.5,
            color=TXT,
        )
    ax.set_xlim(-20, 118)
    ax.axvline(0, color=GR, lw=0.8)
    for xv in (20, 50):
        ax.axvline(xv, color=GR, lw=0.6, ls=":")
    ax.grid(axis="y", visible=False)
    ax.set_title("Desde Cripto hacia cada destino, hoy: relativo vs confirmado")
    ax.legend(loc="lower right", fontsize=7.5)
    return fig, 2.9


def g_corr():
    desde = hoy_bolsa - pd.DateOffset(years=1)
    fig, ax = plt.subplots(figsize=(ANCHO_IN, 2.4), layout="constrained")
    for s, k, et in ((corr_ca, "acciones", "Cripto vs Acciones"), (corr_ci, "ia", "Cripto vs IA")):
        s = s.loc[s.index >= desde]
        ax.plot(s.index, s.values, color=col[k], lw=1.7, label=et)
        arriba = s.iloc[-1] >= min(corr_ca.iloc[-1], corr_ci.iloc[-1]) + 1e-9
        ax.annotate(
            f"{et.split()[-1]} {s.iloc[-1]:+.2f}",
            (s.index[-1], s.iloc[-1]),
            xytext=(4, 6 if arriba else -6),
            textcoords="offset points",
            va="center",
            fontsize=8,
            color=TXT,
        )
    ax.axhline(0, color=GR, lw=0.8)
    ax.set_ylim(-0.4, 1)
    ax.set_xlim(desde, hoy_bolsa + pd.Timedelta(days=40))
    ax.set_title("Correlación móvil de 60 días")
    ax.legend(loc="upper left", ncol=2)
    fmt_fechas(ax)
    return fig, 2.4


def g_aum():
    fig, ax = plt.subplots(figsize=(ANCHO_IN, 2.2), layout="constrained")
    x = np.arange(len(comparar))
    ax.bar(
        x - 0.18,
        [c[1] / 1e3 for c in comparar],
        0.34,
        color="#b0b0b0",
        label="Flujo implícito por AUM de Yahoo",
    )
    ax.bar(
        x + 0.18,
        [c[2] / 1e3 for c in comparar],
        0.34,
        color=RO,
        label="Flujo real reportado por Farside",
    )
    for xi, c in zip(x, comparar, strict=True):
        ax.annotate(
            f"{c[1] / 1e3:+.1f}",
            (xi - 0.18, c[1] / 1e3),
            xytext=(0, -10),
            textcoords="offset points",
            ha="center",
            fontsize=7.5,
            color=TXT,
        )
        ax.annotate(
            f"{c[2] / 1e3:+.1f}",
            (xi + 0.18, c[2] / 1e3),
            xytext=(0, -10),
            textcoords="offset points",
            ha="center",
            fontsize=7.5,
            color=TXT,
        )
    ax.set_xticks(x, [c[0] for c in comparar])
    ax.axhline(0, color=GR, lw=0.8)
    ax.set_ylim(min(c[1] for c in comparar) / 1e3 * 1.25, 0.6)
    ax.grid(axis="x", visible=False)
    ax.set_title(f"Mismo periodo ({fd(f0)} a {fd(f1)}), mismo fondo, en miles de millones USD")
    ax.legend(loc="lower right")
    return fig, 2.2


def g_radar():
    fig, ax = plt.subplots(figsize=(ANCHO_IN, 3.6), layout="constrained")
    ax.fill_between([0, 40], radar.UMBRAL_PRESION, 1, color=AZ, alpha=0.06, lw=0)
    for ver, (c, mk, et) in {
        radar.NO_ABSORBE: (RO, "x", "No absorbe (cae)"),
        radar.DEBIL: (GR, "D", "Débil"),
        radar.DESTINO_PROBABLE: (AZ, "o", "Destino probable"),
    }.items():
        t = rad[rad["veredicto"] == ver]
        ax.scatter(
            t["ret_pct"],
            t["presion"],
            c=c,
            marker=mk,
            s=34,
            lw=1.4 if mk == "x" else 0.6,
            edgecolors=None if mk == "x" else "white",
            label=et,
            zorder=3,
        )
    desplaz = {
        "SHV": (6, -2),
        "SGOV": (6, -6),
        "BIL": (5, -9),
        "HUT": (5, 5),
        "CIFR": (-30, -11),
        "WULF": (4, 5),
        "AVGO": (4, -10),
        "NVDA": (5, 4),
        "GLD": (-30, -3),
        "IREN": (5, -9),
        "SOXX": (4, 4),
    }
    for tk, off in desplaz.items():
        if tk in rad.index:
            ax.annotate(
                tk,
                (rv(tk, "ret_pct"), rv(tk, "presion")),
                xytext=off,
                textcoords="offset points",
                fontsize=7.5,
                color=TXT,
            )
    ax.axvline(0, color=GR, lw=0.8)
    ax.axhline(0, color=GR, lw=0.6)
    ax.axhline(radar.UMBRAL_PRESION, color=GR, lw=0.7, ls=":")
    ax.text(
        39,
        0.5,
        "zona de destino: sube y cierra comprando",
        ha="right",
        fontsize=7.5,
        color=AZ,
    )
    ax.set_xlim(-30, 40)
    ax.set_ylim(-0.35, 0.55)
    ax.set_xlabel("Rendimiento en 20 días hábiles (%)")
    ax.set_ylabel("Presión compradora")
    ax.set_title("Radar de destinos con origen Cripto: cada punto es un activo")
    ax.legend(loc="lower right", fontsize=7.5)
    return fig, 3.6


# =====================================================================================
# PORTADA, CONTENIDO Y RESUMEN
# =====================================================================================
story.append(Spacer(1, 4.5 * cm))
story.append(Paragraph("Flujo de Capital", S["titulo"]))
story.append(Paragraph("Guía del dashboard y lectura guiada de los datos actuales", S["subt"]))
story.append(Spacer(1, 1.2 * cm))
story.append(
    Paragraph(
        "¿Hacia dónde rota el capital y el interés del mercado?<br/>"
        "Cripto · IA / Semis · Acciones · Oro · Bonos · Cash",
        S["subt"],
    )
)
story.append(Spacer(1, 3.5 * cm))
story.append(
    Paragraph(
        f"Datos al cierre de bolsa del {fd(hoy_bolsa)} "
        f"(cripto y stablecoins al {fd(st_.index[-1])})<br/>"
        f"Documento generado el {fd(pd.Timestamp.today())}",
        S["subt"],
    )
)
story.append(PageBreak())

h1("Contenido")
for t in [
    "<b>Resumen: la lectura de hoy en una página</b>",
    "<b>Parte I. Cómo funciona el dashboard</b>",
    "&nbsp;&nbsp;&nbsp;1. Qué es y qué pregunta responde",
    "&nbsp;&nbsp;&nbsp;2. La idea central: la capitalización no es dinero",
    "&nbsp;&nbsp;&nbsp;3. Glosario de conceptos y definiciones",
    "&nbsp;&nbsp;&nbsp;4. Fuentes de datos",
    "&nbsp;&nbsp;&nbsp;5. Las canastas temáticas",
    "&nbsp;&nbsp;&nbsp;6. Cómo funciona por dentro",
    "&nbsp;&nbsp;&nbsp;7. Las páginas del dashboard y cómo leerlas",
    "&nbsp;&nbsp;&nbsp;8. Metodología y fórmulas",
    "<b>Parte II. Demostración: lectura guiada con los datos actuales</b>",
    "&nbsp;&nbsp;&nbsp;9. Paso a paso: Cripto, Panorama, Rotación, validación y diagnóstico",
    "&nbsp;&nbsp;&nbsp;10. Del mercado al activo: el radar de destinos",
    "<b>Parte III. Análisis del proyecto</b>",
    "&nbsp;&nbsp;&nbsp;11. Fortalezas, limitaciones y riesgos",
    "&nbsp;&nbsp;&nbsp;12. Recomendaciones y hoja de ruta",
    "&nbsp;&nbsp;&nbsp;13. Guía rápida de uso diario, errores comunes y hoja de trabajo",
]:
    p(t)
story.append(PageBreak())

h1("Resumen: la lectura de hoy en una página")
caja(
    f"<b>Diagnóstico:</b> <b>risk-off amplio con cripto como epicentro</b>. Sale dinero real "
    f"de cripto por las dos vías que se pueden medir (ETFs y stablecoins), y casi todo lo demás "
    f"también cae. <b>No hay evidencia de que ese dinero esté rotando hacia IA</b>: el índice "
    f"relativo Cripto → IA marca {rel_ia_v.iloc[-1]:+.0f} solo porque cripto cae más que "
    f"IA, y el índice confirmado del dashboard queda en {rot_ia_v.iloc[-1]:+.0f}. "
    f"El único lugar que se mantiene en pie es el cash.",
    fondo=AZUL_CLARO,
)
tabla(
    [
        ["Pregunta", "Respuesta con los datos", "Evidencia"],
        [
            "¿Sale dinero real de cripto?",
            f"Sí. ETFs spot: {m(flujo20)} en 20 días hábiles y {racha_sem} semanas seguidas de "
            f"salidas. Stablecoins: {m(st30)} en 30 días.",
            "Nivel 1 (flujo real), dos fuentes",
        ],
        [
            "¿Se queda esperando en stablecoins?",
            f"No. La oferta cae a ${st_.iloc[-1]:,.0f}B, "
            f"{(st_.iloc[-1] / st_max - 1) * 100:.0f}% bajo su máximo de {fd(st_max_f)}.",
            "Nivel 1",
        ],
        [
            "¿Quién gana en el último mes?",
            f"Nadie sube. Cash {ret.loc['cash', '1 mes']:+.1f}%, bonos "
            f"{ret.loc['bonos', '1 mes']:+.1f}%, acciones {ret.loc['acciones', '1 mes']:+.1f}%, "
            f"oro {ret.loc['oro', '1 mes']:+.1f}%, IA {ret.loc['ia', '1 mes']:+.1f}%, "
            f"cripto {ret.loc['cripto', '1 mes']:+.1f}%.",
            "Nivel 3 (precio)",
        ],
        [
            "¿Hacia dónde va la presión?",
            f"Compradora solo en cash ({pres_hoy['cash']:+.2f}). Vendedora en oro "
            f"({pres_hoy['oro']:+.2f}) y cripto ({pres_hoy['cripto']:+.2f}).",
            "Nivel 2 (proxy)",
        ],
        [
            "¿Rotación cripto → IA?",
            f"No. Índice confirmado {rot_ia_v.iloc[-1]:+.0f} (relativo {rel_ia_v.iloc[-1]:+.0f}): IA "
            f"cae {ret.loc['ia', '1 mes']:.0f}% en el mes, sin presión compradora, y su correlación "
            f"con cripto subió a {corr_ci.iloc[-1]:.2f}.",
            "Niveles 2 y 3",
        ],
        [
            "¿Hacia dónde sí hay rotación?",
            f"Solo hacia cash: Cripto → Cash {rots['cash']['indice'].iloc[-1]:+.0f}, con los 3 "
            f"chequeos cumplidos (ver reservas sobre el cash en el paso 3).",
            "Niveles 2 y 3",
        ],
        [
            "¿Sirven los flujos de AUM?",
            f"No. El dashboard los marca como no validados: para IBIT dan {m(comparar[0][1])} "
            f"cuando Farside reporta {m(comparar[0][2])}.",
            "Validación automática",
        ],
        [
            "¿Algún activo concreto lo recibe?",
            f"Solo T-bills ({', '.join(rad_destinos) or 'ninguno'}). Las mineras HUT "
            f"({rv('HUT', 'ret_pct'):+.0f}%) y CIFR ({rv('CIFR', 'ret_pct'):+.0f}%) suben fuerte, "
            "pero sin presión suficiente y cada vez más correlacionadas con cripto. NVDA "
            f"{rv('NVDA', 'ret_pct'):+.0f}%. Ver sección 10.",
            "Radar (niveles 2 y 3)",
        ],
    ],
    [3.6, 9.2, 4.2],
)
p("<b>Qué cambiaría esta lectura</b> (a vigilar en los próximos días):")
bullets(
    [
        "Una semana completa de entradas en los ETFs spot y stablecoins que dejen de caer.",
        "Presión de cripto de nuevo por encima de cero.",
        "IA subiendo en valor absoluto, con presión positiva y correlación con cripto bajando: "
        "esa sí sería una rotación hacia IA.",
        "Bajada de la correlación cripto–acciones: el contagio se estaría conteniendo.",
    ]
)
story.append(PageBreak())

# separador de parte
story.append(Spacer(1, 7 * cm))
story.append(Paragraph("Parte I", S["subt"]))
story.append(Paragraph("Cómo funciona el dashboard", S["titulo"]))
story.append(PageBreak())
# ---------- 1 ----------
h1("1. Qué es y qué pregunta responde")
p(
    "<b>Flujo de Capital</b> es un dashboard local hecho en Python con Streamlit. Su objetivo es "
    "responder una sola pregunta: <b>¿hacia dónde se está moviendo el capital (y el interés "
    "especulativo) entre grandes temas de inversión?</b>"
)
p(
    "Los temas que compara son cripto, inteligencia artificial y semiconductores, acciones "
    'amplias, oro, bonos largos, cash (T-bills) y una canasta "puente" de mineras de bitcoin '
    "que se están reconvirtiendo a centros de datos para IA."
)
p("Preguntas típicas que ayuda a contestar:")
bullets(
    [
        "Cuando BTC cae, ¿sale dinero real de cripto o se queda esperando dentro, en stablecoins?",
        "¿Qué canastas están subiendo y cuáles reciben presión compradora?",
        "¿El interés se está moviendo de un tema a otro, por ejemplo de cripto a IA?",
        "¿Las mineras de BTC ya se valoran como empresas de IA más que como apuestas a cripto?",
    ]
)
caja(
    "<b>Advertencia de lectura.</b> Todo lo que muestra el dashboard indica <b>rotación "
    "probable</b>. Ninguna fuente pública permite rastrear literalmente que el mismo dólar "
    "salió de un activo y entró en otro. Las señales son de régimen, no pruebas."
)

# ---------- 2 ----------
h1("2. La idea central: la capitalización no es dinero")
p(
    "Es el concepto más importante del proyecto y el error más común al leer titulares como "
    '"se evaporaron 500 mil millones de cripto y se fueron a la IA".'
)
p(
    "La <b>capitalización de mercado</b> es precio × unidades en circulación. Si BTC baja 10%, su "
    "capitalización cae 10%, pero casi nadie sacó dinero: simplemente el último precio negociado "
    "es menor. Basta con que unas pocas operaciones marginales se hagan a menor precio para que "
    "toda la tenencia se revalúe. Esa capitalización perdida <b>desaparece</b>; no está en ningún "
    "lado esperando invertirse."
)
p(
    "Lo único que puede rotar de verdad es el <b>flujo neto real</b>: los dólares que entraron o "
    "salieron de un vehículo. Por eso el proyecto distingue tres niveles de evidencia:"
)
tabla(
    [
        ["Nivel", "Qué mide", "¿Son dólares?", "Ejemplo en el proyecto"],
        [
            "1. Flujo real",
            "Dinero que entró o salió de un vehículo",
            "Sí",
            "Creaciones/redenciones de ETFs spot BTC/ETH; oferta de stablecoins; flujo implícito de AUM",
        ],
        [
            "2. Presión (proxy)",
            "Si el volumen negociado cierra comprando o vendiendo",
            "No",
            "Money flow tipo Chaikin por canasta",
        ],
        [
            "3. Fuerza relativa",
            "Qué tema le gana a cuál en precio",
            "No",
            "Índices base 100, ratios, retornos por ventana",
        ],
    ],
    [3, 4.5, 2.2, 7.3],
)
p(
    "La regla práctica: <b>una señal es más creíble cuanto más alto sea su nivel</b>. Si cripto "
    "cae, la presión es vendedora y además salen dólares de los ETFs, la historia es sólida. Si "
    "solo cae el precio y los flujos son neutros, probablemente es revaluación, no huida."
)

# ---------- 3 ----------
story.append(PageBreak())
h1("3. Glosario de conceptos y definiciones")
glos = [
    ["Concepto", "Definición"],
    [
        "Flujo neto",
        "Dinero que entra menos dinero que sale de un vehículo en un periodo. "
        "Positivo = entradas; negativo = salidas.",
    ],
    [
        "ETF spot de BTC/ETH",
        "Fondo cotizado en bolsa que tiene bitcoin o ether físicamente "
        "(IBIT, FBTC, ETHA…). Si sube la demanda, el emisor <i>crea</i> acciones nuevas y compra "
        "el activo; si baja, <i>redime</i> acciones y lo vende.",
    ],
    [
        "Creación / redención",
        "El mecanismo por el que un ETF crece o se achica en unidades. "
        "Es la mejor medida pública de dinero institucional entrando o saliendo.",
    ],
    [
        "Stablecoin",
        "Token cripto atado al dólar (USDT, USDC…). Su <b>oferta</b> crece cuando "
        "se emiten (entra dólar fiat o se vende cripto por stablecoin) y decrece cuando se "
        "redimen a dólares.",
    ],
    [
        "AUM",
        "Assets Under Management: valor total de los activos de un fondo. Cambia por dos "
        "motivos: el precio de lo que tiene y los flujos de dinero.",
    ],
    [
        "Flujo implícito de AUM",
        "La parte del cambio de AUM que no explica el precio: "
        "AUM<sub>t</sub> − AUM<sub>t−1</sub> × precio<sub>t</sub>/precio<sub>t−1</sub>.",
    ],
    [
        "Canasta",
        "Grupo de tickers que representa un tema (ej. IA/Semis = SMH, SOXX, AIQ, BOTZ, "
        "NVDA, AVGO). Se define en <i>temas/canastas.yaml</i>.",
    ],
    [
        "Índice equiponderado base 100",
        "Cada día se promedian los retornos de los tickers de la "
        "canasta (todos pesan igual) y se acumulan desde 100. Un valor de 120 = +20% desde el inicio.",
    ],
    [
        "Rebase",
        "Volver a poner un índice en 100 en la fecha de inicio elegida, para comparar "
        "canastas desde el mismo punto.",
    ],
    ["Fuerza relativa", "Rendimiento de un tema comparado con otro, no en absoluto."],
    ["Ratio A/B", "Índice de A dividido entre índice de B. Si sube, A le gana a B."],
    [
        "Retorno logarítmico",
        "ln(P<sub>t</sub>/P<sub>t−n</sub>). Se puede restar entre activos y "
        "sumar en el tiempo; por eso se usa para el rendimiento relativo.",
    ],
    [
        "CLV (Close Location Value)",
        "Dónde cerró el precio dentro del rango del día: "
        "−1 en el mínimo, 0 en el medio, +1 en el máximo.",
    ],
    [
        "Money flow (Chaikin)",
        "CLV × volumen en dólares. Asume que si el precio cierra arriba con "
        "mucho volumen, los compradores dominaron.",
    ],
    [
        "Presión",
        "Suma del money flow en la ventana dividida entre el volumen en dólares de la "
        "ventana. Va de −1 a +1. Sobre ±0.1 ya es notable. <b>No son dólares</b>.",
    ],
    [
        "Z-score",
        "Cuántas desviaciones estándar está un valor por encima o debajo de su media "
        "reciente (aquí, el último año: 252 días hábiles). Permite combinar medidas en "
        "distintas unidades.",
    ],
    [
        "tanh",
        "Función que comprime cualquier número a (−1, 1). Se usa para acotar el índice de "
        "rotación entre −100 y +100 sin cortes bruscos.",
    ],
    [
        "Índice de rotación",
        "Señal de −100 a +100 entre un tema origen y uno destino. Positivo = "
        "el capital/interés se inclina hacia el destino. Es relativo × confirmación.",
    ],
    [
        "Índice relativo",
        "La parte del índice que compara origen contra destino (rendimiento, "
        "presión y flujo de ETFs cripto). Solo dice quién le gana a quién: si ambos caen, el que "
        "cae menos sale como destino.",
    ],
    [
        "Confirmación",
        "Fracción (0 a 1) de tres chequeos que cumple el tema receptor: sube en "
        "valor absoluto, tiene presión compradora propia ≥ +0.1 y se desacopla del otro tema.",
    ],
    [
        "Tema receptor",
        "El tema hacia el que apunta el relativo: el destino si es positivo, el "
        "origen si es negativo. Es el que debe demostrar que recibe capital.",
    ],
    [
        "Correlación móvil",
        "Qué tanto se mueven juntos dos temas en los últimos 60 días (−1 a +1). "
        "Si cae mientras el ratio se dispara, los temas compiten por el capital.",
    ],
    [
        "Días hábiles de bolsa",
        "Calendario lunes-viernes definido por SPY. Cripto opera 24/7, "
        "así que se alinea a este calendario para comparar sin sesgo.",
    ],
    [
        "Risk-off",
        "Momento en que el mercado huye del riesgo hacia activos seguros (cash, "
        "bonos cortos, oro).",
    ],
    [
        "Revaluación",
        "Cambio de valor de una tenencia por cambio de precio, sin que se mueva dinero.",
    ],
]
tabla(glos, [4.2, 12.8])

# ---------- 4 ----------
story.append(PageBreak())
h1("4. Fuentes de datos")
p(
    "Todas las fuentes son gratuitas. Se descargan con <i>.\\run.ps1 actualizar</i> y se guardan "
    "como archivos parquet en <i>data/raw/</i>. El dashboard nunca descarga: solo lee esa caché."
)
tabla(
    [
        ["Dato", "Fuente", "Histórico", "Tipo", "Unidad"],
        [
            "Flujos ETF spot BTC",
            "Farside Investors (scraping de HTML)",
            "Desde ene-2024",
            "Real",
            "$M/día",
        ],
        ["Flujos ETF spot ETH", "Farside Investors", "Desde jul-2024", "Real", "$M/día"],
        ["Oferta de stablecoins", "DefiLlama (API)", "Desde 2017", "Real", "USD"],
        [
            "Precios y volumen (OHLCV)",
            "Yahoo Finance (yfinance)",
            "Desde 2023-01-01",
            "Base",
            "USD ajustado",
        ],
        [
            "AUM de ETFs tradicionales",
            "Yahoo Finance (totalAssets)",
            "Desde la primera actualización",
            "Real (implícito); se valida contra Farside",
            "USD",
        ],
    ],
    [4, 4.5, 3.4, 2.4, 2.7],
)
p("<b>Particularidades de cada fuente:</b>")
bullets(
    [
        "<b>Farside</b> publica en millones de dólares y escribe los negativos entre paréntesis: "
        '(329.7) = −329.7. Un guion "-" se interpreta como cero.',
        "<b>DefiLlama</b> entrega la oferta de stablecoins atadas al dólar (peggedUSD), en datos "
        "diarios 24/7.",
        "<b>Yahoo</b> entrega precios ajustados por dividendos y splits. Sirve tanto para acciones y "
        "ETFs como para cripto (BTC-USD, ETH-USD).",
        "<b>AUM</b>: no existe una fuente gratuita con el histórico de flujos de SPY, GLD, SMH, etc. "
        "La solución es guardar una <b>foto diaria</b> del AUM. El histórico solo existe desde que "
        "se empezó a correr la actualización, y para que no haya huecos hay que correrla todos los días.",
    ]
)

# ---------- 5 ----------
h1("5. Las canastas temáticas")
filas = [["Clave", "Nombre", "Tickers (índice)", "ETFs con foto de AUM"]]
for k, c in canastas.items():
    filas.append([k, c.nombre, ", ".join(c.tickers), ", ".join(c.etfs) or "—"])
tabla(filas, [2.2, 3.6, 6.2, 5])
p(
    "Para agregar un tema basta con agregar un bloque al archivo <i>temas/canastas.yaml</i> con "
    "nombre, color, tickers y ETFs. No hay que tocar código. El color de cada canasta es fijo en "
    "todos los gráficos."
)
p(
    '<b>La canasta "puente"</b> (IREN, CORZ, HUT, WULF, CIFR) son mineras de bitcoin que están '
    "reconvirtiendo su infraestructura eléctrica y de centros de datos para alquilarla a cargas de "
    "IA. Es un termómetro directo de la narrativa cripto → IA."
)

# ---------- 6 ----------
story.append(PageBreak())
h1("6. Cómo funciona por dentro")
p("El proyecto separa estrictamente la descarga de datos de la visualización:")
tabla(
    [
        ["Paso", "Qué pasa", "Archivos"],
        [
            "1. Actualizar",
            "Descarga cada fuente por separado. Si una falla, las demás se guardan "
            "igual y al final dice cuántas funcionaron.",
            "scripts/actualizar_datos.py, fuentes/",
        ],
        [
            "2. Caché",
            "Cada fuente queda como parquet: precios, etf_flows_btc, etf_flows_eth, "
            "stablecoins, aum_fotos.",
            "data/raw/*.parquet, core/cache.py",
        ],
        [
            "3. Cálculo",
            "Al abrir el dashboard se calculan índices, presión, flujos y rotación. El "
            "resultado se guarda en memoria y se recalcula solo si cambia algún parquet.",
            "analisis/, core/, ui/comun.py",
        ],
        [
            "4. Visualización",
            "Cuatro pantallas de Streamlit con gráficos Plotly interactivos.",
            "app.py, pages/",
        ],
    ],
    [3, 9.5, 4.5],
)
h2("Estructura de carpetas")
tabla(
    [
        ["Carpeta / archivo", "Contenido"],
        ["app.py", "Portada del dashboard"],
        ["pages/", "Panorama, Cripto, Rotación temática"],
        ["ui/comun.py", "Carga de datos con caché, estilo de gráficos, colores entrada/salida"],
        [
            "core/",
            "Configuración, caché parquet, alineación de fechas, métricas (z-score, "
            "correlación, money flow)",
        ],
        ["fuentes/cripto/", "Farside (flujos ETF) y DefiLlama (stablecoins)"],
        ["fuentes/bolsa/", "Yahoo: precios y foto diaria de AUM"],
        ["analisis/", "Fuerza relativa, flujos, índice de rotación"],
        ["temas/canastas.yaml", "Definición de las canastas"],
        ["tests/", "9 pruebas de las funciones de cálculo"],
        ["run.ps1", "Atajos: actualizar, dash, test, lint"],
    ],
    [4.5, 12.5],
)
h2("Detalle técnico: cripto 24/7 contra bolsa lunes-viernes")
p(
    "Cripto cotiza todos los días; la bolsa no. Para comparar sin sesgo se usa el calendario de "
    "SPY como referencia y se tratan distinto los precios y los flujos:"
)
bullets(
    [
        "<b>Precios</b> (no se suman): se toma el último cierre disponible de cada día hábil. "
        "El retorno del lunes de BTC incluye el fin de semana.",
        "<b>Flujos y volúmenes</b> (sí se suman): lo del sábado y domingo se suma al lunes, para no "
        "perderlo.",
    ]
)
p(
    "El entorno virtual de Python vive fuera de Google Drive "
    "(<i>%USERPROFILE%\\.venvs\\flujo-capital</i>) para que Drive no sincronice miles de archivos."
)

# ---------- 7 ----------
story.append(PageBreak())
h1("7. Las páginas del dashboard y cómo leerlas")
p(
    "Colores comunes: <font color='#257de0'><b>azul = entradas / positivo</b></font>, "
    "<font color='#ec4647'><b>rojo = salidas / negativo</b></font>. Cada canasta tiene su color fijo."
)

h2("7.1 Portada")
p("Cuatro indicadores rápidos y una explicación de cómo leer el dashboard:")
bullets(
    [
        "<b>ETFs cripto, último día</b>: flujo neto de BTC + ETH del último día reportado ($M).",
        "<b>ETFs cripto, últimos 20 días</b>: suma de los últimos 20 días hábiles.",
        "<b>Stablecoins, oferta</b>: total en miles de millones y cambio en 30 días.",
        "<b>Canasta líder del mes</b>: la que más subió en 21 días hábiles.",
    ]
)

h2("7.2 Panorama: ¿qué gana y hacia dónde va la presión?")
bullets(
    [
        "<b>Tabla de rendimiento</b>: retorno (%) de cada canasta en 1 semana, 1 mes, 3 meses, "
        "6 meses y 1 año, más la presión actual. Coloreada de rojo a azul y ordenada por el "
        "rendimiento de 1 mes.",
        "<b>Evolución relativa (base 100)</b>: las canastas elegidas parten de 100 en la fecha "
        "seleccionada. Lo que está arriba ganó más en el periodo.",
        "<b>Presión actual</b>: barras horizontales por canasta. Azul = el volumen cierra comprando.",
        "<b>Presión en el tiempo</b>: cómo evolucionó la presión. Cruces de cero son cambios de "
        "régimen.",
        "<b>Flujos reales en ETFs tradicionales (AUM)</b>: tabla en $M por canasta y día, desde "
        "la segunda foto de AUM. Antes de mostrarla, el dashboard compara el flujo implícito de "
        "IBIT, FBTC y ETHA con el real de Farside. Si no coinciden, muestra un aviso, la tabla de "
        "contraste y deja las cifras en un desplegable marcado como no confiable.",
    ]
)
p(
    "La barra lateral permite cambiar la <b>ventana de presión</b> (5 a 60 días hábiles; 20 "
    "por defecto). Ventanas cortas reaccionan antes pero tienen más ruido."
)

h2("7.3 Cripto: ¿sale dinero real?")
p(
    "Arriba muestra tres cifras para la ventana elegida: precio y cambio de BTC, flujo neto de "
    "ETFs spot BTC+ETH y cambio en la oferta de stablecoins. Luego da una <b>lectura automática</b> "
    "combinando las dos señales reales:"
)
tabla(
    [
        ["", "Stablecoins crecen", "Stablecoins estancadas o caen"],
        [
            "<b>ETFs con salidas</b>",
            "Toma de ganancias o rotación interna: parte del capital se queda "
            "dentro de cripto esperando.",
            "Risk-off cripto: dinero real saliendo del ecosistema. "
            "Revisar Panorama para ver quién lo recibe.",
        ],
        [
            "<b>ETFs con entradas</b>",
            "Acumulación: capital nuevo llegando por ambos lados.",
            "Rotación desde stablecoins / cripto nativo hacia BTC vía ETFs o compras institucionales.",
        ],
    ],
    [3.5, 6.75, 6.75],
    zebra=False,
)
bullets(
    [
        "<b>Flujos diarios / semanales de ETFs</b>: barras azules (entradas) y rojas (salidas).",
        "<b>Flujo acumulado</b>: cuánto entró en neto a ETFs BTC y ETH en el periodo.",
        "<b>Precio de BTC</b>: contexto para comparar con los flujos.",
        "<b>Stablecoins</b>: oferta total y cambio semanal.",
        "<b>Detalle por ETF</b>: los últimos 15 días por fondo (IBIT, FBTC, GBTC…).",
    ]
)

h2("7.4 Rotación temática: ¿se mueve el interés de un tema a otro?")
p(
    "Se eligen un tema <b>Desde</b> (origen) y uno <b>Hacia</b> (destino); por defecto, "
    "Cripto → IA / Semis."
)
bullets(
    [
        "<b>Índice actual</b> (confirmado) y su cambio contra hace una semana. Debajo, cuánto "
        "vale el relativo y qué porcentaje de confirmación tiene.",
        "<b>Lectura</b> del índice en palabras (ver tabla de umbrales abajo).",
        "<b>¿El receptor está absorbiendo capital?</b>: los tres chequeos, cumplido o no. Es lo "
        "primero que hay que mirar cuando el relativo es alto.",
        "<b>Componentes del relativo</b>: los z-scores que lo forman, para ver qué lo mueve.",
        "<b>Gráfico del índice</b> de −100 a +100: el confirmado en azul y el relativo en gris "
        "punteado. La distancia entre las dos líneas es lo que la confirmación le quitó.",
        "<b>Ratio destino / origen</b> (base 100): si sube, el destino le gana al origen.",
        "<b>Correlación móvil de 60 días</b>: si es alta, los dos temas se mueven con el mismo "
        "apetito de riesgo. Si cae mientras el ratio se dispara, compiten por el capital.",
        "<b>Termómetro puente</b>: mineras / cripto. Si sube, el mercado valora a las mineras como "
        "infraestructura de IA.",
    ]
)
tabla(
    [
        ["Valor del índice", "Lectura"],
        ["≥ +50", "Rotación fuerte hacia el destino"],
        ["+20 a +50", "Rotación moderada hacia el destino"],
        ["−20 a +20", "Sin rotación clara"],
        ["−50 a −20", "Rotación moderada hacia el origen"],
        ["≤ −50", "Rotación fuerte hacia el origen"],
    ],
    [5, 12],
)

h2("7.5 Radar de destinos: ¿qué activo concreto lo recibe?")
p(
    "Baja del nivel de canasta al de activo individual. Se elige un <b>tema de origen</b> (por "
    "defecto Cripto) y la página evalúa cada acción, ETF o cripto de las demás canastas."
)
bullets(
    [
        "<b>Estado del origen</b>: su rendimiento y su presión en la ventana (y los ETFs spot si es "
        "Cripto). Si no cae con presión vendedora, no hay salida que explicar.",
        "<b>Mapa de candidatos</b>: rendimiento (horizontal) contra presión (vertical). La zona de "
        "arriba a la derecha es la de destino: sube y cierra comprando.",
        "<b>Ranking</b> con veredicto, nivel de evidencia, los cuatro chequeos (en la página, con marcas de cumple / no cumple / sin dato), la "
        "correlación con el origen antes y ahora, y el volumen relativo.",
    ]
)

# ---------- 8 ----------
story.append(PageBreak())
h1("8. Metodología y fórmulas")
h2("Índice de canasta")
formula("r_canasta(t) = promedio( P_i(t)/P_i(t−1) − 1 )   sobre los tickers i disponibles")
formula("Índice(t)    = 100 × Π (1 + r_canasta)")
p(
    "Equiponderado y rebalanceado a diario. Si un ticker no tiene dato ese día, se promedia con "
    "los que sí tienen."
)
h2("Retorno por ventana")
formula("Retorno_n = Índice(hoy) / Índice(hoy − n) − 1        n = 5, 21, 63, 126, 252")
h2("Presión (money flow tipo Chaikin)")
formula("CLV  = ((close − low) − (high − close)) / (high − low)")
formula("MF   = CLV × close × volumen")
formula("Presión = Σ MF (ventana) / Σ close×volumen (ventana)      en [−1, +1]")
p(
    "Se suma el money flow de todos los tickers de la canasta, así que los tickers con más "
    "volumen en dólares pesan más."
)
h2("Flujo implícito de AUM")
formula("Flujo(t) = AUM(t) − AUM(t−1) × precio(t) / precio(t−1)")
p(
    "Ejemplo: un fondo con AUM de 1,000 cuyo precio sube 10% debería valer 1,100 sin flujos. Si "
    "vale 1,150, entraron 50 de dinero nuevo. Si Yahoo no actualizó el AUM ese día, el flujo "
    "queda vacío (no cero)."
)
h2("Índice de rotación (v2) = relativo × confirmación")
p(
    "<b>Paso 1, el relativo.</b> Se calculan hasta tres componentes, cada uno como z-score "
    "contra su propio último año:"
)
formula("1. Rendimiento relativo = ln-retorno(destino, n) − ln-retorno(origen, n)")
formula("2. Presión relativa     = Presión(destino) − Presión(origen)")
formula("3. Flujo ETFs cripto    = ± Σ flujo ETFs BTC+ETH en la ventana")
p(
    "El tercero solo aplica si una de las canastas es cripto: si cripto es el origen, las "
    "<i>salidas</i> de ETFs suman hacia el destino; si es el destino, las <i>entradas</i> suman."
)
formula("Relativo = 100 × tanh( promedio(z_1, z_2, z_3) / 2 )")
p(
    "El promedio se divide entre 2 antes de la tanh para que un z-score promedio de ±1 dé "
    "aproximadamente ±46, y solo se acerque a ±100 en situaciones extremas."
)
p(
    "<b>Paso 2, la confirmación.</b> El relativo solo dice quién le gana a quién. Para que cuente "
    "como rotación, el <b>tema receptor</b> (el destino si el relativo es positivo, el origen si "
    "es negativo) tiene que demostrar que está absorbiendo capital por sí mismo:"
)
formula("a. Sube en valor absoluto:   ln-retorno(receptor, n) > 0")
formula("b. Presión propia:           Presión(receptor) ≥ +0.1")
formula("c. Desacople:                ρ60(hoy) < ρ60(hace n días)")
formula("Confirmación = chequeos cumplidos / chequeos con dato      (0, 1/3, 2/3 o 1)")
formula("Índice = Relativo × Confirmación")
p(
    "Ejemplo: relativo +77 con 0 de 3 chequeos → índice 0. Con 1 de 3 → +26. Con los 3 → +77. "
    "Como los chequeos son de sí o no, el índice cambia a saltos de un tercio del relativo."
)
h2("Correlación")
formula("ρ = correlación de los retornos diarios de ambas canastas en los últimos 60 días")
h2("Radar de destinos (por activo)")
p("Para cada activo fuera del origen, con la misma ventana n:")
formula("a. Sube:        retorno(activo, n) > 0")
formula("b. Presión:     Presión(activo) ≥ +0.1     (la misma fórmula, solo ese ticker)")
formula("c. Desacople:   ρ60(activo, origen) hoy < ρ60 hace n días")
formula("d. Flujo real:  Σ flujo en dólares en la ventana > 0   (solo con dato confiable)")
formula("Confirmación = chequeos cumplidos / chequeos con dato")
formula("Veredicto: no sube → No absorbe; sube y confirmación ≥ 2/3 → Destino probable;")
formula("           el resto → Débil")
formula("Volumen × = volumen $ medio de la ventana / volumen $ medio de los 60 días previos")


# =====================================================================================
# PARTE II: LECTURA GUIADA
# =====================================================================================
story.append(PageBreak())
story.append(Spacer(1, 7 * cm))
story.append(Paragraph("Parte II", S["subt"]))
story.append(Paragraph("Demostración: lectura guiada con los datos actuales", S["titulo"]))
story.append(Spacer(1, 1 * cm))
story.append(Paragraph(f"Datos al cierre del {fd(hoy_bolsa)}", S["subt"]))
story.append(PageBreak())

h1("9. Lectura guiada, paso a paso")
p(
    "Esta sección recorre el dashboard en el orden recomendado (Cripto → Panorama → Rotación) "
    "con los datos reales del momento. En cada paso se indica <b>qué mirar</b>, <b>qué dice "
    "hoy</b> y <b>cómo interpretarlo</b>. La idea es que sirva de plantilla para hacer la misma "
    "lectura cualquier otro día."
)
caja(
    "<b>Regla de oro para toda la lectura:</b> ordenar la evidencia por nivel. "
    "Nivel 1 = flujo real (dólares). Nivel 2 = presión (proxy). Nivel 3 = precio. "
    "Una conclusión que solo se apoya en el nivel 3 es una hipótesis, no un hallazgo."
)

# ---------------- Paso 1 ----------------
h2("Paso 1 · Página Cripto: ¿sale dinero real?")
p(
    "<b>Qué mirar:</b> las tres cifras de arriba, la lectura automática, las barras de flujo "
    "de ETFs (¿cuántas semanas seguidas del mismo color?) y la curva de stablecoins."
)
p(
    f"<b>Qué dice hoy:</b> BTC está en <b>${btc.iloc[-1]:,.0f}</b>: {btc_r7:+.0f}% en 7 días, "
    f"{btc_r30:+.0f}% en 30 días y <b>{btc_dd:.0f}% desde su máximo</b> de "
    f"${btc_max:,.0f} ({fd(btc_max_f)}). ETH está {eth_dd:.0f}% bajo su máximo."
)
figura("1_cripto", *g_cripto())
nota(
    "Arriba el precio, abajo los dólares. Se grafican por separado a propósito: son magnitudes "
    "distintas y ponerlas en dos ejes en un mismo gráfico invita a ver relaciones falsas."
)
bullets(
    [
        f"<b>{racha_sem} semanas consecutivas de salidas</b> en los ETFs spot, cada una de entre "
        f"$1,400M y $2,200M en las últimas cinco.",
        f"En los últimos 15 días hábiles hubo salidas en <b>{dias_neg15}</b>. Solo un día "
        f"fue positivo.",
        f"Noviembre cerró con <b>{m(nov)}</b>: "
        + (
            "el peor mes desde que existen los ETFs spot."
            if rank_nov == 1
            else f"el {rank_nov}º peor mes desde que existen los ETFs spot."
        ),
        f"IBIT (BlackRock) explica {ibit20 / btc20.sum() * 100:.0f}% de las salidas de los ETFs "
        f"de BTC en 20 días ({m(ibit20)}). Es dinero institucional, no minorista.",
        f"Contexto: desde su lanzamiento los ETFs acumulan todavía <b>{m(acum_total)}</b> netos. "
        f"Lo que salió en 20 días ({m(flujo20)}) es {abs(flujo20) / acum_total * 100:.0f}% de "
        f"eso. Es una salida fuerte, pero no un abandono total.",
    ]
)
figura("2_stables", *g_stables())
bullets(
    [
        f"La oferta de stablecoins bajó <b>{m(st30)}</b> en 30 días y {m(st60)} en 60.",
        f"Está {(st_.iloc[-1] / st_max - 1) * 100:.1f}% por debajo de su máximo. Se están "
        f'redimiendo stablecoins a dólares: el capital no se queda "esperando" dentro de cripto.',
    ]
)
caja(
    "<b>Interpretación.</b> Las dos señales reales coinciden: salen dólares de los ETFs "
    "<i>y</i> se achica la reserva de stablecoins. En la matriz de lectura de la página Cripto "
    'es el cuadrante <b>"Salida de ETFs y stablecoins cayendo = risk-off cripto: dinero real '
    'saliendo del ecosistema"</b>. Es la conclusión más sólida de toda la lectura, porque se '
    "apoya en dos fuentes independientes de nivel 1.",
    fondo=AZUL_CLARO,
)

# ---------------- Paso 2 ----------------
story.append(PageBreak())
h2("Paso 2 · Página Panorama: si sale de cripto, ¿quién lo recibe?")
p(
    "<b>Qué mirar:</b> la tabla de rendimiento (¿hay alguna canasta en azul?), la evolución base "
    "100 y la presión actual comparada con la de hace un mes."
)
filas = [["Canasta"] + list(ret.columns) + ["Presión 20d", "Desde máx. 1 año"]]
for k, r in ret.sort_values("1 mes", ascending=False).iterrows():
    filas.append(
        [nombres[k]]
        + [f"{v:+.1f}%" for v in r.values]
        + [f"{pres_hoy[k]:+.2f}", f"{dd1a[k]:+.0f}%"]
    )
tabla(filas, [3.1] + [1.75] * len(ret.columns) + [2, 2.15])
figura("3_indices", *g_indices())
bullets(
    [
        "<b>Ninguna canasta sube en el último mes.</b> Si el dinero que sale de cripto estuviera "
        "rotando hacia otro tema, ese tema debería subir. No pasa.",
        f"<b>El oro no está funcionando como refugio:</b> {ret.loc['oro', '1 mes']:+.1f}% en el mes "
        f"y {dd1a['oro']:.0f}% desde su máximo del último año.",
        f"<b>IA / Semis</b> pierde {ret.loc['ia', '1 mes']:.0f}% en el mes. Dentro de la canasta, "
        f"NVDA cae {ret1m_tk['NVDA']:.0f}%.",
        f"<b>Cash</b> es la única canasta plana ({ret.loc['cash', '1 mes']:+.1f}%) y la única con "
        f"presión compradora clara.",
    ]
)
figura("4_presion", *g_presion())
bullets(
    [
        f"<b>Cash: {pres_hoy['cash']:+.2f}</b>, muy por encima del umbral de +0.1. Hay que leerlo con "
        "cuidado: en los ETFs de T-bills el rango del día es mínimo y la presión es un proxy débil.",
        f"<b>Oro: {pres_hoy['oro']:+.2f}</b> (hace un mes {pres_21['oro']:+.2f}). Pasó de neutral a "
        "fuertemente vendedor: se está vendiendo oro, no comprando.",
        f"<b>Cripto: {pres_hoy['cripto']:+.2f}</b> (hace un mes {pres_21['cripto']:+.2f}). Confirma "
        "con el proxy lo que ya decían los flujos reales.",
        f"<b>IA: {pres_hoy['ia']:+.2f}</b> (hace un mes {pres_21['ia']:+.2f}) y acciones "
        f"{pres_hoy['acciones']:+.2f} (hace un mes {pres_21['acciones']:+.2f}). La presión vendedora "
        "en bolsa se está agotando. Es la primera señal de estabilización y conviene seguirla.",
    ]
)
caja(
    "<b>Interpretación.</b> Cuando todo cae a la vez (cripto, IA, acciones y oro) y solo el "
    "cash aguanta, el patrón no es de rotación de un tema a otro sino de <b>reducción de "
    "riesgo general</b>: se vende lo que se puede vender y se va a liquidez. Es consistente con "
    "desapalancamiento o con una contracción de liquidez, dos causas que el dashboard todavía "
    "no puede distinguir (es lo que propone la Fase 2).",
    fondo=AZUL_CLARO,
)

# ---------------- Paso 3 ----------------
story.append(PageBreak())
h2("Paso 3 · Página Rotación: el caso Cripto → IA y la trampa del índice relativo")
p(
    f"<b>Qué dice el dashboard:</b> el índice Cripto → IA marca <b>{rot_ia_v.iloc[-1]:+.0f}</b> "
    f'("{indice_rotacion.lectura(rot_ia_v.iloc[-1])}"). Pero el <b>relativo</b> marca '
    f"<b>{rel_ia_v.iloc[-1]:+.0f}</b>, con sus tres componentes positivos: rendimiento relativo "
    f"{comp_ia['rendimiento']:+.2f}, presión relativa {comp_ia['presion']:+.2f} y flujo de ETFs "
    f"cripto {comp_ia['etf_cripto']:+.2f}. La confirmación es "
    f"{comp_ia['confirmacion'] * 3:.0f} de 3: IA no cumple ningún chequeo."
)
tabla(
    [["Chequeo sobre IA / Semis (el receptor)", "¿Cumple?", "Dato"]]
    + [
        [texto, "Sí" if comp_ia[c] == 1 else "No", dato]
        for (c, texto), dato in zip(
            CHEQUEOS.items(),
            [
                f"IA en los últimos 20 días: {(indices['ia'].iloc[-1] / indices['ia'].iloc[-21] - 1) * 100:+.1f}%",
                f"Presión propia {pres_hoy['ia']:+.2f}",
                f"ρ60 {corr_ci.iloc[-1]:+.2f} hoy vs {corr_ci.iloc[-21]:+.2f} hace 20 días",
            ],
            strict=True,
        )
    ],
    [7, 2, 8],
)
p(
    "<b>Por qué el relativo engaña.</b> Hasta la versión anterior del dashboard el índice era "
    f'solo el relativo, así que hoy diría "rotación fuerte hacia IA" con {rel_ia_v.iloc[-1]:+.0f}. '
    "El gráfico muestra por qué esa lectura es incorrecta:"
)
figura("5_trampa", *g_trampa())
bullets(
    [
        f"El ratio IA / Cripto sube {ratio_ia_1m:+.0f}% en un mes, pero no porque IA suba: IA "
        f"cae {ret.loc['ia', '1 mes']:.0f}% y cripto cae {ret.loc['cripto', '1 mes']:.0f}%. "
        "<b>El relativo mide quién cae menos, no adónde va el dinero.</b>",
        "El componente de flujo de ETFs cuenta las <i>salidas</i> de cripto como empuje hacia el "
        "destino, aunque ese dinero nunca llegue a IA.",
        "La línea azul (confirmada) se separa de la gris (relativa) justo cuando IA deja de "
        "absorber capital por sí misma.",
    ]
)
figura("6_rot_todos", *g_rot_todos())
p(
    '<b>La prueba de fuego:</b> el relativo da una "rotación" de +60 a +79 desde cripto hacia '
    "<b>cualquier</b> destino. Si el dinero fuera a todos con la misma fuerza, no iría a ninguno "
    "en particular: el relativo mide <b>la debilidad de cripto</b>. Con la confirmación, los "
    "destinos se separan:"
)
bullets(
    [
        f"<b>Cash</b>: {rots['cash']['indice'].iloc[-1]:+.0f}, el único con los 3 chequeos. Es el "
        "único destino donde la evidencia apunta a que llega capital. Con una reserva: el cash casi "
        'siempre "sube" (los T-bills acumulan interés a diario) y su presión es un proxy débil, '
        "así que este chequeo le resulta fácil.",
        "<b>Acciones, bonos, mineras y oro</b>: 1 de 3 chequeos, índices de +20 a +24. "
        '"Moderada" en el límite, con poca evidencia.',
        f"<b>IA</b>: {rot_ia_v.iloc[-1]:+.0f}. Ningún chequeo.",
    ]
)
figura("7_corr", *g_corr())
bullets(
    [
        f"La correlación cripto–IA subió a <b>{corr_ci.iloc[-1]:+.2f}</b> (hace 3 meses "
        f"{corr_ci.iloc[-64]:+.2f}) y la de cripto–acciones a <b>{corr_ca.iloc[-1]:+.2f}</b> (hace 3 "
        f"meses {corr_ca.iloc[-64]:+.2f}).",
        "Si cripto e IA estuvieran compitiendo por el capital, la correlación bajaría. Sube: se "
        "mueven juntas por el mismo apetito de riesgo, que hoy está a la baja.",
    ]
)
p(
    "<b>El termómetro puente (mineras / cripto)</b> sí muestra algo interesante: en el último mes "
    f"HUT sube {ret1m_tk['HUT']:+.0f}% y CIFR {ret1m_tk['CIFR']:+.0f}% mientras BTC cae "
    f"{ret1m_tk['BTC-USD']:.0f}%. IREN, en cambio, cae {ret1m_tk['IREN']:.0f}%, muy parecido a "
    f"NVDA ({ret1m_tk['NVDA']:.0f}%). Algunas mineras ya cotizan como empresas de IA y no como "
    "apuestas a BTC: se desacoplaron de cripto, aunque eso no implica que reciban su dinero."
)
caja(
    "<b>Cómo leer el índice de rotación.</b> Mira primero el índice confirmado, después "
    "la distancia con el relativo y por último los chequeos. Un relativo alto con 0 o 1 "
    'chequeos significa "el origen cae más", no "el dinero va al destino". Un índice '
    "confirmado alto con 3 de 3 es la señal más fuerte que da el dashboard, pero sigue sin ser "
    "flujo real: es nivel 2 y 3 de evidencia."
)

# ---------------- Paso 4 ----------------
story.append(PageBreak())
h2("Paso 4 · Validación: ¿son confiables los flujos de AUM?")
p(
    f"Con dos fotos de AUM (tramo del {fd(f0)} al {fd(f1)}) el dashboard ya calcula flujos "
    "para los ETFs tradicionales. Antes de mostrarlos los compara con algo conocido: IBIT, FBTC "
    "y ETHA tienen foto de AUM <i>y</i> datos de Farside, así que sirven de control. Coinciden si "
    "la diferencia es menor que $50M o que el 25% del flujo real."
)
p(
    f"<b>Qué dice el dashboard:</b> estado <b>{aum_estado.replace('_', ' ')}</b>. En Panorama "
    "aparece un aviso amarillo, la tabla de contraste y las cifras por canasta escondidas en un "
    "desplegable marcado como no confiable."
)
figura("8_aum", *g_aum())
filas = [["Canasta", "Flujo implícito por AUM (periodo)"]]
for k in aum_canasta.columns:
    filas.append([nombres[k], m(aum_canasta[k].sum())])
p(
    f"El AUM de Yahoo exagera las salidas entre {min(c[1] / c[2] for c in comparar):.0f} y "
    f"{max(c[1] / c[2] for c in comparar):.0f} veces. La razón: Yahoo actualiza "
    "<i>totalAssets</i> con días de atraso, así que lo más probable es que la foto del "
    f"{fd(f0)} tuviera un AUM viejo (de cuando el precio era más alto) y la fórmula interpretara "
    "como salida de dinero lo que en realidad fue caída de precio. Es el riesgo que ya estaba "
    "identificado en el análisis del proyecto, ahora confirmado con datos."
)
p("Por eso las cifras por canasta del desplegable no son creíbles. Por ejemplo:")
tabla(filas, [6, 6])
caja(
    '<b>Conclusión del paso 4:</b> mientras el estado no sea "validado", ignora los '
    "flujos de AUM. Revísalo después de cada actualización: si algún día coinciden, esas "
    "cifras pasan a ser evidencia de nivel 1. Por ahora el "
    "<b>destino</b> del dinero que sale de cripto no se puede medir con flujos reales: la "
    'lectura de "quién lo recibe" descansa solo en presión y precio.'
)

# ---------------- Paso 5 ----------------
h2("Paso 5 · Juntar todo: el diagnóstico")
tabla(
    [
        ["Pregunta", "Nivel 1: flujo real", "Nivel 2: presión", "Nivel 3: precio"],
        [
            "¿Sale dinero de cripto?",
            "Sí (ETFs y stablecoins)",
            "Sí (vendedora)",
            f"Sí ({ret.loc['cripto', '1 mes']:+.0f}% en el mes)",
        ],
        [
            "¿Va a IA?",
            "Sin dato confiable",
            f"Neutral ({pres_hoy['ia']:+.2f})",
            f"No ({ret.loc['ia', '1 mes']:+.0f}%)",
        ],
        [
            "¿Va al oro?",
            "Sin dato confiable",
            f"No ({pres_hoy['oro']:+.2f})",
            f"No ({ret.loc['oro', '1 mes']:+.0f}%)",
        ],
        [
            "¿Va a cash?",
            "Sin dato confiable",
            f"Sí ({pres_hoy['cash']:+.2f}, con reservas)",
            f"Estable ({ret.loc['cash', '1 mes']:+.1f}%)",
        ],
        [
            "Índice confirmado",
            "—",
            "—",
            f"Cash {rots['cash']['indice'].iloc[-1]:+.0f}, IA {rot_ia_v.iloc[-1]:+.0f}",
        ],
    ],
    [4, 4.3, 4.4, 4.3],
)
p(
    "<b>Diagnóstico:</b> <b>risk-off amplio con epicentro en cripto</b>. El dinero sale de "
    "cripto de forma real y verificable. No hay evidencia de que vaya a IA, a acciones ni al "
    "oro. Lo más probable es que buena parte simplemente salga del mercado (redenciones a fiat) "
    "o se refugie en cash. Usando las categorías que propone la Fase 2 del proyecto, el "
    "episodio encaja mejor en <b>risk-off a cash / desapalancamiento</b> que en <b>rotación</b>."
)
p("<b>Señales concretas que cambiarían la lectura:</b>")
tabla(
    [
        ["Señal", "Dónde verla", "Qué significaría"],
        [
            "Una semana completa de entradas en ETFs spot",
            "Cripto, barras semanales",
            "Fin de la salida institucional",
        ],
        [
            "Stablecoins dejan de caer o vuelven a crecer",
            "Cripto, curva de stablecoins",
            "El capital vuelve a quedarse dentro del ecosistema",
        ],
        ["Presión de cripto mayor a 0", "Panorama, presión", "Se agota la venta"],
        [
            "IA sube en absoluto con presión > +0.1 y correlación con cripto a la baja",
            "Panorama y Rotación",
            "Ahora sí, rotación real hacia IA",
        ],
        [
            "Correlación cripto–acciones vuelve bajo 0.3",
            "Rotación, correlación",
            "El contagio se contiene",
        ],
    ],
    [6, 4.5, 6.5],
)
caja(
    "Esta lectura describe el estado de los datos en una fecha concreta y sirve como ejemplo "
    "de método. No es una recomendación de inversión."
)

# =====================================================================================
# CAPÍTULO 10: RADAR DE DESTINOS
# =====================================================================================
story.append(PageBreak())
h1("10. Del mercado al activo: el radar de destinos")
p(
    "La lectura guiada responde a nivel de <b>canasta</b>: sale dinero de cripto y ninguna "
    "canasta lo está absorbiendo, salvo el cash. La pregunta natural que sigue es más concreta: "
    "<i>¿hay alguna acción, ETF o cripto en particular hacia la que vaya ese dinero?</i> Una "
    "canasta puede caer en promedio mientras uno de sus activos recibe capital. Para eso está la "
    "página <b>Radar de destinos</b>."
)
h2("Qué es un destino probable")
p(
    "El radar aplica a cada activo los mismos chequeos que el índice de rotación aplica al "
    "tema receptor, más uno de flujo real cuando existe:"
)
tabla(
    [
        ["Chequeo", "Qué mide", "Por qué importa"],
        [
            "Sube",
            "Rendimiento positivo en la ventana",
            "Ganarle a un origen que se hunde no basta: el que cae menos no recibe dinero",
        ],
        [
            "Presión ≥ +0.1",
            "Cierra en la parte alta del rango con volumen",
            "Separa una subida con compradores de una subida por falta de vendedores",
        ],
        [
            "Desacople",
            "Su correlación con el origen baja",
            "Si recibe el dinero que sale, debería dejar de moverse como el origen",
        ],
        [
            "Flujo real",
            "Dólares que entraron (ETFs de Farside; AUM solo si se valida)",
            "Es la única evidencia de nivel 1; hoy solo existe para BTC y ETH",
        ],
    ],
    [2.6, 6.2, 8.2],
)
tabla(
    [
        ["Veredicto", "Regla", "Cómo tomarlo"],
        [
            "Destino probable",
            "Sube y cumple al menos 2/3 de los chequeos con dato",
            "Candidato serio. Más creíble si el volumen crece y si otros activos de su canasta "
            "coinciden",
        ],
        [
            "Débil",
            "Sube, pero cumple menos de 2/3",
            "Puede ser una historia propia del activo, no el destino del dinero del origen",
        ],
        [
            "No absorbe (cae)",
            "No sube en la ventana",
            "Descartado como destino, aunque le gane al origen",
        ],
    ],
    [3.2, 5.6, 8.2],
)
p(
    "El <b>nivel de evidencia</b> de cada activo es 1 si tiene flujo real positivo, 2 si la "
    "presión lo confirma y 3 si solo hay precio."
)

story.append(PageBreak())
h2(f"Lectura al {fd(hoy_bolsa)}: origen Cripto, ventana de 20 días")
p(
    f"De {len(rad)} activos fuera de cripto, <b>{rad_n.get(radar.DESTINO_PROBABLE, 0)}</b> son "
    f"destino probable, <b>{rad_n.get(radar.DEBIL, 0)}</b> débiles y "
    f"<b>{rad_n.get(radar.NO_ABSORBE, 0)}</b> no absorben. Cripto cae "
    f"{abs(ret.loc['cripto', '1 mes']):.0f}% en el mes con presión {pres_hoy['cripto']:+.2f} y "
    f"{m(flujo20)} en los ETFs spot: el origen sí está perdiendo capital."
)
figura("radar", *g_radar())
filas_r = [
    [
        "Activo",
        "Canasta",
        "Rend. %",
        "Presión",
        "ρ antes → hoy",
        "Vol. ×",
        "Sube · Pres. · Desac. · Flujo",
        "Veredicto",
    ]
]
for tk, r in rad.iterrows():
    filas_r.append(
        [
            f"<b>{tk}</b>",
            r["nombre_canasta"],
            f"{r['ret_pct']:+.1f}",
            f"{r['presion']:+.2f}",
            f"{r['corr_antes']:+.2f} → {r['corr_hoy']:+.2f}",
            f"{r['vol_rel']:.2f}",
            marcas(tk),
            r["veredicto"],
        ]
    )
tabla(filas_r, [1.5, 2.2, 1.4, 1.7, 2.6, 1.3, 3.3, 3.0])
nota(
    "Chequeos: Sí = cumple, No = no cumple, — = sin dato. El flujo real no aplica a ninguno: BTC y ETH, los "
    "únicos con dato, son el origen. Vol. × mayor que 1 = más volumen en dólares que en los 60 "
    "días previos."
)

h2("Cómo leer este caso")
p(
    f"<b>1. Los únicos destinos probables son T-bills</b> ({', '.join(rad_destinos) or '—'}). "
    "Suben poco pero siempre, con presión compradora y correlación con cripto a la baja. Encaja "
    "con el diagnóstico de la Parte II (risk-off a cash), pero con la misma reserva: el cash pasa "
    "los chequeos con facilidad y su presión es un proxy débil."
)
p(
    f"<b>2. La trampa de las mineras.</b> HUT ({rv('HUT', 'ret_pct'):+.0f}%) y CIFR "
    f"({rv('CIFR', 'ret_pct'):+.0f}%) son las que más suben de todo el universo y a primera vista "
    "parecen el destino perfecto: empresas de cripto que se reconvierten a IA. Pero el radar las "
    f"deja en <i>débil</i>: su presión ({rv('HUT', 'presion'):+.3f} y "
    f"{rv('CIFR', 'presion'):+.3f}) queda bajo el umbral de +0.1, su correlación con cripto "
    f"<b>sube</b> ({rv('HUT', 'corr_antes'):.2f} → {rv('HUT', 'corr_hoy'):.2f} en HUT) y su "
    f"volumen está <b>por debajo</b> de lo normal ({rv('HUT', 'vol_rel'):.2f}× y "
    f"{rv('CIFR', 'vol_rel'):.2f}×). Una subida fuerte con poco volumen y cada vez más atada a "
    "cripto parece una historia propia de esas empresas, no el capital que sale de cripto "
    "buscando refugio."
)
p(
    f"<b>3. NVDA: mucho volumen, pero vendiendo.</b> Cae {abs(rv('NVDA', 'ret_pct')):.0f}% con "
    f"{rv('NVDA', 'vol_rel'):.1f} veces su volumen normal y presión neutra "
    f"({rv('NVDA', 'presion'):+.2f}). Volumen alto no significa entrada de dinero: aquí el "
    "dinero sale del activo. Lo mismo pasa con el oro (GLD "
    f"{rv('GLD', 'ret_pct'):+.1f}%, presión {rv('GLD', 'presion'):+.2f}): esta vez no hace de "
    "refugio."
)
p(
    "<b>4. Nada tiene evidencia de nivel 1.</b> Todo lo que el radar dice del destino es nivel 2 "
    "o 3. Con origen cripto, la salida sí está medida en dólares; la llegada no."
)
caja(
    "<b>Conclusión del radar:</b> confirma la lectura por canastas. Si el dinero que sale de "
    "cripto estuviera llegando a algún activo concreto del universo, aparecería como destino "
    "probable, con volumen creciente y despegándose de cripto. No aparece ninguno fuera de los "
    "T-bills: la mayor parte del dinero sale del mercado o se queda en efectivo.",
    fondo=AZUL_CLARO,
)
h2("Límites del radar v0")
bullets(
    [
        f"<b>Universo pequeño</b>: solo los {len(rad)} activos de las canastas. Una altcoin o una "
        "acción fuera de la lista no puede aparecer como destino.",
        "<b>Sin flujo real para acciones</b>: hasta tener el AUM de los emisores validado, ninguna "
        "acción o ETF tradicional pasa de nivel 2.",
        "<b>Umbrales sin calibrar</b> (+0.1 de presión, 2/3 de confirmación) y el mismo sesgo a "
        "favor del cash que el índice de rotación.",
        "<b>Candidatos, no pruebas</b>: con datos públicos no se puede seguir un dólar concreto de "
        "un activo a otro.",
    ]
)
h2("Hacia dónde crece (Fase 4)")
bullets(
    [
        "<b>Universo ampliable</b>: lista configurable de acciones individuales y de las "
        "principales criptos, además de las canastas.",
        "<b>Traspaso de flujos de ETFs a sus componentes</b>: si entra dinero a SMH, repartirlo "
        "entre NVDA, TSMC… según su peso (requiere flujos de emisores confiables).",
        "<b>On-chain</b> para tokens: entradas y salidas de exchanges y stablecoins por cadena.",
        "<b>Persistencia</b>: cuántos días seguidos lleva un activo como destino probable; una "
        "señal que se repite pesa más que la de un día.",
    ]
)

# =====================================================================================
# PARTE III
# =====================================================================================
story.append(PageBreak())
story.append(Spacer(1, 7 * cm))
story.append(Paragraph("Parte III", S["subt"]))
story.append(Paragraph("Análisis del proyecto", S["titulo"]))
story.append(PageBreak())

h1("11. Fortalezas, limitaciones y riesgos")
h2("Fortalezas")
bullets(
    [
        "<b>Planteamiento conceptual correcto y honesto.</b> Separa flujo real de proxy y lo dice "
        "en la interfaz. Evita el error de tratar la capitalización como dinero.",
        "<b>Las señales de nivel 1 de cripto funcionan bien.</b> En la lectura de hoy, ETFs y "
        "stablecoins dan una respuesta clara y consistente entre sí.",
        "<b>Arquitectura limpia.</b> Fuentes aisladas, descarga separada de la visualización, "
        "canastas configurables sin tocar código, caché que se invalida sola.",
        "<b>Tolerancia a fallas en la descarga</b> y buena alineación de cripto 24/7 con la bolsa.",
        "<b>Calidad de código</b>: 31 pruebas pasan (incluida una que verifica que cada página "
        "carga aunque falte una fuente), lint limpio, documentación en español.",
    ]
)
h2("Limitaciones y riesgos (de más a menos importante)")
p(
    "<b>1. El índice de rotación no está calibrado.</b> <i>Mitigado en la v2:</i> ya no "
    'confunde "cae menos" con "recibe dinero" (Cripto → IA pasó de +77 a 0).'
)
bullets(
    [
        "Los umbrales (±20, ±50, presión +0.1) son de criterio; nunca se probaron contra la historia.",
        "Los chequeos son de sí o no, así que el índice cambia a saltos de un tercio.",
        'El cash pasa fácil el chequeo de "sube" (los T-bills acumulan interés a diario).',
        "Los pares con cripto tienen 3 componentes en el relativo y los demás 2.",
        "Los retornos de 20 días se solapan, lo que da mucha autocorrelación.",
    ]
)
p(
    "<b>2. Los flujos de AUM no son confiables.</b> <i>Mitigado:</i> el dashboard ahora lo "
    "detecta solo, contrastando contra Farside, y los oculta si no coinciden. Falta la solución "
    "de fondo."
)
bullets(
    [
        "El totalAssets de Yahoo llega con días de atraso y la fórmula lo convierte en flujos falsos.",
        "Yahoo no ofrece historial de acciones en circulación para ETFs, así que no hay arreglo "
        "posible con esa fuente: hay que pasar a los datos de los emisores (SSGA, iShares…).",
        "El histórico solo se construye hacia adelante y depende de no saltarse días.",
    ]
)
p(
    "<b>3. La presión es un proxy débil en algunas canastas.</b> En los ETFs de T-bills el "
    "rango diario es mínimo, así que el valor de +0.35 en cash de hoy hay que tomarlo con "
    "reservas. Al ponderar por volumen dominan los tickers grandes (NVDA, BTC, SPY)."
)
p(
    "<b>4. El destino casi nunca tiene flujo real.</b> El radar de destinos (sección 10) baja "
    "al nivel de activo, pero fuera de BTC y ETH todo lo que dice del destino es presión y precio."
)
p(
    "<b>5. Dependencia de Farside.</b> <i>Mitigado:</i> si falla, las páginas cargan igual y "
    "avisan qué falta. Sigue siendo scraping de HTML y su último día a veces llega incompleto."
)
p(
    "<b>6. Las stablecoins</b> también cambian por usos ajenos a la inversión en cripto (pagos, "
    "tesorería). <i>Mitigado en parte:</i> la lectura automática de Cripto ya usa umbrales "
    "mínimos."
)

h1("12. Recomendaciones y hoja de ruta")
tabla(
    [
        ["Estado", "Acción", "Por qué"],
        [
            "Hecho",
            "Índice de rotación v2: relativo × confirmación absoluta",
            'Evita la trampa de "el que cae menos es el destino"',
        ],
        [
            "Hecho",
            "Validación automática del AUM contra Farside y fotos de fin de semana al viernes",
            "Las cifras falsas ya no se muestran como reales",
        ],
        ["Hecho", "Repositorio en GitHub con README", "Historial y respaldo"],
        [
            "Siguiente",
            "AUM desde los emisores (archivos de NAV histórico de SSGA, iShares…): "
            "flujo = Δ acciones en circulación × NAV",
            "Flujos reales confiables y con historia",
        ],
        [
            "Hecho",
            "Páginas protegidas si falta una fuente; tarea diaria programada (lun–vie 20:00)",
            "Robustez y que no haya huecos",
        ],
        [
            "Hecho",
            "Umbral mínimo en la lectura automática de Cripto",
            "Evitar conclusiones por cambios triviales",
        ],
        [
            "Hecho",
            "Radar de destinos v0: chequeos por activo individual",
            "Responder a qué activo concreto va el dinero, no solo a qué canasta",
        ],
        ["Fase 5", "Backtest del índice: ¿anticipa el ratio a 20 días?", "Calibrar los umbrales"],
    ],
    [2.2, 9, 5.8],
)
h2("Hoja de ruta prevista por el proyecto")
bullets(
    [
        "<b>Fase 1.5</b> (casi completa): los arreglos de la tabla anterior; falta el AUM de "
        "los emisores.",
        "<b>Fase 2</b>: derivados (open interest, funding, liquidaciones), liquidez de la Fed (FRED: "
        "RRP, TGA, balance) y un <b>clasificador de caídas</b>: rotación, risk-off a cash, "
        "desapalancamiento o contracción de liquidez. Página <i>Eventos</i>.",
        "<b>Fase 3</b>: atención (Google Trends, Wikipedia) dentro del índice de rotación.",
        "<b>Fase 4</b>: radar de destinos por activo individual. <i>La v0 ya existe</i> "
        "(sección 10); faltan el universo ampliable, el traspaso de flujos de ETFs a sus "
        "componentes y los flujos on-chain por cadena y token.",
        "<b>Fase 5</b>: validación estadística (estudios de eventos, backtest) y alertas.",
    ]
)
p(
    "La lectura de hoy muestra por qué la Fase 2 es la de mayor valor: el dashboard detecta bien "
    "<i>que</i> sale dinero de cripto, pero no puede decir <i>por qué</i> (¿liquidaciones de "
    "posiciones apalancadas?, ¿menos liquidez en el sistema?) ni medir con flujos reales "
    "<i>adónde</i> va."
)

# ---------- 12 ----------
story.append(PageBreak())
h1("13. Guía rápida de uso diario")
h2("Comandos (PowerShell, en la carpeta del proyecto)")
tabla(
    [
        ["Comando", "Qué hace"],
        [
            ".\\run.ps1 actualizar",
            "Descarga todo. Una vez al día, idealmente después del cierre de bolsa.",
        ],
        [".\\run.ps1 dash", "Abre el dashboard en http://localhost:8501"],
        [".\\run.ps1 test", "Corre las pruebas"],
        [".\\run.ps1 lint", "Revisa estilo con ruff"],
        [".\\run.ps1 guia", "Regenera esta guía en PDF"],
        [".\\run.ps1 programar", "Registra la actualización automática (lun–vie 20:00)"],
    ],
    [5, 12],
)
h2("Rutina de lectura sugerida (5 minutos)")
bullets(
    [
        "<b>1. Cripto</b>: ¿qué dice la lectura automática? ¿Los ETFs llevan varios días seguidos "
        "de salidas o entradas? ¿Las stablecoins crecen?",
        "<b>2. Panorama</b>: ¿qué canasta lidera en 1 mes? ¿La presión confirma el precio o lo "
        "contradice? Una canasta que sube con presión vendedora es una subida débil.",
        "<b>3. Rotación</b>: revisar el par que interesa (por defecto Cripto → IA). Ver qué "
        "componente mueve el índice, no solo el número final.",
        "<b>4. Radar</b>: si hay salida de un tema, ¿algún activo concreto es destino probable? "
        "¿Con volumen creciente? ¿Coinciden varios de la misma canasta?",
        "<b>5. Confirmar con los niveles de evidencia</b>: ¿la historia se sostiene con flujos "
        "reales o solo con precio?",
    ]
)
h2("Preguntas que conviene hacerse siempre")
bullets(
    [
        "¿Esto es dinero saliendo o solo una revaluación?",
        "Si salió dinero de cripto, ¿lo recibe alguien? (cash, oro, IA) ¿o simplemente se fue a fiat?",
        "¿La señal es de un día o se sostiene varias semanas?",
        "¿La correlación entre los temas está bajando? Si no baja, se mueven por el mismo apetito "
        "de riesgo y no hay rotación real entre ellos.",
    ]
)
story.append(PageBreak())
h2("Errores comunes de lectura")
p(
    "Cada uno de estos errores aparece de forma natural al mirar el dashboard. Repásalos hasta "
    "que los detectes solo:"
)
tabla(
    [
        ["Error", "Por qué es un error", "Qué mirar en su lugar"],
        [
            '"Se evaporaron X mil millones de cripto y se fueron a otro lado"',
            "La capitalización no es dinero: la mayor parte desaparece por revaluación",
            "Flujos de ETFs y stablecoins (página Cripto)",
        ],
        [
            '"El ratio IA / Cripto sube, así que el dinero va a IA"',
            "Sube aunque los dos caigan, si cripto cae más",
            "Rendimiento absoluto de IA y los chequeos de Rotación",
        ],
        [
            '"La presión es +0.3, entraron muchos dólares"',
            "La presión es un proxy (dónde cierra el precio con su volumen), no dólares",
            "Usarla para comparar canastas; confirmar con flujos reales",
        ],
        [
            '"Ayer salieron $800M de los ETFs, es pánico"',
            "Un día es ruido; lo que pesa es la persistencia",
            "Barras semanales y rachas de semanas del mismo color",
        ],
        [
            '"Cripto → Cash +79, todo se va a cash"',
            "El cash pasa fácil los chequeos y su presión es poco confiable",
            "Que cripto tenga salidas reales y el cash no caiga",
        ],
        [
            '"Los ETFs tradicionales tuvieron salidas enormes"',
            "Los flujos de AUM no están validados",
            "El estado de la validación en Panorama",
        ],
        [
            '"Cripto e IA compiten por el capital"',
            "Si compitieran, su correlación bajaría",
            "Correlación móvil de 60 días",
        ],
        [
            '"HUT sube 29% en un mes, ahí va el dinero de cripto"',
            "Sube sin presión suficiente, con poco volumen y cada vez más correlacionada con "
            "cripto",
            "Veredicto y chequeos del Radar; Volumen ×",
        ],
        [
            '"NVDA tiene el doble de volumen, está entrando dinero"',
            "El volumen cuenta compras y ventas; si el precio cae, domina la venta",
            "Rendimiento y presión junto al volumen",
        ],
        [
            '"El índice dice moderada, hay rotación"',
            "Un índice de +20 con 1 de 3 chequeos es poca evidencia",
            "Cuántos chequeos cumple y la distancia con el relativo",
        ],
    ],
    [5.2, 6.2, 5.6],
)

story.append(PageBreak())
h2("Hoja de trabajo para tu propia lectura")
p(
    "Imprime esta página o cópiala en tus notas. Llénala en orden: primero lo que es dólar, "
    "después lo que es proxy, después lo que es precio."
)
tabla(
    [
        ["Paso", "Pregunta", "Dónde", "Mi respuesta"],
        [
            "1",
            "¿Cuánto salió o entró a los ETFs spot en 20 días? ¿Cuántas semanas seguidas?",
            "Cripto",
            "<br/><br/><br/>",
        ],
        ["1", "¿Las stablecoins crecen o caen en 30 días?", "Cripto", "<br/><br/><br/>"],
        ["1", "¿En qué cuadrante de la matriz de lectura estoy?", "Cripto", "<br/><br/><br/>"],
        [
            "2",
            "¿Qué canasta sube en absoluto en el mes? (no la que cae menos)",
            "Panorama",
            "<br/><br/><br/>",
        ],
        [
            "2",
            "¿Qué canastas tienen presión ≥ +0.1 y cuáles ≤ −0.1? ¿Cambió vs hace un mes?",
            "Panorama",
            "<br/><br/><br/>",
        ],
        ["2", "¿Los flujos de AUM están validados?", "Panorama", "<br/><br/><br/>"],
        [
            "3",
            "Índice confirmado vs relativo del par que me interesa. ¿Cuántos chequeos cumple?",
            "Rotación",
            "<br/><br/><br/>",
        ],
        [
            "3",
            "¿La correlación sube (se mueven juntos) o baja (compiten)?",
            "Rotación",
            "<br/><br/><br/>",
        ],
        [
            "4",
            "¿Qué activos concretos son destino probable? ¿Con volumen > 1?",
            "Radar",
            "<br/><br/><br/>",
        ],
        [
            "4",
            "¿Qué evidencia de nivel 1 tengo para el destino? (casi siempre: ninguna)",
            "Todas",
            "<br/><br/><br/>",
        ],
        [
            "5",
            "Diagnóstico en una frase: rotación / risk-off a cash / desapalancamiento / sin señal",
            "—",
            "<br/><br/><br/>",
        ],
        ["5", "¿Qué señal concreta cambiaría mi diagnóstico?", "—", "<br/><br/><br/>"],
    ],
    [1.2, 7.8, 2.2, 5.8],
)
p(
    "Para practicar: repite la hoja una vez por semana y compara con la anterior. Lo que "
    "interesa no es el número de un día sino cómo cambia el diagnóstico de una semana a otra."
)
caja(
    "<b>Recordatorio.</b> El dashboard muestra señales de régimen y rotación probable. No es "
    "una recomendación de inversión ni prueba que el mismo dólar pasó de un tema a otro."
)


def pie(canvas, doc):
    canvas.saveState()
    canvas.setFont("Arial", 8)
    canvas.setFillColor(GRIS)
    if doc.page > 1:
        canvas.drawString(2 * cm, 1.2 * cm, "Flujo de Capital · Guía del dashboard")
        canvas.drawRightString(letter[0] - 2 * cm, 1.2 * cm, f"Página {doc.page}")
    canvas.restoreState()


doc = SimpleDocTemplate(
    str(SALIDA),
    pagesize=letter,
    leftMargin=2.3 * cm,
    rightMargin=2.3 * cm,
    topMargin=2 * cm,
    bottomMargin=2 * cm,
    title="Flujo de Capital: guía",
    author="FlujoCapital",
)
doc.build(story, onFirstPage=pie, onLaterPages=pie)
print("OK", SALIDA)
