"""
Email template manager.
Loads templates from the templates/ directory and allows users to
preview and select them.
"""

import os

from lib.colors import (
    c, dim, header, label, info, success,
    BOLD, BRIGHT_WHITE, BRIGHT_CYAN, YELLOW, GREEN, DIM, CYAN
)


def _get_templates_dir():
    """Get the templates directory path."""
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, "templates")


# Template metadata: (filename, display_name, category, description)
TEMPLATE_CATALOG = [
    ("basic_test.txt", "Basic Test (Plain Text)",
     "Plain Text",
     "Simple plain-text SMTP connectivity verification message."),
    ("delivery_test.txt", "Delivery Test (Plain Text)",
     "Plain Text",
     "Detailed delivery test with SPF/DKIM/DMARC troubleshooting hints."),
    ("simple_test.html", "Simple Test (HTML)",
     "HTML - Clean",
     "Professional single-column HTML layout with a test details box."),
    ("table_layout.html", "Table Layout Test (HTML)",
     "HTML - Clean",
     "Configuration report with styled data table."),
    ("marketing_style.html", "Marketing Style (HTML)",
     "HTML - Colorful",
     "Gradient hero banner, feature cards, and CTA button."),
    ("newsletter_style.html", "Newsletter Style (HTML)",
     "HTML - Colorful",
     "Dark header, multi-article layout with accent bars."),
]


def list_templates():
    """Return the template catalog."""
    return TEMPLATE_CATALOG


def load_template(filename):
    """
    Load a template file's contents.
    Returns the template text or None if not found.
    """
    path = os.path.join(_get_templates_dir(), filename)
    if not os.path.exists(path):
        return None
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def preview_template(content, max_lines=20):
    """Print a preview of a template (first N lines)."""
    lines = content.split("\n")
    for line in lines[:max_lines]:
        print(f"    {dim(line[:100])}")
    if len(lines) > max_lines:
        print(f"    {dim(f'... ({len(lines) - max_lines} more lines)')}")


def print_template_menu():
    """Print the template selection menu."""
    print()
    print(f"  {c('📧 EMAIL TEMPLATES', BRIGHT_CYAN, BOLD)}")
    print(f"  {'━' * 50}")
    print()

    current_category = None
    idx = 1
    for filename, display_name, category, description in TEMPLATE_CATALOG:
        if category != current_category:
            current_category = category
            print(f"  {c(category, YELLOW, BOLD)}")
            print()

        num = c(f"[{idx}]", BRIGHT_CYAN, BOLD)
        print(f"    {num} {c(display_name, BRIGHT_WHITE, BOLD)}")
        print(f"        {dim(description)}")
        print()
        idx += 1

    print(f"    {c('[0]', BRIGHT_CYAN, BOLD)} Cancel — don't load a template")
    print()
