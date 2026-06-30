# Integrand BI — LinkedIn Marketing Agent (Public Showcase)

## What this is

This repository is a working proof of concept for an AI-powered content
pipeline, built and used in production by [Integrand BI](https://integrand.co.za),
a Johannesburg-based data consultancy. It's shared publicly to demonstrate,
concretely, what a well-governed AI agent looks like in practice — not as a
sales pitch, but as evidence.

It is not a generic template. It's the actual architecture behind a tool
that drafts LinkedIn content for a single-operator consultancy, built on
Azure, orchestrated with Claude, and shaped by a strict human-sign-off
workflow.

---

## Why it exists

Most conversations about "AI agents" stay abstract. This repo exists to make
one concrete: a small, real, working agent — with its design decisions,
constraints, and guardrails visible — rather than a feature list.

If you're a business owner evaluating whether AI agent work is credible,
safe, and useful for your own operations, this is what that actually looks
like under the bonnet.

---

## What the agent does

- Reads a structured content calendar and generates draft LinkedIn posts
  aligned to defined themes, tone, and voice guidelines
- Operates in two content modes: research-anchored (drawing on verified,
  non-paywalled sources) and personal-insight (drawing on direct experience)
- Saves versioned drafts to cloud storage for human review
- Stops there. Every post is reviewed and approved by a human before
  anything is published.

## What the agent deliberately does not do

- **It does not publish autonomously.** No post goes live without explicit
  founder sign-off — this is a hard constraint, not a configuration option.
- **It does not reply to comments.** Engagement is judged better handled by
  a human; authenticity in conversation isn't something this agent attempts.
- **It does not process client data.** No client names, datasets, or
  confidential project details are ever in scope.
- **It does not scrape or reproduce paywalled or copyrighted sources.**
  Source material is verified for open access before use.

---

## Why these constraints matter

A capable agent isn't the hard part. A *trustworthy* one is. The interesting
design decisions in this project aren't the AI calls — they're the
boundaries around them: where human judgement is required, what data the
agent is allowed to touch, and what it's explicitly forbidden from doing
unsupervised.

That's the same governance-first thinking Integrand applies to client data
work generally: capability without control isn't useful, it's a liability.

---

## Architecture (high level)

- **Orchestration:** Claude (Anthropic), via the Claude API
- **Hosting:** Azure Functions (Python)
- **Storage:** Microsoft OneDrive via Microsoft Graph API
- **Secrets management:** Azure Key Vault
- **Trigger source:** A version-controlled content calendar, not ad hoc prompts
- **Human checkpoint:** Draft → review → approve → manual publish

Sensitive configuration (tenant IDs, app registrations, API keys, file paths)
has been removed or replaced with placeholders throughout this repository.
No working credentials, client information, or production secrets are
present.

---

## A note on scope

This is a solo-operator tool, sized for a solo-operator business. It isn't
positioned as enterprise software, and the simplicity is intentional — it
solves one workflow well rather than many workflows adequately.

---

## About Integrand BI

Integrand BI is a Johannesburg-based data consultancy serving SMMEs with
data governance, data engineering, Power BI, and AI advisory services on
the Microsoft Azure stack. Integrand is a member of the Anthropic Claude
Partner Network.

If you're exploring what responsible AI agent implementation could look
like for your own business, feel free to get in touch via
[integrand.co.za](https://integrand.co.za).

---

## Licence

[Choose and state a licence here — e.g. MIT for code, with a note that this
is illustrative/portfolio code rather than a maintained open-source project
accepting contributions.]
