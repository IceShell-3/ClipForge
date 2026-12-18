# Phase 4 host smoke: worker methods used by the desktop UI + optional binary launch.
# Mirrors apps/desktop commands (doctor → create → grant → import → analysis).
$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $PSScriptRoot
Set-Location $repo

$py = Join-Path $repo "engine\.venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
  throw "Engine venv missing. Run .\tools\bootstrap.ps1"
}

Write-Host "== worker UI-equivalent smoke =="
& $py -c @"
from pathlib import Path
import json, tempfile
from clipforge.config import EngineSettings
from clipforge.media.ffmpeg import detect_binary
from clipforge.media.fixtures import write_synthetic_color_clip
from clipforge.worker import WorkerSession

ffmpeg = detect_binary('', 'ffmpeg')
assert ffmpeg.available and ffmpeg.path, 'ffmpeg missing'
tmp = Path(tempfile.mkdtemp(prefix='clipforge-p4-smoke-'))
settings = EngineSettings(cache_dir=tmp / 'c', workspace_dir=tmp / 'w')
settings.ensure_directories()
fixture = write_synthetic_color_clip(
    ffmpeg_path=ffmpeg.path,
    output_path=settings.cache_dir / 'fixtures' / 'p4-ui.mp4',
    allowed_root=settings.cache_dir,
    duration_seconds=2.0,
)
session = WorkerSession(settings)
events = []

def call(method, params, rid='1'):
    msg = session.handle({'v': 1, 'id': rid, 'method': method, 'params': params}, events.append)
    assert msg.get('ok') is True, msg
    return msg['result']

doctor = call('system.doctor', {}, 'd')
assert doctor.get('ffmpeg', {}).get('available') is True, doctor
proj = call('project.create', {'name': 'Phase4 Smoke'}, 'p')
pid = proj['projectId']
grant = call('grant.readFile', {'path': str(fixture)}, 'g')
imp = call('asset.import', {'projectId': pid, 'readGrantId': grant['readGrantId']}, 'i')
assert imp.get('assetId'), imp
analysis = call('analysis.start', {'projectId': pid, 'speech': False}, 'a')
assert analysis.get('runId'), analysis
assert analysis.get('status') == 'complete', analysis
session.close()
print('SMOKE_OK', json.dumps({
    'projectId': pid,
    'assetId': imp['assetId'],
    'runId': analysis['runId'],
    'cached': analysis.get('cached'),
}))
"@
if ($LASTEXITCODE -ne 0) { throw "Worker smoke failed" }

$exe = $null
if ($env:CARGO_TARGET_DIR) {
  $c = Join-Path $env:CARGO_TARGET_DIR "debug\clipforge-desktop.exe"
  if (Test-Path $c) { $exe = $c }
}
if (-not $exe) {
  $c = Join-Path $repo "apps\desktop\src-tauri\target\debug\clipforge-desktop.exe"
  if (Test-Path $c) { $exe = $c }
}
if (-not $exe) {
  $hit = Get-ChildItem -Path "$env:LOCALAPPDATA\Temp\cursor-sandbox-cache" -Recurse -Filter "clipforge-desktop.exe" -ErrorAction SilentlyContinue |
    Sort-Object LastWriteTime -Descending |
    Select-Object -First 1
  if ($hit) { $exe = $hit.FullName }
}

if (-not $exe) {
  Write-Warning "clipforge-desktop.exe not found; skip binary launch."
  Write-Host "PHASE4_SMOKE_PARTIAL worker=PASS binary=SKIP"
  exit 0
}

Write-Host "== launch binary briefly: $exe =="
$proc = Start-Process -FilePath $exe -PassThru -WindowStyle Normal
Start-Sleep -Seconds 6
if ($proc.HasExited) {
  throw "Desktop host exited early with code $($proc.ExitCode)"
}
Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue
try { Wait-Process -Id $proc.Id -TimeoutSec 5 -ErrorAction SilentlyContinue } catch {}
Write-Host "PHASE4_SMOKE_OK worker=PASS binary=PASS path=$exe"
