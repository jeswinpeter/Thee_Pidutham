# setup.ps1 — Windows setup script
# Run once after cloning: .\setup.ps1

Write-Host "`n[1/3] Creating virtual environment..." -ForegroundColor Cyan
python -m venv .venv

Write-Host "[2/3] Activating venv and installing dependencies..." -ForegroundColor Cyan
& .\.venv\Scripts\pip install --upgrade pip --quiet
& .\.venv\Scripts\pip install -r requirements.txt

Write-Host "[3/3] Done! Activate your venv with:" -ForegroundColor Green
Write-Host "      .\.venv\Scripts\Activate.ps1`n" -ForegroundColor Yellow
