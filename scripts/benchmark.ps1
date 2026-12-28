# BloodCam benchmark: records a fixed clip through the CLI and samples the process while it runs.
#
# Usage:
#   pwsh -File scripts/benchmark.ps1
#   pwsh -File scripts/benchmark.ps1 -Seconds 10 -Fps 60 -Size 1920x1200 -Bitrate 8000k
#
# Output:
#   docs/bench/result-<UTC date>.json  - every measured number for this run
#   docs/bench/results.md              - one markdown row appended per run
#
# Numbers are sampled from the running bloodcam.exe process: CPU is
# TotalProcessorTime delta over wall time (100% = one logical core busy),
# RAM is the peak WorkingSet64. Nothing is estimated.

param(
    [string]$Exe = "",
    [int]$Seconds = 10,
    [int]$Fps = 60,
    [string]$Size = "1920x1200",
    [string]$Bitrate = "8000k",
    [string]$OutDir = "docs/bench",
    [string]$Label = ""
)

$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $PSScriptRoot
$utf8NoBom = New-Object System.Text.UTF8Encoding($false)

function Write-Utf8([string]$Path, [string[]]$Lines) {
    [System.IO.File]::WriteAllLines($Path, $Lines, $utf8NoBom)
}

if ([string]::IsNullOrEmpty($Exe)) {
    foreach ($candidate in @("bloodcam.exe", ".blood-win\bloodcam.exe")) {
        $path = Join-Path $repo $candidate
        if (Test-Path $path) { $Exe = $path; break }
    }
}
if ([string]::IsNullOrEmpty($Exe) -or -not (Test-Path $Exe)) {
    throw "bloodcam.exe not found. Build it first: python scripts/windows_toolchain.py build -o bloodcam.exe"
}
$Exe = (Resolve-Path $Exe).Path
$outDirPath = Join-Path $repo $OutDir
New-Item -ItemType Directory -Force -Path $outDirPath | Out-Null

$stamp = (Get-Date).ToUniversalTime().ToString("yyyy-MM-dd")
$avi = Join-Path ([System.IO.Path]::GetTempPath()) ("bloodcam-bench-" + [guid]::NewGuid().ToString("N") + ".avi")
$log = Join-Path ([System.IO.Path]::GetTempPath()) ("bloodcam-bench-" + [guid]::NewGuid().ToString("N") + ".log")

$recordArgs = @("record", "--out", $avi, "--fps", "$Fps", "--bitrate", $Bitrate, "--size", $Size, "--duration", "$Seconds", "--quiet")
Write-Host "run: $Exe $($recordArgs -join ' ')"

$clock = [System.Diagnostics.Stopwatch]::StartNew()
$proc = Start-Process -FilePath $Exe -ArgumentList $recordArgs -PassThru -RedirectStandardOutput $log -NoNewWindow
$peakWs = 0L
$lastCpu = [TimeSpan]::Zero
$sampleCpu = [TimeSpan]::Zero
$lastSampleAt = $clock.Elapsed.TotalSeconds

while (-not $proc.HasExited) {
    try {
        $proc.Refresh()
        if ($proc.WorkingSet64 -gt $peakWs) { $peakWs = $proc.WorkingSet64 }
        $cpu = $proc.TotalProcessorTime
        $now = $clock.Elapsed.TotalSeconds
        $dt = $now - $lastSampleAt
        if ($dt -gt 0) {
            $dcpu = ($cpu - $lastCpu).TotalSeconds
            if ($dcpu -ge 0) { $sampleCpu = $sampleCpu + [TimeSpan]::FromSeconds($dcpu) }
        }
        $lastCpu = $cpu
        $lastSampleAt = $now
    } catch { }
    Start-Sleep -Milliseconds 200
}
$clock.Stop()
$proc.WaitForExit()

$wallSeconds = [Math]::Max($clock.Elapsed.TotalSeconds, 0.001)
$cpuSeconds = $sampleCpu.TotalSeconds
$logText = if (Test-Path $log) { Get-Content -Raw $log } else { "" }

$frames = 0
$bytes = 0
$recordedMs = 0
if ($logText -match "\((\d+) frames, (\d+) bytes, (\d+) ms\)") {
    $frames = [int]$Matches[1]
    $bytes = [int]$Matches[2]
    $recordedMs = [int]$Matches[3]
}
if (-not (Test-Path $avi)) {
    throw "recording failed; log:`n$logText"
}
if ($bytes -eq 0) { $bytes = (Get-Item $avi).Length }

$logical = [Environment]::ProcessorCount
$cpuOneCore = [Math]::Round(100.0 * $cpuSeconds / $wallSeconds, 1)
$cpuMachine = [Math]::Round($cpuOneCore / $logical, 1)
$effectiveFps = if ($recordedMs -gt 0) { [Math]::Round($frames / ($recordedMs / 1000.0), 1) } else { 0 }
$mbps = if ($recordedMs -gt 0) { [Math]::Round(($bytes * 8.0) / ($recordedMs / 1000.0) / 1e6, 2) } else { 0 }
$peakMb = [Math]::Round($peakWs / 1MB, 1)
$exeSha = (Get-FileHash -Algorithm SHA256 -Path $Exe).Hash.ToLower()

$cpuName = (Get-CimInstance Win32_Processor | Select-Object -First 1).Name.Trim()
$cores = (Get-CimInstance Win32_Processor | Select-Object -First 1).NumberOfCores
$os = (Get-CimInstance Win32_OperatingSystem).Caption
$osBuild = (Get-CimInstance Win32_OperatingSystem).Version
$ramGb = [Math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB, 1)
$toolchain = if ($env:BLOOD_TOOLCHAIN) { $env:BLOOD_TOOLCHAIN } else { "0.0.25" }
$version = (& $Exe --version | Select-Object -First 1).Trim()
$num = 0
if ($version -match "(\d+\.\d+\.\d+)") { $num = $Matches[1] }

$result = [ordered]@{
    schema      = "bloodcam-bench/1"
    date_utc    = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
    label       = $Label
    host        = [ordered]@{
        machine  = $env:COMPUTERNAME
        cpu      = $cpuName
        cores    = $cores
        logical  = $logical
        ram_gb   = $ramGb
        os       = "$os ($osBuild)"
    }
    tool        = [ordered]@{
        app          = $version
        version      = $num
        exe_sha256   = $exeSha
        blood        = $toolchain
        encoder      = "mjpeg 4:2:0 (pkg/image jpeg_encode_420)"
        container    = "avi"
    }
    command     = "bloodcam.exe record --out <tmp>.avi --fps $Fps --bitrate $Bitrate --size $Size --duration $Seconds --quiet"
    settings    = [ordered]@{
        size         = $Size
        fps          = $Fps
        bitrate      = $Bitrate
        duration_s   = $Seconds
    }
    results     = [ordered]@{
        frames                    = $frames
        recorded_ms               = $recordedMs
        wall_s                    = [Math]::Round($wallSeconds, 2)
        effective_fps             = $effectiveFps
        output_bytes              = $bytes
        output_mb                 = [Math]::Round($bytes / 1MB, 2)
        output_mbps               = $mbps
        avg_cpu_percent_one_core  = $cpuOneCore
        avg_cpu_percent_machine   = $cpuMachine
        peak_working_set_mb       = $peakMb
    }
    notes       = "CPU sampled from TotalProcessorTime over wall time (100% = one logical core). RAM is peak WorkingSet64. effective_fps is captured frames / recorded time; when it is below fps the machine could not encode every tick."
}

$jsonPath = Join-Path $outDirPath ("result-$stamp-" + $Size + "-" + $Fps + "fps.json")
[System.IO.File]::WriteAllText($jsonPath, ($result | ConvertTo-Json -Depth 6), $utf8NoBom)

$row = "| $stamp | $($result.settings.size) | $Fps | $Seconds s | $frames | $effectiveFps | $([Math]::Round($bytes / 1MB, 2)) MB | $mbps Mbps | $cpuOneCore% (one core) / $cpuMachine% (machine) | $peakMb MB | $exeSha |"
$md = Join-Path $outDirPath "results.md"
if (-not (Test-Path $md)) {
    @(
        "# BloodCam benchmark results",
        "",
        "One row per run of ``scripts/benchmark.ps1``. Hardware and method: [README.md](README.md).",
        "",
        "| Date (UTC) | Size | Target fps | Duration | Frames | Effective fps | Output | Bitrate | Avg CPU | Peak RAM | exe SHA-256 |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: | --- |"
    ) | ForEach-Object { $_ } | Set-Variable headerLines
    Write-Utf8 $md $headerLines
}
[System.IO.File]::AppendAllText($md, $row + "`r`n", $utf8NoBom)

Remove-Item -Force -ErrorAction SilentlyContinue $avi, $log

Write-Host ""
Write-Host "result : $jsonPath"
Write-Host "row    : $row"
Write-Host "machine: $cpuName, $cores cores / $logical threads, $ramGb GB RAM, $os $osBuild"
