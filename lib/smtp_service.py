"""
SMTP sending service with full protocol support.
Handles STARTTLS, Implicit SSL/TLS, and unencrypted connections.
Provides detailed step-by-step logging of the SMTP conversation.
Captures full diagnostic data for troubleshooting failures.
"""

import re
import smtplib
import socket
import ssl
import time
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formatdate, make_msgid, formataddr

from lib.colors import (
    log_success, log_error, log_hint, log_info, log_step, log_send, log_recv,
    dim, success, error, c, BOLD, GREEN, RED, YELLOW, BRIGHT_WHITE, DIM, CYAN
)
from lib.email_builder import build_mime_message, detect_html


# TLS mode constants
TLS_STARTTLS = "starttls"
TLS_IMPLICIT = "implicit"
TLS_NONE = "none"

# Default timeout for connections
DEFAULT_TIMEOUT = 30


class SMTPSendResult:
    """
    Comprehensive result of an SMTP send attempt.
    Captures everything needed for post-failure diagnostics.
    """
    def __init__(self):
        self.success = False
        self.message = ""
        self.elapsed_seconds = 0.0
        self.log_lines = []

        # Error details
        self.error_code = None
        self.error_category = ""       # "connection", "dns", "tls", "auth", "sender", "recipient", "data", "unknown"
        self.raw_server_message = ""    # The exact text the server returned

        # Server info captured during the session
        self.server_banner = ""        # The initial 220 greeting
        self.ehlo_extensions = []      # Parsed EHLO capability lines
        self.tls_negotiated = False    # Whether TLS was actually established
        self.auth_succeeded = False    # Whether AUTH succeeded
        self.recipients_accepted = []  # Which recipients the server accepted
        self.recipients_rejected = {}  # {email: (code, message)} for rejected recipients

        # Connection details
        self.resolved_ip = ""          # IP from DNS resolution
        self.host = ""
        self.port = 0
        self.tls_mode = ""

    def add_log(self, line):
        self.log_lines.append(line)


def _decode(data):
    """Safely decode bytes to string."""
    if isinstance(data, bytes):
        return data.decode("utf-8", errors="replace")
    return str(data)


def preflight_check(host, port, timeout=10):
    """
    Run pre-flight checks before attempting to send.
    Returns a list of (level, message) tuples.
    level is 'ok', 'warn', or 'fail'.
    """
    checks = []

    # 1. DNS Resolution
    try:
        start = time.time()
        addrs = socket.getaddrinfo(host, port, socket.AF_UNSPEC, socket.SOCK_STREAM)
        elapsed = time.time() - start
        ip = addrs[0][4][0]
        checks.append(("ok", f"DNS resolved: {host} -> {ip} ({elapsed:.3f}s)"))
    except socket.gaierror as e:
        checks.append(("fail", f"DNS resolution FAILED for '{host}': {e}"))
        checks.append(("fail", "Cannot proceed — the hostname does not resolve."))
        checks.append(("fail", f"Troubleshooting: run 'nslookup {host}' or 'dig {host}' to verify."))
        return checks  # No point continuing

    # 2. TCP Port Connectivity
    try:
        start = time.time()
        sock = socket.create_connection((host, port), timeout=timeout)
        elapsed = time.time() - start
        sock.close()
        checks.append(("ok", f"Port {port} is OPEN ({elapsed:.3f}s)"))
    except socket.timeout:
        checks.append(("fail", f"Port {port} timed out — likely FILTERED by a firewall."))
        if port == 25:
            checks.append(("fail", "Port 25 is commonly blocked by cloud providers (AWS, Azure, GCP)"))
            checks.append(("fail", "and ISPs to prevent spam. Try port 587 or 465 instead."))
        elif port == 465:
            checks.append(("warn", "Check that your firewall allows outbound TCP 465."))
        elif port == 587:
            checks.append(("warn", "Port 587 may be blocked by corporate firewalls. Try 2525."))
        return checks
    except ConnectionRefusedError:
        checks.append(("fail", f"Port {port} is CLOSED — connection actively refused."))
        checks.append(("fail", "The host is reachable but no SMTP service is listening on this port."))
        checks.append(("fail", f"Verify the SMTP service is running: 'systemctl status postfix' or check your provider docs."))
        return checks
    except OSError as e:
        checks.append(("fail", f"TCP connection failed: {e}"))
        return checks

    # 3. Port/TLS sanity (informational)
    if port == 25:
        checks.append(("warn", "Port 25 is for server-to-server relay. Most providers block it for outbound client use."))
        checks.append(("warn", "If you're on a cloud server, you likely need port 587 (STARTTLS) or 465 (SSL)."))

    return checks


def send_email(
    host,
    port,
    tls_mode,
    username,
    password,
    from_name,
    from_email,
    recipients,
    subject,
    body,
    content_type="auto",
    require_tls=False,
    debug=False,
    timeout=DEFAULT_TIMEOUT
):
    """
    Send an email via SMTP with detailed protocol logging.
    Uses manual SMTP commands (MAIL FROM, RCPT TO, DATA) for full
    protocol visibility — not sendmail() which hides the conversation.

    Returns:
        SMTPSendResult with full diagnostic data
    """
    result = SMTPSendResult()
    result.host = host
    result.port = port
    result.tls_mode = tls_mode
    start_time = time.time()
    server = None

    def log(msg):
        result.add_log(msg)
        print(msg)

    log("")
    log_step(f"Starting SMTP session with {c(host, BRIGHT_WHITE, BOLD)}:{c(str(port), BRIGHT_WHITE, BOLD)}")
    log_info(f"TLS Mode: {tls_mode.upper()}")
    log_info(f"From: {from_name} <{from_email}>")
    log_info(f"To: {', '.join(recipients)}")
    log_info(f"Subject: {subject}")
    print()

    try:
        # ── Build the MIME message ──────────────────────────────────────
        log_step("Building email message (RFC 2822 MIME format)...")
        msg = build_mime_message(from_name, from_email, recipients, subject, body, content_type)
        msg_data = msg.as_string()
        log_info(f"Message size: {len(msg_data)} bytes")
        is_html = detect_html(body) if content_type == "auto" else content_type == "html"
        if is_html:
            log_info("Content: multipart/alternative (HTML + plain text fallback)")
        else:
            log_info("Content: text/plain")

        # ── Connect ─────────────────────────────────────────────────────
        log_step(f"Opening TCP connection to {host}:{port}...")
        log_info("(This is the network layer — your computer is reaching out to the server.)")

        if tls_mode == TLS_IMPLICIT:
            log_info("Using Implicit SSL/TLS — TLS handshake happens immediately,")
            log_info("before any SMTP commands are exchanged.")
            context = ssl.create_default_context()
            server = smtplib.SMTP_SSL(host, port, timeout=timeout, context=context)
            result.tls_negotiated = True
        else:
            server = smtplib.SMTP(host, port, timeout=timeout)

        if debug:
            server.set_debuglevel(2)

        log_success(f"Connected to {host}:{port}")

        # Capture the server banner (the 220 greeting)
        # smtplib doesn't expose this directly after connection, but we
        # can check if the server's EHLO response has been set
        # The banner is typically in server.ehlo_resp after ehlo()

        # ── EHLO ───────────────────────────────────────────────────────
        log_step("Sending EHLO (Extended Hello) greeting...")
        log_info("EHLO tells the server who we are and asks what features it supports.")
        log_info("The server's response lists its capabilities (extensions).")
        print()

        code, ehlo_resp = server.ehlo()
        ehlo_text = _decode(ehlo_resp)
        log_recv(f"EHLO response code: {code}")

        if code == 250:
            # Parse EHLO extensions
            extensions = [line.strip() for line in ehlo_text.split("\n") if line.strip()]
            result.ehlo_extensions = extensions
            result.server_banner = extensions[0] if extensions else ""

            log_info("Server capabilities advertised:")
            for ext in extensions[1:]:
                ext_upper = ext.upper()
                explanation = _explain_ehlo_extension(ext_upper)
                if explanation:
                    log_info(f"  {c(ext, CYAN)} — {dim(explanation)}")
                else:
                    log_info(f"  {c(ext, CYAN)}")
            print()
        else:
            # Try HELO fallback
            log_info("EHLO not accepted — trying HELO (basic greeting, no extensions).")
            log_info("This means the server may be very old or have limited feature support.")
            code, helo_msg = server.helo()
            log_recv(f"HELO response: {code}")
            if code != 250:
                log_error(f"Server rejected our greeting with code {code}.")
                log_hint("The server did not accept EHLO or HELO. This is unusual.")
                log_hint("Possible causes: server misconfiguration, IP-based blocking, or firewall interference.")
                result.success = False
                result.message = f"Server rejected greeting (code {code})"
                result.error_code = code
                result.error_category = "connection"
                result.raw_server_message = _decode(helo_msg)
                _safe_quit(server)
                return result

        # ── STARTTLS ────────────────────────────────────────────────────
        if tls_mode == TLS_STARTTLS:
            log_step("Negotiating STARTTLS encryption upgrade...")
            log_info("STARTTLS upgrades the existing plain-text connection to TLS.")
            log_info("The server must advertise STARTTLS in its EHLO response for this to work.")

            # Check if STARTTLS is advertised
            has_starttls = any("STARTTLS" in ext.upper() for ext in result.ehlo_extensions)
            if not has_starttls:
                log_error("Server did NOT advertise STARTTLS in its capabilities.")
                if require_tls:
                    log_error("TLS is required but the server doesn't support STARTTLS.")
                    log_hint("This server cannot encrypt the connection via STARTTLS.")
                    log_hint("Options:")
                    log_hint("  1. Try Implicit SSL/TLS on port 465 instead.")
                    log_hint("  2. If this is a local/trusted server, you may disable Require TLS.")
                    log_hint("  3. Confirm with your provider that STARTTLS is supported.")
                    result.success = False
                    result.message = "STARTTLS not supported by server"
                    result.error_category = "tls"
                    _safe_quit(server)
                    return result
                else:
                    log_info("STARTTLS not advertised. Continuing without encryption.")
                    log_hint("WARNING: Your username and password will be sent in PLAIN TEXT.")
                    log_hint("This is only acceptable on a trusted local network.")
            else:
                try:
                    context = ssl.create_default_context()
                    code, starttls_msg = server.starttls(context=context)
                    result.tls_negotiated = True
                    log_success(f"STARTTLS successful — connection is now encrypted (code {code})")

                    # Re-EHLO after STARTTLS (required by RFC)
                    log_step("Re-sending EHLO after TLS upgrade...")
                    log_info("After STARTTLS, we must re-identify ourselves. The server may")
                    log_info("advertise different capabilities over the encrypted connection.")
                    code, ehlo_resp = server.ehlo()
                    ehlo_text = _decode(ehlo_resp)
                    extensions = [line.strip() for line in ehlo_text.split("\n") if line.strip()]
                    result.ehlo_extensions = extensions
                    log_recv(f"Post-TLS EHLO response: {code}")
                    print()
                except smtplib.SMTPNotSupportedError:
                    if require_tls:
                        log_error("STARTTLS command rejected by server despite being advertised.")
                        log_hint("The server listed STARTTLS but refused the command.")
                        log_hint("This can happen with misconfigured servers or proxies.")
                        result.success = False
                        result.message = "STARTTLS not supported by server"
                        result.error_category = "tls"
                        _safe_quit(server)
                        return result
                    else:
                        log_info("STARTTLS not supported. Continuing without encryption.")
                        log_hint("WARNING: Credentials will be sent in plain text.")
                except ssl.SSLCertVerificationError as e:
                    log_error(f"TLS certificate verification FAILED: {e}")
                    log_hint("The server's SSL certificate could not be verified.")
                    log_hint("Common causes:")
                    log_hint("  - Self-signed certificate (not trusted by your system)")
                    log_hint("  - Certificate expired")
                    log_hint("  - Certificate hostname mismatch (cert is for a different domain)")
                    log_hint("  - Missing intermediate CA certificates on the server")
                    log_hint("")
                    log_hint("If this is your own server with a self-signed cert, you may need to")
                    log_hint("install a proper certificate (e.g., Let's Encrypt) or add the CA to your trust store.")
                    result.success = False
                    result.message = f"TLS certificate verification failed: {e}"
                    result.error_category = "tls"
                    result.raw_server_message = str(e)
                    _safe_quit(server)
                    return result
                except ssl.SSLError as e:
                    log_error(f"TLS negotiation failed: {e}")
                    log_hint("The TLS handshake could not be completed.")
                    log_hint("Common causes:")
                    log_hint("  - Protocol version mismatch (server requires newer/older TLS)")
                    log_hint("  - Cipher suite incompatibility")
                    log_hint("  - Server SSL misconfiguration")
                    if require_tls:
                        result.success = False
                        result.message = f"TLS negotiation failed: {e}"
                        result.error_category = "tls"
                        result.raw_server_message = str(e)
                        _safe_quit(server)
                        return result
                    log_info("Continuing without encryption (TLS not required).")

        elif tls_mode == TLS_NONE:
            log_info("No encryption — this is an unencrypted SMTP session.")
            log_info("All data, including credentials, will be sent in plain text.")
            if require_tls:
                log_error("TLS is required but TLS mode is set to NONE. Aborting.")
                result.success = False
                result.message = "TLS required but mode is NONE"
                result.error_category = "tls"
                _safe_quit(server)
                return result

        # ── Authentication ──────────────────────────────────────────────
        if username:
            log_step(f"Authenticating as {c(username, BRIGHT_WHITE, BOLD)}...")
            log_info("Sending AUTH LOGIN command with your credentials.")
            log_info("The server will verify your username and password.")

            # Check if server advertises AUTH
            auth_extensions = [e for e in result.ehlo_extensions if e.upper().startswith("AUTH")]
            if auth_extensions:
                log_info(f"Server supports: {auth_extensions[0]}")
            else:
                log_info("Note: Server did not explicitly advertise AUTH methods.")
                log_hint("Some servers require STARTTLS before they advertise AUTH.")
                if not result.tls_negotiated and tls_mode != TLS_NONE:
                    log_hint("TLS was not established — this may be why AUTH is missing.")

            print()
            try:
                server.login(username, password)
                result.auth_succeeded = True
                log_success("Authentication successful — server accepted your credentials.")
            except smtplib.SMTPAuthenticationError as e:
                code = e.smtp_code
                raw = _decode(e.smtp_error)
                result.error_code = code
                result.error_category = "auth"
                result.raw_server_message = raw
                result.success = False
                result.message = f"Authentication failed (code {code})"

                log_error(f"Authentication FAILED — code {code}")
                log_error(f"Server says: {raw}")
                print()
                log_hint("What this means:")
                log_hint("  The server rejected your username/password combination.")
                print()
                log_hint("Common causes and fixes:")
                log_hint("  1. Wrong username or password (double-check for typos)")
                log_hint("  2. Account is locked, disabled, or suspended")
                log_hint("  3. Your email provider requires an APP-SPECIFIC PASSWORD:")
                log_hint("     - Gmail: myaccount.google.com -> Security -> App Passwords")
                log_hint("     - Microsoft 365: May need App Password if MFA is enabled")
                log_hint("     - Yahoo: Account Security -> Generate App Password")
                log_hint("     - iCloud: appleid.apple.com -> App-Specific Passwords")
                log_hint("  4. SMTP AUTH may be disabled for your account by an administrator")
                log_hint("  5. If using SendGrid, the username must be the literal text 'apikey'")

                if not result.tls_negotiated:
                    print()
                    log_hint("  IMPORTANT: Your connection is NOT encrypted. Some servers refuse")
                    log_hint("  authentication over unencrypted connections for security reasons.")
                    log_hint("  Try using STARTTLS (port 587) or Implicit SSL (port 465).")

                _safe_quit(server)
                return result
            except smtplib.SMTPNotSupportedError:
                log_error("Server does not support SMTP authentication.")
                log_hint("This server does not accept AUTH commands.")
                log_hint("If this is a local relay (Postfix/Sendmail), auth may not be needed.")
                log_hint("Try sending without credentials (skip authentication).")
                result.success = False
                result.message = "Server does not support authentication"
                result.error_category = "auth"
                _safe_quit(server)
                return result
        else:
            log_info("No credentials provided — skipping authentication.")
            log_info("(If the server requires AUTH, you'll see a '530 Authentication Required' error later.)")
            print()

        # ── MAIL FROM ───────────────────────────────────────────────────
        log_step(f"MAIL FROM: <{from_email}>")
        log_info("This tells the server who is sending the email (the 'envelope sender').")
        log_info("The server checks if you are authorized to send as this address.")

        try:
            code, mail_resp = server.mail(from_email)
            mail_text = _decode(mail_resp)
            log_recv(f"Response: {code} {mail_text}")

            if code != 250:
                log_error(f"Server returned unexpected code {code} for MAIL FROM.")
                result.raw_server_message = mail_text
        except smtplib.SMTPSenderRefused as e:
            code = e.smtp_code
            raw = _decode(e.smtp_error)
            result.error_code = code
            result.error_category = "sender"
            result.raw_server_message = raw
            result.success = False
            result.message = f"Sender address rejected (code {code})"

            log_error(f"SENDER REJECTED — code {code}")
            log_error(f"Server says: {raw}")
            print()
            log_hint("What this means:")
            log_hint(f"  The server refused to accept '{from_email}' as the sender.")
            print()
            log_hint("Common causes:")
            log_hint(f"  1. You are not authorized to send as '{from_email}'")
            log_hint("     - The From address must belong to your authenticated account")
            log_hint("     - Or be an alias/identity configured on the server")
            log_hint("  2. Sender domain verification required:")
            log_hint("     - Some providers (SES, SendGrid) require verified sender domains")
            log_hint("  3. Relay access denied:")
            log_hint("     - The server won't relay email for your domain")
            log_hint("     - You may need to authenticate first")
            if code == 530:
                log_hint("  4. Error 530 = Authentication Required:")
                log_hint("     - You need to provide username & password before sending")

            _safe_quit(server)
            return result

        # ── RCPT TO ─────────────────────────────────────────────────────
        log_step("Sending RCPT TO (telling the server who to deliver to)...")
        log_info("Each recipient gets an individual RCPT TO command.")
        log_info("The server can accept or reject each one independently.")
        print()

        for rcpt in recipients:
            log_step(f"  RCPT TO: <{rcpt}>")
            try:
                code, rcpt_resp = server.rcpt(rcpt)
                rcpt_text = _decode(rcpt_resp)
                log_recv(f"  Response: {code} {rcpt_text}")
                if 200 <= code < 300:
                    result.recipients_accepted.append(rcpt)
                else:
                    result.recipients_rejected[rcpt] = (code, rcpt_text)
                    log_error(f"  Recipient '{rcpt}' got non-success code {code}: {rcpt_text}")
            except smtplib.SMTPRecipientsRefused as e:
                for addr, (rcode, rmsg) in e.recipients.items():
                    raw = _decode(rmsg)
                    result.recipients_rejected[addr] = (rcode, raw)
                    log_error(f"  Recipient REJECTED: {addr} — {rcode} {raw}")

        if not result.recipients_accepted:
            log_error("ALL recipients were rejected. Cannot send the email.")
            print()
            for addr, (rcode, rmsg) in result.recipients_rejected.items():
                log_error(f"  {addr}: {rcode} {rmsg}")
            print()
            log_hint("Common causes for recipient rejection:")
            log_hint("  - The email address doesn't exist on the receiving server")
            log_hint("  - Relay access denied — the server won't forward to external domains")
            log_hint("  - Your sender IP or domain is blocked/blacklisted")
            log_hint("  - SPF/DKIM/DMARC failure causing policy rejection")
            result.success = False
            result.message = "All recipients rejected"
            result.error_category = "recipient"
            if result.recipients_rejected:
                first_code = list(result.recipients_rejected.values())[0][0]
                result.error_code = first_code
                result.raw_server_message = list(result.recipients_rejected.values())[0][1]
            _safe_quit(server)
            return result

        if result.recipients_rejected:
            print()
            log_info(f"Accepted: {len(result.recipients_accepted)} | Rejected: {len(result.recipients_rejected)}")
            log_hint("Some recipients were rejected. Continuing with accepted recipients only.")
            for addr, (rcode, rmsg) in result.recipients_rejected.items():
                log_hint(f"  REJECTED: {addr} — {rcode} {rmsg}")
            print()

        # ── DATA ────────────────────────────────────────────────────────
        log_step("Sending DATA command (transmitting the email message)...")
        log_info("The DATA command signals we're ready to send the actual email content.")
        log_info("The server will respond with '354 Start mail input' if ready,")
        log_info("then we transmit the full message ending with a single period on a line.")
        print()

        try:
            # Use server.data() which sends the raw message after MAIL FROM/RCPT TO
            # This is the correct approach — NOT sendmail() which would repeat the envelope.
            code, data_resp = server.data(msg_data.encode("utf-8"))
            data_text = _decode(data_resp)

            elapsed = time.time() - start_time
            result.elapsed_seconds = elapsed

            if 200 <= code < 300:
                log_success(f"Server accepted the message — code {code}")
                log_recv(f"Server response: {data_text}")
                result.success = True
                result.message = f"Email delivered successfully in {elapsed:.2f}s"

                # Try to extract a message ID from the server response
                msg_id_match = re.search(r'[Mm]essage[- ][Ii][Dd][: ]*\s*<?([^>\s]+)>?', data_text)
                queue_match = re.search(r'[Qq]ueued\s+as\s+(\S+)', data_text)
                if msg_id_match:
                    log_info(f"Server Message-ID: {msg_id_match.group(1)}")
                if queue_match:
                    log_info(f"Queue ID: {queue_match.group(1)}")
            else:
                log_error(f"Server rejected the message data — code {code}")
                log_error(f"Server says: {data_text}")
                result.success = False
                result.message = f"Server rejected message data (code {code})"
                result.error_code = code
                result.error_category = "data"
                result.raw_server_message = data_text

        except smtplib.SMTPDataError as e:
            elapsed = time.time() - start_time
            result.elapsed_seconds = elapsed
            code = e.smtp_code
            raw = _decode(e.smtp_error)
            result.error_code = code
            result.error_category = "data"
            result.raw_server_message = raw
            result.success = False
            result.message = f"Message rejected during DATA (code {code})"

            log_error(f"DATA command FAILED — code {code}")
            log_error(f"Server says: {raw}")
            print()
            _explain_data_rejection(code, raw)

        except smtplib.SMTPServerDisconnected as e:
            elapsed = time.time() - start_time
            result.elapsed_seconds = elapsed
            result.success = False
            result.message = f"Server disconnected unexpectedly during DATA: {e}"
            result.error_category = "connection"
            result.raw_server_message = str(e)

            log_error("Server DISCONNECTED while we were sending the message!")
            log_hint("The server dropped the connection mid-transfer.")
            log_hint("Common causes:")
            log_hint("  - Message too large (server has a size limit)")
            log_hint("  - Connection timeout (server waited too long)")
            log_hint("  - Server crash or restart")
            log_hint("  - Firewall or proxy terminating idle connections")
            log_hint("  - Content triggered a security filter that drops connections")

        # ── QUIT ────────────────────────────────────────────────────────
        log_step("Closing connection (QUIT)...")
        _safe_quit(server)
        server = None
        log_success("SMTP session complete.")

    except smtplib.SMTPConnectError as e:
        elapsed = time.time() - start_time
        result.elapsed_seconds = elapsed
        result.error_category = "connection"
        result.raw_server_message = str(e)
        result.success = False
        result.message = f"Connection refused: {e}"

        log_error(f"Connection REFUSED by {host}:{port}")
        print()
        log_hint("What this means:")
        log_hint("  The server actively rejected your connection attempt.")
        log_hint("  This is different from a timeout (which means no response).")
        print()
        log_hint("Common causes:")
        log_hint("  1. Wrong hostname or port number")
        log_hint("  2. SMTP service is not running on the server")
        log_hint("  3. Firewall is blocking your IP address")
        log_hint("  4. Server is configured to reject connections from your network")
        log_hint(f"  5. If port {port} is wrong, try: 587, 465, 25, or 2525")

    except smtplib.SMTPServerDisconnected as e:
        elapsed = time.time() - start_time
        result.elapsed_seconds = elapsed
        result.error_category = "connection"
        result.raw_server_message = str(e)
        result.success = False
        result.message = f"Server disconnected: {e}"

        log_error("Server DISCONNECTED unexpectedly.")
        log_hint("The server closed the connection before we finished.")
        log_hint("Common causes:")
        log_hint("  - Connecting with wrong TLS mode (e.g., plain text to an SSL-only port)")
        log_hint("  - Server rate limiting or connection limits exceeded")
        log_hint("  - IP address blocked or banned")
        log_hint(f"  - Port {port} may expect a different protocol")
        if port == 465 and tls_mode != TLS_IMPLICIT:
            log_hint("  - You're on port 465 but NOT using Implicit SSL — this is likely the issue!")
            log_hint("    Switch TLS mode to 'Implicit SSL/TLS'.")
        if port == 587 and tls_mode == TLS_IMPLICIT:
            log_hint("  - You're on port 587 with Implicit SSL — this port uses STARTTLS instead.")
            log_hint("    Switch TLS mode to 'STARTTLS'.")

    except socket.timeout:
        elapsed = time.time() - start_time
        result.elapsed_seconds = elapsed
        result.error_category = "connection"
        result.success = False
        result.message = f"Connection timed out after {timeout}s"

        log_error(f"Connection TIMED OUT after {timeout} seconds.")
        print()
        log_hint("What this means:")
        log_hint("  No response was received from the server within the time limit.")
        log_hint("  The connection attempt 'hung' without success or failure.")
        print()
        log_hint("Common causes:")
        log_hint("  1. Port is FILTERED by a firewall (packets are silently dropped)")
        log_hint("  2. The hostname resolved to a wrong or unreachable IP")
        log_hint("  3. Network routing issue between you and the server")
        log_hint("  4. Server is overloaded and not accepting new connections")
        if port == 25:
            print()
            log_hint("  NOTE: Port 25 is very commonly blocked:")
            log_hint("    - AWS blocks port 25 by default (request removal via support)")
            log_hint("    - Azure blocks port 25 on new deployments")
            log_hint("    - GCP blocks port 25 on all VMs")
            log_hint("    - Most residential ISPs block port 25")
            log_hint("  Try port 587 (STARTTLS) or 465 (Implicit SSL) instead.")

    except socket.gaierror as e:
        elapsed = time.time() - start_time
        result.elapsed_seconds = elapsed
        result.error_category = "dns"
        result.success = False
        result.message = f"DNS resolution failed: {e}"

        log_error(f"DNS resolution FAILED for '{host}'")
        print()
        log_hint("What this means:")
        log_hint(f"  Your system could not translate '{host}' into an IP address.")
        log_hint("  Without an IP address, we cannot connect to the server.")
        print()
        log_hint("Common causes:")
        log_hint("  1. Typo in the hostname (double-check the spelling)")
        log_hint("  2. The domain does not exist or has no DNS records")
        log_hint("  3. DNS server is down or unreachable")
        log_hint("  4. Network connectivity issue")
        print()
        log_hint("Troubleshooting commands:")
        log_hint(f"  nslookup {host}")
        log_hint(f"  dig {host}")
        log_hint(f"  host {host}")
        log_hint(f"  ping {host}")

    except ConnectionRefusedError:
        elapsed = time.time() - start_time
        result.elapsed_seconds = elapsed
        result.error_category = "connection"
        result.success = False
        result.message = "Connection refused"

        log_error(f"Connection REFUSED by {host}:{port}")
        log_hint("The server actively rejected the connection.")
        log_hint("The host is reachable but nothing is listening on this port.")
        log_hint(f"Verify the SMTP service is running and listening on port {port}.")
        log_hint("On Linux: 'ss -tlnp | grep {port}' or 'netstat -tlnp | grep {port}'")

    except ssl.SSLCertVerificationError as e:
        elapsed = time.time() - start_time
        result.elapsed_seconds = elapsed
        result.error_category = "tls"
        result.raw_server_message = str(e)
        result.success = False
        result.message = f"SSL certificate verification failed: {e}"

        log_error(f"SSL CERTIFICATE VERIFICATION FAILED")
        log_error(f"Details: {e}")
        print()
        log_hint("The server's SSL/TLS certificate is not trusted by your system.")
        log_hint("Common causes:")
        log_hint("  1. Self-signed certificate")
        log_hint("  2. Expired certificate")
        log_hint("  3. Hostname mismatch (cert issued for a different domain)")
        log_hint("  4. Missing intermediate certificate chain")
        print()
        log_hint("Fixes:")
        log_hint("  - Install a valid certificate (Let's Encrypt is free)")
        log_hint("  - Ensure the certificate covers the SMTP hostname")
        log_hint(f"  - Check: openssl s_client -connect {host}:{port} -starttls smtp")

    except ssl.SSLError as e:
        elapsed = time.time() - start_time
        result.elapsed_seconds = elapsed
        result.error_category = "tls"
        result.raw_server_message = str(e)
        result.success = False
        result.message = f"SSL/TLS error: {e}"

        log_error(f"SSL/TLS ERROR: {e}")
        print()
        log_hint("A TLS-level error occurred during the connection.")
        log_hint("This often means a mismatch between your TLS mode and the server's port:")
        log_hint(f"  Port 465 -> Implicit SSL/TLS (TLS handshake first)")
        log_hint(f"  Port 587 -> STARTTLS (plain connect, then upgrade)")
        log_hint(f"  Port 25  -> Usually STARTTLS or None")
        print()
        log_hint(f"You used: port {port} with {tls_mode.upper()}")
        if port == 465 and tls_mode != TLS_IMPLICIT:
            log_hint("  MISMATCH: Port 465 needs Implicit SSL, not " + tls_mode.upper())
        if port == 587 and tls_mode == TLS_IMPLICIT:
            log_hint("  MISMATCH: Port 587 needs STARTTLS, not Implicit SSL")

    except OSError as e:
        elapsed = time.time() - start_time
        result.elapsed_seconds = elapsed
        result.error_category = "connection"
        result.raw_server_message = str(e)
        result.success = False
        result.message = f"Network error: {e}"

        log_error(f"Network error: {e}")
        log_hint("A low-level network error occurred.")
        log_hint("Check your network connectivity and firewall settings.")

    except Exception as e:
        elapsed = time.time() - start_time
        result.elapsed_seconds = elapsed
        result.error_category = "unknown"
        result.raw_server_message = str(e)
        result.success = False
        result.message = f"Unexpected error: {type(e).__name__}: {e}"

        log_error(f"UNEXPECTED ERROR: {type(e).__name__}: {e}")
        log_hint("An unexpected error occurred. This may be a bug.")
        log_hint("Please report this with the error details above.")

    finally:
        if server is not None:
            _safe_quit(server)

    if not result.elapsed_seconds:
        result.elapsed_seconds = time.time() - start_time

    return result


def _safe_quit(server):
    """Safely close an SMTP connection."""
    try:
        server.quit()
    except Exception:
        try:
            server.close()
        except Exception:
            pass


def _explain_ehlo_extension(ext):
    """Return a brief explanation of an EHLO extension."""
    ext_stripped = ext.split()[0] if ext else ""
    explanations = {
        "PIPELINING": "Server accepts multiple commands at once (speeds up delivery)",
        "SIZE": "Server advertises maximum message size",
        "VRFY": "Server supports address verification (VRFY command)",
        "ETRN": "Server supports remote queue processing",
        "STARTTLS": "Server supports upgrading to TLS encryption",
        "ENHANCEDSTATUSCODES": "Server sends detailed status codes (x.y.z format)",
        "8BITMIME": "Server supports 8-bit MIME content (non-ASCII)",
        "DSN": "Server supports Delivery Status Notifications",
        "SMTPUTF8": "Server supports internationalized email addresses (UTF-8)",
        "CHUNKING": "Server supports BDAT command for chunked message transfer",
        "AUTH": "Server supports authentication (login required to send)",
        "BINARYMIME": "Server supports binary MIME content",
        "HELP": "Server supports the HELP command",
    }
    return explanations.get(ext_stripped, "")


def _explain_data_rejection(code, raw_message):
    """Provide detailed explanation when DATA is rejected."""
    raw_lower = raw_message.lower() if raw_message else ""

    log_hint("What this means:")
    log_hint("  The server accepted your sender/recipients but REJECTED the message content.")
    print()

    # Pattern matching on the raw server message for specific issues
    if "pipelining" in raw_lower or "pipeline" in raw_lower:
        log_hint("DETECTED: Pipelining Issue")
        log_hint("  The server flagged a pipelining violation. This means commands were")
        log_hint("  sent before the server finished responding to the previous command.")
        log_hint("  This can happen with misconfigured SMTP proxies or security filters.")
        log_hint("  Fix: Check if Postfix has 'smtpd_forbid_bare_newline=yes' or similar.")
        log_hint("  Fix: Ensure no SMTP proxy is modifying the connection.")
    elif "spam" in raw_lower or "junk" in raw_lower or "unsolicited" in raw_lower:
        log_hint("DETECTED: Spam Filter Rejection")
        log_hint("  The server's spam filter rejected your message content.")
        log_hint("  Fix: Review your subject line and body for spam-trigger words.")
        log_hint("  Fix: Ensure SPF, DKIM, and DMARC records are properly configured.")
        log_hint("  Fix: Check if your sending IP is on any blacklists: mxtoolbox.com/blacklists")
    elif "blacklist" in raw_lower or "blocklist" in raw_lower or "blocked" in raw_lower or "rbl" in raw_lower:
        log_hint("DETECTED: IP/Domain Blacklist Rejection")
        log_hint("  Your sending IP or domain appears on a blocklist.")
        log_hint("  Fix: Check blacklists at mxtoolbox.com/blacklists")
        log_hint("  Fix: Request removal from the specific blocklist")
        log_hint("  Fix: If on a shared IP, contact your email provider")
    elif "spf" in raw_lower:
        log_hint("DETECTED: SPF Failure")
        log_hint("  The receiving server checked your SPF record and the result was fail/softfail.")
        log_hint("  Fix: Ensure your domain's SPF TXT record includes your sending server's IP.")
        log_hint("  Check: nslookup -type=txt yourdomain.com")
    elif "dkim" in raw_lower:
        log_hint("DETECTED: DKIM Failure")
        log_hint("  The DKIM signature on your message did not verify.")
        log_hint("  Fix: Ensure DKIM signing is properly configured on your mail server.")
        log_hint("  Fix: Verify the DKIM public key DNS record matches your signing key.")
    elif "dmarc" in raw_lower:
        log_hint("DETECTED: DMARC Failure")
        log_hint("  The message failed DMARC policy alignment.")
        log_hint("  Fix: Ensure both SPF and DKIM are configured and align with your From domain.")
        log_hint("  Check: dig txt _dmarc.yourdomain.com")
    elif "relay" in raw_lower:
        log_hint("DETECTED: Relay Denied")
        log_hint("  The server refused to relay the message to the destination.")
        log_hint("  This typically means you're trying to send to an external domain")
        log_hint("  through a server that only accepts mail for its own domains.")
        log_hint("  Fix: Authenticate with the server (provide username/password).")
        log_hint("  Fix: Verify you're using your provider's correct SMTP server.")
    elif "size" in raw_lower or "too large" in raw_lower or "exceeds" in raw_lower:
        log_hint("DETECTED: Message Too Large")
        log_hint("  The email message exceeds the server's maximum allowed size.")
        log_hint("  Fix: Reduce the email body size or remove large HTML content.")
    elif "rate" in raw_lower or "throttl" in raw_lower or "too many" in raw_lower:
        log_hint("DETECTED: Rate Limiting")
        log_hint("  The server is rate-limiting your sends. You've sent too many too quickly.")
        log_hint("  Fix: Wait a few minutes and try again.")
        log_hint("  Fix: Check your provider's sending limits documentation.")
    elif "policy" in raw_lower or "compliance" in raw_lower:
        log_hint("DETECTED: Policy Violation")
        log_hint("  The message was rejected due to a server policy.")
        log_hint("  This could be content filtering, sender verification, or compliance rules.")
    else:
        log_hint("Common causes for DATA rejection:")
        log_hint("  - Message content triggered a spam or content filter")
        log_hint("  - Missing or failing email authentication (SPF, DKIM, DMARC)")
        log_hint("  - Sending IP is on a blacklist")
        log_hint("  - Message exceeds server size limits")
        log_hint("  - Server policy rejects certain content types or patterns")

    print()
    log_hint("The server's exact message may contain more specific details above.")


def test_port_connectivity(host, port, timeout=10):
    """
    Test if a specific port is reachable on a host.
    Returns (success, message, elapsed_seconds).
    """
    log_step(f"Testing connectivity to {host}:{port}...")

    # Step 1: DNS resolution
    log_step(f"Resolving DNS for {host}...")
    start = time.time()
    try:
        addrs = socket.getaddrinfo(host, port, socket.AF_UNSPEC, socket.SOCK_STREAM)
        elapsed_dns = time.time() - start
        ip = addrs[0][4][0]
        log_success(f"DNS resolved: {host} -> {ip} ({elapsed_dns:.3f}s)")
    except socket.gaierror as e:
        elapsed = time.time() - start
        log_error(f"DNS resolution failed: {e}")
        log_hint("Verify the hostname is correct.")
        log_hint(f"Try: nslookup {host} or dig {host}")
        return False, f"DNS resolution failed: {e}", elapsed

    # Step 2: TCP connection
    log_step(f"Attempting TCP connection to {ip}:{port}...")
    start = time.time()
    try:
        sock = socket.create_connection((host, port), timeout=timeout)
        elapsed_tcp = time.time() - start
        sock.close()
        log_success(f"Port {port} is OPEN on {host} ({elapsed_tcp:.3f}s)")
        return True, f"Port {port} is open", elapsed_tcp
    except socket.timeout:
        elapsed = time.time() - start
        log_error(f"Connection timed out after {timeout}s")
        log_hint("The port may be FILTERED by a firewall (packets silently dropped).")
        log_hint("A timeout (no response) is different from a refusal (active rejection).")
        if port == 25:
            log_hint("Port 25 is commonly blocked by cloud providers and ISPs.")
        return False, "Connection timed out (port may be filtered)", elapsed
    except ConnectionRefusedError:
        elapsed = time.time() - start
        log_error(f"Connection refused on port {port}")
        log_hint("The host IS reachable, but no service is listening on this port.")
        log_hint("The SMTP service may not be running, or it listens on a different port.")
        return False, "Connection refused (port closed)", elapsed
    except OSError as e:
        elapsed = time.time() - start
        log_error(f"Connection failed: {e}")
        return False, f"Connection failed: {e}", elapsed
