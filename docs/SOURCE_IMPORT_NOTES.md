# Source import notes

- Source baseline: `/MiFounders-project-copy-2026-12-09-v0.9.0-dev-m0012-r3.zip` from Dropbox.
- Imported: 54 text files from the archive into this repository branch.
- Not imported: binary `app/static/official-logo.webp`, nested historical `.zip` release artifacts, and `.gitbundle` files. The available Dropbox extraction returned text content, not the original binary bytes.
- This is a text-file reconstruction of the source archive, not a byte-identical ZIP extraction. The original archive remains the source of truth for binary artifacts and exact file fidelity.
- Baseline validation recorded in the source handoff: 58 pytest tests passed; SQLite migration smoke through 0012 passed; Python compileall, JavaScript syntax checks, and pip check passed. These results are inherited reports, not a fresh run against this GitHub branch.
- The GitHub Actions workflow in this branch is intended to run SQLite and PostgreSQL tests on push/PR. Treat the branch as unverified until its checks complete.
- Product status remains unreleased v0.9.0-dev; not production-ready and not approved for public beta.
