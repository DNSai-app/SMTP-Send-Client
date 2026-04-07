"""
Email message builder with RFC 2822 compliance and MIME support.
Handles plain text, HTML, and multipart/alternative messages.
"""

import re
import uuid
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formatdate, make_msgid, formataddr


def detect_html(body):
    """
    Detect if the body content is HTML.
    Uses multiple heuristics matching the macOS version.
    """
    if not body:
        return False
    lower = body.lower().strip()
    # Check for DOCTYPE
    if "<!doctype html" in lower:
        return True
    # Check for <html tag
    if "<html" in lower:
        return True
    # Check for common HTML tags
    common_tags = ["<div", "<table", "<p>", "<p ", "<span", "<body",
                   "<head", "<style", "<h1", "<h2", "<h3", "<br", "<img",
                   "<a ", "<a>", "<ul", "<ol", "<li", "<td", "<tr", "<th"]
    for tag in common_tags:
        if tag in lower:
            return True
    # Check for closing tags via regex
    if re.search(r"</\w+>", body):
        return True
    return False


def strip_html(html):
    """
    Convert HTML to plain text for the multipart/alternative fallback.
    """
    text = html
    # Remove script and style blocks
    text = re.sub(r"<script[^>]*>.*?</script>", "", text, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<style[^>]*>.*?</style>", "", text, flags=re.DOTALL | re.IGNORECASE)
    # Convert <br> to newlines
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.IGNORECASE)
    # Convert closing block-level tags to newlines
    text = re.sub(r"</(?:p|div|h[1-6]|li|tr|blockquote)>", "\n", text, flags=re.IGNORECASE)
    # Strip all remaining HTML tags
    text = re.sub(r"<[^>]+>", "", text)
    # Decode common HTML entities
    text = text.replace("&nbsp;", " ")
    text = text.replace("&amp;", "&")
    text = text.replace("&lt;", "<")
    text = text.replace("&gt;", ">")
    text = text.replace("&quot;", '"')
    text = text.replace("&#39;", "'")
    # Collapse excessive newlines
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def validate_email(email):
    """Validate an email address format."""
    if not email or not email.strip():
        return False
    pattern = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
    return bool(re.match(pattern, email.strip()))


def parse_recipients(raw):
    """
    Parse a raw recipient string into a list of email addresses.
    Splits on comma, semicolon, space, tab, newline.
    Deduplicates while preserving order.
    """
    if not raw:
        return []
    # Split on common delimiters
    parts = re.split(r"[,;\s\t\n\r]+", raw.strip())
    seen = set()
    result = []
    for part in parts:
        addr = part.strip()
        if addr and addr not in seen:
            seen.add(addr)
            result.append(addr)
    return result


def build_mime_message(from_name, from_email, recipients, subject, body, content_type="auto"):
    """
    Build a MIME email message.

    Args:
        from_name: Sender display name
        from_email: Sender email address
        recipients: List of recipient addresses
        subject: Email subject
        body: Email body content
        content_type: 'auto', 'plain', or 'html'

    Returns:
        email.mime.base.MIMEBase message object
    """
    is_html = False
    if content_type == "auto":
        is_html = detect_html(body)
    elif content_type == "html":
        is_html = True

    # Build From header
    from_header = formataddr((from_name, from_email)) if from_name else from_email

    # Build To header
    to_header = ", ".join(recipients)

    # Generate Message-ID
    domain = from_email.split("@")[-1] if "@" in from_email else "localhost"
    message_id = f"<{uuid.uuid4()}@{domain}>"

    if is_html:
        # Multipart/alternative: plain text fallback + HTML
        msg = MIMEMultipart("alternative")
        plain_body = strip_html(body)
        part_plain = MIMEText(plain_body, "plain", "utf-8")
        part_html = MIMEText(body, "html", "utf-8")
        msg.attach(part_plain)
        msg.attach(part_html)
    else:
        msg = MIMEText(body, "plain", "utf-8")

    msg["From"] = from_header
    msg["To"] = to_header
    msg["Subject"] = subject
    msg["Date"] = formatdate(localtime=True)
    msg["Message-ID"] = message_id
    msg["X-Mailer"] = "SMTP Send Client v1.0 (Python CLI)"
    msg["MIME-Version"] = "1.0"

    return msg
