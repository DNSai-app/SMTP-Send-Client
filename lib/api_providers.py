"""
API provider integrations for sending email via HTTP APIs.
Supports major email service providers as an alternative to direct SMTP.

Requires the 'requests' library: pip install requests
"""

import json
import time
import hashlib
import hmac
from datetime import datetime, timezone
from urllib.parse import quote

from lib.colors import (
    log_success, log_error, log_hint, log_info, log_step,
    c, dim, BOLD, BRIGHT_WHITE, BRIGHT_CYAN, YELLOW, GREEN, RED
)
from lib.email_builder import detect_html, strip_html

try:
    import requests
    HAS_REQUESTS = True
except ImportError:
    HAS_REQUESTS = False


# Provider definitions: (key, display_name, required_fields)
# Each required_field is (field_key, display_name, is_secret, hint)
PROVIDERS = {
    "sendgrid": {
        "name": "SendGrid",
        "fields": [
            ("api_key", "API Key", True, "Starts with 'SG.' — find it at app.sendgrid.com → Settings → API Keys"),
        ],
    },
    "mailgun": {
        "name": "Mailgun",
        "fields": [
            ("api_key", "API Key", True, "Find at app.mailgun.com → Settings → API Keys"),
            ("domain", "Sending Domain", False, "e.g., mg.yourdomain.com"),
        ],
    },
    "postmark": {
        "name": "Postmark",
        "fields": [
            ("server_token", "Server API Token", True, "Find in your Postmark server settings"),
        ],
    },
    "brevo": {
        "name": "Brevo (Sendinblue)",
        "fields": [
            ("api_key", "API Key", True, "Find at app.brevo.com → SMTP & API → API Keys"),
        ],
    },
    "mailjet": {
        "name": "Mailjet",
        "fields": [
            ("api_key", "API Key (Public)", False, "Find at app.mailjet.com → Account → API Keys"),
            ("secret_key", "Secret Key", True, "The private/secret API key"),
        ],
    },
    "elasticemail": {
        "name": "Elastic Email",
        "fields": [
            ("api_key", "API Key", True, "Find at elasticemail.com → Settings → API"),
        ],
    },
    "sparkpost": {
        "name": "SparkPost",
        "fields": [
            ("api_key", "API Key", True, "Find at app.sparkpost.com → Account → API Keys"),
        ],
    },
    "smtp2go": {
        "name": "SMTP2GO",
        "fields": [
            ("api_key", "API Key", True, "Find at app.smtp2go.com → Settings → API Keys"),
        ],
    },
    "amazon_ses": {
        "name": "Amazon SES",
        "fields": [
            ("access_key_id", "AWS Access Key ID", False, "IAM user access key with SES permissions"),
            ("secret_access_key", "AWS Secret Access Key", True, "IAM user secret key"),
            ("region", "AWS Region", False, "e.g., us-east-1, eu-west-1"),
        ],
    },
    "sendpulse": {
        "name": "SendPulse",
        "fields": [
            ("client_id", "Client ID", False, "OAuth2 client ID from sendpulse.com → Settings → API"),
            ("client_secret", "Client Secret", True, "OAuth2 client secret"),
        ],
    },
    "socketlabs": {
        "name": "SocketLabs",
        "fields": [
            ("server_id", "Server ID", False, "Your SocketLabs server ID"),
            ("api_key", "API Key", True, "Find in your SocketLabs dashboard"),
        ],
    },
    "campaignmonitor": {
        "name": "Campaign Monitor",
        "fields": [
            ("api_key", "API Key", True, "Find at campaignmonitor.com → Account Settings → API Keys"),
            ("smart_email_id", "Smart Email ID", False, "The ID of the transactional smart email"),
        ],
    },
}

# AWS SES regions
AWS_REGIONS = [
    "us-east-1", "us-east-2", "us-west-1", "us-west-2",
    "eu-west-1", "eu-west-2", "eu-west-3", "eu-central-1",
    "ap-south-1", "ap-southeast-1", "ap-southeast-2", "ap-northeast-1",
    "ap-northeast-2", "ca-central-1",
]


def check_requests_available():
    """Check if the requests library is installed."""
    if not HAS_REQUESTS:
        log_error("The 'requests' library is required for API providers.")
        log_hint("Install it with: pip install requests")
        return False
    return True


def list_providers():
    """Return list of (key, name) tuples for all providers."""
    return [(k, v["name"]) for k, v in PROVIDERS.items()]


def get_provider(key):
    """Get provider info by key."""
    return PROVIDERS.get(key)


def send_via_api(provider_key, credentials, from_name, from_email, recipients, subject, body):
    """
    Send an email via an API provider.

    Args:
        provider_key: Provider identifier
        credentials: Dict of credential values
        from_name: Sender display name
        from_email: Sender email address
        recipients: List of recipient addresses
        subject: Email subject
        body: Email body

    Returns:
        (success: bool, message: str)
    """
    if not check_requests_available():
        return False, "requests library not installed"

    is_html = detect_html(body)
    start = time.time()

    senders = {
        "sendgrid": _send_sendgrid,
        "mailgun": _send_mailgun,
        "postmark": _send_postmark,
        "brevo": _send_brevo,
        "mailjet": _send_mailjet,
        "elasticemail": _send_elasticemail,
        "sparkpost": _send_sparkpost,
        "smtp2go": _send_smtp2go,
        "amazon_ses": _send_ses,
        "sendpulse": _send_sendpulse,
        "socketlabs": _send_socketlabs,
        "campaignmonitor": _send_campaignmonitor,
    }

    sender_fn = senders.get(provider_key)
    if not sender_fn:
        return False, f"Unknown provider: {provider_key}"

    log_step(f"Sending via {PROVIDERS[provider_key]['name']} API...")

    try:
        ok, msg = sender_fn(credentials, from_name, from_email, recipients, subject, body, is_html)
        elapsed = time.time() - start
        if ok:
            log_success(f"Sent via {PROVIDERS[provider_key]['name']} in {elapsed:.2f}s")
        else:
            log_error(f"Failed: {msg}")
        return ok, msg
    except Exception as e:
        elapsed = time.time() - start
        log_error(f"API error: {type(e).__name__}: {e}")
        return False, str(e)


# ─── Provider Implementations ───────────────────────────────────────────────

def _send_sendgrid(creds, from_name, from_email, recipients, subject, body, is_html):
    payload = {
        "personalizations": [{"to": [{"email": r} for r in recipients]}],
        "from": {"email": from_email, "name": from_name},
        "subject": subject,
        "content": [{"type": "text/html" if is_html else "text/plain", "value": body}],
    }
    if is_html:
        payload["content"].insert(0, {"type": "text/plain", "value": strip_html(body)})

    r = requests.post(
        "https://api.sendgrid.com/v3/mail/send",
        json=payload,
        headers={"Authorization": f"Bearer {creds['api_key']}", "Content-Type": "application/json"},
        timeout=20,
    )
    if r.status_code in (200, 201, 202):
        return True, f"Accepted (HTTP {r.status_code})"
    return False, f"HTTP {r.status_code}: {r.text[:300]}"


def _send_mailgun(creds, from_name, from_email, recipients, subject, body, is_html):
    domain = creds["domain"]
    data = {
        "from": f"{from_name} <{from_email}>" if from_name else from_email,
        "to": recipients,
        "subject": subject,
    }
    if is_html:
        data["html"] = body
        data["text"] = strip_html(body)
    else:
        data["text"] = body

    r = requests.post(
        f"https://api.mailgun.net/v3/{domain}/messages",
        auth=("api", creds["api_key"]),
        data=data,
        timeout=20,
    )
    if r.status_code == 200:
        return True, f"Accepted: {r.json().get('message', '')}"
    return False, f"HTTP {r.status_code}: {r.text[:300]}"


def _send_postmark(creds, from_name, from_email, recipients, subject, body, is_html):
    payload = {
        "From": f"{from_name} <{from_email}>" if from_name else from_email,
        "To": ", ".join(recipients),
        "Subject": subject,
    }
    if is_html:
        payload["HtmlBody"] = body
        payload["TextBody"] = strip_html(body)
    else:
        payload["TextBody"] = body

    r = requests.post(
        "https://api.postmarkapp.com/email",
        json=payload,
        headers={"X-Postmark-Server-Token": creds["server_token"], "Content-Type": "application/json"},
        timeout=20,
    )
    if r.status_code == 200:
        data = r.json()
        return True, f"MessageID: {data.get('MessageID', 'N/A')}"
    return False, f"HTTP {r.status_code}: {r.text[:300]}"


def _send_brevo(creds, from_name, from_email, recipients, subject, body, is_html):
    payload = {
        "sender": {"name": from_name, "email": from_email},
        "to": [{"email": r} for r in recipients],
        "subject": subject,
    }
    if is_html:
        payload["htmlContent"] = body
        payload["textContent"] = strip_html(body)
    else:
        payload["textContent"] = body

    r = requests.post(
        "https://api.brevo.com/v3/smtp/email",
        json=payload,
        headers={"api-key": creds["api_key"], "Content-Type": "application/json"},
        timeout=20,
    )
    if r.status_code in (200, 201):
        return True, f"Accepted: {r.json().get('messageId', 'OK')}"
    return False, f"HTTP {r.status_code}: {r.text[:300]}"


def _send_mailjet(creds, from_name, from_email, recipients, subject, body, is_html):
    payload = {
        "Messages": [{
            "From": {"Email": from_email, "Name": from_name},
            "To": [{"Email": r} for r in recipients],
            "Subject": subject,
        }]
    }
    if is_html:
        payload["Messages"][0]["HTMLPart"] = body
        payload["Messages"][0]["TextPart"] = strip_html(body)
    else:
        payload["Messages"][0]["TextPart"] = body

    r = requests.post(
        "https://api.mailjet.com/v3.1/send",
        json=payload,
        auth=(creds["api_key"], creds["secret_key"]),
        timeout=20,
    )
    if r.status_code == 200:
        return True, "Accepted"
    return False, f"HTTP {r.status_code}: {r.text[:300]}"


def _send_elasticemail(creds, from_name, from_email, recipients, subject, body, is_html):
    data = {
        "apikey": creds["api_key"],
        "from": from_email,
        "fromName": from_name,
        "to": ";".join(recipients),
        "subject": subject,
    }
    if is_html:
        data["bodyHtml"] = body
        data["bodyText"] = strip_html(body)
    else:
        data["bodyText"] = body

    r = requests.post(
        "https://api.elasticemail.com/v2/email/send",
        data=data,
        timeout=20,
    )
    if r.status_code == 200:
        resp = r.json()
        if resp.get("success"):
            return True, f"TransactionID: {resp.get('data', {}).get('transactionid', 'N/A')}"
        return False, resp.get("error", "Unknown error")
    return False, f"HTTP {r.status_code}: {r.text[:300]}"


def _send_sparkpost(creds, from_name, from_email, recipients, subject, body, is_html):
    content = {"from": {"name": from_name, "email": from_email}, "subject": subject}
    if is_html:
        content["html"] = body
        content["text"] = strip_html(body)
    else:
        content["text"] = body

    payload = {
        "recipients": [{"address": {"email": r}} for r in recipients],
        "content": content,
    }

    r = requests.post(
        "https://api.sparkpost.com/api/v1/transmissions",
        json=payload,
        headers={"Authorization": creds["api_key"], "Content-Type": "application/json"},
        timeout=20,
    )
    if r.status_code == 200:
        return True, "Accepted"
    return False, f"HTTP {r.status_code}: {r.text[:300]}"


def _send_smtp2go(creds, from_name, from_email, recipients, subject, body, is_html):
    payload = {
        "api_key": creds["api_key"],
        "sender": f"{from_name} <{from_email}>" if from_name else from_email,
        "to": recipients,
        "subject": subject,
    }
    if is_html:
        payload["html_body"] = body
        payload["text_body"] = strip_html(body)
    else:
        payload["text_body"] = body

    r = requests.post(
        "https://api.smtp2go.com/v3/email/send",
        json=payload,
        headers={"Content-Type": "application/json"},
        timeout=20,
    )
    if r.status_code == 200:
        data = r.json()
        if data.get("data", {}).get("succeeded", 0) > 0:
            return True, "Accepted"
        return False, data.get("data", {}).get("failures", ["Unknown error"])
    return False, f"HTTP {r.status_code}: {r.text[:300]}"


def _send_ses(creds, from_name, from_email, recipients, subject, body, is_html):
    """Send via Amazon SES v2 API with AWS Signature Version 4."""
    region = creds.get("region", "us-east-1")
    access_key = creds["access_key_id"]
    secret_key = creds["secret_access_key"]

    endpoint = f"https://email.{region}.amazonaws.com/v2/email/outbound-emails"

    dest = {"ToAddresses": recipients}
    content_block = {"Simple": {
        "Subject": {"Data": subject, "Charset": "UTF-8"},
        "Body": {},
    }}
    if is_html:
        content_block["Simple"]["Body"]["Html"] = {"Data": body, "Charset": "UTF-8"}
        content_block["Simple"]["Body"]["Text"] = {"Data": strip_html(body), "Charset": "UTF-8"}
    else:
        content_block["Simple"]["Body"]["Text"] = {"Data": body, "Charset": "UTF-8"}

    payload = {
        "FromEmailAddress": f"{from_name} <{from_email}>" if from_name else from_email,
        "Destination": dest,
        "Content": content_block,
    }

    payload_str = json.dumps(payload)

    # AWS Signature V4
    now = datetime.now(timezone.utc)
    amz_date = now.strftime("%Y%m%dT%H%M%SZ")
    date_stamp = now.strftime("%Y%m%d")
    host = f"email.{region}.amazonaws.com"

    headers_to_sign = {
        "content-type": "application/json",
        "host": host,
        "x-amz-date": amz_date,
    }

    signed_headers = ";".join(sorted(headers_to_sign.keys()))
    canonical_headers = "".join(f"{k}:{v}\n" for k, v in sorted(headers_to_sign.items()))

    payload_hash = hashlib.sha256(payload_str.encode("utf-8")).hexdigest()

    canonical_request = "\n".join([
        "POST",
        "/v2/email/outbound-emails",
        "",
        canonical_headers,
        signed_headers,
        payload_hash,
    ])

    algorithm = "AWS4-HMAC-SHA256"
    scope = f"{date_stamp}/{region}/ses/aws4_request"
    string_to_sign = "\n".join([
        algorithm,
        amz_date,
        scope,
        hashlib.sha256(canonical_request.encode("utf-8")).hexdigest(),
    ])

    def _sign(key, msg):
        return hmac.new(key, msg.encode("utf-8"), hashlib.sha256).digest()

    k_date = _sign(f"AWS4{secret_key}".encode("utf-8"), date_stamp)
    k_region = hmac.new(k_date, region.encode("utf-8"), hashlib.sha256).digest()
    k_service = hmac.new(k_region, b"ses", hashlib.sha256).digest()
    k_signing = hmac.new(k_service, b"aws4_request", hashlib.sha256).digest()

    signature = hmac.new(k_signing, string_to_sign.encode("utf-8"), hashlib.sha256).hexdigest()

    auth_header = (
        f"{algorithm} Credential={access_key}/{scope}, "
        f"SignedHeaders={signed_headers}, "
        f"Signature={signature}"
    )

    r = requests.post(
        endpoint,
        data=payload_str,
        headers={
            "Content-Type": "application/json",
            "Host": host,
            "X-Amz-Date": amz_date,
            "Authorization": auth_header,
        },
        timeout=20,
    )
    if r.status_code == 200:
        data = r.json()
        return True, f"MessageId: {data.get('MessageId', 'N/A')}"
    return False, f"HTTP {r.status_code}: {r.text[:300]}"


def _send_sendpulse(creds, from_name, from_email, recipients, subject, body, is_html):
    """SendPulse uses OAuth2 token exchange first."""
    # Get access token
    token_resp = requests.post(
        "https://api.sendpulse.com/oauth/access_token",
        json={
            "grant_type": "client_credentials",
            "client_id": creds["client_id"],
            "client_secret": creds["client_secret"],
        },
        timeout=20,
    )
    if token_resp.status_code != 200:
        return False, f"OAuth2 token failed: {token_resp.text[:200]}"

    token = token_resp.json().get("access_token")

    payload = {
        "email": {
            "from": {"name": from_name, "email": from_email},
            "to": [{"email": r} for r in recipients],
            "subject": subject,
        }
    }
    if is_html:
        payload["email"]["html"] = body
        payload["email"]["text"] = strip_html(body)
    else:
        payload["email"]["text"] = body

    r = requests.post(
        "https://api.sendpulse.com/smtp/emails",
        json=payload,
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        timeout=20,
    )
    if r.status_code == 200:
        return True, "Accepted"
    return False, f"HTTP {r.status_code}: {r.text[:300]}"


def _send_socketlabs(creds, from_name, from_email, recipients, subject, body, is_html):
    payload = {
        "serverId": creds["server_id"],
        "apiKey": creds["api_key"],
        "messages": [{
            "from": {"emailAddress": from_email, "friendlyName": from_name},
            "to": [{"emailAddress": r} for r in recipients],
            "subject": subject,
        }]
    }
    if is_html:
        payload["messages"][0]["htmlBody"] = body
        payload["messages"][0]["textBody"] = strip_html(body)
    else:
        payload["messages"][0]["textBody"] = body

    r = requests.post(
        "https://inject.socketlabs.com/api/v1/email",
        json=payload,
        headers={"Content-Type": "application/json"},
        timeout=20,
    )
    if r.status_code == 200:
        return True, "Accepted"
    return False, f"HTTP {r.status_code}: {r.text[:300]}"


def _send_campaignmonitor(creds, from_name, from_email, recipients, subject, body, is_html):
    smart_id = creds.get("smart_email_id", "")
    if not smart_id:
        return False, "Smart Email ID is required for Campaign Monitor"

    for rcpt in recipients:
        payload = {
            "To": [rcpt],
            "Data": {},
        }
        r = requests.post(
            f"https://api.createsend.com/api/v3.2/transactional/smartEmail/{smart_id}/send",
            json=payload,
            auth=(creds["api_key"], "x"),
            timeout=20,
        )
        if r.status_code != 202:
            return False, f"HTTP {r.status_code}: {r.text[:300]}"

    return True, "Accepted"
