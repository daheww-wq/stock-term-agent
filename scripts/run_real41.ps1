# 실제말 41 한 번 돌리기 (2026.12.06)
#   .\scripts\run_real41.ps1              랭퓨즈에 기록하며 돌림
#   .\scripts\run_real41.ps1 -NoLangfuse  랭퓨즈 없이
# 무엇: 커뮤니티 질문글 표본(10.19)의 실제 말 41개를 "○○ 무슨 뜻이에요?"로 지금 구조(PC 지문 65e4203fee)에 1번 넣는다. 41턴, 10분 · $0.3 안팎
# 문항: data\sets\LangGraph_PoC_실제말41_문항_261206.xlsx (scripts\build_real41_261206.py가 만듦). 자동 O/X 없음, 판정 기준은 그 파일 '읽는 법' 시트
# 결과: results\run4th_실제말41_<시각>\결과.xlsx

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
$log = Join-Path $root "results\run_real41_$stamp.log"
Start-Transcript -Path $log | Out-Null
try {
    $fp = (& $py -c "import sys; sys.path.insert(0, 'scripts'); import run_4th_261112 as m; print(m.code_fingerprint())" 2>&1 | Select-Object -Last 1).ToString().Trim()
    Write-Host "지금 코드 지문: $fp (6차 평가용과 같은 코드면 65e4203fee)"
    $runArgs = @("scripts\run_4th_261112.py", "--set", "실제말41", "--part", "자연", "--repeat", "1")
    if ($NoLangfuse) { $runArgs += "--no-langfuse" }
    & $py @runArgs | Out-Host
}
finally {
    Write-Host ""
    Write-Host "기록 파일: $log"
    Write-Host "끝나면 Claude에게 '다 돌았음'이라고 알려 주세요."
    Stop-Transcript | Out-Null
}
