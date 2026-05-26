# Epoch

A high-throughput, CLI-based execution engine. Strictly local. AES-256 encrypted. Zero cognitive friction.

---

## Installation

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Configure environment
cp config.example.yaml config.yaml

# 3. Initialize security layer (AES-256 + OS keychain auth)
python execute.py init-sec
```

---

## Global Alias Setup

### Bash / Zsh
```bash
alias epoch="python '$(pwd)/execute.py'"
```

### PowerShell
```powershell
function epoch {
    python "C:\path\to\epoch\execute.py" $args
}
```

---

## Usage

```bash
epoch board
epoch log
epoch review
```
