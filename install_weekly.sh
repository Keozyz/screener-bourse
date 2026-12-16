#!/bin/zsh
# Installe une tâche macOS (launchd) : mise à jour chaque samedi à 9h00.
# Désinstaller :  launchctl unload ~/Library/LaunchAgents/com.screener.sp500.plist && rm ~/Library/LaunchAgents/com.screener.sp500.plist
DIR="$(cd "$(dirname "$0")" && pwd)"
PLIST="$HOME/Library/LaunchAgents/com.screener.sp500.plist"
mkdir -p "$HOME/Library/LaunchAgents"
cat > "$PLIST" <<PL
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>com.screener.sp500</string>
  <key>ProgramArguments</key><array><string>/bin/zsh</string><string>$DIR/run_weekly.sh</string></array>
  <key>StartCalendarInterval</key><dict><key>Weekday</key><integer>6</integer><key>Hour</key><integer>9</integer><key>Minute</key><integer>0</integer></dict>
  <key>StandardErrorPath</key><string>$DIR/data/launchd.err</string>
</dict></plist>
PL
launchctl unload "$PLIST" 2>/dev/null
launchctl load "$PLIST" && echo "✅ Mise à jour planifiée chaque samedi à 9h00 (si le Mac est en veille à ce moment-là, elle se lance au réveil)."
