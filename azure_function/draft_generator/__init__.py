"""
Integrand BI — LinkedIn Content Workflow
Draft Generator — core logic

Called by function_app.py on a timer trigger.
Runs at 07:00 UTC (09:00 SAST) on Monday, Tuesday, and Wednesday only:
  - Monday   → draft for Wednesday post (2 days ahead)
  - Tuesday  → draft for Thursday post (2 days ahead)
  - Wednesday → draft for Friday post (2 days ahead)

Steps:
  1. Confirms today is a valid trigger day (Mon/Tue/Wed)
  2. Checks content calendar for a post due in 2 days
  3. Scans approved sources for a relevant, non-paywalled article (Mode 1)
  4. Falls back to personal insight prompt if no article found (Mode 2)
  5. Loads CLAUDE.md from OneDrive as the Claude API system prompt
  6. Calls Claude API (Haiku 4.5) to generate a draft post
  7. Saves the draft to OneDrive /drafts/
  8. Sends an email notification to user@example.com

Author: Claude (Integrand BI Content Workflow)
Version: 2.0
Date: 22 June 2026
"""

import logging
import os
import requests
from datetime import datetime, timezone, timedelta
import azure.functions as func
from azure.identity import DefaultAzureCredential
from azure.keyvault.secrets import SecretClient
import anthropic
import msal

logger = logging.getLogger(__name__)

# ── Environment variables ─────────────────────────────────────────────────────
# Populated lazily by load_env() inside main() — NOT at import time. The Functions
# host imports this module to index the v2 functions; reading a missing setting at
# import time would raise KeyError during indexing and silently prevent ALL
# functions in the app from registering in the portal.
KEY_VAULT_URL      = None
NOTIFICATION_EMAIL = None
ONEDRIVE_BASE_PATH = None


def load_env() -> None:
    """Populate the module-level settings from the environment. Raises a clear
    error naming any missing application setting."""
    global KEY_VAULT_URL, NOTIFICATION_EMAIL, ONEDRIVE_BASE_PATH
    try:
        KEY_VAULT_URL      = os.environ["KEY_VAULT_URL"]
        NOTIFICATION_EMAIL = os.environ["NOTIFICATION_EMAIL"]
        ONEDRIVE_BASE_PATH = os.environ["ONEDRIVE_BASE_PATH"]
    except KeyError as missing:
        raise RuntimeError(
            f"Required application setting {missing} is not configured."
        ) from missing

# ── Constants ─────────────────────────────────────────────────────────────────
GRAPH_ENDPOINT     = "https://graph.microsoft.com/v1.0"
GRAPH_USER         = os.environ.get("GRAPH_USER_EMAIL", "user@example.com")
CALENDAR_FILENAME  = "content-calendar_2026.md"
CLAUDE_MD_FILENAME = "CLAUDE.md"

# Valid trigger days — Monday=0, Tuesday=1, Wednesday=2
TRIGGER_DAYS = {0, 1, 2}

# Approved research sources by theme slug
RESEARCH_SOURCES = {
    "theme-1": [
        "https://sloanreview.mit.edu/tag/data/",
        "https://www.gartner.com/en/newsroom",
        "https://www.mckinsey.com/capabilities/quantumblack/our-insights",
        "https://www.ibm.com/thought-leadership/institute-business-value",
    ],
    "theme-2": [
        "https://www.mckinsey.com/mgi/overview",
        "https://www2.deloitte.com/insights",
        "https://hbr.org/topic/subject/data",
        "https://www.weforum.org/agenda/archive/data-science/",
    ],
    "theme-3": [
        "https://www.anthropic.com/news",
        "https://hai.stanford.edu/news",
        "https://www.technologyreview.com/topic/artificial-intelligence/",
        "https://www.thealgorithmicbridge.com/",
    ],
}


# ── Key Vault ─────────────────────────────────────────────────────────────────
def get_secret(client: SecretClient, name: str) -> str:
    return client.get_secret(name).value


# ── Microsoft Graph: access token ────────────────────────────────────────────
def get_graph_token(kv_client: SecretClient) -> str:
    client_id     = get_secret(kv_client, "graph-client-id")
    tenant_id     = get_secret(kv_client, "graph-tenant-id")
    client_secret = get_secret(kv_client, "graph-client-secret")

    app = msal.ConfidentialClientApplication(
        client_id,
        authority=f"https://login.microsoftonline.com/{tenant_id}",
        client_credential=client_secret
    )
    result = app.acquire_token_for_client(
        scopes=["https://graph.microsoft.com/.default"]
    )
    if "access_token" not in result:
        raise RuntimeError(f"Graph token error: {result.get('error_description')}")
    return result["access_token"]


# ── Microsoft Graph: read file from OneDrive ─────────────────────────────────
def read_onedrive_file(graph_token: str, filename: str) -> str:
    path = f"{ONEDRIVE_BASE_PATH}/{filename}".lstrip("/")
    url  = f"{GRAPH_ENDPOINT}/users/{GRAPH_USER}/drive/root:/{path}:/content"
    response = requests.get(
        url,
        headers={"Authorization": f"Bearer {graph_token}"},
        timeout=30
    )
    response.raise_for_status()
    return response.text


# ── Microsoft Graph: write file to OneDrive ──────────────────────────────────
def write_onedrive_file(graph_token: str, folder: str, filename: str, content: str) -> None:
    path = f"{ONEDRIVE_BASE_PATH}/{folder}/{filename}".lstrip("/")
    url  = f"{GRAPH_ENDPOINT}/users/{GRAPH_USER}/drive/root:/{path}:/content"
    response = requests.put(
        url,
        headers={
            "Authorization": f"Bearer {graph_token}",
            "Content-Type": "text/plain"
        },
        data=content.encode("utf-8"),
        timeout=30
    )
    response.raise_for_status()
    logger.info(f"Draft saved to OneDrive: {path}")


# ── Microsoft Graph: send email ───────────────────────────────────────────────
def send_notification_email(graph_token: str, subject: str, body: str) -> None:
    url = f"{GRAPH_ENDPOINT}/users/{GRAPH_USER}/sendMail"
    payload = {
        "message": {
            "subject": subject,
            "body": {"contentType": "HTML", "content": body},
            "toRecipients": [
                {"emailAddress": {"address": NOTIFICATION_EMAIL}}
            ]
        },
        "saveToSentItems": True
    }
    response = requests.post(
        url,
        headers={
            "Authorization": f"Bearer {graph_token}",
            "Content-Type": "application/json"
        },
        json=payload,
        timeout=30
    )
    response.raise_for_status()
    logger.info(f"Notification email sent to {NOTIFICATION_EMAIL}")


# ── Content calendar parser ───────────────────────────────────────────────────
def get_next_post(calendar_content: str) -> dict | None:
    """
    Parse the calendar markdown and return the post scheduled for 2 days from now.
    Returns None if nothing is scheduled in 2 days.
    """
    target_date = datetime.now(timezone.utc) + timedelta(days=2)
    target_str  = target_date.strftime("%-d %B %Y")
    for line in calendar_content.splitlines():
        if "|" not in line:
            continue
        parts = [p.strip() for p in line.split("|") if p.strip()]
        if len(parts) < 5:
            continue
        try:
            if parts[1] == target_str:
                return {
                    "date":         parts[1],
                    "publish_date": target_date.strftime("%Y-%m-%d"),
                    "day":          parts[2],
                    "time_sast":    parts[3],
                    "theme":        parts[4]
                }
        except IndexError:
            continue
    return None


# ── Theme slug helper ─────────────────────────────────────────────────────────
def get_theme_slug(theme: str) -> str:
    """Map theme name to a research source key."""
    theme_lower = theme.lower()
    if "governance" in theme_lower or "ai readiness" in theme_lower:
        return "theme-1"
    elif "business strategy" in theme_lower or "data strategy" in theme_lower:
        return "theme-2"
    else:
        return "theme-3"


# ── Web research: scan sources for a relevant article ────────────────────────
def find_relevant_article(theme_slug: str, claude_client: anthropic.Anthropic) -> dict | None:
    """
    Scan approved sources for a recent, relevant, non-paywalled article.
    Uses Claude Haiku to assess relevance and paywall status from page content.
    Returns a dict with keys: title, url, summary — or None if nothing suitable found.
    """
    sources = RESEARCH_SOURCES.get(theme_slug, [])
    theme_labels = {
        "theme-1": "data governance and AI readiness",
        "theme-2": "data strategy and business strategy",
        "theme-3": "AI integration in consulting practice",
    }
    theme_label = theme_labels.get(theme_slug, "data and AI")

    for source_url in sources:
        try:
            logger.info(f"Scanning: {source_url}")
            resp = requests.get(source_url, timeout=15, headers={
                "User-Agent": "Mozilla/5.0 (compatible; IntegrandBot/1.0)"
            })
            if resp.status_code != 200:
                logger.warning(f"Could not fetch {source_url}: HTTP {resp.status_code}")
                continue

            page_text = resp.text[:8000]
            assessment = claude_client.messages.create(
                model="claude-opus-4-8",
                max_tokens=512,
                messages=[{
                    "role": "user",
                    "content": (
                        f"You are scanning a webpage for a relevant article about {theme_label}.\n\n"
                        f"Page content (truncated):\n{page_text}\n\n"
                        f"Task:\n"
                        f"1. Identify the most relevant, recent article about {theme_label}\n"
                        f"2. Check whether it appears to be behind a paywall\n"
                        f"3. If a suitable, non-paywalled article exists, respond in this exact format:\n"
                        f"FOUND|<article title>|<article url>|<one sentence summary>\n"
                        f"4. If no suitable article exists, respond exactly: NONE\n\n"
                        f"Respond with FOUND or NONE only. No other text."
                    )
                }]
            )

            result = assessment.content[0].text.strip()
            if result.startswith("FOUND|"):
                parts = result.split("|")
                if len(parts) == 4:
                    logger.info(f"Article found: {parts[1]}")
                    return {
                        "title":   parts[1],
                        "url":     parts[2],
                        "summary": parts[3]
                    }
        except Exception as e:
            logger.warning(f"Error scanning {source_url}: {e}")
            continue

    logger.info("No suitable article found — falling back to Mode 2.")
    return None


# ── Claude prompt — Mode 1 (research-anchored) ───────────────────────────────
def build_research_prompt(post: dict, article: dict) -> str:
    return (
        f"Draft a LinkedIn post for publication on {post['date']} at {post['time_sast']} SAST.\n\n"
        f"Theme: {post['theme']}\n\n"
        f"Supporting article:\n"
        f"Title: {article['title']}\n"
        f"URL: {article['url']}\n"
        f"Summary: {article['summary']}\n\n"
        f"LinkedIn copywriting rules — follow these precisely:\n"
        f"1. HOOK (line 1): Open with a pattern-interrupt. Use one of: a counterintuitive statement, "
        f"a specific percentage or number, or a direct challenge to a common assumption. "
        f"No preamble. No scene-setting. The first line must stop the scroll.\n"
        f"2. BODY: Lead with Carl's own insight or observation — do not summarise the article. "
        f"Use the article as supporting evidence only. "
        f"Reference the source naturally (e.g. 'Research from MIT Sloan confirms...'). "
        f"Where statistics are used, express them as percentages rather than absolute figures — "
        f"percentages resonate more strongly with an SMME audience.\n"
        f"3. CLOSE: End with a single question that prompts reflection, or a clear, specific takeaway.\n"
        f"4. HASHTAGS: Two or three relevant hashtags on the final line.\n"
        f"5. LENGTH: 150–250 words. First person. No bullet points. No AI hype.\n"
        f"6. SOURCE LINK: Do NOT include the URL in the post body. "
        f"Instead, add a section headed 'FIRST COMMENT:' after the post with:\n"
        f"Source: \"{article['title']}\" — {article['url']}\n\n"
        f"Follow all voice and tone guidelines in your system prompt.\n"
        f"Output the post and first comment section only. No preamble."
    )


# ── Claude prompt — Mode 2 (personal insight) ────────────────────────────────
def build_insight_prompt(post: dict) -> str:
    return (
        f"Draft a LinkedIn post for publication on {post['date']} at {post['time_sast']} SAST.\n\n"
        f"Theme: {post['theme']}\n\n"
        f"No external article is available. Draw entirely on the founder's consulting "
        f"experience and client observations as described in your system prompt.\n\n"
        f"LinkedIn copywriting rules — follow these precisely:\n"
        f"1. HOOK (line 1): Open with a pattern-interrupt. Use one of: a counterintuitive statement, "
        f"a specific percentage or number from direct experience, or a direct challenge to a common "
        f"assumption. No preamble. No scene-setting. The first line must stop the scroll.\n"
        f"2. BODY: Ground the post in a specific, concrete client observation. "
        f"Avoid generalisations. One clear insight, developed with enough detail to be credible.\n"
        f"3. CLOSE: End with a single question that prompts reflection, or a clear, specific takeaway.\n"
        f"4. HASHTAGS: Two or three relevant hashtags on the final line.\n"
        f"5. LENGTH: 150–250 words. First person. No bullet points. No AI hype.\n\n"
        f"Follow all voice and tone guidelines in your system prompt.\n"
        f"Output the post content only. No preamble."
    )


# ── Draft file builder ────────────────────────────────────────────────────────
def build_draft_content(post: dict, post_body: str, mode: str) -> tuple[str, str]:
    date_slug  = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    theme_slug = (
        post["theme"]
        .lower()
        .split("—")[0]
        .strip()
        .replace(" ", "-")
        .replace("&", "and")[:40]
    )
    filename = f"{date_slug}_{theme_slug}.md"
    content  = (
        f"---\n"
        f"date: {date_slug}\n"
        f"publish_date: {post['publish_date']}\n"
        f"publish_time: {post['time_sast']} SAST\n"
        f"theme: {post['theme']}\n"
        f"mode: {mode}\n"
        f"status: Draft\n"
        f"---\n\n"
        f"# Draft — {post['date']}\n\n"
        f"---\n\n"
        f"{post_body}\n"
    )
    return filename, content


# ── Email builder ─────────────────────────────────────────────────────────────
def build_email_body(post: dict, filename: str, mode: str, article: dict | None) -> tuple[str, str]:
    theme_short = post["theme"].split("—")[0].strip()
    subject = f"Draft ready for review — {theme_short} — {post['date']}"

    mode_note = (
        f"<p><strong>Mode:</strong> Research-anchored — article: <em>{article['title']}</em></p>"
        if mode == "Mode 1 — Research-anchored" and article
        else "<p><strong>Mode:</strong> Personal insight — no external article found this cycle.</p>"
    )

    body = f"""
    <p>Hi Carl,</p>
    <p>A new LinkedIn post draft is ready for your review.</p>
    <table>
      <tr><td><strong>Scheduled date:</strong></td><td>{post['date']}</td></tr>
      <tr><td><strong>Publish time:</strong></td><td>{post['time_sast']} SAST</td></tr>
      <tr><td><strong>Theme:</strong></td><td>{post['theme']}</td></tr>
      <tr><td><strong>Draft file:</strong></td><td>{filename}</td></tr>
    </table>
    {mode_note}
    <br>
    <p><strong>To approve:</strong> Move the file from <code>/drafts/</code> to <code>/approved/</code> in OneDrive.</p>
    <p><strong>To reject:</strong> Move the file to <code>/feedback/</code> and add a note.</p>
    <br>
    <p>Integrand BI Content Workflow</p>
    """
    return subject, body


# ── Main entry point (called from function_app.py) ────────────────────────────
def main(timer: func.TimerRequest) -> None:
    logger.info("Draft Generator triggered.")

    load_env()

    if timer.past_due:
        logger.warning("Timer is past due — running now.")

    # ── Confirm valid trigger day (Mon/Tue/Wed only) ──────────────────────────
    today_weekday = datetime.now(timezone.utc).weekday()
    if today_weekday not in TRIGGER_DAYS:
        logger.info(f"Not a trigger day (weekday={today_weekday}). Exiting.")
        return

    # ── Initialise credentials ────────────────────────────────────────────────
    credential    = DefaultAzureCredential()
    kv_client     = SecretClient(vault_url=KEY_VAULT_URL, credential=credential)
    graph_token   = get_graph_token(kv_client)

    # ── Read content calendar ─────────────────────────────────────────────────
    logger.info("Reading content calendar from OneDrive.")
    calendar_content = read_onedrive_file(graph_token, CALENDAR_FILENAME)

    post = get_next_post(calendar_content)
    if not post:
        logger.info("No post due in 2 days. Exiting.")
        return

    logger.info(f"Post found: {post['theme']} — {post['date']}")

    # ── Initialise Claude ─────────────────────────────────────────────────────
    api_key       = get_secret(kv_client, "anthropic-api-key")
    claude_client = anthropic.Anthropic(api_key=api_key)

    # ── Research phase ────────────────────────────────────────────────────────
    theme_slug = get_theme_slug(post["theme"])
    article    = find_relevant_article(theme_slug, claude_client)

    # ── Load CLAUDE.md system prompt ──────────────────────────────────────────
    logger.info("Reading CLAUDE.md from OneDrive.")
    claude_md = read_onedrive_file(graph_token, CLAUDE_MD_FILENAME)

    # ── Generate draft ────────────────────────────────────────────────────────
    if article:
        logger.info("Mode 1: Research-anchored.")
        mode   = "Mode 1 — Research-anchored"
        prompt = build_research_prompt(post, article)
    else:
        logger.info("Mode 2: Personal insight.")
        mode   = "Mode 2 — Personal insight"
        prompt = build_insight_prompt(post)

    message = claude_client.messages.create(
        model="claude-opus-4-8",
        max_tokens=1024,
        system=claude_md,
        messages=[{"role": "user", "content": prompt}]
    )
    post_body = message.content[0].text
    logger.info("Draft generated.")

    # ── Save to OneDrive ──────────────────────────────────────────────────────
    filename, draft_content = build_draft_content(post, post_body, mode)
    write_onedrive_file(graph_token, "drafts", filename, draft_content)

    # ── Send notification email ───────────────────────────────────────────────
    subject, email_body = build_email_body(post, filename, mode, article)
    send_notification_email(graph_token, subject, email_body)
