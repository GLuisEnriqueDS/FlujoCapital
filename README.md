# Flujo de Capital

Dashboard local para seguir **hacia dónde rota el capital** entre cripto, IA/semiconductores,
acciones, oro, bonos y cash.

La premisa: **la capitalización de mercado no es dinero**. Cuando BTC cae 10%, casi todo ese
valor desaparece por revaluación; no "se va" a otro mercado. Lo único que puede rotar es el
**flujo neto real**. Por eso el proyecto separa la evidencia en tres niveles:

| Nivel | Qué mide | Ejemplos |
|---|---|---|
| 1. Flujo real | Dólares que entran o salen de un vehículo | Creaciones/redenciones de ETFs spot BTC/ETH, oferta de stablecoins, flujo implícito de AUM |
| 2. Presión (proxy) | Si el volumen cierra comprando o vendiendo. **No son dólares** | Money flow tipo Chaikin por canasta |
| 3. Fuerza relativa | Qué tema le gana a cuál en precio | Índices base 100, ratios, índice de rotación |

Todo lo que muestra indica **rotación probable**, no el rastreo literal del mismo dólar. No es
una recomendación de inversión.

## Páginas

| Página | Pregunta que responde |
|---|---|
| Portada | Resumen rápido y cómo leer el dashboard |
| Panorama | ¿Qué canastas suben y hacia cuáles se inclina la presión compradora? |
| Cripto | ¿Sale dinero real de cripto (ETFs) o se queda esperando en stablecoins? |
| Rotación temática | ¿El interés se mueve de un tema a otro (por ejemplo, cripto → IA)? |
| Radar de destinos | ¿Qué activo concreto (acción, ETF o cripto) está recibiendo el capital que sale de un tema? |

## Requisitos

- Windows con PowerShell
- [uv](https://docs.astral.sh/uv/) (instala Python 3.13 y las dependencias)

## Uso

```powershell
.\run.ps1 actualizar   # descarga todas las fuentes (1 vez al día, después del cierre de bolsa)
.\run.ps1 dash         # abre el dashboard en http://localhost:8501
.\run.ps1 test         # pruebas
.\run.ps1 lint         # ruff
```

### Guía en PDF

```powershell
.\run.ps1 guia                         # genera FlujoCapital_Guia.pdf (no se versiona)
.\run.ps1 guia --corte 2026-12-04      # fecha de corte del caso de estudio (la de defecto)
```

Explica conceptos, páginas y fórmulas, y trae una lectura guiada de los datos al 4-dic-2026.
Es un **caso de estudio con fecha de corte fija**: con otra fecha los números se recalculan
pero el texto interpretativo de la Parte II no, así que para lecturas nuevas usa la hoja de
trabajo de la sección 13. Requiere Windows (fuentes Arial).

### Actualización automática

```powershell
.\run.ps1 programar          # tarea de Windows de lunes a viernes a las 20:00 (hora local)
.\run.ps1 programar 21:30    # otra hora
.\run.ps1 desprogramar       # quitarla
```

La tarea ejecuta `.\run.ps1 diario`, que corre `actualizar` y agrega la salida a
`logs\actualizar.log`. Si la PC estaba apagada a esa hora, corre al encenderla. Necesita la
sesión de Windows iniciada y Google Drive montado.

La primera vez, `uv` crea el entorno virtual en `%USERPROFILE%\.venvs\flujo-capital`, fuera de
la carpeta del proyecto, para que Google Drive no sincronice miles de archivos.

El dashboard **nunca descarga datos**: solo lee la caché local en `data/raw/` (parquet, no
versionada). Si está vacía, corre primero `actualizar`.

## Fuentes de datos

| Dato | Fuente | Histórico |
|---|---|---|
| Flujos de ETFs spot BTC / ETH | [Farside Investors](https://farside.co.uk) | desde ene-2024 / jul-2024 |
| Oferta de stablecoins | [DefiLlama](https://defillama.com/stablecoins) | completo |
| Precios y volumen (OHLCV) | Yahoo Finance (`yfinance`) | desde `inicio` en `temas/canastas.yaml` |
| AUM de ETFs tradicionales | Yahoo Finance (`totalAssets`) | se construye con una foto diaria |

## Canastas

Se definen en [`temas/canastas.yaml`](temas/canastas.yaml). Agregar un tema es agregar un
bloque con nombre, color, tickers y ETFs, sin tocar código.

## Estructura

```
app.py                  portada de Streamlit
pages/                  páginas del dashboard
ui/comun.py             carga cacheada y estilo de gráficos
core/                   configuración, caché parquet, fechas (24/7 vs L-V), métricas
fuentes/cripto/         Farside (flujos ETF) y DefiLlama (stablecoins)
fuentes/bolsa/          Yahoo: precios y foto diaria de AUM
analisis/               fuerza relativa, flujos, índice de rotación, radar de destinos
temas/canastas.yaml     definición de las canastas
scripts/                actualizar_datos.py
tests/                  pruebas de las funciones de cálculo
```

La metodología completa (fórmulas de presión, flujo implícito de AUM e índice de rotación)
está en [GUIA.md](GUIA.md).

## Limitaciones conocidas

- **Flujos de AUM poco confiables.** El `totalAssets` de Yahoo llega con días de atraso y produce
  flujos implícitos exagerados (contra Farside, en IBIT/FBTC/ETHA, exageraron las salidas entre
  5 y 9 veces). El dashboard los contrasta automáticamente con Farside en cada actualización y,
  si no coinciden, los marca como no validados y los oculta. La solución de fondo es cambiar a
  datos de acciones en circulación de los emisores.
- **El índice de rotación no está calibrado.** Desde la v2 exige que el tema receptor suba en
  valor absoluto, tenga presión propia y se desacople, pero sus umbrales (±20, ±50, presión
  +0.1) son de criterio y no se han probado contra la historia (pendiente para la Fase 5).
- **La presión es un proxy débil** en ETFs de T-bills (rango diario mínimo).
- **El radar de destinos es una lista de candidatos.** Su universo son solo los activos de las
  canastas, y fuera de BTC y ETH no hay flujo real por activo: el destino se apoya en presión y
  precio (niveles 2 y 3).
- **Farside se obtiene por scraping** de HTML y puede cambiar de formato.

## Hoja de ruta

- **Fase 1.5**: arreglos (~~índice de rotación con confirmación absoluta~~ hecho,
  ~~validación del AUM contra Farside~~ hecho, ~~robustez ante fuentes caídas~~ hecho,
  ~~umbrales en la lectura de Cripto~~ hecho, ~~actualización programada~~ hecho (local), AUM
  desde los emisores). Más adelante, mover la actualización a la nube (GCP).
- **Fase 2**: derivados (open interest, funding, liquidaciones), liquidez de la Fed (FRED) y un
  clasificador de caídas: rotación, risk-off a cash, desapalancamiento o contracción de liquidez.
- **Fase 3**: atención (Google Trends, Wikipedia) dentro del índice de rotación.
- **Fase 4**: radar de destinos a nivel de activo individual (~~v0: chequeos por activo~~ hecho;
  falta universo ampliable, traspaso de flujos de ETFs a sus componentes, flujos on-chain por
  cadena y token).
- **Fase 5**: validación estadística (estudios de eventos, backtest) y alertas.
