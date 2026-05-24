$ErrorActionPreference = "Stop"

function Find-Python {
  $cmds = @("python", "py")
  foreach ($c in $cmds) {
    try {
      $p = (Get-Command $c -ErrorAction Stop).Source
      if ($p) { return $c }
    } catch {}
  }
  return $null
}

function Ensure-Python {
  $py = Find-Python
  if ($py) { return $py }

  # Best-effort install via winget (no admin usually needed)
  try {
    $winget = (Get-Command winget -ErrorAction Stop).Source
    if ($winget) {
      Write-Host "Python не найден. Пытаюсь установить через winget..."
      winget install -e --id Python.Python.3.11 --accept-source-agreements --accept-package-agreements
      $py2 = Find-Python
      if ($py2) { return $py2 }
    }
  } catch {}

  throw "Python не найден. Установите Python 3.11+ и включите 'Add Python to PATH'."
}

$PY = Ensure-Python

if (-not (Test-Path ".venv")) {
  & $PY -m venv .venv
}

& .\.venv\Scripts\python -m pip install --upgrade pip
& .\.venv\Scripts\python -m pip install -r ..\requirements.txt

$env:PYTHONPATH = (Resolve-Path ".").Path
& .\.venv\Scripts\python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

