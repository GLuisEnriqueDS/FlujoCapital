import numpy as np
import pandas as pd

from analisis import indice_rotacion
from analisis.flujos import clasificar_cripto, validar_aum
from analisis.fuerza_relativa import indice_canasta, retornos_ventanas
from core.fechas import acumular_a_dias_bolsa
from core.metricas import money_flow_diario
from fuentes.bolsa.aum import anexar, flujos_implicitos
from fuentes.cripto.etf_flows import _numero, parsear_tabla
from fuentes.cripto.stablecoins import parsear


def test_numero_farside():
    assert _numero("(329.7)") == -329.7
    assert _numero("1,234.5") == 1234.5
    assert _numero("-") == 0.0
    assert np.isnan(_numero("abc"))


def test_parsear_tabla_farside_descarta_filas_no_fecha():
    html = """<table><tr><th>Date</th><th>IBIT</th><th>Total</th></tr>
    <tr><td>Fee</td><td>0.25%</td><td></td></tr>
    <tr><td>24 Nov 2026</td><td>(175.3)</td><td>(231.4)</td></tr>
    <tr><td>25 Nov 2026</td><td>10.0</td><td>-</td></tr>
    <tr><td>Total</td><td>61484</td><td>51268</td></tr></table>"""
    df = parsear_tabla(html)
    assert list(df.index.strftime("%Y-%m-%d")) == ["2026-11-24", "2026-11-25"]
    assert df.loc["2026-11-24", "Total"] == -231.4
    assert df.loc["2026-11-25", "Total"] == 0.0


def test_stablecoins_parsear():
    s = parsear([{"date": "1795910400", "totalCirculatingUSD": {"peggedUSD": 2.8e11}}])
    assert s.iloc[0] == 2.8e11


def test_fin_de_semana_se_suma_al_lunes():
    dias = pd.DatetimeIndex(["2026-11-27", "2026-11-30"])  # viernes, lunes
    s = pd.Series(
        [1.0, 2.0, 3.0, 4.0],
        index=pd.to_datetime(["2026-11-27", "2026-11-28", "2026-11-29", "2026-11-30"]),
    )
    out = acumular_a_dias_bolsa(s, dias)
    assert out.tolist() == [1.0, 9.0]


def test_money_flow_signo():
    d = pd.DataFrame(
        {"open": [10, 10], "high": [11, 11], "low": [9, 9], "close": [11, 9], "volume": [100, 100]}
    )
    mf = money_flow_diario(d)["money_flow"]
    assert mf.iloc[0] > 0 > mf.iloc[1]


def test_indice_canasta_equiponderado():
    c = pd.DataFrame(
        {"A": [100, 110], "B": [100, 90]}, index=pd.date_range("2026-01-01", periods=2)
    )
    idx = indice_canasta(c, ("A", "B", "NO_EXISTE"))
    assert idx.iloc[-1] == 100  # +10% y -10% → promedio 0


def test_retornos_ventanas():
    idx = pd.DataFrame({"x": np.linspace(100, 200, 300)})
    r = retornos_ventanas(idx, {"1 semana": 5})
    assert r.loc["x", "1 semana"] > 0


def test_flujo_implicito_separa_precio_de_flujo():
    fotos = pd.DataFrame(
        {
            "fecha": pd.to_datetime(["2026-11-27", "2026-11-30"]),
            "ticker": ["GLD", "GLD"],
            "aum": [1000.0, 1150.0],
            "precio": [100.0, 110.0],
        }
    )
    f = flujos_implicitos(fotos)
    assert f["flujo"].iloc[0] == 1150.0 - 1100.0  # 100 de subida por precio, 50 de flujo


def test_indice_rotacion_acotado_y_direccion():
    n = 400
    fechas = pd.bdate_range("2025-01-01", periods=n)
    rng = np.random.default_rng(0)
    base = np.cumsum(rng.normal(0, 0.01, n))
    idx = pd.DataFrame(
        {
            "cripto": 100 * np.exp(base - np.linspace(0, 0.5, n)),
            "ia": 100 * np.exp(base + np.linspace(0, 0.5, n)),
        },
        index=fechas,
    )
    pres = pd.DataFrame({"cripto": -0.1, "ia": 0.1}, index=fechas)
    comp = indice_rotacion.calcular(idx, pres, "cripto", "ia", 20)
    assert comp["indice"].between(-100, 100).all()
    # rotación sostenida hacia IA con aceleración al final → índice final positivo
    idx.iloc[-20:, 1] *= np.linspace(1, 1.3, 20)
    assert indice_rotacion.calcular(idx, pres, "cripto", "ia", 20)["indice"].iloc[-1] > 0


def _dos_canastas(final_origen: float, final_destino: float, n: int = 400) -> pd.DataFrame:
    """Dos canastas con un factor común y ruido propio que divergen en los últimos 20 días:
    cada una termina multiplicada por final_origen / final_destino (0.6 = cae 40%)."""
    fechas = pd.bdate_range("2025-01-01", periods=n)
    rng = np.random.default_rng(1)
    comun = np.cumsum(rng.normal(0, 0.01, n))
    idx = pd.DataFrame(
        {
            "cripto": 100 * np.exp(comun + np.cumsum(rng.normal(0, 0.005, n))),
            "ia": 100 * np.exp(comun + np.cumsum(rng.normal(0, 0.005, n))),
        },
        index=fechas,
    )
    idx.iloc[-20:, 0] *= np.linspace(1, final_origen, 20)
    idx.iloc[-20:, 1] *= np.linspace(1, final_destino, 20)
    return idx


def test_rotacion_destino_que_cae_menos_no_cuenta_como_rotacion():
    """La trampa del índice relativo: ambos caen, el destino cae menos y no tiene presión
    compradora. El relativo marca rotación hacia el destino; el índice confirmado no."""
    idx = _dos_canastas(0.6, 0.9)
    pres = pd.DataFrame({"cripto": -0.2, "ia": -0.05}, index=idx.index)
    comp = indice_rotacion.calcular(idx, pres, "cripto", "ia", 20)
    ultimo = comp.iloc[-1]
    assert ultimo["relativo"] > 20
    assert ultimo["conf_absoluto"] == 0.0  # el destino no sube
    assert ultimo["conf_presion"] == 0.0  # ni tiene presión compradora propia
    assert abs(ultimo["indice"]) < abs(ultimo["relativo"])
    assert ultimo["confirmacion"] <= 1 / 3


def test_rotacion_real_se_confirma():
    """El destino sube en absoluto y con presión compradora: se confirma."""
    idx = _dos_canastas(0.8, 1.3)
    pres = pd.DataFrame({"cripto": -0.2, "ia": 0.25}, index=idx.index)
    ultimo = indice_rotacion.calcular(idx, pres, "cripto", "ia", 20).iloc[-1]
    assert ultimo["conf_absoluto"] == 1.0
    assert ultimo["conf_presion"] == 1.0
    assert ultimo["indice"] > 0
    assert ultimo["confirmacion"] >= 2 / 3


def test_rotacion_hacia_el_origen_se_valida_con_el_origen():
    """Si el relativo apunta al origen, las confirmaciones se miden sobre el origen."""
    idx = _dos_canastas(1.3, 0.8)
    pres = pd.DataFrame({"cripto": 0.25, "ia": -0.2}, index=idx.index)
    ultimo = indice_rotacion.calcular(idx, pres, "cripto", "ia", 20).iloc[-1]
    assert ultimo["relativo"] < 0
    assert ultimo["conf_absoluto"] == 1.0
    assert ultimo["conf_presion"] == 1.0
    assert ultimo["indice"] < 0


def test_confirmacion_ignora_chequeos_sin_dato():
    """Sin datos de presión, la confirmación se calcula con los chequeos disponibles."""
    idx = _dos_canastas(0.8, 1.3)
    comp = indice_rotacion.calcular(idx, pd.DataFrame(index=idx.index), "cripto", "ia", 20)
    assert "conf_presion" not in comp
    assert comp["confirmacion"].dropna().between(0, 1).all()
    assert comp["indice"].between(-100, 100).all()


# --- AUM: fechas y validación contra Farside ------------------------------------------------


def test_flujo_implicito_lleva_fotos_de_fin_de_semana_al_viernes():
    fotos = pd.DataFrame(
        {
            "fecha": pd.to_datetime(["2026-11-29", "2026-12-05"]),  # domingo, sábado
            "ticker": ["IBIT", "IBIT"],
            "aum": [1000.0, 1150.0],
            "precio": [100.0, 110.0],
        }
    )
    f = flujos_implicitos(fotos)
    assert f["fecha"].iloc[0] == pd.Timestamp("2026-12-04")
    assert f["fecha_previa"].iloc[0] == pd.Timestamp("2026-11-27")


def _farside(valores: dict[str, list[float]]) -> pd.DataFrame:
    fechas = pd.bdate_range("2026-11-30", "2026-12-04")
    return pd.DataFrame(valores, index=fechas)


def _flujos(filas: list[tuple[str, float]]) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "fecha": pd.Timestamp("2026-12-04"),
            "fecha_previa": pd.Timestamp("2026-11-27"),
            "ticker": [t for t, _ in filas],
            "flujo": [v for _, v in filas],
        }
    )


def test_validar_aum_coincide_con_farside():
    btc = _farside({"IBIT": [-300.0] * 5, "Total": [-300.0] * 5})  # −1,500 $M en la semana
    estado, tabla = validar_aum(_flujos([("IBIT", -1_450e6), ("GLD", 500e6)]), btc, None)
    assert estado == "validado"
    fila = tabla.set_index("ticker").loc["IBIT"]
    assert fila["implicito_m"] == -1450 and fila["farside_m"] == -1500 and fila["ok"]
    assert "GLD" not in tabla["ticker"].values  # solo se valida lo que tiene control


def test_validar_aum_detecta_flujos_exagerados():
    btc = _farside({"IBIT": [-300.0] * 5, "FBTC": [-40.0] * 5})
    eth = _farside({"ETHA": [-54.0] * 5})
    flujos = _flujos([("IBIT", -7_400e6), ("FBTC", -210e6), ("ETHA", -270e6)])
    estado, tabla = validar_aum(flujos, btc, eth)
    assert estado == "no_validado"
    assert not tabla.set_index("ticker").loc["IBIT", "ok"]


def test_validar_aum_sin_control():
    estado, tabla = validar_aum(_flujos([("GLD", 1e9)]), None, None)
    assert estado == "sin_control" and tabla.empty
    assert validar_aum(pd.DataFrame(columns=["fecha", "ticker", "flujo"]), None, None)[0] == (
        "sin_control"
    )


# --- Lectura automática de Cripto con umbrales ---------------------------------------------


def test_clasificar_cripto_cambios_pequenos_son_neutrales():
    # 20 días: umbral ETF = 25 $M × 20 = 500 $M; stablecoins: 0.5% de 280,000 $M = 1,400 $M
    lect = clasificar_cripto(flujo_etf_m=-300, cambio_st_m=900, oferta_st_m=280_000, ventana=20)
    assert (lect.etf, lect.stablecoins) == ("neutral", "estable")
    assert "Sin señal" in lect.mensaje


def test_clasificar_cripto_risk_off():
    lect = clasificar_cripto(-8_200, -13_000, 280_000, 20)
    assert (lect.etf, lect.stablecoins) == ("sale", "cae")
    assert "risk-off" in lect.mensaje


def test_clasificar_cripto_umbral_escala_con_la_ventana():
    assert clasificar_cripto(-300, 0, 280_000, 5).etf == "sale"  # 5 días: umbral 125 $M
    assert clasificar_cripto(-300, 0, 280_000, 20).etf == "neutral"


def test_clasificar_cripto_cubre_las_nueve_combinaciones():
    mensajes = {
        clasificar_cripto(e, s, 280_000, 20).mensaje
        for e in (-1_000, 0, 1_000)
        for s in (-5_000, 0, 5_000)
    }
    assert len(mensajes) == 9


def test_anexar_normaliza_fechas_y_gana_la_foto_nueva():
    historico = pd.DataFrame(
        {"fecha": pd.to_datetime(["2026-12-05"]), "ticker": ["GLD"], "aum": [1.0], "precio": [1.0]}
    )  # sábado, guardada antes de normalizar
    nueva = pd.DataFrame(
        {"fecha": pd.to_datetime(["2026-12-04"]), "ticker": ["GLD"], "aum": [2.0], "precio": [1.0]}
    )
    todo = anexar(historico, nueva)
    assert len(todo) == 1
    assert todo["fecha"].iloc[0] == pd.Timestamp("2026-12-04") and todo["aum"].iloc[0] == 2.0
