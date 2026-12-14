param(
    [string]$HostAddress = "127.0.0.1",
    [ValidateRange(1, 65535)]
    [int]$ControlPort = 8081,
    [ValidateRange(1, 65535)]
    [int]$GuiPort = 8000
)

if ([Uri]::CheckHostName($HostAddress) -eq [UriHostNameType]::Unknown) {
    throw "HostAddress must be a hostname or IP address."
}

$guiUri = [UriBuilder]::new("http", $HostAddress, $GuiPort).Uri
$launcher = Join-Path $PSScriptRoot "start_ocean_tray.cmd"
& $launcher --host $guiUri.Host --port $ControlPort --gui-url $guiUri.AbsoluteUri
exit $LASTEXITCODE
