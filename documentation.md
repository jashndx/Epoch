# Epoch — End-User Documentation

Complete guide to every command in the Epoch execution engine. Read the [README](README.md) first for a 2-minute overview.

---

## Table of Contents

1. [Goal Management (WIGs)](#1-goal-management-wigs)
2. [Action Triggers (Lead Measures)](#2-action-triggers-lead-measures)
3. [Daily Execution & Tracking](#3-daily-execution--tracking)
4. [Weekly Calibration](#4-weekly-calibration)
5. [Data Export & Cleanup](#5-data-export--cleanup)
6. [Security & Infrastructure (Aegis Protocol)](#6-security--infrastructure-aegis-protocol)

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

## 2. Action Triggers (Lead Measures)

Lead measures bridge intention and action. They must be formatted as conditional **If/Then** statements.

**Constraints:**
- Can only be added to **active** WIGs (not completed/dropped/archived)
- Maximum **10 lead measures per WIG**

### `epoch lead add`

Binds a new daily action trigger to an existing active WIG.

**Arguments:**
| Flag | Required | Description |
|------|----------|-------------|
| `--wig-id` | Yes | ID of the active WIG |
| `--desc` | Yes | Short label for the terminal UI |
| `--trigger` | Yes | The If/Then conditional logic |

**Example:**
```bash
epoch lead add \
  --wig-id 1 \
  --desc "Model Optimization" \
  --trigger "If I complete my daily standup, then I will immediately spend 30 minutes tuning models."
```

---

### `epoch lead list`

Lists your triggers. **Defaults to active WIGs only.**

**Options:**
| Flag | Description |
|------|-------------|
| `-a` / `--all` | Show triggers from all WIGs (including completed/dropped) |

**Example:**
```bash
# Active WIG triggers only
epoch lead list

# Everything
epoch lead list --all
```

---

### `epoch lead edit`

Update a lead measure's description or trigger.

**Arguments:**
| Flag | Required | Description |
|------|----------|-------------|
| `<id>` | Yes | Lead measure ID (positional) |
| `--desc` | No | New description |
| `--trigger` | No | New If/Then trigger |

**Example:**
```bash
epoch lead edit 3 --trigger "If I sit down at my desk after lunch, then I will immediately code for 45 minutes."
```

---

### `epoch lead delete`

Permanently deletes a trigger and all its logs. **Requires confirmation.**

```bash
epoch lead delete 3
# Delete Lead Measure 3 and all its logs? [y/N]:
```

---

## 3. Daily Execution & Tracking

These are the commands you use in your sub-5-second daily workflow.

### `epoch log`

Starts the logging sequence. The terminal loops through your active triggers and asks if you executed each one.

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

Renders your monochromatic weekly scoreboard with ASCII progress bars.

```
  [██████░]   85.7%  (6/7)  today: DONE
```

**Goal Shielding:** Mon–Sat, the board hides your long-term target metrics so you stay focused on daily inputs. Use `-l` to override.

**Options:**
| Flag | Description |
|------|-------------|
| `-l` / `--show-lagging` | Show lagging metrics even on weekdays |

---

## 4. Weekly Calibration

### `epoch review`

Calculates your absolute win-rate for the past 7 days, then requires you to answer:

1. *What broke the system this week?*
2. *What is the specific adjustment for next week?*

Your answers and win-rate are permanently appended to `~/.epoch/accountability_ledger.md`. This file is append-only by design — no editing history.

---

## 5. Data Export & Cleanup

### `epoch export`

Export all WIGs, lead measures, and their data as structured JSON.

**Options:**
| Flag | Description |
|------|-------------|
| `--format json` | Output format (default: `json`) |

**Example:**
```bash
# Print to terminal
epoch export

# Save to file
epoch export > my_data.json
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
# epoch 0.2.0
```
