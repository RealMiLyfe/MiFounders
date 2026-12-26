# Screen traceability register

This register converts the canonical 143 top-level division screen entries in Dropbox Paper, **MiFounders — Complete Screen Design & Visual Asset Buildout**, revision 39, Section 102, into a machine-readable implementation evidence tracker.

## Meaning of the initial state

Every row begins with `inventory_registered_traceability_pending`. That means the screen exists in the approved inventory, but this register has not yet proven its route, UI component, API contract, database ownership, permissions, responsive variants, acceptance tests, accessibility evidence, or security/privacy evidence. Blank fields are intentionally unknown, not assumed absent or implemented.

The 143 entries cover the twelve divisions: FHQ (9), VST (10), BLD (13), FIN (14), MKT (11), SGR (11), OPS (14), PPL (11), AIW (14), AUT (13), GOV (12), and ANA (11).

## Completion rules

1. Map each screen to its real route and component in the current assembled feature chain. Do not infer implementation from a navigation tile, design board, workflow definition, or similarly named API.
2. Link each user-visible action to the authoritative API and underlying tables/migrations. Reuse existing job, approval, finance, identity, audit, retention, and workspace services; flag overlaps instead of creating duplicates.
3. Record role/capability scope and negative authorization tests, including cross-workspace isolation and separation of duties.
4. Record loading, empty, success, validation, error, denied, stale, recovery, and destructive-confirmation states where applicable.
5. Record desktop, tablet, and mobile behavior, keyboard operation, focus management, accessible names, contrast, and screen-reader evidence.
6. Link automated test IDs and exact commit/CI evidence. A historical test run does not prove a later commit.
7. Change status only when the corresponding source and test evidence is attached. Suggested states: `inventory_registered_traceability_pending`, `mapped_not_implemented`, `implemented_untested`, `tested_with_gaps`, `accepted`, `blocked`, and `deferred_by_decision`.

## Source authority and limits

The Dropbox design inventory states that 143 top-level division screen entries are registered. It excludes global shell screens, cross-division shared components, nested detailed-specification subsections, and additional modal/drawer/state variants. Those must be tracked in separate shared-component and state-variant work items rather than silently counted as covered here.

This file is a baseline, not a completion claim. Do not mark a row accepted without route/component/API/data/permission/test/accessibility/security evidence and an exact-head CI record.