param(
    [string]$ProjectPath = (Split-Path -Parent $PSScriptRoot)
)
$ErrorActionPreference = 'Stop'
$resolvedProject = (Resolve-Path -LiteralPath $ProjectPath).Path
if (-not (Test-Path -LiteralPath (Join-Path $resolvedProject 'setup.py'))) {
    throw "Veltra packaging files were not found in $resolvedProject"
}
$python = Get-Command python -ErrorAction SilentlyContinue
if (-not $python) { $python = Get-Command py -ErrorAction SilentlyContinue }
if (-not $python) { throw 'Python 3.11 or newer was not found. Install Python and retry.' }
$pythonArgs = if ($python.Name -eq 'py.exe' -or $python.Name -eq 'py') { @('-3', '-m', 'pip', 'install', '--user', '--editable', $resolvedProject) } else { @('-m', 'pip', 'install', '--user', '--editable', $resolvedProject) }
& $python.Source @pythonArgs
if ($LASTEXITCODE -ne 0) { throw 'The user-level Veltra CLI installation failed.' }
$scriptsPath = (& $python.Source -c "import sysconfig; print(sysconfig.get_path('scripts', 'nt_user'))" | Select-Object -Last 1).Trim()
$userPath = [Environment]::GetEnvironmentVariable('Path', 'User')
$pathParts = @($userPath -split ';' | Where-Object { $_ })
if ($pathParts -notcontains $scriptsPath) {
    [Environment]::SetEnvironmentVariable('Path', (($pathParts + $scriptsPath) -join ';'), 'User')
}
# This Windows environment blocks the generated setuptools PE console launcher.
# Use native text launchers, which invoke the installed Python module directly.
$blockedLauncher = Join-Path $scriptsPath 'veltra.exe'
if (Test-Path -LiteralPath $blockedLauncher) { Remove-Item -LiteralPath $blockedLauncher -Force }
$pythonCommand = '"' + $python.Source.Replace('"', '""') + '" -m veltra.cli'
[System.IO.File]::WriteAllText((Join-Path $scriptsPath 'veltra.cmd'), "@echo off`r`n$pythonCommand %*`r`n", [System.Text.Encoding]::ASCII)
$psLauncher = "& '$($python.Source.Replace("'", "''"))' -m veltra.cli @args`nexit `$LASTEXITCODE`n"
[System.IO.File]::WriteAllText((Join-Path $scriptsPath 'veltra.ps1'), $psLauncher, [System.Text.UTF8Encoding]::new($false))
$configPath = Join-Path $env:LOCALAPPDATA 'Veltra\config.json'
New-Item -ItemType Directory -Force -Path (Split-Path -Parent $configPath) | Out-Null
[System.IO.File]::WriteAllText($configPath, (@{ project = $resolvedProject } | ConvertTo-Json), [System.Text.UTF8Encoding]::new($false))
Write-Host "Installed Veltra for the current user. Executable directory: $scriptsPath"
Write-Host 'Open a new terminal, then run: veltra --version'
Write-Host 'The command name is case-insensitive on Windows PowerShell and Command Prompt.'
