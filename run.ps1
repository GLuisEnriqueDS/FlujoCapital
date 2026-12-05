# Atajos del proyecto. El entorno virtual vive FUERA de Google Drive para que Drive no
# sincronice miles de archivos de .venv.
#   .\run.ps1 actualizar           -> descarga precios, flujos ETF, stablecoins y foto de AUM
#   .\run.ps1 dash                 -> abre el dashboard (http://localhost:8501)
#   .\run.ps1 test                 -> corre los tests
#   .\run.ps1 lint                 -> ruff
#   .\run.ps1 diario               -> actualizar + log en logs\actualizar.log (lo usa la tarea)
#   .\run.ps1 programar [HH:mm]    -> tarea de Windows de lunes a viernes (20:00 por defecto)
#   .\run.ps1 desprogramar         -> elimina la tarea
param([string]$Task = "dash", [Parameter(ValueFromRemainingArguments = $true)]$Rest)

$env:UV_PROJECT_ENVIRONMENT = Join-Path $env:USERPROFILE ".venvs\flujo-capital"
Set-Location $PSScriptRoot
$NombreTarea = "FlujoCapital - actualizar datos"

switch ($Task) {
    "actualizar" { uv run python -m scripts.actualizar_datos @Rest }
    "dash"       { uv run streamlit run app.py @Rest }
    "test"       { uv run pytest @Rest }
    "lint"       { uv run ruff check . ; uv run ruff format --check . }
    "guia"       { uv run --group guia python -m scripts.generar_guia @Rest }
    "diario" {
        $log = Join-Path $PSScriptRoot "logs\actualizar.log"
        New-Item -ItemType Directory -Force (Split-Path $log) | Out-Null
        "==== $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ====" | Out-File $log -Append -Encoding utf8
        $env:PYTHONIOENCODING = "utf-8"
        [Console]::OutputEncoding = [System.Text.Encoding]::UTF8
        # cmd /c junta stdout y stderr sin que PowerShell 5.1 los convierta en errores
        cmd /c "uv run python -m scripts.actualizar_datos 2>&1" | Out-File $log -Append -Encoding utf8
        exit $LASTEXITCODE
    }
    "programar" {
        $hora = if ($Rest) { $Rest[0] } else { "20:00" }
        $accion = New-ScheduledTaskAction -Execute "powershell.exe" `
            -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$PSCommandPath`" diario" `
            -WorkingDirectory $PSScriptRoot
        $disparador = New-ScheduledTaskTrigger -Weekly -At $hora `
            -DaysOfWeek Monday, Tuesday, Wednesday, Thursday, Friday
        # StartWhenAvailable: si la PC estaba apagada a esa hora, corre al encenderla
        $ajustes = New-ScheduledTaskSettingsSet -StartWhenAvailable `
            -ExecutionTimeLimit (New-TimeSpan -Hours 1)
        Register-ScheduledTask -TaskName $NombreTarea -Action $accion -Trigger $disparador `
            -Settings $ajustes -Force `
            -Description "Descarga diaria de FlujoCapital (precios, flujos ETF, stablecoins, foto de AUM). Log en logs\actualizar.log" |
            Out-Null
        Write-Output "Tarea '$NombreTarea' programada de lunes a viernes a las $hora."
    }
    "desprogramar" {
        Unregister-ScheduledTask -TaskName $NombreTarea -Confirm:$false
        Write-Output "Tarea '$NombreTarea' eliminada."
    }
    default { Write-Error "Tarea desconocida: $Task (usa actualizar, dash, test, lint, guia, diario, programar o desprogramar)" }
}
