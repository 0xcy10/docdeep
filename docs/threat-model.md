# Threat Model

## Security Scope
DocDeep is a local scanner for suspicious documents. It helps with first-pass review, but it is not a replacement for enterprise AV/EDR controls.

## In Scope
- Document metadata, structure, and marker inspection.
- Macro/script indicator detection.
- IOC extraction from extracted text/findings.
- Local signature adapters (YARA, ClamAV).

## Out of Scope
- Guaranteed detection of all malware or zero-day exploits.
- Automated exploit detonation/sandboxing.
- Offensive payload generation or weaponization.

## Safety Principles
- Local-only processing.
- No automatic document opening/execution.
- Controlled upload file types.
- Explicit engine availability states.
- Clear communication of limitations.

## Residual Risks
- Evasion via obfuscation and parser differentials.
- False positives from heuristic markers.
- False negatives when optional engines are unavailable.
