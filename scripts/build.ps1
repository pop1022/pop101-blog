# Windows build: normalize front matter, split fonts, OG images, Zola, sitemap,
# Pagefind, internal link check. Output goes to dist/ and is ready for EdgeOne.
# Same pipeline as scripts/build.sh.
#
# NOTE: keep this file ASCII-only. Windows PowerShell 5.1 reads .ps1 with the
# ANSI code page unless the file has a UTF-8 BOM, so non-ASCII text here breaks
# the parser as soon as the BOM is lost by an editor or a tool.
$ErrorActionPreference = 'Stop'

$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $Root
$Bin = Join-Path $Root 'tools\bin'
New-Item -ItemType Directory -Force -Path $Bin | Out-Null

$Python = if ($env:DSH_PYTHON) { $env:DSH_PYTHON } else { 'python' }

# PowerShell 5.1 does not stop on a non-zero exit code from a native command.
function Invoke-Native([string]$Exe, [string[]]$Arguments) {
  & $Exe @Arguments
  if ($LASTEXITCODE -ne 0) {
    throw "failed: $Exe (exit $LASTEXITCODE)"
  }
}

function Ensure-PythonModule([string]$Module, [string]$Package) {
  & $Python -c "import $Module" 2>$null
  if ($LASTEXITCODE -ne 0) {
    Write-Host "installing $Package"
    Invoke-Native $Python @('-m', 'pip', 'install', '--quiet', '--user', $Package)
  }
}

function Ensure-Binary([string]$Path, [string]$Url, [string]$Inner) {
  if (Test-Path $Path) { return }
  Write-Host "downloading $Inner"
  $tmp = Join-Path $env:TEMP ("dl-" + [guid]::NewGuid())
  New-Item -ItemType Directory -Force -Path $tmp | Out-Null
  $archive = Join-Path $tmp 'pkg'
  if ($Url.EndsWith('.zip')) { $archive += '.zip' } else { $archive += '.tar.gz' }
  Invoke-WebRequest -Uri $Url -OutFile $archive -UseBasicParsing
  Invoke-Native 'tar' @('-xf', $archive, '-C', $tmp)
  $found = Get-ChildItem -Path $tmp -Recurse -File -Filter $Inner | Select-Object -First 1
  if (-not $found) { throw "archive does not contain $Inner" }
  Copy-Item $found.FullName $Path -Force
  Remove-Item $tmp -Recurse -Force
}

Ensure-Binary (Join-Path $Bin 'zola.exe') `
  'https://github.com/getzola/zola/releases/download/v0.23.6/zola-v0.23.6-x86_64-pc-windows-msvc.zip' `
  'zola.exe'

Ensure-Binary (Join-Path $Bin 'pagefind_extended.exe') `
  'https://github.com/CloudCannon/pagefind/releases/download/v1.6.0/pagefind_extended-v1.6.0-x86_64-pc-windows-msvc.tar.gz' `
  'pagefind_extended.exe'

Ensure-PythonModule 'PIL' 'pillow'
Ensure-PythonModule 'fontTools' 'fonttools[woff]'

Invoke-Native $Python @('scripts\normalize_content.py')
Invoke-Native $Python @('scripts\split_fonts.py')
Invoke-Native $Python @('scripts\og_images.py')
Invoke-Native (Join-Path $Bin 'zola.exe') @('build')
Invoke-Native $Python @('scripts\og_images.py', '--dist')
Invoke-Native $Python @('scripts\finalize.py')
Invoke-Native (Join-Path $Bin 'pagefind_extended.exe') @('--site', 'dist')
Invoke-Native $Python @('scripts\check_links.py')
Write-Host 'done: dist/'
