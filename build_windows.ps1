[CmdletBinding()]
param(
  [string]$Version = "",
  [switch]$VersionAuto,
  [switch]$CleanIntermediates
)

$ErrorActionPreference = "Stop"
$base = Split-Path -Parent $MyInvocation.MyCommand.Path
$log = Join-Path $base "build.log"
"Build start: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')" | Out-File -FilePath $log -Encoding UTF8
$icon = Join-Path $base "app.ico"
if (-not (Test-Path $icon)) { $icon = Join-Path $base "icon.ico" }
if (-not (Test-Path $icon)) { $icon = Join-Path $base "favicon.ico" }
$iconArg = @()
if (Test-Path $icon) { $iconArg = @("--icon", $icon) }
$dist = Join-Path $base "dist"
$build = Join-Path $base "build"
$spec = $base
$stageDist = Join-Path $build "dist_stage"
$releaseRoot = Join-Path $base "release"
$releaseDir = Join-Path $releaseRoot "BatchRenamer_release"
$releasesRoot = Join-Path $base "releases"
$specFile = Join-Path $base "BatchRenamer.spec"
$pycacheDir = Join-Path $base "__pycache__"
$effectiveVersion = $Version
if (-not $effectiveVersion -and $VersionAuto) {
  $effectiveVersion = "v" + (Get-Date -Format "yyyy.MM.dd-HHmmss")
}
$effectiveVersion = $effectiveVersion.Trim()
$oldPreference = $ErrorActionPreference
$ErrorActionPreference = "Continue"
$pythonExe = (Get-Command python -ErrorAction SilentlyContinue).Source
$usePyLauncher = $false
if ($pythonExe -and $pythonExe -like "*WindowsApps*") {
  $pythonExe = $null
}
if (-not $pythonExe) {
  $py = (Get-Command py -ErrorAction SilentlyContinue).Source
  if ($py) {
    $usePyLauncher = $true
  }
}
if (-not $pythonExe -and -not $usePyLauncher) {
  $candidates = @(
    "C:\Users\Administrator\python-sdk\python3.13.2\python.exe",
    "$env:LocalAppData\Programs\Python\Python311\python.exe",
    "$env:LocalAppData\Programs\Python\Python312\python.exe",
    "$env:LocalAppData\Programs\Python\Python310\python.exe",
    "$env:ProgramFiles\Python311\python.exe",
    "$env:ProgramFiles\Python312\python.exe",
    "$env:ProgramFiles\Python310\python.exe"
  )
  foreach ($item in $candidates) {
    if (Test-Path $item) { $pythonExe = $item; break }
  }
}
if (-not $pythonExe -and -not $usePyLauncher) {
  "Python not found in PATH" | Out-File -FilePath $log -Encoding UTF8 -Append
  exit 1
}
if ($usePyLauncher) {
  "Python path: $py -3" | Out-File -FilePath $log -Encoding UTF8 -Append
} else {
  "Python path: $pythonExe" | Out-File -FilePath $log -Encoding UTF8 -Append
}
function Run-Logged {
  param(
    [string]$Executable,
    [string[]]$ArgumentList
  )
  if ($null -eq $ArgumentList) { $ArgumentList = @() }
  if (-not $Executable) {
    "Executable path is empty" | Out-File -FilePath $log -Encoding UTF8 -Append
    return 1
  }
  $argString = ($ArgumentList | ForEach-Object { $_.ToString() }) -join " "
  "Run: $Executable $argString" | Out-File -FilePath $log -Encoding UTF8 -Append
  $nativeFlagExists = $null -ne (Get-Variable -Name PSNativeCommandUseErrorActionPreference -Scope Global -ErrorAction SilentlyContinue)
  if ($nativeFlagExists) {
    $oldNativeFlag = $global:PSNativeCommandUseErrorActionPreference
    $global:PSNativeCommandUseErrorActionPreference = $false
  }
  $oldLocalPreference = $ErrorActionPreference
  $ErrorActionPreference = "Continue"
  try {
    $output = & $Executable @ArgumentList 2>&1 | ForEach-Object { $_.ToString() }
    $exitCode = $LASTEXITCODE
  } catch {
    $_.ToString() | Out-File -FilePath $log -Encoding UTF8 -Append
    $output = @()
    $exitCode = 1
  } finally {
    $ErrorActionPreference = $oldLocalPreference
    if ($nativeFlagExists) {
      $global:PSNativeCommandUseErrorActionPreference = $oldNativeFlag
    }
  }
  if ($null -ne $output -and $output.Count -gt 0) {
    $output | Out-File -FilePath $log -Encoding UTF8 -Append
  }
  return $exitCode
}

function Remove-PathIfExists {
  param([string]$TargetPath)
  if (Test-Path $TargetPath) {
    Remove-Item -Path $TargetPath -Recurse -Force
  }
}

"Check PyInstaller" | Out-File -FilePath $log -Encoding UTF8 -Append
if ($usePyLauncher) {
  $checkArgs = @("-3","-m","PyInstaller","--version")
  $exitCode = Run-Logged -Executable $py -ArgumentList $checkArgs
} else {
  $checkArgs = @("-m","PyInstaller","--version")
  $exitCode = Run-Logged -Executable $pythonExe -ArgumentList $checkArgs
}
"PyInstaller check exit code: $exitCode" | Out-File -FilePath $log -Encoding UTF8 -Append
if ($exitCode -ne 0) {
  "PyInstaller is not available in the current Python environment" | Out-File -FilePath $log -Encoding UTF8 -Append
  "Build end: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')" | Out-File -FilePath $log -Encoding UTF8 -Append
  $ErrorActionPreference = $oldPreference
  exit $exitCode
}
"Run PyInstaller" | Out-File -FilePath $log -Encoding UTF8 -Append
if (Test-Path $stageDist) {
  Remove-Item -Path $stageDist -Recurse -Force
}
New-Item -ItemType Directory -Path $stageDist | Out-Null
if ($usePyLauncher) {
  $piArgs = @("-3","-m","PyInstaller","--log-level=DEBUG","--clean","--noconsole","--onefile")
  if ($iconArg.Count -gt 0) { $piArgs += $iconArg }
  $piArgs += @("--name","BatchRenamer","--distpath",$stageDist,"--workpath",$build,"--specpath",$spec,(Join-Path $base "app.py"))
  $exitCode = Run-Logged -Executable $py -ArgumentList $piArgs
} else {
  $piArgs = @("-m","PyInstaller","--log-level=DEBUG","--clean","--noconsole","--onefile")
  if ($iconArg.Count -gt 0) { $piArgs += $iconArg }
  $piArgs += @("--name","BatchRenamer","--distpath",$stageDist,"--workpath",$build,"--specpath",$spec,(Join-Path $base "app.py"))
  $exitCode = Run-Logged -Executable $pythonExe -ArgumentList $piArgs
}
"PyInstaller exit code: $exitCode" | Out-File -FilePath $log -Encoding UTF8 -Append
if ($exitCode -eq 0) {
  if (-not (Test-Path $dist)) {
    New-Item -ItemType Directory -Path $dist | Out-Null
  }
  $stageExe = Join-Path $stageDist "BatchRenamer.exe"
  if (-not (Test-Path $stageExe)) {
    "Build error: executable not found at $stageExe" | Out-File -FilePath $log -Encoding UTF8 -Append
    $exitCode = 1
  } else {
    try {
      Copy-Item -Path $stageExe -Destination (Join-Path $dist "BatchRenamer.exe") -Force
    } catch {
      $fallback = Join-Path $dist ("BatchRenamer_" + (Get-Date -Format "yyyyMMdd_HHmmss") + ".exe")
      Copy-Item -Path $stageExe -Destination $fallback -Force
      "Dist path locked, copied fallback executable: $fallback" | Out-File -FilePath $log -Encoding UTF8 -Append
    }
  }
  if (-not (Test-Path $releaseRoot)) {
    New-Item -ItemType Directory -Path $releaseRoot | Out-Null
  }
  if (Test-Path $releaseDir) {
    Remove-Item -Path $releaseDir -Recurse -Force
  }
  New-Item -ItemType Directory -Path $releaseDir | Out-Null
  if (Test-Path $stageExe) {
    Copy-Item -Path $stageExe -Destination (Join-Path $releaseDir "BatchRenamer.exe") -Force
  } else {
    "Release error: executable not found at $stageExe" | Out-File -FilePath $log -Encoding UTF8 -Append
    $exitCode = 1
  }
  "Release directory: $releaseDir" | Out-File -FilePath $log -Encoding UTF8 -Append
  Copy-Item -Path $log -Destination (Join-Path $releaseDir "build.log") -Force
  Copy-Item -Path $MyInvocation.MyCommand.Path -Destination (Join-Path $releaseDir "build_windows.ps1") -Force

  if ($effectiveVersion) {
    if (-not (Test-Path $releasesRoot)) {
      New-Item -ItemType Directory -Path $releasesRoot | Out-Null
    }
    $versionDir = Join-Path $releasesRoot $effectiveVersion
    if (Test-Path $versionDir) {
      Remove-Item -Path $versionDir -Recurse -Force
    }
    New-Item -ItemType Directory -Path $versionDir | Out-Null
    $zipName = "BatchRenamer_$effectiveVersion.zip"
    $zipPath = Join-Path $versionDir $zipName
    Compress-Archive -Path (Join-Path $releaseDir "BatchRenamer.exe") -DestinationPath $zipPath -Force
    Copy-Item -Path (Join-Path $releaseDir "BatchRenamer.exe") -Destination (Join-Path $versionDir "BatchRenamer.exe") -Force
    Copy-Item -Path $log -Destination (Join-Path $versionDir "build.log") -Force
    $zipHash = (Get-FileHash -Path $zipPath -Algorithm SHA256).Hash
    $logHash = (Get-FileHash -Path (Join-Path $versionDir "build.log") -Algorithm SHA256).Hash
    @(
      "SHA256  $zipName  $zipHash"
      "SHA256  build.log  $logHash"
    ) | Out-File -FilePath (Join-Path $versionDir "checksums.txt") -Encoding UTF8
    "Version release directory: $versionDir" | Out-File -FilePath $log -Encoding UTF8 -Append
  }
}
"Version auto: $VersionAuto" | Out-File -FilePath $log -Encoding UTF8 -Append
"Effective version: $effectiveVersion" | Out-File -FilePath $log -Encoding UTF8 -Append
"Clean intermediates: $CleanIntermediates" | Out-File -FilePath $log -Encoding UTF8 -Append
if ($CleanIntermediates) {
  Remove-PathIfExists -TargetPath $build
  Remove-PathIfExists -TargetPath $pycacheDir
  if (Test-Path $specFile) {
    Remove-Item -Path $specFile -Force
  }
}
"Build end: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')" | Out-File -FilePath $log -Encoding UTF8 -Append
$ErrorActionPreference = $oldPreference
exit $exitCode
