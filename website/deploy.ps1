# Builds the website and puts it live on Cloudflare Pages. Stops if the build or its privacy check fails.
$ErrorActionPreference = 'Stop'

$env:PYTHONDONTWRITEBYTECODE = '1'
python (Join-Path $PSScriptRoot 'build.py')
if ($LASTEXITCODE -ne 0) { throw 'The site was not built, so nothing was uploaded.' }

# run from outside the repo: wrangler leaves config files wherever it is started
$site = Join-Path $PSScriptRoot 'dist'
Push-Location $env:TEMP
try {
    # npx.cmd, not npx: Node's PowerShell shim re-reads the command line and loses variables like $site
    npx.cmd --yes wrangler@latest pages deploy $site --project-name chirp-mic --branch main
    if ($LASTEXITCODE -ne 0) { throw 'The upload failed. If it asks for a sign-in, run: npx wrangler@latest login' }
}
finally { Pop-Location }
