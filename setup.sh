#!/usr/bin/env bash
# Set up the Muse YouTube Study tool: yt-dlp and ffmpeg.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "== Muse Video Study setup =="

if ! command -v ffmpeg >/dev/null 2>&1; then
  if command -v apt-get >/dev/null 2>&1; then
    echo "-- installing ffmpeg"
    apt-get update -qq
    DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends ffmpeg curl ca-certificates
  else
    echo "ffmpeg not found; install it with your package manager, then re-run setup."
    exit 1
  fi
fi

if mkdir -p /opt/muse-youtube-study/bin 2>/dev/null; then
  INSTALL_DIR="/opt/muse-youtube-study"
else
  INSTALL_DIR="$HOME/.cache/muse-youtube-study"
  mkdir -p "$INSTALL_DIR/bin"
fi
BIN_DIR="$INSTALL_DIR/bin"

# Prefer the pip module build: it uses the system CA store, which also works
# behind TLS-inspecting proxies where the standalone binary's bundled CA
# bundle fails certificate verification.
CERT_ARGS=()
if [ -f /etc/ssl/certs/ca-certificates.crt ]; then
  CERT_ARGS=(--cert /etc/ssl/certs/ca-certificates.crt)
fi
if python3 -m pip install -q "${CERT_ARGS[@]}" --target "$INSTALL_DIR/pylib" yt-dlp 2>/dev/null; then
  cat > "$BIN_DIR/yt-dlp" <<EOF
#!/bin/sh
exec env PYTHONPATH="$INSTALL_DIR/pylib" python3 -m yt_dlp "\$@"
EOF
  chmod +x "$BIN_DIR/yt-dlp"
  echo "-- yt-dlp installed (pip module) at $BIN_DIR/yt-dlp"
else
  echo "-- pip install failed; downloading standalone yt-dlp binary"
  curl -fsSL "https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp_linux" \
    -o "$BIN_DIR/yt-dlp"
  chmod +x "$BIN_DIR/yt-dlp"
fi

echo "-- verifying setup"
python3 "$SCRIPT_DIR/study.py" --check

echo
echo "Setup done. Study a video with:"
echo "  $SCRIPT_DIR/study.sh \"https://www.youtube.com/watch?v=VIDEO_ID\""
