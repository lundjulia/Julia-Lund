#!/usr/bin/env bash
# One-time setup for the reels-editor skill on an Apple Silicon Mac.
# Usage: bash setup.sh            install what is missing
#        bash setup.sh --check    only report what is present / missing (exit 1 if anything is missing)
# Installs: ffmpeg, whisper-cpp, yt-dlp via Homebrew; a Python 3.12+ venv at ~/.cache/reels-editor/venv
# (numpy, pillow, jiwer, opencv-python-headless, playwright + Chromium, pyobjc Vision/Quartz, mlx-audio);
# the Whisper large-v3-turbo q5 model (~574 MB) into ~/.cache/reels-editor/models. The forced aligner
# (~700 MB) is fetched by mlx-audio on first use.
set -u
CHECK=0; [ "${1:-}" = "--check" ] && CHECK=1
CACHE="$HOME/.cache/reels-editor"; VENV="$CACHE/venv"; MODELS="$CACHE/models"
MODEL="$MODELS/ggml-large-v3-turbo-q5_0.bin"
MODEL_URL="https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-large-v3-turbo-q5_0.bin"
missing=0; todo=()
say() { printf '%-28s %s\n' "$1" "$2"; }
note() { todo+=("$1"); }

# ---------- platform ----------
if [ "$(uname -s)" != "Darwin" ]; then
  say "platform" "NOT macOS: this skill needs macOS (ffmpeg pipeline, Apple Vision matte, mlx aligner)"
  missing=1; note "Run this on a Mac. On anything else the skill cannot produce a verified render."
elif [ "$(uname -m)" != "arm64" ]; then
  say "platform" "Intel Mac: the forced aligner (mlx-audio) needs Apple Silicon"
  missing=1; note "On an Intel Mac word timings fall back to the transcriber's own, which are less exact."
else
  say "platform" "Apple Silicon macOS ok"
fi

# ---------- Homebrew ----------
BREW=""
if command -v brew >/dev/null 2>&1; then BREW="$(command -v brew)"; say "brew" "ok ($BREW)"
elif [ -x /opt/homebrew/bin/brew ]; then BREW=/opt/homebrew/bin/brew; say "brew" "ok ($BREW)"
else
  say "brew" "MISSING"
  note 'Install Homebrew first, then run this script again:
    /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
  It asks for your password and takes a few minutes. Nothing else here can be installed without it.'
  missing=1
fi

need_brew() {   # $1 formula, $2.. acceptable binary names
  local formula="$1"; shift
  local b
  for b in "$@"; do
    if command -v "$b" >/dev/null 2>&1; then say "$b" "ok ($(command -v "$b"))"; return 0; fi
  done
  if [ $CHECK = 1 ] || [ -z "$BREW" ]; then
    say "$1" "MISSING (brew install $formula)"; missing=1; note "brew install $formula"; return 1
  fi
  "$BREW" install "$formula" && say "$formula" "installed" || { say "$formula" "install FAILED"; missing=1; note "brew install $formula  # failed, run it by hand to see why"; }
}
need_brew ffmpeg ffmpeg
need_brew ffmpeg ffprobe
need_brew whisper-cpp whisper-cli whisper-cpp main          # the binary is whisper-cli on current brew, main on older builds
need_brew yt-dlp yt-dlp

# ---------- Python 3.12+ ----------
PY=""
for c in python3.13 python3.12 python3; do
  if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; raise SystemExit(0 if sys.version_info[:2] >= (3,12) else 1)'; then PY="$c"; break; fi
done
if [ -z "$PY" ]; then
  V="$(python3 -V 2>&1 || echo none)"
  say "python" "TOO OLD ($V; 3.12+ needed — macOS ships 3.9)"
  missing=1; note "brew install python@3.12   # then run this script again"
else
  say "python" "ok ($("$PY" -V), $(command -v "$PY"))"
fi

# ---------- venv ----------
VENV_PKGS=(numpy pillow jiwer "opencv-python-headless<5" playwright pyobjc-framework-Vision pyobjc-framework-Quartz mlx-audio)
venv_ok() { [ -x "$VENV/bin/python" ] && "$VENV/bin/python" -c "import numpy, PIL, jiwer, cv2, playwright" >/dev/null 2>&1; }
aligner_ok() { [ -x "$VENV/bin/python" ] && "$VENV/bin/python" -c "import mlx_audio" >/dev/null 2>&1; }
if venv_ok; then
  say "python venv" "ok ($VENV)"
elif [ $CHECK = 1 ] || [ -z "$PY" ]; then
  say "python venv" "MISSING or incomplete ($VENV)"; missing=1; note "re-run: bash scripts/setup.sh"
else
  mkdir -p "$CACHE"
  "$PY" -m venv "$VENV" && "$VENV/bin/python" -m pip install -q --upgrade pip && \
  "$VENV/bin/python" -m pip install -q "${VENV_PKGS[@]}" && \
  say "python venv" "installed ($VENV)" || { say "python venv" "install FAILED"; missing=1; note "$VENV/bin/python -m pip install ${VENV_PKGS[*]}   # run by hand to see the error"; }
fi
if aligner_ok; then say "aligner (mlx-audio)" "ok"; else
  say "aligner (mlx-audio)" "MISSING — word timings would be less exact"; missing=1
  note "$VENV/bin/python -m pip install mlx-audio   # Apple Silicon only"
fi

# ---------- headless Chromium (v2 graphics) ----------
if [ -x "$VENV/bin/python" ] && "$VENV/bin/python" -m playwright install --dry-run chromium-headless-shell >/dev/null 2>&1; then
  if ls "$HOME/Library/Caches/ms-playwright"/chromium*headless* >/dev/null 2>&1; then
    say "chromium (graphics)" "ok"
  elif [ $CHECK = 1 ]; then
    say "chromium (graphics)" "MISSING (~150 MB)"; missing=1; note "$VENV/bin/python -m playwright install chromium-headless-shell"
  else
    "$VENV/bin/python" -m playwright install chromium-headless-shell >/dev/null 2>&1 \
      && say "chromium (graphics)" "installed" \
      || { say "chromium (graphics)" "install FAILED"; missing=1; note "$VENV/bin/python -m playwright install chromium-headless-shell"; }
  fi
else
  say "chromium (graphics)" "skipped (venv not ready)"
fi

# ---------- Whisper model ----------
if [ -s "$MODEL" ]; then
  say "whisper model" "ok ($MODEL)"
elif [ $CHECK = 1 ]; then
  say "whisper model" "MISSING ($MODEL)"; missing=1; note "re-run: bash scripts/setup.sh   # downloads 574 MB"
else
  mkdir -p "$MODELS" && curl -L --progress-bar -o "$MODEL" "$MODEL_URL" && say "whisper model" "downloaded" \
    || { say "whisper model" "download FAILED"; missing=1; note "curl -L -o $MODEL $MODEL_URL"; }
fi

if [ -d "$HOME/.cache/huggingface/hub/models--mlx-community--Qwen3-ForcedAligner-0.6B-8bit" ]; then
  say "aligner model" "ok (cached)"
else
  say "aligner model" "will download on the first align.py run (~700 MB)"
fi

echo
if [ $missing = 0 ]; then
  say "result" "ready"
else
  say "result" "NOT ready — do this first:"
  for t in "${todo[@]}"; do echo "  - $t"; done
  echo
  echo "  Until these are done the skill must not cut a video: without the transcriber and the aligner"
  echo "  the captions and the cut points are guesses, and the QC gates cannot check them."
fi
exit $missing
