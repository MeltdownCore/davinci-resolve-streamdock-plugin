# DaVinci Resolve Shortcuts - Windows key bridge for Stream Controller.
# Reads one JSON command per line from stdin, focuses Resolve when asked,
# sends the key combination and writes one JSON result per line to stdout.
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Console]::InputEncoding  = New-Object System.Text.UTF8Encoding($false)
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)

Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
namespace KeyBridge {
    public static class Native {
        [DllImport("user32.dll")] public static extern void keybd_event(byte bVk, byte bScan, uint dwFlags, UIntPtr dwExtraInfo);
        [DllImport("user32.dll")] public static extern uint MapVirtualKey(uint uCode, uint uMapType);
        [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
        [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
        [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr hWnd, int nCmdShow);
        [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr hWnd);
        [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint lpdwProcessId);
        [DllImport("user32.dll")] public static extern bool AttachThreadInput(uint idAttach, uint idAttachTo, bool fAttach);
        [DllImport("user32.dll")] public static extern bool BringWindowToTop(IntPtr hWnd);
        [DllImport("user32.dll")] public static extern IntPtr SetFocus(IntPtr hWnd);
        [DllImport("kernel32.dll")] public static extern uint GetCurrentThreadId();
    }
}
'@

$VK = @{
    'Ctrl' = 0x11; 'Alt' = 0x12; 'Shift' = 0x10; 'Win' = 0x5B; 'MacCtrl' = 0xA2
    'Space' = 0x20; 'Enter' = 0x0D; 'Tab' = 0x09; 'Backspace' = 0x08; 'Delete' = 0x2E
    'Insert' = 0x2D; 'Home' = 0x24; 'End' = 0x23; 'PageUp' = 0x21; 'PageDown' = 0x22
    'Up' = 0x26; 'Down' = 0x28; 'Left' = 0x25; 'Right' = 0x27; 'Esc' = 0x1B
    'Numpad0' = 0x60; 'Numpad1' = 0x61; 'Numpad2' = 0x62; 'Numpad3' = 0x63; 'Numpad4' = 0x64
    'Numpad5' = 0x65; 'Numpad6' = 0x66; 'Numpad7' = 0x67; 'Numpad8' = 0x68; 'Numpad9' = 0x69
    'NumpadMultiply' = 0x6A; 'NumpadAdd' = 0x6B; 'NumpadSubtract' = 0x6D
    'NumpadDecimal' = 0x6E; 'NumpadDivide' = 0x6F; 'NumpadEnter' = 0x0D
    ',' = 0xBC; '.' = 0xBE; '/' = 0xBF; '\' = 0xDC; ';' = 0xBA; "'" = 0xDE
    '[' = 0xDB; ']' = 0xDD; '-' = 0xBD; '=' = 0xBB; '`' = 0xC0
}
foreach ($c in [char[]]'ABCDEFGHIJKLMNOPQRSTUVWXYZ') { $VK[[string]$c] = [int]$c }
foreach ($d in 0..9) { $VK[[string]$d] = 0x30 + $d }
foreach ($n in 1..24) { $VK["F$n"] = 0x6F + $n }

$Extended = @('Delete','Insert','Home','End','PageUp','PageDown','Up','Down','Left','Right','NumpadEnter','NumpadDivide')
$Modifiers = @('Ctrl','Alt','Shift','Win','MacCtrl')

function Send-Key([int]$vk, [bool]$down, [bool]$isExtended) {
    $flags = 0
    if ($isExtended) { $flags = $flags -bor 1 }
    if (-not $down)  { $flags = $flags -bor 2 }
    $scan = [byte]([KeyBridge.Native]::MapVirtualKey([uint32]$vk, 0) -band 0xFF)
    [KeyBridge.Native]::keybd_event([byte]$vk, $scan, [uint32]$flags, [UIntPtr]::Zero)
}

function Test-Foreground([IntPtr]$hwnd) {
    return ([KeyBridge.Native]::GetForegroundWindow() -eq $hwnd)
}

function Wait-Foreground([IntPtr]$hwnd, [int]$tries) {
    for ($i = 0; $i -lt $tries; $i++) {
        if (Test-Foreground $hwnd) { return $true }
        Start-Sleep -Milliseconds 20
    }
    return (Test-Foreground $hwnd)
}

function Focus-Resolve {
    $procs = @(Get-Process -Name Resolve -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne [IntPtr]::Zero })
    if ($procs.Count -eq 0) { throw 'DaVinci Resolve is not running.' }
    $proc = $procs[0]
    $hwnd = [IntPtr]$proc.MainWindowHandle
    if ([KeyBridge.Native]::IsIconic($hwnd)) {
        [void][KeyBridge.Native]::ShowWindow($hwnd, 9)
        Start-Sleep -Milliseconds 80
    }
    if (Test-Foreground $hwnd) { return }

    $shell = $null
    try { $shell = New-Object -ComObject WScript.Shell; [void]$shell.AppActivate([int]$proc.Id) } catch { }
    if (Wait-Foreground $hwnd 12) { return }

    try { [void][KeyBridge.Native]::SetForegroundWindow($hwnd) } catch { }
    if (Wait-Foreground $hwnd 8) { return }

    $fg = [KeyBridge.Native]::GetForegroundWindow()
    $fgPid = [uint32]0
    $fgThread = [KeyBridge.Native]::GetWindowThreadProcessId($fg, [ref]$fgPid)
    $curThread = [KeyBridge.Native]::GetCurrentThreadId()
    try {
        if ($fgThread -ne 0) { [void][KeyBridge.Native]::AttachThreadInput($curThread, $fgThread, $true) }
        [void][KeyBridge.Native]::BringWindowToTop($hwnd)
        [void][KeyBridge.Native]::SetForegroundWindow($hwnd)
        [void][KeyBridge.Native]::SetFocus($hwnd)
    } catch { } finally {
        if ($fgThread -ne 0) { try { [void][KeyBridge.Native]::AttachThreadInput($curThread, $fgThread, $false) } catch { } }
    }
    if (Wait-Foreground $hwnd 15) { return }

    # Tapping Alt releases Windows' foreground lock so SetForegroundWindow can work.
    Send-Key 0x12 $true $false
    Send-Key 0x12 $false $false
    if ($null -ne $shell) { try { [void]$shell.AppActivate([int]$proc.Id) } catch { } }
    try { [void][KeyBridge.Native]::SetForegroundWindow($hwnd) } catch { }
    if (Wait-Foreground $hwnd 25) { return }
    throw 'Could not bring DaVinci Resolve to the front.'
}

function Send-Combo($cmd) {
    $tokens = @($cmd.keys | ForEach-Object { [string]$_ })
    if ($tokens.Count -eq 0) { throw 'No keys were configured for this key.' }
    $mods = @()
    $main = @()
    foreach ($t in $tokens) {
        if ($Modifiers -contains $t) { $mods += $t }
        elseif ($VK.ContainsKey($t)) { $main += $t }
        else { throw "Unknown key token: $t" }
    }
    if ($main.Count -eq 0) { throw 'The shortcut has no main key.' }

    $down = @()
    foreach ($m in @('Win','Ctrl','Alt','Shift','MacCtrl')) {
        if ($mods -contains $m) { $down += $m }
    }
    foreach ($m in $down) {
        Send-Key ([int]$VK[$m]) $true $false
        Start-Sleep -Milliseconds 6
    }
    foreach ($k in $main) {
        $isExt = $Extended -contains $k
        Send-Key ([int]$VK[$k]) $true $isExt
        Start-Sleep -Milliseconds 9
        Send-Key ([int]$VK[$k]) $false $isExt
        Start-Sleep -Milliseconds 6
    }
    [array]::Reverse($down)
    foreach ($m in $down) {
        Send-Key ([int]$VK[$m]) $false $false
        Start-Sleep -Milliseconds 6
    }
}

while ($true) {
    $line = [Console]::In.ReadLine()
    if ($null -eq $line) { break }
    if ([string]::IsNullOrWhiteSpace($line)) { continue }
    $cmd = $null
    try {
        $cmd = $line | ConvertFrom-Json
    } catch {
        [Console]::Out.WriteLine('{"id":-1,"ok":false,"error":"Bad command JSON"}')
        [Console]::Out.Flush()
        continue
    }
    try {
        if ($cmd.focus) {
            Focus-Resolve
            Start-Sleep -Milliseconds 110
        }
        Send-Combo $cmd
        Start-Sleep -Milliseconds 25
        [Console]::Out.WriteLine((@{ id = $cmd.id; ok = $true } | ConvertTo-Json -Compress))
    } catch {
        $msg = $_.Exception.Message
        if (-not $msg) { $msg = 'Unknown key bridge error.' }
        [Console]::Out.WriteLine((@{ id = $cmd.id; ok = $false; error = $msg } | ConvertTo-Json -Compress))
    }
    [Console]::Out.Flush()
}
