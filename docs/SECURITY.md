# Security baseline — v0.2 foundation preview

## Implemented
- PBKDF2-HMAC-SHA256 password hashes with unique random salts.
- Random opaque server-side session. Only a keyed HMAC-SHA256 fingerprint is stored in the sessions table. Session expires after 12 hours and logout revokes it.
- Browser session cookie is HttpOnly, host-only, SameSite=Lax, path `/`, and Secure when HTTPS is detected or `MIFOUNDERS_COOKIE_SECURE=true` is configured.
- Session-bound CSRF token is derived with HMAC and returned to the browser through JSON; state-changing cookie-authenticated API requests require the matching `X-CSRF-Token`. Exact Origin/Referer comparison when present and `Sec-Fetch-Site: cross-site` rejection are extra controls.
- Eight failed login attempts in a 15-minute window trigger a 15-minute lockout for the keyed email/IP fingerprint. Raw address/email values are not written to the throttle table. Error text does not reveal whether an account exists. Email API validation uses the email-validator library; reserved test domains are accepted only when both `MIFOUNDERS_ENV=development` (or `test`) and the explicit `MIFOUNDERS_ALLOW_TEST_EMAILS=true` opt-in are set. Production always rejects test-only domains even if the opt-in variable is mistakenly set.
- Server-side organization/workspace membership checks; owner/admin checks for workspace mutations; parameterized SQL; input validation; migration versions; audit records.
- Security headers, a restrictive same-origin CSP, and `Cache-Control: no-store` on API responses. No third-party script/font dependencies.
- Framework request-validation responses are reduced to `loc`, `msg`, and `type`; Pydantic `input` and `ctx` are omitted so passwords, emails, and other rejected values are not echoed in API error bodies.
- Cookie-authenticated state changes require CSRF plus same-origin checks. Behind a TLS-terminating proxy, the exact public HTTPS origin in validated operator configuration (`MIFOUNDERS_PUBLIC_BASE_URL`) is accepted; arbitrary forwarded headers are not trusted.
- Pending invitations are unique per organization and email. Migration 0012 revokes older duplicate rows and adds a partial unique expression index, so a concurrent duplicate create cannot create two pending invitations; the API maps that conflict to 409. The index is verified on SQLite and is **not** yet verified on PostgreSQL.
- Unhandled exceptions return a single generic JSON message with HTTP 500 and never include exception text, SQL or submitted values. The exception class is written to the server log only.
- UI edit controls follow the same role rules as the API: contacts, opportunities, businesses and projects show edit actions only to owner/admin; tasks allow member and above; viewers see no edit action. This is presentation only; the server remains the authority.
- Viewer-role members are rejected on every supported workspace mutation (tasks, task notes, dependencies, businesses, milestones, contacts, opportunities, projects, SOPs, invitations, workspace rename) with HTTP 403.

## Important limitations / before private beta
- Email verification and password-reset endpoints are implemented with hashed, one-time expiring tokens, generic reset responses and session revocation on password reset. The flows have automated SQLite/PostgreSQL tests, but SMTP delivery, real-world link handling, mail-provider abuse, account recovery operations, and browser UX have not been externally validated. Basic member listing, role changes and removal controls plus email-bound, expiring organization invitations are present in the current working tree. Invite acceptance requires authentication with the invited email and verified-email status; create/revoke/accept/decline events are audited. SMTP notices are optional and not delivered when transport is unconfigured. Ownership transfer and self-service leave remain absent. MFA, SSO and refresh-token rotation remain absent.
- Current working-tree PostgreSQL migrations/API suite has not been validated: this environment has no PostgreSQL server binaries or listener; Docker/Compose and sudo are unavailable. Migration 0012 uses a partial unique expression index that both engines support in principle, but only SQLite execution was observed. Historical PostgreSQL results predate the current migration/test expansion and are not evidence for this tree. No PostgreSQL RLS. Managed PostgreSQL, production TLS/proxy parameters and deployment are also unverified.
- One controlled Chromium smoke covers selected account, membership and invitation journeys; there is no cross-browser/mobile/accessibility matrix, independent security audit, penetration test, dependency monitoring, incident response, backup restore drill, or load test.
- No rate-limit proxy integration or multi-instance connection pool; current DB-level keyed throttling is shared when a shared DB is configured, but multi-worker concurrency and lock contention need live DB tests.
- Cookie Secure in auto mode relies on the ASGI request scheme. Behind a TLS-terminating proxy, set `MIFOUNDERS_COOKIE_SECURE=true` and `MIFOUNDERS_PUBLIC_BASE_URL` to the exact public HTTPS base URL; the latter supplies an explicit allowed Origin for CSRF checks and public action links. This app does not trust forwarded headers itself. Configure the proxy to strip/overwrite forwarded headers before any other component uses them.
- Opaque bearer auth is still accepted for server clients, but browser code uses cookies. Do not distribute long-lived bearer sessions.
- The unreleased `0.9.0-dev` working tree adds workspace-scoped versioned agent role specs, separate author/reviewer flow, an allow-listed capability catalog, boundary validation, and audited publish/deprecate/rollback. Requested capabilities and data scopes are descriptive proposals, not grants; no runtime identity, tool permissions, or agent execution path exists. It also adds tenant-scoped contacts/opportunities with audited owner/admin deletion (contact deletion preserves opportunities with a cleared link), task due dates/assignment and audited workspace task notes (viewers read-only), owner transfer/self-leave, browser session rotation/revoke-other-sessions, and a tenant-scoped JSON export including task notes. Agent instances can be paused, resumed, or retired as registry records only; retired instances cannot resume, and publishing a replacement pauses instances tied to the old version.
- An optional server-side, OpenAI-compatible planning gateway is implemented but disabled unless explicitly enabled/configured. It requires per-request objective-only consent, has bounded timeout/output and per-user/workspace quota, and supplies no records or tools. Tests mock transport; no provider call has been made. Provider processing terms, privacy notice, retention, production network controls, cost monitoring and model-level security remain review gates; see `AI_MODEL_GATEWAY.md`.
- The planning preview stores a short-lived user/workspace-bound draft (15 minutes), reads no workspace records, and requires explicit CSRF-protected confirmation before task persistence. Default mode calls no model; optional configured mode sends only the consented objective to the server-side gateway. Committed preview content is scrubbed from the preview row; resulting task records are retained as workspace data. Confirmed workflow plan rows are idempotent and cancellable, but are never dispatched.
- Workspace export is available to any workspace member, is marked `no-store`, and omits password/session/token hashes and provider credentials. It intentionally includes business, task, contact, opportunity, project, SOP version, approval, workflow and workspace audit records; treat the downloaded JSON as sensitive. Complete account/workspace deletion and retention controls are still not implemented.
- Planning-linked review records bind a canonical payload SHA-256, expire in 24 hours, reject self-approval, and cannot be approved after plan cancellation or payload-hash mismatch. Generic manually requested approvals remain non-authorizing records with no external effect. No tools, queue worker, retry engine, or side-effect adapter exists.
- No encrypted-at-rest database or credential vault. Do not store sensitive regulated information in this preview.

Production gate: validate SMTP and public-link configuration with a controlled mail environment; review reset/verification abuse controls and user recovery support; add MFA, finalize rate limits and secret rotation, verify secure cookie/proxy config, run backup+restore drills, review logs and threat model, scan dependencies, run browser and concurrency tests, and obtain an independent security assessment.

# Worker execution and audit security addendum

## Execution boundary
- Worker execution is opt-in via MIFOUNDERS_WORKER_ENABLED=true on the worker process only.
- Queue selection requires an approved job. Tool execution independently verifies the job is running, has an independent owner/admin approval, matches the agent instance's active specification version, and is within both the agent capability grant and central capability/tool allowlists.
- The initial tool surface is limited to deterministic division workflow draft preparation and creating one task inside the same workspace. There is no arbitrary shell, filesystem, HTTP, email, publishing, payment, CRM outreach, or permission-management tool.
- Tool arguments are strict allowlists and validated again at execution time. The worker never accepts a user-supplied worker identity.

## Idempotency and recovery
- Job idempotency keys are workspace scoped and cannot be reused with a different payload, agent, capability, or action.
- Task creation and its execution receipt are committed in one database transaction. A retry after a worker crash returns the receipt rather than creating a duplicate task.
- Worker leases expire; stale workers cannot complete/fail jobs. Recovery reschedules expired work with bounded exponential backoff and dead-letters after the configured three attempts.
- Operationally inspect failed jobs and audit events; do not automatically replay dead-lettered jobs without reviewing the failure and current approval.

## Audit integrity
- Lifecycle events include a per-job SHA-256 hash chain. The authenticated verification endpoint reports whether the event chain is internally consistent.
- The chain is tamper-evident, not immutable against a database owner who can rewrite every row. Before public beta, export audit events to a separately administered append-only/WORM store and test restore and retention.

## Deployment boundary
- Use PostgreSQL for multi-process API/worker staging. SQLite is development/test only.
- Run the API and worker as separate containers; never run the poller in a request handler/serverless function.
- Staging preflight requires HTTPS public origin, secure cookies, PostgreSQL, and a unique 48+ character application secret.
- Do not enable model provider credentials or external integrations in staging by default.
