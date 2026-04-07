"""
ASCII art banner for SMTP Send Client.
"""

from lib.colors import (
    BOLD, BRIGHT_CYAN, BRIGHT_WHITE, CYAN, DIM, RESET, YELLOW, RED,
    COLORS_ENABLED, c, dim, separator
)

APP_VERSION = "1.0.0"
AUTHOR = "Michael Hansen"
COMPANY = "DNSai LLC"
WEBSITE = "https://dnsai.com"

BANNER_ART = """
   ___ __  __ _____ ___   ___               _  ___ _ _            _
  / __|  \\/  |_   _| _ \\ / __| ___ _ _   __| |/ __| (_) ___ _ _ | |_
  \\__ \\ |\\/| | | | |  _/ \\__ \\/ -_) ' \\ / _` | (__| | |/ -_) ' \\|  _|
  |___/_|  |_| |_| |_|   |___/\\___|_||_|\\__,_|\\___|_|_|\\___|_||_|\\__|
"""


def print_banner():
    """Print the full application banner with author info."""
    print()  # blank line absorbs any terminal clear-screen cursor artifacts
    if COLORS_ENABLED:
        for line in BANNER_ART.strip().split("\n"):
            print(f"{BRIGHT_CYAN}{BOLD}{line}{RESET}")
    else:
        print(BANNER_ART.strip())

    W = 54  # inner width between the box edges

    def box_line(text, color=None):
        """Pad text to exact inner width, optionally colored."""
        padded = text.ljust(W)
        if color:
            return c("  ║ ", CYAN) + c(padded, color) + c(" ║", CYAN)
        return c("  ║ ", CYAN) + padded + c(" ║", CYAN)

    bar = "═" * (W + 2)
    mid = "─" * (W + 2)

    print()
    print(c(f"  ╔{bar}╗", CYAN))
    title = "SMTP SEND CLIENT"
    pad_l = (W - len(title)) // 2
    pad_r = W - len(title) - pad_l
    print(c("  ║ ", CYAN) + " " * pad_l + c(title, BRIGHT_WHITE, BOLD) + " " * pad_r + c(" ║", CYAN))
    print(c(f"  ╠{bar}╣", CYAN))
    print(box_line(f"Version {APP_VERSION}"))
    print(box_line(f"Author:  {AUTHOR}"))
    print(box_line(f"Company: {COMPANY}"))
    print(box_line(f"Web:     {WEBSITE}"))
    print(c(f"  ╠{bar}╣", CYAN))
    print(box_line("An interactive SMTP testing & sending wizard", YELLOW))
    print(box_line("for email administrators and developers.", YELLOW))
    print(c(f"  ╚{bar}╝", CYAN))

    sbar = "─" * (W + 2)
    stitle = " SECURITY NOTICE "
    sp_l = (len(sbar) - len(stitle)) // 2
    sp_r = len(sbar) - len(stitle) - sp_l
    stop = "─" * sp_l + stitle + "─" * sp_r

    def sec_line(text):
        padded = text.ljust(W)
        return c("  │ ", RED) + c(padded, YELLOW) + c(" │", RED)

    print()
    print(c(f"  ┌{stop}┐", RED))
    print(sec_line("Profiles and companion files store credentials in"))
    print(sec_line("PLAIN TEXT on disk. Do not leave sensitive data"))
    print(sec_line("saved on shared or production servers. Use the"))
    print(sec_line("cleanup option on exit to wipe saved credentials."))
    print(c(f"  └{sbar}┘", RED))
    print()
