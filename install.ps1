$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

function Test-PythonAtLeast39([string]$command, [string[]]$prefix) {
  & $command @prefix -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 9) else 1)"
  return $LASTEXITCODE -eq 0
}

$venvPython = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
  if ((Get-Command py -ErrorAction SilentlyContinue) -and (Test-PythonAtLeast39 "py" @("-3"))) {
    py -3 -m venv (Join-Path $PSScriptRoot ".venv")
  } elseif ((Get-Command python -ErrorAction SilentlyContinue) -and (Test-PythonAtLeast39 "python" @())) {
    python -m venv (Join-Path $PSScriptRoot ".venv")
  } else {
    throw "Python 3.9 이상이 필요합니다. https://www.python.org/downloads/ 에서 설치한 뒤 PATH에 넣으세요."
  }
}

Write-Host "패키지를 설치합니다."
& $venvPython -m pip install -r (Join-Path $PSScriptRoot "requirements.txt")
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$ffmpeg = Join-Path $PSScriptRoot "ffmpeg.exe"
$ffprobe = Join-Path $PSScriptRoot "ffprobe.exe"
$licenseDir = Join-Path $PSScriptRoot "ffmpeg-license"
$variantFile = Join-Path $licenseDir "VARIANT.txt"
$lgplReady = (Test-Path $ffmpeg) -and (Test-Path $ffprobe) -and (Test-Path $variantFile) -and ((Get-Content $variantFile -Raw).Trim() -eq "lgpl")
if ($lgplReady) {
  Write-Host "FFmpeg LGPL 빌드가 이미 있습니다."
} else {
  Write-Host "FFmpeg LGPL 빌드를 받는 중입니다."
  $zipPath = Join-Path $env:TEMP "enjoy-ffmpeg-win64-lgpl.zip"
  $url = "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-lgpl.zip"
  Invoke-WebRequest -Uri $url -OutFile $zipPath -UseBasicParsing
  Add-Type -AssemblyName System.IO.Compression.FileSystem
  if (Test-Path $licenseDir) { Remove-Item $licenseDir -Recurse -Force }
  New-Item -ItemType Directory -Force -Path $licenseDir | Out-Null
  $archive = [System.IO.Compression.ZipFile]::OpenRead($zipPath)
  $gotFfmpeg = $false
  $gotProbe = $false
  $buildName = ""
  try {
    foreach ($entry in $archive.Entries) {
      $name = $entry.FullName -replace "\\", "/"
      if (-not $buildName -and $name -match "^([^/]+)/") { $buildName = $Matches[1] }
      if ($name -like "*/bin/ffmpeg.exe") {
        [System.IO.Compression.ZipFileExtensions]::ExtractToFile($entry, $ffmpeg, $true)
        $gotFfmpeg = $true
        continue
      }
      if ($name -like "*/bin/ffprobe.exe") {
        [System.IO.Compression.ZipFileExtensions]::ExtractToFile($entry, $ffprobe, $true)
        $gotProbe = $true
        continue
      }
      $leaf = Split-Path $name -Leaf
      $isLicense = $leaf -match "^(LICENSE|COPYING|COPYING\.LGPLv2\.1)"
      $isDoc = $name -match "/doc/.+\.(txt|html)$"
      if (($isLicense -or $isDoc) -and $entry.Length -gt 0 -and -not $name.EndsWith("/")) {
        $target = Join-Path $licenseDir $leaf
        if (-not (Test-Path $target)) {
          [System.IO.Compression.ZipFileExtensions]::ExtractToFile($entry, $target, $true)
        }
      }
    }
  } finally {
    $archive.Dispose()
  }
  if (-not $gotFfmpeg -or -not $gotProbe) {
    throw "FFmpeg 압축에서 ffmpeg.exe 또는 ffprobe.exe를 찾지 못했습니다."
  }
  $lgplText = Join-Path $licenseDir "COPYING.LGPLv2.1"
  if (-not (Test-Path $lgplText)) {
    Invoke-WebRequest -Uri "https://www.gnu.org/licenses/old-licenses/lgpl-2.1.txt" -OutFile $lgplText -UseBasicParsing
  }
  @(
    "variant: lgpl"
    "build: $buildName"
    "binaries: https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-lgpl.zip"
    "source: https://github.com/FFmpeg/FFmpeg"
    "build-scripts: https://github.com/BtbN/FFmpeg-Builds"
    "These executables are separate programs. EnjoySoundValueLocal starts them with a subprocess and does not link them in."
  ) | Set-Content -Path (Join-Path $licenseDir "SOURCE.txt") -Encoding utf8
  Set-Content -Path $variantFile -Value "lgpl" -Encoding ascii
}

Write-Host "자막 글꼴을 준비합니다."
& $venvPython -c "import sys; sys.path.insert(0, sys.argv[1]); from export import ensure_fonts; ensure_fonts()" $PSScriptRoot
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "설치가 끝났습니다."
Write-Host "개발 서버: .\run.ps1"
Write-Host "배포 exe: .\build.ps1"
