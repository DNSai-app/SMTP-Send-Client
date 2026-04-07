"""
ANSI color helpers for terminal output.
Works on Linux and macOS terminals.
"""

import os
import sys


def _supports_color():
    """Check if the terminal supports ANSI colors."""
    if os.environ.get("NO_COLOR"):
        return False
    if os.environ.get("FORCE_COLOR"):
        return True
    return hasattr(sys.stdout, "isatty") and sys.stdout.isatty()


COLORS_ENABLED = _supports_color()

# ANSI escape codes
RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"
UNDERLINE = "\033[4m"

# Foreground colors
BLACK = "\033[30m"
RED = "\033[31m"
GREEN = "\033[32m"
YELLOW = "\033[33m"
BLUE = "\033[34m"
MAGENTA = "\033[35m"
CYAN = "\033[36m"
WHITE = "\033[37m"

# Bright foreground
BRIGHT_RED = "\033[91m"
BRIGHT_GREEN = "\033[92m"
BRIGHT_YELLOW = "\033[93m"
BRIGHT_BLUE = "\033[94m"
BRIGHT_MAGENTA = "\033[95m"
BRIGHT_CYAN = "\033[96m"
BRIGHT_WHITE = "\033[97m"

# Background colors
BG_BLUE = "\033[44m"
BG_GREEN = "\033[42m"
BG_RED = "\033[41m"
BG_YELLOW = "\033[43m"
BG_CYAN = "\033[46m"
BG_MAGENTA = "\033[45m"


def c(text, *codes):
    """Apply color codes to text. No-op if colors disabled."""
    if not COLORS_ENABLED:
        return text
    prefix = "".join(codes)
    return f"{prefix}{text}{RESET}"


def success(text):
    return c(text, GREEN, BOLD)


def error(text):
    return c(text, RED, BOLD)


def warning(text):
    return c(text, YELLOW, BOLD)


def info(text):
    return c(text, CYAN)


def hint(text):
    return c(text, YELLOW)


def dim(text):
    return c(text, DIM)


def header(text):
    return c(text, BRIGHT_CYAN, BOLD)


def label(text):
    return c(text, BRIGHT_WHITE, BOLD)


def accent(text):
    return c(text, MAGENTA)


def banner_color(text):
    return c(text, BRIGHT_CYAN, BOLD)


def log_success(msg):
    print(f"  {success('[SUCCESS]')} {msg}")


def log_error(msg):
    print(f"  {error('[ERROR]')}   {msg}")


def log_hint(msg):
    print(f"  {hint('[HINT]')}    {msg}")


def log_info(msg):
    print(f"  {info('[INFO]')}    {msg}")


def log_step(msg):
    print(f"  {c('[STEP]', BLUE, BOLD)}    {msg}")


def log_send(msg):
    print(f"  {c('[SEND]', MAGENTA, BOLD)}    {msg}")


def log_recv(msg):
    print(f"  {c('[RECV]', DIM)}    {msg}")


def separator(char="─", width=60):
    print(c(char * width, DIM))


def section_header(title):
    print()
    separator("━", 60)
    print(f"  {header(title)}")
    separator("━", 60)
