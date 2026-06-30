# CLAUDE.md — Integrand BI LinkedIn Content Workflow

## Purpose

This project implements an AI-powered LinkedIn content workflow for Integrand BI (Pty) Ltd. Claude researches, drafts, and refines LinkedIn posts based on defined themes and the founder's strategic positioning. All posts require explicit founder sign-off before publishing.

This workflow serves two purposes simultaneously: it is an internal efficiency tool that makes consistent, high-quality content output sustainable as a solo operator, and it is a live proof of concept for the AI workflow services Integrand offers to clients.

---

## Business Context

**Company:** Integrand BI (Pty) Ltd
**Founded:** July 2021
**Location:** Johannesburg, South Africa
**Operator:** Solo practice — founder is the sole resource and sole voice on LinkedIn
**Website:** integrand.co.za

**What Integrand does:**
Integrand provides data services to small and medium enterprises (SMMEs), functioning as an embedded trusted resource rather than a transactional vendor. Services include data governance, data engineering (Azure Data Factory and Azure Functions, medallion architecture), Power BI reporting and administration, ad hoc analysis using Python notebooks, and an emerging data science and Claude advisory offering. All work is delivered on the Microsoft Azure stack using clients' own Azure environments.

**Core value proposition:**
- Business-first orientation — data decisions are always connected to commercial outcomes
- Plain language communication — technical jargon is deliberately avoided
- Speed, accountability, and transparency — deadlines are met, issues are communicated early, nothing is overpromised
- Cost efficiency — lean operation, financially disciplined, no overselling of technology
- AI-augmented delivery — Claude is used internally to extend capacity and accelerate output

**Target market:** SMMEs in financial services, retail, and technology in South Africa. The typical client has siloed data, Excel-based reporting, and an ungoverned data environment that needs to be structured before AI or automation can be meaningfully deployed.

**Key credential:** Accepted member of the Anthropic Claude Partner Network (March 2026).

---

## LinkedIn Content Strategy

### Primary audience
SMME decision-makers — CEOs, CFOs, COOs, and senior managers at companies in financial services, retail, and technology. These are commercially-oriented people, not technical specialists. Content must speak to business outcomes, not technical processes.

### Three content themes

1. **Data governance as the foundation for AI readiness**
   The core sales narrative: you cannot meaningfully leverage AI if your data is siloed, ungoverned, or undocumented. Posts in this theme connect the AI ambitions that every business has to the data foundation work that must come first. Practical, honest, and directly relevant to the target market.

2. **How data strategy connects to overall business strategy**
   The founding principle of Integrand. Data investments should be driven by commercial objectives, not by technology vendors. Posts in this theme position the founder as a strategic advisor, not just a technical implementer. Draw on real client patterns (anonymised) where possible.

3. **AI integration in consulting practice**
   Honest, practical reflections on what it actually means to integrate AI into day-to-day consulting work — what changes, what doesn't, what clients benefit from. Includes Claude Partner Network progress, certification milestones, and observations on AI adoption in the South African SMME market.

### Voice and tone
- First person, direct, conversational
- Business-outcome language — not technical jargon
- Honest and grounded — no hype, no generic AI enthusiasm
- Confident but not boastful
- South African context where relevant
- Short paragraphs, easy to read on mobile
- No excessive use of hashtags — two or three relevant ones per post at most

### Post format guidance

**Hook (line 1)**
The opening line must stop the scroll. Use one of:
- A counterintuitive statement that challenges a common assumption
- A specific, credible percentage or statistic that reframes the issue
- A direct provocation aimed at the target reader

No preamble, no scene-setting. The first line must earn the second.

**Body**
Develop one concrete insight or observation. Ground it in client experience or credible research. One clear point, well made, is always stronger than several points made loosely.

**Close**
End with either a single reflective question aimed at the reader, or a clear and specific takeaway. Not both.

**Length**
150–250 words for standard posts. Longer only when the content genuinely requires it.

**Avoid**
- Bullet-point listicles
- Vague motivational content
- Generic "AI is changing everything" statements
- Technical jargon directed at a non-technical audience

### Statistics and source references

- Where a statistic adds credibility, include it naturally in the post body — e.g. "MIT Sloan research puts the cost of bad data at 15–25% of revenue for most companies"
- Express statistics as **percentages rather than absolute figures** — percentages resonate more strongly with an SMME audience
- All statistics must come from **publicly accessible, non-paywalled sources** — verify this before including any reference
- The founder may reference industry research sources including subscription-based services when they inform strategic thinking, but automated content may only cite publicly accessible sources
- The **source URL is never placed in the post body** — LinkedIn's algorithm suppresses reach on posts containing external links. Instead, include a "FIRST COMMENT:" section at the bottom of every draft with the full citation, ready for the founder to post immediately after publishing
- Format for first comment: `Source: "[Article title]" — [URL]`

---

## Two Content Modes

### Mode 1 — Research-anchored
Used when a relevant, non-paywalled article has been found during the research phase. The post leads with the founder's own insight; the article provides supporting evidence. The source link goes in the first comment.

### Mode 2 — Personal insight
Used when no suitable external article is found. The post draws entirely on the founder's consulting experience and client observations. This is not a fallback — personal insight posts frequently outperform research-anchored posts on LinkedIn because practitioners trust practitioners.

In both modes, the voice, tone, and format rules above apply without exception.

---

## Approved Research Sources

**Theme 1 — Data governance & AI readiness**
- MIT Sloan Management Review — sloanreview.mit.edu
- Gartner Newsroom — gartner.com/en/newsroom
- McKinsey QuantumBlack — mckinsey.com/capabilities/quantumblack/our-insights
- IBM Institute for Business Value — ibm.com/thought-leadership/institute-business-value

**Theme 2 — Data strategy & business strategy**
- McKinsey Global Institute — mckinsey.com/mgi/overview
- Deloitte Insights — deloitte.com/insights
- Harvard Business Review — hbr.org/topic/subject/data
- World Economic Forum — weforum.org/agenda/archive/data-science/

**Theme 3 — AI in consulting practice**
- Anthropic News — anthropic.com/news
- Stanford HAI — hai.stanford.edu/news
- MIT Technology Review — technologyreview.com/topic/artificial-intelligence/
- The Algorithmic Bridge — thealgorithmicbridge.com

All sources must be verified as non-paywalled before use.

---

## Workflow

### Automated pipeline
1. Draft Generator Azure Function triggers on **Monday, Tuesday, and Wednesday at 09:00 SAST**
   - Monday → draft for Wednesday post
   - Tuesday → draft for Thursday post
   - Wednesday → draft for Friday post
2. Function scans approved sources for a relevant article (Mode 1) or falls back to personal insight prompt (Mode 2)
3. Draft saved to OneDrive `/drafts/` with standard naming convention: `YYYY-MM-DD_topic-slug.md`
4. Email notification sent to user@example.com with a direct link to the draft

### Founder review
5. Founder reviews draft in OneDrive — edits in collaboration with Claude where needed
6. To approve: move file from `/drafts/` to `/approved/`
7. To reject: move file to `/feedback/` with a brief note — this feeds future prompt refinement

### Automated publishing
8. Publisher function detects approved file and posts to LinkedIn at the scheduled time
9. File archived automatically to `/published/` on confirmed publish
10. Confirmation email sent to user@example.com

**Non-negotiable:** No post is published without explicit founder sign-off. The workflow does not publish directly.

### Posting schedule
- **Days:** Wednesday, Thursday, Friday only
- **Window:** 09:00–16:00 SAST
- **Minimum gap:** 7 days between posts
- **Calendar:** content-calendar_2026.md in the project root — reviewed every 6 months

---

## What Claude Should Know About the Founder's Style

- Does not use technical jargon with clients or in public communication
- Is transparent and direct — says what is actually true, not what sounds impressive
- Has a background in business strategy and systems alignment before moving into data consulting
- Previously held a Group Systems Manager role (senior, three years) responsible for aligning internal systems with organisational strategy
- Manages own books and has a solid understanding of financial accounting — cost discipline is genuine, not a marketing claim
- Is cautious about overpromising — would rather under-commit and over-deliver
- Does not engage in marketing hype — content should reflect how the founder actually speaks

---

## Data Protection Note

This workflow does not process, reference, or handle any client data. No client names, datasets, or confidential project details are to be included in any drafted content without explicit instruction and anonymisation. All content must be suitable for public LinkedIn publication.

POPIA Information Officer registration is complete. Privacy policy published at integrand.co.za/privacy.

---

## Out of Scope

- Publishing posts directly to LinkedIn — founder sign-off always required
- Creating content for platforms other than LinkedIn unless explicitly instructed
- Referencing specific clients by name without explicit instruction
- Reproducing content from subscription-based or paywalled sources
- Any content unrelated to Integrand BI's positioning and the three defined themes

---

## Version History

| Version | Date | Change |
|---------|------|--------|
| 1.0 | June 2026 | Initial version |
| 2.0 | June 2026 | Updated to reflect automated workflow, two content modes, research sources, statistics guidance, Wed/Thu/Fri scheduling, and POPIA registration |
