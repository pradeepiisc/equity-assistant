#!/usr/bin/env bash
# ──────────────────────────────────────────────────────────────────────────────────────────────────
# One-shot setup of the equity-assistant tracker on a brand-new Apple-silicon Mac.
#
#   Fresh Mac, nothing installed (no git yet):
#     curl -fsSL https://raw.githubusercontent.com/pradeepiisc/equity-assistant/tracker-phase3-agentic/scripts/setup_new_mac.sh -o setup_new_mac.sh
#     bash setup_new_mac.sh
#   or, if the repo is already cloned:
#     bash scripts/setup_new_mac.sh
#
# It is safe to re-run: every step checks what is already done and skips it. Run it in Terminal.app (not a
# background shell) because a few steps need you: look for the lines that start with "MANUAL" below.
#
# What it does, in order
#   1. Pre-flight checks (Apple silicon, RAM, disk, internet) and keeps the Mac awake while it runs (caffeinate)
#   2. Xcode Command Line Tools   (git, compilers)                                       <- MANUAL: click "Install" in the dialog
#   3. Homebrew                   (official installer from github.com/Homebrew)           <- MANUAL: Mac login password once
#   4. Brew packages: git gh sqlite tesseract ollama jq; casks: Google Chrome, VS Code, Devin Desktop (IDE)
#   5. Miniconda (official repo.anaconda.com installer) -> ~/miniconda3, env "equity-assistant" = Python 3.11
#   6. Clones the repo (public GitHub) to ~/Documents/learning/equity-assistant, branch tracker-phase3-agentic
#   7. Python packages from requirements.lock.txt into the conda env; a repo .venv (Python 3.11 + pandas 2.3.3 + yt-dlp)
#      for the swing book and the YouTube-notes tool
#   8. .env from .env.example (chmod 600)                                                 <- MANUAL: paste the keys (see §.env below)
#   9. Ollama service with the same settings as the old Mac, and the local model qwen3.8:27b (18 GB download)
#  10. Data: the database and data folders are NOT in git. Either run scripts/migrate_data_from_old_mac.sh
#      (rsync from the old Mac) or start fresh.                                          <- MANUAL: your choice
#  11. First run (python -m tracker init) and the background jobs (LaunchAgents)
#  12. Checks, and a list of what is still manual (Kite login, macOS permission prompts, gh login)
#
# Switches (environment variables, all optional)
#   REPO_DIR=...       where to clone (default ~/Documents/learning/equity-assistant)
#   BRANCH=...         branch to check out (default tracker-phase3-agentic)
#   INSTALL_IDE=0      skip the Chrome / VS Code / Devin Desktop casks
#   PULL_MODEL=0       skip the 18 GB model download (e.g. you will copy ~/.ollama from the old Mac instead)
#   LOCAL_MODEL=...    model tag (default: the one in tracker.yaml / tracker/config.py = qwen3.8:27b)
#   INSTALL_AGENTS=0   do not install the LaunchAgents (background jobs)
#   FRESH_START=1      no old data to copy: create an empty database and go on without asking
# ──────────────────────────────────────────────────────────────────────────────────────────────────
set -euo pipefail

REPO_URL="https://github.com/pradeepiisc/equity-assistant.git"   # public; cloning needs no login
BRANCH="${BRANCH:-tracker-phase3-agentic}"
REPO_DIR="${REPO_DIR:-$HOME/Documents/learning/equity-assistant}"
INSTALL_IDE="${INSTALL_IDE:-1}"
PULL_MODEL="${PULL_MODEL:-1}"
INSTALL_AGENTS="${INSTALL_AGENTS:-1}"
FRESH_START="${FRESH_START:-0}"
CONDA_ROOT="$HOME/miniconda3"            # the repo's scripts look here (scripts/*.sh use $HOME/miniconda3/envs/equity-assistant)
ENV_NAME="equity-assistant"
PY="$CONDA_ROOT/envs/$ENV_NAME/bin/python"
MANUAL_TODO=()

say()    { printf '\n\033[1;34m==> %s\033[0m\n' "$*"; }
ok()     { printf '    \033[32mok\033[0m  %s\n' "$*"; }
warn()   { printf '    \033[33mWARN\033[0m %s\n' "$*"; }
die()    { printf '\n\033[1;31mERROR:\033[0m %s\n' "$*" >&2; exit 1; }
manual() { printf '\n\033[1;35mMANUAL:\033[0m %s\n' "$*"; }
pause()  { if [ -t 0 ]; then read -r -p "    Press Enter when done (Ctrl-C to stop; re-run the script later to continue) ... " _; else warn "non-interactive shell: not waiting"; fi; }
have()   { command -v "$1" >/dev/null 2>&1; }

# ── 1. Pre-flight ────────────────────────────────────────────────────────────────────────────────
say "1/12 Pre-flight checks"
[ "$(uname -s)" = Darwin ] || die "macOS only (the background jobs are LaunchAgents)."
ARCH="$(uname -m)"; [ "$ARCH" = arm64 ] || warn "Intel Mac detected: the 27B local model will be very slow or not fit. Everything else works."
RAM_GB=$(( $(sysctl -n hw.memsize) / 1073741824 ))
FREE_GB=$(df -g "$HOME" | awk 'NR==2{print $4}')
ok "RAM ${RAM_GB} GB, free disk ${FREE_GB} GB, arch $ARCH"
[ "$RAM_GB" -ge 48 ] || warn "qwen3.8:27b needs ~28 GB while loaded (the old Mac has 48 GB). With less RAM use LOCAL_MODEL=gemma4:26b-a4b and set llm.local_model in tracker.yaml."
[ "$FREE_GB" -ge 60 ] || warn "Under 60 GB free: model 18 GB + data about 11 GB (+ 8.5 GB of filing PDFs if you copy data/companies)."
curl -fsS -m 10 -o /dev/null https://github.com || die "No internet (cannot reach github.com)."
# Keep the Mac awake until this script exits (downloads are long); -w ties caffeinate to this shell's PID.
caffeinate -dimsu -w $$ &

# ── 2. Xcode Command Line Tools ──────────────────────────────────────────────────────────────────
say "2/12 Xcode Command Line Tools"
if xcode-select -p >/dev/null 2>&1; then ok "already installed"; else
  manual "A dialog will open: click 'Install' and wait for it to finish (a few minutes)."
  xcode-select --install || true
  until xcode-select -p >/dev/null 2>&1; do sleep 10; done
  ok "installed"
fi

# ── 3. Homebrew ──────────────────────────────────────────────────────────────────────────────────
say "3/12 Homebrew"
BREW=/opt/homebrew/bin/brew; [ "$ARCH" = arm64 ] || BREW=/usr/local/bin/brew
if [ ! -x "$BREW" ]; then
  manual "The Homebrew installer will ask for your Mac login password (sudo) and press-Enter confirmation."
  /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
fi
eval "$("$BREW" shellenv)"
# Make brew available in every future Terminal (idempotent).
grep -q 'brew shellenv' "$HOME/.zprofile" 2>/dev/null || echo "eval \"\$($BREW shellenv)\"" >> "$HOME/.zprofile"
ok "$(brew --version | head -1)"

# ── 4. Brew packages ─────────────────────────────────────────────────────────────────────────────
say "4/12 Brew packages"
brew update
# git: repo; gh: GitHub login for pushing; sqlite: consistent DB backups (.backup); tesseract: OCR of scanned
# results PDFs (tracker/layout.py looks in /opt/homebrew/bin); ollama: local LLM; jq: handy for the checks below.
for f in git gh sqlite tesseract ollama jq; do
  brew list --formula "$f" >/dev/null 2>&1 && ok "$f present" || brew install "$f"
done
if [ "$INSTALL_IDE" = 1 ]; then
  # google-chrome: Screener fallback for BSE-only stocks (tracker/bse_fallback.py launches it with a debug profile);
  # visual-studio-code and devin-desktop: editors / the AI IDE you use to work on this repo.
  for c in google-chrome visual-studio-code devin-desktop; do
    if brew list --cask "$c" >/dev/null 2>&1 || { [ "$c" = google-chrome ] && [ -d "/Applications/Google Chrome.app" ]; }; then ok "$c present"
    else brew install --cask "$c" || warn "cask $c failed (IDE/browser is optional; install it by hand later)"; fi
  done
fi

# ── 5. Python: Miniconda + 3.11 env ──────────────────────────────────────────────────────────────
say "5/12 Python 3.11 (Miniconda at $CONDA_ROOT)"
if [ ! -x "$CONDA_ROOT/bin/conda" ]; then
  # Official Anaconda installer. Installed to ~/miniconda3 on purpose: scripts/*.sh default to
  # $HOME/miniconda3/envs/equity-assistant/bin/python for the LaunchAgents.
  MC_ARCH=$([ "$ARCH" = arm64 ] && echo arm64 || echo x86_64)
  curl -fsSL "https://repo.anaconda.com/miniconda/Miniconda3-latest-MacOSX-$MC_ARCH.sh" -o /tmp/miniconda.sh
  bash /tmp/miniconda.sh -b -p "$CONDA_ROOT" && rm -f /tmp/miniconda.sh
fi
if [ ! -x "$PY" ]; then
  # conda-forge only (--override-channels): avoids Anaconda's 'defaults' channel Terms-of-Service prompt.
  "$CONDA_ROOT/bin/conda" create -y -n "$ENV_NAME" --override-channels -c conda-forge python=3.11
fi
ok "$("$PY" --version) at $PY"

# ── 6. Repo ──────────────────────────────────────────────────────────────────────────────────────
say "6/12 Repo"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" 2>/dev/null && pwd || true)"
if [ -f "$HERE/../tracker.yaml" ]; then ROOT="$(cd "$HERE/.." && pwd)"; ok "running inside the repo: $ROOT"
else
  ROOT="$REPO_DIR"
  if [ -d "$ROOT/.git" ]; then git -C "$ROOT" fetch origin && git -C "$ROOT" checkout "$BRANCH" && git -C "$ROOT" pull --ff-only origin "$BRANCH"
  else mkdir -p "$(dirname "$ROOT")"; git clone --branch "$BRANCH" "$REPO_URL" "$ROOT"; fi
  ok "repo at $ROOT"
fi
cd "$ROOT"
# Git needs an identity to commit on this Mac (not set automatically; never change it for you).
git config user.email >/dev/null || MANUAL_TODO+=("git config --global user.name 'Your Name'; git config --global user.email you@example.com")
gh auth status >/dev/null 2>&1 || MANUAL_TODO+=("gh auth login   (HTTPS, browser) then: gh auth setup-git   — needed only to PUSH; clone/pull of this public repo needs no login")

# ── 7. Python packages ───────────────────────────────────────────────────────────────────────────
say "7/12 Python packages"
# Exact versions of the working environment (2026-11-29, verified identical to the old Mac's env).
"$PY" -m pip install --upgrade pip
"$PY" -m pip install -r requirements.lock.txt
"$PY" - <<'EOF'
import fastapi, uvicorn, pandas, numpy, yaml, openai, kiteconnect, pdfplumber, matplotlib, yfinance, requests
print("    ok  imports fine: pandas", pandas.__version__, "fastapi", fastapi.__version__)
EOF
# .venv: the swing book (scripts/swing_schedule.sh defaults to .venv/bin/python, verified with pandas 2.3) and the
# YouTube-notes tool (tracker/videonotes.py runs .venv/bin/yt-dlp). Built from the 3.11 conda Python.
if [ ! -x .venv/bin/python ]; then "$PY" -m venv .venv; fi
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.lock.txt "pandas==2.3.3" yt-dlp
ok ".venv ready: $(.venv/bin/yt-dlp --version) (yt-dlp)"

# ── 8. Secrets (.env) ────────────────────────────────────────────────────────────────────────────
say "8/12 .env (API keys)"
if [ ! -f .env ]; then cp .env.example .env; fi
chmod 600 .env
env_set() { grep -Eq "^$1=.+" .env; }    # is the key filled in?
if ! env_set AZURE_OPENAI_API_KEY_ITAM; then
  manual "Edit $ROOT/.env and paste your keys (never commit .env, never print it; it is git-ignored):"
  cat <<'EOF'
    AZURE_OPENAI_API_KEY_ITAM   gpt-4.1 filing reader + valuation memos (llm/client.py -> client_gpt41_itam).
                                This was a ServiceNow-hosted Azure OpenAI resource (ham-ai-agents-delivery.openai.azure.com).
                                A key is tied to that resource, so on the new Mac:
                                  * if it is a ServiceNow-managed Mac: use the same resource; you may need to be on the corporate
                                    network/VPN (Zscaler) and may need a NEW key (request one from the owners of that Azure resource);
                                  * if it is a personal Mac: that endpoint is probably unreachable. Use your own Azure OpenAI (or
                                    OpenAI) deployment: edit the endpoint / api_version / model_name in LLM_CONFIGS in llm/client.py
                                    to match it (the tracker only reads the key from the env var named in api_key_env).
    AZURE_OPENAI_API_KEY_GPT52  gpt-5.2 grader (priority list + local-model evals; arun-mlow8j4t-eastus2.openai.azure.com). Same rules.
    KITE_API_KEY_<ACCT> / KITE_API_SECRET_<ACCT>   for ZV3899, WN5759, CQN676: from https://developers.kite.trade (your Kite Connect
                                apps); the app's redirect URL must stay http://127.0.0.1:8765/ . Leave KITE_ACCESS_TOKEN_* EMPTY
                                (the login writes them; they expire daily). CQN676 has no Kite keys: that is expected.
    Without an LLM key the tracker still polls prices, filings and signals; it just does not read the filings.
EOF
  if [ -t 0 ]; then open -e .env 2>/dev/null || true; pause; fi
fi
env_set AZURE_OPENAI_API_KEY_ITAM || MANUAL_TODO+=("Fill AZURE_OPENAI_API_KEY_ITAM (and _GPT52, KITE_*) in $ROOT/.env, see the notes above / .env.example")

# ── 9. Ollama + local model ──────────────────────────────────────────────────────────────────────
say "9/12 Ollama (local model)"
# Same service definition as the old Mac (sh.brew.ollama): flash attention + q8_0 KV cache keep the 32K context at
# ~8-12 GB instead of ~20+. KeepAlive so it is always up. (Not 'brew services start': that plist has no env vars.)
OLLAMA_PLIST="$HOME/Library/LaunchAgents/sh.brew.ollama.plist"
if [ ! -f "$OLLAMA_PLIST" ]; then
  mkdir -p "$HOME/Library/LaunchAgents" "$(brew --prefix)/var/log"
  cat > "$OLLAMA_PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>sh.brew.ollama</string>
  <key>EnvironmentVariables</key><dict>
    <key>OLLAMA_FLASH_ATTENTION</key><string>1</string>
    <key>OLLAMA_KV_CACHE_TYPE</key><string>q8_0</string>
  </dict>
  <key>ProgramArguments</key><array><string>$(brew --prefix)/opt/ollama/bin/ollama</string><string>serve</string></array>
  <key>KeepAlive</key><true/><key>RunAtLoad</key><true/>
  <key>WorkingDirectory</key><string>$(brew --prefix)/var</string>
  <key>StandardOutPath</key><string>$(brew --prefix)/var/log/ollama.log</string>
  <key>StandardErrorPath</key><string>$(brew --prefix)/var/log/ollama.log</string>
</dict></plist>
EOF
  launchctl bootout "gui/$(id -u)/sh.brew.ollama" 2>/dev/null || true
  launchctl bootstrap "gui/$(id -u)" "$OLLAMA_PLIST"
fi
for _ in $(seq 1 30); do curl -fsS -m 2 http://127.0.0.1:11434/api/tags >/dev/null 2>&1 && break; sleep 2; done
curl -fsS -m 2 http://127.0.0.1:11434/api/tags >/dev/null 2>&1 && ok "ollama is serving on :11434" || warn "ollama not answering yet; check $(brew --prefix)/var/log/ollama.log"
LOCAL_MODEL="${LOCAL_MODEL:-$("$PY" -c 'import sys; sys.path.insert(0,"."); from tracker.config import DEFAULTS as d; print(d["llm"]["local_model"])' 2>/dev/null || echo qwen3.8:27b)}"
if [ "$PULL_MODEL" = 1 ]; then
  if ollama list 2>/dev/null | awk '{print $1}' | grep -qx "$LOCAL_MODEL"; then ok "$LOCAL_MODEL already pulled"
  else
    echo "    pulling $LOCAL_MODEL from the Ollama library (18 GB; resumes if interrupted) ..."
    ollama pull "$LOCAL_MODEL" || MANUAL_TODO+=("ollama pull $LOCAL_MODEL   (the download failed; re-run it)")
  fi
else warn "PULL_MODEL=0: remember 'ollama pull $LOCAL_MODEL' or copy ~/.ollama/models from the old Mac"; fi
# Not needed: qwen3.8:27b-q8_0 (29 GB, back-test only), gemma4:26b-a4b (comparison finished), qwen2.5:7b-instruct (unused).

# ── 10. Data (not in git) ────────────────────────────────────────────────────────────────────────
say "10/12 Database and data folders"
mkdir -p data/tracker data/companies data/swing
if [ -f data/tracker/tracker.db ] && [ "$(stat -f%z data/tracker/tracker.db)" -gt 1000000 ]; then ok "data/tracker/tracker.db is present ($(du -h data/tracker/tracker.db | cut -f1))"
elif [ "$FRESH_START" = 1 ]; then warn "FRESH_START=1: starting with an empty database (old reads, notes, scenario history are NOT carried over)"
else
  manual "The tracker database (257 MB), the paid LLM reads, filing PDFs (8.5 GB), swing book and tradebooks are NOT in git."
  cat <<EOF
    Option A (recommended): copy them from the old Mac over your network, now. On the OLD Mac enable
      System Settings > General > Sharing > Remote Login. Then in another Terminal on THIS Mac:
          bash $ROOT/scripts/migrate_data_from_old_mac.sh <old-mac-user>@<old-mac-hostname-or-ip>
      (add --dry-run first to see what would be copied). An external drive works too: see tracker/SETUP.md §7.4.
    Option B: start fresh (history, notes and paid reads are lost; the LLM budget is spent again as filings are re-read):
          FRESH_START=1 bash $ROOT/scripts/setup_new_mac.sh
EOF
  if [ -t 0 ]; then pause; fi
  if [ ! -f data/tracker/tracker.db ] || [ "$(stat -f%z data/tracker/tracker.db)" -lt 1000000 ]; then
    warn "still no database: stopping here so an empty one is not created over your future copy. Re-run this script after copying (or with FRESH_START=1)."
    printf '\nDone so far: tools, Python, repo, .env, Ollama. Re-run: bash %s/scripts/setup_new_mac.sh\n' "$ROOT"; exit 0
  fi
fi

# ── 11. First run + background jobs ──────────────────────────────────────────────────────────────
say "11/12 First run"
# On a copied database this only refreshes NSE/BSE masters and the universe; migrations run automatically.
"$PY" -m tracker init
"$PY" -m tracker status | head -20 || true
if [ "$INSTALL_AGENTS" = 1 ]; then
  say "    LaunchAgents (background jobs)"
  # They hold absolute paths, so they are installed here and never copied from the old Mac.
  bash scripts/tracker_schedule.sh install            # the 60-second tick: feeds, prices, signals, alerts
  bash scripts/kite_daily_schedule.sh install         # Kite holdings save, weekdays 16:00-21:00
  bash scripts/swing_schedule.sh install              # evening swing plan (uses .venv/bin/python)
  bash scripts/intraday_schedule.sh install           # intraday paper test reader, weekdays 09:10
  bash scripts/video_notes_schedule.sh install        # "paste a YouTube link" pop-ups 21:00 / 09:00
  bash scripts/evening_schedule.sh install            # installs priority (keep) + two finished comparison jobs (removed next)
  for l in llm-eval llm-eval-final; do
    launchctl bootout "gui/$(id -u)/com.equity-assistant.$l" 2>/dev/null || true
    rm -f "$HOME/Library/LaunchAgents/com.equity-assistant.$l.plist"
  done
  # Not installed on purpose: scripts/backtest_night.sh (pulls a 29 GB model), scripts/cron_setup.sh (old cron jobs).
  # The old Mac also had a hand-made 20:00 reminder notification (com.equity-assistant.llm-reminder); optional, not recreated.
fi

# ── 12. Checks ───────────────────────────────────────────────────────────────────────────────────
say "12/12 Checks"
"$PY" -m unittest discover -s tests 2>&1 | tail -4 || true      # one long-standing 'unexpected success' makes it say FAILED (AGENTS.md)
curl -fsS http://127.0.0.1:11434/api/tags | jq -r '.models[].name' 2>/dev/null | sed 's/^/    ollama model: /' || true
launchctl list | grep equity-assistant | sed 's/^/    agent: /' || true
# Optional LLM connectivity test: one tiny call. Skipped when no key is set; failure here is a key/network problem, not a setup bug.
if env_set AZURE_OPENAI_API_KEY_ITAM; then
  "$PY" - <<'EOF' || warn "Azure OpenAI test FAILED: wrong/expired key, endpoint unreachable from this network (VPN?), or the endpoint in llm/client.py needs changing. Tracker still runs without it."
from llm.client import get_client, get_llm_config
c = get_llm_config(); r = get_client().chat.completions.create(model=c["model_name"], messages=[{"role":"user","content":"Reply with OK"}], max_tokens=5)
print("    ok  LLM reachable:", c["name"], "->", r.choices[0].message.content)
EOF
fi

cat <<EOF

────────────────────────────────────────────────────────────────────────────────────────────────
Setup finished. Still manual (cannot be scripted):
  1. Kite login, once per account per day:   cd $ROOT && $PY -m integrations.kite_connect --login
     (opens the browser; the redirect to http://127.0.0.1:8765/ is caught automatically; the kite-daily agent also prompts)
  2. macOS prompts on the first tick: allow "python" to read the Documents folder, and allow notifications
     (System Settings > Notifications). Until Documents access is granted the tick hangs; the Status page says so.
  3. Dashboard:  bash scripts/run_tracker.sh   ->  http://127.0.0.1:7788
  4. Screener (BSE-only stocks) is OFF in tracker.yaml (screener_fallback.enabled: false). To use it: bash scripts/launch_chrome_debug.sh,
     sign in to Screener in that window, then set enabled: true.
  5. YouTube members-only notes need data/ff-notes/cookies.txt (Netscape format, git-ignored): the migrate script copies it; else export it
     from a logged-in browser. Never commit it.
  6. Power: System Settings > Battery/Energy: allow the Mac to wake/stay awake in the evening windows (17:00-21:30) for the jobs.
EOF
for t in "${MANUAL_TODO[@]:-}"; do [ -n "$t" ] && printf '  TODO: %s\n' "$t"; done
echo "────────────────────────────────────────────────────────────────────────────────────────────────"
