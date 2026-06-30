# Integrand BI — LinkedIn Content Workflow: Architecture & Design

**Document version:** 6.0
**Date:** 29 June 2026
**Author:** Claude (Integrand BI Marketing Agent)
**Purpose:** Architecture and design documentation for a research-driven LinkedIn content workflow, built on Azure Functions and Anthropic Claude.

---

## Decisions Confirmed

| Decision | Choice |
|----------|--------|
| Claude API access | ✅ Already in place — API keys available |
| LinkedIn Developer Programme | ✅ Approved 09 June 2026 — both products provisioned |
| Scheduling & orchestration | Azure Function (Python 3.12, Consumption plan) |
| Approval mechanism | OneDrive-based — draft in /drafts/ triggers email reminder; Founder moves to /approved/ to authorise publish |
| Post days | Wednesday, Thursday, Friday only |
| Draft trigger | Monday (for Wed posts), Tuesday (for Thu posts), Wednesday (for Fri posts) — guarantees 48-hour review window |
| Content strategy | Research-driven where possible; personal insight fallback if no suitable article found |
| External news source | The founder may reference industry research sources including subscription-based services when they inform strategic thinking, but automated content may only cite publicly accessible sources |

---

## Workflow vs Agent — Design Rationale

This is a **workflow**, not an autonomous agent. The distinction matters for a personal brand:

- An agent acts independently and makes its own publishing decisions
- A workflow has defined steps, a human in the loop at the right moment, and predictable outputs

The founder supplies the strategic judgement. The workflow supplies the research, drafting, and scheduling. Nothing publishes without explicit approval.

---

## Content Strategy

### Posting schedule
- Posts publish on **Wednesday, Thursday, or Friday only**
- The workflow triggers **48 hours before** the scheduled post date
- This ensures the founder always has two full working days to review, edit, and approve

### Three content themes
1. **Data governance as the foundation for AI readiness**
2. **How data strategy connects to overall business strategy**
3. **AI integration in consulting practice**

### Two content modes

**Mode 1 — Research-anchored post**
The workflow scans approved sources for a relevant, non-paywalled article linked to the scheduled theme. If a strong article is found, Claude drafts a post that leads with the founder's original insight and uses the article as supporting evidence. The source link goes in the first comment, never the post body.

**Mode 2 — Personal insight post**
If no suitable article is found within the scan window, the workflow falls back to prompting the founder for a client observation or experience. The founder and Claude collaborate to shape this into a post. This mode often produces stronger content — practitioner insight consistently outperforms curated commentary on LinkedIn.

### Research source constraints
The founder may reference industry research sources including subscription-based services when they inform strategic thinking, but automated content may only cite publicly accessible sources. Automated access to paywalled content is not permitted under most subscription terms of service.

---

## Research Sources by Theme

### Theme 1 — Data governance & AI readiness
- MIT Sloan Management Review — sloanreview.mit.edu (largely open access)
- Gartner Newsroom — gartner.com/en/newsroom (press releases always free)
- DAMA International — dama.org (data governance body, practical guidance)
- McKinsey QuantumBlack — mckinsey.com/capabilities/quantumblack (much is free)
- IBM Institute for Business Value — ibm.com/thought-leadership/institute-business-value

### Theme 2 — Data strategy & business strategy
- McKinsey Global Institute — mckinsey.com/mgi (reports often freely downloadable)
- Deloitte Insights — deloitte.com/insights
- Harvard Business Review — hbr.org (abstracts and key findings accessible)
- World Economic Forum — weforum.org

### Theme 3 — AI in consulting practice
- Anthropic News — anthropic.com/news (directly relevant to Claude Partner positioning)
- Stanford HAI — hai.stanford.edu (fully open access)
- MIT Technology Review — technologyreview.com/news (news section free)
- The Algorithmic Bridge — albertoromgar.substack.com (practitioner-focused)

**Paywall rule:** Before including any statistic or reference, the workflow must verify the source is publicly accessible. Paywalled content is never cited even if the finding is well known.

---

## Target Workflow — Step by Step

| Step | Action | Owner |
|------|--------|-------|
| 1 | Timer trigger fires 48 hours before scheduled post date (Mon for Wed, Tue for Thu, Wed for Fri) | Azure Function |
| 2 | Workflow scans approved sources for articles relevant to the scheduled theme | Azure Function + web search |
| 3a | If suitable article found: Claude drafts a post anchored by the founder's insight, with article as supporting evidence | Claude API |
| 3b | If no suitable article found: workflow sends email to founder flagging Mode 2 — founder provides a client insight via reply or OneDrive note | Founder + Claude |
| 4 | Draft saved to OneDrive /drafts/ with standard naming convention | Azure Function |
| 5 | Email sent to user@example.com with draft link and review instructions | Microsoft Graph API |
| 6 | Founder reviews draft, edits if needed in collaboration with Claude, moves approved file to /approved/ | Founder |
| 7 | Publisher function detects file in /approved/, publishes to LinkedIn at scheduled time | Azure Function |
| 8 | On confirmed publish, file moved automatically to /published/ with timestamp | Azure Function |
| 9 | Publish confirmation email sent to user@example.com | Microsoft Graph API |

---

## Technical Requirements

### 1. Claude API Access
✅ **In place.**
- Model: **Claude Opus 4.8** for both research assessment and draft generation
- `CLAUDE.md` passed as system prompt on every API call

### 2. Web Research Capability
The Draft Generator function will use Claude's web search tool or direct HTTP requests to scan approved sources. Each scan:
- Checks the three approved source lists for the relevant theme
- Filters for articles published within the last 30 days
- Verifies the article is not behind a paywall before passing it to Claude
- Passes the article URL and summary to Claude for post drafting

### 3. LinkedIn API Access
✅ **Both products approved 09 June 2026.**

- **Share on LinkedIn** — Default Tier — App ID: 255300102
- **Sign In with LinkedIn using OpenID Connect** — Standard Tier — App ID: 255300102
- Access token stored in Azure Key Vault (expires ~09 August 2026)
- **Token renewal:** Manual, every 55 days — calendar reminder set
- **401 alert:** Publisher function emails founder immediately on expired token detection

### 4. Scheduling & Orchestration — Azure Function
**Function 1 — Research & Draft Generator (Timer Trigger)**
- Fires Monday at 07:00 UTC (for Wednesday posts)
- Fires Tuesday at 07:00 UTC (for Thursday posts)
- Fires Wednesday at 07:00 UTC (for Friday posts)
- Scans sources → drafts post → saves to /drafts/ → emails founder

**Function 2 — Publisher (Polling Timer)**
- Polls /approved/ folder hourly between 07:00 and 14:00 UTC (09:00–16:00 SAST), Wednesday–Friday
- On detecting an approved file, reads `publish_date` and `publish_time` from frontmatter
- Enforces 7-day minimum gap by inspecting /published/ before posting
- Publishes to LinkedIn via `/rest/posts` API; posts source link as first comment via `/v2/socialActions/{urn}/comments`
- Archives to /published/ with `status: Published` and LinkedIn URN appended; sends confirmation email

### 5. Azure Key Vault — Secrets
All eight secrets required:

| Secret | Status | Notes |
|--------|--------|-------|
| `anthropic-api-key` | ✅ | |
| `linkedin-client-id` | ✅ | |
| `linkedin-client-secret` | ✅ | |
| `linkedin-access-token` | ✅ Expires ~09 August 2026 | Renew every 55 days |
| `linkedin-person-urn` | ✅ | Format: `urn:li:person:XXXXXXXXXX` — retrieve via `GET /v2/userinfo` |
| `graph-client-id` | ✅ | |
| `graph-tenant-id` | ✅ | |
| `graph-client-secret` | ✅ | |

### 6. File Storage — OneDrive
| Folder | Role |
|--------|------|
| `/drafts/` | Workflow deposits drafts here; email reminder sent on deposit |
| `/approved/` | Founder moves approved files here; triggers Publisher function |
| `/published/` | Workflow archives here after confirmed LinkedIn publish |
| `/feedback/` | Founder moves rejected or heavily edited drafts here for learning |

---

## Costing Forecast

All costs in USD. Verify ZAR/USD rate before budgeting.

| Component | Monthly cost (USD) |
|-----------|-------------------|
| Claude API — Opus 4.8 (research + drafting, 3 posts/month) | < $2.00 |
| Azure Function (Consumption plan) | < $0.50 |
| Azure Key Vault | ~$0.00 |
| Microsoft Graph API (OneDrive + email, M365 licence) | $0 |
| **Total** | **< $1.00/month** |

---

## Risks and Considerations

**Paywall detection**
Automated paywall detection is imperfect. The function will check HTTP response codes and common paywall indicators, but the founder should verify any cited source before approving a draft.

**Article quality threshold**
Not every scan will yield a strong, timely article. The workflow should not force a weak article into a post. Mode 2 (personal insight) is not a fallback — it is an equally valid and often superior content mode.

**LinkedIn token renewal**
Access token expires every 60 days. Manual renewal required via https://www.linkedin.com/developers/tools/oauth. First renewal due ~09 August 2026. Calendar reminder set every 55 days.

**Proof of concept value**
This workflow, once built, is a live demonstration of a research-driven AI content pipeline on Azure. It should be documented as a client case study — directly relevant to Integrand's AI advisory offering.

---

## Build Status & Next Steps

| # | Action | Owner | Status |
|---|--------|-------|--------|
| 1 | LinkedIn Developer Programme approval | Founder | ✅ Done |
| 2 | Claude API key stored in Key Vault | Founder | ✅ Done |
| 3 | Azure Key Vault — all eight secrets stored | Founder | ✅ Done |
| 4 | LinkedIn OAuth access token generated and stored | Founder | ✅ Done |
| 5 | Recurring 55-day token renewal reminder set | Founder | ✅ Done |
| 6 | Azure Function App created (<YOUR_FUNCTION_APP_NAME>, Python 3.12) | Founder | ✅ Done |
| 7 | Draft Generator function — built with web research, tested locally | Founder + Claude | ✅ Done |
| 8 | Draft Generator deployed to Azure production | Founder | ✅ Done |
| 9 | Publisher function — built with LinkedIn API integration | Founder + Claude | ✅ Done |
| 10 | Deploy Publisher function to Azure production environment | Founder | ✅ Done |
| 11 | End-to-end test: approve a draft, verify LinkedIn post and archive | Founder | ⬜ In progress |
| 12 | Document build as client-facing case study | Founder + Claude | ⬜ To do |

---

*Document version 7.0 — updated 29 June 2026 to reflect Publisher deployed to Azure production (<YOUR_FUNCTION_APP_NAME>, South Africa North). End-to-end test in progress via test.md in /approved/.
Next review: September 2026 alongside content calendar.*
