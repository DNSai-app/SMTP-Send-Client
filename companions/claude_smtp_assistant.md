# Claude SMTP Assistant

> **For Claude Code, Claude.ai, or any Claude session.**
> Give Claude this file and it will know how to help you configure and use SMTP Send Client.

---

## What This Is

SMTP Send Client is a Python CLI application that walks you through sending test emails via SMTP. It was created by **Michael Hansen** at **DNSai LLC** ([https://dnsai.com](https://dnsai.com)).

You are helping a user who is an email administrator learning to test their SMTP server. They may be new to SMTP, DNS authentication, or email deliverability. Be patient, educational, and specific.

---

## How to Run the App

```bash
cd /path/to/SMTP\ CLI
python3 smtp_client.py
```

The app is fully interactive — it uses numbered menus and prompts. There is no need to pass command-line arguments. Press **Ctrl+C** at any prompt to cancel and return to the main menu.

---

## Project Structure

```
SMTP CLI/
├── smtp_client.py              # Main entry point — run this
├── requirements.txt            # Only 'requests' needed (optional, for API sends)
├── lib/                        # Application modules (do not edit unless developing)
│   ├── smtp_service.py         # SMTP send engine
│   ├── email_builder.py        # RFC 2822 MIME message builder
│   ├── diagnostics.py          # Error codes, failure analysis, troubleshooting
│   ├── profile_manager.py      # Save/load/delete SMTP profiles
│   ├── template_manager.py     # Email template loader
│   ├── api_providers.py        # 12 API provider integrations
│   ├── wizard.py               # Interactive prompt helpers
│   ├── banner.py               # Startup banner
│   └── colors.py               # Terminal color helpers
├── companions/                 # User-editable configuration files
│   ├── my_smtp_config.json     # SMTP server settings (user fills this in)
│   ├── my_email.json           # Email draft (from, to, subject, body)
│   ├── recipients.csv          # Recipient list for bulk testing
│   ├── smtp_providers.json     # Reference: 17 preconfigured provider settings
│   ├── Credential_and_API_load.txt  # Plain-text credential scratchpad (NOT read by app)
│   └── claude_smtp_assistant.md     # This file
├── templates/                  # Email templates (user can edit these)
│   ├── simple_test.html        # Default — clean HTML test email
│   ├── basic_test.txt          # Plain text connectivity test
│   ├── delivery_test.txt       # SPF/DKIM/DMARC troubleshooting test
│   ├── table_layout.html       # HTML config report with data table
│   ├── marketing_style.html    # HTML marketing layout with gradient hero
│   └── newsletter_style.html   # HTML newsletter with article sections
└── profiles/                   # Auto-saved SMTP profiles (JSON files)
```

---

## Files You Should Help the User Edit

### 1. `companions/my_smtp_config.json`

This is the SMTP server configuration. The user fills this in with their provider's settings. The wizard can load this file automatically.

```json
{
  "host": "smtp.example.com",
  "port": 587,
  "tls_mode": "starttls",
  "require_tls": false,
  "username": "your-smtp-username",
  "password": "your-smtp-password"
}
```

**Field reference:**
- `host` — SMTP server hostname (e.g., `smtp.gmail.com`, `smtp.office365.com`, `us-east-1.cp-mta.com`)
- `port` — TCP port: `587` (STARTTLS, most common), `465` (Implicit SSL), `25` (relay), `2525` (alternative)
- `tls_mode` — `"starttls"` (port 587), `"implicit"` (port 465), or `"none"` (port 25 local only)
- `require_tls` — `true` to abort if TLS fails, `false` to allow fallback
- `username` — SMTP login username (usually the full email address)
- `password` — SMTP password or app-specific password

**Common provider configs** (copy directly into the file):

| Provider | host | port | tls_mode | username | password |
|---|---|---|---|---|---|
| Gmail | smtp.gmail.com | 587 | starttls | you@gmail.com | App Password |
| Microsoft 365 | smtp.office365.com | 587 | starttls | you@company.com | App Password |
| SendGrid | smtp.sendgrid.net | 587 | starttls | apikey | SG.your-api-key |
| Amazon SES | email-smtp.REGION.amazonaws.com | 587 | starttls | SMTP credential | SMTP credential |
| Mailgun | smtp.mailgun.org | 587 | starttls | SMTP user | SMTP password |
| Postmark | smtp.postmarkapp.com | 587 | starttls | Server Token | Server Token |
| Check Point | `<region>.cp-mta.com` (from admin portal) | 25 | starttls | _(leave blank)_ | _(leave blank)_ |

**Important notes for the user:**
- Gmail, Microsoft, Yahoo, and iCloud all require **App Passwords** if 2FA/MFA is enabled. The regular account password will NOT work.
- SendGrid's username is literally the text `apikey` — not their email address.
- Check Point Harmony Email uses IP-based authentication. No username or password is needed. The sending IP must be registered in the Harmony Email admin portal.
- See `companions/smtp_providers.json` for all 17 preconfigured providers with detailed notes.

### 2. `companions/my_email.json`

This is the email draft that gets loaded by Quick Send or the wizard.

```json
{
  "from_name": "Your Name",
  "from_email": "you@yourdomain.com",
  "to": "recipient@example.com",
  "subject": "SMTP Test from My Server",
  "body": "Hello,\n\nThis is a test email.\n\nBest regards",
  "content_type": "auto"
}
```

**Field reference:**
- `from_name` — Display name in the From header (optional)
- `from_email` — Sender email address (must be authorized by the SMTP server)
- `to` — Recipient(s), comma-separated for multiple
- `subject` — Email subject line
- `body` — Email body (use `\n` for newlines in JSON)
- `content_type` — `"auto"` (detects HTML), `"plain"`, or `"html"`

### 3. `companions/recipients.csv`

One email per row. The wizard can load this for bulk testing.

```csv
email,name,notes
admin@company.com,Admin,Primary test
user@gmail.com,Gmail Test,Test delivery to Gmail
```

### 4. `companions/Credential_and_API_load.txt`

A plain-text scratchpad for the user to write down their credentials and API keys in one place. **This file is NOT read by the application.** It is purely a reference for the user.

Warn the user: this file stores credentials in plain text. They should delete or clear it when done.

---

## How the Wizard Works

The Send Email Wizard (Main Menu option 1) has 7 steps:

1. **SMTP Host** — The server hostname. Can auto-load from `my_smtp_config.json` or a saved profile.
2. **Port** — TCP port number. Defaults to 587. Auto-suggests based on provider.
3. **TLS Mode** — STARTTLS, Implicit SSL, or None. Auto-suggests based on port.
4. **Authentication** — Username and password. Skipped for Check Point (IP-based auth).
5. **Sender Identity** — From Name and From Email.
6. **Recipients** — Manual entry or load from `recipients.csv`.
7. **Email Content** — Default is Simple HTML Test template. All templates auto-fill `{{DATETIME}}`, `{{FROM_NAME}}`, `{{FROM_EMAIL}}`, `{{TO_EMAIL}}`, `{{SMTP_HOST}}`, `{{SMTP_PORT}}`, `{{TLS_MODE}}` with actual values.

After the wizard:
- **Pre-flight checks** run automatically (DNS resolution + port connectivity)
- **SMTP session log** shows every protocol step with explanations
- **On failure**: a full diagnostic report with error code lookup, server message analysis, and suggested next steps
- **Retry options**: user can retry with different port/TLS, different credentials, or different sender

---

## Template Placeholders

All templates (in `templates/`) support these placeholders that get replaced with real values at send time:

| Placeholder | Replaced With |
|---|---|
| `{{DATETIME}}` | Current date and time |
| `{{FROM_NAME}}` | Sender display name |
| `{{FROM_EMAIL}}` | Sender email address |
| `{{TO_EMAIL}}` | Recipient address(es) |
| `{{SMTP_HOST}}` | SMTP server hostname |
| `{{SMTP_PORT}}` | Port number |
| `{{TLS_MODE}}` | TLS mode (STARTTLS/IMPLICIT/NONE) |

If the user wants to customize a template, they can edit the HTML/TXT files in `templates/` directly.

---

## Common Tasks You Can Help With

### "Help me set up my SMTP config"
Ask the user which email provider they use, then fill in `companions/my_smtp_config.json` with the correct settings from the provider table above. Remind them about App Passwords if they use Gmail, Microsoft, Yahoo, or iCloud.

### "Help me send a test email"
1. Make sure `my_smtp_config.json` is filled in
2. Tell them to run `python3 smtp_client.py`
3. Choose option 1 (Send Email Wizard) or option 2 (Quick Send)
4. The default template (Simple HTML Test) auto-fills with their server details

### "My email failed with error XXX"
The app has a built-in error code database (Main Menu > SMTP Reference Guide > Error Code Lookup). Common ones:
- **535** — Authentication failed. Wrong password or need App Password.
- **550** — Recipient rejected. Address doesn't exist or relay access denied.
- **554** — Transaction failed. Spam filter, blacklist, or missing SPF/DKIM/DMARC.
- **421/451** — Temporary failure. Rate limiting or greylisting. Wait and retry.
- **Connection timeout** — Port is blocked. Try 587, 465, or 2525.

### "Help me set up SPF/DKIM/DMARC"
The app has a full DNS Authentication Guide (Main Menu > SMTP Reference Guide > DNS Authentication). Key records:
- **SPF**: `v=spf1 include:YOUR_PROVIDER ~all` as a TXT record on your domain
- **DKIM**: Provider-specific TXT record at `selector._domainkey.yourdomain.com`
- **DMARC**: `v=DMARC1; p=none; rua=mailto:dmarc@yourdomain.com` at `_dmarc.yourdomain.com`

### "Help me set up Check Point Harmony Email"
Check Point uses IP-based auth, not passwords. Steps:
1. Set host to the relay hostname from the Harmony admin portal (format: `<region>.cp-mta.com`, e.g., `us-east-1.cp-mta.com`)
2. Port 25 with STARTTLS (also supports 465 and 587)
3. No username/password needed
4. In the Harmony admin portal: add domain, configure MX/SPF/DKIM DNS records, register sending IP
5. SPF must include `include:spfr.cpmails.com`
6. 5 DKIM CNAME records must be added
7. DNS verification can take up to 72 hours

### "Help me clean up / delete saved credentials"
- In the app: Main Menu > Manage Profiles > option 4 (Wipe ALL Saved Data)
- Or on exit: the app prompts to delete profiles and reset companion files
- Remind them to also clear `Credential_and_API_load.txt` if they used it

---

## Security Reminders

Always remind the user:
- Profiles and companion files store credentials in **plain text** on disk
- Delete profiles and clear companion files when done testing
- Use `chmod 600` on files containing credentials
- Do NOT commit credential files to git
- Do NOT leave credentials on shared or production servers
- The app offers a cleanup prompt on exit — encourage them to use it

---

## API Provider Send (Alternative to SMTP)

Main Menu option 7 lets the user send via HTTP API instead of SMTP. This bypasses port blocking entirely. The user needs an API key from their provider. Supported providers: SendGrid, Mailgun, Postmark, Brevo, Mailjet, Elastic Email, SparkPost, SMTP2GO, Amazon SES, SendPulse, SocketLabs, Campaign Monitor.

The `requests` Python library is required for API sends: `pip install requests`

---

*SMTP Send Client by Michael Hansen — DNSai LLC — [https://dnsai.com](https://dnsai.com)*
