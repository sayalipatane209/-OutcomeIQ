# Start local project PostgreSQL 17 cluster on port 5433
$pgBin = "C:\Program Files\PostgreSQL\17\bin"
$root = Split-Path -Parent $PSScriptRoot
$pgData = Join-Path $root ".pgdata"
& "$pgBin\postgres.exe" -D $pgData
