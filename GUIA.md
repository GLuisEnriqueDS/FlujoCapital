# Flujo de Capital: guía

¿Hacia dónde rota el capital y el interés del mercado? Cripto, IA, acciones, oro, bonos y cash.

## Uso

```powershell
.\run.ps1 actualizar   # descarga todo (correr 1 vez al día, idealmente después del cierre de bolsa)
.\run.ps1 dash         # abre el dashboard en http://localhost:8501
.\run.ps1 test         # tests
.\run.ps1 lint         # ruff
```

La primera vez, `uv` crea el entorno en `%USERPROFILE%\.venvs\flujo-capital` (fuera de Drive).

## Idea central

**La capitalización no es dinero.** Cuando BTC cae, casi toda la capitalización perdida
desaparece (es una revaluación). Lo único que puede rotar a otro mercado es el **flujo neto
real**. Por eso el proyecto mide:

1. **Flujos reales**: creaciones y redenciones de ETFs spot BTC/ETH, oferta de stablecoins y AUM de ETFs.
2. **Presión (proxy)**: money flow tipo Chaikin por canasta. No son dólares.
3. **Fuerza relativa**: qué canasta le gana a cuál.

Todo indica **rotación probable**, no el rastreo literal del mismo dólar.

## Páginas

| Página | Pregunta |
|---|---|
| Portada | Resumen y cómo leer el dashboard |
| Panorama | Rendimiento por canasta, presión compradora y flujos de AUM |
| Cripto | ¿Sale dinero real (ETFs) o se queda en stablecoins? Lectura automática |
| Rotación temática | Índice −100..+100 entre dos temas (p. ej. cripto → IA), ratio y correlación |
| Radar de destinos | Por activo individual: ¿qué acción, ETF o cripto recibe el capital que sale de un tema? |

## Estructura

```
app.py                  portada de Streamlit
pages/                  páginas del dashboard
ui/comun.py             carga cacheada + estilo de gráficos
core/                   config, caché parquet, fechas (24/7 vs L-V), métricas
fuentes/cripto/         etf_flows.py (Farside), stablecoins.py (DefiLlama)
fuentes/bolsa/          precios.py (Yahoo), aum.py (foto diaria de AUM)
analisis/               fuerza_relativa, flujos, indice_rotacion, radar
temas/canastas.yaml     ← definición de canastas: agregar un tema = editar este archivo
scripts/actualizar_datos.py
data/raw/               caché local (parquet)
tests/
```

## Fuentes

| Dato | Fuente | Histórico |
|---|---|---|
| Flujos ETF spot BTC | Farside (`bitcoin-etf-flow-all-data`) | desde ene-2024 |
| Flujos ETF spot ETH | Farside (`ethereum-etf-flow-all-data`) | desde jul-2024 |
| Oferta de stablecoins | DefiLlama | completo |
| Precios y volumen | Yahoo Finance | desde `inicio` en canastas.yaml |
| AUM de ETFs tradicionales | Yahoo Finance (`totalAssets`) | **se construye desde el primer `actualizar`** |

## Metodología

- **Índice de canasta**: promedio equiponderado de los retornos diarios de sus tickers, base 100.
  Alineado a días hábiles de bolsa; para cripto se toma el cierre de ese día.
- **Presión**: Σ(CLV × volumen $) / Σ(volumen $) en la ventana. CLV = dónde cierra el precio dentro
  del rango del día (−1 en el mínimo, +1 en el máximo). Los fines de semana de cripto se suman al lunes.
- **Lectura automática de Cripto**: cruza el flujo de ETFs spot y el cambio de stablecoins en la
  ventana (matriz 3×3). ETFs neutrales dentro de ±$25M por día hábil (±$500M en 20 días);
  stablecoins estables dentro de ±0.5% de su oferta. Así un cambio trivial no cuenta como señal.
- **Flujo implícito de AUM**: `AUM_t − AUM_{t−1} × precio_t/precio_{t−1}`, por tramo entre dos
  fotos (las de fin de semana cuentan como del viernes). **Validación**: en los ETFs que también
  están en Farside (IBIT, FBTC, ETHA…) se compara con el flujo real del mismo tramo; coincide si
  la diferencia es ≤ max($50M, 25% del real). Si en el último tramo alguno no coincide, Panorama
  marca todos los flujos de AUM como no validados.
- **Índice de rotación (v2)** = `relativo × confirmación`.
  - **Relativo** (era el índice v1): promedio de z-scores (contra el último año) de
    rendimiento relativo, presión relativa y, si interviene cripto, flujo de ETFs cripto.
    Se calcula como `100 × tanh(z̄/2)`. Solo dice quién le gana a quién: si ambos temas caen,
    el que cae menos aparece como "destino" aunque no reciba dinero.
  - **Confirmación** (0 a 1): fracción de chequeos que cumple el tema receptor (el destino si el
    relativo es positivo, el origen si es negativo), entre los que tienen dato:
    1. sube en valor absoluto en la ventana (log-retorno > 0);
    2. tiene presión compradora propia ≥ +0.1;
    3. su correlación de 60 días con el otro tema bajó frente a hace una ventana (se desacoplan).
  - Lectura: ±20 moderado, ±50 fuerte. Los chequeos son binarios, así que el índice se mueve
    a saltos de un tercio del relativo.
- **Radar de destinos (v0)**: para cada activo fuera del tema de origen, en la misma ventana:
  1. sube (retorno > 0); 2. presión propia ≥ +0.1; 3. su correlación de 60 días con el índice
  del origen bajó frente a hace una ventana; 4. flujo real positivo en dólares (solo con dato
  confiable: hoy BTC-USD y ETH-USD vía Farside). Confirmación = chequeos cumplidos / con dato.
  Veredicto: no sube → *No absorbe (cae)*; sube y confirmación ≥ 2/3 → *Destino probable*; el
  resto → *Débil*. Nivel de evidencia: 1 con flujo real, 2 con presión, 3 solo precio. *Volumen ×*
  = volumen en dólares de la ventana / el de los 60 días previos.

## Hoja de ruta

- **Fase 2**: derivados (open interest, funding, liquidaciones en Binance/Bybit), liquidez de la
  Fed (FRED: RRP, TGA, balance) y un clasificador de caídas: rotación / risk-off a cash /
  desapalancamiento / contracción de liquidez. Página *Eventos*.
- **Fase 3**: atención (Google Trends, visitas en Wikipedia) dentro del índice de rotación.
