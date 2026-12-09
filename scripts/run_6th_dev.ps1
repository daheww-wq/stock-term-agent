# 6차 개발용 한 번에 돌리기 (2026.12.04)
#   .\scripts\run_6th_dev.ps1                 1회 (자연 · 강제 · 검수 단독 · 규칙 모두 1번씩). 처음엔 이것
#   .\scripts\run_6th_dev.ps1 -Repeat 3       마지막 3회 (고칠 게 없을 때)
#   .\scripts\run_6th_dev.ps1 -NoLangfuse     랭퓨즈 없이 (결과 파일은 똑같이 나옴)
#   .\scripts\run_6th_dev.ps1 -Part 강제      한 부분만 (자연 / 강제 / 단독 / 규칙, 여러 개는 쉼표로)
#   .\scripts\run_6th_dev.ps1 -Yes            랭퓨즈 프로젝트를 묻지 않고 진행
#   .\scripts\run_6th_dev.ps1 -Cases K08,K17   경우 번호만 (고친 곳 근처만 먼저 1회 볼 때)
# 무엇: 6차 코드(PC 지문 82aa11f0bc, 12.04 첫 판)를 6차 개발용 문항으로 확인한다. 결과를 읽고 더 고칠지 정한다 (합격 판정은 6차 평가용에서)
#   개발용 = 신규(자연 90턴 · 강제 28 · 검수 단독 30) + 회귀(5차 개발용 그대로: 자연 37 · 강제 14 · 단독 9)
# 순서
#   0 오프라인 테스트 (LLM 없음). 실패가 있으면 멈춤
#   1 코드 지문 보여 주기 (고치는 중이라 멈추지는 않음. 결과 폴더 실행정보.json에도 남음)
#   2 랭퓨즈 연결 확인 + 프로젝트 이름 묻기 → 지침을 랭퓨즈 Prompts에 맞춤 (6차에 바뀐 n3 · n5 · n6 지침을 올림)
#   3 scripts\run_4th_261112.py --set 6차개발용 --repeat N --repeat-all. 1회면 30분 · $1.5 안팎
#   4 3번에서 API 오류가 난 대화만 다시 돌리기 (같은 결과 폴더에 이어서)
# 결과는 results\run4th_6차개발용_<시각>\결과.xlsx, 전체 기록은 results\run_6th_dev_<시각>.log
# 키는 .env에서 읽고 출력하지 않는다. 랭퓨즈에 기록하려면 Docker Desktop에서 langfuse가 떠 있어야 한다

param([int]$Repeat = 1, [switch]$NoLangfuse, [switch]$Yes, [string[]]$Part, [string[]]$Cases)

$ErrorActionPreference = "Continue"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$py = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { Write-Host "가상환경 python을 찾지 못했습니다: $py"; exit 1 }
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUNBUFFERED = "1"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
New-Item -ItemType Directory -Force -Path (Join-Path $root "results") | Out-Null
$log = Join-Path $root "results\run_6th_dev_$stamp.log"
Start-Transcript -Path $log | Out-Null

Add-Type -Namespace Win32 -Name Power -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint esFlags);'
[Win32.Power]::SetThreadExecutionState([uint32]2147483649) | Out-Null

function Latest-Run {
    Get-ChildItem (Join-Path $root "results") -Directory -Filter "run4th_6차개발용_*" -ErrorAction SilentlyContinue |
        Sort-Object Name -Descending | Select-Object -First 1
}

$lfOff = @()
if ($NoLangfuse) { $lfOff = @("--no-langfuse") }
$partArgs = @()
if ($Part) { $partArgs = @("--part") + ($Part | ForEach-Object { $_ -split "," } | Where-Object { $_ }) }
$caseArgs = @()
if ($Cases) { $caseArgs = @("--cases", (($Cases | ForEach-Object { $_ -split "," } | Where-Object { $_ }) -join ",")) }  # K08,K17 처럼 따옴표 없이 줘도 됨
$common = @("scripts\run_4th_261112.py", "--set", "6차개발용", "--repeat", "$Repeat", "--repeat-all") + $partArgs + $caseArgs + $lfOff

$before = Latest-Run
try {
    Write-Host "===== 0. 오프라인 테스트 ====="
    $t = & $py tests\test_offline.py 2>&1
    $t | Select-Object -Last 3 | Out-Host
    $ok = @($t | Where-Object { "$_" -match "통과 \d+ · 실패 0\s*$" }).Count -gt 0
    if (-not $ok) { Write-Host "오프라인 테스트에 실패가 있어 멈춥니다. 위 결과를 붙여 주세요."; exit 1 }

    Write-Host ""
    Write-Host "===== 1. 코드 지문 ====="
    $fp = (& $py -c "import sys; sys.path.insert(0, 'scripts'); import run_4th_261112 as m; print(m.code_fingerprint())" 2>&1 | Select-Object -Last 1).ToString().Trim()
    Write-Host "지금 코드 지문: $fp (PC 기준. 12.04 6차 첫 코드 = 82aa11f0bc, 개발용 1회 뒤 고친 것은 결과 폴더 실행정보.json에 남음)"

    if (-not $NoLangfuse) {
        Write-Host ""
        Write-Host "===== 2. 랭퓨즈 연결 확인 ====="
        & $py scripts\run_4th_261112.py --check-langfuse | Out-Host
        if ($LASTEXITCODE -ne 0) {
            Write-Host "랭퓨즈 확인에서 멈춥니다. 위 이유를 보세요 (키가 두 번 있으면 .env에서 이 프로젝트 키 하나만 남기기)."
            Write-Host "(랭퓨즈 없이 돌리려면 .\scripts\run_6th_dev.ps1 -NoLangfuse)"
            exit 2
        }
        if (-not $Yes) {
            $ans = Read-Host "위 프로젝트가 주식용어 챗봇 랭퓨즈 프로젝트가 맞으면 Enter, 아니면 n"
            if ($ans -match "^[nN]") { Write-Host "멈춥니다. .env의 랭퓨즈 키를 확인해 주세요."; exit 2 }
        }
        Write-Host ""
        Write-Host "===== 2-2. 지침을 랭퓨즈 Prompts에 맞춤 ====="
        & $py scripts\langfuse_setup.py --prompts-only | Out-Host
        if ($LASTEXITCODE -ne 0) { Write-Host "지침 맞추기가 실패했지만 실행은 계속합니다 (지침은 저장소 파일을 읽음)." }
    }

    Write-Host ""
    $what = if ($Part) { ($Part -join ",") } else { "전체: 자연 · 강제 · 검수 단독 · 규칙" }
    if ($Cases) { $what = "$what (경우 " + ($Cases -join ",") + " 만)" }
    Write-Host "===== 3. 6차 개발용 $what × $Repeat 회 ====="
    & $py @common | Out-Host
    $run = Latest-Run
    if (-not $run -or ($before -and $run.Name -eq $before.Name)) {
        Write-Host "결과 폴더가 만들어지지 않았습니다. 위 메시지를 붙여 주세요."
        exit 1
    }
    $errs = (Select-String -Path (Join-Path $run.FullName "기록.jsonl") -Pattern '"오류": "[^"]' -ErrorAction SilentlyContinue | Measure-Object).Count
    if ($errs -gt 0) {
        Write-Host ""
        Write-Host "===== 4. 오류 난 대화 다시 돌리기 ($errs 줄) ====="
        & $py @common --resume ("results\" + $run.Name) | Out-Host
    }
}
finally {
    [Win32.Power]::SetThreadExecutionState([uint32]2147483648) | Out-Null
    Write-Host ""
    $run = Latest-Run
    if ($run -and (-not $before -or $run.Name -ne $before.Name)) { Write-Host ("결과: results\" + $run.Name + "\결과.xlsx") }
    else { Write-Host "이번에는 결과 폴더가 새로 생기지 않았습니다 (개발용을 돌리기 전에 멈춤). 위에서 멈춘 단계를 보세요." }
    Write-Host "기록 파일: $log"
    Write-Host "끝나면 Claude에게 '다 돌았음'이라고 알려 주세요. 결과 폴더를 읽고 정리합니다."
    Stop-Transcript | Out-Null
}
