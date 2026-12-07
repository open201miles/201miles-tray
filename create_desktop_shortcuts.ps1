# create_desktop_shortcuts.ps1 - Erstellt Desktop-Shortcuts fuer mile200 & mile201 Tray Steuerzentrale
$desktopPath = [System.Environment]::GetFolderPath('Desktop')
$wsh = New-Object -ComObject WScript.Shell

# 1. mile200 (Legacy BACH) Tray Shortcut
$bachCmd = Join-Path $PSScriptRoot "start_bach_tray.cmd"
$bachShortcutPath = Join-Path $desktopPath "mile200 Steuerzentrale (Tray).lnk"
$bachShortcut = $wsh.CreateShortcut($bachShortcutPath)
$bachShortcut.TargetPath = $bachCmd
$bachShortcut.WorkingDirectory = $PSScriptRoot
$bachShortcut.Description = "Startet den mile200 (Legacy BACH) System Tray Steuerungsdienst"
$bachShortcut.Save()
Write-Host "Erstellt: $bachShortcutPath"

# 2. mile201 Tray Shortcut
$oceanCmd = Join-Path $PSScriptRoot "start_ocean_tray.cmd"
$oceanShortcutPath = Join-Path $desktopPath "mile201 Steuerzentrale (Tray).lnk"
$oceanShortcut = $wsh.CreateShortcut($oceanShortcutPath)
$oceanShortcut.TargetPath = $oceanCmd
$oceanShortcut.WorkingDirectory = $PSScriptRoot
$oceanShortcut.Description = "Startet den mile201 System Tray Steuerungsdienst"
$buoyIcon = Join-Path $PSScriptRoot "assets\201miles-buoy.ico"
if (Test-Path $buoyIcon) {
    $oceanShortcut.IconLocation = "$buoyIcon,0"
}
$oceanShortcut.Save()
Write-Host "Erstellt: $oceanShortcutPath"
