# 米游社自动签到助手 - 一键构建脚本
# 用法：在仓库根目录执行  powershell -ExecutionPolicy Bypass -File packaging\build.ps1
# 参数：-SkipInno 跳过安装包制作（仅生成可执行目录）
param([switch]$SkipInno)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

Write-Host "== 1/4 生成图标 =="
python packaging\make_icon.py

Write-Host "== 2/4 PyInstaller 打包 GUI 版 =="
python -m PyInstaller --noconfirm --clean --onedir --windowed `
    --name MysSign `
    --icon packaging\icon.ico `
    --paths src `
    --add-data "src\myssign\resources;myssign\resources" `
    --exclude-module PIL `
    --exclude-module Pillow `
    packaging\launcher.py
if ($LASTEXITCODE -ne 0) { throw "GUI 打包失败" }

Write-Host "== 3/4 PyInstaller 打包 CLI 版（供 Windows 任务计划调用） =="
python -m PyInstaller --noconfirm --clean --onedir --console `
    --name MysSign-cli `
    --icon packaging\icon.ico `
    --paths src `
    --add-data "src\myssign\resources;myssign\resources" `
    --exclude-module PySide6 `
    --exclude-module PySide6_Addons `
    --exclude-module PySide6_Essentials `
    --exclude-module shiboken6 `
    --exclude-module PIL `
    --exclude-module Pillow `
    packaging\launcher_cli.py
if ($LASTEXITCODE -ne 0) { throw "CLI 打包失败" }

Write-Host "== 4/4 Inno Setup 安装包 =="
if (-not $SkipInno) {
    $iscc = @(
        "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
        "C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
        "C:\Program Files\Inno Setup 6\ISCC.exe"
    ) | Where-Object { Test-Path $_ } | Select-Object -First 1
    if (-not $iscc) { throw "未找到 Inno Setup 6 (ISCC.exe)，请先安装，或用 -SkipInno 跳过" }
    & $iscc packaging\installer.iss
    if ($LASTEXITCODE -ne 0) { throw "Inno Setup 编译失败" }
}

Write-Host "构建完成。GUI: dist\MysSign\MysSign.exe  CLI: dist\MysSign-cli\MysSign-cli.exe"
Write-Host "安装包：dist\米游社签到助手-Setup-*.exe"
