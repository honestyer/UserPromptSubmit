$ErrorActionPreference = "Stop"
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path

if (Get-Command py -ErrorAction SilentlyContinue) {
  & py -3 (Join-Path $scriptDir "uninstall.py")
} elseif (Get-Command python -ErrorAction SilentlyContinue) {
  & python (Join-Path $scriptDir "uninstall.py")
} else {
  throw "Python 3 not found. Please install Python 3 first."
}
