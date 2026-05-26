# Epoch Execution Engine: End-User Documentation

Epoch is a local, terminal-first environment designed to enforce focus and eliminate decision fatigue. It uses a monochromatic aesthetic, AES-256 local encryption, and strict database constraints to manage your engineering and research pipelines.

---

## 1. Goal Management (WIGs)

The system restricts you to a maximum of **2 active Wildly Important Goals** at any given time. You cannot bypass this; attempting to add a third will result in a system rejection.

### `epoch wig add`
Creates a new primary objective.

#### Arguments
- `--title`: The name of the project.
- `--baseline`: Where you are starting from.
- `--target`: The specific, measurable outcome.
- `--deadline`: Target deadline in `YYYY-MM-DD` format.

#### Example
```bash
epoch wig add \
  --title "TerraCool System" \
  --baseline "Prototype phase" \
  --target "Finalize hybrid design at ₹2,500 device cost" \
  --deadline "2026-06-15"
```

### `epoch wig list`
Displays your active and archived goals, their metrics, and the number of behavioral triggers currently attached to them.

### `epoch wig status`
Updates the state of a goal. You must archive or complete an existing goal to free up bandwidth for a new one.

#### Arguments
- `<id>`: The numerical ID of the WIG.
- `<status>`: Target status (must be `active`, `completed`, or `archived`).

#### Example
```bash
epoch wig status 1 completed
```

---

## 2. Action Triggers (Lead Measures)

Lead measures bridge the gap between intention and action. They must be formatted as conditional **If/Then** statements.

### `epoch lead add`
Binds a new daily action to an existing WIG.

#### Arguments
- `--wig-id`: The ID of the WIG this habit supports.
- `--desc`: A short label for the terminal UI.
- `--trigger`: The specific conditional logic.

#### Example
```bash
epoch lead add \
  --wig-id 1 \
  --desc "Model Optimization" \
  --trigger "If I complete my daily Playwright scraping run, then I will immediately spend 30 minutes tuning Random Forest models."
```

### `epoch lead list`
Prints a clean summary of your active behavioral triggers so you know exactly what your operational anchors are for the day.

---

## 3. Daily Execution & Tracking

These are the commands you use in your sub-5-second daily workflow.

### `epoch log`
Initiates the logging sequence. The terminal will loop through your active Lead Measures and ask if you executed the trigger.

#### Options
- `-d` or `--date`: Allows you to back-log a missed entry for a previous day.

#### Example
```bash
epoch log --date 2026-05-25
```

#### Input Flow
Press `Y` (or just hit `Enter`) to log a success, or type `n` for a failure.

### `epoch board`
Renders your all-black, monochromatic weekly scoreboard. It calculates your rolling win-rate using ASCII blocks (`████░░`).

#### Goal Shielding
By default, between Monday and Saturday, the board hides your long-term target metrics so you stay entirely focused on daily inputs.

#### Options
- `-l` or `--show-lagging`: Bypasses Goal Shielding and forces the UI to display the lagging outcome metrics on a weekday.

#### Example
```bash
epoch board -l
```

---

## 4. Weekly Calibration

To prevent burnout and identify friction, the system forces a hard reset at the end of the week.

### `epoch review`
Calculates your absolute win-rate percentage for the past 7 days across all projects. It then pauses the terminal and requires you to input answers to two prompts:
1. *What broke the system this week?*
2. *What is the specific adjustment for next week?*

Your answers, along with your win-rate, are permanently appended to `accountability_ledger.md` (stored inside your local `~/.epoch/` directory) for historical analysis.

---

## 5. Security & Infrastructure (The Aegis Protocol)

Epoch ensures your execution data never leaks and never requires a manual password during daily use.

### `epoch init`
Generates the base SQLite database and tables inside the `~/.epoch/` directory. Typically only run once on a fresh machine.

### `epoch init-sec`
Upgrades the database to AES-256 encryption using SQLCipher. It generates a 256-bit cryptographic key and permanently stores it in your operating system's native keychain (e.g., Windows Credential Manager or macOS Keychain). Once activated, running any command silently pings your OS for biometric or native authentication.

### `epoch export-key`
Outputs your raw encryption key to the terminal. This is a critical failsafe. If you wipe your computer or reinstall your OS, your native keychain is deleted. If you do not have this key saved in an external password manager, your database is permanently unrecoverable.
