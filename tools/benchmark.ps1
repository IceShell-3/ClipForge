# Founder benchmark harness. Long 60/120-minute media runs are opt-in.
# Default: short synthetic fixture timings only. Label A10 NOT VERIFIED unless -LongMediaPath is set.
param(
  [string]$LongMediaPath = "",
  [string]$OutCsv = ""
)
$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $PSScriptRoot
Set-Location $repo
$py = Join-Path $repo "engine\.venv\Scripts\python.exe"
if (-not $OutCsv) {
  $OutCsv = Join-Path $env:TEMP ("clipforge-bench-" + [guid]::NewGuid().ToString("n") + ".csv")
}

if (-not $LongMediaPath) {
  Write-Host "A10_LONG_BENCHMARK=NOT_VERIFIED (pass -LongMediaPath to measure owned long media)"
  & $py -c @"
import csv, time, tempfile
from pathlib import Path
from clipforge.config import EngineSettings
from clipforge.db import connect, migrate
from clipforge.media.ffmpeg import detect_binary
from clipforge.media.fixtures import write_synthetic_color_clip
from clipforge.media.render import render_revision
from clipforge.projects import commit_edl, create_project, get_asset_for_project, import_asset

ffmpeg = detect_binary('', 'ffmpeg')
assert ffmpeg.available and ffmpeg.path
tmp = Path(tempfile.mkdtemp(prefix='cf-bench-'))
settings = EngineSettings(cache_dir=tmp/'c', workspace_dir=tmp/'w')
settings.ensure_directories()
t0 = time.perf_counter()
src = write_synthetic_color_clip(ffmpeg_path=ffmpeg.path, output_path=settings.cache_dir/'fixtures'/'b.mp4', allowed_root=settings.cache_dir, duration_seconds=3.0)
conn = connect(settings.db_path); migrate(conn)
pid = create_project(conn, 'Bench')
aid = import_asset(conn, settings, pid, src)
asset = get_asset_for_project(conn, pid)
edl = {'schemaVersion':1,'projectId':pid,'assetId':aid,'sourceFingerprint':asset['fingerprint'],
       'clips':[{'id':'c1','sourceInMs':0,'sourceOutMs':1500,'score':None,'reasonCodes':['manual_restore']}],
       'output':{'width':320,'height':240,'fps':30}}
rev = commit_edl(conn, pid, edl, 'bench')
out = settings.workspace_dir/'exports'/'b.mp4'; out.parent.mkdir(parents=True, exist_ok=True)
t_import = time.perf_counter() - t0
t1 = time.perf_counter()
render_revision(conn, settings, pid, rev, '1080p30', out, overwrite=True)
t_render = time.perf_counter() - t1
path = Path(r'''$OutCsv''')
with path.open('w', newline='', encoding='utf-8') as f:
    w = csv.writer(f)
    w.writerow(['scenario','duration_s','import_s','analysis_s','render_s','notes'])
    w.writerow(['synthetic_3s', 3, round(t_import,3), '', round(t_render,3), 'A10_LONG=NOT_VERIFIED'])
print('BENCH_CSV', path)
print('synthetic_import_s', round(t_import,3), 'render_s', round(t_render,3))
conn.close()
"@
  if ($LASTEXITCODE -ne 0) { throw "short benchmark failed" }
  Write-Host "Wrote $OutCsv"
  exit 0
}

Write-Host "Long media benchmark is a manual founder gate for: $LongMediaPath"
Write-Host "Record analysis/export wall times in docs/metrics-template.csv — automated long runner not bundled."
Write-Host "A10 status remains NOT VERIFIED until you paste measured numbers into STATUS.md"
