"""
epoch — Personal Execution Environment
Silent. Secure. Ruthlessly efficient.

Not a to-do list. A local, encrypted, high-throughput execution pipeline
designed to eliminate decision fatigue and force measurable progress.
"""

import argparse
import sys
from datetime import datetime, timedelta
import os

# Reconfigure stdout/stderr to UTF-8 to handle block characters on Windows
try:
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    if hasattr(sys.stderr, 'reconfigure'):
        sys.stderr.reconfigure(encoding='utf-8')
except Exception:
    pass

from config import (
    DB_PATH, LEDGER_PATH,
    ASCII_BLOCK_SUCCESS, ASCII_BLOCK_FAILURE, ASCII_BLOCK_EMPTY,
    SHIELDED_WEEKDAYS
)
import database
import security

# ──────────────────────────────────────────────────────────────────────
# Constants
# ──────────────────────────────────────────────────────────────────────
HEADER_WIDTH = 62
INNER_WIDTH = HEADER_WIDTH - 2  # inside the box


def _line(char="="):
    return char * HEADER_WIDTH


def _center(text, char=" "):
    return text.center(HEADER_WIDTH, char)


def _now():
    return datetime.now()


def _today_str():
    return _now().strftime("%Y-%m-%d")


def _day_label():
    return _now().strftime("%A").upper()[:3]


# ──────────────────────────────────────────────────────────────────────
# Auth Gate
# ──────────────────────────────────────────────────────────────────────

def authenticate():
    """
    Aegis Protocol.
    If .aegis marker exists: silently retrieve key from OS keychain.
    Failure = red Access Denied + exit(1). Success = inject key into database.
    No marker = plain mode (backward compat).
    """
    if security.is_security_initialized():
        key = security.retrieve_key()
        if key is None:
            security.access_denied()
        database.set_encryption_key(key)


# ──────────────────────────────────────────────────────────────────────
# Commands
# ──────────────────────────────────────────────────────────────────────

def cmd_init(args):
    """Initialize and seed the execution state database."""
    database.init_db()
    seeded = database.seed_data()
    if seeded:
        print("  [OK] Database initialized. WIGs and Lead Measures seeded.")
    else:
        print("  [OK] Database verified. No seeding required.")


def cmd_init_sec(args):
    """Initialize the Aegis security layer."""
    if security.is_security_initialized():
        print("  [--] Aegis Protocol already active.")
        return

    if not database.SQLCIPHER_AVAILABLE:
        print("  [!!] sqlcipher3 not installed. Run: pip install sqlcipher3-wheels")
        sys.exit(1)

    print(_line())
    print(_center(" AEGIS PROTOCOL "))
    print(_line())

    key = security.generate_key()
    print("  [1/4] 256-bit cryptographic key generated.")

    security.store_key(key)
    print("  [2/4] Key stored in OS keychain.")

    if os.path.exists(DB_PATH):
        migrated = database.migrate_plaintext_to_encrypted(key)
        if migrated:
            print("  [3/4] Data migrated to AES-256 encrypted store.")
            print("        Backup: execution_state.db.bak")
        else:
            print("  [3/4] No data to migrate.")
    else:
        database.set_encryption_key(key)
        database.init_db()
        database.seed_data()
        print("  [3/4] Fresh encrypted database created.")

    database.set_encryption_key(key)
    security.write_aegis_marker()
    print("  [4/4] Auth gate ACTIVE.")

    print(_line("-"))
    print("  Aegis initialized. Data encrypted at rest.")
    print("  Daily workflow unchanged. Zero friction.")
    print(_line())


def cmd_export_key(args):
    """Export the encryption key for backup."""
    key = security.retrieve_key()
    if key is None:
        security.access_denied()

    print(_line())
    print(_center(" KEY EXPORT "))
    print(_line())
    print(f"  {key}")
    print(_line("-"))
    print("  Store in a password manager or cold storage.")
    print("  This is the ONLY recovery path if the keychain is wiped.")
    print(_line())


def cmd_log(args):
    """Log daily lead measure completion. Target: <5 seconds."""
    log_date = args.date if args.date else _today_str()

    try:
        datetime.strptime(log_date, "%Y-%m-%d")
    except ValueError:
        print("  [!!] Invalid date. Use YYYY-MM-DD.")
        sys.exit(1)

    wigs = database.get_active_wigs_with_measures()
    active_measures = []
    for w in wigs:
        for lm in w['lead_measures']:
            active_measures.append((w, lm))

    if not active_measures:
        print("  [--] No active Lead Measures. Add a WIG first.")
        return

    total = len(active_measures)

    print(_line())
    print(f"  EPOCH LOG{log_date.rjust(HEADER_WIDTH - 13)}")
    print(_line("-"))

    for idx, (w, lm) in enumerate(active_measures, 1):
        print(f"\n  [{idx}/{total}] {w['title']}")
        print(f"  TRIGGER: {lm['if_then_trigger']}")

        existing = database.get_log_for_date(log_date, lm['id'])
        hint = ""
        if existing is not None:
            hint = f" (logged: {'Y' if existing == 1 else 'N'})"

        while True:
            choice = input(f"  Completed?{hint} [Y/n]: ").strip().lower()
            if choice in ('', 'y', 'yes'):
                success = 1
                break
            elif choice in ('n', 'no'):
                success = 0
                break

        database.log_lead_measure(log_date, lm['id'], success)

    print(_line("-"))
    print(f"  [LOGGED] {total}/{total} measures recorded.")
    print(_line())


def cmd_board(args):
    """Monochromatic scoreboard. Goal Shielding active on weekdays."""
    wigs = database.get_active_wigs_with_measures()
    if not wigs:
        print("  [--] No active WIGs. Add a WIG first (e.g., epoch wig add).")
        return

    today = _now()
    weekday = today.weekday()
    shield_active = (weekday in SHIELDED_WEEKDAYS) and not args.show_lagging

    # Build date range for last 7 days
    dates_list = [(today - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(6, -1, -1)]
    today_str = _today_str()

    # Compute today's aggregate status
    completed_today = 0
    pending_today = 0
    failed_today = 0

    for w in wigs:
        for lm in w['lead_measures']:
            s = database.get_log_for_date(today_str, lm['id'])
            if s is None:
                pending_today += 1
            elif s == 1:
                completed_today += 1
            else:
                failed_today += 1

    if failed_today > 0:
        status = "BEHIND"
    elif pending_today > 0:
        status = "WINNING" if completed_today > 0 else "PENDING"
    else:
        status = "WINNING"

    # ── Render ────────────────────────────────────────────────────────
    print()
    print(_line())
    print(f"  E P O C H{(today_str + '  ' + _day_label()).rjust(HEADER_WIDTH - 13)}")
    print(_line())
    print(f"  STATUS: {status}")
    print(_line("-"))

    # Overall weekly stats
    total_success_week = 0
    total_logged_week = 0

    for w in wigs:
        print(f"\n  {w['title']}")

        if not shield_active:
            print(f"  {w['baseline_metric']}  -->  {w['target_metric']}  |  {w['deadline']}")
        else:
            print(f"  [lagging metrics shielded]")

        for lm in w['lead_measures']:
            print(f"\n  TRIGGER: {lm['if_then_trigger']}")

            history = database.get_lead_measure_history(lm['id'], dates_list)

            bar_chars = []
            s_count = 0
            l_count = 0
            for val in history:
                if val == 1:
                    bar_chars.append(ASCII_BLOCK_SUCCESS)
                    s_count += 1
                    l_count += 1
                elif val == 0:
                    bar_chars.append(ASCII_BLOCK_FAILURE)
                    l_count += 1
                else:
                    bar_chars.append(ASCII_BLOCK_EMPTY)

            total_success_week += s_count
            total_logged_week += l_count

            bar = "".join(bar_chars)
            rate = (s_count / l_count * 100) if l_count > 0 else 0.0

            today_val = history[-1]
            today_tag = "DONE" if today_val == 1 else ("MISS" if today_val == 0 else "----")

            print(f"  [{bar}]  {rate:5.1f}%  ({s_count}/{l_count})  today: {today_tag}")

    # Weekly aggregate
    overall_rate = (total_success_week / total_logged_week * 100) if total_logged_week > 0 else 0.0
    print()
    print(_line("-"))
    print(f"  WEEKLY WIN-RATE: {overall_rate:.1f}%")
    print(_line())
    print()


def cmd_review(args):
    """Cadence of Accountability. Weekly forced retrospective."""
    today = _now()
    dates_list = [(today - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(6, -1, -1)]

    wigs = database.get_active_wigs_with_measures()
    if not wigs:
        print("  [--] No active WIGs to review.")
        return

    print(_line())
    print(_center(" CADENCE OF ACCOUNTABILITY "))
    print(_line())

    total_completions = 0
    total_logged = 0

    for w in wigs:
        print(f"\n  {w['title']}")
        for lm in w['lead_measures']:
            history = database.get_lead_measure_history(lm['id'], dates_list)
            s = sum(1 for v in history if v == 1)
            l = sum(1 for v in history if v is not None)
            total_completions += s
            total_logged += l
            rate = (s / l * 100) if l > 0 else 0.0
            print(f"    {lm['description']}: {rate:.1f}% ({s}/{l})")

    overall = (total_completions / total_logged * 100) if total_logged > 0 else 0.0
    print()
    print(_line("-"))
    print(f"  OVERALL WIN-RATE: {overall:.1f}%")
    print(_line("-"))

    print()
    retro = input("  What broke the system this week?\n  > ").strip()
    commit = input("\n  What is the specific adjustment for next week?\n  > ").strip()

    if not retro:
        retro = "No obstacles reported."
    if not commit:
        commit = "Continue existing protocol."

    file_exists = os.path.exists(LEDGER_PATH)
    with open(LEDGER_PATH, "a", encoding="utf-8") as f:
        if not file_exists:
            f.write("# Accountability Ledger\n\n")
            f.write("Epoch execution retrospectives.\n\n---\n\n")
        f.write(f"## {today.strftime('%Y-%m-%d %H:%M')}\n")
        f.write(f"- **Win-Rate**: {overall:.1f}% ({total_completions}/{total_logged})\n")
        f.write(f"- **What broke the system?**: {retro}\n")
        f.write(f"- **Adjustment**: {commit}\n\n---\n\n")

    print()
    print(f"  [LOGGED] Retrospective appended to accountability_ledger.md")
    print(_line())


def cmd_wig_add(args):
    try:
        wid = database.add_wig(args.title, args.baseline, args.target, args.deadline, args.status)
        print(f"  [OK] WIG created. ID: {wid}")
    except ValueError as e:
        print(f"  [!!] {e}")


def cmd_wig_list(args):
    wigs = database.get_all_wigs_with_measures()
    if not wigs:
        print("  [--] No WIGs found.")
        return

    print(_line())
    print(_center(" WILDLY IMPORTANT GOALS "))
    print(_line())
    for w in wigs:
        tag = w['status'].upper()
        print(f"\n  [{tag}]  ID:{w['id']}  {w['title']}")
        print(f"         {w['baseline_metric']}  -->  {w['target_metric']}  |  {w['deadline']}")
        print(f"         Lead Measures: {len(w['lead_measures'])}")
    print(_line())


def cmd_wig_status(args):
    try:
        database.update_wig_status(args.id, args.status)
        print(f"  [OK] WIG {args.id} -> {args.status}")
    except ValueError as e:
        print(f"  [!!] {e}")


def cmd_lead_add(args):
    try:
        lid = database.add_lead_measure(args.wig_id, args.desc, args.trigger)
        print(f"  [OK] Lead Measure created. ID: {lid}")
    except ValueError as e:
        print(f"  [!!] {e}")


def cmd_lead_list(args):
    wigs = database.get_all_wigs_with_measures()
    if not wigs:
        print("  [--] No WIGs found.")
        return

    print(_line())
    print(_center(" LEAD MEASURES "))
    print(_line())
    for w in wigs:
        print(f"\n  {w['title']}  (ID:{w['id']})")
        if not w['lead_measures']:
            print("    (none)")
        for lm in w['lead_measures']:
            print(f"    ID:{lm['id']}  {lm['description']}")
            print(f"    TRIGGER: {lm['if_then_trigger']}")
    print(_line())


# ──────────────────────────────────────────────────────────────────────
# CLI Parser
# ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        prog="epoch",
        description="Epoch: Local encrypted execution environment. "
                    "Eliminates decision fatigue. Forces measurable progress."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # Core commands
    sub.add_parser("init", help="Initialize execution state database")
    sub.add_parser("init-sec", help="Activate Aegis Protocol (AES-256 + OS keychain)")
    sub.add_parser("export-key", help="Export encryption key for cold storage backup")

    p_log = sub.add_parser("log", help="Log daily lead measure execution (<5s)")
    p_log.add_argument("-d", "--date", help="Override date (YYYY-MM-DD)")

    p_board = sub.add_parser("board", help="Monochromatic scoreboard with Goal Shielding")
    p_board.add_argument("-l", "--show-lagging", action="store_true", help="Override Goal Shielding")

    sub.add_parser("review", help="Weekly cadence of accountability")

    # WIG management
    p_wig = sub.add_parser("wig", help="Manage Wildly Important Goals")
    ws = p_wig.add_subparsers(dest="subcommand", required=True)
    wa = ws.add_parser("add", help="Add a WIG (max 2 active)")
    wa.add_argument("--title", required=True)
    wa.add_argument("--baseline", required=True)
    wa.add_argument("--target", required=True)
    wa.add_argument("--deadline", required=True)
    wa.add_argument("--status", choices=["active", "completed", "archived"], default="active")
    ws.add_parser("list", help="List all WIGs")
    wst = ws.add_parser("status", help="Update WIG status")
    wst.add_argument("id", type=int)
    wst.add_argument("status", choices=["active", "completed", "archived"])

    # Lead Measure management
    p_lead = sub.add_parser("lead", help="Manage Lead Measures")
    ls = p_lead.add_subparsers(dest="subcommand", required=True)
    la = ls.add_parser("add", help="Add a Lead Measure")
    la.add_argument("--wig-id", type=int, required=True)
    la.add_argument("--desc", required=True)
    la.add_argument("--trigger", required=True, help="If/Then implementation intention")
    ls.add_parser("list", help="List all Lead Measures")

    args = parser.parse_args()

    # ── Auth Gate ─────────────────────────────────────────────────────
    if args.command == "init-sec":
        cmd_init_sec(args)
        return

    authenticate()

    if not os.path.exists(DB_PATH):
        database.init_db()
        database.seed_data()

    # ── Dispatch ──────────────────────────────────────────────────────
    dispatch = {
        "init": cmd_init,
        "export-key": cmd_export_key,
        "log": cmd_log,
        "board": cmd_board,
        "review": cmd_review,
    }

    if args.command in dispatch:
        dispatch[args.command](args)
    elif args.command == "wig":
        {"add": cmd_wig_add, "list": cmd_wig_list, "status": cmd_wig_status}[args.subcommand](args)
    elif args.command == "lead":
        {"add": cmd_lead_add, "list": cmd_lead_list}[args.subcommand](args)


if __name__ == "__main__":
    main()
