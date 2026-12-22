(() => {
  const params = new URLSearchParams(window.location.hash.replace(/^#/, ""));
  const action = params.get("action");
  const token = params.get("token");
  const title = document.querySelector("#action-title");
  const copy = document.querySelector("#action-copy");
  const form = document.querySelector("#action-form");
  const result = document.querySelector("#action-result");
  const submit = async (url, body) => {
    const response = await fetch(url, {
      method: "POST",
      credentials: "same-origin",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify(body)
    });
    const payload = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(payload.detail || payload.message || "This link could not be used.");
    return payload;
  };
  history.replaceState(null, "", window.location.pathname);
  if (!token || !["verify_email", "reset_password"].includes(action)) {
    title.textContent = "Invalid account link";
    copy.textContent = "This link is missing required information. Request a new email from MiFounders.";
    result.textContent = "The link is invalid or expired.";
    return;
  }
  if (action === "verify_email") {
    title.textContent = "Verify your email";
    copy.textContent = "Confirm that this email address belongs to you.";
    form.innerHTML = '<button class="button primary" type="submit">Verify email <span aria-hidden="true">→</span></button>';
  } else {
    title.textContent = "Choose a new password";
    copy.textContent = "Use at least 12 characters and choose a password you do not use elsewhere.";
    form.innerHTML =
      '<div class="field"><label for="act-password">New password</label><input id="act-password" type="password" minlength="12" autocomplete="new-password" required></div>' +
      '<div class="field"><label for="act-confirm">Confirm new password</label><input id="act-confirm" type="password" minlength="12" autocomplete="new-password" required></div>' +
      '<button class="button primary" type="submit">Update password <span aria-hidden="true">→</span></button>';
  }
  form.addEventListener("submit", async event => {
    event.preventDefault();
    result.textContent = "";
    const button = form.querySelector('button[type="submit"]');
    button.disabled = true;
    try {
      let payload;
      if (action === "verify_email") {
        payload = await submit("/api/auth/verification/confirm", {token});
      } else {
        const password = document.querySelector("#act-password").value;
        const confirmation = document.querySelector("#act-confirm").value;
        if (password.length < 12) throw new Error("Password must contain at least 12 characters.");
        if (password !== confirmation) throw new Error("Passwords do not match.");
        payload = await submit("/api/auth/password-reset/confirm", {token, password});
      }
      result.textContent = payload.message || (action === "verify_email" ? "Email verified." : "Password updated.");
      window.setTimeout(() => window.location.assign("/"), 500);
    } catch (error) {
      result.textContent = error.message || "This link could not be used.";
      button.disabled = false;
    }
  });
})();
