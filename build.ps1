$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

& (Join-Path $PSScriptRoot "install.ps1")
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$python = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
Write-Host "실행 파일을 빌드합니다."
& $python -m PyInstaller --noconfirm (Join-Path $PSScriptRoot "video-companion.spec")
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$dist = Join-Path $PSScriptRoot "dist\EnjoySoundValueLocal"
$licenseDir = Join-Path $PSScriptRoot "ffmpeg-license"
if (-not (Test-Path $licenseDir)) {
  throw "FFmpeg LGPL 라이선스 폴더가 없습니다. install.ps1을 다시 실행하세요."
}
New-Item -ItemType Directory -Force -Path $dist | Out-Null
Copy-Item (Join-Path $PSScriptRoot "ffmpeg.exe") (Join-Path $dist "ffmpeg.exe") -Force
Copy-Item (Join-Path $PSScriptRoot "ffprobe.exe") (Join-Path $dist "ffprobe.exe") -Force
Copy-Item (Join-Path $PSScriptRoot "LICENSE") (Join-Path $dist "LICENSE") -Force
Copy-Item (Join-Path $PSScriptRoot "MODEL_LICENSE_NOTICE.txt") (Join-Path $dist "MODEL_LICENSE_NOTICE.txt") -Force
Copy-Item (Join-Path $PSScriptRoot "FFMPEG_LICENSE_NOTICE.txt") (Join-Path $dist "FFMPEG_LICENSE_NOTICE.txt") -Force
Copy-Item (Join-Path $PSScriptRoot "FONTS_LICENSE_NOTICE.txt") (Join-Path $dist "FONTS_LICENSE_NOTICE.txt") -Force
Copy-Item $licenseDir (Join-Path $dist "ffmpeg-license") -Recurse -Force
Copy-Item (Join-Path $PSScriptRoot "fonts") (Join-Path $dist "fonts") -Recurse -Force

function Find-Iscc {
  $candidates = @(
    (Join-Path $PSScriptRoot ".tools\innosetup\ISCC.exe"),
    "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
    (Join-Path $env:ProgramFiles "Inno Setup 6\ISCC.exe"),
    (Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 6\ISCC.exe")
  )
  foreach ($path in $candidates) {
    if ($path -and (Test-Path $path)) { return $path }
  }
  $cmd = Get-Command ISCC.exe -ErrorAction SilentlyContinue
  if ($cmd) { return $cmd.Source }
  return $null
}

$iscc = Find-Iscc
if (-not $iscc) {
  Write-Host "Inno Setup을 받는 중입니다."
  $toolDir = Join-Path $PSScriptRoot ".tools\innosetup"
  New-Item -ItemType Directory -Force -Path $toolDir | Out-Null
  $setup = Join-Path $env:TEMP "innosetup-6.exe"
  Invoke-WebRequest -Uri "https://github.com/jrsoftware/issrc/releases/download/is-6_7_4/innosetup-6.7.4.exe" -OutFile $setup -UseBasicParsing
  $setupArgs = @("/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/SP-", "/DIR=$toolDir")
  $proc = Start-Process -FilePath $setup -ArgumentList $setupArgs -Wait -PassThru
  if ($proc.ExitCode -ne 0) { throw "Inno Setup 설치에 실패했습니다. 종료 코드: $($proc.ExitCode)" }
  $iscc = Find-Iscc
}
if (-not $iscc) { throw "ISCC.exe를 찾지 못했습니다." }

$version = if ($env:COMPANION_VERSION) { $env:COMPANION_VERSION.Trim() } else { "0.1.0" }
Write-Host "설치 프로그램을 만듭니다. 버전 $version"
& $iscc "/DMyAppVersion=$version" (Join-Path $PSScriptRoot "installer.iss")
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$installer = Join-Path $PSScriptRoot "dist\EnjoySoundValueLocal-Setup.exe"
Write-Host "빌드 완료: $installer"
Write-Host "설치하면 시작 메뉴의 EnjoySoundValue Local이 127.0.0.1:8790 서버를 켭니다."
