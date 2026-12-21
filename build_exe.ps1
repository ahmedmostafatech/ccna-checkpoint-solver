$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Python = Join-Path $Root '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $Python)) {
    $pythonCommand = Get-Command python -ErrorAction Stop
    $Python = $pythonCommand.Source
}

$DistDir = Join-Path $Root 'dist'
$BuildDir = Join-Path $Root 'build'
$SolverDir = Join-Path $DistDir 'solve_now'
$GuiDir = Join-Path $DistDir 'CCNA Checkpoint Solver'
$DistPrefix = [IO.Path]::GetFullPath($DistDir).TrimEnd('\') + '\'

function Remove-BuildOutput([string] $Target) {
    $fullTarget = [IO.Path]::GetFullPath($Target)
    if (-not $fullTarget.StartsWith($DistPrefix, [StringComparison]::OrdinalIgnoreCase)) {
        throw "Refusing to remove a path outside dist: $fullTarget"
    }
    if (Test-Path -LiteralPath $fullTarget) {
        Remove-Item -LiteralPath $fullTarget -Recurse -Force
    }
}

Push-Location $Root
try {
    Write-Host 'Installing project requirements and PyInstaller...'
    & $Python -m pip install -r (Join-Path $Root 'requirements.txt')
    if ($LASTEXITCODE -ne 0) { throw 'pip install -r requirements.txt failed.' }
    & $Python -m pip install pyinstaller
    if ($LASTEXITCODE -ne 0) { throw 'PyInstaller installation failed.' }

    New-Item -ItemType Directory -Force -Path $DistDir, $BuildDir | Out-Null
    Remove-BuildOutput $SolverDir
    Remove-BuildOutput $GuiDir

    Write-Host 'Building console solver...'
    $SolverArgs = @(
        '--noconfirm', '--clean', '--onedir', '--console',
        '--python-option', 'u', '--name', 'solve_now', '--distpath', $DistDir,
        '--workpath', (Join-Path $BuildDir 'solver'),
        '--specpath', (Join-Path $BuildDir 'solver-spec'),
        '--add-data', ((Join-Path $Root 'data') + ';data'),
        '--collect-all', 'playwright', '--collect-all', 'rapidfuzz',
        (Join-Path $Root 'solve_now.py')
    )
    & $Python -m PyInstaller @SolverArgs
    if ($LASTEXITCODE -ne 0) { throw 'Solver PyInstaller build failed.' }

    Write-Host 'Building CustomTkinter GUI...'
    $GuiArgs = @(
        '--noconfirm', '--clean', '--onedir', '--windowed',
        '--name', 'CCNA Checkpoint Solver', '--distpath', $DistDir,
        '--workpath', (Join-Path $BuildDir 'gui'),
        '--specpath', (Join-Path $BuildDir 'gui-spec'),
        '--add-data', ((Join-Path $Root 'data') + ';data'),
        '--add-data', ((Join-Path $Root 'requirements.txt') + ';.'),
        '--collect-all', 'customtkinter',
        (Join-Path $Root 'gui.py')
    )
    & $Python -m PyInstaller @GuiArgs
    if ($LASTEXITCODE -ne 0) { throw 'GUI PyInstaller build failed.' }

    $BundledSolver = Join-Path $GuiDir 'solver'
    Move-Item -LiteralPath $SolverDir -Destination $BundledSolver
    $GuiExe = Join-Path $GuiDir 'CCNA Checkpoint Solver.exe'
    $SolverExe = Join-Path $BundledSolver 'solve_now.exe'
    if (-not (Test-Path -LiteralPath $GuiExe) -or
        -not (Test-Path -LiteralPath $SolverExe) -or
        -not (Test-Path -LiteralPath (Join-Path $GuiDir '_internal\data\answers.json'))) {
        throw 'Build completed but a required GUI, solver, or answer-bank file is missing.'
    }
    Write-Host "GUI:    $GuiExe"
    Write-Host "Solver: $SolverExe"
}
finally {
    Pop-Location
}
