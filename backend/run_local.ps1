# Start the API on the LOCAL copy of the database (khojlo_ai on this computer).
#   .\run_local.ps1            use the existing local copy
#   .\run_local.ps1 -Refresh   first rebuild the local copy from the team's Supabase database
#
# The team's Supabase database is only ever READ (by -Refresh); nothing here writes to it, and
# .env is not changed. Changes you make in the app stay in the local copy. -Refresh throws the
# local copy away and builds it again, so those changes are lost.
# Needs PostgreSQL running on this computer (the "postgresql-x64-16" service).
param([switch]$Refresh)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$py = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"

# Make sure no earlier session left a DATABASE_URL behind: -Refresh must read the one in .env.
Remove-Item Env:DATABASE_URL -ErrorAction SilentlyContinue

# Login of the local PostgreSQL (the password is asked once and is never written to a file).
if (-not $env:PGUSER) { $env:PGUSER = "postgres" }
if (-not $env:PGPASSWORD) {
    $secure = Read-Host "Password of the local PostgreSQL user '$($env:PGUSER)'" -AsSecureString
    $env:PGPASSWORD = [System.Net.NetworkCredential]::new("", $secure).Password
}

# Check the login first, so a wrong password gives a clear message (the copy tool reports every
# connection problem as "PostgreSQL isn't running").
& $py -c "import psycopg2,sys; psycopg2.connect(host='localhost', port=5432, dbname='postgres', connect_timeout=5)" 2>$null
if ($LASTEXITCODE) {
    Remove-Item Env:PGPASSWORD -ErrorAction SilentlyContinue
    Write-Host "Cannot log in to the local PostgreSQL as '$($env:PGUSER)'. The server is running if the service" -ForegroundColor Red
    Write-Host "'postgresql-x64-16' is Running, so the password is most likely wrong. Run this again and retype it." -ForegroundColor Red
    exit 1
}

try {
    if ($Refresh) {
        Write-Host "Copying the team's database to the local one (read-only on Supabase)..."
        & $py -m app.jobs.local_db
        if ($LASTEXITCODE) { throw "The copy failed, see the message above." }
    }
    $password = [uri]::EscapeDataString($env:PGPASSWORD)
    $env:DATABASE_URL = "postgresql+psycopg2://$($env:PGUSER):$password@localhost:5432/khojlo_ai"
    Write-Host "API on the LOCAL database khojlo_ai. Stop it with Ctrl+C."
    & $py -m uvicorn app.main:app --reload
}
finally {
    # leave the terminal as it was, so run_supabase.ps1 and the copy job see .env again
    Remove-Item Env:DATABASE_URL -ErrorAction SilentlyContinue
}
