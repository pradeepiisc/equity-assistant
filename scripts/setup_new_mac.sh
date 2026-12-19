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
#   4. Brew packages: git gh sqlite tesseract ollama jq zstd; casks: Google Chrome, VS Code, Devin Desktop (IDE), Claude app,
#      Claude Code; plus whatever other projects listed in the EXTRA_* block at the top of this file (e.g. ffmpeg)
#   5. Miniconda (official repo.anaconda.com installer) -> ~/miniconda3, env "equity-assistant" = Python 3.11
#   6. Clones the repo (public GitHub) to ~/Documents/learning/equity-assistant, branch tracker-phase3-agentic,
#      and the other projects' repos from EXTRA_REPOS (atterns, studio)
#   7. .env from .env.example (chmod 600)                                                 <- MANUAL: paste the keys (see notes in step 7)
#      (all questions for you come first, steps 2, 3 and 7; everything after is long but unattended)
#   8. Python packages from requirements.lock.txt into the conda env; a repo .venv (Python 3.11 + pandas 2.3.3 + yt-dlp)
#      for the swing book and the YouTube-notes tool
#   9. Ollama service with the same settings as the old Mac, and ALL the local models the old Mac had (qwen3.8:27b,
#      qwen3.8:27b-q8_0, gemma4:26b-a4b, qwen2.5:7b-instruct: ~68 GB) plus the Hugging Face faster-whisper models (~2 GB);
#      then (9b) Atterns Studio's own ./setup.sh (its .venv, uses the models just pulled)
#  10. Data: the database etc. are on the GitHub branch `data-snapshot` (published from the old Mac by
#      scripts/make_data_snapshot.sh); scripts/restore_data_snapshot.sh pulls it with a plain git clone. No Mac-to-Mac copy.
#      (scripts/migrate_data_from_old_mac.sh, an rsync over SSH, is only an optional alternative.)
#  11. First run (python -m tracker init) and the background jobs (LaunchAgents)
#  12. Checks, and a list of what is still manual (Kite login, macOS permission prompts, gh login)
#
# Switches (environment variables, all optional)
#   REPO_DIR=...       where to clone (default ~/Documents/learning/equity-assistant)
#   BRANCH=...         branch to check out (default tracker-phase3-agentic)
#   INSTALL_IDE=0      skip the Chrome / VS Code / Devin Desktop / Claude casks
#   PULL_MODELS=all    which Ollama models to download: all (default, ~68 GB) | core (only qwen3.8:27b, 18 GB, what the tracker
#                      needs day to day; Studio then pulls qwen2.5:7b-instruct itself via its --with-ollama) | none
#   HF_MODELS=0        skip the Hugging Face faster-whisper models (~2 GB; no code in this repo uses them yet)
#   INSTALL_AGENTS=0   do not install the LaunchAgents (background jobs)
#   FRESH_START=1      no old data to copy: create an empty database and go on without asking
# ──────────────────────────────────────────────────────────────────────────────────────────────────
set -euo pipefail

REPO_URL="https://github.com/pradeepiisc/equity-assistant.git"   # public; cloning needs no login
BRANCH="${BRANCH:-tracker-phase3-agentic}"
REPO_DIR="${REPO_DIR:-$HOME/Documents/learning/equity-assistant}"
INSTALL_IDE="${INSTALL_IDE:-1}"
PULL_MODELS="${PULL_MODELS:-all}"
HF_MODELS="${HF_MODELS:-1}"
INSTALL_AGENTS="${INSTALL_AGENTS:-1}"
FRESH_START="${FRESH_START:-0}"
CONDA_ROOT="$HOME/miniconda3"            # the repo's scripts look here (scripts/*.sh use $HOME/miniconda3/envs/equity-assistant)
ENV_NAME="equity-assistant"
PY="$CONDA_ROOT/envs/$ENV_NAME/bin/python"
MANUAL_TODO=()

# ══════════════════════════════════════════════════════════════════════════════════════════════════
# EXTRA SOFTWARE FOR OTHER PROJECTS ON THIS MAC (e.g. atterns, studio, ...)
# Other projects: add what YOUR project needs here, one entry per line inside the parentheses, with a short
# "# project: reason" comment. Do not remove or reorder existing lines. Everything is installed idempotently below.
# Keep to legitimate sources: Homebrew, the Ollama library, Hugging Face, official installers; never paste keys here.
# ══════════════════════════════════════════════════════════════════════════════════════════════════
EXTRA_FORMULAE=(            # brew install <name>      e.g. node, go, postgresql@16, ffmpeg
  ffmpeg                    # studio: required - every Short is cut/scaled/muxed with ffmpeg+ffprobe (text is drawn with Pillow, no drawtext)
)
EXTRA_CASKS=(               # brew install --cask <name>   e.g. docker, postman
)
EXTRA_OLLAMA_MODELS=(       # ollama pull <tag>        e.g. llama3.1:8b
  # studio: none needed - its recommended local LLM (models.yaml) is qwen2.5:7b-instruct, already pulled above.
)
EXTRA_HF_MODELS=(           # Hugging Face repo id, downloaded into ~/.cache/huggingface   e.g. BAAI/bge-small-en-v1.5
  # studio: none needed - its recommended Whisper profile (small + large-v3-turbo) is already downloaded above.
)
EXTRA_PIP=(                 # pip packages for the repo .venv (Python 3.11)   e.g. sentence-transformers
  # studio: installs its own pinned requirements.txt into its own .venv (its ./setup.sh, run in the block near the end).
)
EXTRA_REPOS=(               # "git-url|destination-dir"  cloned if the directory is missing   e.g. "https://github.com/me/atterns.git|$HOME/Documents/learning/atterns"
  "https://github.com/pradeepiisc/atterns.git|$HOME/Documents/learning/atterns"   # atterns: the site repo itself (public; static HTML/CSS, no build step)
  "https://github.com/pradeepiisc/studio.git|$HOME/Documents/learning/studio"      # studio: the Shorts web app + ./studio wizard (public repo; its own ./setup.sh builds its .venv)
)
EXTRA_MANUAL=(              # text lines printed at the end for things only a human can do (sign-ins, licences, files to copy)
  "atterns: nothing to install — it is a static site. Preview: cd ~/Documents/learning/atterns && python3 -m http.server 8090 (the .claude/launch.json configs also use the studio venv — see studio's entries). Deploy = git push origin main -> Vercel auto-deploys (needs the 'gh auth login' above; no vercel CLI, no secrets, no .env)."
  "studio (optional): a Claude API key -> ANTHROPIC_API_KEY in ~/Documents/learning/studio/.env (from https://console.anthropic.com; Studio also works without it, on the local Ollama model or manual copy/paste)"
  "studio: workspace/, videos/ and photos/ are gitignored and per-machine - to keep your existing projects, copy those three folders from the old Mac into ~/Documents/learning/studio/ (never commit them)"
)
# ══════════════════════════════════════════════════════════════════════════════════════════════════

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
[ "$RAM_GB" -ge 48 ] || warn "qwen3.8:27b needs ~28 GB while loaded (the old Mac has 48 GB). With less RAM set llm.local_model: gemma4:26b-a4b in tracker.yaml (it is pulled with the other models)."
[ "$FREE_GB" -ge 120 ] || warn "Under 120 GB free: all models ~70 GB + data ~1 GB + filing PDFs the tick re-downloads (8.5 GB). Use PULL_MODELS=core to need ~50 GB."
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
# results PDFs (tracker/layout.py looks in /opt/homebrew/bin); ollama: local LLM; jq: handy for the checks below;
# zstd: unpacks the data snapshot.
for f in git gh sqlite tesseract ollama jq zstd; do
  brew list --formula "$f" >/dev/null 2>&1 && ok "$f present" || brew install "$f"
done
if [ "$INSTALL_IDE" = 1 ]; then
  # google-chrome: Screener fallback for BSE-only stocks (tracker/bse_fallback.py launches it with a debug profile);
  # visual-studio-code and devin-desktop: editors / the AI IDE you use to work on this repo; claude: the Claude desktop app;
  # claude-code: Claude Code CLI (data/ff-notes/CLAUDE_CODE_PROMPT.md runs the FF bulk job in it). Sign in to each by hand.
  for c in google-chrome visual-studio-code devin-desktop claude claude-code; do
    if brew list --cask "$c" >/dev/null 2>&1 || { [ "$c" = google-chrome ] && [ -d "/Applications/Google Chrome.app" ]; }; then ok "$c present"
    else brew install --cask "$c" || warn "cask $c failed (IDE/browser is optional; install it by hand later)"; fi
  done
fi

for f in "${EXTRA_FORMULAE[@]:-}"; do [ -n "$f" ] || continue; brew list --formula "$f" >/dev/null 2>&1 && ok "$f present" || brew install "$f" || warn "extra formula $f failed"; done
for c in "${EXTRA_CASKS[@]:-}"; do [ -n "$c" ] || continue; brew list --cask "$c" >/dev/null 2>&1 && ok "$c present" || brew install --cask "$c" || warn "extra cask $c failed"; done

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

for spec in "${EXTRA_REPOS[@]:-}"; do
  [ -n "$spec" ] || continue
  url="${spec%%|*}"; dest="${spec#*|}"
  if [ -d "$dest/.git" ]; then ok "$dest present"; else mkdir -p "$(dirname "$dest")"; git clone "$url" "$dest" || warn "clone of $url failed (private repo? run gh auth login first)"; fi
done

# ── 7. Secrets (.env): the last question before the long unattended part ────────────────────────────────────────────────────────────────────────────
say "7/12 .env (API keys)"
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

# ── 8. Python packages ───────────────────────────────────────────────────────────────────────────
say "8/12 Python packages"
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

for pkg in "${EXTRA_PIP[@]:-}"; do [ -n "$pkg" ] && .venv/bin/python -m pip install "$pkg"; done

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
# Models of the old Mac (ollama list). qwen3.8:27b is the one tracker.yaml / tracker/config.py use; the others serve the
# back-test (q8_0), the finished model comparison (gemma4) and other projects / experiments on this machine.
CORE_MODELS="qwen3.8:27b"
ALL_MODELS="qwen3.8:27b qwen3.8:27b-q8_0 gemma4:26b-a4b qwen2.5:7b-instruct"
case "$PULL_MODELS" in all) MODELS="$ALL_MODELS";; core) MODELS="$CORE_MODELS";; *) MODELS="";; esac
for m in $MODELS; do
  if ollama list 2>/dev/null | awk '{print $1}' | grep -qx "$m"; then ok "$m already pulled"; else
    echo "    pulling $m from the Ollama library (resumes if interrupted) ..."
    ollama pull "$m" || MANUAL_TODO+=("ollama pull $m   (the download failed; re-run it)")
  fi
done
[ -n "$MODELS" ] || warn "PULL_MODELS=none: remember to 'ollama pull qwen3.8:27b' before the evening jobs run"

# Hugging Face models (public, downloaded by huggingface_hub into ~/.cache/huggingface): the faster-whisper speech models
# the old Mac has (tiny, base, small, large-v3-turbo). No code in this repo calls them today; they are for other work
# (e.g. transcribing videos that have no captions). Installs faster-whisper into the repo .venv only.
if [ "$HF_MODELS" = 1 ]; then
  .venv/bin/python -m pip install faster-whisper
  .venv/bin/python - <<'PYEND' || MANUAL_TODO+=("Hugging Face model download failed; re-run: bash scripts/setup_new_mac.sh")
from huggingface_hub import snapshot_download
for repo in ("Systran/faster-whisper-tiny", "Systran/faster-whisper-base", "Systran/faster-whisper-small",
             "mobiuslabsgmbh/faster-whisper-large-v3-turbo"):
    print("    hf:", snapshot_download(repo))
PYEND
fi

for m in "${EXTRA_OLLAMA_MODELS[@]:-}"; do [ -n "$m" ] && { ollama pull "$m" || MANUAL_TODO+=("ollama pull $m"); }; done
for m in "${EXTRA_HF_MODELS[@]:-}"; do
  [ -n "$m" ] && { .venv/bin/python -m pip install -q huggingface_hub && .venv/bin/python -c "from huggingface_hub import snapshot_download as d; print('    hf:', d('$m'))" || MANUAL_TODO+=("Hugging Face model $m failed to download"); }
done

# ── 9b. Atterns Studio (other project; needs its own venv, so it gets its own step; after Ollama/HF so its models exist) ───────────────────
# The cloned repo's ./setup.sh does the rest itself (its .venv + pinned requirements.txt, Whisper models,
# .env from .env.example, git pre-commit hook) and is idempotent. It wants a native Python 3.11+: we point
# it at the conda env's Python via STUDIO_PYTHON (which studio's setup.sh accepts) so no second Python is
# installed. ffmpeg comes from EXTRA_FORMULAE above; the Ollama LLM (qwen2.5:7b-instruct) and Whisper models
# (small, large-v3-turbo) are already pulled in step 9, so --with-ollama only verifies them.
STUDIO_DIR="$HOME/Documents/learning/studio"
if [ -f "$STUDIO_DIR/setup.sh" ]; then
  if [ ! -x "$STUDIO_DIR/.venv/bin/python" ]; then
    say "Studio: first setup in $STUDIO_DIR (its own .venv + models; a few minutes)"
    if ( cd "$STUDIO_DIR" && STUDIO_PYTHON="$PY" ./setup.sh --yes --with-ollama ); then
      ok "Studio ready: cd $STUDIO_DIR && ./run.sh  (or ./studio doctor)"
    else
      MANUAL_TODO+=("Studio setup failed - re-run it: cd $STUDIO_DIR && STUDIO_PYTHON='$PY' ./setup.sh --yes --with-ollama")
    fi
  else
    ok "Studio .venv already present in $STUDIO_DIR (re-run its ./setup.sh there after pulling changes)"
  fi
else
  MANUAL_TODO+=("Studio repo was not cloned (see EXTRA_REPOS): git clone https://github.com/pradeepiisc/studio.git $STUDIO_DIR, then cd $STUDIO_DIR && STUDIO_PYTHON='$PY' ./setup.sh --yes --with-ollama")
fi

# ── 10. Data (not in git) ────────────────────────────────────────────────────────────────────────
say "10/12 Database and data folders"
mkdir -p data/tracker data/companies data/swing
if [ -f data/tracker/tracker.db ] && [ "$(stat -f%z data/tracker/tracker.db)" -gt 1000000 ]; then ok "data/tracker/tracker.db is present ($(du -h data/tracker/tracker.db | cut -f1))"
elif [ "$FRESH_START" = 1 ]; then warn "FRESH_START=1: starting with an empty database (old reads, notes, scenario history are NOT carried over)"
else
  # The old Mac published its database, paid LLM reads, evals, intraday readings, tradebooks and swing book to the GitHub
  # branch `data-snapshot` (scripts/make_data_snapshot.sh). Public repo: no login needed.
  if bash scripts/restore_data_snapshot.sh; then ok "data snapshot restored"; else
    warn "could not restore the snapshot (branch missing or deleted?)"
    manual "Without the snapshot: (a) copy from the old Mac: bash scripts/migrate_data_from_old_mac.sh <user>@<host> (needs SSH between the Macs), (b) external drive: tracker/SETUP.md section 7.4, or (c) start fresh: FRESH_START=1 bash scripts/setup_new_mac.sh"
    printf '\nStopping here so an empty database is not created. Re-run when the data is in place.\n'; exit 0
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
  5. YouTube members-only notes need data/ff-notes/cookies.txt (Netscape format, git-ignored): it is NOT in the data snapshot (it is a credential): export it
     from a logged-in browser, or copy it by hand from the old Mac. Never commit it.
  6. Power: System Settings > Battery/Energy: allow the Mac to wake/stay awake in the evening windows (17:00-21:30) for the jobs.
EOF
for t in "${EXTRA_MANUAL[@]:-}"; do [ -n "$t" ] && printf '  EXTRA: %s\n' "$t"; done
for t in "${MANUAL_TODO[@]:-}"; do [ -n "$t" ] && printf '  TODO: %s\n' "$t"; done
echo "────────────────────────────────────────────────────────────────────────────────────────────────"
