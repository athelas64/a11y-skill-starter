#!/bin/bash
# One-time (and idempotent) setup of the audit toolchain, OUTSIDE a cloud-synced folder: node_modules would otherwise be synced
# and cause lock errors. Installs playwright (uses the system Chrome), axe-core, pa11y (for HTML_CodeSniffer),
# html-validate, the Nu validator jar (needs Java), IBM accessibility-checker, pngjs and pdf-lib, writes the IBM and
# html-validate configs and the `a11y` wrapper.
#   bash setup_tools.sh            (tools dir: $A11Y_TOOLS or ~/.cache/a11y-audit/tools)
set -e
T="${A11Y_TOOLS:-$HOME/.cache/a11y-audit/tools}"
SKILL_SCRIPTS="$(cd "$(dirname "$0")" && (pwd -W 2>/dev/null || pwd))"
mkdir -p "$T"; cd "$T"
TW="$(pwd -W 2>/dev/null || pwd)"   # Windows form (C:/…): node on Windows cannot use /c/… in NODE_PATH
[ -f package.json ] || npm init -y >/dev/null
npm i --no-audit --no-fund playwright @axe-core/playwright axe-core pa11y html-validate vnu-jar accessibility-checker pngjs pdf-lib 2>&1 | tail -2
cat > .achecker.yml <<'EOF'
ruleArchive: latest
policies:
  - WCAG_2_2
failLevels:
  - violation
reportLevels:
  - violation
  - potentialviolation
outputFormat:
  - json
outputFolder: ibm-results
EOF
cat > .htmlvalidate.json <<'EOF'
{
  "extends": ["html-validate:recommended", "html-validate:a11y"],
  "rules": {
    "no-inline-style": "off", "attribute-boolean-style": "off", "attribute-empty-style": "off", "void-style": "off",
    "no-trailing-whitespace": "off", "doctype-style": "off", "long-title": "off", "require-sri": "off",
    "no-redundant-role": "off", "script-type": "off", "valid-id": "off",
    "unique-landmark": "error", "heading-level": "error", "text-content": "error", "prefer-native-element": "error"
  }
}
EOF
cat > a11y <<EOF
#!/bin/bash
# a11y <script.cjs> [args] — run an a11y-audit script with the shared tools. Relative paths in the arguments are
# resolved against the folder you call it from (A11Y_CWD); node runs from the tools dir (IBM reads .achecker.yml
# there). MSYS_NO_PATHCONV stops Git Bash from rewriting arguments such as /dashboard into C:/Program Files/Git/...
# A script that exists relative to the caller (or as an absolute path) runs as is — e.g. a per-audit spec in the
# audit folder; any other name is looked up in the skill's scripts folder.
export A11Y_CWD="\$(pwd -W 2>/dev/null || pwd)" NODE_PATH="$TW/node_modules" MSYS_NO_PATHCONV=1
if [ -f "\$1" ]; then script="\$(cd "\$(dirname "\$1")" && (pwd -W 2>/dev/null || pwd))/\$(basename "\$1")"; else script="$SKILL_SCRIPTS/\$1"; fi
cd "$TW" && exec node "\$script" "\${@:2}"
EOF
chmod +x a11y
node -e "for (const p of ['playwright','axe-core','html-validate','vnu-jar','pngjs']) console.log(p, require(p + '/package.json').version)"
java -version 2>&1 | head -1 || echo "Java missing — the Nu validator will not run"
echo "tools ready: $TW   wrapper: $TW/a11y"
