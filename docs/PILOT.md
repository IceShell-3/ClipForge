# Private pilot checklist

Use owned gameplay / personal footage only. Do not upload tester media to third parties.

## Setup (tester)

1. Meet [SETUP.md](SETUP.md) prerequisites; run `.\tools\doctor.ps1` → PASS  
2. Confirm offline intent: disconnect optional after tools installed  
3. Note Windows version, GPU, free disk GB  

## Workflow

1. Create project → import MP4/MKV → run analysis (speech off unless model registered)  
2. Create draft → open editor → split / trim / remove / undo / redo  
3. Export 1080p30 to a path with spaces; confirm file plays; open export folder  
4. Cancel a long render once; confirm source unchanged and prior export (if any) intact  
5. Quit mid-job once; reopen; confirm job shows interrupted and sources untouched  

## Feedback (anonymized)

Fill one row in [metrics-template.csv](metrics-template.csv). No filenames, usernames, or transcript text. Optional `willing_to_pay_1_to_5` informs Phase 8 review only.

Roll up with:

```powershell
.\tools\pilot-metrics.ps1 -CsvPath .\docs\metrics-template.csv
```

See [PILOT_METRICS.md](PILOT_METRICS.md).

## Pass criteria (directional)

- Export completes without developer intervention  
- No source mutation  
- Rough-cut usefulness ≥ 3/5 subjective (optional)  
- Report any P0: data loss, crash loop, unexpected network  
