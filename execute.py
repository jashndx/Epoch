"""
epoch — Personal Execution Environment
Silent. Secure. Ruthlessly efficient.

Not a to-do list. A local, encrypted, high-throughput execution pipeline
designed to eliminate decision fatigue and force measurable progress.
"""

import argparse
import sys
import re
import json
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
    VERSION, DB_PATH, LEDGER_PATH,
    ASCII_BLOCK_SUCCESS, ASCII_BLOCK_FAILURE, ASCII_BLOCK_EMPTY,
    SHIELDED_WEEKDAYS
)
import database
import security

# ──────────────────────────────────────────────────────────────────────
# Constants & Helpers
# ──────────────────────────────────────────────────────────────────────
HEADER_WIDTH = 62
INNER_WIDTH = HEADER_WIDTH - 2  # inside the box


def _line(char="="):
    return char * HEADER_WIDTH


def _center(text, char=" "):
    return text.center(HEADER_WIDTH, char)


def _extract_numeric(val_str):
    """Extract first numeric value from a string (e.g. '21%', '100', '3.5 GPA')."""
    if not val_str:
        return None
    match = re.search(r"[-+]?\d*\.?\d+", str(val_str))
    return float(match.group(0)) if match else None


def _calculate_wig_pace(w, today):
    """Calculate progress percentage and pace trajectory against deadline."""
    try:
        deadline_dt = datetime.strptime(w['deadline'], "%d-%m-%Y").date()
    except Exception:
        return {'days_left': 0, 'timeline_pct': 0.0, 'progress_pct': None, 'pace_tag': 'IN PROGRESS', 'current_metric': w.get('current_metric')}

    today_date = today.date()
    days_left = (deadline_dt - today_date).days

    # Calculate timeline elapsed %
    created_date = today_date - timedelta(days=7)
    if 'created_at' in w and w['created_at']:
        try:
            created_date = datetime.strptime(w['created_at'][:10], "%Y-%m-%d").date()
        except Exception:
            pass

    total_span = (deadline_dt - created_date).days
    elapsed_span = (today_date - created_date).days

    if total_span <= 0:
        timeline_pct = 100.0
    else:
        timeline_pct = min(100.0, max(0.0, (elapsed_span / total_span) * 100.0))

    # Check numeric baseline, target, and current
    b_num = _extract_numeric(w.get('baseline_metric'))
    t_num = _extract_numeric(w.get('target_metric'))
    c_num = _extract_numeric(w.get('current_metric')) if w.get('current_metric') else b_num

    progress_pct = None
    if b_num is not None and t_num is not None and c_num is not None and t_num != b_num:
        progress_pct = max(0.0, min(100.0, ((c_num - b_num) / (t_num - b_num)) * 100.0))

    # Determine pace tag
    if progress_pct is not None:
        if progress_pct >= 100.0:
            pace_tag = "GOAL ACHIEVED"
        elif days_left < 0:
            pace_tag = "PAST DEADLINE"
        elif timeline_pct >= 80.0 and progress_pct < 50.0:
            pace_tag = "CRITICAL"
        elif progress_pct >= timeline_pct + 5.0:
            pace_tag = "AHEAD OF PACE"
        elif progress_pct >= timeline_pct - 15.0:
            pace_tag = "ON TRACK"
        else:
            pace_tag = "BEHIND PACE"
    else:
        if days_left < 0:
            pace_tag = "PAST DEADLINE"
        elif days_left <= 7:
            pace_tag = "DEADLINE APPROACHING"
        else:
            pace_tag = "IN PROGRESS"

    return {
        'days_left': days_left,
        'timeline_pct': timeline_pct,
        'progress_pct': progress_pct,
        'pace_tag': pace_tag,
        'current_metric': w.get('current_metric')
    }


def _get_latest_retrospective():
    """Extract the most recent retrospective from accountability_ledger.md."""
    if not os.path.exists(LEDGER_PATH):
        return None

    try:
        with open(LEDGER_PATH, "r", encoding="utf-8") as f:
            content = f.read()

        sections = content.split("## ")
        if len(sections) < 2:
            return None

        last_section = sections[-1]
        lines = last_section.strip().split("\n")
        
        date_header = lines[0].strip()
        retro = None
        adjustment = None

        for line in lines:
            line_str = line.strip()
            if line_str.startswith("- **What broke the system?**:"):
                retro = line_str.replace("- **What broke the system?**:", "").strip()
            elif line_str.startswith("- **Adjustment**:"):
                adjustment = line_str.replace("- **Adjustment**:", "").strip()

        if retro or adjustment:
            return {
                'date': date_header,
                'retro': retro or "No obstacles reported.",
                'adjustment': adjustment or "Continue existing protocol."
            }
    except Exception:
        return None

    return None


def _now():
    return datetime.now()


def _today_str():
    """Return today's date in ISO format for DB storage."""
    return _now().strftime("%Y-%m-%d")


def _today_display():
    """Return today's date in DD-MM-YYYY for user display."""
    return _now().strftime("%d-%m-%Y")


def _parse_user_date(date_str):
    """Parse DD-MM-YYYY from user input, return (iso_str, datetime)."""
    dt = datetime.strptime(date_str, "%d-%m-%Y")
    return dt.strftime("%Y-%m-%d"), dt


def _to_display_date(iso_str):
    """Convert YYYY-MM-DD to DD-MM-YYYY for display."""
    try:
        dt = datetime.strptime(iso_str, "%Y-%m-%d")
        return dt.strftime("%d-%m-%Y")
    except ValueError:
        return iso_str


def _day_label():
    return _now().strftime("%A").upper()[:3]


def _ok(msg): return f"\033[92m{msg}\033[0m"  # green
def _err(msg): return f"\033[91m{msg}\033[0m"  # red  
def _warn(msg): return f"\033[93m{msg}\033[0m"  # yellow
def _dim(msg): return f"\033[90m{msg}\033[0m"  # gray


def _safe_input(prompt):
    try:
        return input(prompt)
    except (KeyboardInterrupt, EOFError):
        print("\n  [--] Interrupted.")
        sys.exit(0)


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
        if not database.SQLCIPHER_AVAILABLE:
            print(_err("[!!] Aegis encryption is active but sqlcipher3 is not installed. Run: pip install sqlcipher3-wheels"))
            sys.exit(1)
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
        print(_ok("  [OK] Database initialized. WIGs and Lead Measures seeded."))
    else:
        print(_ok("  [OK] Database verified. No seeding required."))


def cmd_init_sec(args):
    """Initialize the Aegis security layer."""
    if security.is_security_initialized():
        print("  [--] Aegis Protocol already active.")
        return

    if not database.SQLCIPHER_AVAILABLE:
        print(_err("  [!!] sqlcipher3 not installed. Run: pip install sqlcipher3-wheels"))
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


def cmd_import_key(args):
    try:
        security.import_key(args.key_hex)
        print(_ok("  [OK] Key successfully imported and stored."))
    except ValueError as e:
        print(_err(f"  [!!] {e}"))


def _calculate_lead_progress(lm, history, today_date_str):
    """Calculate progress stats for binary, frequency, or numeric lead measures."""
    ltype = lm.get('lead_type') or 'binary'
    unit = lm.get('unit') or ('days' if ltype != 'numeric' else 'units')
    tfreq = int(lm.get('target_frequency') or 7)
    tval = float(lm.get('target_value') or 1.0)

    # Determine elapsed window size (max 7, or days since created)
    window_days = 7
    if 'created_at' in lm and lm['created_at']:
        try:
            c_date = datetime.strptime(lm['created_at'][:10], "%Y-%m-%d").date()
            elapsed = (datetime.strptime(today_date_str, "%Y-%m-%d").date() - c_date).days + 1
            window_days = min(7, max(1, elapsed))
        except Exception:
            window_days = 7

    bar_chars = []
    success_days = 0
    total_numeric = 0.0

    for item in history:
        if item is None:
            bar_chars.append(ASCII_BLOCK_EMPTY)
        else:
            bs = item.get('binary_success', 0)
            val = float(item.get('value', 0.0) if item.get('value') is not None else bs)
            if ltype == 'numeric':
                total_numeric += val
                if val > 0:
                    bar_chars.append(ASCII_BLOCK_SUCCESS)
                    success_days += 1
                else:
                    bar_chars.append(ASCII_BLOCK_FAILURE)
            else:
                if bs == 1:
                    bar_chars.append(ASCII_BLOCK_SUCCESS)
                    success_days += 1
                else:
                    bar_chars.append(ASCII_BLOCK_FAILURE)

    # Render the bar to the active window width (days since creation, capped).
    # Previously this always printed 7 cells, so a lead created today showed
    # 6 phantom "failure" bars alongside a "1/1 days" stat. Now the bar width
    # matches the window used to compute the rate.
    bar = "".join(bar_chars[-window_days:])
    today_item = history[-1]

    if ltype == 'numeric':
        rate = min(100.0, (total_numeric / tval * 100.0)) if tval > 0 else 0.0
        today_val = float(today_item['value']) if (today_item and today_item.get('value') is not None) else None
        today_tag = f"+{today_val:.1f} {unit}" if today_val is not None else "----"
        stat_label = f"{total_numeric:.1f}/{tval:.1f} {unit}"
    elif ltype == 'frequency':
        target_effective = min(tfreq, window_days)
        rate = min(100.0, (success_days / target_effective * 100.0)) if target_effective > 0 else 0.0
        today_val = today_item['binary_success'] if today_item else None
        today_tag = "DONE" if today_val == 1 else ("MISS" if today_val == 0 else "----")
        stat_label = f"{success_days}/{target_effective} target days"
    else:  # binary
        rate = (success_days / window_days * 100.0) if window_days > 0 else 0.0
        today_val = today_item['binary_success'] if today_item else None
        today_tag = "DONE" if today_val == 1 else ("MISS" if today_val == 0 else "----")
        stat_label = f"{success_days}/{window_days} days"

    return {
        'rate': rate,
        'bar': bar,
        'today_tag': today_tag,
        'stat_label': stat_label,
        'ltype': ltype
    }


def cmd_log(args):
    """Log daily lead measure completion. Target: <5 seconds."""
    if args.date:
        try:
            log_date, parsed_date = _parse_user_date(args.date)
            display_date = args.date
        except ValueError:
            print(_err("  [!!] Invalid date. Use DD-MM-YYYY."))
            sys.exit(1)
        if parsed_date.date() > _now().date():
            print(_err("  [!!] Cannot log for future dates."))
            sys.exit(1)
    else:
        log_date = _today_str()
        display_date = _today_display()

    wigs = database.get_active_wigs_with_measures()
    active_measures = []
    for w in wigs:
        for lm in w['lead_measures']:
            active_measures.append((w, lm))

    if not active_measures:
        print("  [--] No active Lead Measures. Add a WIG first.")
        return

    total = len(active_measures)
    logged_count = 0

    print(_line())
    print(f"  EPOCH LOG{display_date.rjust(HEADER_WIDTH - 13)}")
    print(_line("-"))

    for idx, (w, lm) in enumerate(active_measures, 1):
        ltype = lm.get('lead_type', 'binary') or 'binary'
        unit = lm.get('unit', 'units') or 'units'
        tfreq = lm.get('target_frequency', 7) or 7
        tval = lm.get('target_value', 1.0) or 1.0

        type_desc = "DAILY"
        if ltype == 'frequency':
            type_desc = f"FREQ ({tfreq}x/wk)"
        elif ltype == 'numeric':
            type_desc = f"NUMERIC ({tval:.1f} {unit}/wk)"

        print(f"\n  [{idx}/{total}] {w['title']}  [{type_desc}]")
        print(f"  LEAD: {lm['if_then_trigger']}")

        existing = database.get_log_for_date(log_date, lm['id'])
        hint = ""
        if existing is not None:
            if ltype == 'numeric':
                hint = f" (logged: {existing['value']} {unit})"
            else:
                hint = f" (logged: {'Y' if existing['binary_success'] == 1 else 'N'})"
            choice = _safe_input(_warn(f"  Already logged for this date{hint}. Overwrite? [y/N]: ")).strip().lower()
            if choice not in ('y', 'yes'):
                continue

        if ltype == 'numeric':
            while True:
                raw = _safe_input(f"  Amount completed today ({unit})? [0]: ").strip()
                if not raw:
                    logged_val = 0.0
                    break
                try:
                    logged_val = float(raw)
                    if logged_val < 0:
                        print(_err("  [!!] Value cannot be negative."))
                        continue
                    break
                except ValueError:
                    print(_err("  [!!] Please enter a valid number."))
            database.log_lead_measure(log_date, lm['id'], binary_success=1 if logged_val > 0 else 0, value=logged_val)
        else:
            while True:
                choice = _safe_input(f"  Completed? [Y/n]: ").strip().lower()
                if choice in ('', 'y', 'yes'):
                    success = 1
                    break
                elif choice in ('n', 'no'):
                    success = 0
                    break
                else:
                    print(_dim("  Hint: Use 'y' for yes, 'n' for no, or press Enter for yes."))
            database.log_lead_measure(log_date, lm['id'], success, value=float(success))

        logged_count += 1

    print(_line("-"))
    print(_ok(f"  [LOGGED] {logged_count}/{total} measures recorded."))
    print(_line())


def cmd_log_delete(args):
    try:
        db_date, _ = _parse_user_date(args.date)
    except ValueError:
        print(_err("  [!!] Invalid date. Use DD-MM-YYYY."))
        return
    try:
        database.delete_log(db_date, args.lead_id)
        print(_ok(f"  [OK] Log deleted for Lead ID {args.lead_id} on {args.date}"))
    except ValueError as e:
        print(_err(f"  [!!] {e}"))


def _compute_board_stats(wigs, today_str):
    """Aggregate today's counts, status tag, and weekly win-rate.

    Returns a dict, or raises ValueError when there are no active WIGs.
    """
    if not wigs:
        raise ValueError("No active WIGs.")

    completed_today = 0
    pending_today = 0
    failed_today = 0
    all_lead_rates = []
    dates_list = [(datetime.now() - timedelta(days=i)).strftime("%Y-%m-%d")
                  for i in range(6, -1, -1)]

    for w in wigs:
        for lm in w['lead_measures']:
            s = database.get_log_for_date(today_str, lm['id'])
            if s is None:
                pending_today += 1
            elif s.get('binary_success') == 1:
                completed_today += 1
            else:
                failed_today += 1
            history = database.get_lead_measure_history(lm['id'], dates_list)
            all_lead_rates.append(_calculate_lead_progress(lm, history, today_str)['rate'])

    if failed_today > 0:
        status = "BEHIND"
    elif pending_today > 0:
        status = "WINNING" if completed_today > 0 else "PENDING"
    else:
        status = "WINNING"

    return {
        'status': status,
        'completed_today': completed_today,
        'pending_today': pending_today,
        'failed_today': failed_today,
        'win_rate': (sum(all_lead_rates) / len(all_lead_rates)) if all_lead_rates else 0.0,
        'lead_count': len(all_lead_rates),
    }


def _build_summary():
    """Compact snapshot for `epoch status`: win-rate, streak, active WIGs,
    today's tally, and pending commitments. Returns a JSON-serialisable dict
    (or None when there is nothing to report)."""
    wigs = database.get_active_wigs_with_measures()
    if not wigs:
        return None
    try:
        stats = _compute_board_stats(wigs, _today_str())
    except ValueError:
        return None
    streak = database.calculate_streak(_today_str())
    return {
        'win_rate': round(stats['win_rate'], 1),
        'streak': streak,
        'active_wigs': len(wigs),
        'completed_today': stats['completed_today'],
        'pending_today': stats['pending_today'],
        'failed_today': stats['failed_today'],
        'status': stats['status'],
        'pending_commitments': len(database.get_commitments_by_status('pending')),
    }


def cmd_status(args):
    """Print a compact one-line status snapshot, optionally as JSON."""
    summary = _build_summary()
    if summary is None:
        print("  [--] No active WIGs. Add a WIG first (e.g., epoch wig add).")
        return
    if getattr(args, 'json', False):
        print(json.dumps(summary))
        return
    print(_line())
    print(f"  STATUS: {summary['status']}  |  STREAK: {summary['streak']} "
          f"|  WIGs: {summary['active_wigs']}")
    print(f"  TODAY: {summary['completed_today']} done / {summary['pending_today']} pending "
          f"/ {summary['failed_today']} missed")
    print(f"  WEEKLY WIN-RATE: {summary['win_rate']:.1f}%  |  "
          f"PENDING COMMITMENTS: {summary['pending_commitments']}")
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
            elif s.get('binary_success') == 1:
                completed_today += 1
            else:
                failed_today += 1

    if failed_today > 0:
        status = "BEHIND"
    elif pending_today > 0:
        status = "WINNING" if completed_today > 0 else "PENDING"
    else:
        status = "WINNING"

    streak = database.calculate_streak(today_str)
    streak_tag = f"  |  STREAK: {streak} DAY{'S' if streak != 1 else ''}" if streak > 0 else ""

    # ── Render ────────────────────────────────────────────────────────
    print()
    print(_line())
    print(f"  E P O C H{(_today_display() + '  ' + _day_label()).rjust(HEADER_WIDTH - 13)}")
    print(_line())
    print(f"  STATUS: {status}{streak_tag}")
    print(_line("-"))

    # Overall weekly rates
    all_lead_rates = []

    for w in wigs:
        print(f"\n  {w['title']}")

        if not shield_active:
            pace_info = _calculate_wig_pace(w, today)
            curr_val = w.get('current_metric')
            if curr_val and curr_val != w['baseline_metric']:
                print(f"  {w['baseline_metric']}  -->  [current: {curr_val}]  -->  {w['target_metric']}  |  {w['deadline']} ({pace_info['days_left']}d left)")
            else:
                print(f"  {w['baseline_metric']}  -->  {w['target_metric']}  |  {w['deadline']} ({pace_info['days_left']}d left)")

            if pace_info['progress_pct'] is not None:
                print(f"  PACE: {pace_info['pace_tag']} ({pace_info['progress_pct']:.1f}% progress vs {pace_info['timeline_pct']:.1f}% time elapsed)")
            else:
                print(f"  PACE: {pace_info['pace_tag']}")
        else:
            print(f"  [lagging metrics shielded]")

        for lm in w['lead_measures']:
            print(f"\n  LEAD: {lm['if_then_trigger']}")

            history = database.get_lead_measure_history(lm['id'], dates_list)
            prog = _calculate_lead_progress(lm, history, today_str)
            all_lead_rates.append(prog['rate'])

            print(f"  [{prog['bar']}]  {prog['rate']:5.1f}%  ({prog['stat_label']})  today: {prog['today_tag']}")

    # Weekly aggregate
    overall_rate = (sum(all_lead_rates) / len(all_lead_rates)) if all_lead_rates else 0.0
    print()
    print(_line("-"))
    print(f"  WEEKLY WIN-RATE: {overall_rate:.1f}%")
    print(_line())

    # Active Commitments (Discipline 4)
    active_commits = database.get_commitments_by_status('pending')
    if active_commits:
        print(_center(" ACTIVE WEEKLY COMMITMENTS "))
        print(_line("-"))
        for c in active_commits:
            wig_tag = f" [WIG:{c['wig_id']} {c['wig_title']}]" if c.get('wig_title') else ""
            print(f"  [ ] ID:{c['id']} {c['title']}{wig_tag}")
        print(_line())
    print()


def cmd_review(args):
    """Cadence of Accountability. Weekly 4DX WIG Session."""
    today = _now()
    dates_list = [(today - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(6, -1, -1)]

    wigs = database.get_active_wigs_with_measures()
    if not wigs:
        print("  [--] No active WIGs to review.")
        return

    print()
    print(_line())
    print(_center(" CADENCE OF ACCOUNTABILITY: 4DX WIG SESSION "))
    print(_line())

    # ── STEP 1: Account for Previous Commitments ──────────────────────
    pending_commits = database.get_commitments_by_status('pending')
    if pending_commits:
        print()
        print(_line("-"))
        print(_center(" STEP 1: CLEAR PREVIOUS COMMITMENTS "))
        print(_line("-"))
        for c in pending_commits:
            wig_tag = f" [WIG:{c['wig_id']} {c['wig_title']}]" if c.get('wig_title') else ""
            print(f"\n  Commitment: {c['title']}{wig_tag}")
            while True:
                status_choice = _safe_input("  Completed? [Y/n/drop/keep]: ").strip().lower()
                if status_choice in ('', 'y', 'yes'):
                    database.update_commitment_status(c['id'], 'completed')
                    print(_ok("    [COMPLETED]"))
                    break
                elif status_choice in ('n', 'no', 'keep', 'k'):
                    print(_dim("    [KEPT PENDING]"))
                    break
                elif status_choice in ('d', 'drop', 'dropped'):
                    database.update_commitment_status(c['id'], 'dropped')
                    print(_warn("    [DROPPED]"))
                    break
                else:
                    print(_dim("    Hint: y = completed, n/keep = keep pending, drop = drop it."))

    # ── STEP 2: Scoreboard & Retrospective ───────────────────────────
    print()
    print(_line("-"))
    print(_center(" STEP 2: SCOREBOARD & FRICTION ANALYSIS "))
    print(_line("-"))

    all_lead_rates = []

    for w in wigs:
        print(f"\n  {w['title']}")
        for lm in w['lead_measures']:
            history = database.get_lead_measure_history(lm['id'], dates_list)
            prog = _calculate_lead_progress(lm, history, _today_str())
            all_lead_rates.append(prog['rate'])
            print(f"    {lm['description']}: {prog['rate']:.1f}% ({prog['stat_label']})")

    overall = (sum(all_lead_rates) / len(all_lead_rates)) if all_lead_rates else 0.0
    print()
    print(_line("-"))
    print(f"  OVERALL WIN-RATE: {overall:.1f}%")
    print(_line("-"))

    print()
    retro = _safe_input("  What broke the system this week?\n  > ").strip()
    commit = _safe_input("\n  What is the specific adjustment for next week?\n  > ").strip()

    if not retro:
        retro = "No obstacles reported."
    if not commit:
        commit = "Continue existing protocol."

    # ── STEP 3: High-Leverage Commitments for Next Week ───────────────
    print()
    print(_line("-"))
    print(_center(" STEP 3: ESTABLISH NEXT WEEK'S COMMITMENTS "))
    print(_line("-"))
    print("  What are the 1-3 specific actions you will complete next week to move the WIG?")
    
    new_commitments = []
    for i in range(1, 4):
        new_c = _safe_input(f"\n  Commitment #{i} (or Enter to skip): ").strip()
        if not new_c:
            break
        
        wid = None
        if len(wigs) == 1:
            wid = wigs[0]['id']
        elif len(wigs) > 1:
            print("    Link to which WIG? (Enter 0 for General, or WIG ID)")
            for w in wigs:
                print(f"      [{w['id']}] {w['title']}")
            w_choice = _safe_input("    WIG ID: ").strip()
            if w_choice.isdigit() and int(w_choice) in [w['id'] for w in wigs]:
                wid = int(w_choice)
            elif w_choice and w_choice != '0':
                print(_warn(f"    [--] WIG ID '{w_choice}' not found. Saving as General."))

        cid = database.add_commitment(new_c, wid)
        new_commitments.append(new_c)
        print(_ok(f"    [OK] Commitment #{i} saved. (ID: {cid})"))

    # ── Log to Accountability Ledger ──────────────────────────────────
    file_exists = os.path.exists(LEDGER_PATH)
    with open(LEDGER_PATH, "a", encoding="utf-8") as f:
        if not file_exists:
            f.write("# Accountability Ledger\n\n")
            f.write("Epoch execution retrospectives.\n\n---\n\n")
        f.write(f"## {today.strftime('%d-%m-%Y %H:%M')}\n")
        f.write(f"- **Win-Rate**: {overall:.1f}%\n")
        f.write(f"- **What broke the system?**: {retro}\n")
        f.write(f"- **Adjustment**: {commit}\n")
        if new_commitments:
            f.write("- **New Commitments**:\n")
            for nc in new_commitments:
                f.write(f"  - {nc}\n")
        f.write("\n---\n\n")

    print()
    print(_ok(f"  [LOGGED] WIG Session completed and saved."))
    print(_dim(f"  Ledger: {LEDGER_PATH}"))
    print(_line())
    print()


def cmd_wig_add(args):
    # Validate fields
    title = args.title.strip()
    baseline = args.baseline.strip()
    target = args.target.strip()
    
    if not title or not baseline or not target:
        print(_err("  [!!] Title, baseline, and target cannot be empty."))
        return

    # Validate deadline
    try:
        parsed_date = datetime.strptime(args.deadline, "%d-%m-%Y")
        if parsed_date.date() < _now().date():
            print(_warn("  [--] Warning: Deadline is in the past."))
    except ValueError:
        print(_err("  [!!] Invalid deadline format. Use DD-MM-YYYY."))
        return

    try:
        wid = database.add_wig(title, baseline, target, args.deadline, args.status)
        print(_ok(f"  [OK] WIG created. ID: {wid}"))
    except ValueError as e:
        print(_err(f"  [!!] {e}"))


def cmd_wig_edit(args):
    kwargs = {}
    if args.title is not None: kwargs['title'] = args.title.strip()
    if args.baseline is not None: kwargs['baseline_metric'] = args.baseline.strip()
    if args.target is not None: kwargs['target_metric'] = args.target.strip()
    if args.deadline is not None:
        try:
            datetime.strptime(args.deadline, "%d-%m-%Y")
            kwargs['deadline'] = args.deadline
        except ValueError:
            print(_err("  [!!] Invalid deadline format. Use DD-MM-YYYY."))
            return
            
    if not kwargs:
        print(_err("  [!!] No fields provided to edit."))
        return

    try:
        database.update_wig(args.id, **kwargs)
        print(_ok(f"  [OK] WIG {args.id} updated."))
    except ValueError as e:
        print(_err(f"  [!!] {e}"))


def cmd_wig_delete(args):
    wigs = database.get_wigs_by_status('all')
    wig = next((w for w in wigs if w['id'] == args.id), None)
    if not wig:
        print(_err(f"  [!!] WIG {args.id} not found."))
        return

    choice = _safe_input(f"Delete WIG '{wig['title']}' and all its leads/logs? [y/N]: ").strip().lower()
    if choice in ('y', 'yes'):
        try:
            database.delete_wig(args.id)
            print(_ok(f"  [OK] WIG {args.id} deleted."))
        except ValueError as e:
            print(_err(f"  [!!] {e}"))
    else:
        print("  [--] Cancelled.")


def cmd_wig_list(args):
    status_filter = 'all' if args.all else args.status
    wigs = database.get_wigs_by_status(status_filter)
    if not wigs:
        print("  [--] No WIGs found.")
        return

    print(_line())
    print(_center(f" WILDLY IMPORTANT GOALS ({status_filter.upper()}) "))
    print(_line())
    for w in wigs:
        tag = w['status'].upper()
        print(f"\n  [{tag}]  ID:{w['id']}  {w['title']}")
        print(f"         {w['baseline_metric']}  -->  {w['target_metric']}  |  {w['deadline']}")
        print(f"         Lead Measures: {len(w.get('lead_measures', []))}")
    print(_line())


def cmd_wig_status(args):
    try:
        database.update_wig_status(args.id, args.status)
        print(_ok(f"  [OK] WIG {args.id} -> {args.status}"))
    except ValueError as e:
        print(_err(f"  [!!] {e}"))


def cmd_wig_progress(args):
    try:
        database.update_wig_progress(args.id, args.value)
        print(_ok(f"  [OK] WIG {args.id} progress updated: {args.value}"))
    except ValueError as e:
        print(_err(f"  [!!] {e}"))


def cmd_share(args):
    """Generate a clean weekly execution summary report for mentors, professors, or peers."""
    today = _now()
    today_str = _today_str()
    dates_list = [(today - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(6, -1, -1)]
    start_date_str = _to_display_date(dates_list[0])
    end_date_str = _today_display()

    wigs = database.get_active_wigs_with_measures()
    streak = database.calculate_streak(today_str)

    lead_stats = []
    all_lead_rates = []
    for w in wigs:
        for lm in w['lead_measures']:
            history = database.get_lead_measure_history(lm['id'], dates_list)
            prog = _calculate_lead_progress(lm, history, today_str)
            all_lead_rates.append(prog['rate'])
            lead_stats.append({
                'wig_title': w['title'],
                'description': lm['description'],
                'rate': prog['rate'],
                'stat_label': prog['stat_label']
            })

    overall_rate = (sum(all_lead_rates) / len(all_lead_rates)) if all_lead_rates else 0.0

    # Commitments: pending and recently completed (last 7 days)
    cutoff_dt = (today - timedelta(days=7)).strftime("%Y-%m-%d")
    all_completed = database.get_commitments_by_status('completed')
    recent_completed = [
        c for c in all_completed
        if c.get('completed_at') and c['completed_at'][:10] >= cutoff_dt
    ]
    pending_commits = database.get_commitments_by_status('pending')

    # Retrospective
    retro_data = None if getattr(args, 'no_retro', False) else _get_latest_retrospective()
    mentor_name = getattr(args, 'mentor', None)

    is_raw = getattr(args, 'raw', False) or getattr(args, 'md', False)

    if is_raw:
        # Pure GFM Markdown format
        print("# WEEKLY EXECUTION REPORT")
        print(f"**Period**: {start_date_str} to {end_date_str} ({_day_label()}) | **Streak**: {streak} Day{'s' if streak != 1 else ''} | **Win-Rate**: {overall_rate:.1f}%")
        if mentor_name:
            print(f"**Prepared for**: {mentor_name.strip()}")
        print("\n---")

        print("\n### Wildly Important Goals")
        if not wigs:
            print("- *(none)*")
        for w in wigs:
            pace_info = _calculate_wig_pace(w, today)
            curr_str = f" -> [current: {w.get('current_metric')}]" if w.get('current_metric') else ""
            print(f"- **{w['title']}**: {w['baseline_metric']}{curr_str} -> {w['target_metric']} | Deadline: {w['deadline']} ({pace_info['days_left']}d left)")
            if pace_info['progress_pct'] is not None:
                print(f"  - Pace: **{pace_info['pace_tag']}** ({pace_info['progress_pct']:.1f}% progress vs {pace_info['timeline_pct']:.1f}% time elapsed)")
            else:
                print(f"  - Pace: **{pace_info['pace_tag']}**")

        print("\n---")
        print("\n### Habit & Lead Measure Execution")
        if not lead_stats:
            print("- *(none)*")
        for ls in lead_stats:
            print(f"- **{ls['description']}**: {ls['rate']:.1f}% ({ls['stat_label']})")

        print("\n---")
        print("\n### Deliverables & Commitments")
        if not recent_completed and not pending_commits:
            print("- *(none)*")
        for c in recent_completed:
            wig_tag = f" [{c['wig_title']}]" if c.get('wig_title') else ""
            print(f"- [x] {c['title']}{wig_tag}")
        for c in pending_commits:
            wig_tag = f" [{c['wig_title']}]" if c.get('wig_title') else ""
            print(f"- [ ] {c['title']}{wig_tag}")

        if retro_data:
            print("\n---")
            print("\n### Retrospective & Adjustments")
            print(f"- **Friction / Obstacle**: {retro_data['retro']}")
            print(f"- **Actionable Adjustment**: {retro_data['adjustment']}")
        print()
    else:
        # Clean terminal bordered view
        print()
        print(_line())
        print(_center(" WEEKLY EXECUTION REPORT "))
        print(_line())
        print(f"  Period: {start_date_str} to {end_date_str} ({_day_label()})")
        print(f"  Weekly Win-Rate: {overall_rate:.1f}%  |  Streak: {streak} Day{'s' if streak != 1 else ''}")
        if mentor_name:
            print(f"  Prepared for: {mentor_name.strip()}")
        print(_line("-"))

        print("  WILDLY IMPORTANT GOALS:")
        if not wigs:
            print("    (none)")
        for w in wigs:
            pace_info = _calculate_wig_pace(w, today)
            curr_str = f"  -->  [current: {w.get('current_metric')}]" if w.get('current_metric') else ""
            print(f"\n    {w['title']}")
            print(f"    {w['baseline_metric']}{curr_str}  -->  {w['target_metric']}  |  {w['deadline']} ({pace_info['days_left']}d left)")
            if pace_info['progress_pct'] is not None:
                print(f"    PACE: {pace_info['pace_tag']} ({pace_info['progress_pct']:.1f}% progress vs {pace_info['timeline_pct']:.1f}% time elapsed)")
            else:
                print(f"    PACE: {pace_info['pace_tag']}")

        print()
        print(_line("-"))
        print("  LEAD MEASURE EXECUTION:")
        if not lead_stats:
            print("    (none)")
        for ls in lead_stats:
            print(f"    - {ls['description']}: {ls['rate']:.1f}% ({ls['stat_label']})")

        print()
        print(_line("-"))
        print("  DELIVERABLES & COMMITMENTS:")
        if not recent_completed and not pending_commits:
            print("    (none)")
        for c in recent_completed:
            wig_tag = f" [{c['wig_title']}]" if c.get('wig_title') else ""
            print(f"    [x] {c['title']}{wig_tag}")
        for c in pending_commits:
            wig_tag = f" [{c['wig_title']}]" if c.get('wig_title') else ""
            print(f"    [ ] {c['title']}{wig_tag}")

        if retro_data:
            print()
            print(_line("-"))
            print("  RETROSPECTIVE & ADJUSTMENTS:")
            print(f"    - Friction: {retro_data['retro']}")
            print(f"    - Adjustment: {retro_data['adjustment']}")

        print(_line())
        print()


def cmd_lead_add(args):
    desc = args.desc.strip() if args.desc else ""
    trigger = args.trigger.strip() if args.trigger else ""
    if not desc or not trigger:
        print(_err("  [!!] Description and lead action cannot be empty."))
        return

    target_frequency = args.frequency if args.frequency is not None else 7
    target_value = args.target_val if args.target_val is not None else 1.0

    if args.target is not None:
        if args.type == 'frequency':
            target_frequency = int(args.target)
        elif args.type == 'numeric':
            target_value = float(args.target)

    try:
        lid = database.add_lead_measure(
            wig_id=args.wig_id,
            description=desc,
            if_then_trigger=trigger,
            lead_type=args.type,
            target_frequency=target_frequency,
            target_value=target_value,
            unit=args.unit
        )
        type_tag = args.type.upper()
        if args.type == 'frequency':
            type_tag += f" ({target_frequency}x/wk)"
        elif args.type == 'numeric':
            unit_name = args.unit.strip() if args.unit else "units"
            type_tag += f" ({target_value:.1f} {unit_name}/wk)"
        print(_ok(f"  [OK] Lead Measure created [{type_tag}]. ID: {lid}"))
    except ValueError as e:
        print(_err(f"  [!!] {e}"))


def cmd_lead_edit(args):
    kwargs = {}
    if args.desc is not None: kwargs['description'] = args.desc.strip()
    if args.trigger is not None: kwargs['if_then_trigger'] = args.trigger.strip()
    if args.type is not None: kwargs['lead_type'] = args.type
    if args.frequency is not None: kwargs['target_frequency'] = args.frequency
    if args.target_val is not None: kwargs['target_value'] = args.target_val
    if args.target is not None:
        if args.type == 'frequency':
            kwargs['target_frequency'] = int(args.target)
        else:
            kwargs['target_value'] = float(args.target)
    if args.unit is not None: kwargs['unit'] = args.unit.strip()
    
    if not kwargs:
        print(_err("  [!!] No fields provided to edit."))
        return
        
    try:
        database.update_lead_measure(args.id, **kwargs)
        print(_ok(f"  [OK] Lead Measure {args.id} updated."))
    except ValueError as e:
        print(_err(f"  [!!] {e}"))


def cmd_lead_delete(args):
    choice = _safe_input(f"Delete Lead Measure {args.id} and all its logs? [y/N]: ").strip().lower()
    if choice in ('y', 'yes'):
        try:
            database.delete_lead_measure(args.id)
            print(_ok(f"  [OK] Lead Measure {args.id} deleted."))
        except ValueError as e:
            print(_err(f"  [!!] {e}"))
    else:
        print("  [--] Cancelled.")


def cmd_lead_list(args):
    wigs = database.get_all_wigs_with_measures() if args.all else database.get_wigs_by_status('active')
    if not wigs:
        print("  [--] No WIGs found.")
        return

    print(_line())
    print(_center(f" LEAD MEASURES ({'ALL' if args.all else 'ACTIVE WIGS'}) "))
    print(_line())
    for w in wigs:
        tag = w['status'].upper()
        print(f"\n  [{tag}] {w['title']}  (ID:{w['id']})")
        if not w.get('lead_measures'):
            print("    (none)")
        for lm in w.get('lead_measures', []):
            ltype = lm.get('lead_type') or 'binary'
            type_str = ltype.upper()
            if ltype == 'frequency':
                type_str += f" ({lm.get('target_frequency', 7)}x/wk)"
            elif ltype == 'numeric':
                t_val = float(lm.get('target_value') or 1.0)
                u_str = lm.get('unit') or 'units'
                type_str += f" ({t_val:.1f} {u_str}/wk)"

            print(f"    ID:{lm['id']} [{type_str}] {lm['description']}")
            print(f"    LEAD: {lm['if_then_trigger']}")
    print(_line())


# ──────────────────────────────────────────────────────────────────────
# Commitment Commands (Discipline 4: Cadence of Accountability)
# ──────────────────────────────────────────────────────────────────────

def cmd_commit_add(args):
    try:
        cid = database.add_commitment(args.title, args.wig_id)
        print(_ok(f"  [OK] Weekly commitment created. ID: {cid}"))
    except ValueError as e:
        print(_err(f"  [!!] {e}"))


def cmd_commit_list(args):
    status_filter = 'all' if args.all else args.status
    commits = database.get_commitments_by_status(status_filter, args.wig_id)
    if not commits:
        print(f"  [--] No commitments found ({status_filter.upper()}).")
        return

    print(_line())
    print(_center(f" WEEKLY COMMITMENTS ({status_filter.upper()}) "))
    print(_line())
    for c in commits:
        tag = c['status'].upper()
        wig_tag = f" [WIG:{c['wig_id']} {c['wig_title']}]" if c.get('wig_title') else ""
        print(f"\n  [{tag}] ID:{c['id']} {c['title']}{wig_tag}")
        print(f"         Created: {_to_display_date(c['created_at'][:10])}")
        if c.get('completed_at'):
            print(f"         Completed: {_to_display_date(c['completed_at'][:10])}")
    print(_line())


def cmd_commit_done(args):
    try:
        database.update_commitment_status(args.id, 'completed')
        print(_ok(f"  [OK] Commitment {args.id} marked as completed."))
    except ValueError as e:
        print(_err(f"  [!!] {e}"))


def cmd_commit_drop(args):
    try:
        database.update_commitment_status(args.id, 'dropped')
        print(_warn(f"  [--] Commitment {args.id} marked as dropped."))
    except ValueError as e:
        print(_err(f"  [!!] {e}"))


def cmd_commit_delete(args):
    choice = _safe_input(f"Delete Commitment {args.id}? [y/N]: ").strip().lower()
    if choice in ('y', 'yes'):
        try:
            database.delete_commitment(args.id)
            print(_ok(f"  [OK] Commitment {args.id} deleted."))
        except ValueError as e:
            print(_err(f"  [!!] {e}"))
    else:
        print("  [--] Cancelled.")


# ──────────────────────────────────────────────────────────────────────
# CLI Parser
# ──────────────────────────────────────────────────────────────────────

def main():
    try:
        parser = argparse.ArgumentParser(
            prog="epoch",
            description="Epoch: Local encrypted execution environment. "
                        "Eliminates decision fatigue. Forces measurable progress."
        )
        parser.add_argument('--version', '-V', action='version', version=f'epoch {VERSION}')
        sub = parser.add_subparsers(dest="command", required=True)

        # Core commands
        sub.add_parser("init", help="Initialize execution state database")
        sub.add_parser("init-sec", help="Activate Aegis Protocol (AES-256 + OS keychain)")
        sub.add_parser("export-key", help="Export encryption key for cold storage backup")
        
        p_import_key = sub.add_parser("import-key", help="Import Aegis key from hex string")
        p_import_key.add_argument("key_hex", help="Hex string of the key")

        p_log = sub.add_parser("log", help="Log daily lead measure execution (<5s)")
        p_log.add_argument("-d", "--date", help="Override date (DD-MM-YYYY)")

        p_log_del = sub.add_parser("log-delete", help="Delete a log entry")
        p_log_del.add_argument("--date", required=True, help="Date (DD-MM-YYYY)")
        p_log_del.add_argument("--lead-id", type=int, required=True, help="Lead measure ID")

        p_board = sub.add_parser("board", help="Monochromatic scoreboard with Goal Shielding")
        p_board.add_argument("-l", "--show-lagging", action="store_true", help="Override Goal Shielding")

        sub.add_parser("review", help="Weekly cadence of accountability (4DX WIG Session)")
        p_status = sub.add_parser("status", help="Compact scoreboard snapshot (win-rate, streak, today, commitments)")
        p_status.add_argument("--json", action="store_true", help="Emit JSON for scripting/CI")
        p_share = sub.add_parser("share", help="Generate a weekly execution summary report for mentors/peers")
        p_share.add_argument("-m", "--mentor", help="Mentor or Professor name (e.g. -m 'Prof. Miller')")
        p_share.add_argument("--raw", "--md", action="store_true", help="Output pure GitHub-flavored Markdown")
        p_share.add_argument("--no-retro", action="store_true", help="Exclude weekly retrospective section")

        # WIG management
        p_wig = sub.add_parser("wig", help="Manage Wildly Important Goals")
        ws = p_wig.add_subparsers(dest="subcommand", required=True)
        
        wa = ws.add_parser("add", help="Add a WIG (max 2 active)")
        wa.add_argument("--title", required=True)
        wa.add_argument("--baseline", required=True)
        wa.add_argument("--target", required=True)
        wa.add_argument("--deadline", required=True)
        wa.add_argument("--status", choices=["active", "completed", "archived", "dropped"], default="active")
        
        we = ws.add_parser("edit", help="Edit a WIG")
        we.add_argument("id", type=int)
        we.add_argument("--title")
        we.add_argument("--baseline")
        we.add_argument("--target")
        we.add_argument("--deadline")

        wp = ws.add_parser("progress", help="Update current progress on a WIG")
        wp.add_argument("id", type=int)
        wp.add_argument("value", help="Current metric value (e.g. '45%', '12', '750')")
        
        wd = ws.add_parser("delete", help="Delete a WIG")
        wd.add_argument("id", type=int)

        wl = ws.add_parser("list", help="List all WIGs")
        wl.add_argument("--status", choices=["active", "completed", "dropped", "archived", "all"], default="active")
        wl.add_argument("-a", "--all", action="store_true", help="Show all WIGs (overrides status)")

        wst = ws.add_parser("status", help="Update WIG status")
        wst.add_argument("id", type=int)
        wst.add_argument("status", choices=["active", "completed", "dropped", "archived"])

        # Lead Measure management
        p_lead = sub.add_parser("lead", help="Manage Lead Measures")
        ls = p_lead.add_subparsers(dest="subcommand", required=True)
        
        la = ls.add_parser("add", help="Add a Lead Measure")
        la.add_argument("--wig-id", type=int, required=True)
        la.add_argument("--desc", required=True, help="Lead measure title/description")
        la.add_argument("--lead", "--trigger", dest="trigger", required=True, help="If/Then implementation intention (Lead Action)")
        la.add_argument("--type", choices=["binary", "frequency", "numeric"], default="binary", help="Measure type (default: binary)")
        la.add_argument("--target", type=float, help="Weekly target (e.g. 15 for numeric, 4 for frequency)")
        la.add_argument("--frequency", type=int, help="Target days/week for frequency type (1-7)")
        la.add_argument("--target-val", type=float, help="Weekly target amount for numeric type")
        la.add_argument("--unit", default="units", help="Unit of measurement for numeric type (e.g. hrs, problems)")
        
        le = ls.add_parser("edit", help="Edit a Lead Measure")
        le.add_argument("id", type=int)
        le.add_argument("--desc")
        le.add_argument("--lead", "--trigger", dest="trigger", help="New If/Then implementation intention (Lead Action)")
        le.add_argument("--type", choices=["binary", "frequency", "numeric"])
        le.add_argument("--target", type=float)
        le.add_argument("--frequency", type=int)
        le.add_argument("--target-val", type=float)
        le.add_argument("--unit")
        
        ld = ls.add_parser("delete", help="Delete a Lead Measure")
        ld.add_argument("id", type=int)
        
        ll = ls.add_parser("list", help="List all Lead Measures")
        ll.add_argument("-a", "--all", action="store_true", help="Show all Lead Measures")

        # Commitment management (Discipline 4)
        p_commit = sub.add_parser("commit", help="Manage weekly high-leverage commitments")
        cs = p_commit.add_subparsers(dest="subcommand", required=True)

        ca = cs.add_parser("add", help="Add a weekly commitment")
        ca.add_argument("title", help="Commitment description")
        ca.add_argument("--wig-id", type=int, help="Optional WIG ID to link")

        cl = cs.add_parser("list", help="List weekly commitments")
        cl.add_argument("--status", choices=["pending", "completed", "dropped", "all"], default="pending")
        cl.add_argument("-a", "--all", action="store_true", help="Show all commitments (overrides status)")
        cl.add_argument("--wig-id", type=int, help="Filter by WIG ID")

        cd = cs.add_parser("done", help="Mark a commitment as completed")
        cd.add_argument("id", type=int)

        cdr = cs.add_parser("drop", help="Mark a commitment as dropped")
        cdr.add_argument("id", type=int)

        cdel = cs.add_parser("delete", help="Delete a commitment")
        cdel.add_argument("id", type=int)

        args = parser.parse_args()

        # ── Auth Gate ─────────────────────────────────────────────────────
        if args.command == "init-sec":
            cmd_init_sec(args)
            return
        elif args.command == "import-key":
            cmd_import_key(args)
            return

        authenticate()

        if not os.path.exists(DB_PATH):
            database.init_db()

        # ── Dispatch ──────────────────────────────────────────────────────
        dispatch = {
            "init": cmd_init,
            "export-key": cmd_export_key,
            "log": cmd_log,
            "log-delete": cmd_log_delete,
            "board": cmd_board,
            "review": cmd_review,
            "status": cmd_status,
            "share": cmd_share,
        }

        if args.command in dispatch:
            dispatch[args.command](args)
        elif args.command == "wig":
            {"add": cmd_wig_add, "edit": cmd_wig_edit, "delete": cmd_wig_delete, 
             "list": cmd_wig_list, "status": cmd_wig_status, "progress": cmd_wig_progress}[args.subcommand](args)
        elif args.command == "lead":
            {"add": cmd_lead_add, "edit": cmd_lead_edit, "delete": cmd_lead_delete, 
             "list": cmd_lead_list}[args.subcommand](args)
        elif args.command == "commit":
            {"add": cmd_commit_add, "list": cmd_commit_list, "done": cmd_commit_done,
             "drop": cmd_commit_drop, "delete": cmd_commit_delete}[args.subcommand](args)

    except (KeyboardInterrupt, EOFError):
        print("\n  [--] Interrupted.")
        sys.exit(0)

if __name__ == "__main__":
    main()

