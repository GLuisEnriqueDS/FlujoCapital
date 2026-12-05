# Atajos del proyecto. El entorno virtual vive FUERA de Google Drive para que Drive no
# sincronice miles de archivos de .venv.
#   .\run.ps1 actualizar  -> descarga precios, flujos ETF, stablecoins y foto de AUM
#   .\run.ps1 dash        -> abre el dashboard (http://localhost:8501)
#   .\run.ps1 test        -> corre los tests
#   .\run.ps1 lint        -> ruff
param([string]$Task = "dash", [Parameter(ValueFromRemainingArguments = $true)]$Rest)

$env:UV_PROJECT_ENVIRONMENT = Join-Path $env:USERPROFILE ".venvs\flujo-capital"
Set-Location $PSScriptRoot

switch ($Task) {
    "actualizar" { uv run python -m scripts.actualizar_datos @Rest }
    "dash"       { uv run streamlit run app.py @Rest }
    "test"       { uv run pytest @Rest }
    "lint"       { uv run ruff check . ; uv run ruff format --check . }
    default      { Write-Error "Tarea desconocida: $Task (usa actualizar, dash, test o lint)" }
}
