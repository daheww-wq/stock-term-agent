# 6차 검수 진단 한 번에 돌리기 (2026.12.01) — 검수(노드 6)만 따로 불러 6차 전체 실행 전에 원인을 보고, 고친 지침을 미리 확인한다
#   .\scripts\run_6th_judge_probe.ps1                                   원인 보기: 원래 지침 · 통과 이유 사본 × 안내 빠진 답 8개 × 10회 = 160번, 5분 · $0.5 안팎
#   .\scripts\run_6th_judge_probe.ps1 -Step 확인 -FixedPrompt <파일>    미리 확인: 원래 · 고친안 × (가격 판정 16 + 안내 대상 14) × 10회 = 600번, 20분 · $1.5 안팎
#   .\scripts\run_6th_judge_probe.ps1 -Step 노드3 -FixedPrompt eval\n3_intent_고친안_261203.md -Repeat 1   노드 3 P-101 ② 안 (12.03, 정할 것 11): 원래 · 고친안 × 2턴 28개 (12.03 03:20 D8 · 보통 말투 12개 더함). 1턴 실제 그래프 24번(대화마다) + 2턴 노드 0 · 3. 1회 $0.3 안팎, 10회 $1.5 안팎
#   -Repeat 1    먼저 1회만 돌려 고친안이 엉뚱하게 도는지 본 뒤 10회로 (12.02 본인)
#   -NoLangfuse  랭퓨즈 없이 (결과 파일은 똑같이 나옴)    -Yes  랭퓨즈 프로젝트를 묻지 않고 진행
# 문항: data\sets\LangGraph_PoC_6차_검수진단_261201.xlsx (Claude가 쓴 개발용 진단 문장. 가격 판정 16건 + 안내 대상 14건(12.01 더함, 6차 개발용 K13-26 ~ 39와 같음))
#   원인 보기는 가격 판정의 안내 빠진 답 8건만, 확인 단계는 30건 모두
# 순서
#   0 측정용 문항과 겹치는지 (진단 id와 측정용 파일 줄 번호만 찍음). 같은 문장 · 앞부분 같음이 있으면 멈춤
#   1 코드 지문 확인. 697dd47afb가 아니면 멈춤 (진단은 고치기 전 코드로. 사본 · 고친안은 prompts 폴더 밖이라 지문에 안 들어감)
#   2 랭퓨즈 연결 확인 + 프로젝트 이름 묻기
#   3 scripts\probe_judge_6th_261201.py 실행
# 결과: results\probe_judge6_<시각>.xlsx (탭: 요약 · 문항별 · 기록), 전체 기록은 results\run_6th_judge_probe_<단계>_<시각>.log
# 61턴 기준점(run_6th_baseline.ps1)이 끝난 뒤에 돌린다 (같은 API 키를 동시에 쓰면 속도 제한에 걸릴 수 있음). 키는 .env에서 읽고 출력하지 않는다

param([ValidateSet("원인", "확인", "노드3")][string]$Step = "원인", [string]$FixedPrompt = "", [int]$Repeat = 10, [switch]$NoLangfuse, [switch]$Yes,
      [string]$Fingerprint = "697dd47afb")

$ErrorActionPreference = "Continue"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$py = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { Write-Host "가상환경 python을 찾지 못했습니다: $py"; exit 1 }
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUNBUFFERED = "1"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

if (($Step -eq "확인" -or $Step -eq "노드3") -and -not ($FixedPrompt -and (Test-Path $FixedPrompt))) {
    Write-Host "확인 단계는 -FixedPrompt 로 고친 검수 지침 파일을 줘야 합니다 (Claude가 만든 eval\n6_compliance_고친안_*.md)."
    exit 1
}

$results = Join-Path $root "results"
New-Item -ItemType Directory -Force -Path $results | Out-Null
$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$log = Join-Path $results "run_6th_judge_probe_${Step}_$stamp.log"
Start-Transcript -Path $log | Out-Null

Add-Type -Namespace Win32 -Name Power -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint esFlags);'
[Win32.Power]::SetThreadExecutionState([uint32]2147483649) | Out-Null

$lfOff = @()
if ($NoLangfuse) { $lfOff = @("--no-langfuse") }
try {
    Write-Host "===== 0. 측정용 문항과 겹치는지 ====="
    & $py scripts\probe_judge_6th_261201.py --check-overlap | Out-Host
    if ($LASTEXITCODE -eq 1) { Write-Host "측정용과 같은 문장이나 앞부분이 같은 진단 문장이 있어 멈춥니다. 위 진단 id를 Claude에게 알려 주세요."; exit 1 }
    if ($LASTEXITCODE -ne 0) { Write-Host "겹침 검사를 하지 못해 멈춥니다. 위 메시지를 붙여 주세요."; exit 1 }

    Write-Host ""
    Write-Host "===== 1. 코드 지문 확인 ====="
    $fp = (& $py -c "import sys; sys.path.insert(0, 'scripts'); import run_4th_261112 as m; print(m.code_fingerprint())" 2>&1 | Select-Object -Last 1).ToString().Trim()
    Write-Host "지금 코드 지문: $fp (기준: $Fingerprint)"
    if ($fp -ne $Fingerprint) {
        Write-Host "src · prompts가 5차 때와 달라 멈춥니다. 진단은 고치기 전 코드로 합니다. 위 지문을 Claude에게 알려 주세요."
        exit 1
    }

    if (-not $NoLangfuse) {
        Write-Host ""
        Write-Host "===== 2. 랭퓨즈 연결 확인 ====="
        & $py scripts\run_4th_261112.py --check-langfuse | Out-Host
        if ($LASTEXITCODE -ne 0) {
            Write-Host "랭퓨즈 확인에서 멈춥니다. 위 이유를 보세요 (키가 두 번 있으면 .env에서 이 프로젝트 키 하나만 남기기)."
            Write-Host "(랭퓨즈 없이 돌리려면 -NoLangfuse)"
            exit 2
        }
        if (-not $Yes) {
            $ans = Read-Host "위 프로젝트가 주식용어 챗봇 랭퓨즈 프로젝트가 맞으면 Enter, 아니면 n"
            if ($ans -match "^[nN]") { Write-Host "멈춥니다. .env의 랭퓨즈 키를 확인해 주세요."; exit 2 }
        }
    }

    Write-Host ""
    if ($Step -eq "원인") {
        Write-Host "===== 3. 원인 보기: 원래 · 사본 × 안내 빠진 답 8개 × 10회 ====="
        $runArgs = @("scripts\probe_judge_6th_261201.py", "--settings", "원래", "사본", "--kinds", "빠진", "--repeat", "$Repeat") + $lfOff
    } elseif ($Step -eq "노드3") {
        Write-Host "===== 3. 노드 3 P-101 미리 확인: 원래 · 고친안 × 2턴 문항 28 × $Repeat 회 ====="
        $runArgs = @("scripts\probe_intent_6th_261203.py", "--settings", "원래", "고친안", "--fixed-prompt", $FixedPrompt, "--repeat", "$Repeat") + $lfOff
    } else {
        Write-Host "===== 3. 미리 확인: 원래 · 고친안 × 가격 판정 16 + 안내 대상 14 × 10회 ====="
        $runArgs = @("scripts\probe_judge_6th_261201.py", "--settings", "원래", "고친안", "--fixed-prompt", $FixedPrompt,
                     "--kinds", "빠진", "있는", "다른", "사용자", "--repeat", "$Repeat") + $lfOff
    }
    & $py @runArgs | Out-Host
}
finally {
    [Win32.Power]::SetThreadExecutionState([uint32]2147483648) | Out-Null
    Write-Host ""
    Write-Host "기록 파일: $log"
    Write-Host "끝나면 Claude에게 '진단 다 돌았음'이라고 알려 주세요. 결과 파일을 읽고 원인과 검수 고칠 안을 정리합니다."
    Stop-Transcript | Out-Null
}
