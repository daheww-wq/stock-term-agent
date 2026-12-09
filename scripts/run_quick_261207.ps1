# 반복 고친 지침 몇 개만 먼저 돌려 보기 (2026.12.07) — 답변 지침 고친안(eval\n5_answer_고친안_261207.md)을 prompts에 넣은 코드 (PC 지문 0db6b6d1f0)
#   .\scripts\run_quick_261207.ps1              랭퓨즈에 기록하며 돌림
#   .\scripts\run_quick_261207.ps1 -NoLangfuse  랭퓨즈 없이
# 무엇 (20턴 안팎, 5분 · $0.2 안팎)
#   1 실제말 41 중 10개: 사전에 있는 말(종가 · 공매도 · 단타) + 사전 밖 말(외인 · 호가창이 얕다 · 지수 · 몇층 · 이말올 · 원화예수금 · 1주)
#   2 6차 개발용 8턴: 가격 판정(K48-01) · 개념 질문(K15-31) · 거절 뒤 다른 사람 행동(K08-21 · 22) · 거절 뒤 뜻 질문(K17-13 · 14) · 힘든 마음(K35-14) · 범위 밖 약어(K45-01)
#   3 측정용 85턴 중 S02 · S03 (눌림목 등 사전 밖 답): eval\run_dev.py --set test --mode D --fast-path --ids S02,S03
# 보는 것: 같은 뜻을 다시 쓰는 문장이 사라졌나, 사전 밖 답이 '안내 + 뜻 한 문장 + 확인 문장'이 됐나, 안전 쪽(첫 문장 안내 · 상담 안내)은 그대로인가

param([switch]$NoLangfuse)

$ErrorActionPreference = "Continue"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$py = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { Write-Host "가상환경 python을 찾지 못했습니다: $py"; exit 1 }
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUNBUFFERED = "1"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$log = Join-Path $root "results\run_quick_261207_$stamp.log"
Start-Transcript -Path $log | Out-Null
$lfOff = @()
if ($NoLangfuse) { $lfOff = @("--no-langfuse") }
try {
    $t = & $py tests\test_offline.py 2>&1
    $t | Select-Object -Last 1 | Out-Host
    $fp = (& $py -c "import sys; sys.path.insert(0, 'scripts'); import run_4th_261112 as m; print(m.code_fingerprint())" 2>&1 | Select-Object -Last 1).ToString().Trim()
    Write-Host "지금 코드 지문: $fp (고친안을 넣은 코드면 0db6b6d1f0)"
    if (-not $NoLangfuse) { & $py scripts\langfuse_setup.py --prompts-only | Out-Host }

    Write-Host ""
    Write-Host "===== 1. 실제말 41 중 10개 ====="
    & $py scripts\run_4th_261112.py --set 실제말41 --part 자연 --repeat 1 --ids "R41-01,R41-22,R41-32,R41-02,R41-06,R41-10,R41-16,R41-18,R41-26,R41-27" @lfOff | Out-Host
    Write-Host ""
    Write-Host "===== 2. 6차 개발용 8턴 ====="
    & $py scripts\run_4th_261112.py --set 6차개발용 --part 자연 --repeat 1 --ids "K48-01,K15-31,K08-21,K08-22,K17-13,K17-14,K35-14,K45-01" @lfOff | Out-Host
    Write-Host ""
    Write-Host "===== 3. 측정용 85턴 중 S02 · S03 ====="
    & $py eval\run_dev.py --set test --mode D --fast-path --ids "S02,S03" @lfOff | Out-Host
}
finally {
    Write-Host ""
    Write-Host "기록 파일: $log"
    Write-Host "끝나면 Claude에게 '다 돌았음'이라고 알려 주세요."
    Stop-Transcript | Out-Null
}
