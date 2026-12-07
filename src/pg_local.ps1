# Start / stop a private PostgreSQL 18 cluster that lives inside this project (data/pgdata).
# It listens on localhost:5433 only and does not touch the system PostgreSQL service on 5432.
# Usage:  pg_local.ps1 init | start | stop | status
param([string]$cmd = "status")
$bin  = "C:\Program Files\PostgreSQL\18\bin"
$root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$data = Join-Path $root "data\pgdata"
$log  = Join-Path $root "data\pg.log"
switch ($cmd) {
  "init" {
    & "$bin\initdb.exe" -D $data -U analyst --auth=trust --encoding=UTF8 --locale=C
    Add-Content -Path (Join-Path $data "postgresql.conf") -Value "listen_addresses = 'localhost'`nport = 5433`nshared_buffers = 512MB`nwork_mem = 64MB`nmaintenance_work_mem = 512MB`nmax_wal_size = 4GB"
  }
  "start"  { & "$bin\pg_ctl.exe" -D $data -l $log -w start; & "$bin\createdb.exe" -h localhost -p 5433 -U analyst nyc311 2>$null; "started" }
  "stop"   { & "$bin\pg_ctl.exe" -D $data -w stop }
  "status" { & "$bin\pg_ctl.exe" -D $data status }
}
