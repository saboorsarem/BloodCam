# BloodCam demo clips: records the screen with bloodcam.exe itself while driving the app.
#
# Usage (from the repository root, on an interactive Windows desktop):
#   pwsh -File scripts/make-demo.ps1            # both clips -> docs/demo/*.mp4
#   pwsh -File scripts/make-demo.ps1 -Mode screen
#   pwsh -File scripts/make-demo.ps1 -Mode window
#
# What it does:
#   screen-mode.mp4  - launches the GUI, presses Record and Stop in Screen mode while a
#                      second bloodcam.exe records the whole desktop.
#   window-mode.mp4  - launches the GUI, switches to Window, picks a row from the window
#                      list, presses Record and Stop, again captured by a second
#                      bloodcam.exe recording the desktop.
#
# The raw capture is an AVI written by bloodcam.exe. If ffmpeg is on PATH the clip is
# transcoded to H.264 MP4 (1280 px wide, yuv420p, faststart) for the README; without
# ffmpeg the AVI is kept and reported.
#
# The clip is staged: the GUI starts from default settings (settings.json is removed)
# and a Notepad window showing README.md is maximized behind it, so the recording shows
# the product instead of whatever the machine had on screen.

param(
    [string]$Exe = "",
    [ValidateSet("screen", "window", "all")]
    [string]$Mode = "all",
    [string]$OutDir = "docs/demo",
    [int]$CaptureSeconds = 14,
    [int]$HoldSeconds = 5,
    [int]$Width = 1280,
    [string]$Backdrop = "README.md",
    [switch]$NoBackdrop
)

$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $PSScriptRoot
if ([string]::IsNullOrEmpty($Exe)) {
    foreach ($candidate in @("bloodcam.exe", ".blood-win\bloodcam.exe")) {
        $p = Join-Path $repo $candidate
        if (Test-Path $p) { $Exe = $p; break }
    }
}
if ([string]::IsNullOrEmpty($Exe) -or -not (Test-Path $Exe)) {
    throw "bloodcam.exe not found. Build it first: python scripts/windows_toolchain.py build -o bloodcam.exe"
}
$Exe = (Resolve-Path $Exe).Path
$outDirPath = Join-Path $repo $OutDir
New-Item -ItemType Directory -Force -Path $outDirPath | Out-Null

Add-Type @"
using System;
using System.Runtime.InteropServices;
public class Demo {
  [StructLayout(LayoutKind.Sequential)] public struct RECT { public int L, T, R, B; }
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int X, int Y);
  [DllImport("user32.dll")] public static extern void mouse_event(uint f, uint dx, uint dy, uint d, UIntPtr e);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int cx, int cy, uint flags);
  [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int n);
}
"@
[Demo]::SetProcessDPIAware() | Out-Null

# Button centres as fractions of the GUI window rectangle (layout: 560 x 760 logical).
$FRAC = @{
    screenSegment  = @(0.093, 0.145)
    windowSegment  = @(0.271, 0.145)
    row1           = @(0.120, 0.328)
    row4           = @(0.120, 0.440)
    recordScreen   = @(0.120, 0.435)
    recordWindow   = @(0.120, 0.795)
}

function Start-Backdrop {
    if ($NoBackdrop) { return $null }
    $path = Join-Path $repo $Backdrop
    if (-not (Test-Path $path)) { return $null }
    $note = Start-Process -FilePath "notepad.exe" -ArgumentList @($path) -PassThru
    for ($i = 0; $i -lt 40; $i++) {
        Start-Sleep -Milliseconds 200
        $note.Refresh()
        if ($note.MainWindowHandle -ne [IntPtr]::Zero) { break }
    }
    [Demo]::ShowWindow($note.MainWindowHandle, 3) | Out-Null
    Start-Sleep -Milliseconds 500
    return $note
}

function Reset-Settings {
    $settings = Join-Path $env:APPDATA "BloodCam\settings.json"
    if (Test-Path $settings) { Remove-Item -Force $settings }
}

function Start-Gui {
    $proc = Start-Process -FilePath $Exe -ArgumentList @("gui") -PassThru -WindowStyle Normal
    for ($i = 0; $i -lt 40; $i++) {
        Start-Sleep -Milliseconds 250
        $proc.Refresh()
        if ($proc.MainWindowHandle -ne [IntPtr]::Zero) { break }
    }
    Start-Sleep -Milliseconds 900
    [Demo]::SetWindowPos($proc.MainWindowHandle, [IntPtr](-1), 0, 0, 0, 0, 0x0003) | Out-Null
    [Demo]::SetForegroundWindow($proc.MainWindowHandle) | Out-Null
    Start-Sleep -Milliseconds 600
    # Neutral click on the heading: the first click on an inactive window only activates it.
    $r = Get-GuiRect $proc
    [Demo]::SetCursorPos([int]($r.L + ($r.R - $r.L) * 0.5), [int]($r.T + ($r.B - $r.T) * 0.055)) | Out-Null
    Start-Sleep -Milliseconds 150
    [Demo]::mouse_event(2, 0, 0, 0, [UIntPtr]::Zero)
    Start-Sleep -Milliseconds 60
    [Demo]::mouse_event(4, 0, 0, 0, [UIntPtr]::Zero)
    Start-Sleep -Milliseconds 300
    return $proc
}

function Get-GuiRect($proc) {
    $r = New-Object Demo+RECT
    [Demo]::GetWindowRect($proc.MainWindowHandle, [ref]$r) | Out-Null
    return $r
}

function Click-Frac($proc, [string]$name) {
    $r = Get-GuiRect $proc
    $w = $r.R - $r.L
    $h = $r.B - $r.T
    $fx = $FRAC[$name][0]
    $fy = $FRAC[$name][1]
    $x = [int]($r.L + $w * $fx)
    $y = [int]($r.T + $h * $fy)
    [Demo]::SetCursorPos($x, $y) | Out-Null
    Start-Sleep -Milliseconds 180
    [Demo]::mouse_event(2, 0, 0, 0, [UIntPtr]::Zero)
    Start-Sleep -Milliseconds 60
    [Demo]::mouse_event(4, 0, 0, 0, [UIntPtr]::Zero)
    Start-Sleep -Milliseconds 350
}

function Get-MonitorSize {
    $line = & $Exe list-sources | Select-String -Pattern "^\s*\[0\]\s+(\d+)x(\d+)" | Select-Object -First 1
    if ($line -and $line.Matches.Count -gt 0) {
        return "$($line.Matches[0].Groups[1].Value)x$($line.Matches[0].Groups[2].Value)"
    }
    return "1920x1200"
}

function Start-DesktopCapture([string]$raw) {
    # Capture the whole monitor so the clip can be cropped to the app window afterwards.
    $size = Get-MonitorSize
    $args = @("record", "--out", $raw, "--fps", "30", "--bitrate", "6000k", "--size", $size, "--duration", "$CaptureSeconds", "--quiet")
    Write-Host "capture: $Exe $($args -join ' ')"
    return Start-Process -FilePath $Exe -ArgumentList $args -PassThru -WindowStyle Hidden
}

function Stop-Proc($proc) {
    try { if ($proc -and -not $proc.HasExited) { $proc.Kill(); $proc.WaitForExit(4000) | Out-Null } } catch { }
}

function Convert-Clip([string]$raw, [string]$mp4, $rect, [double]$heightFraction = 1.0) {
    $ffmpeg = Get-Command ffmpeg -ErrorAction SilentlyContinue
    if (-not $ffmpeg) {
        Write-Host "ffmpeg not found on PATH; keeping the raw AVI at $raw"
        return $false
    }
    # Crop the raw desktop capture down to the BloodCam window so the clip shows the
    # product only; pad a little so the window frame stays visible.
    $pad = 12
    $cw = ($rect.R - $rect.L) + 2 * $pad
    $ch = ($rect.B - $rect.T) + 2 * $pad
    $cx = [Math]::Max(0, $rect.L - $pad)
    $cy = [Math]::Max(0, $rect.T - $pad)
    $cw = $cw - ($cx - ($rect.L - $pad))
    $ch = $ch - ($cy - ($rect.T - $pad))
    $cw = $cw - ($cw % 2)
    $ch = $ch - ($ch % 2)
    if ($heightFraction -lt 1.0) {
        $ch = [Math]::Max(200, [int]($ch * $heightFraction))
        $ch = $ch - ($ch % 2)
    }
    $vf = "crop=${cw}:${ch}:${cx}:${cy},scale=${Width}:-2:flags=lanczos"
    & $ffmpeg.Source -y -loglevel error -i $raw -an -vf $vf -c:v libx264 -preset medium -crf 28 -pix_fmt yuv420p -movflags +faststart $mp4
    if ($LASTEXITCODE -ne 0) { throw "ffmpeg failed for $mp4" }
    return $true
}

function New-Clip([string]$name, [scriptblock]$drive, [double]$heightFraction = 1.0) {
    $raw = Join-Path ([System.IO.Path]::GetTempPath()) ("bloodcam-demo-" + $name + ".avi")
    $mp4 = Join-Path $outDirPath ($name + ".mp4")
    if (Test-Path $raw) { Remove-Item -Force $raw }
    Write-Host "== $name =="
    Reset-Settings
    $backdrop = Start-Backdrop
    $capture = Start-DesktopCapture $raw
    Start-Sleep -Milliseconds 600
    $gui = Start-Gui
    $rect = Get-GuiRect $gui
    try {
        & $drive $gui
    } finally {
        Start-Sleep -Milliseconds 400
        Stop-Proc $gui
        Stop-Proc $backdrop
        if ($capture -and -not $capture.HasExited) { $capture.WaitForExit(($CaptureSeconds + 4) * 1000) | Out-Null }
        Stop-Proc $capture
    }
    if (-not (Test-Path $raw)) { Write-Host "capture exited: $($capture.HasExited) code=$($capture.ExitCode)"; throw "desktop capture failed for $name" }
    if (Convert-Clip $raw $mp4 $rect $heightFraction) {
        Remove-Item -Force $raw
        Write-Host "wrote $mp4 ($([Math]::Round((Get-Item $mp4).Length / 1MB, 2)) MB)"
    }
}

if ($Mode -eq "all" -or $Mode -eq "screen") {
    # Screen mode fits in the top part of the window; crop off the empty lower area.
    New-Clip "screen-mode" {
        param($gui)
        Start-Sleep -Milliseconds 700
        Click-Frac $gui "recordScreen"
        Start-Sleep -Seconds $HoldSeconds
        Click-Frac $gui "recordScreen"
        Start-Sleep -Milliseconds 600
    } 0.64
}

if ($Mode -eq "all" -or $Mode -eq "window") {
    New-Clip "window-mode" {
        param($gui)
        Start-Sleep -Milliseconds 700
        Click-Frac $gui "windowSegment"
        Start-Sleep -Milliseconds 900
        Click-Frac $gui "row4"
        Start-Sleep -Milliseconds 500
        Click-Frac $gui "recordWindow"
        Start-Sleep -Seconds $HoldSeconds
        Click-Frac $gui "recordWindow"
        Start-Sleep -Milliseconds 600
    }
}

Write-Host "done: $outDirPath"
