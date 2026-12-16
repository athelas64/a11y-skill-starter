<#
  status_window.ps1 — the status window of an unattended NVDA run (a11y-nvda).

  Started by `nvda_drive.py nvda-start` (or `nvda_drive.py status-window start`); fed by the status file that
  nvda_drive.py keeps up to date (~/.cache/a11y-nvda/run/status.json): browser n/m, part, scenario n/m, step, keys
  done / planned, estimated end, a free note. It also shows the last NVDA utterances from NVDA's own log
  (%TEMP%\nvda.log, "Speaking [...]" lines only — keys are never shown).

  It never takes the focus (WS_EX_NOACTIVATE + ShowWithoutActivation, tool window, not in the taskbar), so it cannot
  steal keys from the browser NVDA is driving. Compact (about 480 x 300 px, scaled for DPI): top-right corner of the
  second screen; with one screen, bottom-right corner of the primary one — `nvda_drive.py shot` hides it for the moment
  of each screenshot. Every line is its own double-buffered label, redrawn only when its text changes (no blinking).
  The header is red while NVDA runs, grey otherwise. It closes itself when the stop file exists, -CloseAfterDoneMin
  minutes after the run reports "done", after -MaxHours, or when closed with the mouse.

    powershell -NoProfile -ExecutionPolicy Bypass -File status_window.ps1 -StatusFile <path> [-StopFile <path>]
#>
param(
  [Parameter(Mandatory = $true)][string]$StatusFile,
  [string]$StopFile = '',
  [int]$Screen = -1,             # index into AllScreens; -1 = first non-primary screen, else the primary
  [double]$MaxHours = 4,
  [double]$CloseAfterDoneMin = 15,
  [int]$Lines = 5
)
$ErrorActionPreference = 'Stop'
if (-not $StopFile) { $StopFile = [IO.Path]::ChangeExtension($StatusFile, '.stop') }
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
Add-Type -ReferencedAssemblies System.Windows.Forms, System.Drawing -TypeDefinition @"
using System.Windows.Forms;
public class NoActivateForm : Form {
  public NoActivateForm() { DoubleBuffered = true; }
  protected override bool ShowWithoutActivation { get { return true; } }
  protected override CreateParams CreateParams {
    get { CreateParams cp = base.CreateParams; cp.ExStyle |= 0x08000000 | 0x00000080 | 0x00000008; return cp; } // NOACTIVATE | TOOLWINDOW | TOPMOST
  }
}
public class BufferedLabel : Label {
  public BufferedLabel() {
    DoubleBuffered = true;
    SetStyle(ControlStyles.OptimizedDoubleBuffer | ControlStyles.AllPaintingInWmPaint | ControlStyles.UserPaint, true);
  }
}
public class BufferedBar : Panel {
  public double Value;
  public BufferedBar() { DoubleBuffered = true; SetStyle(ControlStyles.OptimizedDoubleBuffer | ControlStyles.AllPaintingInWmPaint | ControlStyles.UserPaint, true); }
  protected override void OnPaint(PaintEventArgs e) {
    e.Graphics.Clear(System.Drawing.Color.FromArgb(60, 60, 60));
    int w = (int)(ClientSize.Width * System.Math.Max(0, System.Math.Min(1, Value)));
    using (var b = new System.Drawing.SolidBrush(System.Drawing.Color.FromArgb(90, 170, 90))) e.Graphics.FillRectangle(b, 0, 0, w, ClientSize.Height);
  }
}
"@
if (Test-Path $StopFile) { Remove-Item $StopFile -Force }
$started = Get-Date
$logFile = Join-Path $env:TEMP 'nvda.log'

# --- placement: compact, DPI-scaled, never on top of the tested browser if a second screen exists
$screens = [System.Windows.Forms.Screen]::AllScreens
$second = $screens | Where-Object { -not $_.Primary } | Select-Object -First 1
$scr = if ($Screen -ge 0 -and $Screen -lt $screens.Count) { $screens[$Screen] } elseif ($second) { $second } else { [System.Windows.Forms.Screen]::PrimaryScreen }
$wa = $scr.WorkingArea
$form = New-Object NoActivateForm
$form.AutoScaleMode = 'Dpi'
$scale = $form.DeviceDpi / 96.0
$w = [int](480 * $scale); $h = [int](300 * $scale)
$w = [Math]::Min($w, $wa.Width - 20); $h = [Math]::Min($h, $wa.Height - 20)
$m = [int](10 * $scale)
$x = $wa.X + $wa.Width - $w - $m
$y = if ($second -and $scr -eq $second) { $wa.Y + $m } else { $wa.Y + $wa.Height - $h - $m }   # one screen: bottom-right
$form.Text = 'NVDA test – status'
$form.FormBorderStyle = 'FixedToolWindow'
$form.ShowInTaskbar = $false
$form.TopMost = $true
$form.StartPosition = 'Manual'
$form.SetBounds($x, $y, $w, $h)
$bg = [System.Drawing.Color]::FromArgb(24, 24, 24)
$form.BackColor = $bg
$red = [System.Drawing.Color]::FromArgb(150, 20, 20); $grey = [System.Drawing.Color]::FromArgb(70, 70, 70)
$yellow = [System.Drawing.Color]::FromArgb(255, 230, 140); $light = [System.Drawing.Color]::FromArgb(215, 215, 215)

function New-Line([int]$height, [float]$pt, [bool]$bold, $fore, $back) {
  $l = New-Object BufferedLabel
  $l.Dock = 'Top'; $l.Height = [int]($height * $scale); $l.Padding = New-Object System.Windows.Forms.Padding ([int](8 * $scale)), 0, ([int](8 * $scale)), 0
  $style = if ($bold) { [System.Drawing.FontStyle]::Bold } else { [System.Drawing.FontStyle]::Regular }
  $l.Font = New-Object System.Drawing.Font('Segoe UI', $pt, $style); $l.ForeColor = $fore; $l.BackColor = $back
  $l.TextAlign = 'MiddleLeft'; $l.AutoEllipsis = $true
  return $l
}
$head   = New-Line 34 11 $true ([System.Drawing.Color]::White) $grey
$where  = New-Line 26 10 $true $yellow $bg
$what   = New-Line 22 9 $false $light $bg
$barBox = New-Object System.Windows.Forms.Panel; $barBox.Dock = 'Top'; $barBox.Height = [int](14 * $scale); $barBox.Padding = New-Object System.Windows.Forms.Padding ([int](8 * $scale)), ([int](3 * $scale)), ([int](8 * $scale)), ([int](3 * $scale)); $barBox.BackColor = $bg
$bar = New-Object BufferedBar; $bar.Dock = 'Fill'; $barBox.Controls.Add($bar)
$count  = New-Line 22 9 $false $light $bg
$note   = New-Line 20 8.5 $false ([System.Drawing.Color]::FromArgb(170, 170, 170)) $bg
$speech = New-Object BufferedLabel
$speech.Dock = 'Fill'; $speech.BackColor = [System.Drawing.Color]::FromArgb(32, 32, 32); $speech.ForeColor = $light
$speech.Padding = New-Object System.Windows.Forms.Padding ([int](8 * $scale)), ([int](4 * $scale)), ([int](8 * $scale)), ([int](4 * $scale))
$speech.Font = New-Object System.Drawing.Font('Consolas', 8.5)
# Dock=Top stacks in reverse order of adding
foreach ($c in @($speech, $note, $count, $barBox, $what, $where, $head)) { $form.Controls.Add($c) }

function Set-IfChanged($ctl, [string]$text) { if ($ctl.Text -ne $text) { $ctl.Text = $text } }
function Read-Tail([string]$path, [int]$bytes) {
  if (-not (Test-Path $path)) { return '' }
  $fs = [System.IO.File]::Open($path, 'Open', 'Read', 'ReadWrite')
  try {
    $len = $fs.Length; $start = [Math]::Max(0, $len - $bytes); $fs.Seek($start, 'Begin') | Out-Null
    $buf = New-Object byte[] ($len - $start); [void]$fs.Read($buf, 0, $buf.Length)
    return [System.Text.Encoding]::UTF8.GetString($buf)
  } finally { $fs.Dispose() }
}
$NAMES = @{ 'chrome-portable' = 'Chrome'; 'chrome' = 'Chrome'; 'firefox-portable' = 'Firefox'; 'firefox' = 'Firefox' }

$script:lastLogLen = -1; $script:lastStatusWrite = [datetime]::MinValue; $script:doneAt = $null
$timer = New-Object System.Windows.Forms.Timer
$timer.Interval = 1000
$timer.Add_Tick({
  try {
    $now = Get-Date
    if ((Test-Path $StopFile) -or ($now - $started).TotalHours -gt $MaxHours) { $timer.Stop(); $form.Close(); return }
    $s = $null
    if (Test-Path $StatusFile) {
      $t = (Get-Item $StatusFile).LastWriteTime
      if ($t -ne $script:lastStatusWrite) { $script:lastStatusWrite = $t }
      try { $s = Get-Content $StatusFile -Raw -Encoding UTF8 | ConvertFrom-Json } catch { $s = $null }
    }
    $nvda = [bool](Get-Process -Name nvda -ErrorAction SilentlyContinue)
    $state = if ($s) { $s.state } else { 'waiting' }
    if ($state -eq 'done') { if (-not $script:doneAt) { $script:doneAt = $now } } else { $script:doneAt = $null }
    if ($script:doneAt -and ($now - $script:doneAt).TotalMinutes -gt $CloseAfterDoneMin) { $timer.Stop(); $form.Close(); return }
    if ($nvda) { Set-IfChanged $head 'NVDA test is running – do not touch the keyboard or mouse'; if ($head.BackColor -ne $red) { $head.BackColor = $red } }
    elseif ($state -eq 'done') { Set-IfChanged $head 'Done – the NVDA test has ended, you can use the computer'; if ($head.BackColor -ne $grey) { $head.BackColor = $grey } }
    else { Set-IfChanged $head 'NVDA is not running – waiting, you can use the computer'; if ($head.BackColor -ne $grey) { $head.BackColor = $grey } }
    if ($s) {
      $bn = if ($s.browser) { $NAMES[[string]$s.browser] } else { $null }; if (-not $bn -and $s.browser) { $bn = [string]$s.browser }
      $parts = @()
      if ($bn) { $parts += ($(if ($s.browser_count) { "$bn $($s.browser_index)/$($s.browser_count)" } else { $bn })) }
      if ($s.part) { $parts += ($(if ($s.part_count) { "part $($s.part) ($($s.part_index)/$($s.part_count))" } else { "part $($s.part)" })) }
      if ($s.scenario) { $parts += ($(if ($s.scenario_count) { "$($s.scenario) ($($s.scenario_index)/$($s.scenario_count))" } else { [string]$s.scenario })) }
      Set-IfChanged $where ($(if ($parts.Count) { $parts -join '  ·  ' } else { 'ready' }))
      Set-IfChanged $what ([string]$s.scenario_title)
      $frac = if ($s.keys_total -gt 0) { [double]$s.keys_done / [double]$s.keys_total } else { 0 }
      if ([Math]::Abs($bar.Value - $frac) -gt 0.001) { $bar.Value = $frac; $bar.Invalidate() }
      $c = @()
      if ($s.step) { $c += "step $($s.step)" }
      if ($s.keys_total -gt 0) { $c += "$($s.keys_done)/$($s.keys_total) keys" }
      if ($s.eta) { $c += "ends at about $($s.eta)" }
      Set-IfChanged $count ($c -join '  ·  ')
      Set-IfChanged $note ([string]$s.note)
    }
    $len = if (Test-Path $logFile) { (Get-Item $logFile).Length } else { 0 }
    if ($len -ne $script:lastLogLen) {
      $script:lastLogLen = $len
      $tail = Read-Tail $logFile 200000
      $out = New-Object System.Collections.Generic.List[string]; $tm = ''
      foreach ($ln in ($tail -split "`r?`n")) {
        if ($ln -match '^IO - speech\.speech\.speak \((\d\d:\d\d:\d\d)') { $tm = $Matches[1]; continue }
        if ($ln.StartsWith('Speaking [')) {
          $ln = [regex]::Replace($ln, "LangChangeCommand \('[^']*'\)", '')      # language switches are not speech
          $ps = [regex]::Matches($ln, "'((?:[^'\\]|\\.)*)'|""((?:[^""\\]|\\.)*)""") | ForEach-Object { if ($_.Groups[1].Success) { $_.Groups[1].Value } else { $_.Groups[2].Value } }
          $txt = (($ps -join ', ') -replace '\\n', ' / '); if ($txt) { $out.Add("$tm  $txt") }
        }
      }
      $last = if ($out.Count -gt $Lines) { $out.GetRange($out.Count - $Lines, $Lines) } else { $out }
      Set-IfChanged $speech (($last -join "`r`n"))
    }
  } catch { Set-IfChanged $note ('status error: ' + $_.Exception.Message) }
})
$form.Add_Shown({ $timer.Start() })
$form.Add_FormClosed({ $timer.Stop(); [System.Windows.Forms.Application]::ExitThread() })
$form.Show()
[System.Windows.Forms.Application]::Run()
