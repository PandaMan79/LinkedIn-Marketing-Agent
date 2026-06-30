# Update Guide — Snapshot Workflow

This repository is a **point-in-time showcase** of the LinkedIn Marketing Agent workflow built by Integrand BI. It is **not actively maintained** or synchronized with the private production codebase.

---

## Update Strategy

This public repository follows a **snapshot** update model:

- **Private repository** at `/Users/carlcarey/integrand_marketing_agent` contains the live, production-ready workflow with real credentials
- **Public repository** at `/Users/carlcarey/integrand_marketing_agent/public_linkedin_repo` is a sanitized showcase for marketing and client demonstration
- **No automated sync** exists between the two repositories
- Updates to the public repository are **manual and discretionary**, applied only when significant changes are worth sharing

---

## When to Update the Public Repo

Update the public repository when:

1. **Major feature addition** — e.g. new content mode, LinkedIn API integration, or research capability
2. **Architecture change** — e.g. switching from Opus to Haiku, adding new Azure services
3. **Documentation improvement** — e.g. enhanced SETUP.md, new troubleshooting guide
4. **Credential pattern change** — e.g. migrating from Key Vault references to Workload Identity Federation

Do **not** update for:
- Minor bug fixes
- Routine content calendar updates
- LinkedIn token renewals
- Tweaks to CLAUDE.md system prompt
- Internal refactoring with no external-facing changes

---

## How to Update the Public Repo (Manual Snapshot Workflow)

### Step 1: Review what changed in private repo

```bash
cd /Users/carlcarey/integrand_marketing_agent
git log --oneline --since="2 months ago"
```

Identify commits that introduce changes worth showcasing.

### Step 2: Apply changes to public repo

For each file that changed:

**Option A — If the file is Safe (no redactions needed):**
```bash
cp <file> public_linkedin_repo/<file>
```

**Option B — If the file requires redaction:**
1. Copy the file to public repo
2. Apply redaction patterns from `public_linkedin_repo_notes/REDACTION-MAPPING.md`
3. Verify no sensitive content leaked

**Option C — If the file is configuration:**
1. Update the corresponding `.template` file in the public repo
2. Do **not** copy production `local.settings.json` or `.env` files

### Step 3: Update documentation files

If the change introduces new features or deployment steps:

1. Update `docs/SETUP.md` with new instructions
2. Update `ARCHITECTURE.md` if the design changed
3. Update `CLAUDE.md` if the content strategy changed
4. Update `README.md` to reflect new capabilities

### Step 4: Commit and push to GitHub

```bash
cd public_linkedin_repo
git status
git add .
git commit -m "Update: <brief description of what changed>"
git push origin main
```

Use descriptive commit messages that explain **what** changed and **why** it's worth sharing.

---

## Handling Sensitive Content

Before pushing **any** update:

1. Run a grep scan for sensitive patterns:
```bash
cd public_linkedin_repo
grep -r "carl@integrand.co.za" .
grep -r "integrand-key-vault" .
grep -r "/Integrand/04-Marketing Agent" .
grep -r "linkedin-marketing-function" .
```

2. If any matches are found, apply redactions per `REDACTION-MAPPING.md`

3. Verify `.gitignore` excludes `local.settings.json` and `.env` files

4. Review `git diff` before committing to catch any accidental leaks

---

## Versioning and Changelog

This repository does **not** follow semantic versioning. Instead:

- **Commit messages** describe each update
- **README.md** reflects current capabilities
- **ARCHITECTURE.md** documents the design as-of the last update

If a major redesign occurs (e.g. v2.0 with fundamentally different architecture), create a new section in `ARCHITECTURE.md` titled "Version History" to document the change.

---

## Handling Breaking Changes

If an update introduces **breaking changes** that would affect anyone deploying from the public repo:

1. Document the breaking change in the commit message
2. Update `docs/SETUP.md` with migration instructions
3. Add a **BREAKING CHANGE** section to the README

Example:
```markdown
## Recent Updates

### June 2026 — BREAKING CHANGE: Migrated to LinkedIn v2 API
The workflow now uses the LinkedIn v2 Posts API instead of the deprecated v1 Share API. You must:
1. Regenerate your LinkedIn access token with the `w_member_social` scope
2. Update the `linkedin-person-urn` secret in Key Vault
3. Redeploy the Publisher function

See [docs/SETUP.md](docs/SETUP.md#step-2-azure-key-vault--store-secrets) for details.
```

---

## Testing Before Publication

Before pushing updates to GitHub:

1. **Local build test:**
```bash
cd public_linkedin_repo/azure_function
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
func start
```

2. **Verify no import errors** — Functions should load without crashing

3. **Check documentation links** — All internal links in README and SETUP should resolve

4. **Review diff one final time:**
```bash
git diff HEAD
```

---

## GitHub Repository Settings

When publishing to GitHub, ensure:

- **Visibility:** Public
- **License:** MIT (already included in `LICENSE`)
- **Topics:** `azure-functions`, `claude-api`, `linkedin-api`, `python`, `marketing-automation`, `ai-workflow`
- **About:** "AI-powered LinkedIn content workflow — draft generation, research, and publishing on Azure Functions with Anthropic Claude"
- **Disable:** Wiki, Projects, Discussions (keep it minimal)

---

## Long-Term Maintenance

This repository is **not production-critical**. It exists solely for marketing and demonstration purposes.

If the private workflow is significantly refactored or deprecated:
- Archive this repository with a final commit explaining the status
- Update the README with a deprecation notice
- Do **not** delete the repository — it may serve as a reference for clients

---

**Questions or issues?**  
This is a proof-of-concept showcase. Integrand BI provides no support or warranty for public deployments of this code.

Built by **Integrand BI** with **Claude (Anthropic)**  
https://integrand.co.za
