"""
Profile manager for saving and loading SMTP configurations.
Stores profiles as JSON files in the profiles/ directory.
"""

import glob
import json
import os
import uuid
from datetime import datetime

from lib.colors import (
    log_success, log_error, log_info, log_hint, dim, c,
    BOLD, BRIGHT_WHITE, BRIGHT_CYAN, GREEN, RED, YELLOW
)


def _get_profiles_dir():
    """Get the profiles directory path (relative to project root)."""
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, "profiles")


def _ensure_profiles_dir():
    """Ensure the profiles directory exists."""
    d = _get_profiles_dir()
    os.makedirs(d, exist_ok=True)
    return d


def _profile_path(profile_id):
    """Get the file path for a profile."""
    return os.path.join(_get_profiles_dir(), f"{profile_id}.json")


def create_profile(name, config):
    """
    Create a new profile and save it.

    Args:
        name: Human-readable profile name
        config: Dictionary with SMTP settings

    Returns:
        The created profile dictionary
    """
    _ensure_profiles_dir()

    profile_id = str(uuid.uuid4())[:8]
    profile = {
        "id": profile_id,
        "name": name,
        "created_at": datetime.now().isoformat(),
        "updated_at": datetime.now().isoformat(),
        "smtp": {
            "host": config.get("host", ""),
            "port": config.get("port", 587),
            "tls_mode": config.get("tls_mode", "starttls"),
            "require_tls": config.get("require_tls", False),
            "username": config.get("username", ""),
            "password": config.get("password", ""),
        },
        "sender": {
            "from_name": config.get("from_name", ""),
            "from_email": config.get("from_email", ""),
        },
    }

    path = _profile_path(profile_id)
    with open(path, "w") as f:
        json.dump(profile, f, indent=2)

    log_success(f"Profile '{name}' saved as {profile_id}")
    return profile


def load_profile(profile_id):
    """Load a profile by ID. Returns the profile dict or None."""
    path = _profile_path(profile_id)
    if not os.path.exists(path):
        log_error(f"Profile '{profile_id}' not found")
        return None
    try:
        with open(path, "r") as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError) as e:
        log_error(f"Failed to load profile: {e}")
        return None


def list_profiles():
    """List all saved profiles. Returns list of profile dicts."""
    d = _ensure_profiles_dir()
    profiles = []
    for fname in sorted(os.listdir(d)):
        if fname.endswith(".json"):
            path = os.path.join(d, fname)
            try:
                with open(path, "r") as f:
                    profiles.append(json.load(f))
            except (json.JSONDecodeError, IOError):
                continue
    return profiles


def update_profile(profile_id, updates):
    """
    Update an existing profile.

    Args:
        profile_id: Profile ID
        updates: Dictionary of fields to update (nested keys supported via dot notation)
    """
    profile = load_profile(profile_id)
    if not profile:
        return None

    # Apply updates
    for key, value in updates.items():
        if "." in key:
            parts = key.split(".", 1)
            if parts[0] in profile and isinstance(profile[parts[0]], dict):
                profile[parts[0]][parts[1]] = value
        else:
            profile[key] = value

    profile["updated_at"] = datetime.now().isoformat()

    path = _profile_path(profile_id)
    with open(path, "w") as f:
        json.dump(profile, f, indent=2)

    log_success(f"Profile '{profile.get('name', profile_id)}' updated")
    return profile


def delete_profile(profile_id):
    """Delete a profile by ID."""
    path = _profile_path(profile_id)
    if os.path.exists(path):
        os.remove(path)
        log_success(f"Profile '{profile_id}' deleted")
        return True
    log_error(f"Profile '{profile_id}' not found")
    return False


def delete_all_profiles():
    """Delete all saved profiles. Returns the count deleted."""
    d = _get_profiles_dir()
    if not os.path.exists(d):
        return 0
    count = 0
    for fname in os.listdir(d):
        if fname.endswith(".json"):
            path = os.path.join(d, fname)
            try:
                os.remove(path)
                count += 1
            except OSError:
                pass
    if count:
        log_success(f"Deleted {count} saved profile(s)")
    return count


def has_saved_credentials():
    """
    Check if any profiles or companion files contain saved credentials.
    Returns a list of (filename, description) tuples for files with sensitive data.
    """
    findings = []
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    # Check profiles
    profiles = list_profiles()
    for p in profiles:
        smtp = p.get("smtp", {})
        if smtp.get("password") or smtp.get("username"):
            findings.append((
                f"profiles/{p.get('id', 'unknown')}.json",
                f"Profile '{p.get('name', 'unnamed')}' — contains SMTP credentials"
            ))

    # Check companion config
    config_path = os.path.join(base, "companions", "my_smtp_config.json")
    if os.path.exists(config_path):
        try:
            with open(config_path, "r") as f:
                data = json.load(f)
            if data.get("password") and data["password"] != "your-smtp-password":
                findings.append((
                    "companions/my_smtp_config.json",
                    "Contains SMTP password in plain text"
                ))
            if data.get("username") and data["username"] != "your-smtp-username":
                findings.append((
                    "companions/my_smtp_config.json",
                    "Contains SMTP username"
                ))
        except (json.JSONDecodeError, IOError):
            pass

    return findings


def wipe_all_saved_data():
    """
    Delete all profiles and reset companion files to defaults.
    Returns (profiles_deleted, companions_reset).
    """
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    # Delete all profiles
    profiles_deleted = delete_all_profiles()

    # Reset companion config to defaults
    companions_reset = 0
    config_path = os.path.join(base, "companions", "my_smtp_config.json")
    if os.path.exists(config_path):
        default_config = {
            "_description": "Your SMTP server configuration. Fill in these fields to quickly load your settings in the Send Wizard.",
            "_instructions": "Edit the fields below. Then load this file in the wizard or use it to create a profile.",
            "host": "smtp.example.com",
            "port": 587,
            "tls_mode": "starttls",
            "require_tls": False,
            "username": "your-smtp-username",
            "password": "your-smtp-password",
            "_port_options": "25 (standard/relay), 465 (implicit SSL), 587 (submission/STARTTLS), 2525 (alternative)",
            "_tls_options": "starttls (port 587), implicit (port 465), none (port 25 local only)",
            "_help": "See companions/smtp_providers.json for preconfigured provider settings"
        }
        try:
            with open(config_path, "w") as f:
                json.dump(default_config, f, indent=2)
            companions_reset += 1
            log_success("Reset companions/my_smtp_config.json to defaults")
        except IOError:
            pass

    # Reset companion email draft
    email_path = os.path.join(base, "companions", "my_email.json")
    if os.path.exists(email_path):
        default_email = {
            "_description": "Your email draft. Fill in these fields and load this file in the Send Wizard.",
            "_instructions": "Edit the fields below, then choose Load from Companion File in the Send Wizard.",
            "from_name": "Your Name",
            "from_email": "you@yourdomain.com",
            "to": "recipient@example.com",
            "subject": "SMTP Test from My Server",
            "body": "Hello,\n\nThis is a test email sent from my SMTP server.\n\nBest regards",
            "content_type": "auto"
        }
        try:
            with open(email_path, "w") as f:
                json.dump(default_email, f, indent=2)
            companions_reset += 1
            log_success("Reset companions/my_email.json to defaults")
        except IOError:
            pass

    # Reset recipients CSV
    csv_path = os.path.join(base, "companions", "recipients.csv")
    if os.path.exists(csv_path):
        try:
            with open(csv_path, "w") as f:
                f.write("email,name,notes\n")
                f.write("recipient@example.com,Test User,Replace with your test recipient address\n")
            companions_reset += 1
            log_success("Reset companions/recipients.csv to defaults")
        except IOError:
            pass

    return profiles_deleted, companions_reset


def profile_to_config(profile):
    """
    Convert a profile dict back to a flat config dict
    suitable for passing to the send wizard.
    """
    if not profile:
        return {}
    smtp = profile.get("smtp", {})
    sender = profile.get("sender", {})
    return {
        "host": smtp.get("host", ""),
        "port": smtp.get("port", 587),
        "tls_mode": smtp.get("tls_mode", "starttls"),
        "require_tls": smtp.get("require_tls", False),
        "username": smtp.get("username", ""),
        "password": smtp.get("password", ""),
        "from_name": sender.get("from_name", ""),
        "from_email": sender.get("from_email", ""),
    }
