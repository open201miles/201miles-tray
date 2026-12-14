param(
    [string]$HostAddress = "127.0.0.1",
    [ValidateRange(1, 65535)]
    [int]$ControlPort = 8081,
    [ValidateRange(1, 65535)]
    [int]$GuiPort = 8000
)

# Resolve the interpreter and the legacy BACH checkout from the environment (no host-specific paths).
$pythonCmd = Get-Command pythonw.exe -ErrorAction SilentlyContinue
if (-not $pythonCmd) { throw "pythonw.exe not found on PATH." }
$bachDir = $env:BACH_REPO_DIR
if (-not $bachDir -and $env:ELLMOS_LOCAL_DEV_DIR) { $bachDir = Join-Path $env:ELLMOS_LOCAL_DEV_DIR "repos\bach" }
if (-not $bachDir) { throw "Set BACH_REPO_DIR (or ELLMOS_LOCAL_DEV_DIR) to the legacy BACH checkout." }
$trayScript = Join-Path $bachDir "system\hub\_services\chat\chat_tray.py"
if (-not (Test-Path -LiteralPath $trayScript)) { throw "Tray script not found: $trayScript" }
Start-Process -FilePath $pythonCmd.Source -ArgumentList @($trayScript, "--host", $HostAddress, "--port", "$ControlPort", "--gui-port", "$GuiPort", "--remote", "--brand", "mile200")
