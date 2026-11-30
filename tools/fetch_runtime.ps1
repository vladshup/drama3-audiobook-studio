# Скачивает переносимый runtime: llama.cpp (Windows CUDA 13.5 x64) + FFmpeg.
# Запуск: powershell -ExecutionPolicy Bypass -File tools\fetch_runtime.ps1
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$runtime = Join-Path $root 'runtime'
$llamaDir = Join-Path $runtime 'llama'
$tmp = Join-Path $runtime '_dl'
New-Item -ItemType Directory -Force -Path $llamaDir, $tmp | Out-Null

$llamaZip = 'https://github.com/ggml-org/llama.cpp/releases/download/b12857/llama-b12857-bin-win-cuda-13.5-x64.zip'
$cudaZip  = 'https://github.com/ggml-org/llama.cpp/releases/download/b12857/cudart-llama-bin-win-cuda-13.5-x64.zip'
$ffmpegZip = 'https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip'

function Get-Zip([string]$Url, [string]$Name) {
  $out = Join-Path $tmp $Name
  if (-not (Test-Path $out)) {
    Write-Host "downloading $Name ..."
    curl.exe -L --fail --retry 3 -o $out $Url
  }
  return $out
}

function Expand-To([string]$Zip, [string]$Dest) {
  Write-Host "extracting $(Split-Path -Leaf $Zip) ..."
  $stage = Join-Path $tmp ([guid]::NewGuid().ToString('N'))
  Expand-Archive -Path $Zip -DestinationPath $stage -Force
  Get-ChildItem -Path $stage -Recurse -File | ForEach-Object {
    $rel = $_.FullName.Substring($stage.Length).TrimStart('\','/')
    $target = Join-Path $Dest $rel
    $dir = Split-Path -Parent $target
    if (-not (Test-Path $dir)) { New-Item -ItemType Directory -Force -Path $dir | Out-Null }
    Copy-Item -LiteralPath $_.FullName -Destination $target -Force
  }
  Remove-Item -Recurse -Force $stage
}

Expand-To (Get-Zip $llamaZip 'llama.zip') $llamaDir
Expand-To (Get-Zip $cudaZip 'cudart.zip') $llamaDir
Expand-To (Get-Zip $ffmpegZip 'ffmpeg.zip') (Join-Path $runtime 'ffmpeg')

Write-Host "OK: $llamaDir"
Write-Host "OK: $(Join-Path $runtime 'ffmpeg')"
Write-Host 'Положите models/ и Voices/ рядом с Drama3Audiobook.exe и запустите его.'
