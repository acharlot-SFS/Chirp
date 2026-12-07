# Builds the one file a release offers: dist\Chirp-Setup-<version>.exe, which installs or updates Chirp when run,
# with its SHA-256 beside it. The app it carries is left in dist\Chirp (run Chirp.exe there to try a build).
#
# First build both firmwares (idf.py -B C:\esp\b\cdg build  and  idf.py -B C:\esp\b\fcf build), then run this
# from anywhere. It needs Python 3.12 on this PC; the finished files need nothing.

$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

$venv = Join-Path $PSScriptRoot '.venv'
$py = Join-Path $venv 'Scripts\python.exe'
if (-not (Test-Path $py)) {
    python -m venv $venv
}
& $py -m pip install --quiet --disable-pip-version-check -r requirements.txt pyinstaller
if ($LASTEXITCODE -ne 0) { throw 'pip install failed' }

& $py make_firmware.py
if ($LASTEXITCODE -ne 0) { throw 'packing the firmware failed (are both firmwares built?)' }

$version = (Get-Content (Join-Path $PSScriptRoot '..\firmware\VERSION') -TotalCount 1).Trim()
$stage = Join-Path $PSScriptRoot 'build\stage'
New-Item -ItemType Directory -Force $stage | Out-Null
Set-Content (Join-Path $stage 'version.txt') $version -Encoding ascii

# what both the app and its setup carry
$look = @('--icon', "$PSScriptRoot\chirp.ico", '--add-data', "$PSScriptRoot\chirp.ico;.",
          '--add-data', "$stage\version.txt;.")
foreach ($size in 32, 40, 48, 64) { $look += '--add-data', "$PSScriptRoot\chirp-mark-$size.png;." }
$common = @('--noconfirm', '--clean', '--windowed', '--distpath', 'dist', '--workpath', 'build\work',
            '--specpath', 'build\work') + $look

# the app, as a folder: it starts at once, where a single file would unpack itself on every start
& $py -m PyInstaller @common --name Chirp --add-data "$PSScriptRoot\firmware\chirp-firmware.zip;." `
    --collect-data esptool chirp_app.py
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller failed on the app' }

# the licences go into the app's folder, so they are installed with it
Copy-Item (Join-Path $PSScriptRoot '..\LICENSE') 'dist\Chirp\LICENSE.txt'
Copy-Item (Join-Path $PSScriptRoot '..\THIRD-PARTY-NOTICES.txt') 'dist\Chirp'

# then the setup: one file carrying that folder
& $py -c "import shutil, sys; shutil.make_archive(sys.argv[1], 'zip', sys.argv[2])" "$stage\payload" "dist\Chirp"
if ($LASTEXITCODE -ne 0) { throw 'packing the app failed' }
& $py -m PyInstaller @common --onefile --name "Chirp-Setup-$version" --add-data "$stage\payload.zip;." installer.py
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller failed on the setup' }

$setup = "Chirp-Setup-$version.exe"
$hash = (Get-FileHash "dist\$setup" -Algorithm SHA256).Hash.ToLowerInvariant()
Set-Content "dist\$setup.sha256" "$hash  $setup" -Encoding ascii
"Built $PSScriptRoot\dist\$setup"
