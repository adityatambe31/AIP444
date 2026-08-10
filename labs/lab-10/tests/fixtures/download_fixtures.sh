#!/usr/bin/env bash
# Downloads small sample media files for testing.
# Run from tests/fixtures/
set -e

BASE="https://github.com/mathiasbynens/small/raw/master"

curl -L -o test.png  "$BASE/png-transparent.png"
curl -L -o test.jpg  "$BASE/jpeg.jpg"
curl -L -o test.gif  "$BASE/gif.gif"
curl -L -o test.webp "$BASE/webp-lossless.webp"
curl -L -o test.mp4  "$BASE/mp4.mp4"
curl -L -o test.webm "$BASE/webm.webm"

# SVG is text — create by hand
cat > test.svg <<'EOF'
<svg xmlns="http://www.w3.org/2000/svg" width="1" height="1"><rect width="1" height="1" fill="red"/></svg>
EOF

echo "NOTE: mp3/wav/ogg are not reliably available in mathiasbynens/small."
echo "If curl fails for a format above, remove that line and ask Codex"
echo "to generate a minimal valid file for mp3/wav/ogg instead."

ls -la
