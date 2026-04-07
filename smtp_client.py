#!/usr/bin/env python3
"""
SMTP Send Client — Interactive CLI
An educational SMTP testing and sending wizard for email administrators.

Author:  Michael Hansen
Company: DNSai LLC
Website: https://dnsai.com
"""

import csv
import json
import os
import sys
import time
from datetime import datetime

# Ensure the project root is in the path
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PROJECT_ROOT)

from lib.banner import print_banner
from lib.colors import (
    c, dim, success, error, warning, info, hint, header, label, accent,
    log_success, log_error, log_hint, log_info, log_step,
    separator, section_header,
    BOLD, BRIGHT_WHITE, BRIGHT_CYAN, YELLOW, GREEN, RED, DIM, CYAN, MAGENTA
)
from lib.wizard import (
    prompt, prompt_choice, prompt_yes_no, prompt_int,
    show_tip, show_education, show_warning_box, show_success_box,
    show_error_box, press_enter_to_continue, clear_screen, print_table,
    WizardExit, _show_cancel_hint
)
from lib.smtp_service import (
    send_email, test_port_connectivity, preflight_check,
    TLS_STARTTLS, TLS_IMPLICIT, TLS_NONE
)
from lib.email_builder import validate_email, parse_recipients, detect_html
from lib.diagnostics import (
    diagnose_error, diagnose_full_failure, print_port_guide, print_tls_guide,
    detect_port_tls_mismatch, get_port_info, SMTP_ERROR_CODES,
    analyze_server_message, suggest_next_steps
)
from lib.profile_manager import (
    create_profile, load_profile, list_profiles,
    update_profile, delete_profile, delete_all_profiles,
    has_saved_credentials, wipe_all_saved_data, profile_to_config
)
from lib.template_manager import (
    list_templates, load_template, preview_template,
    print_template_menu, TEMPLATE_CATALOG
)


# ═══════════════════════════════════════════════════════════════════════════
#  MAIN MENU
# ═══════════════════════════════════════════════════════════════════════════

def main_menu():
    """Display the main application menu."""
    _show_cancel_hint()

    while True:
        print()
        print(f"  {c('MAIN MENU', BRIGHT_CYAN, BOLD)}")
        separator("━", 50)
        print()
        print(f"    {c('[1]', BRIGHT_CYAN, BOLD)} {c('Send Email Wizard', BRIGHT_WHITE, BOLD)}     — Step-by-step guided send")
        print(f"    {c('[2]', BRIGHT_CYAN, BOLD)} {c('Quick Send', BRIGHT_WHITE, BOLD)}             — Load config & send fast")
        print(f"    {c('[3]', BRIGHT_CYAN, BOLD)} {c('Manage Profiles', BRIGHT_WHITE, BOLD)}        — Save/load SMTP configs")
        print(f"    {c('[4]', BRIGHT_CYAN, BOLD)} {c('Email Templates', BRIGHT_WHITE, BOLD)}        — Browse & preview templates")
        print(f"    {c('[5]', BRIGHT_CYAN, BOLD)} {c('Port Connectivity Test', BRIGHT_WHITE, BOLD)} — Test if a port is open")
        print(f"    {c('[6]', BRIGHT_CYAN, BOLD)} {c('SMTP Reference Guide', BRIGHT_WHITE, BOLD)}  — Ports, TLS, error codes")
        print(f"    {c('[7]', BRIGHT_CYAN, BOLD)} {c('API Provider Send', BRIGHT_WHITE, BOLD)}      — Send via HTTP API")
        print(f"    {c('[8]', BRIGHT_CYAN, BOLD)} {c('Companion Files', BRIGHT_WHITE, BOLD)}        — Edit config & template files")
        print()
        print(f"    {c('[0]', RED, BOLD)} {c('Exit', RED)}")
        print(f"    {dim('Ctrl+C at any prompt cancels the current action')}")
        print()

        # Ctrl+C at the main menu prompt triggers exit
        try:
            raw = prompt("Choose an option", required=True)
        except WizardExit:
            _exit_cleanup()
            sys.exit(0)

        try:
            choice = int(raw)
        except ValueError:
            print(f"    {error('Please enter a number.')}")
            continue

        # Ctrl+C inside any sub-wizard raises WizardExit,
        # which we catch here to return to the main menu.
        try:
            if choice == 1:
                send_wizard()
            elif choice == 2:
                quick_send()
            elif choice == 3:
                manage_profiles_menu()
            elif choice == 4:
                template_browser()
            elif choice == 5:
                port_test_wizard()
            elif choice == 6:
                reference_guide_menu()
            elif choice == 7:
                api_send_wizard()
            elif choice == 8:
                companion_files_menu()
            elif choice == 0:
                _exit_cleanup()
                sys.exit(0)
            else:
                print(f"    {error('Invalid option.')}")
        except WizardExit:
            # User pressed Ctrl+C inside a wizard — return to main menu
            pass


# ═══════════════════════════════════════════════════════════════════════════
#  SEND EMAIL WIZARD (Full guided flow)
# ═══════════════════════════════════════════════════════════════════════════

def send_wizard(preloaded_config=None):
    """Full step-by-step wizard for sending an email via SMTP."""
    section_header("SEND EMAIL WIZARD")

    print()
    print(f"  {dim('This wizard will walk you through every step of sending a test email')}")
    print(f"  {dim('via SMTP. Each step includes explanations so you understand what each')}")
    print(f"  {dim('setting does and why it matters.')}")
    print()
    print(f"  {dim('SMTP (Simple Mail Transfer Protocol) is the standard protocol for')}")
    print(f"  {dim('sending email between servers. To send via SMTP, you need:')}")
    print(f"    {c('1.', CYAN)} A server hostname (where to connect)")
    print(f"    {c('2.', CYAN)} A port number (which door to knock on)")
    print(f"    {c('3.', CYAN)} A TLS/encryption mode (how to secure the connection)")
    print(f"    {c('4.', CYAN)} Credentials — usually (username and password to prove who you are)")
    print(f"    {c('5.', CYAN)} A sender address (who the email is from)")
    print(f"    {c('6.', CYAN)} Recipient addresses (who to deliver to)")
    print(f"    {c('7.', CYAN)} The email content (subject and body)")
    print()

    config = preloaded_config or {}

    # ── Step 1: SMTP Host ────────────────────────────────────────────────
    print()
    print(f"  {c('STEP 1 of 7', YELLOW, BOLD)}: SMTP Server Host")
    separator("─", 55)

    print()
    print(f"  {c('BEFORE YOU BEGIN', YELLOW, BOLD)}")
    print(f"  {dim('This tool helps you TEST an SMTP server that is already set up.')}")
    print(f"  {dim('You need to have an SMTP service configured and ready before using')}")
    print(f"  {dim('this wizard. That means:')}")
    print()
    print(f"    {c('1.', CYAN)} {dim('You have an account with an SMTP or email delivery provider')}")
    print(f"    {c('2.', CYAN)} {dim('You have the SMTP hostname, port, and credentials from that provider')}")
    print(f"    {c('3.', CYAN)} {dim('Your sending domain is verified with the provider (if required)')}")
    print(f"    {c('4.', CYAN)} {dim('DNS records (SPF, DKIM) are configured for your domain')}")
    print()
    print(f"  {dim('If you have not set up an SMTP service yet, you will need to do that')}")
    print(f"  {dim('first with one of the providers listed below.')}")
    print()

    print(f"  {c('What is the SMTP host?', BRIGHT_WHITE, BOLD)}")
    print(f"  {dim('The SMTP host is the server address your provider gave you.')}")
    print(f"  {dim('It is a hostname that your application connects to in order to')}")
    print(f"  {dim('hand off email for delivery. Your provider will have this in')}")
    print(f"  {dim('their SMTP setup documentation or dashboard.')}")
    print()
    print(f"  {c('Common SMTP service providers:', BRIGHT_WHITE, BOLD)}")
    print(f"    {c('smtp.sendgrid.net', CYAN)}         — SendGrid")
    print(f"    {c('smtp.mailgun.org', CYAN)}          — Mailgun")
    print(f"    {c('smtp.postmarkapp.com', CYAN)}      — Postmark")
    print(f"    {c('smtp-relay.brevo.com', CYAN)}      — Brevo (Sendinblue)")
    print(f"    {c('in-v3.mailjet.com', CYAN)}         — Mailjet")
    print(f"    {c('smtp.sparkpostmail.com', CYAN)}    — SparkPost")
    print(f"    {c('mail.smtp2go.com', CYAN)}          — SMTP2GO")
    print(f"    {c('smtp.elasticemail.com', CYAN)}     — Elastic Email")
    print(f"    {c('email-smtp.<region>.amazonaws.com', CYAN)} — Amazon SES")
    print(f"    {c('<region>.cp-mta.com', CYAN)}       — Check Point Harmony (SMTP Relay)")
    print(f"    {c('localhost', CYAN)}                 — Local MTA (Postfix, Sendmail, etc.)")
    print()
    print(f"  {c('Check Point Harmony SMTP Relay:', CYAN)}")
    print(f"    {dim('Format: <region>.cp-mta.com  (e.g., us-east-1.cp-mta.com)')}")
    print(f"    {dim('Your relay hostname is shown in the Harmony Email admin portal')}")
    print(f"    {dim('under Security Settings > Relay. Contact Check Point for regions.')}")
    print()
    print(f"  {dim('Not sure what yours is? Check your provider dashboard, or see')}")
    print(f"  {dim('companions/smtp_providers.json for 17 preconfigured provider settings.')}")

    print()
    load_from_file = prompt_yes_no("Load settings from a companion file or profile?", default=False)
    if load_from_file:
        load_source = prompt_choice("Load from:", [
            ("companion", "Companion File", "Load from companions/my_smtp_config.json"),
            ("profile", "Saved Profile", "Load a previously saved profile"),
        ], default=1)
        if load_source == "companion":
            config = _load_companion_config(config)
        else:
            loaded = _select_profile()
            if loaded:
                config = loaded

    host = prompt("SMTP Host", default=config.get("host", ""))
    if not host:
        show_error_box("SMTP host is required.")
        return
    config["host"] = host

    # Detect Check Point Harmony Email and provide tailored guidance
    is_checkpoint = "cp-mta.com" in host.lower()
    if is_checkpoint:
        print()
        print(f"  {c('Check Point Harmony Email detected', BRIGHT_CYAN, BOLD)}")
        separator("─", 55)
        print(f"  {dim('Check Point Cloud SMTP Relay uses IP-based authentication')}")
        print(f"  {dim('instead of username/password. The remaining steps will be')}")
        print(f"  {dim('pre-configured with Check Point defaults.')}")
        print()
        print(f"  {c('Prerequisites (do these in the Harmony Email admin portal):', YELLOW, BOLD)}")
        print(f"    {c('1.', CYAN)} {dim('Security Settings > Relay > Domains — add your sending domain')}")
        print(f"    {c('2.', CYAN)} {dim('Add MX, SPF, and DKIM DNS records for your domain:')}")
        print(f"       {dim('SPF:  include:spfr.cpmails.com in your v=spf1 record')}")
        print(f"       {dim('DKIM: 5 CNAME records provided by the Harmony portal')}")
        print(f"    {c('3.', CYAN)} {dim('Relay Sources — register your sending IP or CIDR range')}")
        print(f"    {c('4.', CYAN)} {dim('Wait for DNS verification (can take up to 72 hours)')}")
        print()
        print(f"  {c('Note:', YELLOW, BOLD)} {dim('Supports TLS 1.2 and TLS 1.3. The envelope sender (MAIL FROM)')}")
        print(f"  {dim('is rewritten to your configured domain. The visible From header is preserved.')}")
        print()

        # Set Check Point defaults
        if not config.get("port"):
            config["port"] = 25
        if not config.get("tls_mode"):
            config["tls_mode"] = "starttls"

    # ── Step 2: Port ─────────────────────────────────────────────────────
    print()
    print(f"  {c('STEP 2 of 7', YELLOW, BOLD)}: Port Number")
    separator("─", 55)

    if is_checkpoint:
        print()
        print(f"  {c('Check Point supports ports 25, 465, and 587.', BRIGHT_WHITE, BOLD)}")
        print(f"  {dim('Port 25 with STARTTLS is the standard for Check Point Cloud SMTP Relay.')}")
        print(f"  {dim('Ports 465 (Implicit SSL) and 587 (STARTTLS) are also supported.')}")
        print()
    else:
        print()
        print(f"  {c('What is a port?', BRIGHT_WHITE, BOLD)}")
        print(f"  {dim('A port is like a door number on the server. The server has many')}")
        print(f"  {dim('services running, each listening on a different port number.')}")
        print(f"  {dim('SMTP uses specific ports depending on the type of connection:')}")
        print()
    show_education("Common SMTP Ports — Which Should I Use?", [
        ("587", "STARTTLS — The most common. START HERE if unsure."),
        ("465", "Implicit SSL/TLS — Full encryption from the start. Recommended for new setups."),
        ("25", "Standard SMTP relay — Often BLOCKED by cloud providers and ISPs."),
        ("2525", "Alternative — Fallback when 587/465 are blocked."),
    ])
    if not is_checkpoint:
        print(f"  {c('Recommendation:', GREEN, BOLD)} If this is your first time, use {c('587', BRIGHT_WHITE, BOLD)}.")
        print(f"  {dim('Most email providers support port 587 with STARTTLS encryption.')}")
    else:
        print(f"  {c('Recommendation:', GREEN, BOLD)} Use {c('25', BRIGHT_WHITE, BOLD)} (default for Check Point) or {c('587', BRIGHT_WHITE, BOLD)}.")
    print()

    port = prompt_int("Port", default=config.get("port", 587), min_val=1, max_val=65535)
    config["port"] = port

    # ── Step 3: TLS Mode ─────────────────────────────────────────────────
    print()
    print(f"  {c('STEP 3 of 7', YELLOW, BOLD)}: TLS/SSL Encryption Mode")
    separator("─", 55)

    print()
    print(f"  {c('What is TLS?', BRIGHT_WHITE, BOLD)}")
    print(f"  {dim('TLS (Transport Layer Security) encrypts the connection between your')}")
    print(f"  {dim('computer and the SMTP server. Without TLS, your username, password,')}")
    print(f"  {dim('and email content are sent in plain text — readable by anyone')}")
    print(f"  {dim('monitoring the network.')}")
    print()
    print(f"  {c('The three TLS modes:', BRIGHT_WHITE, BOLD)}")
    print()
    print(f"    {c('STARTTLS', BRIGHT_WHITE, BOLD)} (port 587)")
    print(f"    {dim('Connects in plain text, then upgrades to encrypted. Like starting a')}")
    print(f"    {dim('normal phone call, then switching to a secure line. Most common mode.')}")
    print()
    print(f"    {c('Implicit SSL/TLS', BRIGHT_WHITE, BOLD)} (port 465)")
    print(f"    {dim('Encrypted from the very start. Like a phone call that starts on a')}")
    print(f"    {dim('secure line from the moment you dial. Slightly more secure.')}")
    print()
    print(f"    {c('None (Unencrypted)', BRIGHT_WHITE, BOLD)} (port 25, local only)")
    print(f"    {dim('No encryption at all. ONLY safe for connections to localhost or a')}")
    print(f"    {dim('trusted private network. NEVER use over the internet with passwords.')}")
    print()

    # Auto-suggest TLS based on port
    suggested_tls = TLS_STARTTLS
    if port == 465:
        suggested_tls = TLS_IMPLICIT
    elif port == 25:
        suggested_tls = TLS_NONE

    tls_choices = [
        (TLS_STARTTLS, "STARTTLS", "Connect plain, then upgrade to encrypted (port 587)"),
        (TLS_IMPLICIT, "Implicit SSL/TLS", "Encrypted from the start (port 465)"),
        (TLS_NONE, "None (Unencrypted)", "No encryption — ONLY for local/trusted servers"),
    ]
    default_tls_idx = {TLS_STARTTLS: 1, TLS_IMPLICIT: 2, TLS_NONE: 3}.get(
        config.get("tls_mode", suggested_tls), 1
    )

    tls_mode = prompt_choice("Choose TLS Mode", tls_choices, default=default_tls_idx)
    config["tls_mode"] = tls_mode

    # Check for port/TLS mismatch
    mismatch = detect_port_tls_mismatch(port, tls_mode)
    if mismatch:
        show_warning_box(mismatch)
        if not prompt_yes_no("Continue anyway? (This will very likely fail)", default=False):
            return

    if tls_mode == TLS_NONE:
        show_warning_box(
            "SECURITY WARNING: Unencrypted connections send everything in plain text!\n"
            "  Your username, password, and entire email can be intercepted.\n"
            "  Only use this for localhost or fully trusted private networks.\n"
            "  If connecting over the internet, switch to STARTTLS or Implicit SSL."
        )

    # ── Step 4: Credentials ──────────────────────────────────────────────
    print()
    print(f"  {c('STEP 4 of 7', YELLOW, BOLD)}: Authentication (Username & Password)")
    separator("─", 55)

    username = ""
    password = ""

    if is_checkpoint:
        print()
        print(f"  {c('Check Point uses IP-based authentication', BRIGHT_WHITE, BOLD)}")
        print(f"  {dim('No username or password is needed. Check Point identifies your server')}")
        print(f"  {dim('by the sending IP address you registered in the Harmony Email portal')}")
        print(f"  {dim('under Security Settings > Relay > Relay Sources.')}")
        print()
        print(f"  {c('If your email is rejected:', YELLOW, BOLD)}")
        print(f"    {dim('- Verify your sending IP is registered and the relay source is enabled')}")
        print(f"    {dim('- Confirm your domain DNS records (MX, SPF, DKIM) have been verified')}")
        print(f"    {dim('- DNS verification can take up to 72 hours after adding records')}")
        print()
        log_info("Skipping authentication (Check Point uses IP-based auth)")
    else:
        print()
        print(f"  {c('Do you need to authenticate?', BRIGHT_WHITE, BOLD)}")
        print(f"  {dim('Most SMTP servers require you to log in with a username and password')}")
        print(f"  {dim('before they will accept email from you. This proves you are authorized')}")
        print(f"  {dim('to send email through that server.')}")
        print()
        print(f"  {c('When you DO need credentials:', CYAN)}")
        print(f"    {dim('- Any cloud/hosted email provider (Gmail, O365, SendGrid, etc.)')}")
        print(f"    {dim('- Any server configured for authenticated submission')}")
        print()
        print(f"  {c('When you might NOT need credentials:', CYAN)}")
        print(f"    {dim('- Local relay server (localhost Postfix/Sendmail)')}")
        print(f"    {dim('- Internal mail relay on a trusted network')}")
        print(f"    {dim('- Check Point Harmony Email (IP-based auth, no password)')}")
        print()
        print(f"  {c('IMPORTANT — App Passwords:', YELLOW, BOLD)}")
        print(f"    {dim('If your email account has two-factor authentication (2FA/MFA) enabled,')}")
        print(f"    {dim('your regular password will NOT work for SMTP. You need an App Password:')}")
        print(f"    {dim('  Gmail:     myaccount.google.com -> Security -> App Passwords')}")
        print(f"    {dim('  Outlook:   App Password from your Microsoft account security')}")
        print(f"    {dim('  Yahoo:     Account Security -> Generate App Password')}")
        print(f"    {dim('  iCloud:    appleid.apple.com -> App-Specific Passwords')}")
        sendgrid_note = '  SendGrid:  Username = literal "apikey", Password = your API key'
        print(f"    {dim(sendgrid_note)}")
        print()

        use_auth = prompt_yes_no("Authenticate with username & password?",
                                 default=bool(config.get("username", True)))

        if use_auth:
            username = prompt("Username", default=config.get("username", ""))
            password = prompt("Password", default=config.get("password", ""), password=True)

    config["username"] = username
    config["password"] = password

    # ── Step 5: Sender Identity ──────────────────────────────────────────
    print()
    print(f"  {c('STEP 5 of 7', YELLOW, BOLD)}: Sender Identity (From Address)")
    separator("─", 55)

    print()
    from_label = 'What is the "From" address?'
    print(f"  {c(from_label, BRIGHT_WHITE, BOLD)}")
    print(f"  {dim('This is the sender identity that appears in the recipients inbox.')}")
    print(f"  {dim('It has two parts:')}")
    print()
    print(f"    {c('From Name:', CYAN)}  {dim('A display name (e.g., IT Department, John Smith)')}")
    print(f"    {c('From Email:', CYAN)} The actual email address (e.g., john@company.com)")
    print()
    print(f"  {c('Important:', YELLOW, BOLD)}")
    print(f"  {dim('The From Email must be an address your SMTP server is authorized to')}")
    print(f"  {dim('send from. Sending from an unauthorized address will be rejected')}")
    print(f"  {dim('with error 550 or 553. Typically, this must be:')}")
    print(f"    {dim('- The same email address you authenticated with, OR')}")
    print(f"    {dim('- An alias/identity configured on the server, OR')}")
    print(f"    {dim('- An address on a verified sending domain (SES, SendGrid, etc.)')}")
    print()

    from_name = prompt("From Name", default=config.get("from_name", ""), required=False)
    from_email = prompt("From Email", default=config.get("from_email", ""))
    if not validate_email(from_email):
        show_warning_box(f"'{from_email}' doesn't look like a valid email address.\n"
                         "  Expected format: user@domain.tld")
        if not prompt_yes_no("Continue anyway?", default=False):
            return
    config["from_name"] = from_name
    config["from_email"] = from_email

    # ── Step 6: Recipients ───────────────────────────────────────────────
    print()
    print(f"  {c('STEP 6 of 7', YELLOW, BOLD)}: Recipients (To Address)")
    separator("─", 55)

    print()
    print(f"  {c('Who should receive this email?', BRIGHT_WHITE, BOLD)}")
    print(f"  {dim('Enter one or more email addresses. For testing, send to yourself first')}")
    print(f"  {dim('to verify delivery before sending to others.')}")
    print()
    print(f"  {dim('You can enter multiple addresses separated by commas:')}")
    print(f"    {dim('Example: test@example.com, admin@yourdomain.com')}")
    print()
    print(f"  {dim('Or load from companions/recipients.csv for bulk testing.')}")
    print()

    load_csv = prompt_yes_no("Load recipients from CSV file?", default=False)
    recipients = []
    if load_csv:
        recipients = _load_recipients_csv()

    if not recipients:
        raw_to = prompt("To (email addresses, comma-separated)")
        recipients = parse_recipients(raw_to)

    if not recipients:
        show_error_box("At least one recipient is required.")
        return

    # Validate recipients
    invalid = [r for r in recipients if not validate_email(r)]
    if invalid:
        show_warning_box(f"These don't look like valid email addresses:\n  {', '.join(invalid)}")
        if not prompt_yes_no("Continue with valid recipients only?", default=True):
            return
        recipients = [r for r in recipients if validate_email(r)]
        if not recipients:
            show_error_box("No valid recipients remaining.")
            return

    print(f"\n  {info('Recipients:')} {', '.join(recipients)}")

    # ── Step 7: Email Content ────────────────────────────────────────────
    print()
    print(f"  {c('STEP 7 of 7', YELLOW, BOLD)}: Email Content (Subject & Body)")
    separator("─", 55)

    print()
    print(f"  {c('What should the email say?', BRIGHT_WHITE, BOLD)}")
    print(f"  {dim('You can choose a pre-built template or write your own message.')}")
    print()
    print(f"  {c('Templates:', CYAN)} Pre-made HTML and plain text test emails. The HTML templates")
    print(f"  {dim('test whether the receiving mail client can render styled content.')}")
    print()
    print(f"  {c('HTML vs Plain Text:', CYAN)}")
    print(f"  {dim('  HTML emails include formatting (colors, tables, links).')}")
    print(f"  {dim('  Plain text emails are simpler but universally supported.')}")
    print(f"  {dim('  When you send HTML, a plain-text fallback is automatically included')}")
    print(f"  {dim('  for mail clients that cannot render HTML (multipart/alternative).')}")
    print()

    subject, body, content_type = _get_email_content(config)

    if not body.strip():
        show_error_box("Email body cannot be empty.")
        return

    # Fill template placeholders now so the review shows actual values
    body = _fill_template_placeholders(body, config, recipients)

    # ── Review & Confirm ─────────────────────────────────────────────────
    section_header("REVIEW YOUR EMAIL")
    _print_send_summary(config, recipients, subject, body, content_type)

    if not prompt_yes_no("Send this email?", default=True):
        # Offer to save as profile
        if prompt_yes_no("Save these settings as a profile for later?", default=False):
            name = prompt("Profile name", default=f"{host}-profile")
            create_profile(name, config)
            _warn_plaintext_save()
        return

    # ── Pre-Flight Checks ────────────────────────────────────────────────
    section_header("PRE-FLIGHT CHECKS")
    print()
    print(f"  {dim('Running connection checks before attempting to send...')}")
    print(f"  {dim('This verifies that the server is reachable before we try the full')}")
    print(f"  {dim('SMTP conversation, so you get faster feedback on connection issues.')}")
    print()

    checks = preflight_check(host, port)
    has_fail = False
    for level, msg in checks:
        if level == "ok":
            log_success(msg)
        elif level == "warn":
            log_hint(msg)
        elif level == "fail":
            log_error(msg)
            has_fail = True

    if has_fail:
        print()
        show_error_box("Pre-flight check FAILED",
                       ["The server could not be reached. See details above."])
        if not prompt_yes_no("Try sending anyway? (Connection will likely fail)", default=False):
            log_hint("Suggestions:")
            log_hint("  - Double-check the hostname and port")
            log_hint("  - Run a Port Connectivity Test (Main Menu option 5) for more details")
            log_hint("  - Try a different port: 587, 465, or 2525")
            log_hint("  - Check if your firewall allows outbound connections on this port")
            press_enter_to_continue()
            return
    else:
        print()
        log_success("Pre-flight checks passed. Proceeding with SMTP send.")

    # ── Send ─────────────────────────────────────────────────────────────
    section_header("SENDING EMAIL — SMTP SESSION LOG")
    print()
    print(f"  {dim('Below is the real-time log of the SMTP conversation between your')}")
    print(f"  {dim('computer and the server. Each step is explained as it happens.')}")
    print()

    result = send_email(
        host=host,
        port=port,
        tls_mode=tls_mode,
        username=username,
        password=password,
        from_name=from_name,
        from_email=from_email,
        recipients=recipients,
        subject=subject,
        body=body,
        content_type=content_type,
    )

    # ── Result & Diagnostics ─────────────────────────────────────────────
    print()
    separator("━", 60)

    if result.success:
        show_success_box("Email Sent Successfully!", [
            result.message,
            f"Elapsed: {result.elapsed_seconds:.2f}s",
        ])
        print(f"  {c('What to check next:', BRIGHT_WHITE, BOLD)}")
        print(f"    {dim('1. Check the recipients inbox (and spam/junk folder)')}")
        print(f"    {dim('2. View the email headers for SPF, DKIM, and DMARC results')}")
        print(f"    {dim('3. All three should show pass for optimal deliverability')}")
        print(f"    {dim('4. If the email went to spam, check the Reference Guide (option 6)')}")
        print()

        if result.recipients_rejected:
            print(f"  {c('Note:', YELLOW, BOLD)} Some recipients were rejected:")
            for addr, (rcode, rmsg) in result.recipients_rejected.items():
                print(f"    {c('REJECTED:', RED)} {addr} — {rcode}: {rmsg}")
            print()

    else:
        # Full failure diagnostic report
        diagnose_full_failure(result)

        # Offer to retry with different settings
        _offer_retry(config, recipients, subject, body, content_type, result)

    # Offer to save profile
    if prompt_yes_no("Save these SMTP settings as a profile?", default=False):
        name = prompt("Profile name", default=f"{host}-profile")
        create_profile(name, config)
        _warn_plaintext_save()

    press_enter_to_continue()


def _offer_retry(config, recipients, subject, body, content_type, result):
    """
    After a failure, offer the user options to retry with adjustments
    based on the specific error that occurred.
    """
    cat = result.error_category

    print(f"  {c('RETRY OPTIONS', BRIGHT_WHITE, BOLD)}")
    separator("─", 55)
    print()

    options = [("quit", "Return to Main Menu")]

    if cat in ("connection", "tls"):
        if config.get("port") != 587:
            options.insert(0, ("try587", f"Retry with port 587 + STARTTLS"))
        if config.get("port") != 465:
            options.insert(0, ("try465", f"Retry with port 465 + Implicit SSL"))
        if config.get("port") != 2525:
            options.insert(0, ("try2525", f"Retry with port 2525 + STARTTLS"))

    if cat == "auth":
        options.insert(0, ("reauth", "Retry with different credentials"))

    if cat == "sender":
        options.insert(0, ("resender", "Retry with a different From address"))

    options.insert(0, ("asis", "Retry with the same settings"))

    retry = prompt_choice("What would you like to do?", options, default=len(options))

    if retry == "quit":
        return
    elif retry == "asis":
        _retry_send(config, recipients, subject, body, content_type)
    elif retry == "try587":
        config["port"] = 587
        config["tls_mode"] = TLS_STARTTLS
        log_info("Switching to port 587 + STARTTLS")
        _retry_send(config, recipients, subject, body, content_type)
    elif retry == "try465":
        config["port"] = 465
        config["tls_mode"] = TLS_IMPLICIT
        log_info("Switching to port 465 + Implicit SSL/TLS")
        _retry_send(config, recipients, subject, body, content_type)
    elif retry == "try2525":
        config["port"] = 2525
        config["tls_mode"] = TLS_STARTTLS
        log_info("Switching to port 2525 + STARTTLS")
        _retry_send(config, recipients, subject, body, content_type)
    elif retry == "reauth":
        config["username"] = prompt("New Username")
        config["password"] = prompt("New Password", password=True)
        _retry_send(config, recipients, subject, body, content_type)
    elif retry == "resender":
        config["from_email"] = prompt("New From Email")
        _retry_send(config, recipients, subject, body, content_type)


def _retry_send(config, recipients, subject, body, content_type):
    """Re-run the send with updated config."""
    section_header("RETRYING SEND")

    result = send_email(
        host=config["host"],
        port=config.get("port", 587),
        tls_mode=config.get("tls_mode", TLS_STARTTLS),
        username=config.get("username", ""),
        password=config.get("password", ""),
        from_name=config.get("from_name", ""),
        from_email=config.get("from_email", ""),
        recipients=recipients,
        subject=subject,
        body=body,
        content_type=content_type,
    )

    print()
    separator("━", 60)
    if result.success:
        show_success_box("Email Sent Successfully on Retry!", [result.message])
    else:
        show_error_box("Retry Also Failed", [result.message])
        diagnose_full_failure(result)


# ═══════════════════════════════════════════════════════════════════════════
#  QUICK SEND (Load config from file and send)
# ═══════════════════════════════════════════════════════════════════════════

def quick_send():
    """Load config from companion files or profiles and go straight to send."""
    section_header("QUICK SEND")

    print()
    print(f"  {dim('Quick Send loads your saved settings and sends with minimal prompts.')}")
    print(f"  {dim('For full guidance, use the Send Email Wizard (option 1) instead.')}")
    print()

    source = prompt_choice("Load settings from:", [
        ("profile", "Saved Profile", "Load a previously saved SMTP profile"),
        ("companion", "Companion Files", "Load from companions/my_smtp_config.json + my_email.json"),
    ], default=1)

    config = {}
    subject = ""
    body = ""
    recipients = []

    if source == "profile":
        profiles = list_profiles()
        if not profiles:
            show_error_box("No saved profiles found.", ["Create one in the Send Wizard or Manage Profiles."])
            return
        config = _select_profile()
        if not config:
            return
    else:
        config = _load_companion_config({})
        email_data = _load_companion_email()
        if email_data:
            config["from_name"] = email_data.get("from_name", config.get("from_name", ""))
            config["from_email"] = email_data.get("from_email", config.get("from_email", ""))
            subject = email_data.get("subject", "")
            body = email_data.get("body", "")
            recipients = parse_recipients(email_data.get("to", ""))

    # Fill any missing fields
    if not config.get("host"):
        config["host"] = prompt("SMTP Host")
    if not config.get("from_email"):
        config["from_email"] = prompt("From Email")
    if not recipients:
        raw_to = prompt("To (comma-separated)")
        recipients = parse_recipients(raw_to)
    if not subject:
        subject = prompt("Subject", default="SMTP Test")
    if not body:
        body = prompt("Body (or press Enter for default)", default="This is a test email.", required=False)

    content_type = "auto"

    # Fill template placeholders before review
    body = _fill_template_placeholders(body, config, recipients)

    # Confirm and send
    _print_send_summary(config, recipients, subject, body, content_type)

    if not prompt_yes_no("Send?", default=True):
        return

    # Pre-flight
    print()
    log_step("Running pre-flight checks...")
    checks = preflight_check(config["host"], config.get("port", 587))
    has_fail = False
    for level, msg in checks:
        if level == "ok":
            log_success(msg)
        elif level == "warn":
            log_hint(msg)
        elif level == "fail":
            log_error(msg)
            has_fail = True

    if has_fail:
        if not prompt_yes_no("Pre-flight failed. Try sending anyway?", default=False):
            press_enter_to_continue()
            return

    result = send_email(
        host=config["host"],
        port=config.get("port", 587),
        tls_mode=config.get("tls_mode", TLS_STARTTLS),
        username=config.get("username", ""),
        password=config.get("password", ""),
        from_name=config.get("from_name", ""),
        from_email=config.get("from_email", ""),
        recipients=recipients,
        subject=subject,
        body=body,
        content_type=content_type,
    )

    print()
    separator("━", 60)
    if result.success:
        show_success_box("Sent!", [result.message])
    else:
        show_error_box("Send Failed", [result.message])
        diagnose_full_failure(result)
        _offer_retry(config, recipients, subject, body, content_type, result)

    press_enter_to_continue()


# ═══════════════════════════════════════════════════════════════════════════
#  PROFILE MANAGEMENT
# ═══════════════════════════════════════════════════════════════════════════

def manage_profiles_menu():
    """Profile CRUD menu."""
    while True:
        section_header("MANAGE PROFILES")

        print()
        print(f"  {dim('Profiles save your SMTP settings so you do not have to re-enter them.')}")
        print(f"  {dim('Create a profile after a successful send to reuse those settings.')}")
        print()

        profiles = list_profiles()

        if profiles:
            headers = ["#", "Name", "Host", "Port", "Created"]
            rows = []
            for i, p in enumerate(profiles, 1):
                created = p.get("created_at", "")[:10]
                rows.append([
                    str(i),
                    p.get("name", "unnamed"),
                    p.get("smtp", {}).get("host", ""),
                    str(p.get("smtp", {}).get("port", "")),
                    created,
                ])
            print_table(headers, rows, col_widths=[4, 20, 25, 6, 12])
        else:
            print(f"  {dim('No saved profiles yet. Create one from the Send Wizard after a')}")
            print(f"  {dim('successful send, or create one manually below.')}")

        if profiles:
            print()
            print(f"  {c('SECURITY:', RED, BOLD)} {dim('Profiles store credentials in plain text on disk.')}")

        print()
        print(f"    {c('[1]', BRIGHT_CYAN, BOLD)} Create new profile")
        print(f"    {c('[2]', BRIGHT_CYAN, BOLD)} View profile details")
        print(f"    {c('[3]', BRIGHT_CYAN, BOLD)} Delete a profile")
        print(f"    {c('[4]', RED, BOLD)}  {c('Wipe ALL saved data', RED)} — delete all profiles & reset companions")
        print(f"    {c('[0]', RED, BOLD)} Back to main menu")
        print()

        raw = prompt("Choose", required=True)
        try:
            choice = int(raw)
        except ValueError:
            continue

        if choice == 0:
            return
        elif choice == 1:
            _create_profile_wizard()
        elif choice == 2:
            if profiles:
                idx = prompt_int("Profile #", default=1, min_val=1, max_val=len(profiles))
                _print_profile_detail(profiles[idx - 1])
                press_enter_to_continue()
            else:
                log_info("No profiles to view.")
        elif choice == 3:
            if profiles:
                idx = prompt_int("Delete profile #", min_val=1, max_val=len(profiles))
                p = profiles[idx - 1]
                if prompt_yes_no(f"Delete '{p.get('name')}'?", default=False):
                    delete_profile(p["id"])
            else:
                log_info("No profiles to delete.")
        elif choice == 4:
            print()
            print(f"  {c('This will:', RED, BOLD)}")
            print(f"    {dim('- Delete ALL saved profiles (credentials, server settings)')}")
            print(f"    {dim('- Reset companions/my_smtp_config.json to placeholder defaults')}")
            print(f"    {dim('- Reset companions/my_email.json to placeholder defaults')}")
            print(f"    {dim('- Reset companions/recipients.csv to placeholder defaults')}")
            print()
            if prompt_yes_no("Permanently delete all saved data?", default=False):
                p_count, c_count = wipe_all_saved_data()
                print()
                show_success_box("All saved data wiped", [
                    f"{p_count} profile(s) deleted",
                    f"{c_count} companion file(s) reset to defaults",
                    "No credentials remain on disk.",
                ])
            else:
                print(f"  {dim('Wipe cancelled.')}")


def _create_profile_wizard():
    """Create a new profile interactively."""
    print()
    print(f"  {dim('Enter the SMTP settings for this profile.')}")
    print()
    name = prompt("Profile name (a label for you to remember)")
    host = prompt("SMTP Host")
    port = prompt_int("Port", default=587)
    tls_mode = prompt_choice("TLS Mode", [
        (TLS_STARTTLS, "STARTTLS", "Most common — port 587"),
        (TLS_IMPLICIT, "Implicit SSL/TLS", "Full encryption — port 465"),
        (TLS_NONE, "None", "No encryption — local servers only"),
    ], default=1)
    username = prompt("Username (leave blank if not needed)", required=False)
    password = ""
    if username:
        password = prompt("Password", password=True)
    from_name = prompt("From Name (optional)", required=False)
    from_email = prompt("From Email (optional)", required=False)

    create_profile(name, {
        "host": host,
        "port": port,
        "tls_mode": tls_mode,
        "username": username,
        "password": password,
        "from_name": from_name,
        "from_email": from_email,
    })
    if username or password:
        _warn_plaintext_save()


def _print_profile_detail(profile):
    """Print detailed profile information."""
    print()
    print(f"  {header('Profile: ' + profile.get('name', 'unnamed'))}")
    separator("─", 50)
    smtp = profile.get("smtp", {})
    sender = profile.get("sender", {})
    print(f"    ID:        {dim(profile.get('id', ''))}")
    print(f"    Host:      {smtp.get('host', '')}")
    print(f"    Port:      {smtp.get('port', '')}")
    print(f"    TLS:       {smtp.get('tls_mode', '')}")
    print(f"    Username:  {smtp.get('username', '') or dim('(none)')}")
    print(f"    Password:  {'****' if smtp.get('password') else dim('(none)')}")
    print(f"    From:      {sender.get('from_name', '')} <{sender.get('from_email', '')}>")
    print(f"    Created:   {profile.get('created_at', '')[:19]}")


# ═══════════════════════════════════════════════════════════════════════════
#  TEMPLATE BROWSER
# ═══════════════════════════════════════════════════════════════════════════

def template_browser():
    """Browse and preview email templates."""
    while True:
        print_template_menu()

        raw = prompt("Choose a template to preview (0 to go back)", required=True)
        try:
            choice = int(raw)
        except ValueError:
            continue

        if choice == 0:
            return

        if 1 <= choice <= len(TEMPLATE_CATALOG):
            filename = TEMPLATE_CATALOG[choice - 1][0]
            display_name = TEMPLATE_CATALOG[choice - 1][1]
            content = load_template(filename)
            if content:
                section_header(f"PREVIEW: {display_name}")
                preview_template(content, max_lines=40)
                print()
                print(f"  {dim(f'File: templates/{filename}')}")
                print(f"  {dim('You can edit this file directly with any text editor to customize it.')}")
                print()
                print(f"  {c('Template placeholders (auto-filled when sending):', CYAN)}")
                print(f"    {dim('{{DATETIME}}   — Current date and time')}")
                print(f"    {dim('{{FROM_NAME}}  — Your sender name')}")
                print(f"    {dim('{{FROM_EMAIL}} — Your sender email')}")
                print(f"    {dim('{{TO_EMAIL}}   — Recipient address(es)')}")
                print(f"    {dim('{{SMTP_HOST}}  — SMTP server hostname')}")
                print(f"    {dim('{{SMTP_PORT}}  — Port number')}")
                print(f"    {dim('{{TLS_MODE}}   — TLS mode (STARTTLS/IMPLICIT/NONE)')}")
            else:
                log_error(f"Template file not found: templates/{filename}")

            press_enter_to_continue()


# ═══════════════════════════════════════════════════════════════════════════
#  PORT CONNECTIVITY TEST
# ═══════════════════════════════════════════════════════════════════════════

def port_test_wizard():
    """Interactive port connectivity test."""
    section_header("PORT CONNECTIVITY TEST")

    print()
    print(f"  {c('What does this test do?', BRIGHT_WHITE, BOLD)}")
    print(f"  {dim('This test checks if a TCP port is reachable on a remote server.')}")
    print(f"  {dim('It performs two checks:')}")
    print(f"    {c('1.', CYAN)} {dim('DNS Resolution — Can we look up the servers IP address?')}")
    print(f"    {c('2.', CYAN)} {dim('TCP Connection — Can we actually connect to the port?')}")
    print()
    print(f"  {dim('This tells you whether the port is:')}")
    print(f"    {c('OPEN', GREEN, BOLD)}     — Service is listening and accepting connections")
    print(f"    {c('CLOSED', RED, BOLD)}   — Host is reachable but nothing is listening on this port")
    print(f"    {c('FILTERED', YELLOW, BOLD)} — No response (likely blocked by a firewall)")
    print()
    print(f"  {dim('If a port test fails, the SMTP send will definitely fail too.')}")
    print(f"  {dim('Run this test first to save time troubleshooting.')}")
    print()

    host = prompt("Hostname to test")
    if not host:
        return

    print()
    test_mode = prompt_choice("Test mode", [
        ("common", "All common SMTP ports", "Tests 25, 465, 587, 2525 — shows which are open"),
        ("single", "Single port", "Test one specific port number"),
    ], default=1)

    print()
    if test_mode == "common":
        ports = [25, 465, 587, 2525]
        results = []
        for port in ports:
            ok, msg, elapsed = test_port_connectivity(host, port)
            port_info = get_port_info(port)
            status = success("OPEN") if ok else error("CLOSED/FILTERED")
            results.append([
                str(port),
                port_info["name"] if port_info else "",
                status,
                f"{elapsed:.3f}s",
            ])
            print()

        section_header("PORT TEST RESULTS")
        print()
        print_table(
            ["Port", "Service", "Status", "Time"],
            results,
            col_widths=[8, 25, 20, 10],
        )
        print()

        # Analysis
        open_ports = [r[0] for r in results if "OPEN" in str(r[2])]
        if open_ports:
            print(f"  {c('Recommendation:', GREEN, BOLD)}")
            if "587" in open_ports:
                print(f"    Use port {c('587', BRIGHT_WHITE, BOLD)} with STARTTLS — this is the standard choice.")
            elif "465" in open_ports:
                print(f"    Use port {c('465', BRIGHT_WHITE, BOLD)} with Implicit SSL/TLS.")
            elif "2525" in open_ports:
                print(f"    Use port {c('2525', BRIGHT_WHITE, BOLD)} with STARTTLS (alternative port).")
            elif "25" in open_ports:
                print(f"    Port {c('25', BRIGHT_WHITE, BOLD)} is open, but it's primarily for server-to-server relay.")
                print(f"    {dim('You may need to authenticate or use a different port for submission.')}")
        else:
            print(f"  {c('All ports are closed or filtered.', RED, BOLD)}")
            print(f"    {dim('Possible causes:')}")
            print(f"    {dim('  - Wrong hostname')}")
            print(f"    {dim('  - Server does not run an SMTP service')}")
            print(f"    {dim('  - Firewall is blocking all SMTP ports')}")
            print(f"    {dim('  - If on a cloud server, SMTP ports may need to be explicitly opened')}")
        print()
    else:
        port = prompt_int("Port number", default=587, min_val=1, max_val=65535)
        ok, msg, elapsed = test_port_connectivity(host, port)

    press_enter_to_continue()


# ═══════════════════════════════════════════════════════════════════════════
#  SMTP REFERENCE GUIDE
# ═══════════════════════════════════════════════════════════════════════════

def reference_guide_menu():
    """Educational reference guide."""
    while True:
        section_header("SMTP REFERENCE GUIDE")
        print()
        print(f"  {dim('Educational resources for understanding and troubleshooting SMTP.')}")
        print()
        print(f"    {c('[1]', BRIGHT_CYAN, BOLD)} Port Reference Guide      — Which port to use and why")
        print(f"    {c('[2]', BRIGHT_CYAN, BOLD)} TLS/SSL Mode Guide        — Encryption options explained")
        print(f"    {c('[3]', BRIGHT_CYAN, BOLD)} SMTP Error Code Lookup    — Look up what an error code means")
        print(f"    {c('[4]', BRIGHT_CYAN, BOLD)} DNS Authentication Guide  — SPF, DKIM, DMARC explained")
        print(f"    {c('[5]', BRIGHT_CYAN, BOLD)} Common Provider Settings  — Pre-configured SMTP server details")
        print(f"    {c('[6]', BRIGHT_CYAN, BOLD)} SMTP Troubleshooting      — Common problems and how to fix them")
        print(f"    {c('[0]', RED, BOLD)} Back to main menu")
        print()

        raw = prompt("Choose", required=True)
        try:
            choice = int(raw)
        except ValueError:
            continue

        if choice == 0:
            return
        elif choice == 1:
            print_port_guide()
            press_enter_to_continue()
        elif choice == 2:
            print_tls_guide()
            press_enter_to_continue()
        elif choice == 3:
            _error_code_lookup()
        elif choice == 4:
            _dns_auth_guide()
            press_enter_to_continue()
        elif choice == 5:
            _show_provider_settings()
            press_enter_to_continue()
        elif choice == 6:
            _troubleshooting_guide()
            press_enter_to_continue()


def _error_code_lookup():
    """Look up an SMTP error code."""
    print()
    print(f"  {dim('SMTP servers respond with 3-digit numeric codes. The first digit tells')}")
    print(f"  {dim('you the category:')}")
    print(f"    {c('2xx', GREEN, BOLD)} = Success")
    print(f"    {c('3xx', CYAN, BOLD)} = Server needs more information")
    print(f"    {c('4xx', YELLOW, BOLD)} = Temporary failure (try again later)")
    print(f"    {c('5xx', RED, BOLD)} = Permanent failure (something must be fixed)")
    print()

    code = prompt_int("Enter SMTP error code (e.g., 535, 550, 421)", min_val=200, max_val=599)
    diagnose_error(code)

    # Also allow entering a raw server message
    raw_msg = prompt("Paste the server's error message (optional, Enter to skip)", required=False)
    if raw_msg:
        keywords = analyze_server_message(raw_msg)
        if keywords:
            print(f"\n  {c('Server message analysis:', BRIGHT_CYAN, BOLD)}")
            separator("─", 55)
            for keyword_type, explanation in keywords:
                print(f"\n  {c('DETECTED:', YELLOW, BOLD)} {c(keyword_type, BRIGHT_WHITE, BOLD)}")
                for line in explanation.split("\n"):
                    print(f"    {line}")
        else:
            print(f"\n  {dim('No specific patterns detected in the message.')}")
            print(f"  {dim('The error code analysis above should still help.')}")

    press_enter_to_continue()


def _dns_auth_guide():
    """Print DNS authentication education."""
    section_header("DNS EMAIL AUTHENTICATION")

    print()
    print(f"  {dim('Email authentication proves that YOU are authorized to send email')}")
    print(f"  {dim('from YOUR domain. Without proper authentication, receiving servers')}")
    print(f"  {dim('are more likely to reject or spam-folder your email.')}")
    print()
    print(f"  {dim('There are three records you need in your domains DNS:')}")
    print()

    guides = [
        ("SPF (Sender Policy Framework)", [
            "WHAT: A DNS TXT record that lists which servers can send email for your domain.",
            "",
            "WHY:  Without SPF, anyone can forge email from your domain. SPF lets",
            "      receiving servers verify that the sending IP is authorized.",
            "",
            "HOW IT WORKS:",
            "  1. You publish a TXT record in your domain's DNS listing allowed sending IPs",
            "  2. When someone receives email 'from' your domain, they look up your SPF record",
            "  3. They check: is the sending server's IP in the SPF record?",
            "  4. If yes -> spf=pass (good!). If no -> spf=fail (may be rejected or spammed)",
            "",
            "EXAMPLE DNS RECORD:",
            "  yourdomain.com  TXT  \"v=spf1 include:_spf.google.com include:sendgrid.net ~all\"",
            "",
            "  Breaking it down:",
            "    v=spf1                        -> This is an SPF record, version 1",
            "    include:_spf.google.com       -> Allow Google's email servers",
            "    include:sendgrid.net          -> Also allow SendGrid's servers",
            "    ~all                          -> Soft-fail everything else (mark as suspicious)",
            "    -all                          -> Hard-fail everything else (reject)",
            "",
            "HOW TO TEST:",
            "  nslookup -type=txt yourdomain.com",
            "  dig txt yourdomain.com",
        ]),
        ("DKIM (DomainKeys Identified Mail)", [
            "WHAT: A cryptographic signature added to every outgoing email that proves",
            "      the message came from you and wasn't modified in transit.",
            "",
            "WHY:  DKIM prevents email tampering. It's like a wax seal on a letter —",
            "      if the seal is intact, you know the letter hasn't been opened.",
            "",
            "HOW IT WORKS:",
            "  1. Your mail server has a private key (kept secret)",
            "  2. A matching public key is published in your DNS",
            "  3. Your server signs every outgoing email with the private key",
            "  4. Receiving servers use the public key from DNS to verify the signature",
            "  5. If it matches -> dkim=pass. If not -> dkim=fail",
            "",
            "EXAMPLE DNS RECORD:",
            "  selector._domainkey.yourdomain.com  TXT  \"v=DKIM1; k=rsa; p=MIGf...\"",
            "",
            "  The 'selector' is a label chosen by your email provider. Common ones:",
            "    google._domainkey.    (Gmail/Google Workspace)",
            "    selector1._domainkey. (Microsoft 365)",
            "    k1._domainkey.        (Mailchimp)",
            "",
            "NOTE: You usually don't create DKIM records manually. Your email provider",
            "      gives you the exact TXT record to add to your DNS.",
            "",
            "HOW TO TEST:",
            "  dig txt selector._domainkey.yourdomain.com",
        ]),
        ("DMARC (Domain-based Message Authentication)", [
            "WHAT: A DNS record that ties SPF and DKIM together and tells receiving",
            "      servers what to do when authentication fails.",
            "",
            "WHY:  SPF and DKIM alone don't tell the receiving server what to DO on",
            "      failure. DMARC adds a policy: monitor, quarantine, or reject.",
            "",
            "HOW IT WORKS:",
            "  1. You publish a DMARC policy in DNS at _dmarc.yourdomain.com",
            "  2. Receiving server checks: does SPF or DKIM pass AND align with the From?",
            "     'Align' means the domain in SPF/DKIM matches the From: domain",
            "  3. If aligned auth passes -> dmarc=pass",
            "  4. If not -> the policy (p=) tells the server what to do:",
            "     p=none       -> Do nothing (just monitor and send reports)",
            "     p=quarantine -> Put in spam/junk folder",
            "     p=reject     -> Reject the email entirely",
            "",
            "EXAMPLE DNS RECORD:",
            "  _dmarc.yourdomain.com  TXT  \"v=DMARC1; p=quarantine; rua=mailto:dmarc@yourdomain.com\"",
            "",
            "RECOMMENDED ROLLOUT:",
            "  1. Start with p=none to collect reports without affecting delivery",
            "  2. Review reports (rua= sends aggregate reports to your email)",
            "  3. Move to p=quarantine after you're confident SPF+DKIM are working",
            "  4. Finally move to p=reject for maximum protection",
            "",
            "HOW TO TEST:",
            "  dig txt _dmarc.yourdomain.com",
        ]),
    ]

    for title, lines in guides:
        print()
        print(f"  {c(title, BRIGHT_WHITE, BOLD)}")
        separator("─", 60)
        for line in lines:
            print(f"  {line}")
        print()


def _show_provider_settings():
    """Show common provider SMTP settings from companion file."""
    path = os.path.join(PROJECT_ROOT, "companions", "smtp_providers.json")
    try:
        with open(path, "r") as f:
            data = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        log_error("Could not load companions/smtp_providers.json")
        return

    section_header("COMMON SMTP PROVIDER SETTINGS")
    print()
    print(f"  {dim('These are pre-configured settings for popular email providers.')}")
    print(f"  {dim('Use these values in the Send Wizard or save them as profiles.')}")
    print()

    for provider in data.get("providers", []):
        name = provider["name"]
        host = provider["host"]
        port = provider["port"]
        tls = provider["tls_mode"]
        auth = "Yes" if provider["auth_required"] else "No"
        notes = provider.get("notes", "")

        print(f"  {c(name, BRIGHT_WHITE, BOLD)}")
        print(f"    Host: {c(host, CYAN)}  Port: {c(str(port), CYAN)}  TLS: {c(tls, CYAN)}  Auth: {auth}")
        if notes:
            print(f"    {dim(notes)}")
        print()


def _troubleshooting_guide():
    """Print a general SMTP troubleshooting guide."""
    section_header("SMTP TROUBLESHOOTING GUIDE")

    problems = [
        ("Connection timed out / Can't connect", [
            "The server isn't responding. Your connection attempt is being silently dropped.",
            "",
            "Checklist:",
            "  [ ] Is the hostname correct? Try: nslookup smtp.yourdomain.com",
            "  [ ] Is the port open? Run the Port Connectivity Test (Main Menu option 5)",
            "  [ ] Is your firewall allowing outbound connections on this port?",
            "  [ ] Are you on a cloud server (AWS/Azure/GCP)? Port 25 is often blocked.",
            "  [ ] Try a different port: 587, 465, 2525",
            "  [ ] Try the IP address directly instead of hostname",
        ]),
        ("Connection refused", [
            "The server is reachable, but nothing is listening on the port.",
            "",
            "Checklist:",
            "  [ ] Is the SMTP service running? (systemctl status postfix)",
            "  [ ] Is it listening on the right port? (ss -tlnp | grep 587)",
            "  [ ] Is the port number correct for this server?",
        ]),
        ("SSL/TLS errors", [
            "The encryption negotiation failed.",
            "",
            "Checklist:",
            "  [ ] Port 465 -> Must use Implicit SSL/TLS",
            "  [ ] Port 587 -> Must use STARTTLS",
            "  [ ] Port 25  -> Usually STARTTLS or None",
            "  [ ] Certificate expired? Check: openssl s_client -connect host:port -starttls smtp",
            "  [ ] Self-signed cert? Install a real one (Let's Encrypt is free)",
        ]),
        ("Authentication failed (535)", [
            "The server rejected your username/password.",
            "",
            "Checklist:",
            "  [ ] Is the username correct? (usually your full email address)",
            "  [ ] Is the password correct? (check for typos, caps lock)",
            "  [ ] Does your account have 2FA? You need an App Password instead.",
            "  [ ] Is SMTP AUTH enabled for your account?",
            "  [ ] For SendGrid: username must be literal 'apikey', password is your API key",
        ]),
        ("Sender rejected (550/553)", [
            "The server won't accept your From address.",
            "",
            "Checklist:",
            "  [ ] Are you authorized to send as this address?",
            "  [ ] Try using the same email address you authenticated with",
            "  [ ] Does your provider require verified sender domains?",
        ]),
        ("Relay access denied (550)", [
            "The server refuses to send email to external addresses on your behalf.",
            "",
            "Checklist:",
            "  [ ] Did you authenticate? (Relay usually requires login)",
            "  [ ] Are you using the right SMTP server? (Use your provider's, not the recipient's)",
            "  [ ] If it's your server: check mynetworks or SASL auth configuration",
        ]),
        ("Message rejected as spam (554)", [
            "The server's content or policy filter rejected your email.",
            "",
            "Checklist:",
            "  [ ] Check SPF record: nslookup -type=txt yourdomain.com",
            "  [ ] Check DKIM: is signing configured on your mail server?",
            "  [ ] Check DMARC: dig txt _dmarc.yourdomain.com",
            "  [ ] Check blacklists: mxtoolbox.com/blacklists",
            "  [ ] Review email content for spam triggers",
            "  [ ] Try sending a plain-text test first (simpler = less likely to trigger filters)",
        ]),
        ("Pipelining / Bare newline errors", [
            "The server detected a protocol violation in how commands were sent.",
            "",
            "Checklist:",
            "  [ ] Is there an SMTP proxy or firewall modifying traffic?",
            "  [ ] Postfix: check 'smtpd_forbid_bare_newline' setting",
            "  [ ] Try a different port or connection path",
            "  [ ] This can also happen with some NAT/firewall configurations",
        ]),
        ("Greylisting (451 - try again later)", [
            "This is NOT an error — it's a spam prevention technique!",
            "",
            "How greylisting works:",
            "  - Server rejects first-time sender/recipient pairs with a temporary error",
            "  - Legitimate mail servers will retry, spam bots usually don't",
            "  - After 5-30 minutes, the same email will be accepted",
            "",
            "Solution: Just wait 5-30 minutes and send again.",
        ]),
    ]

    for title, lines in problems:
        print()
        print(f"  {c(title, BRIGHT_WHITE, BOLD)}")
        separator("─", 60)
        for line in lines:
            print(f"  {line}")
        print()


# ═══════════════════════════════════════════════════════════════════════════
#  API PROVIDER SEND
# ═══════════════════════════════════════════════════════════════════════════

def api_send_wizard():
    """Send email via an API provider."""
    try:
        from lib.api_providers import (
            list_providers, get_provider, send_via_api,
            check_requests_available, PROVIDERS
        )
    except ImportError:
        log_error("API providers module could not be loaded.")
        press_enter_to_continue()
        return

    if not check_requests_available():
        press_enter_to_continue()
        return

    section_header("SEND VIA API PROVIDER")

    print()
    print(f"  {c('What is API sending?', BRIGHT_WHITE, BOLD)}")
    print(f"  {dim('Instead of connecting directly to an SMTP server, you can send email')}")
    print(f"  {dim('through a providers HTTP API. This is an alternative to SMTP that:')}")
    print(f"    {c('•', CYAN)} {dim('Bypasses port blocking (uses HTTPS port 443)')}")
    print(f"    {c('•', CYAN)} {dim('Is often easier to set up (just an API key)')}")
    print(f"    {c('•', CYAN)} {dim('Works even when SMTP ports are blocked by your network')}")
    print()
    print(f"  {dim('You will need an account and API key from your chosen provider.')}")
    print()

    providers = list_providers()
    choices = [(key, name) for key, name in providers]

    provider_key = prompt_choice("Choose a provider", choices)
    provider = get_provider(provider_key)

    print()
    print(f"  {info('Enter your')} {c(provider['name'], BRIGHT_WHITE, BOLD)} {info('credentials:')}")
    separator("─", 50)

    credentials = {}
    for field_key, field_name, is_secret, field_hint in provider["fields"]:
        print(f"    {dim(field_hint)}")
        val = prompt(field_name, password=is_secret)
        credentials[field_key] = val

    # Sender info
    print()
    from_name = prompt("From Name", required=False)
    from_email = prompt("From Email")
    raw_to = prompt("To (comma-separated)")
    recipients = parse_recipients(raw_to)
    subject = prompt("Subject", default="SMTP Test via API")

    # Template or custom
    use_template = prompt_yes_no("Use an email template?", default=False)
    if use_template:
        body = _select_template_body()
        if not body:
            body = prompt("Email body")
    else:
        body = prompt("Email body", default="This is a test email sent via API.")

    # Fill template placeholders with actual values
    api_config = {
        "from_name": from_name or "",
        "from_email": from_email,
        "host": f"{provider['name']} API",
        "port": "443",
        "tls_mode": "HTTPS",
    }
    body = _fill_template_placeholders(body, api_config, recipients)

    print()
    if not prompt_yes_no("Send?", default=True):
        return

    section_header("SENDING VIA API")
    ok, msg = send_via_api(provider_key, credentials, from_name, from_email, recipients, subject, body)

    print()
    if ok:
        show_success_box(f"Sent via {provider['name']}!", [msg])
    else:
        show_error_box(f"Failed via {provider['name']}", [msg])
        log_hint("Common causes:")
        log_hint("  - Invalid API key or credentials")
        log_hint("  - Sender address not verified with the provider")
        log_hint("  - Provider account not fully set up")
        log_hint(f"  - Check your {provider['name']} dashboard for more details")

    press_enter_to_continue()


# ═══════════════════════════════════════════════════════════════════════════
#  COMPANION FILES MENU
# ═══════════════════════════════════════════════════════════════════════════

def companion_files_menu():
    """Show companion files and how to edit them."""
    section_header("COMPANION FILES")

    companions_dir = os.path.join(PROJECT_ROOT, "companions")

    print()
    print(f"  {c('What are companion files?', BRIGHT_WHITE, BOLD)}")
    print(f"  {dim('Companion files are pre-made JSON and CSV files that you fill in with')}")
    print(f"  {dim('your own settings. They let you pre-configure your SMTP settings, email')}")
    print(f"  {dim('draft, and recipient list so you do not have to type everything each time.')}")
    print()
    print(f"  {dim('Open them in any text editor (nano, vim, VS Code, etc.), fill in your')}")
    print(f"  {dim('values, save the file, and then load them in the Send Wizard.')}")
    print()
    separator("─", 55)
    print()

    files = [
        ("my_smtp_config.json", "Your SMTP server settings — host, port, TLS, credentials",
         "Fill in your server connection details. The wizard can load this."),
        ("my_email.json", "Your email draft — from, to, subject, body",
         "Pre-write your test email. Loaded by Quick Send and the wizard."),
        ("recipients.csv", "Recipient list — one email per row for bulk testing",
         "Add one email address per row. Useful for testing delivery to multiple addresses."),
        ("smtp_providers.json", "Reference: 17 preconfigured SMTP provider configurations",
         "Read-only reference. Copy values from here into your own config file."),
        ("Credential_and_API_load.txt", "Scratchpad for credentials and API keys",
         "NOT read by the app. A place to collect your passwords/keys before entering them."),
        ("claude_smtp_assistant.md", "Claude AI assistant guide for this application",
         "Give this file to Claude to get help configuring and using SMTP Send Client."),
    ]

    for fname, desc, howto in files:
        path = os.path.join(companions_dir, fname)
        exists = os.path.exists(path)
        status = success("exists") if exists else warning("missing")

        print(f"  {c(fname, BRIGHT_WHITE, BOLD)}  [{status}]")
        print(f"    {dim(desc)}")
        print(f"    {dim(howto)}")
        print(f"    {dim(f'Path: {path}')}")
        print()

    print(f"  {c('How to edit:', YELLOW, BOLD)}")
    print(f"    {dim('nano companions/my_smtp_config.json')}")
    print(f"    {dim('vim companions/my_email.json')}")
    print(f"    {dim('code companions/  (VS Code)')}")
    print()

    templates_dir = os.path.join(PROJECT_ROOT, "templates")
    print(f"  {c('Email Templates:', YELLOW, BOLD)}")
    print(f"    {dim(f'Directory: {templates_dir}')}")
    for tpl in TEMPLATE_CATALOG:
        fname = tpl[0]
        desc = tpl[1]
        print(f"    {c(fname, CYAN)} — {dim(desc)}")
    print()
    print(f"  {dim('Edit templates directly to customize HTML/text content.')}")
    print(f"  {dim('Placeholders like {{DATETIME}}, {{FROM_EMAIL}} are auto-filled at send time.')}")
    print()

    print(f"  {c('SECURITY NOTICE:', RED, BOLD)}")
    print(f"    {dim('If you enter real credentials in my_smtp_config.json, they are stored')}")
    print(f"    {dim('in PLAIN TEXT. Do not leave passwords in these files on shared systems.')}")
    print(f"    {dim('Use Manage Profiles -> Wipe All Data to reset files when done.')}")
    print(f"    {dim('Restrict access: chmod 600 companions/my_smtp_config.json')}")
    print()

    press_enter_to_continue()


# ═══════════════════════════════════════════════════════════════════════════
#  SECURITY: EXIT CLEANUP & PLAINTEXT WARNINGS
# ═══════════════════════════════════════════════════════════════════════════

def _warn_plaintext_save():
    """Print a security warning when saving credentials to disk."""
    print()
    print(f"  {c('SECURITY NOTICE:', RED, BOLD)} {c('Credentials saved in PLAIN TEXT', YELLOW, BOLD)}")
    print(f"    {dim('The profile file on disk contains your username and password')}")
    print(f"    {dim('in plain text (unencrypted). Anyone with access to this machine')}")
    print(f"    {dim('can read these files.')}")
    print()
    print(f"    {dim('Recommendations:')}")
    print(f"    {dim('  - Do NOT save profiles on shared or production servers')}")
    print(f"    {dim('  - Delete profiles when you are done testing (Main Menu -> Manage Profiles)')}")
    print(f"    {dim('  - Use the cleanup option when you exit the application')}")
    print(f"    {dim('  - Restrict file permissions: chmod 600 profiles/*.json')}")
    print()


def _exit_cleanup():
    """
    Called when the user exits. Checks for saved credentials and offers
    to wipe them so sensitive data is not left on disk.
    """
    print()
    separator("━", 55)
    print(f"  {c('EXIT — SECURITY CLEANUP', BRIGHT_WHITE, BOLD)}")
    separator("━", 55)
    print()

    # Check for any saved credentials
    findings = has_saved_credentials()
    profiles = list_profiles()

    if not findings and not profiles:
        print(f"  {dim('No saved credentials or profiles found. Nothing to clean up.')}")
        print()
        print(f"  {dim('Thank you for using SMTP Send Client by DNSai LLC.')}")
        print(f"  {dim('https://dnsai.com')}")
        print()
        return

    # Show what we found
    print(f"  {c('The following files contain sensitive data stored in PLAIN TEXT:', YELLOW, BOLD)}")
    print()

    if findings:
        for filepath, description in findings:
            print(f"    {c('!', RED, BOLD)} {c(filepath, BRIGHT_WHITE, BOLD)}")
            print(f"      {dim(description)}")
    elif profiles:
        for p in profiles:
            pid = p.get("id", "unknown")
            pname = p.get("name", "unnamed")
            has_pw = "Yes" if p.get("smtp", {}).get("password") else "No"
            print(f"    {c('!', RED, BOLD)} {c(f'profiles/{pid}.json', BRIGHT_WHITE, BOLD)}")
            print(f"      {dim(f'Profile: {pname} | Has password: {has_pw}')}")

    print()
    print(f"  {c('WARNING:', RED, BOLD)} {dim('These credentials are readable by anyone with access to this machine.')}")
    print()

    cleanup = prompt_choice("What would you like to do?", [
        ("wipe_all", "Delete ALL saved data",
         "Removes all profiles AND resets companion files to defaults"),
        ("wipe_profiles", "Delete profiles only",
         "Removes saved profiles but keeps companion files unchanged"),
        ("keep", "Keep everything",
         "Leave all files as they are (you can clean up later)"),
    ], default=3)

    if cleanup == "wipe_all":
        print()
        if prompt_yes_no(
            f"  {c('This will permanently delete all profiles and reset companion files.', YELLOW)}\n"
            f"  Are you sure?", default=False
        ):
            p_count, c_count = wipe_all_saved_data()
            print()
            log_success(f"Cleaned up: {p_count} profile(s) deleted, {c_count} companion file(s) reset")
        else:
            print(f"  {dim('Cleanup cancelled.')}")

    elif cleanup == "wipe_profiles":
        print()
        if prompt_yes_no("Delete all saved profiles?", default=True):
            count = delete_all_profiles()
            if count:
                log_success(f"Deleted {count} profile(s)")
            else:
                print(f"  {dim('No profiles to delete.')}")
            print()
            print(f"  {dim('Note: Companion files still contain any data you entered.')}")
            print(f"  {dim('Edit or reset them manually if needed:')}")
            print(f"    {dim('companions/my_smtp_config.json')}")
            print(f"    {dim('companions/my_email.json')}")
        else:
            print(f"  {dim('Cleanup cancelled.')}")

    else:
        print()
        print(f"  {dim('Keeping all saved data.')}")
        print(f"  {dim('Remember: credentials are stored in plain text on this machine.')}")
        print(f"  {dim('You can delete profiles later: Main Menu -> Manage Profiles -> Delete')}")

    print()
    print(f"  {dim('Thank you for using SMTP Send Client by DNSai LLC.')}")
    print(f"  {dim('https://dnsai.com')}")
    print()


# ═══════════════════════════════════════════════════════════════════════════
#  HELPER FUNCTIONS
# ═══════════════════════════════════════════════════════════════════════════

def _load_companion_config(existing_config):
    """Load SMTP config from companion JSON file."""
    path = os.path.join(PROJECT_ROOT, "companions", "my_smtp_config.json")
    if not os.path.exists(path):
        log_info(f"Config file not found: {path}")
        log_hint("Create companions/my_smtp_config.json with your settings.")
        log_hint("Or use the Companion Files menu (option 8) for details.")
        return existing_config

    try:
        with open(path, "r") as f:
            data = json.load(f)
        # Merge, skipping _keys (documentation keys)
        for key in ("host", "port", "tls_mode", "require_tls", "username", "password"):
            if key in data and data[key]:
                existing_config[key] = data[key]
        log_success(f"Loaded SMTP config from companions/my_smtp_config.json")
        return existing_config
    except (json.JSONDecodeError, IOError) as e:
        log_error(f"Failed to load config: {e}")
        log_hint("Check that the JSON is valid (no trailing commas, proper quoting).")
        return existing_config


def _load_companion_email():
    """Load email draft from companion JSON file."""
    path = os.path.join(PROJECT_ROOT, "companions", "my_email.json")
    if not os.path.exists(path):
        return None
    try:
        with open(path, "r") as f:
            data = json.load(f)
        log_success("Loaded email draft from companions/my_email.json")
        return data
    except (json.JSONDecodeError, IOError) as e:
        log_error(f"Failed to load email draft: {e}")
        log_hint("Check that the JSON is valid.")
        return None


def _load_recipients_csv():
    """Load recipients from the companion CSV file."""
    path = os.path.join(PROJECT_ROOT, "companions", "recipients.csv")
    if not os.path.exists(path):
        log_info("No recipients.csv found in companions/")
        log_hint("Create companions/recipients.csv with columns: email,name,notes")
        return []

    recipients = []
    try:
        with open(path, "r", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                email = row.get("email", "").strip()
                if email and validate_email(email):
                    recipients.append(email)
                elif email:
                    log_hint(f"Skipping invalid email in CSV: {email}")
        if recipients:
            log_success(f"Loaded {len(recipients)} recipient(s) from CSV")
        else:
            log_info("No valid emails found in recipients.csv")
            log_hint("Make sure the CSV has an 'email' column with valid addresses.")
    except (IOError, csv.Error) as e:
        log_error(f"Failed to read CSV: {e}")

    return recipients


def _get_email_content(config):
    """Get email subject and body from user or template."""
    content_source = prompt_choice("Email content source", [
        ("default", "Simple HTML Test (recommended)",
         "Professional HTML test email with your server details auto-filled"),
        ("template", "Choose a Different Template",
         "Pick from all 6 built-in HTML and plain text templates"),
        ("custom", "Write Custom Message", "Type your own subject and body"),
        ("file", "Load from Companion File", "Load from companions/my_email.json"),
    ], default=1)

    subject = ""
    body = ""
    content_type = "auto"

    if content_source == "default":
        # Auto-load the Simple HTML Test template
        body = load_template("simple_test.html")
        if body:
            subject = prompt("Subject", default="SMTP Test Email")
            content_type = "html"
            log_success("Loaded template: Simple Test (HTML)")
            print(f"  {dim('Template fields (DATETIME, FROM, TO, HOST, etc.) will be')}")
            print(f"  {dim('auto-filled with your actual settings before sending.')}")
            print()
        else:
            log_error("Could not load default template. Falling back to custom.")
            subject = prompt("Subject")
            body = _prompt_multiline_body()
    elif content_source == "template":
        body = _select_template_body()
        if body:
            subject = prompt("Subject", default="SMTP Test Email")
            content_type = "html" if detect_html(body) else "plain"
            print(f"  {dim('Template fields (DATETIME, FROM, TO, HOST, etc.) will be')}")
            print(f"  {dim('auto-filled with your actual settings before sending.')}")
            print()
        else:
            # Fallback to custom
            subject = prompt("Subject")
            body = _prompt_multiline_body()
    elif content_source == "file":
        data = _load_companion_email()
        if data:
            subject = data.get("subject", "")
            body = data.get("body", "")
            content_type = data.get("content_type", "auto")
            config["from_name"] = data.get("from_name", config.get("from_name", ""))
            config["from_email"] = data.get("from_email", config.get("from_email", ""))
        if not subject:
            subject = prompt("Subject")
        if not body:
            body = _prompt_multiline_body()
    else:
        subject = prompt("Subject")
        body = _prompt_multiline_body()

    return subject, body, content_type


def _select_template_body():
    """Let user pick a template and return its content."""
    print_template_menu()

    raw = prompt("Choose template number (0 to cancel)", required=True)
    try:
        idx = int(raw)
    except ValueError:
        return None

    if idx == 0 or idx > len(TEMPLATE_CATALOG):
        return None

    filename = TEMPLATE_CATALOG[idx - 1][0]
    content = load_template(filename)
    if content:
        log_success(f"Loaded template: {TEMPLATE_CATALOG[idx - 1][1]}")
        print()
        print(f"  {dim('Preview (first 15 lines):')}")
        preview_template(content, max_lines=15)
        print()
    return content


def _prompt_multiline_body():
    """Prompt user for multiline email body."""
    print()
    print(f"  {dim('Type your email body below.')}")
    print(f"  {dim('To finish: type a single period (.) on a line by itself,')}")
    print(f"  {dim('or press Enter twice on a blank line.')}")
    print()

    lines = []
    while True:
        try:
            line = input(f"  {dim('>')} ")
        except (EOFError, KeyboardInterrupt):
            break
        if line.strip() == ".":
            break
        if line == "" and lines and lines[-1] == "":
            break
        lines.append(line)

    return "\n".join(lines)


def _fill_template_placeholders(body, config, recipients):
    """
    Replace template placeholders with actual values.
    Handles {{PLACEHOLDER}} syntax used in all templates.
    Safe to call multiple times (idempotent once filled).
    """
    if not body or "{{" not in body:
        return body

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    replacements = {
        "{{DATETIME}}": now,
        "{{FROM_NAME}}": config.get("from_name", ""),
        "{{FROM_EMAIL}}": config.get("from_email", ""),
        "{{TO_EMAIL}}": ", ".join(recipients) if recipients else "",
        "{{SMTP_HOST}}": config.get("host", ""),
        "{{SMTP_PORT}}": str(config.get("port", "")),
        "{{TLS_MODE}}": config.get("tls_mode", "").upper(),
    }
    for placeholder, value in replacements.items():
        body = body.replace(placeholder, value)
    return body


def _print_send_summary(config, recipients, subject, body, content_type):
    """Print a summary of what will be sent."""
    print()
    print(f"  {c('SMTP Server:', BRIGHT_WHITE, BOLD)}  {config.get('host', '')}:{config.get('port', '')}")
    print(f"  {c('TLS Mode:', BRIGHT_WHITE, BOLD)}    {config.get('tls_mode', '').upper()}")
    print(f"  {c('Auth:', BRIGHT_WHITE, BOLD)}        {'Yes (' + config.get('username', '') + ')' if config.get('username') else 'No'}")
    print(f"  {c('From:', BRIGHT_WHITE, BOLD)}        {config.get('from_name', '')} <{config.get('from_email', '')}>")
    print(f"  {c('To:', BRIGHT_WHITE, BOLD)}          {', '.join(recipients)}")
    print(f"  {c('Subject:', BRIGHT_WHITE, BOLD)}     {subject}")
    is_html = detect_html(body) if content_type == "auto" else content_type == "html"
    print(f"  {c('Format:', BRIGHT_WHITE, BOLD)}      {'HTML (with plain-text fallback)' if is_html else 'Plain Text'}")
    body_preview = body.replace('\n', ' ')[:100]
    print(f"  {c('Body:', BRIGHT_WHITE, BOLD)}        {dim(body_preview + ('...' if len(body) > 100 else ''))}")
    print()


def _select_profile():
    """Let user select a profile and return its config dict."""
    profiles = list_profiles()
    if not profiles:
        log_info("No saved profiles.")
        return None

    print()
    for i, p in enumerate(profiles, 1):
        smtp = p.get("smtp", {})
        print(f"    {c(f'[{i}]', BRIGHT_CYAN, BOLD)} {c(p.get('name', 'unnamed'), BRIGHT_WHITE, BOLD)}")
        print(f"        {dim(smtp.get('host', ''))}:{dim(str(smtp.get('port', '')))} ({smtp.get('tls_mode', '')})")

    print(f"    {c('[0]', RED, BOLD)} Cancel")
    print()

    idx = prompt_int("Choose profile", default=1, min_val=0, max_val=len(profiles))
    if idx == 0:
        return None

    profile = profiles[idx - 1]
    config = profile_to_config(profile)
    log_success(f"Loaded profile: {profile.get('name', '')}")
    return config


# ═══════════════════════════════════════════════════════════════════════════
#  ENTRY POINT
# ═══════════════════════════════════════════════════════════════════════════

def main():
    """Application entry point."""
    try:
        clear_screen()
        print_banner()
        main_menu()
    except (KeyboardInterrupt, EOFError):
        # If we get here, something bypassed the normal WizardExit flow.
        # Offer a quick cleanup before exiting.
        print(f"\n\n  {dim('Interrupted.')}")
        try:
            findings = has_saved_credentials()
            if findings:
                print()
                print(f"  {c('You have credentials saved in plain text on disk.', YELLOW)}")
                yn = input(f"  {dim('Run security cleanup before exiting? (y/N): ')}")
                if yn.strip().lower() in ("y", "yes"):
                    _exit_cleanup()
                else:
                    print(f"  {dim('Exiting without cleanup.')}")
        except (KeyboardInterrupt, EOFError):
            pass
        print()
        sys.exit(0)


if __name__ == "__main__":
    main()
