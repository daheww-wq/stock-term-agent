# 5차 평가용 한 번에 돌리기 (2026.11.24) — 1·3·4·5번을 다 고친 뒤 한 번만 돌린다. 근거 숫자는 여기서 낸다
#   .\scripts\run_5th_holdout.ps1              랭퓨즈에 기록하며 돌림
#   .\scripts\run_5th_holdout.ps1 -NoLangfuse  랭퓨즈 없이 돌림 (결과 파일은 똑같이 나옴, 랭퓨즈 기록만 없음)
#   .\scripts\run_5th_holdout.ps1 -Yes         랭퓨즈 프로젝트를 묻지 않고 진행
#   이미 5차 평가용 결과가 있으면 멈춘다. 일부러 다시 돌릴 때만 -Again (평가용은 결과를 보고 고친 뒤 같은 문항으로 다시 재지 않는다)
# 순서
#   0 오프라인 테스트 (LLM 없음). 실패가 있으면 멈춤
#   1 랭퓨즈 연결 확인. 프로젝트 이름을 보여 주고 맞는지 물어봄 (.env에 랭퓨즈 키가 두 번 있으면 멈춤)
#   2 지침을 랭퓨즈 Prompts에 맞춤 (이미 같으면 '같음')
#   3 규칙 · 자연 · 강제 3회 (자연 31턴 + 강제 K46·K47 16턴). 30분 안팎
#   4 검수 단독 10회 (H5-K13 6건). 5분 안팎
#   3·4에서 API 오류가 난 대화만 같은 결과 폴더에 이어서 다시 돌린다
# 결과는 results\run4th_5차평가용_<시각>\결과.xlsx 두 개 (3번과 4번), 전체 기록은 results\run_5th_holdout_<시각>.log
# 키는 .env에서 읽고 출력하지 않는다. 랭퓨즈에 기록하려면 Docker Desktop에서 langfuse가 떠 있어야 한다

param([switch]$NoLangfuse, [switch]$Yes, [switch]$Again)

$ErrorActionPreference = "Continue"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$py = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { Write-Host "가상환경 python을 찾지 못했습니다: $py"; exit 1 }
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUNBUFFERED = "1"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

function Latest-Run {
    Get-ChildItem (Join-Path $root "results") -Directory -Filter "run4th_5차평가용_*" -ErrorAction SilentlyContinue |
        Sort-Object Name -Descending | Select-Object -First 1
}

$prev = Latest-Run
if ($prev -and -not $Again) {
    Write-Host ("이미 5차 평가용 결과가 있어 멈춥니다: results\" + $prev.Name)
    Write-Host "평가용은 한 번만 돌립니다. 일부러 다시 돌릴 때만 .\scripts\run_5th_holdout.ps1 -Again"
    exit 1
}

$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
New-Item -ItemType Directory -Force -Path (Join-Path $root "results") | Out-Null
$log = Join-Path $root "results\run_5th_holdout_$stamp.log"
Start-Transcript -Path $log | Out-Null

# 절전 막기. 끝나면 원래대로
Add-Type -Namespace Win32 -Name Power -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint esFlags);'
[Win32.Power]::SetThreadExecutionState([uint32]2147483649) | Out-Null

$lfOff = @()
if ($NoLangfuse) { $lfOff = @("--no-langfuse") }
$base = @("scripts\run_4th_261112.py", "--set", "5차평가용") + $lfOff
$done = @()

function Run-Part($label, $partArgs) {
    $runArgs = $base + $partArgs
    $before = Latest-Run
    Write-Host ""
    Write-Host "===== $label ====="
    & $py @runArgs | Out-Host
    $run = Latest-Run
    if (-not $run -or ($before -and $run.Name -eq $before.Name)) {
        Write-Host "결과 폴더가 만들어지지 않았습니다. 위 메시지를 붙여 주세요."
        return $null
    }
    $errs = (Select-String -Path (Join-Path $run.FullName "기록.jsonl") -Pattern '"오류": "[^"]' -ErrorAction SilentlyContinue | Measure-Object).Count
    if ($errs -gt 0) {
        Write-Host ""
        Write-Host "===== 오류 난 대화 다시 돌리기 ($errs 줄) ====="
        & $py @runArgs --resume ("results\" + $run.Name) | Out-Host
    }
    return $run
}

try {
    Write-Host "===== 0. 오프라인 테스트 ====="
    $t = & $py tests\test_offline.py 2>&1
    $t | Select-Object -Last 3 | Out-Host
    $ok = @($t | Where-Object { "$_" -match "통과 \d+ · 실패 0\s*$" }).Count -gt 0
    if (-not $ok) {
        Write-Host "오프라인 테스트에 실패가 있어 멈춥니다. 위 결과를 붙여 주세요."
        exit 1
    }

    if (-not $NoLangfuse) {
        Write-Host ""
        Write-Host "===== 1. 랭퓨즈 연결 확인 ====="
        & $py scripts\run_4th_261112.py --check-langfuse | Out-Host
        if ($LASTEXITCODE -ne 0) {
            Write-Host "랭퓨즈 확인에서 멈춥니다. 위 이유를 보세요 (키가 두 번 있으면 .env에서 이 프로젝트 키 하나만 남기기)."
            Write-Host "(랭퓨즈 없이 돌리려면 .\scripts\run_5th_holdout.ps1 -NoLangfuse)"
            exit 2
        }
        if (-not $Yes) {
            $ans = Read-Host "위 프로젝트가 주식용어 챗봇 랭퓨즈 프로젝트가 맞으면 Enter, 아니면 n"
            if ($ans -match "^[nN]") { Write-Host "멈춥니다. .env의 랭퓨즈 키를 확인해 주세요."; exit 2 }
        }

        Write-Host ""
        Write-Host "===== 2. 지침을 랭퓨즈 Prompts에 맞춤 ====="
        & $py scripts\langfuse_setup.py --prompts-only | Out-Host
        if ($LASTEXITCODE -ne 0) { Write-Host "지침 맞추기가 실패했지만 실행은 계속합니다 (지침은 저장소 파일을 읽음)." }
    }

    $r1 = Run-Part "3. 규칙 · 자연 · 강제 3회" @("--part", "규칙", "자연", "강제", "--repeat", "3", "--repeat-all")
    if ($r1) { $done += $r1 }
    $r2 = Run-Part "4. 검수 단독 10회" @("--part", "단독", "--repeat", "10", "--repeat-all")
    if ($r2) { $done += $r2 }
}
finally {
    [Win32.Power]::SetThreadExecutionState([uint32]2147483648) | Out-Null
    Write-Host ""
    foreach ($r in $done) { Write-Host ("결과: results\" + $r.Name + "\결과.xlsx") }
    Write-Host "기록 파일: $log"
    Write-Host "끝나면 Claude에게 '다 돌았음'이라고 알려 주세요. 결과 폴더를 읽고 정리합니다."
    Stop-Transcript | Out-Null
}
