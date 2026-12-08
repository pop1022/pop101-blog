# 一次构建（Windows）：字体切片、OG 图、Zola、sitemap、Pagefind、内部链接检查。
# 产物在 dist/，可直接交给 EdgeOne。与 scripts/build.sh 等价。
$ErrorActionPreference = 'Stop'

$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $Root
$Bin = Join-Path $Root 'tools\bin'
New-Item -ItemType Directory -Force -Path $Bin | Out-Null

$Python = if ($env:DSH_PYTHON) { $env:DSH_PYTHON } else { 'python' }

function Ensure-PythonModule([string]$Module, [string]$Package) {
  & $Python -c "import $Module" 2>$null
  if ($LASTEXITCODE -ne 0) {
    Write-Host "安装 $Package"
    & $Python -m pip install --quiet --user $Package
  }
}

function Ensure-Binary([string]$Path, [string]$Url, [string]$Inner) {
  if (Test-Path $Path) { return }
  Write-Host "下载 $Inner"
  $tmp = Join-Path $env:TEMP ("dl-" + [guid]::NewGuid())
  New-Item -ItemType Directory -Force -Path $tmp | Out-Null
  $archive = Join-Path $tmp 'pkg'
  if ($Url.EndsWith('.zip')) { $archive += '.zip' } else { $archive += '.tar.gz' }
  Invoke-WebRequest -Uri $Url -OutFile $archive -UseBasicParsing
  tar -xf $archive -C $tmp
  $found = Get-ChildItem -Path $tmp -Recurse -File -Filter $Inner | Select-Object -First 1
  if (-not $found) { throw "压缩包里没有 $Inner" }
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

& $Python scripts\split_fonts.py
& $Python scripts\og_images.py
& (Join-Path $Bin 'zola.exe') build
& $Python scripts\finalize.py
& (Join-Path $Bin 'pagefind_extended.exe') --site dist
& $Python scripts\check_links.py
Write-Host '构建完成：dist/'
