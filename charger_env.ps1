# Charge les variables du fichier .env dans la session PowerShell (pour dbt).
# Usage, depuis la racine du projet :  . .\charger_env.ps1
Get-Content .env | ForEach-Object {
    if ($_ -match '^\s*([A-Z_]+)\s*=\s*(.*)\s*$') { Set-Item -Path "env:$($matches[1])" -Value $matches[2] }
}
Write-Host "Variables PostgreSQL chargées depuis .env"
