# Epoch

**Silent. Secure. Ruthlessly efficient.**

Epoch is a local, encrypted, terminal-first execution engine that eliminates decision fatigue and forces measurable progress on your highest-leverage projects.

Built on the **4 Disciplines of Execution (4DX)** and behavioral psychology — not another to-do app.

> 📖 **[Full CLI & Commands Guide →](documentation.md)**

---

## Why Epoch?

| Problem | Epoch's Fix |
|---------|-------------|
| Too many goals, nothing ships | **Goal Shielding** — max 2 active goals enforced at database level |
| Vague intentions like "work on my project" | **Implementation Intentions** — forced `If/Then` conditional lead measures |
| Dopamine-chasing dashboards | **Monochromatic Scoreboard** — zero visual noise, pure signal |
| Forgetting what went wrong | **Accountability Cadence** — mandatory weekly retrospective, permanently logged |
| Data on someone else's server | **Aegis Protocol** — AES-256 encrypted, stored locally, zero cloud |

---

## Installation & Setup

### Install directly from GitHub
```bash
pip install git+https://github.com/jashndx/Epoch.git
```

### Initialize Database & Security
```bash
# 1. Initialize local state database
epoch init

# 2. Activate Aegis Protocol (AES-256 encryption + OS Keychain)
epoch init-sec
```

All state is stored locally in `~/.epoch/`. No accounts. No cloud. No telemetry.

---

## 2-Minute Workflow

### 1. Set a Goal (WIG)
```bash
epoch wig add \
  --title "Ship analytics engine" \
  --baseline "No data tracking" \
  --target "Real-time pipeline, sub-10ms response" \
  --deadline "30-09-2026"
```

### 2. Create a Lead Measure
```bash
epoch lead add \
  --wig-id 1 \
  --desc "Algorithm Optimization" \
  --lead "If I finish my morning standup, then I will immediately write optimization code for 45 minutes."
```

### 3. Log Daily (< 5 seconds)
```bash
epoch log
```
> Press `Enter` = Yes. Type `n` = No. That's it.

### 4. Check Your Scoreboard
```bash
epoch board
```
```
==============================================================
  E P O C H                              16-08-2026  SAT
==============================================================
  STATUS: WINNING  |  STREAK: 5 DAYS
--------------------------------------------------------------

  Ship analytics engine
  [lagging metrics shielded]

  LEAD: If I finish my morning standup, then I will immediately
        write optimization code for 45 minutes.
  [██████░]   85.7%  (6/7 days)  today: DONE

--------------------------------------------------------------
  WEEKLY WIN-RATE: 85.7%
==============================================================
```

### 5. Weekly Retrospective
```bash
epoch review
```
> Calculates your win-rate and asks two questions. Responses are permanently appended to `accountability_ledger.md`.

---

## Commands Reference

### Core Workflow

| Command | Description |
|---------|-------------|
| `epoch init` | Initialize database |
| `epoch log [-d DD-MM-YYYY]` | Log daily execution (optional date override) |
| `epoch board [-l]` | Scoreboard with streaks & Goal Shielding (`-l` to show pace & lag metrics) |
| `epoch status [--json]` | Compact snapshot: win-rate, streak, today's tally, pending commitments (`--json` for scripting/CI) |
| `epoch review` | Weekly 3-step 4DX WIG session → appended to accountability ledger |
| `epoch share [-m MENTOR] [--raw] [--no-retro]` | Generate a weekly summary report for mentors, professors, or peers (`--raw` for pure Markdown) |

### Goal Management (WIGs)

| Command | Description |
|---------|-------------|
| `epoch wig add --title --baseline --target --deadline` | Create a goal (max 2 active) |
| `epoch wig list [--status active\|completed\|dropped\|archived\|all] [-a]` | List goals (default: active only) |
| `epoch wig progress <id> <current_val>` | Update current progress metric (e.g. `45%`, `12`) |
| `epoch wig edit <id> [--title] [--baseline] [--target] [--deadline]` | Edit a goal |
| `epoch wig status <id> <active\|completed\|dropped\|archived>` | Update goal status |
| `epoch wig delete <id>` | Delete a goal (with confirmation) |

### Lead Measures (Daily, Frequency & Numeric Habits)

| Command | Description |
|---------|-------------|
| `epoch lead add --wig-id <id> --desc "X" --lead "If..then.." [--type binary\|frequency\|numeric] [--target <val>] [--frequency <1-7>] [--target-val <val>] [--unit <unit>]` | Add a lead measure (daily, frequency-based, or numeric) |
| `epoch lead list [-a]` | List lead measures with types and targets (default: active goals only) |
| `epoch lead edit <id> [--desc] [--lead] [--type] [--target] [--frequency] [--target-val] [--unit]` | Edit a lead measure |
| `epoch lead delete <id>` | Delete a lead measure (with confirmation) |

### Weekly Commitments (Discipline 4: WIG Session)

| Command | Description |
|---------|-------------|
| `epoch commit add "<title>" [--wig-id <id>]` | Add a high-leverage weekly commitment |
| `epoch commit list [--status pending\|completed\|dropped\|all] [-a]` | List commitments (default: pending only) |
| `epoch commit done <id>` | Mark commitment as completed |
| `epoch commit drop <id>` | Mark commitment as dropped |
| `epoch commit delete <id>` | Delete a commitment (with confirmation) |

### Security (Aegis Protocol)

| Command | Description |
|---------|-------------|
| `epoch init-sec` | Activate AES-256 encryption + OS keychain |
| `epoch export-key` | Export encryption key for backup |
| `epoch import-key <hex>` | Import key on a new machine (disaster recovery) |

### Data & Utilities

| Command | Description |
|---------|-------------|
| `epoch log-delete --date DD-MM-YYYY --lead-id <id>` | Delete a log entry |
| `epoch --version` | Show version |

---

## How It Works (The Psychology)

### 1. Goal Shielding
> *Cognitive science*: Automatic inhibition of alternative goals to protect the primary objective.

You are restricted to **2 active goals**. Attempting a 3rd is blocked at the database level. Complete or drop one first.

### 2. Implementation Intentions
> *Behavioral psychology*: Conditional `If/Then` planning doubles follow-through rates vs. vague intentions.

Every lead measure must be an explicit actionable behavior: *"If X happens, then I immediately do Y."*

### 3. Monochromatic Scoreboard
The board is deliberately stripped of color and visual noise. On weekdays (Mon–Sat), lagging outcome metrics are **hidden** so you stay focused on daily inputs, not obsessing over outcomes.

### 4. Accountability Cadence
Weekly `epoch review` forces you to answer:
1. *What broke the system this week?*
2. *What is the specific adjustment for next week?*

Responses are permanently appended to `accountability_ledger.md` — no editing, no deleting.

---

## Security: Aegis Protocol

| Feature | Detail |
|---------|--------|
| **Encryption** | AES-256 page-level via SQLCipher 4 |
| **Key Storage** | OS native keychain (Windows Credential Manager / macOS Keychain) |
| **Auth** | Silent biometric/native authentication — zero passwords in daily use |
| **Recovery** | `epoch export-key` → save to password manager. `epoch import-key` to restore on new machine. |
| **Failsafe** | Missing key = red `Access Denied` + immediate exit |

---

## Database Schema

```sql
CREATE TABLE wigs (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    title           TEXT NOT NULL,
    baseline_metric TEXT NOT NULL,
    target_metric   TEXT NOT NULL,
    current_metric  TEXT,
    deadline        TEXT NOT NULL,
    status          TEXT NOT NULL CHECK(status IN ('active','completed','dropped','archived')),
    created_at      TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE lead_measures (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    wig_id              INTEGER NOT NULL,
    description         TEXT NOT NULL,
    if_then_trigger     TEXT NOT NULL,
    daily_binary_target INTEGER DEFAULT 1,
    lead_type           TEXT NOT NULL DEFAULT 'binary' CHECK(lead_type IN ('binary','frequency','numeric')),
    target_frequency    INTEGER DEFAULT 7,
    target_value        REAL DEFAULT 1.0,
    unit                TEXT,
    created_at          TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    FOREIGN KEY(wig_id) REFERENCES wigs(id) ON DELETE CASCADE
);

CREATE TABLE logs (
    date            TEXT NOT NULL,
    lead_measure_id INTEGER NOT NULL,
    binary_success  INTEGER NOT NULL CHECK(binary_success IN (0, 1)),
    value           REAL DEFAULT 1.0,
    PRIMARY KEY (date, lead_measure_id),
    FOREIGN KEY(lead_measure_id) REFERENCES lead_measures(id) ON DELETE CASCADE
);

CREATE TABLE commitments (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    wig_id       INTEGER,
    title        TEXT NOT NULL,
    status       TEXT NOT NULL CHECK(status IN ('pending','completed','dropped')),
    created_at   TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    completed_at TEXT,
    FOREIGN KEY(wig_id) REFERENCES wigs(id) ON DELETE SET NULL
);
```

---

## Architecture

```
~/.epoch/
├── execution_state.db          # AES-256 encrypted state database
├── execution_state.db.bak      # Pre-encryption backup
├── accountability_ledger.md    # Permanent weekly retrospective log
└── .aegis                      # Encryption status marker
```

```
epoch/
├── pyproject.toml   Package build specification
├── epoch.py         CLI entry point wrapper
├── execute.py       Auth gate, CLI parser, output formatter
├── database.py      SQLCipher connection, queries, CRUD, migrations
├── security.py      AES-256 keygen, OS keychain, Aegis protocol
└── config.py        Paths, constants, constraints
```


### Requirements
- Python ≥ 3.10
- `sqlcipher3-wheels` — AES-256 database encryption
- `keyring` — OS credential vault connector
- *(dev)* `pip install -e ".[dev]"` for the test suite (`pytest`)

---

## License

MIT

---

## Disclaimer & Attribution

Epoch is an independent open-source project inspired by the methodology outlined in *The 4 Disciplines of Execution* (4DX) by Chris McChesney, Sean Covey, and Jim Huling. Epoch is not affiliated with, sponsored by, or endorsed by FranklinCovey Co. All trademarks belong to their respective owners.

---

## Acknowledgments

Developed using Google Antigravity (powered by Gemini) as an AI pair-programming assistant.

