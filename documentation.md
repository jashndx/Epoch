# Epoch — End-User Documentation

Complete guide to every command in the Epoch execution engine. Read the [README](README.md) first for a 2-minute overview.

---

## Table of Contents

1. [Goal Management (WIGs)](#1-goal-management-wigs)
2. [Lead Measures (Habits & Actions)](#2-lead-measures-habits--actions)
3. [Daily Execution & Tracking](#3-daily-execution--tracking)
4. [Weekly Commitments & The WIG Session](#4-weekly-commitments--the-wig-session)
5. [Weekly Calibration (The 4DX WIG Session)](#5-weekly-calibration-the-4dx-wig-session)
6. [Security & Infrastructure (Aegis Protocol)](#6-security--infrastructure-aegis-protocol)
7. [Data Management, Backups & Resetting](#7-data-management-backups--resetting)

---

## 1. Goal Management (WIGs)

The system restricts you to a maximum of **2 active Wildly Important Goals** at any time. This is enforced at the database level — you cannot bypass it.

### `epoch wig add`

Creates a new goal.

**Arguments:**
| Flag | Required | Description |
|------|----------|-------------|
| `--title` | Yes | Name of the project |
| `--baseline` | Yes | Where you are starting from |
| `--target` | Yes | Specific, measurable outcome |
| `--deadline` | Yes | Target date in `DD-MM-YYYY` format |
| `--status` | No | Initial status (default: `active`) |

**Validation:**
- Title, baseline, and target cannot be empty or whitespace-only
- Deadline must be valid `DD-MM-YYYY` format
- Past deadlines trigger a warning but are allowed
- If 2 WIGs are already active, the system blocks creation

**Example:**
```bash
epoch wig add \
  --title "TerraCool System" \
  --baseline "Prototype phase" \
  --target "Finalize hybrid design at ₹2,500 device cost" \
  --deadline "15-09-2026"
```

---

### `epoch wig list`

Lists your goals. **Defaults to active goals only** so completed/dropped projects don't clutter your view.

**Options:**
| Flag | Description |
|------|-------------|
| `--status active\|completed\|dropped\|archived\|all` | Filter by status (default: `active`) |
| `-a` / `--all` | Shortcut for `--status all` |

**Examples:**
```bash
# Show only active goals (default)
epoch wig list

# Show everything
epoch wig list --all

# Show only completed goals
epoch wig list --status completed
```

---

### `epoch wig edit`

Update fields on an existing goal. Only provided fields are changed.

**Arguments:**
| Flag | Required | Description |
|------|----------|-------------|
| `<id>` | Yes | WIG ID (positional) |
| `--title` | No | New title |
| `--baseline` | No | New baseline metric |
| `--target` | No | New target metric |
| `--deadline` | No | New deadline (`DD-MM-YYYY`) |

**Example:**
```bash
epoch wig edit 1 --deadline "01-10-2026" --target "Sub-5ms response"
```

---

### `epoch wig progress`

Update your current standing/metric between your baseline and target (e.g. from 21% to 45%). Used by the Velocity & Pace Engine to compute real-time progress vs timeline trajectory.

**Arguments:**
| Parameter | Required | Description |
|-----------|----------|-------------|
| `<id>` | Yes | WIG ID |
| `<value>` | Yes | Current value (e.g. `45%`, `12 problems`, `750 users`) |

**Example:**
```bash
epoch wig progress 2 "45%"
```

---

### `epoch wig status`

Change the lifecycle status of a goal. Completing or dropping a goal frees up an active slot for a new one.

**Arguments:**
- `<id>` — WIG ID
- `<status>` — One of: `active`, `completed`, `dropped`, `archived`

**Example:**
```bash
epoch wig status 1 completed
epoch wig status 2 dropped
```

---

### `epoch wig delete`

Permanently deletes a goal and all its associated lead measures and logs. **Requires confirmation.**

**Example:**
```bash
epoch wig delete 1
# Delete WIG 'TerraCool System' and all its leads/logs? [y/N]:
```

---

## 2. Lead Measures (Habits & Actions)

Lead measures bridge intention and action. They are formatted as conditional **If/Then** implementation intentions to eliminate friction when executing.

**Constraints:**
- Can only be added to **active** WIGs (not completed/dropped/archived)
- Maximum **10 lead measures per WIG**

Epoch supports **3 flexible Lead Measure types**:
1. **`binary` (Daily Habit - Default)**: Standard daily binary execution (7 days/week).
2. **`frequency` (X days per week)**: For habits performed e.g. 3 or 4 days a week. You achieve 100% win-rate when you hit your weekly target days without being penalized for resting on other days.
3. **`numeric` (Quantitative Target per week)**: For cumulative numerical targets (e.g. 15 problems/wk, 10 hours/wk).

### `epoch lead add`

Binds a new lead measure to an existing active WIG.

**Arguments:**
| Flag | Required | Default | Description |
|------|----------|---------|-------------|
| `--wig-id` | Yes | - | ID of the active WIG |
| `--desc` | Yes | - | Short label for the terminal UI |
| `--lead` / `--trigger` | Yes | - | The If/Then conditional action/behavior |
| `--type` | No | `binary` | One of `binary`, `frequency`, `numeric` |
| `--frequency` | No | `7` | Target days/week for frequency type (1–7) |
| `--target-val` | No | `1.0` | Target amount/week for numeric type |
| `--unit` | No | `units` | Unit label for numeric type (e.g. `problems`, `hrs`, `pages`) |

**Examples:**
```bash
# 1. Daily Binary Habit
epoch lead add \
  --wig-id 1 \
  --desc "Model Optimization" \
  --lead "If I complete my daily standup, then I will spend 30 mins tuning models."

# 2. Frequency Habit (4 days a week)
epoch lead add \
  --wig-id 1 \
  --desc "Gym Strength Training" \
  --lead "If 6 PM on workout days, then go to gym" \
  --type frequency \
  --frequency 4

# 3. Numeric Cumulative Habit (15 problems a week)
epoch lead add \
  --wig-id 2 \
  --desc "LeetCode Practice" \
  --lead "If evening 8 PM, then solve problems" \
  --type numeric \
  --target-val 15 \
  --unit "problems"
```

---

### `epoch lead list`

Lists your lead measures with their types, weekly targets, and linked WIGs. **Defaults to active WIGs only.**

**Options:**
| Flag | Description |
|------|-------------|
| `-a` / `--all` | Show lead measures from all WIGs (including completed/dropped) |

**Example:**
```bash
# Active WIG lead measures only
epoch lead list

# Everything
epoch lead list --all
```

---

### `epoch lead edit`

Update a lead measure's description, lead action, type, frequency, target value, or unit.

**Arguments:**
| Flag | Required | Description |
|------|----------|-------------|
| `<id>` | Yes | Lead measure ID (positional) |
| `--desc` | No | New description |
| `--lead` / `--trigger` | No | New If/Then lead action |
| `--type` | No | New measure type (`binary`, `frequency`, `numeric`) |
| `--target` | No | Weekly target shortcut (routes to frequency for `--type frequency`, otherwise to target value) |
| `--frequency` | No | New target days/week |
| `--target-val` | No | New weekly target amount |
| `--unit` | No | New measurement unit |

**Example:**
```bash
epoch lead edit 3 --target-val 20 --desc "Advanced LeetCode Problems"
```

---

### `epoch lead delete`

Permanently deletes a lead measure and all its logs. **Requires confirmation.**

```bash
epoch lead delete 3
# Delete Lead Measure 3 and all its logs? [y/N]:
```

---

## 3. Daily Execution & Tracking

These are the commands you use in your sub-5-second daily workflow.

### `epoch log`

Starts the logging sequence. The terminal loops through your active lead measures and asks if you executed each one.

**Options:**
| Flag | Description |
|------|-------------|
| `-d DD-MM-YYYY` | Back-log a missed entry for a previous day |

**Input Flow:**
- Press `Enter` or `Y` → logged as success
- Type `n` → logged as failure
- Invalid input → hint shown after 3 attempts
- Already logged for this date → prompted to overwrite or skip

**Safeguards:**
- Future dates are blocked
- Ctrl+C exits cleanly (no traceback)

**Example:**
```bash
epoch log
epoch log --date 10-08-2026
```

---

### `epoch log-delete`

Remove an accidental log entry.

**Arguments:**
| Flag | Required | Description |
|------|----------|-------------|
| `--date` | Yes | Date of the log (`DD-MM-YYYY`) |
| `--lead-id` | Yes | Lead measure ID |

**Example:**
```bash
epoch log-delete --date 14-08-2026 --lead-id 2
```

---

### `epoch board`

Renders your monochromatic scoreboard with consecutive execution streaks, rolling 7-day ASCII progress bars, and active weekly commitments.

```
==============================================================
  E P O C H                                  21-08-2026  FRI
==============================================================
  STATUS: WINNING  |  STREAK: 5 DAYS
--------------------------------------------------------------

  Complete striver sheet
  21%  -->  [current: 45%]  -->  100%  |  31-12-2026 (132d left)
  PACE: AHEAD OF PACE (30.4% progress vs 5.0% time elapsed)

  LEAD: If free time solve 2 DSA problems
  [..░█░░█]   28.6%  (2/7 days)  today: DONE
```

**Goal Shielding:** Mon–Sat, the board hides your long-term target metrics so you stay focused on daily inputs. Use `-l` to override and reveal current standing, days remaining, and real-time pace.

**Options:**
| Flag | Description |
|------|-------------|
| `-l` / `--show-lagging` | Show lagging metrics & Pace Engine even on weekdays |

---

## 4. Weekly Commitments & The WIG Session

In 4DX, **Lead Measures** are your daily repetitive habits, while **Weekly Commitments** are 1–3 specific, high-leverage actions you take each week to clear roadblocks or move your WIG forward.

### `epoch commit add`

Creates a new weekly commitment.

**Arguments:**
| Argument / Flag | Required | Description |
|-----------------|----------|-------------|
| `<title>` | Yes | Description of the action (positional) |
| `--wig-id` | No | Optional WIG ID to link this commitment to |

**Example:**
```bash
epoch commit add "Draft architecture RFC" --wig-id 1
```

---

### `epoch commit list`

Lists your commitments. **Defaults to pending commitments only.**

**Options:**
| Flag | Description |
|------|-------------|
| `--status pending\|completed\|dropped\|all` | Filter by status (default: `pending`) |
| `-a` / `--all` | Shortcut for `--status all` |
| `--wig-id <id>` | Filter by linked WIG ID |

**Example:**
```bash
# List active pending commitments
epoch commit list

# List all past and present commitments
epoch commit list --all
```

---

### `epoch commit done`

Marks a commitment as completed.

```bash
epoch commit done 1
```

---

### `epoch commit drop`

Marks a commitment as dropped (e.g. no longer relevant).

```bash
epoch commit drop 2
```

---

### `epoch commit delete`

Permanently deletes a commitment. **Requires confirmation.**

```bash
epoch commit delete 2
```

---

## 5. Weekly Calibration (The 4DX WIG Session) & Peer Sharing

### `epoch review`

Runs your full 3-step 4DX Weekly WIG Session:

1. **Step 1 (Accountability)**: Loops through all pending commitments from the previous week and prompts you to mark them as completed, kept pending, or dropped.
2. **Step 2 (Scoreboard & Friction)**: Calculates your rolling 7-day win-rate across all active Lead Measures and prompts for retrospective reflection:
   - *What broke the system this week?*
   - *What is the specific adjustment for next week?*
3. **Step 3 (Next Week's Commitments)**: Prompts you to set 1–3 high-impact commitments for the upcoming week and automatically saves them.

Your retrospective answers, win-rate, and new commitments are permanently appended to `~/.epoch/accountability_ledger.md`.

---

### `epoch share`

Generates a structured weekly execution summary tailored for campus mentors, professors, research advisors, or study groups. It aggregates active WIGs, lead measure habit consistency, completed/pending deliverables, and recent retrospective insights.

```bash
epoch share [-m MENTOR] [--raw] [--no-retro]
```

**Arguments:**
| Flag | Description |
|------|-------------|
| `-m`, `--mentor <name>` | Adds mentor/professor attribution to the report header (e.g. `-m "Prof. Miller"`) |
| `--raw`, `--md` | Outputs pure GitHub-Flavored Markdown without decorative borders (ideal for Notion, Canvas, Slack, Discord, or email) |
| `--no-retro` | Excludes the weekly retrospective section |

**Example 1: Terminal View (Default)**
```bash
epoch share -m "Dr. Sharma"
```
```
==============================================================
                   WEEKLY EXECUTION REPORT                    
==============================================================
  Period: 15-08-2026 to 21-08-2026 (FRI)
  Weekly Win-Rate: 85.7%  |  Streak: 5 Days
  Prepared for: Dr. Sharma
--------------------------------------------------------------
  WILDLY IMPORTANT GOALS:

    Complete striver sheet
    21%  -->  [current: 45%]  -->  100%  |  31-12-2026 (132d left)
    PACE: AHEAD OF PACE (30.4% progress vs 5.0% time elapsed)

--------------------------------------------------------------
  LEAD MEASURE EXECUTION:
    - DSA: 85.7% (6/7 days)
    - LeetCode Problems: 100.0% (15.0/15.0 problems)
    - Mock Interview: 66.7% (2/3 target days)

--------------------------------------------------------------
  DELIVERABLES & COMMITMENTS:
    [x] Solve 2 sheets [Complete striver sheet]
    [ ] Complete Graph module [Complete striver sheet]

--------------------------------------------------------------
  RETROSPECTIVE & ADJUSTMENTS:
    - Friction: Distraction during evening study block.
    - Adjustment: Establish phone-free study window from 8 PM to 10 PM.
==============================================================
```

**Example 2: Pure Markdown View (Copy-Paste / Piping)**
```bash
epoch share --raw -m "Prof. Miller"
```
```markdown
# WEEKLY EXECUTION REPORT
**Period**: 15-08-2026 to 21-08-2026 (FRI) | **Streak**: 5 Days | **Win-Rate**: 85.7%
**Prepared for**: Prof. Miller

---

### Wildly Important Goals
- **Complete striver sheet**: 21% -> [current: 45%] -> 100% | Deadline: 31-12-2026 (132d left)
  - Pace: **AHEAD OF PACE** (30.4% progress vs 5.0% time elapsed)

---

### Habit & Lead Measure Execution
- **DSA**: 85.7% (6/7 days)
- **LeetCode Problems**: 100.0% (15.0/15.0 problems)
- **Mock Interview**: 66.7% (2/3 target days)

---

### Deliverables & Commitments
- [x] Solve 2 sheets [Complete striver sheet]
- [ ] Complete Graph module [Complete striver sheet]

---

### Retrospective & Adjustments
- **Friction / Obstacle**: Distraction during evening study block.
- **Actionable Adjustment**: Establish phone-free study window from 8 PM to 10 PM.
```

---

## 6. Security & Infrastructure (Aegis Protocol)

Epoch ensures your data never leaks and never requires a manual password during daily use.

### `epoch init`

Creates the base database and tables in `~/.epoch/`. Run once on a fresh machine.

### `epoch init-sec`

Upgrades the database to AES-256 encryption using SQLCipher:
1. Generates a 256-bit cryptographic key
2. Stores it in your OS native keychain
3. Migrates existing data to the encrypted database
4. Activates the auth gate

Once activated, all commands silently authenticate through your OS keychain.

### `epoch export-key`

Outputs your raw encryption key to the terminal. **Critical failsafe.** If you wipe your machine or reinstall your OS, the keychain is deleted. Without this key backed up, your database is **permanently unrecoverable**.

```bash
epoch export-key
# Store the output in a password manager immediately.
```

### `epoch import-key`

Restores your encryption key on a new machine. Use this when migrating to a new laptop or after an OS reinstall.

**Steps:**
1. Copy your `~/.epoch/execution_state.db` to the new machine
2. Run `epoch import-key <your-64-char-hex-key>`
3. The system validates the key, stores it in the OS keychain, and activates Aegis

```bash
epoch import-key a1b2c3d4e5f6...your64charhexkey
```

### `epoch --version`

Displays the current version of Epoch.

```bash
epoch --version
# epoch 0.5.0
```

---

## 7. Data Management, Backups & Resetting

### `epoch log-delete`

Deletes a specific log entry if you made an accidental entry.

**Arguments:**
| Flag | Required | Description |
|------|----------|-------------|
| `--date` | Yes | Date of the entry in `DD-MM-YYYY` |
| `--lead-id` | Yes | Lead measure ID |

**Example:**
```bash
epoch log-delete --date 20-08-2026 --lead-id 2
```

---

### How to Back Up Epoch

All data and retrospectives are stored in `~/.epoch/` (`C:\Users\<User>\.epoch` on Windows).

1. **Encrypted Database**: `~/.epoch/execution_state.db`
2. **Weekly Retrospective Ledger**: `~/.epoch/accountability_ledger.md`
3. **Encryption Key**: Run `epoch export-key` and save the hex key in a password manager.

---

### How to Reset Epoch

#### Option A: Full Hard Reset (Complete Clean Slate)
Wipes all goals, leads, logs, commitments, retrospectives, and encryption markers.

**Windows (PowerShell):**
```powershell
Remove-Item -Recurse -Force ~/.epoch
epoch init
epoch init-sec   # (optional: re-activate Aegis encryption)
```

**macOS / Linux:**
```bash
rm -rf ~/.epoch
epoch init
epoch init-sec   # (optional: re-activate Aegis encryption)
```

#### Option B: Data-Only Reset (Keep Retrospective Notes)
Clears goals and habits while preserving `accountability_ledger.md`.

**Windows (PowerShell):**
```powershell
Remove-Item ~/.epoch/execution_state.db* -Force
epoch init
```

**macOS / Linux:**
```bash
rm ~/.epoch/execution_state.db*
epoch init
```
