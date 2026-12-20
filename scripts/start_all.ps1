# Start OutcomeIQ Services on Windows (Local Development)
$root = Split-Path -Parent $PSScriptRoot
$pgBin = "C:\Program Files\PostgreSQL\17\bin"
$rExe = "C:\Program Files\R\R-4.6.2\bin\x64\Rscript.exe"
$pyExe = Join-Path $root "backend\.venv\Scripts\python.exe"

Write-Host "Starting OutcomeIQ services..." -ForegroundColor Cyan

# 1. Local PostgreSQL (port 5433)
if (Test-Path (Join-Path $root ".pgdata\PG_VERSION")) {
    Start-Process -FilePath "$pgBin\postgres.exe" -ArgumentList "-D", (Join-Path $root ".pgdata") -WindowStyle Minimized
    Start-Sleep -Seconds 2
}

# 2. R Plumber Engine (port 8001)
Start-Process -FilePath $rExe -ArgumentList "run_api.R" -WorkingDirectory (Join-Path $root "r-engine") -WindowStyle Minimized

# 3. FastAPI Backend (port 8000)
Start-Process -FilePath $pyExe -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000" -WorkingDirectory (Join-Path $root "backend") -WindowStyle Minimized

# 4. React Vite Frontend (port 5173)
Start-Process -FilePath "npm" -ArgumentList "run", "dev" -WorkingDirectory (Join-Path $root "frontend") -WindowStyle Minimized

Write-Host "OutcomeIQ launched:" -ForegroundColor Green
Write-Host "  Frontend:  http://localhost:5173"
Write-Host "  Backend:   http://localhost:8000/docs"
Write-Host "  R Engine:  http://localhost:8001/health"
