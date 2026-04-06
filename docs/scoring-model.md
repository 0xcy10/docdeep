# Scoring Model

## Goals
- Keep scoring explainable and defensible.
- Weigh strong active malicious evidence much higher than generic weak signals.
- Prevent weak-signal pileups from reaching critical severity alone.

## Category Buckets
- Active content indicators
- Embedded object/executable indicators
- Macro/script suspicion
- External communication indicators
- Obfuscation/entropy anomalies
- Signature engine hits
- Structural mismatch/corruption
- Known bad detections

Each category has a cap to prevent runaway additive effects.

## Reasoning
- Findings are mapped into one category bucket.
- Severity adjusts contribution multipliers.
- Each meaningful finding contributes a human-readable reason.
- Weak-only damping applies when only low-quality categories are present.

## Output
The model outputs:
- `score` (0-100)
- `verdict` (`clean`, `low_risk`, `suspicious`, `high_risk`, `critical`)
- `confidence` (`low`, `medium`, `high`)
- `reasons`
- `score_breakdown`

## Confidence Rules
Confidence is evidence-quality driven:
- High: multiple strong categories and high evidence quality.
- Medium: moderate evidence quality.
- Low: sparse/weak evidence.
