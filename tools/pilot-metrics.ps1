# Validate and summarize anonymized pilot CSV for A11 / Phase 8 evidence review.
param(
  [Parameter(Mandatory = $true)][string]$CsvPath
)
$ErrorActionPreference = "Stop"
if (-not (Test-Path $CsvPath)) { throw "CSV not found: $CsvPath" }

$rows = @(Import-Csv -Path $CsvPath | Where-Object { $_.tester_id_anon -and $_.tester_id_anon.Trim() -ne "" })

function To-Bool([string]$v) {
  if (-not $v) { return $null }
  switch ($v.Trim().ToLowerInvariant()) {
    "true" { return $true }
    "false" { return $false }
    "1" { return $true }
    "0" { return $false }
    default { return $null }
  }
}

$n = $rows.Count
if ($n -eq 0) {
  Write-Host "PILOT_METRICS empty_rows=0"
  Write-Host "A11=NOT_VERIFIED (no tester rows yet)"
  exit 0
}

$exportOk = @($rows | ForEach-Object { To-Bool $_.export_ok } | Where-Object { $_ -eq $true }).Count
$p0 = @($rows | ForEach-Object { To-Bool $_.p0_defect } | Where-Object { $_ -eq $true }).Count
$scores = @($rows | ForEach-Object {
  if ($_.rough_cut_score_1_to_5 -match '^[1-5]$') { [int]$_.rough_cut_score_1_to_5 }
})
$median = $null
if ($scores.Count -gt 0) {
  $sorted = @($scores | Sort-Object)
  $mid = [int][math]::Floor(($sorted.Count - 1) / 2)
  if ($sorted.Count % 2 -eq 1) { $median = $sorted[$mid] }
  else { $median = ($sorted[$mid] + $sorted[$mid + 1]) / 2.0 }
}

$wtp = @($rows | ForEach-Object {
  if ($_.willing_to_pay_1_to_5 -match '^[1-5]$') { [int]$_.willing_to_pay_1_to_5 }
})
$wtpAvg = if ($wtp.Count) { [math]::Round(($wtp | Measure-Object -Average).Average, 2) } else { $null }

$exportRate = [math]::Round(100.0 * $exportOk / $n, 1)
$a11Export = ($n -ge 10 -and $exportOk -ge 8)
$a11Score = ($scores.Count -eq 0 -or ($median -ne $null -and $median -ge 3.5))
$a11P0 = ($p0 -eq 0)
$a11 = if ($n -ge 10 -and $a11Export -and $a11P0 -and $a11Score) { "PASS_DIRECTIONAL" } else { "NOT_VERIFIED" }

Write-Host "PILOT_METRICS testers=$n export_ok=$exportOk export_rate_pct=$exportRate p0=$p0 median_score=$median wtp_avg=$wtpAvg"
Write-Host "A11=$a11 (need >=10 testers, >=8 export_ok, 0 p0; median score>=3.5 when scored)"
if ($wtp.Count -eq 0) {
  Write-Host "PHASE8_WTP=NOT_VERIFIED (no willing_to_pay scores yet)"
} else {
  Write-Host "PHASE8_WTP_SIGNAL avg=$wtpAvg n=$($wtp.Count) (informational; live charges still require launch approval)"
}
