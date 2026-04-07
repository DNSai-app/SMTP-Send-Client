"""
Interactive wizard helpers for guided user input.
Provides prompt functions with suggestions, validation, and educational hints.

Ctrl+C at any prompt cancels the current wizard/menu and returns to the
previous screen. A second Ctrl+C from the main menu triggers the exit
cleanup flow.
"""

import sys
from lib.colors import (
    c, success, error, warning, info, hint, dim, label, header, accent,
    log_hint, log_info, separator, BOLD, BRIGHT_WHITE, BRIGHT_CYAN,
    YELLOW, GREEN, DIM, CYAN, RED
)


class WizardExit(Exception):
    """Raised when the user presses Ctrl+C to cancel the current wizard."""
    pass


_CANCEL_HINT_SHOWN = False


def _show_cancel_hint():
    """Show the Ctrl+C hint once per session so the user knows how to bail."""
    global _CANCEL_HINT_SHOWN
    if not _CANCEL_HINT_SHOWN:
        print(f"  {dim('Tip: Press Ctrl+C at any prompt to cancel and return to the menu.')}")
        print()
        _CANCEL_HINT_SHOWN = True


def prompt(message, default=None, required=True, password=False):
    """
    Prompt the user for input with an optional default value.
    Raises WizardExit on Ctrl+C so the calling wizard can catch it
    and return to the menu cleanly.
    """
    if default:
        prompt_str = f"  {label(message)} [{dim(str(default))}]: "
    else:
        prompt_str = f"  {label(message)}: "

    while True:
        if password:
            import getpass
            try:
                value = getpass.getpass(prompt_str)
            except (EOFError, KeyboardInterrupt):
                print()
                print(f"\n  {c('Cancelled.', YELLOW)} Returning to menu.\n")
                raise WizardExit()
        else:
            try:
                value = input(prompt_str)
            except EOFError:
                print()
                print(f"\n  {c('Cancelled.', YELLOW)} Returning to menu.\n")
                raise WizardExit()
            except KeyboardInterrupt:
                print()
                print(f"\n  {c('Cancelled.', YELLOW)} Returning to menu.\n")
                raise WizardExit()

        value = value.strip()

        if not value and default is not None:
            return str(default)

        if not value and required:
            print(f"    {error('This field is required.')}")
            continue

        if not value and not required:
            return ""

        return value


def prompt_choice(message, choices, default=None, show_descriptions=True):
    """
    Present numbered choices to the user.
    Raises WizardExit on Ctrl+C.
    """
    print()
    print(f"  {header(message)}")
    separator("─", 50)

    for i, choice in enumerate(choices, 1):
        val = choice[0]
        lbl = choice[1]
        desc = choice[2] if len(choice) > 2 else None

        marker = c("→", GREEN, BOLD) if default == i else " "
        num = c(f"[{i}]", BRIGHT_CYAN, BOLD)

        if default == i:
            print(f"  {marker} {num} {c(lbl, BRIGHT_WHITE, BOLD)} {dim('(default)')}")
        else:
            print(f"  {marker} {num} {lbl}")

        if desc and show_descriptions:
            print(f"        {dim(desc)}")

    print()
    while True:
        if default:
            raw = prompt(f"Choose [1-{len(choices)}]", default=str(default), required=False)
        else:
            raw = prompt(f"Choose [1-{len(choices)}]", required=True)

        try:
            idx = int(raw)
            if 1 <= idx <= len(choices):
                return choices[idx - 1][0]
            print(f"    {error(f'Please enter a number between 1 and {len(choices)}.')}")
        except ValueError:
            print(f"    {error('Please enter a valid number.')}")


def prompt_yes_no(message, default=True):
    """Prompt for a yes/no answer. Raises WizardExit on Ctrl+C."""
    yn = "Y/n" if default else "y/N"
    raw = prompt(f"{message} ({yn})", default="y" if default else "n", required=False)
    return raw.lower() in ("y", "yes", "1", "true")


def prompt_int(message, default=None, min_val=None, max_val=None):
    """Prompt for an integer value. Raises WizardExit on Ctrl+C."""
    while True:
        raw = prompt(message, default=default)
        try:
            val = int(raw)
            if min_val is not None and val < min_val:
                print(f"    {error(f'Value must be at least {min_val}.')}")
                continue
            if max_val is not None and val > max_val:
                print(f"    {error(f'Value must be at most {max_val}.')}")
                continue
            return val
        except ValueError:
            print(f"    {error('Please enter a valid number.')}")


def show_tip(title, text):
    """Display an educational tip box."""
    print()
    print(f"  {c('TIP:', YELLOW, BOLD)} {c(title, BRIGHT_WHITE, BOLD)}")
    for line in text.strip().split("\n"):
        print(f"     {dim(line.strip())}")
    print()


def show_education(title, items):
    """Display an educational info box with bullet points."""
    print()
    print(f"  {c(title, BRIGHT_CYAN, BOLD)}")
    separator("─", 50)
    for item in items:
        if isinstance(item, tuple):
            key, val = item
            print(f"    {c('•', CYAN)} {c(key, BRIGHT_WHITE, BOLD)}: {val}")
        else:
            print(f"    {c('•', CYAN)} {item}")
    print()


def show_warning_box(text):
    """Display a warning box."""
    print()
    print(f"  {c('WARNING:', RED, BOLD)} {c(text, YELLOW)}")
    print()


def show_success_box(title, details=None):
    """Display a success box."""
    print()
    print(f"  {success(title)}")
    if details:
        for line in details:
            print(f"     {dim(line)}")
    print()


def show_error_box(title, details=None):
    """Display an error box."""
    print()
    print(f"  {error(title)}")
    if details:
        for line in details:
            print(f"     {dim(line)}")
    print()


def press_enter_to_continue():
    """Wait for user to press Enter. Ctrl+C returns to menu."""
    try:
        input(f"\n  {dim('Press Enter to continue (Ctrl+C to cancel)...')}")
    except (EOFError, KeyboardInterrupt):
        print()
        raise WizardExit()


def clear_screen():
    """Clear the terminal screen."""
    import os
    os.system("clear" if os.name != "nt" else "cls")


def print_table(headers, rows, col_widths=None):
    """Print a simple table with headers and rows."""
    if not col_widths:
        col_widths = []
        for i, h in enumerate(headers):
            max_w = len(h)
            for row in rows:
                if i < len(row):
                    max_w = max(max_w, len(str(row[i])))
            col_widths.append(min(max_w + 2, 40))

    # Header
    header_str = ""
    for i, h in enumerate(headers):
        header_str += c(h.ljust(col_widths[i]), BRIGHT_WHITE, BOLD)
    print(f"  {header_str}")

    # Separator
    sep = ""
    for w in col_widths:
        sep += "─" * w
    print(f"  {dim(sep)}")

    # Rows
    for row in rows:
        row_str = ""
        for i, cell in enumerate(row):
            if i < len(col_widths):
                row_str += str(cell).ljust(col_widths[i])
        print(f"  {row_str}")
