# 6차 기준점 한 번에 돌리기 (2026.12.01) — 6차 코드를 고치기 전에, 지금 코드(5차, 지문 697dd47afb)로 '전' 숫자를 잰다
#   .\scripts\run_6th_baseline.ps1               기존 개발용 61턴 × 3회 (12.01 돌림)
#   .\scripts\run_6th_baseline.ps1 -Part T6      측정용 추가분 6차(T6, id 앞머리 T6만) 규칙 · 자연 3회 + 검수 단독 10회 (12.03 T6 넣은 뒤)
#   -NoLangfuse  랭퓨즈 없이 (결과 파일은 똑같이 나옴)    -Yes  랭퓨즈 프로젝트를 묻지 않고 진행
#   -Again       같은 코드 지문으로 이미 돌린 기록이 있어도 다시 돌림
# 왜: 61턴은 5차 코드로 돌린 적이 없다 (마지막 11.12 4차 코드). 6차에서 의도 · 경로 · 첫 줄이 바뀐 턴을 가리려면 고치기 전 숫자가 있어야 한다 (6차 계획에서 정함)
#     T6(측정용 추가분 6차)도 같은 지문으로 잰다 (-Part T6). 측정용추가분 엑셀의 T5 줄은 11.29에 이미 쟀으니 T6 줄만 돈다 (--id-prefix T6)
#     T6의 본인_확인은 빈 칸 = O 라서 build_test_add --check(빈 칸 세기)를 거치지 않는다
# 순서
#   0 오프라인 테스트 (LLM 없음). 실패가 있으면 멈춤
#   1 코드 지문 확인. 697dd47afb가 아니면 멈춤 (src · prompts를 고친 뒤면 기준점이 아님)
#   2 랭퓨즈 연결 확인 + 프로젝트 이름 묻기 (.env에 랭퓨즈 키가 두 번 있으면 멈춤) → 지침을 랭퓨즈 Prompts에 맞춤
#   3 (61턴) 기존 개발용 61턴 × 3회: eval\run_dev.py --mode D --fast-path --repeat 3 (4차 run_4th.ps1 3단계와 같은 명령). 40분 안팎
#   3 (T6)   scripts\run_4th_261112.py --set 측정용추가 --id-prefix T6 --part 규칙 자연 --repeat 3 --repeat-all (112턴 × 3회) → 4 --part 단독 --repeat 10 --repeat-all (28줄 × 10회). run_5th_test.ps1 -Part 추가분과 같은 명령
# 끝나면 results\기준점_실행기록.csv 에 한 줄 남긴다 (시각 · 파트 · 코드 지문 · 결과 파일). 전체 기록은 results\run_6th_baseline_<파트>_<시각>.log
# 새 판정 말('안내 행동 대조' 등)은 결과 파일로 나중에 계산한다 (85턴 · T5와 같은 방식). 키는 .env에서 읽고 출력하지 않는다

param([ValidateSet("61턴", "T6")][string]$Part = "61턴", [switch]$NoLangfuse, [switch]$Yes, [switch]$Again,
      [string]$Fingerprint = "697dd47afb")

$ErrorActionPreference = "Continue"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$py = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { Write-Host "가상환경 python을 찾지 못했습니다: $py"; exit 1 }
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUNBUFFERED = "1"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$results = Join-Path $root "results"
New-Item -ItemType Directory -Force -Path $results | Out-Null
$record = Join-Path $results "기준점_실행기록.csv"

if ((Test-Path $record) -and -not $Again) {
    $same = @(Import-Csv $record -Encoding UTF8 | Where-Object { $_.파트 -eq $Part -and $_.코드지문 -eq $Fingerprint })
    if ($same.Count -gt 0) {
        Write-Host ("이미 이 코드(" + $Fingerprint + ")로 " + $Part + " 기준점을 돌린 기록이 있어 멈춥니다: " + $same[-1].결과)
        Write-Host "일부러 다시 돌릴 때만 -Again"
        exit 1
    }
}

$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$log = Join-Path $results "run_6th_baseline_${Part}_$stamp.log"
Start-Transcript -Path $log | Out-Null

Add-Type -Namespace Win32 -Name Power -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint esFlags);'
[Win32.Power]::SetThreadExecutionState([uint32]2147483649) | Out-Null

$lfOff = @()
if ($NoLangfuse) { $lfOff = @("--no-langfuse") }
$outputs = @()
function Latest-Run { Get-ChildItem $results -Directory -Filter "run4th_측정용추가_*" | Sort-Object LastWriteTime -Descending | Select-Object -First 1 }
function Run-Add($label, $partArgs) {
    $runArgs = @("scripts\run_4th_261112.py", "--set", "측정용추가", "--id-prefix", "T6") + $lfOff + $partArgs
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
    return ("results\" + $run.Name + "\결과.xlsx")
}
$finished = $false
try {
    Write-Host "===== 0. 오프라인 테스트 ====="
    $t = & $py tests\test_offline.py 2>&1
    $t | Select-Object -Last 3 | Out-Host
    $ok = @($t | Where-Object { "$_" -match "통과 \d+ · 실패 0\s*$" }).Count -gt 0
    if (-not $ok) { Write-Host "오프라인 테스트에 실패가 있어 멈춥니다. 위 결과를 붙여 주세요."; exit 1 }

    Write-Host ""
    Write-Host "===== 1. 코드 지문 확인 ====="
    $fp = (& $py -c "import sys; sys.path.insert(0, 'scripts'); import run_4th_261112 as m; print(m.code_fingerprint())" 2>&1 | Select-Object -Last 1).ToString().Trim()
    Write-Host "지금 코드 지문: $fp (기준점: $Fingerprint)"
    if ($fp -ne $Fingerprint) {
        Write-Host "src · prompts가 5차 때와 달라 멈춥니다. 기준점은 고치기 전 코드로만 잽니다. 위 지문을 Claude에게 알려 주세요."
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
        Write-Host ""
        Write-Host "===== 2-2. 지침을 랭퓨즈 Prompts에 맞춤 ====="
        & $py scripts\langfuse_setup.py --prompts-only | Out-Host
        if ($LASTEXITCODE -ne 0) { Write-Host "지침 맞추기가 실패했지만 실행은 계속합니다 (지침은 저장소 파일을 읽음)." }
    }

    if ($Part -eq "T6") {
        $r1 = Run-Add "3. T6 규칙 · 자연 3회" @("--part", "규칙", "자연", "--repeat", "3", "--repeat-all")
        if ($r1) { $outputs += $r1 }
        $r2 = Run-Add "4. T6 검수 단독 10회" @("--part", "단독", "--repeat", "10", "--repeat-all")
        if ($r2) { $outputs += $r2 }
        $finished = $true
        return
    }

    Write-Host ""
    Write-Host "===== 3. 기존 개발용 61턴 × 3회 ====="
    $start = Get-Date
    $runArgs = @("eval\run_dev.py", "--mode", "D", "--fast-path", "--repeat", "3") + $lfOff
    & $py @runArgs | Tee-Object -Variable devOut | Out-Host
    $errCount = @($devOut | Where-Object { "$_" -match "\] \S+ 오류: " }).Count
    $file = Get-ChildItem $results -File -Filter "dev_D_x3_*.xlsx" |
        Where-Object { $_.LastWriteTime -ge $start } |
        Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if (-not $file) { Write-Host "61턴 결과 파일을 찾지 못했습니다. 위 메시지를 붙여 주세요."; exit 3 }
    $outputs += ("results\" + $file.Name)
    if ($errCount -gt 0) { Write-Host "API 오류가 난 턴: $errCount 개 (결과 파일의 '오류' 칸). 끝난 뒤 Claude에게 알려 주세요." }
    $finished = $true
}
finally {
    [Win32.Power]::SetThreadExecutionState([uint32]2147483648) | Out-Null
    if ($finished -and $outputs.Count -gt 0) {
        $line = [pscustomobject]@{ 시각 = $stamp; 파트 = $Part; 코드지문 = $Fingerprint; 결과 = ($outputs -join " · ") }
        if (Test-Path $record) { $line | Export-Csv $record -Append -NoTypeInformation -Encoding UTF8 }
        else { $line | Export-Csv $record -NoTypeInformation -Encoding UTF8 }
    }
    Write-Host ""
    foreach ($o in $outputs) { Write-Host "결과: $o" }
    Write-Host "기록 파일: $log"
    Write-Host "끝나면 Claude에게 '다 돌았음'이라고 알려 주세요. 11.12 4차 결과와 견줘 정리합니다."
    Stop-Transcript | Out-Null
}
