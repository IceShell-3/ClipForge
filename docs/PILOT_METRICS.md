# Pilot metrics guide (A11)

## How to collect

1. Each tester follows [PILOT.md](PILOT.md).
2. Append one anonymized row to `metrics-template.csv` (or a copy under `CLIPFORGE_WORKSPACE`).
3. Run:

```powershell
.\tools\pilot-metrics.ps1 -CsvPath .\docs\metrics-template.csv
```

## Fields

| Column | Meaning |
|---|---|
| `tester_id_anon` | Opaque id (`t01`…), never email |
| `export_ok` / `cancel_ok` / `source_unchanged` | `true`/`false` |
| `rough_cut_score_1_to_5` | Subjective usefulness |
| `repeat_session` | Came back for a second edit (`true`/`false`) |
| `willing_to_pay_1_to_5` | Optional WTP signal for Phase 8 review (blank OK) |
| `p0_defect` | `true` if data loss / crash loop / unexpected network |
| `notes_no_paths` | Free text **without** filenames, usernames, transcripts |

## Directional thresholds (master plan)

- Median `rough_cut_score_1_to_5` ≥ 3.5 (when scores present)
- ≥ 8/10 testers with `export_ok=true` without developer help
- Zero `p0_defect=true`

These are directional, not market proof. Phase 8 live charges stay blocked until founder launch approval after reviewing this file’s rollup.
