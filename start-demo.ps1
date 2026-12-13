param(
    [switch]$CreateOrganizer,
    [ValidateRange(1024, 65535)][int]$WebPort = 5173,
    [ValidateRange(1024, 65535)][int]$ApiPort = 8000
)

$ErrorActionPreference = 'Stop'
if ($WebPort -eq $ApiPort) { throw 'Порты интерфейса и API должны отличаться.' }

$backend = Join-Path $PSScriptRoot 'backend'
$frontend = Join-Path $PSScriptRoot 'frontend'
$node = (Get-Command node).Source
$python = Join-Path $backend '.venv/Scripts/python.exe'
if (!(Test-Path -LiteralPath $python)) {
    $bundled = Join-Path (Split-Path (Split-Path (Split-Path $node))) 'python/python.exe'
    $localDeps = Join-Path $PSScriptRoot '.deps'
    if ((Test-Path -LiteralPath $bundled) -and (Test-Path -LiteralPath (Join-Path $localDeps 'django'))) {
        $python = $bundled
        $env:PYTHONPATH = $localDeps
    } else {
        $python = (Get-Command python).Source
    }
}
if (!(Test-Path -LiteralPath (Join-Path $frontend 'node_modules/vite/bin/vite.js'))) {
    throw 'Сначала установите зависимости интерфейса по README.'
}

Push-Location $backend
try {
    & $python manage.py migrate --noinput
    if ($LASTEXITCODE) { exit $LASTEXITCODE }
    & $python manage.py seed_demo
    if ($LASTEXITCODE) { exit $LASTEXITCODE }
    if ($CreateOrganizer) {
        & $python manage.py createsuperuser
        if ($LASTEXITCODE) { exit $LASTEXITCODE }
    }
} finally {
    Pop-Location
}

$env:AGROSLED_API_TARGET = "http://127.0.0.1:$ApiPort"
$server = Start-Process -FilePath $python -WorkingDirectory $backend -ArgumentList @(
    'manage.py', 'runserver', "127.0.0.1:$ApiPort", '--noreload'
) -PassThru -WindowStyle Hidden

Push-Location $frontend
try {
    Write-Host "Квест: http://localhost:$WebPort/"
    Write-Host "Админ-панель: http://localhost:$WebPort/admin/"
    & $node node_modules/vite/bin/vite.js --host 0.0.0.0 --port $WebPort --strictPort
} finally {
    Pop-Location
    if (!$server.HasExited) { Stop-Process -Id $server.Id }
}
