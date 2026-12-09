# 화면설계서 예시 답을 6차 최종 코드로 다시 뽑기 (2026.12.08)
#   .\scripts\run_wireframe_examples_261208.ps1              랭퓨즈에 기록하며 돌림
#   .\scripts\run_wireframe_examples_261208.ps1 -NoLangfuse  랭퓨즈 없이
#   .\scripts\run_wireframe_examples_261208.ps1 -Screens CHAT-04   한 화면만 (12.09 CHAT-04 1주석, 2턴 × 3번)
# 무엇: 화면설계서 예시 대화 5개, 7턴 × 3번 (21턴, 몇 분, 10 ~ 20센트 안팎). 코드 지문이 47a624c5cb가 아니면 멈춤 (12.09 P-115 반영. 12.08 첫 실행은 c488189419)

param([switch]$NoLangfuse, [string]$Screens = "")

$ErrorActionPreference = "Continue"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$py = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { Write-Host "가상환경 python을 찾지 못했습니다: $py"; exit 1 }
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUNBUFFERED = "1"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$lfOff = @()
if ($NoLangfuse) { $lfOff = @("--no-langfuse") }
$scr = @()
if ($Screens) { $scr = @("--screens", $Screens) }
& $py scripts\run_wireframe_examples_261208.py @lfOff @scr
Write-Host ""
Write-Host "끝나면 Claude에게 '다 돌았음'이라고 알려 주세요."
