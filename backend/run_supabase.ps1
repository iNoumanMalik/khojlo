# Start the API on the team's shared SUPABASE database, as given by DATABASE_URL in .env.
#   .\run_supabase.ps1
# Everything you do in the app is stored in the shared database and seen by the whole team.
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$py = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"

# Make sure nothing overrides .env (for example a DATABASE_URL left over from a local run).
Remove-Item Env:DATABASE_URL -ErrorAction SilentlyContinue

Write-Host "API on the SUPABASE database from .env. Stop it with Ctrl+C."
& $py -m uvicorn app.main:app --reload
