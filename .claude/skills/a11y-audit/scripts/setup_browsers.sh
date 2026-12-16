#!/bin/bash
# Portable browsers for the audit, in <skill>/tools/browsers — synced, kept out of git:
#   chrome/   Chrome for Testing, stable channel (Google's official portable build; Playwright drives it via executablePath)
#   firefox/  Firefox release, unpacked from the official installer (/ExtractDir — nothing is installed or registered)
# Profiles are created per test run from assets/persona.json (fictitious data), never from the user's own browsers.
#   bash setup_browsers.sh [chrome|firefox]     (both when no argument)
set -e
SKILL="$(cd "$(dirname "$0")/.." && (pwd -W 2>/dev/null || pwd))"
B="$SKILL/tools/browsers"; mkdir -p "$B"
TMP="$(mktemp -d)"; cd "$TMP"
want() { [ -z "$1" ] || [ "$1" = "$2" ]; }
if want "$1" chrome; then
  URL=$(curl -s https://googlechromelabs.github.io/chrome-for-testing/last-known-good-versions-with-downloads.json \
    | python -c "import json,sys; d=json.load(sys.stdin)['channels']['Stable']; print(next(x['url'] for x in d['downloads']['chrome'] if x['platform']=='win64')); print(d['version'], file=sys.stderr)")
  curl -sL -o chrome.zip "$URL"
  rm -rf "$B/chrome"; mkdir -p "$B/chrome"; unzip -q chrome.zip -d "$B/chrome"
  echo "Chrome for Testing: $B/chrome/chrome-win64/chrome.exe"
fi
if want "$1" firefox; then
  curl -sL -o firefox-setup.exe "https://download.mozilla.org/?product=firefox-latest-ssl&os=win64&lang=sk"
  rm -rf "$B/firefox"; mkdir -p "$B/firefox"
  # /ExtractDir only unpacks. An empty or relative value makes the setup run as a normal GUI installation instead
  # (it happened once, through a broken path conversion), so the target is checked first.
  DEST="$(cygpath -w "$B/firefox")"
  [ "${DEST:1:2}" = ':\' ] || { echo "refusing: extract target '$DEST' is not an absolute Windows path" >&2; exit 1; }
  ./firefox-setup.exe /ExtractDir="$DEST"
  F=$(ls -d "$B"/firefox/core 2>/dev/null || echo "$B/firefox")
  # Every audit launch uses a fresh profile, i.e. a "first startup": official builds then fire the onboarding message
  # PIN_FIREFOX_TASKBAR_WIN_OS_PROMPT, which asks Windows to pin Firefox ("Would you like to pin Firefox to your
  # taskbar?" toast on every run). browser.bypassAutoTriggerActions (false in official builds) switches it off for
  # every profile of this binary; no default-browser prompt either. Onboarding (the about:welcome wizard, first-run
  # and post-update pages, recommendations) is off too, so even a launch without the drivers' user.js starts clean.
  # SkipTermsOfUse: no "Víta vás Firefox … Pokračovať" Terms of Use screen on each new profile — like clicking
  # "Pokračovať", it accepts Mozilla's Terms of Use for this test browser (house rule, 8.10.2026).
  mkdir -p "$F/distribution"
  cat > "$F/distribution/policies.json" <<'JSON'
{
  "policies": {
    "DontCheckDefaultBrowser": true,
    "SkipTermsOfUse": true,
    "OverrideFirstRunPage": "",
    "OverridePostUpdatePage": "",
    "UserMessaging": {
      "SkipOnboarding": true,
      "ExtensionRecommendations": false,
      "FeatureRecommendations": false,
      "MoreFromMozilla": false,
      "Locked": true
    },
    "Preferences": {
      "browser.bypassAutoTriggerActions": { "Value": true, "Status": "locked" }
    }
  }
}
JSON
  echo "Firefox: $F/firefox.exe ($("$F/firefox.exe" --version 2>/dev/null || echo version unknown))"
fi
rm -rf "$TMP"
