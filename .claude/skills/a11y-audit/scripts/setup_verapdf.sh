#!/bin/bash
# Install veraPDF (portable, CLI + GUI) into <skill>/tools/verapdf — headless IzPack install, Java 11+ needed.
# The folder syncs with a cloud-synced folder (agreed) but is kept out of git (.gitignore); re-run this script on another machine.
#   bash setup_verapdf.sh
set -e
SKILL="$(cd "$(dirname "$0")/.." && (pwd -W 2>/dev/null || pwd))"
DEST="$SKILL/tools/verapdf"
TMP="$(mktemp -d)"
cd "$TMP"
curl -sL -o verapdf-installer.zip https://software.verapdf.org/releases/verapdf-installer.zip
unzip -q verapdf-installer.zip
JAR="$(ls verapdf-greenfield-*/verapdf-izpack-installer-*.jar | head -1)"
WINDEST="$(echo "$DEST" | sed 's#/#\#g')"
cat > auto-install.xml <<XML
<?xml version="1.0" encoding="UTF-8" standalone="no"?>
<AutomatedInstallation langpack="eng">
  <com.izforge.izpack.panels.htmlhello.HTMLHelloPanel id="welcome"/>
  <com.izforge.izpack.panels.target.TargetPanel id="install_dir"><installpath>$WINDEST</installpath></com.izforge.izpack.panels.target.TargetPanel>
  <com.izforge.izpack.panels.packs.PacksPanel id="sdk_pack_select">
    <pack index="0" name="veraPDF GUI" selected="true"/>
    <pack index="1" name="veraPDF CLI" selected="true"/>
    <pack index="2" name="veraPDF Documentation" selected="false"/>
    <pack index="3" name="veraPDF Sample Plugins" selected="false"/>
  </com.izforge.izpack.panels.packs.PacksPanel>
  <com.izforge.izpack.panels.install.InstallPanel id="install"/>
  <com.izforge.izpack.panels.finish.FinishPanel id="finish"/>
</AutomatedInstallation>
XML
java -jar "$JAR" auto-install.xml | tail -1
rm -rf "$TMP"
echo "veraPDF installed: $DEST ($(basename "$JAR" .jar | sed 's/verapdf-izpack-installer-//'))"
