"""
Integrand BI — LinkedIn Content Workflow
Publisher — core logic

Called by function_app.py on a timer trigger.
Runs hourly at 07:00–14:00 UTC (09:00–16:00 SAST) on Wednesday, Thursday, and Friday.

Steps:
  1. List files in OneDrive /approved/
  2. Find a file whose publish_date matches today and publish_time has been reached
  3. Enforce 7-day minimum gap since last publish (by inspecting /published/)
  4. Parse the post body and optional FIRST COMMENT section
  5. Post to LinkedIn via the LinkedIn Posts API
  6. Post first comment (if present) via LinkedIn Comments API — best effort
  7. Archive the file: write to /published/ with status=Published, delete from /approved/
  8. Send confirmation email to user@example.com

Key Vault secrets required:
  - graph-client-id, graph-tenant-id, graph-client-secret  (Microsoft Graph)
  - linkedin-access-token  (member OAuth token, expires every 60 days — renew manually)
  - linkedin-person-urn    (e.g. urn:li:person:XXXXXXXXXX)

Author: Claude (Integrand BI Content Workflow)
Version: 1.0
Date: June 2026
"""

import logging
import os
import re
import html
import requests
from datetime import datetime, timezone, timedelta
import azure.functions as func
from azure.identity import DefaultAzureCredential
from azure.keyvault.secrets import SecretClient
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
GRAPH_ENDPOINT    = "https://graph.microsoft.com/v1.0"
GRAPH_USER        = os.environ.get("GRAPH_USER_EMAIL", "user@example.com")
LINKEDIN_API_BASE = "https://api.linkedin.com"
# LinkedIn versions APIs as YYYYMM and sunsets each one ~12 months after release.
# Read from an app setting so it can be bumped yearly WITHOUT a code redeploy.
# Safe to read at import time: .get() with a default never raises, so indexing is
# unaffected even if the setting is absent.
LINKEDIN_VERSION  = os.environ.get("LINKEDIN_API_VERSION", "202605")

# Minimum days between published posts
MIN_GAP_DAYS = 7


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


# ── Microsoft Graph: list files in an OneDrive folder ────────────────────────
def list_onedrive_folder(graph_token: str, folder: str) -> list[dict]:
    path = f"{ONEDRIVE_BASE_PATH}/{folder}".lstrip("/")
    url  = f"{GRAPH_ENDPOINT}/users/{GRAPH_USER}/drive/root:/{path}:/children"
    response = requests.get(
        url,
        headers={"Authorization": f"Bearer {graph_token}"},
        timeout=30
    )
    if response.status_code == 404:
        return []
    response.raise_for_status()
    return response.json().get("value", [])


# ── Microsoft Graph: read file content ───────────────────────────────────────
def read_onedrive_file(graph_token: str, folder: str, filename: str) -> str:
    path = f"{ONEDRIVE_BASE_PATH}/{folder}/{filename}".lstrip("/")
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
    logger.info(f"File written to OneDrive: {path}")


# ── Microsoft Graph: delete file by item ID ───────────────────────────────────
def delete_onedrive_item(graph_token: str, item_id: str) -> None:
    url = f"{GRAPH_ENDPOINT}/users/{GRAPH_USER}/drive/items/{item_id}"
    response = requests.delete(
        url,
        headers={"Authorization": f"Bearer {graph_token}"},
        timeout=30
    )
    response.raise_for_status()
    logger.info(f"Deleted OneDrive item: {item_id}")


# ── Microsoft Graph: send email ───────────────────────────────────────────────
def send_email(graph_token: str, subject: str, body_html: str) -> None:
    url = f"{GRAPH_ENDPOINT}/users/{GRAPH_USER}/sendMail"
    payload = {
        "message": {
            "subject": subject,
            "body": {"contentType": "HTML", "content": body_html},
            "toRecipients": [{"emailAddress": {"address": NOTIFICATION_EMAIL}}]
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
    logger.info(f"Email sent to {NOTIFICATION_EMAIL}: {subject}")


# ── Frontmatter parser ────────────────────────────────────────────────────────
def parse_frontmatter(content: str) -> dict:
    if not content.startswith("---"):
        return {}
    end = content.find("---", 3)
    if end == -1:
        return {}
    fm_block = content[3:end].strip()
    result = {}
    for line in fm_block.splitlines():
        if ":" in line:
            key, _, value = line.partition(":")
            result[key.strip()] = value.strip()
    return result


# ── Post body extractor ───────────────────────────────────────────────────────
def extract_post_body(content: str) -> tuple[str, str | None]:
    """
    Returns (post_text, first_comment_text).
    Strips frontmatter and the # Draft heading, then splits on FIRST COMMENT:.
    """
    if content.startswith("---"):
        end = content.find("---", 3)
        body = content[end + 3:].strip() if end != -1 else content
    else:
        body = content

    lines = body.splitlines()
    if lines and lines[0].startswith("#"):
        lines = lines[1:]
    body = "\n".join(lines).strip()
    if body.startswith("---"):
        body = body[3:].strip()

    if "FIRST COMMENT:" in body:
        parts = body.split("FIRST COMMENT:", 1)
        return parts[0].strip(), parts[1].strip()

    return body.strip(), None


# ── Publish time reached? ─────────────────────────────────────────────────────
def publish_time_reached(publish_time_str: str, now_utc: datetime) -> bool:
    """
    True if the SAST publish time has been reached.
    Parses "10:00 SAST", converts to UTC (SAST = UTC+2), compares against now_utc.
    Defaults to True on parse failure so a malformed time doesn't block publishing.
    """
    try:
        time_part  = publish_time_str.replace("SAST", "").strip()
        pub_hour, pub_minute = map(int, time_part.split(":"))
        pub_utc_hour   = pub_hour - 2  # SAST to UTC
        pub_utc_minute = pub_minute
        return (now_utc.hour, now_utc.minute) >= (pub_utc_hour, pub_utc_minute)
    except Exception as e:
        logger.warning(f"Could not parse publish_time '{publish_time_str}': {e}. Proceeding.")
        return True


# ── 7-day gap checker ─────────────────────────────────────────────────────────
def get_last_publish_date(graph_token: str) -> datetime | None:
    """
    Reads /published/ and returns the publish_date of the most recently published file.
    Returns None if /published/ is empty or unreadable.
    """
    files = list_onedrive_folder(graph_token, "published")
    md_files = [f for f in files if f.get("name", "").endswith(".md")]
    if not md_files:
        return None

    md_files.sort(key=lambda f: f.get("lastModifiedDateTime", ""), reverse=True)

    for file_item in md_files:
        try:
            content = read_onedrive_file(graph_token, "published", file_item["name"])
            fm = parse_frontmatter(content)
            date_str = fm.get("publish_date", "")
            if date_str:
                return datetime.strptime(date_str, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        except Exception as e:
            logger.warning(f"Could not read publish_date from {file_item['name']}: {e}")
            continue

    return None


# ── LinkedIn: post content ────────────────────────────────────────────────────
def post_to_linkedin(access_token: str, person_urn: str, post_text: str) -> str:
    """
    Creates a public LinkedIn post. Returns the post URN from the response header.
    """
    url = f"{LINKEDIN_API_BASE}/rest/posts"
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
        "X-Restli-Protocol-Version": "2.0.0",
        "LinkedIn-Version": LINKEDIN_VERSION,
    }
    payload = {
        "author": person_urn,
        "commentary": post_text,
        "visibility": "PUBLIC",
        "distribution": {
            "feedDistribution": "MAIN_FEED",
            "targetEntities": [],
            "thirdPartyDistributionChannels": []
        },
        "lifecycleState": "PUBLISHED",
        "isReshareDisabledByAuthor": False
    }
    response = requests.post(url, headers=headers, json=payload, timeout=30)
    if not response.ok:
        # LinkedIn puts the actual reason in the body — surface it before raising.
        logger.error(
            f"LinkedIn /rest/posts failed: HTTP {response.status_code} "
            f"(version {LINKEDIN_VERSION}). Response: {response.text}"
        )
        response.raise_for_status()
    post_urn = response.headers.get("x-restli-id", "")
    logger.info(f"LinkedIn post created: {post_urn}")
    return post_urn


# ── LinkedIn: post first comment ──────────────────────────────────────────────
def post_first_comment(access_token: str, person_urn: str, post_urn: str, comment_text: str) -> None:
    encoded_urn = requests.utils.quote(post_urn, safe="")
    url = f"{LINKEDIN_API_BASE}/v2/socialActions/{encoded_urn}/comments"
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
        "X-Restli-Protocol-Version": "2.0.0",
    }
    payload = {
        "actor": person_urn,
        "message": {"text": comment_text}
    }
    response = requests.post(url, headers=headers, json=payload, timeout=30)
    if not response.ok:
        logger.error(
            f"LinkedIn comment failed: HTTP {response.status_code}. "
            f"Response: {response.text}"
        )
        response.raise_for_status()
    logger.info("First comment posted to LinkedIn.")


# ── File archiver ─────────────────────────────────────────────────────────────
def archive_file(
    graph_token: str,
    item_id: str,
    filename: str,
    content: str,
    post_urn: str
) -> None:
    """
    Writes the file to /published/ with updated status, appends the LinkedIn URN,
    then deletes the original from /approved/.
    """
    content = re.sub(r"^status:.*$", "status: Published", content, flags=re.MULTILINE)
    content = content.rstrip() + f"\nlinkedin_urn: {post_urn}\n"
    write_onedrive_file(graph_token, "published", filename, content)
    delete_onedrive_item(graph_token, item_id)
    logger.info(f"Archived to /published/: {filename}")


# ── Confirmation email ────────────────────────────────────────────────────────
def build_confirmation_email(filename: str, post_urn: str, first_comment: str | None) -> str:
    first_comment_block = ""
    if first_comment:
        escaped = html.escape(first_comment)
        first_comment_block = f"""
        <hr>
        <p><strong>Post this as your first comment immediately after publishing:</strong></p>
        <pre style="background:#f5f5f5;padding:12px;border-radius:4px;">{escaped}</pre>
        """

    return f"""
    <p>Hi Carl,</p>
    <p>Your LinkedIn post has been published successfully.</p>
    <table>
      <tr><td><strong>File:</strong></td><td>{filename}</td></tr>
      <tr><td><strong>LinkedIn URN:</strong></td><td>{post_urn}</td></tr>
    </table>
    {first_comment_block}
    <br>
    <p>The file has been archived to <code>/published/</code>.</p>
    <p>Integrand BI Content Workflow</p>
    """


# ── Main entry point (called from function_app.py) ────────────────────────────
def main(timer: func.TimerRequest) -> None:
    logger.info("Publisher triggered.")

    load_env()

    if timer.past_due:
        logger.warning("Timer is past due — running now.")

    now_utc   = datetime.now(timezone.utc)
    today_str = now_utc.strftime("%Y-%m-%d")

    # ── Initialise credentials ────────────────────────────────────────────────
    credential  = DefaultAzureCredential()
    kv_client   = SecretClient(vault_url=KEY_VAULT_URL, credential=credential)
    graph_token = get_graph_token(kv_client)

    # ── Find a file in /approved/ ready to publish today ─────────────────────
    approved_files = list_onedrive_folder(graph_token, "approved")
    md_files = [f for f in approved_files if f.get("name", "").endswith(".md")]

    if not md_files:
        logger.info("No approved files. Exiting.")
        return

    logger.info(f"{len(md_files)} approved file(s) found.")

    target_item    = None
    target_content = None

    for file_item in md_files:
        filename = file_item["name"]
        try:
            content = read_onedrive_file(graph_token, "approved", filename)
        except Exception as e:
            logger.warning(f"Could not read {filename}: {e}")
            continue

        fm = parse_frontmatter(content)
        publish_date = fm.get("publish_date", "")
        publish_time = fm.get("publish_time", "")

        if publish_date != today_str:
            logger.info(f"{filename}: publish_date '{publish_date}' is not today. Skipping.")
            continue

        if not publish_time_reached(publish_time, now_utc):
            logger.info(f"{filename}: publish_time '{publish_time}' not yet reached. Skipping.")
            continue

        target_item    = file_item
        target_content = content
        break

    if not target_item:
        logger.info("No file is ready to publish at this time.")
        return

    # ── Enforce 7-day gap ─────────────────────────────────────────────────────
    last_pub = get_last_publish_date(graph_token)
    if last_pub:
        gap_days = (now_utc - last_pub).days
        if gap_days < MIN_GAP_DAYS:
            logger.info(
                f"7-day gap not met: last publish was {gap_days} day(s) ago. "
                f"'{target_item['name']}' will remain in /approved/."
            )
            return

    # ── Extract post body ─────────────────────────────────────────────────────
    post_text, first_comment = extract_post_body(target_content)
    if not post_text:
        logger.error(f"Empty post body in {target_item['name']}. Aborting.")
        return

    # ── Post to LinkedIn ──────────────────────────────────────────────────────
    linkedin_token  = get_secret(kv_client, "linkedin-access-token")
    linkedin_person = get_secret(kv_client, "linkedin-person-urn")

    post_urn = post_to_linkedin(linkedin_token, linkedin_person, post_text)

    # ── Post first comment (best effort — does not block archiving on failure) ─
    if first_comment and post_urn:
        try:
            post_first_comment(linkedin_token, linkedin_person, post_urn, first_comment)
        except Exception as e:
            logger.warning(f"First comment failed (non-fatal): {e}")

    # ── Archive file ──────────────────────────────────────────────────────────
    archive_file(
        graph_token,
        item_id=target_item["id"],
        filename=target_item["name"],
        content=target_content,
        post_urn=post_urn
    )

    # ── Confirmation email ────────────────────────────────────────────────────
    email_body = build_confirmation_email(target_item["name"], post_urn, first_comment)
    send_email(
        graph_token,
        subject=f"LinkedIn post published — {target_item['name']}",
        body_html=email_body
    )

    logger.info(f"Done. Published: {target_item['name']} | URN: {post_urn}")
