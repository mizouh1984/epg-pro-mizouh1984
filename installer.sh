#!/bin/sh
# =================================================================
# EPG Pro mizouh1984 - Auto Installer & Direct OTA Updater
# Repository: https://github.com/mizouh1984/epg-pro-mizouh1984
# =================================================================

REPO="mizouh1984/epg-pro-mizouh1984"
API_URL="https://api.github.com/repos/$REPO/releases/latest"
TMP_DIR="/tmp"

echo "=================================================="
echo "   EPG Pro mizouh1984 - Checking latest release..."
echo "=================================================="

# Check package manager type (OE2.0/Python vs DreamOS)
if [ -f /usr/bin/dpkg ]; then
    EXT="deb"
else
    EXT="ipk"
fi

# Fetch latest release info from GitHub API
RELEASE_DATA=$(curl -skL "$API_URL" 2>/dev/null || wget --no-check-certificate -qO- "$API_URL" 2>/dev/null)

if [ -z "$RELEASE_DATA" ]; then
    echo "[ERROR] Cannot reach GitHub. Check your internet connection."
    exit 1
fi

# Extract version tag and direct download URL automatically
LATEST_TAG=$(echo "$RELEASE_DATA" | grep -m1 '"tag_name":' | sed -E 's/.*"tag_name": *"([^"]+)".*/\1/')
DOWNLOAD_URL=$(echo "$RELEASE_DATA" | grep -oE "\"browser_download_url\": *\"[^\"]+\.$EXT\"" | head -n1 | sed -E 's/.*"browser_download_url": *"([^"]+)".*/\1/')

if [ -z "$DOWNLOAD_URL" ]; then
    echo "[WARNING] No .$EXT package found in release $LATEST_TAG."
    exit 1
fi

FILE_NAME=$(basename "$DOWNLOAD_URL")
TARGET_FILE="$TMP_DIR/$FILE_NAME"

echo "[*] Latest Version: $LATEST_TAG"
echo "[*] Downloading: $FILE_NAME"

# Download the package
curl -skL -o "$TARGET_FILE" "$DOWNLOAD_URL" 2>/dev/null || wget --no-check-certificate -q -O "$TARGET_FILE" "$DOWNLOAD_URL"

if [ ! -s "$TARGET_FILE" ]; then
    echo "[ERROR] Failed to download the update package."
    exit 1
fi

echo "[*] Installing package..."
if [ "$EXT" = "deb" ]; then
    dpkg -i "$TARGET_FILE"
    apt-get update && apt-get install -f -y
else
    opkg install --force-overwrite --force-reinstall "$TARGET_FILE"
fi

# Clean up temporary files
rm -f "$TARGET_FILE"

echo "=================================================="
echo "   EPG Pro ($LATEST_TAG) Installed Successfully!"
echo "   Please Restart Enigma2 GUI."
echo "=================================================="
exit 0
