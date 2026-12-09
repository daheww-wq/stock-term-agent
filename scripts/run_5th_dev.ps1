# 5차 개발용 한 번에 돌리기 (2026.11.23)
#   .\scripts\run_5th_dev.ps1               랭퓨즈에 기록하며 돌림
#   .\scripts\run_5th_dev.ps1 -NoLangfuse   랭퓨즈 없이 돌림 (결과 파일은 똑같이 나옴, 랭퓨즈 기록만 없음)
#   .\scripts\run_5th_dev.ps1 -Part 강제    강제 시트만 (11.24 더한 K46·K47). -Part 자연 / 단독 / 규칙도 됨, 여러 개는 쉼표로
#   .\scripts\run_5th_dev.ps1 -Yes          랭퓨즈 프로젝트를 묻지 않고 진행
# 무엇: 1·3·4·5번을 고친 코드(P-098~P-101)를 5차 개발용 문항으로 확인한다. 결과를 읽고 더 고칠지 정한다 (근거 숫자는 5차 평가용에서)
# 순서
#   0 오프라인 테스트 (LLM 없음). 실패가 있으면 멈춤
#   1 랭퓨즈 연결 확인. 연결된 랭퓨즈 프로젝트 이름을 보여 주고, 맞는지 물어본다 (P-103). .env에 랭퓨즈 키가 두 번 있으면 여기서 멈춤
#   2 지침을 랭퓨즈 Prompts에 맞춤 (새 지침 n3_risk 올리기). 실패해도 실행은 계속 (지침은 저장소 파일을 읽으므로 동작은 같음)
#   3 5차 개발용 전체: 자연 3회 + 검수 단독(K13) 3회 + 강제(K46·K47) 3회 (scripts\run_4th_261112.py --set 5차개발용 --repeat 3 --repeat-all). 30분 안팎
#     -Part 강제면 강제 14턴 × 3회만. 8분 안팎
#   4 3번에서 API 오류가 난 대화만 다시 돌리기 (같은 결과 폴더에 이어서)
# 결과는 results\run4th_5차개발용_<시각>\결과.xlsx, 전체 기록은 results\run_5th_dev_<시각>.log
# 키는 .env에서 읽고 출력하지 않는다. 랭퓨즈에 기록하려면 Docker Desktop에서 langfuse가 떠 있어야 한다

param([switch]$NoLangfuse, [switch]$Yes, [string[]]$Part)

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
$log = Join-Path $root "results\run_5th_dev_$stamp.log"
Start-Transcript -Path $log | Out-Null

# 절전 막기. 끝나면 원래대로
Add-Type -Namespace Win32 -Name Power -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint esFlags);'
[Win32.Power]::SetThreadExecutionState([uint32]2147483649) | Out-Null

function Latest-Run {
    Get-ChildItem (Join-Path $root "results") -Directory -Filter "run4th_5차개발용_*" -ErrorAction SilentlyContinue |
        Sort-Object Name -Descending | Select-Object -First 1
}

$lfOff = @()
if ($NoLangfuse) { $lfOff = @("--no-langfuse") }
$partArgs = @()
if ($Part) { $partArgs = @("--part") + ($Part | ForEach-Object { $_ -split "," } | Where-Object { $_ }) }
$common = @("scripts\run_4th_261112.py", "--set", "5차개발용", "--repeat", "3", "--repeat-all") + $partArgs + $lfOff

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
            Write-Host "(랭퓨즈 없이 돌리려면 .\scripts\run_5th_dev.ps1 -NoLangfuse)"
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

    $before = Latest-Run
    Write-Host ""
    $what = if ($Part) { ($Part -join ",") + " 3회" } else { "전체: 자연 · 검수 단독 · 강제 3회" }
    Write-Host "===== 3. 5차 개발용 $what ====="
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
    if ($run) { Write-Host ("결과: results\" + $run.Name + "\결과.xlsx") }
    Write-Host "기록 파일: $log"
    Write-Host "끝나면 Claude에게 '다 돌았음'이라고 알려 주세요. 결과 폴더를 읽고 정리합니다."
    Stop-Transcript | Out-Null
}
