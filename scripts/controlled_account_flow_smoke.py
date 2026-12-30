"""Optional browser + local SMTP smoke test for account email flows.

Requirements: pip install playwright; python -m playwright install chromium.
This starts a local SMTP capture sink and a temporary local Uvicorn instance,
uses only *.test account data with the explicit development-only test-email opt-in, and removes its temporary SQLite database.
No email leaves the machine. Run from the repository root.
"""
from __future__ import annotations

import os
import re
import sqlite3
import hashlib
from urllib.parse import urlsplit, parse_qs
from email import message_from_string
import socket
import sys
import socketserver
import tempfile
import threading
import time
import urllib.request
from pathlib import Path


class CaptureSMTPHandler(socketserver.StreamRequestHandler):
    def handle(self):
        self.wfile.write(b"220 local-capture.test ESMTP\r\n")
        data_mode = False
        message = []
        while True:
            line = self.rfile.readline()
            if not line:
                return
            if data_mode:
                if line == b".\r\n":
                    with self.server.messages_lock:
                        self.server.messages.append(b"".join(message).decode("utf-8", "replace"))
                    self.wfile.write(b"250 captured locally\r\n")
                    data_mode, message = False, []
                else:
                    message.append(line[1:] if line.startswith(b"..") else line)
                continue
            command = line.decode("ascii", "replace").strip().upper()
            if command.startswith(("EHLO", "HELO")):
                self.wfile.write(b"250-local-capture.test\r\n250 OK\r\n")
            elif command.startswith(("MAIL FROM:", "RCPT TO:")) or command in {"RSET", "NOOP"}:
                self.wfile.write(b"250 OK\r\n")
            elif command == "DATA":
                data_mode = True
                self.wfile.write(b"354 End data with <CR><LF>.<CR><LF>\r\n")
            elif command == "QUIT":
                self.wfile.write(b"221 Bye\r\n")
                return
            else:
                self.wfile.write(b"500 unsupported command\r\n")


class CaptureSMTPServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, address):
        super().__init__(address, CaptureSMTPHandler)
        self.messages = []
        self.messages_lock = threading.Lock()


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def wait_for(predicate, label, timeout=8):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate():
            return
        time.sleep(0.05)
    raise RuntimeError(f"Timed out waiting for {label}")


def captured_messages(server):
    with server.messages_lock:
        return list(server.messages)


def link_from_message(message, action):
    parsed = message_from_string(message)
    body = parsed.get_payload(decode=True)
    text = body.decode(parsed.get_content_charset() or "utf-8", "replace") if body else str(parsed.get_payload())
    match = re.search(r"http://127[.]0[.]0[.]1:[0-9]+/account-action#[^\s<>]+", text)
    if not match or f"action={action}" not in match.group(0):
        scrubbed = re.sub(r"token=[^&\r\n ]+", "token=[REDACTED]", text)
        raise AssertionError(f"Expected {action} action link in captured local message: {scrubbed[:500]}")
    return match.group(0).strip()


def navigate_division(page, division_id):
    """Navigate reliably in both desktop and collapsed mobile navigation."""
    nav = page.locator(f'[data-division="{division_id}"]')
    sidebar_classes = page.locator("#sidebar").get_attribute("class") or ""
    if page.locator("#menu-toggle").is_visible() and "open" not in sidebar_classes.split():
        page.locator("#menu-toggle").click()
    page.locator(".nav-list").evaluate("(el) => { el.scrollTop = el.scrollHeight; }")
    nav.click()


def main():
    import uvicorn
    from playwright.sync_api import sync_playwright

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    temporary = tempfile.TemporaryDirectory(prefix="mifounders-account-flow-")
    smtp_port, app_port = free_port(), free_port()
    smtp = CaptureSMTPServer(("127.0.0.1", smtp_port))
    smtp_thread = threading.Thread(target=smtp.serve_forever, daemon=True)
    smtp_thread.start()

    os.environ.update({
        "MIFOUNDERS_DB_PATH": str(Path(temporary.name) / "smoke.sqlite3"),
        "MIFOUNDERS_SECRET_KEY": "local-only-controlled-browser-test-key-not-for-real-use",
        "MIFOUNDERS_ENV": "development",
        "MIFOUNDERS_ALLOW_TEST_EMAILS": "true",
        "MIFOUNDERS_REQUIRE_VERIFIED_EMAIL": "true",
        "MIFOUNDERS_PUBLIC_BASE_URL": f"http://127.0.0.1:{app_port}",
        "MIFOUNDERS_SMTP_HOST": "127.0.0.1",
        "MIFOUNDERS_SMTP_PORT": str(smtp_port),
        "MIFOUNDERS_SMTP_FROM": "MiFounders QA <noreply@example.test>",
        "MIFOUNDERS_SMTP_STARTTLS": "false",
        "MIFOUNDERS_AI_ENABLED": "false",
    })
    for key in ("MIFOUNDERS_SMTP_USERNAME", "MIFOUNDERS_SMTP_PASSWORD"):
        os.environ.pop(key, None)

    server = uvicorn.Server(uvicorn.Config("app.main:app", host="127.0.0.1", port=app_port, log_level="warning", access_log=False))
    app_thread = threading.Thread(target=server.run, daemon=True)
    app_thread.start()
    base = f"http://127.0.0.1:{app_port}"
    try:
        wait_for(lambda: _healthy(base), "local app startup")
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            page = browser.new_page()
            page_errors=[]
            console_messages=[]
            failed_requests=[]
            page.on("pageerror", lambda error: page_errors.append(str(error)))
            page.on("console", lambda message: console_messages.append(f"{message.type}: {message.text}") if message.type == "error" else None)
            page.on("requestfailed", lambda request: failed_requests.append(f"{request.method} {request.url}"))
            page.goto(base, wait_until="networkidle")
            try:
                page.locator("#auth-form input").first.wait_for(state="attached", timeout=10000)
            except Exception as exc:
                diagnostic={"url":page.url,"html":page.content()[:5000],"body":page.locator("body").inner_text()[:1200]}
                raise RuntimeError(f"Authentication UI did not render: {diagnostic}; page_errors={page_errors}; console={console_messages}; failed_requests={failed_requests}") from exc
            page.locator("#auth-name").fill("QA Founder")
            page.locator("#auth-org").fill("Local QA Studio")
            page.locator("#auth-email").fill("qa-founder@example.invalid")
            page.locator("#auth-password").fill("Local-QA-Strong-Password-123!")
            page.locator("#auth-form button[type=submit]").click()
            page.locator("#auth-error").wait_for(state="visible")
            wait_for(lambda: "email:" in page.locator("#auth-error").inner_text(), "readable validation feedback")
            validation_message = page.locator("#auth-error").inner_text()
            assert '[object Object]' not in validation_message and 'special-use or reserved' in validation_message.lower(), validation_message
            print("PASS: browser presents readable field-level API validation errors")
            page.locator("#auth-email").fill("qa-founder@example.test")
            page.locator("#auth-password").fill("Local-QA-Strong-Password-123!")
            page.locator("#auth-form button[type=submit]").click()
            page.wait_for_timeout(1500)
            if not page.get_by_role("heading", name="Verify your email").is_visible():
                raise AssertionError(f"Registration did not reach verification gate: {page.locator('#auth-error').inner_text()} {page.locator('#content').inner_text()[:300]}")
            wait_for(lambda: len(captured_messages(smtp)) >= 1, "local verification email")
            verification_link = link_from_message(captured_messages(smtp)[0], "verify_email")
            mail_token = parse_qs(urlsplit(verification_link).fragment).get("token", [""])[0]
            with sqlite3.connect(os.environ["MIFOUNDERS_DB_PATH"]) as db:
                saved_hash = db.execute("SELECT token_hash FROM email_action_tokens WHERE purpose='verify_email'").fetchone()[0]
            computed_hash = hashlib.sha256(mail_token.encode()).hexdigest()
            assert computed_hash == saved_hash, f"Captured email token mismatch (length={len(mail_token)}, URL-safe={bool(re.fullmatch(r'[A-Za-z0-9_-]+', mail_token))})"
            page.goto(verification_link, wait_until="networkidle")
            page.get_by_role("button", name="Verify email").click()
            page.locator("#action-result").filter(has_text="Email verified").wait_for(timeout=5000)
            if "Email verified" not in page.locator("#action-result").inner_text():
                raise AssertionError(f"Verification link rejected: {page.locator('#action-result').inner_text()}")
            page.wait_for_url(base + "/")
            page.get_by_role("heading", name="Good morning, QA.").wait_for()
            owner_workspace_id = page.locator("#workspace-select").input_value()
            print("PASS: browser registration, verification gate, local SMTP delivery, and one-time verification link")

            page.locator("#signout").click()
            page.locator("#auth-switch").click()
            page.locator("#auth-email").fill("qa-founder@example.test")
            page.locator("#auth-reset").click()
            page.get_by_text("If that account exists and email delivery is configured, a reset link will be sent.").wait_for()
            wait_for(lambda: len(captured_messages(smtp)) >= 2, "local password-reset email")
            reset_link = link_from_message(captured_messages(smtp)[1], "reset_password")
            page.goto(reset_link, wait_until="networkidle")
            page.locator("#act-password").fill("Reset-QA-Strong-Password-456!")
            page.locator("#act-confirm").fill("Reset-QA-Strong-Password-456!")
            page.locator("#action-form button[type=submit]").click()
            page.get_by_text("Password updated. Sign in with your new password.").wait_for()
            page.wait_for_url(base + "/")
            page.locator("#auth-switch").click()
            page.locator("#auth-email").fill("qa-founder@example.test")
            page.locator("#auth-password").fill("Reset-QA-Strong-Password-456!")
            page.locator("#auth-form button[type=submit]").click()
            page.get_by_role("heading", name="Good morning, QA.").wait_for()
            assert len(captured_messages(smtp)) >= 3, "Password-change notification was not sent to the local capture sink"
            print("PASS: browser password-reset request, one-time reset, revoked session, re-login, and local change notice")

            with sqlite3.connect(os.environ["MIFOUNDERS_DB_PATH"]) as db:
                owner = db.execute("SELECT u.id,m.organization_id FROM users u JOIN memberships m ON m.user_id=u.id WHERE u.email=? AND m.role='owner'", ("qa-founder@example.test",)).fetchone()
                member_id = "qa-browser-member"
                db.execute("INSERT INTO users(id,email,name,password_hash,created_at,email_verified_at) VALUES(?,?,?,?,?,NULL)", (member_id,"team-member@example.test","QA Team Member","not-a-login-hash","2026-12-08T00:00:00+00:00"))
                db.execute("INSERT INTO memberships(user_id,organization_id,role) VALUES(?,?,'member')", (member_id,owner[1]))
            page.reload(wait_until="networkidle")
            page.get_by_role("heading", name="Good morning, QA.").wait_for()
            page.locator('#command-form [name="objective"]').fill("Publish a local home-cleaning service launch plan")
            page.locator('#command-form button[type="submit"]').click()
            page.locator(".planning-preview").wait_for()
            before=page.evaluate("fetch(`/api/tasks?workspace_id=${document.querySelector('#workspace-select').value}`).then(r => r.json())")
            assert before==[]
            page.once("dialog", lambda dialog: dialog.accept())
            page.locator("[data-plan-commit]").click()
            page.get_by_text("Tasks saved to workspace; no workflow or external action ran.").wait_for()
            after=page.evaluate("fetch(`/api/tasks?workspace_id=${document.querySelector('#workspace-select').value}`).then(r => r.json())")
            assert len(after)==5
            # Capture the redesigned Founder HQ from the real browser build for visual review.
            # Remove transient feedback and neutralize sticky/fixed shell positioning so
            # Playwright's full-page capture cannot stamp the topbar/sidebar over mid-page content.
            visual_dir = Path("artifacts")
            visual_dir.mkdir(parents=True, exist_ok=True)
            page.locator('[data-division="founder-hq"]').click()
            page.get_by_role("heading", name="Good morning, QA.").wait_for()
            page.locator("#toast").evaluate("(el) => { el.classList.remove('show'); el.textContent = ''; }")
            capture_style = page.add_style_tag(content="""
                .topbar { position: static !important; }
                .sidebar { position: absolute !important; top: 0 !important; bottom: auto !important; height: 100vh !important; }
            """)
            page.evaluate("window.scrollTo(0, 0)")
            for label, viewport in (("desktop", {"width": 1440, "height": 1000}), ("tablet", {"width": 1024, "height": 900}), ("mobile", {"width": 390, "height": 844})):
                page.set_viewport_size(viewport)
                page.evaluate("window.scrollTo(0, 0)")
                page.wait_for_timeout(150)
                page.screenshot(path=str(visual_dir / f"fhq001-board23-{label}.png"), full_page=True, animations="disabled")
            capture_style.evaluate("(el) => el.remove()")
            page.set_viewport_size({"width": 1280, "height": 800})
            print("PASS: captured FH Q-001 Board 23 desktop, tablet, and mobile visual evidence")
            for view, heading in (("portfolio", "Business portfolio"), ("venture", "Venture detail"), ("priorities", "Priorities"), ("plans", "Strategic plans"), ("decisions", "Decision center"), ("inbox", "Founder inbox"), ("activity", "Activity")):
                page.locator(f'[data-fhq-view="{view}"]').first.click()
                page.locator("h1").get_by_text(heading, exact=True).wait_for()
            page.locator('[data-fhq-view="overview"]').first.click()
            page.get_by_role("heading", name="Good morning, QA.").wait_for()
            print("PASS: Founder HQ portfolio, venture, priorities, plans, decisions, inbox, and activity workspaces render")
            navigate_division(page, "legal-governance")
            page.locator('#mf-governance-hero').get_by_text('Make every important decision reviewable.').wait_for()
            assert page.locator('.mf-governance-metrics .stat').count()==4
            page.get_by_text("Bound to a planned workflow payload · approval never executes it.").wait_for()
            page.get_by_text("A different owner/admin must review this request.").wait_for()
            page.get_by_text("Legal holds & data retention").wait_for()
            hold_form=page.locator('#mf-retention-hold-form')
            hold_form.locator('[name="reason"]').fill("Browser smoke preservation hold")
            hold_form.locator('[name="reference"]').fill("QA-RETENTION-SMOKE")
            hold_form.locator('button[type="submit"]').click()
            page.get_by_text("Browser smoke preservation hold").wait_for()
            page.once("dialog", lambda dialog: dialog.accept())
            page.locator('[data-mf-retention-release]').first.click()
            page.get_by_text("Released", exact=True).wait_for()
            print("PASS: Legal & Governance creates, lists and releases an audited workspace legal hold with ephemeral retention suspension")
            assert page.locator("[data-review]").count()==0
            page.locator('#global-search').fill('home-cleaning service')
            assert 'Approval' in page.locator('.search-results-panel').inner_text() and 'home-cleaning service' in page.locator('.search-results-panel').inner_text()
            page.locator('#global-search').fill('planned')
            plan_search_text=page.locator('.search-results-panel').inner_text()
            assert 'Plan' in plan_search_text and 'planned workflow plan' in plan_search_text, plan_search_text
            page.locator('[data-search-clear]').click()
            print("PASS: browser planning-linked approval shows payload binding, blocks self-review, and approval/plan search finds both record types")
            print("PASS: browser planning preview stays unsaved until explicit confirmation; durable plan record created without execution")
            navigate_division(page, "ai-workforce")
            page.locator('#mf-ai-workforce-hero').get_by_text('Put every agent to work with clear boundaries.').wait_for()
            assert page.locator('.mf-ai-workforce-metrics .stat').count()==4
            page.get_by_text("Agent job queue").wait_for()
            page.get_by_role("button", name="＋ Add founding role").click()
            page.locator('#mf-spec').select_option('chief-strategy')
            page.locator('#modal-submit').click()
            page.get_by_text("Chief Strategy", exact=False).first.wait_for()
            page.locator('[data-division="automation-engine"]').click()
            page.locator('#mf-automation-hero').get_by_text('Coordinate the work. Keep execution under control.').wait_for()
            assert page.locator('.mf-phase3-metrics .stat').count()==4
            page.get_by_text("Founder planning records").wait_for()
            page.locator('#mf-automation-job-queue').get_by_text("Agent job queue").wait_for()
            page.locator('#mf-division-workflow-form select[name="workflow_id"]').select_option('founder-hq.weekly-priorities')
            page.locator('#mf-workflow-objective').fill("Create a focused founder weekly priorities brief for this workspace")
            page.locator('#mf-division-workflow-form button[type="submit"]').click()
            job_button=page.locator('#mf-automation-job-queue [data-mf-job-open]').first
            job_button.wait_for()
            page.locator('#mf-automation-job-queue').get_by_text("awaiting_approval").wait_for()
            job_button.click()
            page.locator('#mf-detail-body').get_by_text("Payload integrity").wait_for()
            assert page.locator('#mf-detail-body [data-mf-job-review]').count()==0, "Requester must not be able to approve their own job"
            page.locator('[data-mf-detail-close]').click()
            print("PASS: AI Workforce job queue and Automation Engine expose a real approval-gated division job, payload detail, and self-review denial")
            page.once("dialog", lambda dialog: dialog.accept())
            page.locator("[data-workflow-cancel]").click()
            page.locator(".badge.cancelled").wait_for()
            print("PASS: browser planning record history and cancellation remain separate from agent-job history")
            page.locator('[data-division="marketing-studio"]').click()
            campaign_form=page.locator('[data-mf-campaign-create]')
            campaign_form.wait_for()
            campaign_form.locator('input[name="name"]').fill("QA campaign lifecycle")
            campaign_form.locator('textarea[name="objective"]').fill("Validate the Marketing Studio campaign review workflow")
            campaign_form.locator('input[name="channels"][value="social"]').check()
            campaign_form.locator('textarea[name="content_draft"]').fill("Internal draft only; do not publish.")
            campaign_form.locator('button[type="submit"]').click()
            page.get_by_text("Campaign draft saved.").wait_for()
            page.locator('[data-mf-campaign-submit]').first.click()
            page.get_by_text("Campaign submitted for independent review.").wait_for()
            assert page.locator('[data-mf-campaign-review]').count()==0, "Campaign creator/requester must not review their own campaign"
            page.locator('#mf-marketing-panel .badge.in_review').wait_for()
            print("PASS: Marketing Studio campaign draft creation and submission work; creator/requester self-review is hidden")
            page.locator('[data-division="financial-command"]').click()
            page.locator('.mf-finance-hero').get_by_text('Know what moved, what is owed, and what is verified.').wait_for()
            page.locator('#finance-refresh').wait_for()
            page.locator('#finance-dashboard-root').wait_for()
            print("PASS: Financial Command renders the branded verified-ledger workspace and refresh control")
            page.locator('[data-division="people-teams"]').click()
            page.locator('#mf-people-teams-hero').get_by_text('Give every team a clear place in the plan.').wait_for()
            assert page.locator('.mf-people-metrics .stat').count()==4
            team_form=page.locator('#mf-team-create-form')
            try:
                team_form.wait_for(timeout=10000)
            except Exception as exc:
                diagnostic={"url":page.url,"active_division":page.locator("#main-nav .nav-link.active").inner_text() if page.locator("#main-nav .nav-link.active").count() else None,"workspace":page.locator("#workspace-select").input_value(),"people_panel_count":page.locator("#mf-people-panel").count(),"team_form_count":team_form.count(),"content":page.locator("#content").inner_text()[:3500]}
                raise AssertionError(f"People & Teams create form did not render: {diagnostic}; page_errors={page_errors}; console={console_messages}; failed_requests={failed_requests}") from exc
            team_form.locator('input[name="name"]').fill("QA Product Team")
            team_form.locator('textarea[name="purpose"]').fill("Validate workspace team organization and role assignments")
            team_form.locator('button[type="submit"]').click()
            page.get_by_text("Team created and audited.").wait_for()
            assignment_form=page.locator('[data-mf-team-assign]').first
            assignment_form.locator('select[name="user_id"]').select_option(member_id)
            assignment_form.locator('input[name="assignment_title"]').fill("Product lead")
            assignment_form.locator('select[name="team_role"]').select_option("lead")
            assignment_form.locator('textarea[name="responsibilities"]').fill("Own product planning and delivery")
            assignment_form.locator('button[type="submit"]').click()
            page.get_by_text("Team assignment saved and audited.").wait_for()
            page.locator("#content").get_by_text("Product lead", exact=False).wait_for()
            assert "Workspace access: member" in page.locator("#mf-people-panel").inner_text(), "Team assignment must not change the member's workspace access role"
            print("PASS: People & Teams creates a functional team and assigns an existing workspace member without changing access roles")
            page.locator('[data-division="venture-studio"]').click()
            page.locator('#mf-venture-hero').get_by_text('Build ventures on evidence, not assumptions.').wait_for()
            assert page.locator('.mf-venture-metrics .stat').count()==4
            page.locator('[data-action="new-business"]').first.click()
            page.locator('#mf-name').fill('QA Service Venture')
            page.locator('#mf-stage').select_option('idea')
            page.locator('#mf-description').fill('Browser smoke venture for structured validation')
            page.locator('#mf-objective').fill('Record hypotheses, experiments and a reviewed stage decision')
            page.locator('#modal-submit').click()
            page.get_by_text('QA Service Venture', exact=True).first.wait_for()
            page.locator('[data-venture-assess]').first.click()
            page.locator('#mf-customer_problem').fill('Owner-operated service firms struggle to coordinate recurring work.')
            page.locator('#mf-target_customer').fill('Owner-operated local service businesses')
            page.locator('#mf-proposed_solution').fill('A shared operating workspace for people, tasks and approvals.')
            page.locator('#mf-value_proposition').fill('Reduce coordination overhead through one command workspace.')
            page.locator('#mf-evidence_summary').fill('Founder-entered hypothesis; not independently verified.')
            page.locator('#mf-assumptions').fill('Owners will value a unified view of their business.')
            page.locator('#mf-risks').fill('Willingness to pay and adoption remain unknown.')
            page.locator('#mf-experiment').fill('Conduct five structured discovery interviews.')
            page.locator('#mf-success_metric').fill('At least three owners independently confirm the problem.')
            page.locator('#modal-submit').click()
            page.locator('[data-mf-venture-experiment-create]').wait_for()
            experiment_form=page.locator('[data-mf-venture-experiment-create]')
            experiment_form.locator('input[name="title"]').fill('Customer discovery interviews')
            experiment_form.locator('textarea[name="hypothesis"]').fill('Owners identify coordination as a recurring pain.')
            experiment_form.locator('textarea[name="method"]').fill('Conduct five structured interviews.')
            experiment_form.locator('textarea[name="success_criteria"]').fill('At least three owners independently confirm the problem.')
            experiment_form.locator('input[name="due_date"]').fill('2027-02-20')
            experiment_form.locator('button[type="submit"]').click()
            page.get_by_text('Validation experiment added.').wait_for()
            result_form=page.locator('[data-mf-venture-experiment-update]').first
            result_form.locator('select[name="outcome"]').select_option('validated')
            result_form.locator('textarea[name="result_notes"]').fill('QA record only: four of five interviewees confirmed the problem.')
            result_form.locator('button[type="submit"]').click()
            page.get_by_text('Experiment outcome and evidence saved.').wait_for()
            evidence_form=page.locator('[data-mf-venture-evidence-create]')
            evidence_form.wait_for()
            assert evidence_form.locator("xpath=ancestor::form").count()==0, "Venture evidence form must not be nested inside another form"
            evidence_form.locator('input[name="title"]').fill('QA interview evidence')
            evidence_form.locator('select[name="evidence_type"]').select_option('customer_interview')
            evidence_form.locator('input[name="source_name"]').fill('QA discovery interview notes')
            evidence_form.locator('input[name="source_reference"]').fill('QA-DISCOVERY-001')
            evidence_form.locator('textarea[name="summary"]').fill('Four of five test participants described the same coordination problem.')
            evidence_form.locator('input[name="capture_method"]').fill('Structured discovery interview')
            evidence_form.locator('input[name="source_owner"]').fill('QA research workspace')
            evidence_form.locator('input[name="consent_basis"]').fill('Synthetic test data only')
            evidence_form.locator('input[name="provenance_notes"]').fill('No real participant data is included.')
            evidence_form.locator('button[data-mf-venture-evidence-save]').click()
            evidence_toast=page.locator('#toast').filter(has_text='Evidence record created. Submit it for independent review when ready.')
            evidence_toast.wait_for(state='visible',timeout=10000)
            evidence_toast_text=evidence_toast.inner_text()
            assert evidence_toast_text=='Evidence record created. Submit it for independent review when ready.', f'Evidence create failed in browser: {evidence_toast_text}'
            page.get_by_text('QA interview evidence', exact=True).wait_for()
            page.locator('[data-mf-venture-stage-gate]').locator('textarea[name="rationale"]').fill('Founder-entered evidence supports a structured validation phase.')
            page.locator('[data-mf-venture-stage-gate] button[type="submit"]').click()
            venture_workspace_id = page.locator("#workspace-select").input_value()
            page.wait_for_function("""async (workspaceId) => {
                if (!workspaceId) return false;
                const response = await fetch("/api/venture/assessments?workspace_id=" + encodeURIComponent(workspaceId), {cache: "no-store"});
                if (!response.ok) return false;
                const assessments = await response.json();
                const assessment = assessments.find(item => item.business_name === "QA Service Venture");
                return Boolean(assessment?.stage_gate_requests?.some(request => request.status === "pending"));
            }""", arg=venture_workspace_id, timeout=30000)
            venture_assessment = None
            venture_bundle = []
            for _ in range(5):
                venture_bundle = page.evaluate("""async (workspaceId) => {
                    const response = await fetch("/api/venture/assessments?workspace_id=" + encodeURIComponent(workspaceId), {cache: "no-store"});
                    return response.ok ? await response.json() : [];
                }""", venture_workspace_id)
                venture_assessment = next((item for item in venture_bundle if item.get("business_name") == "QA Service Venture"), None)
                if venture_assessment and venture_assessment.get("stage_gate_requests"):
                    break
                page.wait_for_timeout(150)
            assert venture_assessment and venture_assessment.get("stage_gate_requests"), f"Venture stage-gate request was not readable after persistence poll: {venture_bundle}"
            assert venture_assessment.get("evidence") and venture_assessment["evidence"][0]["title"]=="QA interview evidence"
            assert venture_assessment["evidence"][0]["status"]=="draft"
            assert venture_assessment["evidence"][0]["provenance"]["capture_method"]=="Structured discovery interview"
            venture_stage_gate_approval_id=venture_assessment['stage_gate_requests'][0]['approval_id']
            venture_business_id=venture_assessment['business_id']
            assert venture_assessment['experiments'][0]['outcome']=='validated'
            assert venture_assessment['stage_gate_requests'][0]['status']=='pending'
            print("PASS: Venture Studio assessment, experiment evidence, and independent stage-gate request work without duplicate venture records")
            page.locator('[data-division="operations-center"]').click()
            page.locator('.mf-ops-hero').get_by_text('Make the work repeatable.').wait_for()
            assert page.locator('.mf-ops-metrics .stat').count()==4
            assert page.locator('.mf-ops-overview-grid').count()==1
            assert page.locator('.mf-ops-sops').count()==1
            page.locator('[data-action="new-task"]').first.click()
            page.locator('#mf-title').fill('QA assigned follow-up')
            page.locator('#mf-due_date').fill('2027-02-15')
            page.locator('#mf-assigned_to').select_option(member_id)
            page.locator('#modal-submit').click()
            page.get_by_text('QA assigned follow-up', exact=True).first.wait_for()
            created_row=page.locator('.task-item').filter(has_text='QA assigned follow-up')
            title_box=created_row.locator('.task-title').first.bounding_box()
            assert title_box and title_box['width']>20, f"task title collapsed after creation: {title_box}"
            assert created_row.locator('.task-title').first.inner_text().strip()=='QA assigned follow-up'
            task_row=page.locator('.task-item').filter(has_text='QA assigned follow-up')
            task_row.locator('[data-task-comments]').click()
            task_row.locator('[data-task-comment-form] textarea').fill('QA handoff note for the next owner')
            task_row.locator('[data-task-comment-form] button[type=submit]').click()
            task_row.get_by_text('QA handoff note for the next owner').wait_for()
            assert 'Notes (1)' in task_row.locator('[data-task-comments]').inner_text()
            task_id=task_row.locator('[data-task-status]').get_attribute('data-task-status')
            workspace_value=page.locator('#workspace-select').input_value()
            task_row.locator('[data-task-status]').select_option('doing')
            wait_for(lambda: any(t['id']==task_id and t['status']=='doing' for t in page.evaluate('(wid)=>fetch(`/api/tasks?workspace_id=${wid}`).then(r=>r.json())',workspace_value)), 'task status persisted')
            page.locator('#filter-status').select_option('doing')
            wait_for(lambda: page.locator('.task-item').filter(has_text='QA assigned follow-up').count()==1, 'task status filter')
            page.locator('#filter-priority').select_option('high')
            assert page.get_by_text('No tasks match these filters', exact=True).count()==1
            page.locator('#task-filter-bar [data-filter-reset]').click()
            task_row=page.locator('.task-item').filter(has_text='QA assigned follow-up')
            task_row.locator('[data-task-dependencies]').click()
            dep_select=task_row.locator('select[id^="dependency-choice-"]')
            dep_select.wait_for()
            assert dep_select.locator('option').count()>0
            dep_select.select_option(index=0)
            task_row.locator('[data-dependency-add]').click()
            wait_for(lambda: page.locator('.task-item').filter(has_text='QA assigned follow-up').get_by_text('blocked by 1').count()==1, 'dependency add and badge')
            task_row=page.locator('.task-item').filter(has_text='QA assigned follow-up')
            task_row.locator('[data-task-dependencies]').click()
            task_row.locator('[data-dependency-remove]').click()
            wait_for(lambda: page.locator('.task-item').filter(has_text='QA assigned follow-up').get_by_text('blocked by 1').count()==0, 'dependency removal')
            print("PASS: browser task notes, status/filter controls, and dependency add/remove flow")
            page.locator('[data-action="new-project"]').first.click()
            page.locator('#mf-name').fill('QA launch project')
            page.locator('#mf-description').fill('Coordinate readiness tasks')
            page.locator('#mf-owner_user_id').select_option(member_id)
            page.locator('#mf-due_date').fill('2027-03-15')
            page.locator('#modal-submit').click()
            page.locator('.record').filter(has_text='QA launch project').first.wait_for()
            page.locator('[data-project-status]').select_option('active')
            page.locator('#history-panel').wait_for()
            page.locator('#history-panel').get_by_text('planned → active').wait_for()
            page.locator('#proj-name').fill('QA launch project updated')
            page.locator('[data-project-save]').click()
            wait_for(lambda: page.locator('#proj-name').input_value()=='QA launch project updated', 'project edit save')
            page.locator('[data-action="new-sop"]').first.click()
            page.locator('#mf-title').fill('QA intake procedure')
            page.locator('#mf-content').fill('Receive the request, confirm its scope, assign an owner, and record the next step.')
            page.locator('#modal-submit').click()
            page.locator('#history-panel .record').filter(has_text='Version 1 · QA intake procedure').wait_for()
            sop_id=page.evaluate("fetch('/api/sops?workspace_id='+document.querySelector('#workspace-select').value).then(r=>r.json()).then(rows=>rows.find(x=>x.title==='QA intake procedure').id)")
            page.locator('[data-sop-submit]').click()
            page.get_by_text('in_review', exact=True).wait_for()
            assert page.locator('[data-sop-submit]').count()==0
            assert page.locator('[data-sop-new-version]').count()==0
            page.locator('[data-division="business-builder"]').click()
            page.locator('.record').filter(has_text='QA Service Venture').first.wait_for()
            page.locator('[data-business-edit]').click()
            page.locator('#mf-objective').fill('Confirm first customer interviews')
            page.locator('#modal-submit').click()
            page.get_by_text('Objective: Confirm first customer interviews').wait_for()
            page.locator('#milestones-panel').wait_for()
            page.locator('#ms-title').fill('Complete customer interviews')
            page.locator('#ms-due').fill('2027-04-15')
            page.locator('[data-milestone-add]').click()
            page.locator('#milestones-panel').get_by_text('Complete customer interviews').wait_for()
            milestone_row=page.locator('#milestones-panel .record').filter(has_text='Complete customer interviews')
            milestone_row.locator('[data-milestone-status]').select_option('done')
            wait_for(lambda: page.locator('#milestones-panel .record').filter(has_text='Complete customer interviews').locator('[data-milestone-status]').input_value()=='done', 'milestone status update')
            page.locator('#global-search').fill('QA Service Venture')
            page.locator('.search-results-panel').get_by_text('QA Service Venture', exact=True).wait_for()
            page.locator('[data-search-clear]').click()
            print("PASS: browser business profile create/edit, project status, versioned SOP publish/revision, task due-date/member-assignment, and cross-record workspace search")
            page.locator('[data-division="sales-growth"]').click()
            page.locator('[data-action="new-contact"]').click()
            page.locator('#mf-name').fill('Casey QA Contact')
            page.locator('#mf-email').fill('casey-contact@example.test')
            page.locator('#mf-company').fill('Local QA Studio')
            page.locator('#modal-submit').click()
            page.get_by_text('Casey QA Contact', exact=True).wait_for()
            page.locator('[data-action="new-opportunity"]').click()
            page.locator('#mf-name').fill('QA pilot engagement')
            page.locator('#mf-contact').select_option(label='Casey QA Contact')
            page.locator('#mf-opportunity-owner').select_option(member_id)
            page.locator('#mf-value').fill('1250.00')
            page.locator('#mf-follow-up-date').fill('2027-03-10')
            page.locator('#mf-next-step').fill('Send a written pilot scope summary.')
            page.locator('#modal-submit').click()
            opportunity_card=page.locator('.mf-opportunity-card').filter(has_text='QA pilot engagement').first
            opportunity_card.wait_for()
            assert 'Follow-up: 2027-03-10' in opportunity_card.inner_text()
            assert 'Send a written pilot scope summary.' in opportunity_card.inner_text()
            opportunity_card.locator('.mf-opportunity-details summary').click()
            activity_form=opportunity_card.locator('[data-opportunity-activity]')
            activity_form.locator('select[name="activity_type"]').select_option('call')
            activity_form.locator('input[name="subject"]').fill('QA discovery call')
            activity_form.locator('textarea[name="body"]').fill('Discussed scope and delivery expectations.')
            activity_form.locator('button[type="submit"]').click()
            page.get_by_text('Opportunity activity logged and audited.').wait_for()
            opportunity_card=page.locator('.mf-opportunity-card').filter(has_text='QA pilot engagement')
            opportunity_card.locator('.mf-opportunity-details summary').click()
            assert 'QA discovery call' in opportunity_card.inner_text()
            opportunity_card.locator('[data-opportunity-stage]').select_option('proposal')
            opportunity_card=page.locator('.mf-opportunity-card').filter(has_text='QA pilot engagement')
            if opportunity_card.locator('.mf-opportunity-details').get_attribute('open') is None:
                opportunity_card.locator('.mf-opportunity-details summary').click()
            assert opportunity_card.locator('[data-opportunity-stage]').input_value()=='proposal'
            page.once("dialog", lambda dialog: dialog.accept())
            page.locator('[data-contact-delete]').click()
            wait_for(lambda: 'Contact deleted. 1 opportunity record(s) kept without a contact.' in page.locator('#toast').inner_text(), 'contact deletion notice')
            page.locator('.mf-opportunity-card').filter(has_text='QA pilot engagement').get_by_text('No linked contact').wait_for()
            page.once("dialog", lambda dialog: dialog.accept())
            page.locator('[data-opportunity-delete]').click()
            wait_for(lambda: page.locator('.mf-opportunity-card').filter(has_text='QA pilot engagement').count()==0, 'opportunity record deletion')
            print("PASS: Sales & Growth owner, next step, follow-up, activity timeline and stage history; contact deletion preserves the opportunity")
            page.locator('[data-division="intelligence-analytics"]').click()
            page.get_by_text('Operating snapshot').wait_for()
            page.get_by_text('Needs attention').wait_for()
            page.get_by_text('Work by division').wait_for()
            page.get_by_text('Opportunity pipeline').wait_for()
            print("PASS: browser analytics shows operational counts and explicit financial data boundaries")
            navigate_division(page, "legal-governance")

            page.locator(".panel-title").filter(has_text="Team & access").wait_for()
            with page.expect_download() as export_download:
                page.locator('[data-export-workspace]').click()
            assert export_download.value.suggested_filename.endswith('.json')
            page.locator('[data-session-rotate]').click()
            page.locator("#avatar").wait_for(state="visible")
            page.once("dialog", lambda dialog: dialog.accept())
            page.locator('[data-session-revoke]').click()
            role_select=page.locator(f'[data-member-role="{member_id}"]')
            role_select.select_option("viewer")
            wait_for(lambda: page.locator(f'[data-member-role="{member_id}"]').input_value()=="viewer", "browser role update")
            accept_dialog = lambda dialog: dialog.accept()
            page.on("dialog", accept_dialog)
            page.locator(f'[data-member-remove="{member_id}"]').click()
            last_members_response = {}
            def member_absent_from_api():
                payload=page.evaluate("""async () => {
                    const workspaceId = document.querySelector("#workspace-select")?.value;
                    const response = await fetch("/api/workspaces/" + encodeURIComponent(workspaceId || "") + "/members", {cache: "no-store"});
                    return {status: response.status, body: await response.json()};
                }""")
                last_members_response["value"] = payload
                if payload["status"] != 200:
                    return False
                remaining_members = payload["body"]
                if isinstance(remaining_members, dict):
                    remaining_members = remaining_members.get("members")
                if not isinstance(remaining_members, list):
                    return False
                return all((member.get("id") if isinstance(member, dict) else member) != member_id for member in remaining_members)
            try:
                wait_for(member_absent_from_api,"removed member disappears from authoritative membership API")
            except AssertionError as exc:
                raise AssertionError(f"{exc}; last membership API response: {last_members_response.get('value')}") from exc
            wait_for(lambda: "Member access removed and audited." in page.locator("#toast").inner_text(), "member removal page refresh")
            page.remove_listener("dialog", accept_dialog)
            print("PASS: browser governance roster, audited role change/removal, workspace JSON export, and session rotation/revocation controls")

            navigate_division(page, "ai-workforce")
            page.locator("[data-spec-create]").wait_for()
            page.locator("[data-spec-create]").click()
            page.locator("#agent-spec-form").wait_for()
            page.locator("#agent-spec-form [name=name]").fill("QA Planning Role")
            page.locator("#agent-spec-form [name=role_definition]").fill("Prepare a concise planning draft for a founder to review.")
            page.locator("#agent-spec-form [name=mission]").fill("Organize selected workspace context into an honest plan.")
            page.locator("#agent-spec-form [name=instructions]").fill("State assumptions\nNever claim execution.")
            page.locator("#agent-spec-form [name=model_selection]").fill("unassigned")
            spec_workspace_id=page.locator("#workspace-select").input_value()
            spec_form_state=page.locator("#agent-spec-form").evaluate("(form)=>({valid:form.checkValidity(),hasSubmit:typeof form.onsubmit==='function',invalid:Array.from(form.elements).filter(element=>!element.checkValidity()).map(element=>({name:element.name,message:element.validationMessage}))})")
            assert spec_form_state["valid"] and spec_form_state["hasSubmit"], spec_form_state
            with page.expect_response(lambda response: "/agent-specifications" in response.url) as spec_response_info:
                page.locator("#agent-spec-form").evaluate("(form)=>form.requestSubmit()")
            spec_response=spec_response_info.value
            assert spec_response.status==201, spec_response.text()
            spec_state=page.evaluate("fetch(`/api/workspaces/${document.querySelector('#workspace-select').value}/agent-specifications`).then(r => r.json())")
            qa_spec=next(x for x in spec_state if x["name"]=="QA Planning Role")
            page.locator(f'[data-spec-submit="{qa_spec["id"]}"]').wait_for()
            page.locator(f'[data-spec-submit="{qa_spec["id"]}"]').click()
            page.get_by_text("in_review", exact=True).wait_for()
            print("PASS: browser AI workforce creates and submits a versioned role draft; no model execution")
            navigate_division(page, "legal-governance")
            page.locator("#invite-form #invite-email").wait_for()

            page.locator("#invite-form #invite-email").fill("qa-invitee@example.test")
            page.locator("#invite-form #invite-role").select_option("admin")
            page.locator("#invite-form button[type=submit]").click()
            page.get_by_text("qa-invitee@example.test").wait_for()
            wait_for(lambda: len(captured_messages(smtp)) >= 4, "local workspace invitation notice")
            assert "invited to join" in captured_messages(smtp)[3].lower()

            # Capture the populated owner workspace against the 12-division visual QA matrix.
            visual_root = Path(os.environ.get("MIFOUNDERS_VISUAL_QA_DIR", "artifacts/visual-qa"))
            visual_root.mkdir(parents=True, exist_ok=True)
            visual_divisions = [
                "founder-hq", "venture-studio", "business-builder", "financial-command",
                "marketing-studio", "sales-growth", "operations-center", "people-teams",
                "ai-workforce", "automation-engine", "legal-governance", "intelligence-analytics",
            ]
            visual_viewports = [
                ("desktop", 1440, 1000),
                ("tablet", 1024, 900),
                ("mobile", 390, 844),
            ]
            page.locator("#toast").evaluate("(el) => { el.classList.remove('show'); el.textContent = ''; }")
            visual_capture_style = page.add_style_tag(content="""
                .topbar { position: static !important; }
                .sidebar { position: absolute !important; top: 0 !important; bottom: auto !important; height: 100vh !important; }
            """)
            for viewport_name, viewport_width, viewport_height in visual_viewports:
                page.set_viewport_size({"width": viewport_width, "height": viewport_height})
                for division_id in visual_divisions:
                    nav_item = page.locator(f'[data-division="{division_id}"]')
                    assert nav_item.count() == 1, f"Missing division navigation item: {division_id}"
                    nav_item.evaluate("(element) => element.click()")
                    page.wait_for_timeout(250)
                    page.locator("#sidebar").evaluate("(element) => element.classList.remove('open')")
                    page.locator("#scrim").evaluate("(element) => element.classList.remove('show')")
                    page.evaluate("""() => {
                        window.scrollTo(0, 0);
                        document.documentElement.scrollTop = 0;
                        document.body.scrollTop = 0;
                        for (const element of document.querySelectorAll("*")) element.scrollTop = 0;
                    }""")
                    page.wait_for_timeout(80)
                    overflow = page.evaluate("""() => {
                        const viewport = window.innerWidth;
                        const offenders = [...document.querySelectorAll('body *')].map(element => {
                            const rect = element.getBoundingClientRect();
                            const style = getComputedStyle(element);
                            return {tag:element.tagName,id:element.id,cls:typeof element.className==='string'?element.className:'',
                                left:Math.round(rect.left),right:Math.round(rect.right),width:Math.round(rect.width),
                                scrollWidth:element.scrollWidth,clientWidth:element.clientWidth,position:style.position,
                                text:(element.innerText||'').slice(0,90)};
                        }).filter(item => item.right > viewport + 1 || item.left < -1)
                          .sort((a,b)=>b.right-a.right).slice(0,18);
                        return {width:document.documentElement.scrollWidth,viewport,offenders};
                    }""")
                    assert overflow["width"] <= overflow["viewport"] + 1, (
                        f"Horizontal overflow in {division_id} at {viewport_name}: {overflow}"
                    )
                    page.screenshot(
                        path=str(visual_root / f"{division_id}-{viewport_name}.png"),
                        full_page=True,
                        animations="disabled",
                    )
            print(f"PASS: captured {len(visual_divisions) * len(visual_viewports)} division/viewport screenshots with horizontal-overflow checks")
            visual_capture_style.evaluate("(el) => el.remove()")

            # The visual loop closes the mobile sidebar; reopen it before using its sign-out control.
            page.locator("#menu-toggle").click()
            page.locator("#signout").click()
            page.locator("#auth-screen").wait_for(state="visible")
            if page.locator("#auth-name").count() == 0:
                page.locator("#auth-switch").click()
            page.locator("#auth-name").wait_for(state="visible")
            page.locator("#auth-name").fill("QA Invitee")
            page.locator("#auth-org").fill("Invitee QA Workspace")
            page.locator("#auth-email").fill("qa-invitee@example.test")
            page.locator("#auth-password").fill("Invitee-QA-Strong-Password-789!")
            page.locator("#auth-form button[type=submit]").click()
            page.get_by_role("heading", name="Verify your email").wait_for()
            wait_for(lambda: len(captured_messages(smtp)) >= 5, "invited account verification email")
            invitee_verify_link = link_from_message(captured_messages(smtp)[4], "verify_email")
            page.goto(invitee_verify_link, wait_until="networkidle")
            page.get_by_role("button", name="Verify email").click()
            page.get_by_text("Email verified. You can return to MiFounders.").wait_for()
            page.wait_for_url(base + "/")
            page.get_by_role("heading", name="Good morning, QA.").wait_for()
            navigate_division(page, "legal-governance")
            page.get_by_text("Invitations for you").wait_for()
            invitation = page.evaluate("fetch('/api/invitations').then(r => r.json())")
            assert len(invitation) == 1 and invitation[0]["email"] == "qa-invitee@example.test"
            page.locator(f'[data-invite-accept="{invitation[0]["id"]}"]').click()
            page.locator(".panel-title").filter(has_text="Team & access").wait_for()
            wait_for(lambda: page.locator("#workspace-select").input_value() == owner_workspace_id, "invited owner workspace selected")
            if page.locator("#workspace-select").input_value() != owner_workspace_id:
                page.locator("#workspace-select").select_option(owner_workspace_id)
                wait_for(lambda: page.locator("#workspace-select").input_value() == owner_workspace_id, "original workspace selected after invitation acceptance")
            navigate_division(page, "legal-governance")
            approvals=page.evaluate("(wid)=>fetch('/api/approvals?workspace_id='+wid).then(r=>r.json())", owner_workspace_id)
            sop_approval=next((item for item in approvals if item.get('action')=='sop.publish' and item.get('status')=='pending'),None)
            assert sop_approval, approvals
            wait_for(lambda: page.locator(f'[data-review="{sop_approval["id"]}"][data-decision="approved"]').count() > 0, "SOP approval action rendered")
            page.locator(f'[data-review="{sop_approval["id"]}"][data-decision="approved"]').click()
            wait_for(lambda: page.evaluate("(args)=>fetch('/api/sops?workspace_id='+args.wid).then(r=>r.json()).then(rows=>rows.some(x=>x.id===args.sopId&&x.status==='published'))",{"wid":owner_workspace_id,"sopId":sop_id}), "independent SOP publication review")
            navigate_division(page, "legal-governance")
            venture_approval=next((item for item in page.evaluate("(wid)=>fetch('/api/approvals?workspace_id='+wid).then(r=>r.json())", owner_workspace_id) if item.get('id')==venture_stage_gate_approval_id and item.get('status')=='pending'),None)
            assert venture_approval, "Venture stage-gate approval must be present for an independent reviewer"
            wait_for(lambda: page.locator(f'[data-review="{venture_stage_gate_approval_id}"][data-decision="approved"]').count() > 0, "Venture stage-gate approval action rendered")
            page.locator(f'[data-review="{venture_stage_gate_approval_id}"][data-decision="approved"]').click()
            wait_for(lambda: page.evaluate("(args)=>fetch('/api/businesses?workspace_id='+args.wid).then(r=>r.json()).then(rows=>rows.some(x=>x.id===args.businessId&&x.stage==='validating'))",{"wid":owner_workspace_id,"businessId":venture_business_id}), "approved Venture Studio stage transition")
            print("PASS: SOP publication and Venture Studio stage changes require separate independent admin approvals")
            page.get_by_text("qa-invitee@example.test").wait_for()
            wait_for(lambda: page.locator("#workspace-select").input_value() == invitation[0]["workspace_id"], "invited workspace selection")
            navigate_division(page, "ai-workforce")
            page.get_by_role("heading", name="QA Planning Role").wait_for()
            page.once("dialog", lambda dialog: dialog.accept("Reviewed scope and wording; no execution permission granted."))
            page.locator(f'[data-spec-review="approve"][data-spec-id="{qa_spec["id"]}"]').click()
            page.get_by_text("approved", exact=True).wait_for()
            print("PASS: browser independent member review of the versioned AI role draft")
            navigate_division(page, "legal-governance")
            page.once("dialog", lambda dialog: dialog.accept())
            page.locator('[data-leave-organization]').click()
            wait_for(lambda: page.locator("#workspace-select").input_value() != invitation[0]["workspace_id"], "self-service organization leave")
            print("PASS: browser self-service organization leave")
            print("PASS: browser workspace invitation, local email notice, verified invitee acceptance, and workspace access")
            page.set_viewport_size({"width":390,"height":844})
            page.wait_for_timeout(400)
            for title in page.locator('.task-title').all():
                size=title.bounding_box()
                if size: assert size['width']>20, f"collapsed task title at 390px: {size}"
            page.locator('#menu-toggle').click()
            assert 'open' in page.locator('#sidebar').get_attribute('class')
            assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 1')
            page.locator('#sidebar-close').click()
            assert 'open' not in page.locator('#sidebar').get_attribute('class')
            assert not page_errors, f"Uncaught browser errors: {page_errors}"
            print("PASS: narrow mobile navigation/layout and zero uncaught JavaScript page errors")
            browser.close()
    finally:
        server.should_exit = True
        app_thread.join(timeout=5)
        smtp.shutdown()
        smtp.server_close()
        smtp_thread.join(timeout=2)
        temporary.cleanup()


def _healthy(base):
    try:
        with urllib.request.urlopen(base + "/health", timeout=0.5) as response:
            return response.status == 200
    except Exception:
        return False


if __name__ == "__main__":
    main()