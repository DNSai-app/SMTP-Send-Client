"""
SMTP diagnostics: error code database, port info, troubleshooting hints,
and comprehensive failure analysis with guided next steps.

This module is the core "educational engine" — it translates raw SMTP
failures into understandable explanations and actionable fixes.
"""

import re

from lib.colors import (
    c, dim, error, warning, info, hint, success, header,
    log_error, log_hint, log_info, log_success,
    separator,
    BOLD, BRIGHT_WHITE, BRIGHT_CYAN, RED, YELLOW, GREEN, DIM, CYAN, MAGENTA
)

# ─── SMTP Error Code Database ───────────────────────────────────────────────

SMTP_ERROR_CODES = {
    # 2xx - Success
    211: ("System Status", "The server is providing its status information."),
    214: ("Help Message", "The server responded with help information."),
    220: ("Service Ready", "The SMTP server is ready to accept connections."),
    221: ("Closing Connection", "The server is closing the connection. This is normal after QUIT."),
    235: ("Authentication Successful", "Your credentials were accepted."),
    250: ("OK / Action Completed", "The requested action was completed successfully."),
    251: ("User Not Local", "The recipient is not local but the server will forward."),
    252: ("Cannot Verify User", "The server cannot verify the user but will attempt delivery."),

    # 3xx - Intermediate
    334: ("Auth Challenge", "The server is requesting authentication credentials."),
    354: ("Start Mail Input", "The server is ready to receive the email body. End with CRLF.CRLF."),

    # 4xx - Temporary Failures (retry may succeed)
    421: ("Service Not Available",
          "The server is temporarily unavailable.\n"
          "\n"
          "What happened:\n"
          "  The server is telling you to try again later. This is a TEMPORARY error.\n"
          "\n"
          "Common causes:\n"
          "  - Server is overloaded or restarting\n"
          "  - Too many simultaneous connections from your IP\n"
          "  - Rate limiting is in effect (you've sent too many emails too fast)\n"
          "  - Greylisting: server intentionally delays first-time senders\n"
          "\n"
          "What to do:\n"
          "  - Wait 1-5 minutes and try again\n"
          "  - If repeated, check if your IP has been temporarily rate-limited\n"
          "  - Check the server logs if you have access"),
    450: ("Mailbox Unavailable",
          "The recipient's mailbox is temporarily unavailable.\n"
          "\n"
          "What happened:\n"
          "  The recipient exists, but their mailbox can't be accessed right now.\n"
          "\n"
          "Common causes:\n"
          "  - Mailbox is locked by another process\n"
          "  - Server-side anti-spam check is still in progress\n"
          "  - Backend database temporarily unreachable\n"
          "\n"
          "What to do:\n"
          "  - Wait a few minutes and retry\n"
          "  - If persistent, the recipient's mailbox may have an issue"),
    451: ("Local Error / Processing Error",
          "The server encountered an internal processing error.\n"
          "\n"
          "What happened:\n"
          "  Something went wrong on the receiving server's side.\n"
          "\n"
          "Common causes:\n"
          "  - DNS lookup failure on the receiving server\n"
          "  - GREYLISTING: This is a very common cause! Many servers intentionally\n"
          "    reject first-time sender/recipient pairs with 451, then accept on retry.\n"
          "    This is a spam-fighting technique, not a real error.\n"
          "  - Backend processing error\n"
          "  - Anti-virus/anti-spam scanner timeout\n"
          "\n"
          "What to do:\n"
          "  - Wait 5-15 minutes and try again (greylisting usually clears in 5-30 min)\n"
          "  - If persistent, check your DNS records (SPF, DKIM, DMARC)\n"
          "  - Check if the receiving server is having issues"),
    452: ("Insufficient Storage",
          "The server has run out of storage space.\n"
          "\n"
          "What happened:\n"
          "  Either the recipient's mailbox is full or the server's disk is full.\n"
          "\n"
          "What to do:\n"
          "  - If you control the server: check disk space (df -h)\n"
          "  - If it's the recipient: let them know their mailbox may be full\n"
          "  - Retry later after space has been freed"),
    455: ("Server Unable to Accept Parameters",
          "The server cannot process the given parameters right now.\n"
          "  This is usually a temporary server-side issue. Try again shortly."),

    # 5xx - Permanent Failures (retry will NOT succeed without changes)
    500: ("Syntax Error / Command Not Recognized",
          "The server did not understand the SMTP command.\n"
          "\n"
          "What happened:\n"
          "  The server received a command it doesn't recognize or can't parse.\n"
          "\n"
          "Common causes:\n"
          "  - Malformed SMTP command sent by the client\n"
          "  - Line too long (SMTP limits lines to 512 characters)\n"
          "  - The server doesn't support the command you sent\n"
          "  - A firewall/proxy is mangling the SMTP traffic\n"
          "\n"
          "What to do:\n"
          "  - If you see this consistently, try a different port or TLS mode\n"
          "  - Check if an SMTP proxy or firewall is interfering"),
    501: ("Syntax Error in Parameters",
          "The command parameters are malformed.\n"
          "\n"
          "What happened:\n"
          "  The SMTP command itself was recognized, but its parameters were wrong.\n"
          "\n"
          "Common causes:\n"
          "  - Invalid email address format in MAIL FROM or RCPT TO\n"
          "  - Special characters in the email address\n"
          "  - Missing angle brackets around the address\n"
          "\n"
          "What to do:\n"
          "  - Double-check your sender and recipient email address formats\n"
          "  - Ensure addresses are standard: user@domain.tld\n"
          "  - Remove any extra characters, spaces, or special symbols"),
    502: ("Command Not Implemented",
          "The server does not support this SMTP command.\n"
          "  Some servers have limited command sets or have disabled certain features.\n"
          "  This is usually not fixable from your side."),
    503: ("Bad Command Sequence",
          "SMTP commands were sent in the wrong order.\n"
          "\n"
          "What happened:\n"
          "  SMTP has a strict command order: EHLO -> AUTH -> MAIL FROM -> RCPT TO -> DATA.\n"
          "  A command was sent out of this sequence.\n"
          "\n"
          "Common causes:\n"
          "  - Sending MAIL FROM before EHLO\n"
          "  - Sending DATA before RCPT TO\n"
          "  - Trying to authenticate after already starting an email transaction\n"
          "  - A pipelining issue where commands overlap\n"
          "\n"
          "What to do:\n"
          "  - This usually indicates a client-side issue — try sending again\n"
          "  - If persistent, there may be an SMTP proxy interfering"),
    504: ("Command Parameter Not Implemented",
          "The server does not support the parameter used with this command.\n"
          "  Try a simpler form of the command.\n"
          "  Example: MAIL FROM without SIZE parameter."),
    530: ("Authentication Required",
          "The server requires you to log in before sending email.\n"
          "\n"
          "What happened:\n"
          "  You tried to send email without authenticating first.\n"
          "  The server requires a username and password.\n"
          "\n"
          "Common causes:\n"
          "  - You skipped authentication (no username/password provided)\n"
          "  - The server requires STARTTLS before it will accept AUTH\n"
          "  - You authenticated but the session was reset\n"
          "\n"
          "What to do:\n"
          "  - Enable authentication and provide your username + password\n"
          "  - Ensure TLS is enabled (many servers require encryption before AUTH)\n"
          "  - Use STARTTLS on port 587 or Implicit SSL on port 465"),
    534: ("Authentication Mechanism Too Weak",
          "The server requires a stronger authentication method.\n"
          "\n"
          "What happened:\n"
          "  The server won't accept plain-text password authentication.\n"
          "  It wants a more secure method like OAuth2 or CRAM-MD5.\n"
          "\n"
          "Common causes:\n"
          "  - Connection is not encrypted (server requires TLS before AUTH)\n"
          "  - Server requires OAuth2 instead of password auth (common with Gmail)\n"
          "  - Server policy blocks basic authentication\n"
          "\n"
          "What to do:\n"
          "  - Switch to an encrypted connection (STARTTLS or Implicit SSL)\n"
          "  - Check if your provider requires OAuth2 or app-specific passwords\n"
          "  - Gmail: Use App Passwords (myaccount.google.com -> Security)"),
    535: ("Authentication Failed",
          "Your credentials were rejected by the server.\n"
          "\n"
          "What happened:\n"
          "  The server did not accept your username/password combination.\n"
          "\n"
          "Common causes:\n"
          "  - Wrong username or password (check for typos, caps lock)\n"
          "  - Account is locked, disabled, or suspended\n"
          "  - App-specific password required:\n"
          "    * Gmail: myaccount.google.com -> Security -> App Passwords\n"
          "    * Microsoft 365: Requires App Password if MFA is on\n"
          "    * Yahoo: Account Security -> Generate App Password\n"
          "  - Two-factor authentication blocking basic SMTP login\n"
          "  - Admin has disabled SMTP AUTH for your account\n"
          "  - SendGrid: username must be the literal text 'apikey'\n"
          "\n"
          "What to do:\n"
          "  - Verify username/password carefully\n"
          "  - Generate an app-specific password from your email provider\n"
          "  - Check your provider's SMTP authentication documentation"),
    538: ("Encryption Required",
          "The server requires an encrypted connection for this action.\n"
          "\n"
          "What happened:\n"
          "  Your connection is unencrypted, but the server demands encryption\n"
          "  before it will accept AUTH or MAIL commands.\n"
          "\n"
          "What to do:\n"
          "  - Switch to STARTTLS (port 587) or Implicit SSL (port 465)\n"
          "  - Ensure your TLS mode setting matches the port"),
    550: ("Mailbox Not Found / Action Not Taken",
          "The recipient address was permanently rejected.\n"
          "\n"
          "What happened:\n"
          "  The server will NOT deliver to this address. This is a PERMANENT error.\n"
          "\n"
          "Common causes:\n"
          "  - The email address does not exist\n"
          "  - Mailbox is disabled or suspended\n"
          "  - RELAY ACCESS DENIED: the server won't relay to external domains.\n"
          "    This usually means you need to authenticate, or you're using\n"
          "    the wrong SMTP server for this recipient.\n"
          "  - Sender is blocked by policy (SPF fail, blacklisted IP)\n"
          "  - The server's anti-spam policy rejected the sender\n"
          "\n"
          "What to do:\n"
          "  - Verify the recipient email address is correct\n"
          "  - If 'relay access denied': make sure you're authenticated\n"
          "  - Check your SPF, DKIM, and DMARC DNS records\n"
          "  - Check if your IP is blacklisted: mxtoolbox.com/blacklists"),
    551: ("User Not Local",
          "The recipient is not on this server and it won't forward the message.\n"
          "\n"
          "What to do:\n"
          "  - Check the recipient's correct mail server via MX records\n"
          "  - Command: dig MX recipientdomain.com"),
    552: ("Message Too Large",
          "The email exceeds the server's maximum message size.\n"
          "\n"
          "What to do:\n"
          "  - Reduce the message body size\n"
          "  - Remove or compress attachments\n"
          "  - Check the server's SIZE limit (shown in EHLO response)\n"
          "  - Some servers limit to 10MB, 25MB, or 50MB"),
    553: ("Invalid Mailbox Name",
          "The email address format is invalid.\n"
          "\n"
          "What to do:\n"
          "  - Check for typos in the email address\n"
          "  - Ensure format is: user@domain.tld\n"
          "  - Remove special characters or spaces"),
    554: ("Transaction Failed",
          "The server rejected the entire email transaction.\n"
          "\n"
          "What happened:\n"
          "  This is a catch-all permanent rejection. The server is refusing\n"
          "  the message outright.\n"
          "\n"
          "Common causes:\n"
          "  - Message flagged as spam by content filter\n"
          "  - Sender IP is on a blacklist (DNSBL/RBL)\n"
          "  - Message content triggered a security/compliance filter\n"
          "  - Missing or failing SPF/DKIM/DMARC authentication\n"
          "  - Sender reputation is too low\n"
          "  - Sending too many emails too fast (rate limiting)\n"
          "\n"
          "What to do:\n"
          "  - Check blacklists: mxtoolbox.com/blacklists\n"
          "  - Verify SPF, DKIM, and DMARC records\n"
          "  - Review message content for spam triggers\n"
          "  - Check sender reputation: senderscore.org"),
    556: ("Domain Does Not Accept Mail",
          "The recipient's domain is not configured to receive email.\n"
          "\n"
          "What to do:\n"
          "  - Check for MX records: dig MX recipientdomain.com\n"
          "  - The domain may have a null MX record (deliberately rejects mail)\n"
          "  - Verify the domain name is spelled correctly"),
}


# ─── Common SMTP Ports ──────────────────────────────────────────────────────

PORT_INFO = {
    25: {
        "name": "SMTP (Standard)",
        "tls": "Usually STARTTLS or None",
        "description": (
            "The original SMTP port, defined in RFC 821 (1982).\n"
            "Traditionally used for server-to-server (MTA-to-MTA) email relay.\n"
            "\n"
            "IMPORTANT: Many ISPs and cloud providers BLOCK port 25 to prevent spam:\n"
            "  - AWS: Blocked by default (can request removal via support ticket)\n"
            "  - Azure: Blocked on new deployments since Nov 2017\n"
            "  - GCP: Blocked on all VM instances\n"
            "  - Most residential ISPs: Blocked for outbound\n"
            "\n"
            "Port 25 is NOT recommended for email submission from applications.\n"
            "Use port 587 (STARTTLS) or 465 (SSL) for sending email."
        ),
        "when_to_use": "Server-to-server relay only. Try 587 or 465 for sending.",
        "common_issues": [
            "Blocked by ISP or cloud provider (most common issue)",
            "May not support or require authentication",
            "Often targeted by spam filters and reputation checks",
            "Connections on port 25 get extra spam scrutiny",
        ],
    },
    465: {
        "name": "SMTPS (Implicit SSL/TLS)",
        "tls": "Implicit SSL/TLS",
        "description": (
            "SMTP over an implicit TLS connection (sometimes called 'SMTPS').\n"
            "The TLS handshake happens IMMEDIATELY upon connection — before any\n"
            "SMTP commands are exchanged. The entire session is encrypted.\n"
            "\n"
            "History: Originally defined for SMTPS, then deprecated, then\n"
            "re-standardized in RFC 8314 (2018) as the recommended submission port.\n"
            "\n"
            "Think of it like HTTPS vs HTTP:\n"
            "  Port 465 (Implicit SSL) is like HTTPS — encrypted from the start\n"
            "  Port 587 (STARTTLS) is like upgrading HTTP to HTTPS mid-connection"
        ),
        "when_to_use": "Modern email submission with full encryption. Recommended for new setups.",
        "common_issues": [
            "Firewall may block this port",
            "MUST use Implicit SSL/TLS mode — STARTTLS will NOT work on 465",
            "Some older servers or guides don't mention 465",
            "If your client doesn't support Implicit SSL, use 587 with STARTTLS",
        ],
    },
    587: {
        "name": "Submission (STARTTLS)",
        "tls": "STARTTLS",
        "description": (
            "The standard email submission port, defined in RFC 6409.\n"
            "This is the MOST WIDELY USED port for sending email from clients.\n"
            "\n"
            "How it works:\n"
            "  1. Client connects in plain text (unencrypted)\n"
            "  2. Client sends EHLO, server responds with capabilities\n"
            "  3. Client sends STARTTLS command\n"
            "  4. TLS handshake occurs — connection is now encrypted\n"
            "  5. Client re-sends EHLO over the encrypted connection\n"
            "  6. Client authenticates (AUTH LOGIN)\n"
            "  7. Client sends the email\n"
            "\n"
            "Almost all email providers support port 587:\n"
            "  Gmail, Microsoft 365, Yahoo, Amazon SES, SendGrid, Mailgun, etc."
        ),
        "when_to_use": "Email submission from applications. This is the default — start here.",
        "common_issues": [
            "Requires STARTTLS mode — do NOT use Implicit SSL on this port",
            "Authentication is almost always required",
            "Corporate firewalls sometimes block it (try 2525 as fallback)",
            "If STARTTLS fails, check the server's TLS certificate",
        ],
    },
    2525: {
        "name": "Alternative SMTP",
        "tls": "Usually STARTTLS",
        "description": (
            "An unofficial alternative port used when 587 and 465 are blocked.\n"
            "Not officially standardized by IANA, but widely supported by\n"
            "email service providers as a workaround for port blocking.\n"
            "\n"
            "Supported by: SendGrid, Mailgun, Postmark, SparkPost, SMTP2GO, and others.\n"
            "NOT supported by: Gmail, Microsoft 365, Yahoo (they use 587/465 only)."
        ),
        "when_to_use": "When ports 587 and 465 are blocked by your network or ISP.",
        "common_issues": [
            "Not officially standardized (may not be supported by all servers)",
            "Not supported by major email providers (Gmail, Outlook, etc.)",
            "Usually behaves exactly like port 587 (STARTTLS + AUTH)",
            "If 2525 is also blocked, consider using an API provider instead",
        ],
    },
}


def lookup_error_code(code):
    """Look up an SMTP error code and return (title, description) or None."""
    return SMTP_ERROR_CODES.get(code)


def get_port_info(port):
    """Get info about a common SMTP port."""
    return PORT_INFO.get(port)


def diagnose_error(code, raw_message=""):
    """
    Print diagnostic information for an SMTP error code.
    Includes the error database entry plus keyword analysis of the raw message.
    """
    entry = lookup_error_code(code)
    print()
    if entry:
        title, description = entry

        # Color the code based on category
        if 200 <= code < 300:
            code_display = c(f"{code}", GREEN, BOLD)
        elif 400 <= code < 500:
            code_display = c(f"{code}", YELLOW, BOLD)
        else:
            code_display = c(f"{code}", RED, BOLD)

        print(f"  {c('SMTP Error Code:', BRIGHT_WHITE, BOLD)} {code_display} — {c(title, BRIGHT_WHITE, BOLD)}")
        print()

        if 400 <= code < 500:
            print(f"  {c('Category: TEMPORARY FAILURE', YELLOW, BOLD)} — retrying may succeed")
        elif code >= 500:
            print(f"  {c('Category: PERMANENT FAILURE', RED, BOLD)} — retrying will NOT help without changes")

        print()
        for line in description.split("\n"):
            print(f"  {line}")
        print()
    else:
        print(f"  {c('SMTP Error Code:', BRIGHT_WHITE, BOLD)} {c(str(code), RED, BOLD)}")
        print()
        if 200 <= code < 300:
            print(f"  This is a success code (2xx). The operation succeeded.")
        elif 300 <= code < 400:
            print(f"  This is an intermediate code (3xx). The server is waiting for more data.")
        elif 400 <= code < 500:
            print(f"  This is a temporary failure (4xx). The server suggests retrying later.")
        elif 500 <= code < 600:
            print(f"  This is a permanent failure (5xx). Something must be fixed before retrying.")
        print()
        if raw_message:
            print(f"  Server message: {raw_message}")
        print()
        log_hint("This specific code is not in our database.")
        log_hint("Refer to RFC 5321 for the complete SMTP error code specification.")
        print()

    # Analyze the raw server message for additional context
    if raw_message:
        keywords = analyze_server_message(raw_message)
        if keywords:
            print(f"  {c('Server message analysis:', BRIGHT_CYAN, BOLD)}")
            separator("─", 55)
            for keyword_type, explanation in keywords:
                print(f"  {c('DETECTED:', YELLOW, BOLD)} {c(keyword_type, BRIGHT_WHITE, BOLD)}")
                for line in explanation.split("\n"):
                    print(f"    {line}")
                print()


def analyze_server_message(raw_message):
    """
    Analyze a raw SMTP server response message for common keywords and patterns.
    Returns a list of (keyword_type, explanation) tuples.
    """
    if not raw_message:
        return []

    findings = []
    msg = raw_message.lower()

    if "pipelining" in msg or "pipeline" in msg or "bare newline" in msg or "bare lf" in msg:
        findings.append(("Pipelining / Bare Newline Issue", (
            "The server detected a pipelining violation or bare newline (LF without CR).\n"
            "SMTP requires lines to end with CRLF (\\r\\n), not just LF (\\n).\n"
            "\n"
            "Common causes:\n"
            "  - SMTP proxy or firewall is stripping carriage returns\n"
            "  - Postfix 'smtpd_forbid_bare_newline' setting is enabled\n"
            "  - Commands sent before server finished responding\n"
            "\n"
            "Fixes:\n"
            "  - If you control the server: check Postfix/MTA config for pipelining settings\n"
            "  - Check if a WAF or proxy is modifying SMTP traffic\n"
            "  - Try a different port or connection method"
        )))

    if "relay" in msg and ("denied" in msg or "not permitted" in msg or "not allowed" in msg or "access" in msg):
        findings.append(("Relay Access Denied", (
            "The server is refusing to relay your email to the destination.\n"
            "\n"
            "What this means:\n"
            "  The SMTP server only delivers mail for its own domains.\n"
            "  It won't forward your message to an external address.\n"
            "\n"
            "Fixes:\n"
            "  - Authenticate with username/password (most common fix)\n"
            "  - Verify you're using your own provider's SMTP server\n"
            "  - If it's your server: add your IP to mynetworks or enable SASL auth"
        )))

    if "blacklist" in msg or "blocklist" in msg or "dnsbl" in msg or "rbl" in msg or "listed" in msg:
        findings.append(("IP/Domain Blacklisted", (
            "Your sending IP or domain appears on a DNS-based blocklist (DNSBL).\n"
            "\n"
            "What this means:\n"
            "  The receiving server checks blocklists before accepting email.\n"
            "  Your IP or domain has been flagged, possibly for past spam activity.\n"
            "\n"
            "How to check:\n"
            "  - mxtoolbox.com/blacklists (check your sending IP)\n"
            "  - multirbl.valli.org (comprehensive DNSBL check)\n"
            "\n"
            "How to fix:\n"
            "  - Request removal from the specific blocklist\n"
            "  - If on a shared IP, contact your email provider\n"
            "  - Set up SPF, DKIM, and DMARC to improve reputation"
        )))

    if "spf" in msg:
        findings.append(("SPF (Sender Policy Framework) Issue", (
            "The server's response mentions SPF — your SPF record may be failing.\n"
            "\n"
            "What this means:\n"
            "  SPF verifies that the sending server's IP is authorized to send\n"
            "  email for the domain in your From address. If SPF fails, servers\n"
            "  may reject or quarantine your email.\n"
            "\n"
            "How to check:\n"
            "  dig txt yourdomain.com (look for v=spf1 record)\n"
            "\n"
            "How to fix:\n"
            "  Add or update your SPF TXT record to include your sending server:\n"
            "  Example: v=spf1 include:_spf.google.com include:sendgrid.net ~all"
        )))

    if "dkim" in msg:
        findings.append(("DKIM (DomainKeys) Issue", (
            "The server's response mentions DKIM — your DKIM signature may be\n"
            "missing or failing verification.\n"
            "\n"
            "What this means:\n"
            "  DKIM adds a cryptographic signature to your emails. If the signature\n"
            "  doesn't verify, it suggests the message was tampered with or the\n"
            "  signing configuration is wrong.\n"
            "\n"
            "How to fix:\n"
            "  - Ensure DKIM signing is enabled on your mail server\n"
            "  - Verify the DKIM public key is published in DNS\n"
            "  - Check: dig txt selector._domainkey.yourdomain.com"
        )))

    if "dmarc" in msg:
        findings.append(("DMARC Policy Issue", (
            "The server's response mentions DMARC — your message failed DMARC\n"
            "alignment or the domain's DMARC policy is set to reject.\n"
            "\n"
            "What this means:\n"
            "  DMARC requires that either SPF or DKIM pass AND align with the\n"
            "  From domain. If both fail or don't align, the DMARC policy\n"
            "  (none/quarantine/reject) determines what happens.\n"
            "\n"
            "How to fix:\n"
            "  - Ensure SPF includes your sending IP\n"
            "  - Ensure DKIM is properly signing with your domain\n"
            "  - Check: dig txt _dmarc.yourdomain.com"
        )))

    if "rate" in msg or "throttl" in msg or "too many" in msg or "limit exceeded" in msg:
        findings.append(("Rate Limiting / Throttling", (
            "The server is throttling your sends — you've hit a rate limit.\n"
            "\n"
            "What this means:\n"
            "  You've sent too many emails in too short a period. The server\n"
            "  is protecting itself from abuse.\n"
            "\n"
            "How to fix:\n"
            "  - Wait 1-15 minutes and try again\n"
            "  - Reduce your sending rate\n"
            "  - Check your provider's documented rate limits\n"
            "  - Consider upgrading your plan for higher limits"
        )))

    if "spam" in msg or "junk" in msg or "unsolicited" in msg or "uce" in msg:
        findings.append(("Spam / Content Filter Rejection", (
            "The server's content filter flagged your message as spam.\n"
            "\n"
            "What this means:\n"
            "  The message body, subject, or other attributes triggered a\n"
            "  spam filter on the receiving server.\n"
            "\n"
            "Common triggers:\n"
            "  - Spammy words in subject (FREE, URGENT, ACT NOW, etc.)\n"
            "  - All-caps text\n"
            "  - Lots of exclamation marks\n"
            "  - URL shorteners or suspicious links\n"
            "  - No text/plain part in an HTML email\n"
            "\n"
            "How to fix:\n"
            "  - Review and clean up your message content\n"
            "  - Test with mail-tester.com for a spam score\n"
            "  - Ensure SPF, DKIM, and DMARC are all configured"
        )))

    if "reverse dns" in msg or "rdns" in msg or "ptr" in msg or "forward-confirmed" in msg:
        findings.append(("Reverse DNS (PTR) Issue", (
            "The server checked your IP's reverse DNS and it failed.\n"
            "\n"
            "What this means:\n"
            "  Many mail servers verify that your sending IP has a PTR record\n"
            "  that resolves back to the IP (forward-confirmed reverse DNS).\n"
            "  Without this, your email may be rejected or marked as spam.\n"
            "\n"
            "How to check:\n"
            "  dig -x YOUR_IP (should return your mail server's hostname)\n"
            "  Then: dig YOUR_HOSTNAME (should return YOUR_IP)\n"
            "\n"
            "How to fix:\n"
            "  - Set up a PTR record with your hosting/IP provider\n"
            "  - Ensure the PTR hostname resolves forward to the same IP\n"
            "  - This is usually configured in your hosting control panel"
        )))

    if "certificate" in msg or "cert" in msg:
        findings.append(("Certificate Issue", (
            "The server's response mentions a certificate problem.\n"
            "\n"
            "Possible issues:\n"
            "  - Self-signed certificate (not trusted by default)\n"
            "  - Expired certificate\n"
            "  - Hostname mismatch (cert is for a different domain)\n"
            "\n"
            "How to check:\n"
            "  openssl s_client -connect host:port -starttls smtp\n"
            "\n"
            "How to fix:\n"
            "  - Install a valid certificate (Let's Encrypt is free)\n"
            "  - Ensure the cert covers the SMTP hostname"
        )))

    if "greylist" in msg or "graylist" in msg or "try again" in msg:
        findings.append(("Greylisting", (
            "The server is using greylisting — a spam prevention technique.\n"
            "\n"
            "What this means:\n"
            "  Greylisting intentionally rejects first-time sender/recipient pairs\n"
            "  with a temporary error. Legitimate mail servers will retry, but many\n"
            "  spam bots won't. After the retry, the server will accept the email.\n"
            "\n"
            "This is NOT an error — it's working as designed!\n"
            "\n"
            "What to do:\n"
            "  - Wait 5-30 minutes and send again\n"
            "  - The second attempt should succeed\n"
            "  - Subsequent emails to the same recipient will go through immediately"
        )))

    if "tls" in msg and ("required" in msg or "upgrade" in msg or "must" in msg):
        findings.append(("TLS Required", (
            "The server requires TLS encryption.\n"
            "\n"
            "What to do:\n"
            "  - Switch to STARTTLS mode (port 587)\n"
            "  - Or use Implicit SSL/TLS (port 465)\n"
            "  - Ensure your TLS mode setting matches the port"
        )))

    if "cp-mta" in msg or "checkpoint" in msg or "check point" in msg or "cpmails" in msg:
        findings.append(("Check Point Harmony Email", (
            "This response is from a Check Point Cloud SMTP Relay.\n"
            "\n"
            "Check Point-specific troubleshooting:\n"
            "  - Check Point uses IP-based auth — no username/password needed\n"
            "  - Verify your sending IP is registered in the Harmony portal:\n"
            "    Security Settings > Relay > Relay Sources\n"
            "  - Verify the relay source is ENABLED (not just added)\n"
            "  - Confirm DNS records are verified (MX, SPF, and 5 DKIM records)\n"
            "    SPF must include: include:spfr.cpmails.com\n"
            "  - DNS verification can take up to 72 hours\n"
            "  - Ensure you are using STARTTLS (TLS 1.2 or 1.3)\n"
            "  - Check the Deliverability Reporting page in the admin portal\n"
            "    for detailed delivery status and rejection reasons"
        )))

    if "not authorized" in msg or "unauthorized" in msg or "not allowed to send" in msg:
        findings.append(("Sender Not Authorized", (
            "The server says you are not authorized to send this email.\n"
            "\n"
            "If using Check Point Harmony Email:\n"
            "  - Your sending IP may not be registered as a relay source\n"
            "  - Your sending domain may not be configured or verified\n"
            "  - The relay source may be disabled in the admin portal\n"
            "\n"
            "For other providers:\n"
            "  - Authenticate with username/password\n"
            "  - Verify your From address is authorized for your account"
        )))

    return findings


def diagnose_full_failure(result):
    """
    Provide a comprehensive post-failure diagnostic report.
    Takes an SMTPSendResult object and prints a full analysis.

    Args:
        result: SMTPSendResult from smtp_service.send_email()
    """
    print()
    print(f"  {c('━' * 60, RED)}")
    print(f"  {c('FAILURE DIAGNOSTIC REPORT', RED, BOLD)}")
    print(f"  {c('━' * 60, RED)}")
    print()

    # 1. What happened (summary)
    print(f"  {c('1. WHAT HAPPENED', BRIGHT_WHITE, BOLD)}")
    separator("─", 55)
    print(f"     {c('Result:', BRIGHT_WHITE)} {c('FAILED', RED, BOLD)}")
    print(f"     {c('Error:', BRIGHT_WHITE)}  {result.message}")
    print(f"     {c('Stage:', BRIGHT_WHITE)}  {_category_to_stage(result.error_category)}")
    print(f"     {c('Time:', BRIGHT_WHITE)}   {result.elapsed_seconds:.2f}s")
    if result.error_code:
        print(f"     {c('Code:', BRIGHT_WHITE)}   {result.error_code}")
    print()

    # 2. Error code analysis (if we have one)
    if result.error_code:
        print(f"  {c('2. ERROR CODE ANALYSIS', BRIGHT_WHITE, BOLD)}")
        separator("─", 55)
        diagnose_error(result.error_code, result.raw_server_message)

    # 3. Server message analysis (if not already covered by diagnose_error)
    if result.raw_server_message and not result.error_code:
        print(f"  {c('2. SERVER RESPONSE ANALYSIS', BRIGHT_WHITE, BOLD)}")
        separator("─", 55)
        print(f"     Server said: {dim(result.raw_server_message[:300])}")
        print()
        keywords = analyze_server_message(result.raw_server_message)
        if keywords:
            for keyword_type, explanation in keywords:
                print(f"  {c('DETECTED:', YELLOW, BOLD)} {c(keyword_type, BRIGHT_WHITE, BOLD)}")
                for line in explanation.split("\n"):
                    print(f"    {line}")
                print()

    # 4. Connection details
    print(f"  {c('3. CONNECTION DETAILS', BRIGHT_WHITE, BOLD)}")
    separator("─", 55)
    print(f"     Host:     {result.host}")
    print(f"     Port:     {result.port}")
    print(f"     TLS Mode: {result.tls_mode.upper() if result.tls_mode else 'N/A'}")
    print(f"     TLS OK:   {'Yes' if result.tls_negotiated else 'No'}")
    print(f"     Auth OK:  {'Yes' if result.auth_succeeded else 'No / Not attempted'}")
    if result.server_banner:
        print(f"     Server:   {dim(result.server_banner[:80])}")
    if result.recipients_accepted:
        print(f"     Accepted: {', '.join(result.recipients_accepted)}")
    if result.recipients_rejected:
        for addr, (rcode, rmsg) in result.recipients_rejected.items():
            print(f"     Rejected: {addr} ({rcode}: {rmsg[:60]})")
    print()

    # 5. EHLO capabilities (if captured)
    if result.ehlo_extensions:
        print(f"  {c('4. SERVER CAPABILITIES (EHLO)', BRIGHT_WHITE, BOLD)}")
        separator("─", 55)
        print(f"     These are the features the server advertised:")
        for ext in result.ehlo_extensions[1:]:  # Skip the first line (server name)
            print(f"     {c('•', CYAN)} {ext}")
        print()

    # 6. Suggested next steps
    print(f"  {c('5. SUGGESTED NEXT STEPS', BRIGHT_WHITE, BOLD)}")
    separator("─", 55)
    steps = suggest_next_steps(result)
    for i, step in enumerate(steps, 1):
        print(f"     {c(f'{i}.', YELLOW, BOLD)} {step}")
    print()

    print(f"  {c('━' * 60, DIM)}")
    print(f"  {dim('For more help: Main Menu -> SMTP Reference Guide -> Error Code Lookup')}")
    print()


def suggest_next_steps(result):
    """
    Generate a prioritized list of suggested next steps based on the failure.
    Returns a list of strings.
    """
    steps = []
    cat = result.error_category
    code = result.error_code
    raw = (result.raw_server_message or "").lower()

    if cat == "dns":
        steps.append(f"Verify the hostname is spelled correctly: '{result.host}'")
        steps.append(f"Test DNS resolution: nslookup {result.host}")
        steps.append("Check if your DNS server is working: nslookup google.com")
        steps.append("Try using the server's IP address directly instead of hostname")

    elif cat == "connection":
        steps.append("Run a Port Connectivity Test (Main Menu option 5) to check if the port is open")
        if result.port == 25:
            steps.append("Port 25 is commonly blocked — try port 587 (STARTTLS) or 465 (Implicit SSL)")
        else:
            steps.append(f"Try a different port: {'587' if result.port != 587 else '465'}, {'465' if result.port != 465 else '587'}, or 2525")
        steps.append(f"Check firewall rules: is outbound TCP {result.port} allowed?")
        if result.port == 465 and result.tls_mode != "implicit":
            steps.append("Port 465 requires Implicit SSL/TLS — change your TLS mode")
        if result.port == 587 and result.tls_mode == "implicit":
            steps.append("Port 587 requires STARTTLS — change your TLS mode from Implicit SSL")
        steps.append("Verify the SMTP service is running on the server")

    elif cat == "tls":
        steps.append("Check that your TLS mode matches the port (587=STARTTLS, 465=Implicit SSL)")
        steps.append(f"Test the certificate: openssl s_client -connect {result.host}:{result.port}" +
                     (" -starttls smtp" if result.port != 465 else ""))
        steps.append("If self-signed cert: install a real certificate (Let's Encrypt is free)")
        steps.append("Try a different port/TLS combination")

    elif cat == "auth":
        steps.append("Double-check your username and password for typos")
        steps.append("Try generating an App-Specific Password from your email provider")
        steps.append("Check if SMTP authentication is enabled for your account")
        if not result.tls_negotiated:
            steps.append("IMPORTANT: Enable TLS encryption — many servers refuse AUTH without it")
        steps.append("Check your provider's SMTP documentation for the correct credentials format")

    elif cat == "sender":
        steps.append("Verify the From email address is authorized for your account")
        steps.append("Check if sender domain verification is required by your provider")
        if code == 530:
            steps.append("You need to authenticate — provide username and password")
        steps.append("Try sending from the same address you authenticate with")

    elif cat == "recipient":
        steps.append("Verify the recipient email address is correct")
        if "relay" in raw:
            steps.append("'Relay denied' usually means you need to authenticate first")
            steps.append("Verify you're using your own SMTP server, not the recipient's")
        steps.append("Check if the recipient's mailbox exists and is active")
        steps.append("Check your SPF/DKIM/DMARC records — the server may be rejecting based on policy")

    elif cat == "data":
        if "pipelining" in raw or "bare" in raw:
            steps.append("Check if an SMTP proxy or firewall is modifying the connection")
            steps.append("If you control the server: check 'smtpd_forbid_bare_newline' in Postfix config")
        if "spam" in raw or "content" in raw:
            steps.append("Review your email content for spam triggers")
            steps.append("Test your email at mail-tester.com for a deliverability score")
        if "blacklist" in raw or "blocked" in raw:
            steps.append("Check blacklists at mxtoolbox.com/blacklists")
        steps.append("Verify SPF, DKIM, and DMARC DNS records are configured")
        steps.append("Try sending a simpler plain-text test message")
        steps.append("Check the server's maximum message size (SIZE in EHLO response)")

    else:
        steps.append("Check the error message above for specific details")
        steps.append("Run a Port Connectivity Test (Main Menu option 5)")
        steps.append("Try the SMTP Reference Guide (Main Menu option 6) for error code lookup")
        steps.append("Verify all your settings: host, port, TLS mode, credentials")

    # Universal suggestions at the end
    steps.append("Review the SMTP Reference Guide for detailed troubleshooting")

    return steps


def _category_to_stage(category):
    """Convert error category to a human-readable stage description."""
    return {
        "dns": "DNS Resolution — could not find the server",
        "connection": "TCP Connection — could not reach the server",
        "tls": "TLS/SSL Encryption — secure connection failed",
        "auth": "Authentication — login credentials rejected",
        "sender": "MAIL FROM — sender address rejected",
        "recipient": "RCPT TO — recipient address rejected",
        "data": "DATA — message content rejected",
        "unknown": "Unknown stage",
    }.get(category, f"Stage: {category}")


def print_port_guide():
    """Print an educational guide to common SMTP ports."""
    print()
    print(f"  {c('SMTP PORT REFERENCE GUIDE', BRIGHT_CYAN, BOLD)}")
    print(f"  {'━' * 55}")
    print()
    print(f"  {dim('SMTP (Simple Mail Transfer Protocol) uses specific TCP ports.')}")
    print(f"  {dim('Choosing the right port is the FIRST step to a working connection.')}")
    print()

    for port, pinfo in sorted(PORT_INFO.items()):
        print(f"  {c(f'Port {port}', BRIGHT_WHITE, BOLD)} — {c(pinfo['name'], YELLOW, BOLD)}")
        print(f"  TLS: {pinfo['tls']}")
        print()
        for line in pinfo["description"].split("\n"):
            print(f"    {line}")
        print()
        print(f"    {c('When to use:', GREEN)} {pinfo['when_to_use']}")
        print()
        print(f"    {c('Common issues:', RED)}")
        for issue in pinfo["common_issues"]:
            print(f"      {c('•', DIM)} {issue}")
        print()
        print(f"  {'─' * 55}")
        print()


def print_tls_guide():
    """Print an educational guide to TLS modes."""
    print()
    print(f"  {c('TLS/SSL MODE REFERENCE', BRIGHT_CYAN, BOLD)}")
    print(f"  {'━' * 55}")
    print()
    print(f"  {dim('TLS (Transport Layer Security) encrypts the SMTP connection.')}")
    print(f"  {dim('Without TLS, your username, password, and email content are sent')}")
    print(f"  {dim('in plain text — visible to anyone monitoring the network.')}")
    print()

    modes = [
        ("STARTTLS", "587, 25",
         "The connection starts UNENCRYPTED, then upgrades to TLS.\n"
         "\n"
         "    How it works step by step:\n"
         "      1. Client connects to the server in plain text\n"
         "      2. Client sends EHLO, server lists its capabilities\n"
         "      3. If server lists STARTTLS, client sends the STARTTLS command\n"
         "      4. TLS handshake occurs (certificate exchange, key negotiation)\n"
         "      5. Connection is now encrypted — all further data is protected\n"
         "      6. Client re-sends EHLO to learn post-TLS capabilities\n"
         "\n"
         "    This is the MOST COMMON mode. If unsure, start here with port 587."),
        ("Implicit SSL/TLS", "465",
         "TLS handshake happens IMMEDIATELY upon connection.\n"
         "\n"
         "    How it works step by step:\n"
         "      1. Client initiates a TLS handshake as the very first thing\n"
         "      2. Certificate exchange and key negotiation happen first\n"
         "      3. ONLY THEN does the SMTP conversation begin (EHLO, AUTH, etc.)\n"
         "      4. The entire SMTP session is encrypted from start to finish\n"
         "\n"
         "    Think of it like HTTPS — the encryption comes before anything else.\n"
         "    Re-standardized in RFC 8314 (2018) as the recommended approach."),
        ("None (Unencrypted)", "25 (sometimes)",
         "No encryption at all. Everything is sent in plain text.\n"
         "\n"
         "    WARNING: This means:\n"
         "      - Your password is visible on the network in plain text\n"
         "      - Your email content can be read by anyone monitoring traffic\n"
         "      - Man-in-the-middle attacks can modify your email\n"
         "\n"
         "    ONLY use this for:\n"
         "      - Local relay (localhost / 127.0.0.1 — traffic stays on the machine)\n"
         "      - Trusted internal network with no internet exposure\n"
         "      - Testing on a private lab network\n"
         "\n"
         "    NEVER use this on the public internet with authentication."),
    ]

    for name, ports, desc in modes:
        print(f"  {c(name, BRIGHT_WHITE, BOLD)} — Typical ports: {ports}")
        print()
        for line in desc.split("\n"):
            print(f"  {line}")
        print()
        print(f"  {'─' * 55}")
        print()


def detect_port_tls_mismatch(port, tls_mode):
    """
    Check for common port/TLS mode mismatches.
    Returns a warning message or None.
    """
    if port == 465 and tls_mode == "starttls":
        return (
            "MISMATCH: Port 465 requires Implicit SSL/TLS, but you selected STARTTLS.\n"
            "\n"
            "  Port 465 expects the TLS handshake IMMEDIATELY upon connection.\n"
            "  STARTTLS tries to connect in plain text first, which will fail.\n"
            "\n"
            "  Fix: Change TLS mode to 'Implicit SSL/TLS'\n"
            "  Or: Change port to 587 (which uses STARTTLS)"
        )
    if port == 587 and tls_mode == "implicit":
        return (
            "MISMATCH: Port 587 uses STARTTLS, but you selected Implicit SSL/TLS.\n"
            "\n"
            "  Port 587 expects a plain text connection first, then STARTTLS upgrade.\n"
            "  Implicit SSL tries TLS immediately, which will fail.\n"
            "\n"
            "  Fix: Change TLS mode to 'STARTTLS'\n"
            "  Or: Change port to 465 (which uses Implicit SSL)"
        )
    if port == 25 and tls_mode == "implicit":
        return (
            "WARNING: Port 25 very rarely supports Implicit SSL/TLS.\n"
            "\n"
            "  Port 25 was designed for plain SMTP. Some servers support STARTTLS\n"
            "  on port 25, but Implicit SSL is almost never used here.\n"
            "\n"
            "  Fix: Try STARTTLS or None for port 25\n"
            "  Or: Use port 465 for Implicit SSL"
        )
    return None
