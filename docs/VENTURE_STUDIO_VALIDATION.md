# Venture Studio — Validation, Experiments and Stage Gates

## Workspace flow
Venture Studio extends the existing business record and validation assessment. It does not create a second venture registry.

1. Record the customer problem, target customer, proposed solution, value proposition, alternatives, evidence summary, assumptions and risks.
2. Design experiments with a hypothesis, method, success criteria, owner and due date.
3. Record the result and outcome after the team performs the experiment.
4. Request an internal business-stage transition with a written rationale.
5. A separate workspace owner/admin reviews the linked approval. The requester cannot approve their own request.

## Stage transitions
- Idea → Validating or Paused
- Validating → Building or Paused
- Building → Launched or Paused
- Paused → Validating or Building
- Launched → no further transition in this workflow

The transition updates only the internal business stage after approval. It does not authorize spending, public launch, external outreach, hiring, or operational execution.

## Evidence and controls
- Evidence is entered by the workspace team and is not independently verified.
- Pending stage-gate review locks the associated assessment and experiments.
- Experiment updates and stage-gate requests are audited.
- Experiments and stage-gate history are included in workspace exports.
- Owner/admin access is required to create and update experiment records.

## Boundaries
This is a planning and evidence workspace, not market research, a financial forecast, investment advice, legal certification, or an automated launch decision. Do not put sensitive personal information in free-text fields.

## Structured evidence register and stage-gate acceptance

Venture Studio now supports structured evidence records linked to a validation assessment and, optionally, an experiment. Evidence metadata includes title, type, source name/reference/URL, observed date, optional SHA-256 checksum, summary, and provenance fields for capture method, source owner, consent/lawful basis, and handling notes. The current workflow stores source references and metadata; it does not upload or host evidence files.

Evidence moves through **draft → pending review → accepted / rejected / changes requested**. Neither the evidence author nor submitter can review the record. A reviewer must be a different workspace owner/admin. Draft and changes-requested records can be edited; accepted and rejected records are locked. Corrections to accepted evidence are recorded as a new evidence item rather than silently rewriting the accepted record.

Every creation, edit, submission, and review decision appends a workspace-scoped event containing actor, transition, reason, details, previous event hash, and event hash. The hash chain makes later changes to the stored trail detectable; it is not a substitute for independent database/backup controls. Workspace exports include the evidence register, event trail, provenance, checksums, and the evidence IDs attached to stage-gate requests.

Stage-gate requests preserve the exact accepted evidence IDs used for the decision. Requests to move a venture into **building** or **launched** require at least one independently accepted evidence record linked to an experiment with a validated outcome. Evidence records cannot be edited or reviewed while a stage-gate decision is pending, preserving the submitted decision snapshot. Transitions into validation may still be requested before evidence is accepted.

This is a controlled metadata/provenance workflow. It does not independently authenticate the source, verify a claim, determine legal consent, or guarantee the truth of evidence. Teams remain responsible for lawful collection, source integrity, and reviewer judgment.
