param([string]$EnvFile="")
$ErrorActionPreference="Stop"
Set-Location -LiteralPath $PSScriptRoot
if($EnvFile){$env:AURA_ENV_FILE=(Resolve-Path -LiteralPath $EnvFile).Path}
$env:APP_ENV="development"
$python=if(Test-Path -LiteralPath ".venv\Scripts\python.exe") {".venv\Scripts\python.exe"} else {"python"}
if(!(Test-Path -LiteralPath "frontend\dist\index.html")) {
    npm.cmd ci --prefix frontend
    if($LASTEXITCODE -ne 0){throw "Frontend install failed"}
    npm.cmd run build --prefix frontend
    if($LASTEXITCODE -ne 0){throw "Frontend build failed"}
}
& $python -m uvicorn main:app --app-dir codepart --host 127.0.0.1 --port 8000 --no-proxy-headers --no-access-log
