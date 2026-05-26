# Epoch

**Silent. Secure. Ruthlessly efficient.**

Epoch is a local, encrypted, high-throughput execution environment designed to eliminate decision fatigue and force measurable progress on your highest-leverage engineering and data science projects.

By treating daily habits like a production pipeline, Epoch removes willpower from the equation entirely. It relies on hardcoded behavioral psychology, AES-256 local encryption, and strict database constraints to keep you focused.

> 📖 **[Detailed End-User CLI & Commands Documentation Guide](documentation.md)**

---

## Table of Contents

- [Philosophy & Mechanics](#philosophy--mechanics)
- [Installation & Setup](#installation--setup)
- [Global Command Configuration (Shell Alias)](#global-command-configuration-shell-alias)
- [Quickstart Workflow Guide](#quickstart-workflow-guide)
- [Commands Reference](#commands-reference)
- [Aegis Security Protocol](#aegis-security-protocol)
- [Database Schema](#database-schema)
- [Design Architecture](#design-architecture)
- [Full End-User Documentation](documentation.md)

---

## Philosophy & Mechanics

Epoch is built around the core principles of the **4 Disciplines of Execution (4DX)** and behavioral psychology:

### 1. Goal Shielding (Focus Limit)
In cognitive science, **Goal Shielding** is the automatic inhibition of alternative goals to protect the primary objective. Epoch enforces this at the database level:
- You are restricted to a maximum of **2 active Wildly Important Goals (WIGs)** at any time.
- Attempting to add a 3rd active goal will be blocked by database state validation.
- You must complete or archive an existing WIG to free up a slot, preventing scope creep and fragmentation.

### 2. Implementation Intentions (Conditional Triggers)
Vague intentions like *"Work on my project"* fail. Epoch demands **Implementation Intentions** — conditional `If/Then` statements that anchor execution to daily cues:
- Instead of checking off tasks, you verify your conditional link: 
  > *"If X occurs, then I will immediately execute Y."*
- This trains a deterministic execution pattern in your daily routine.

### 3. Monochromatic Scoreboard
To eliminate visual noise and distraction, the scoreboard (`epoch board`) is completely monochromatic. 
- It tracks weekly win-rate using clean progress bars (`[████░░.]`).
- **Goal Shielding** is active Mon-Sat, hiding lagging outcome metrics to keep you strictly focused on day-to-day execution.

### 4. Accountability Cadence
Hyperbolic discounting makes us choose immediate comfort over long-term gains. Epoch counters this with a mandatory weekly retrospective (`epoch review`) that asks two questions:
1. *What broke the execution pipeline this week?*
2. *What is the specific adjustment for next week?*
Your responses are appended permanently to `accountability_ledger.md`.

---

## Installation & Setup

### Prerequisites
- Python 3.10+
- `pip` package manager

### Option A: Install from PyPI (Production Release)
If published to PyPI, you can install the package directly:
```bash
pip install epoch-engine
```

### Option B: Install from Local Source (Development Mode)
If installing from this source directory, you can build and install it locally using pip:
```bash
# From the root of the project directory
pip install .
```
This automatically registers the global `epoch` command-line executable, so you do **not** need to manually configure aliases or profile scripts.

### Initialization & Aegis Security Setup
Once installed, run these commands to configure your environment:
```bash
# 1. Initialize the database (creates schema in ~/.epoch/)
epoch init

# 2. Activate Aegis Security (AES-256 database encryption at rest)
epoch init-sec
```
Once activated, the tool will silently authenticate your sessions using your local machine's native secure vault (e.g., Windows Credential Manager or macOS Keychain). All database and state files are securely persisted in your user home directory: `~/.epoch/` (`C:\Users\Name\.epoch\`).

---

## Quickstart Workflow Guide

Follow this walkthrough to configure and log your first execution cycle:

### Step 1: Define a Goal (WIG)
Add your first active Wildly Important Goal:
```bash
epoch wig add \
  --title "Ship core analytics engine" \
  --baseline "No data tracking" \
  --target "Real-time pipeline with sub-10ms response" \
  --deadline "2026-06-30"
```

### Step 2: Establish Your Conditional Trigger
Create a Lead Measure anchored to a daily trigger (use the `id` returned from the WIG setup, typically `1`):
```bash
epoch lead add \
  --wig-id 1 \
  --desc "Algorithm Optimization" \
  --trigger "If I finish my morning standup, then I will immediately write optimization code for 45 minutes."
```

### Step 3: Record Daily Progress
At the end of your trigger block, update your log:
```bash
epoch log
```
The CLI will display your active triggers. Press `Enter` to confirm success (defaults to Yes/`Y`), or type `n` if you missed it.

### Step 4: Review Your Pipeline
Check your current execution scoreboard:
```bash
epoch board
```
At the end of the week, close the loop by running:
```bash
epoch review
```

---

## Commands Reference

| Command | Action / Arguments | Description |
|---|---|---|
| `epoch init` | None | Initial database setup. |
| `epoch init-sec` | None | Activates AES-256 encryption. |
| `epoch log` | `[-d YYYY-MM-DD]` | Records lead measure completion (optional date override). |
| `epoch board` | `[-l]` | Monochromatic weekly scoreboard (optional `-l` to show shielded metrics). |
| `epoch review` | None | Appends weekly retrospective to accountability ledger. |
| `epoch wig add` | `--title --baseline --target --deadline` | Creates a new WIG. Enforces a maximum of 2 active. |
| `epoch wig list` | None | Displays all goals and their current status. |
| `epoch wig status` | `<id> <active\|completed\|archived>` | Updates WIG status. |
| `epoch lead add` | `--wig-id --desc --trigger` | Creates an If/Then habit trigger linked to a WIG. |
| `epoch lead list` | None | Lists all configured Lead Measures grouped by WIG. |
| `epoch export-key` | None | Safely outputs key to back up to your password manager. |

---

## Aegis Security Protocol

Epoch is built to keep your personal data strictly private while requiring zero manual passwords during daily use.

- **Data at Rest Encryption**: Database file `execution_state.db` is encrypted with page-level AES-256 using SQLCipher 4. Plain SQLite viewers cannot read it.
- **Keychain Integration**: When initialized, a cryptographically random key is saved to your native OS Credential Vault (via Python `keyring`). 
- **Failsafe**: If keychain authentication fails (e.g. key deleted or access denied), Epoch immediately prints `Access Denied: Unrecognized User` to stderr and exits (exit code 1).
- **Key Recovery**: If your keychain is ever wiped, your data is unrecoverable without your backup key. Run `epoch export-key` after setup to copy your key to safe cold storage.

---

## Database Schema

```sql
CREATE TABLE wigs (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    title             TEXT NOT NULL,
    baseline_metric   TEXT NOT NULL,
    target_metric     TEXT NOT NULL,
    deadline          TEXT NOT NULL,
    status            TEXT NOT NULL CHECK(status IN ('active', 'completed', 'archived'))
);

CREATE TABLE lead_measures (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    wig_id              INTEGER NOT NULL,
    description         TEXT NOT NULL,
    if_then_trigger     TEXT NOT NULL,
    daily_binary_target INTEGER DEFAULT 1,
    FOREIGN KEY(wig_id) REFERENCES wigs(id) ON DELETE CASCADE
);

CREATE TABLE logs (
    date              TEXT NOT NULL,
    lead_measure_id   INTEGER NOT NULL,
    binary_success    INTEGER NOT NULL CHECK(binary_success IN (0, 1)),
    PRIMARY KEY (date, lead_measure_id),
    FOREIGN KEY(lead_measure_id) REFERENCES lead_measures(id) ON DELETE CASCADE
);
```

---

## State & Code Architecture

### User State Directory (`~/.epoch/` or `C:\Users\Name\.epoch\`)
```
~/.epoch/
├── execution_state.db          # AES-256 encrypted state database
├── execution_state.db.bak      # Pre-encryption database backup
├── accountability_ledger.md    # Permanent weekly retrospective log
└── .aegis                      # Aegis encryption status flag
```

### Python Package Source Code
```
epoch/
├── pyproject.toml   Python package build specification.
├── epoch.py         CLI entry point wrapper.
├── execute.py       Auth gate check, CLI core parser, and output formatter.
├── database.py      SQLCipher connection handling and queries.
├── security.py      AES-256 key generator and OS native keychain connector.
└── config.py        Config mapping state files to ~/.epoch/ path.
```
