# RAG Methodology

## Overview

The Project Health Reporting Agent produces a **deterministic** RAG (Red/Amber/Green)
status for each project. AI is used only to convert unstructured comments into
structured, bounded signals - it never chooses the RAG color itself.

## Signals & Weights

| Signal | Max Weight | What it measures |
|---|---|---|
| Schedule Risk | 0.25 | Task-level `Schedule Health` (Red/Yellow %) and average schedule variance, blended with the project-level `Schedule Health` / `At Risk` fields from the Summary sheet |
| Milestone Risk | 0.15 | % of milestone-flagged tasks overdue or flagged red/yellow |
| Blocker/Dependency Risk | 0.20 | Count of blockers and dependency risks extracted from comments, plus urgency |
| Task Health Risk | 0.15 | % of tasks flagged at-risk/on-hold, task-level RAG Red/Yellow, blended with the Summary sheet's qualitative `At Risk` level |
| Critical Task Risk | 0.10 | % of `Critical` tasks incomplete or unhealthy |
| Stakeholder Sentiment Risk | 0.15 | AI-derived sentiment score (0-100) from status comments |
| Budget Risk | 0.10 | Only active when real budget/cost data exists in the source file. **Never fabricated** - both source workbooks contain no budget columns, so this signal is reported `available: false` in every run. |

## Scoring Formula (Active-Weight Normalization)

Each signal produces a `score` (0-100, higher = riskier) only when real data
supports it (`available: true`). The final risk score only considers
available signals:

```
final_risk = sum(score * weight for available signals) / sum(weight for available signals)
```

This means a project with, say, no budget data and no milestones is scored
entirely on the signals that *do* have evidence, rather than being penalized
for data it never had.

## RAG Thresholds

| Risk Score | Status |
|---|---|
| 0 - 30 | GREEN |
| > 30 - 60 | AMBER |
| > 60 - 100 | RED |

## Missing-Data Handling

- Excel error tokens (`#UNPARSEABLE`, `#REF!`, `#N/A`, etc.) and blank cells
  are treated as missing, never as zero or a guessed value.
- Percentages, booleans, and dates are normalized from many raw formats
  (`0.71`, `71`, `"71%"`; `Yes/No`, `Y/N`, `TRUE/FALSE`, `1/0`; multiple date
  formats) with parsing failures logged as warnings, not crashes.
- If a signal has no usable data anywhere in the workbook, it is marked
  `available: false` and excluded from the weighted average entirely -
  never assigned a default score.
- Budget/cost figures are never invented; if a workbook doesn't have real
  budget data, that signal simply doesn't count towards the score.

## Confidence Score

A second, independent 0-100 score reflects how much to trust the RAG result:

```
confidence = 100 * (
    0.45 * (available_signals / total_signals)
  + 0.35 * row_completeness_ratio   (key fields populated across all tasks)
  + 0.20 * parse_quality_ratio      (1 - error/unparseable cell ratio)
)
```

A GREEN or AMBER result with low confidence should be treated as
"data is too thin to be sure" rather than "the project is healthy."

## Assumptions

- The first non-Summary/Comments sheet in a workbook is treated as the main
  task/plan sheet.
- A row is considered a "milestone" if its `Phase/Milestone` column is
  populated with any non-blank label (these sheets don't use a dedicated
  boolean milestone flag).
- Where a Variance and Variance2 column both exist, the first-encountered
  column wins the `schedule_variance` canonical field; the second is logged
  as an unmapped/duplicate alias rather than silently overwriting the first.
- Duplicate task rows (identical name/status/dates) are flagged in the data
  quality report but retained in the analysis, since project plans
  frequently contain intentional repeated sub-tasks.
