# 6차 측정용 한 번에 돌리기 (2026.12.06) — 6차 코드(PC 지문 65e4203fee)로 측정용을 재서 5차 코드 기준점과 같은 문항으로 견준다
#   .\scripts\run_6th_test.ps1                  전부: 추가분(T5 + T6) → 85턴 → 61턴. 3시간 30분 · $8 안팎
#   .\scripts\run_6th_test.ps1 -Part 추가분     T5 + T6만 (가장 중요한 비교. 80분 · $4 안팎)
#   .\scripts\run_6th_test.ps1 -Part 85턴       85턴만 (65분 · $2.5 안팎)
#   .\scripts\run_6th_test.ps1 -Part 61턴       기존 개발용 61턴만 (40분 · $1.5 안팎)
#   -NoLangfuse  랭퓨즈 없이 (결과 파일은 똑같이 나옴)    -Yes  랭퓨즈 프로젝트를 묻지 않고 진행
#   -Again       같은 코드 지문으로 이미 돌린 파트도 다시 돌림 (측정용은 차수마다 한 번)
# 기준점 (5차 코드 697dd47afb)과 같은 명령으로 돈다
#   추가분  scripts\run_4th_261112.py --set 측정용추가 --part 규칙 자연 --repeat 3 --repeat-all → --part 단독 --repeat 10 --repeat-all
#           (기준점: T5 11.29 run_5th_test.ps1 -Part 추가분, T6 12.03 run_6th_baseline.ps1 -Part T6. 이번엔 T5 · T6를 한 번에 돌리고 id 앞머리로 나눠 견줌)
#   85턴    eval\run_dev.py --set test --mode D --fast-path --repeat 3 → scripts\rescore_test_4th_261116.py → eval\run_compliance.py (질문 없이 / --with-question)
#           (기준점: 11.24 run_5th_test.ps1)
#   61턴    eval\run_dev.py --mode D --fast-path --repeat 3 (기준점: 12.01 run_6th_baseline.ps1)
# 순서: 0 오프라인 테스트 → 1 코드 지문 (65e4203fee가 아니면 멈춤) → 2 랭퓨즈 확인 · 지침 맞춤 → 파트마다 실행 (API 오류 난 대화는 같은 폴더에 이어 돌림)
# 파트가 끝날 때마다 results\측정용_실행기록.csv 에 한 줄 남긴다. 중간에 멈춰도 끝난 파트는 남고, 다시 돌리면 남은 파트만 돈다
# 측정용 문장은 Claude가 실행 전에 보지 않는다. 키는 .env에서 읽고 출력하지 않는다

param([ValidateSet("전부", "추가분", "85턴", "61턴")][string]$Part = "전부", [switch]$NoLangfuse, [switch]$Yes, [switch]$Again,
      [string]$Fingerprint = "65e4203fee")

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
$record = Join-Path $results "측정용_실행기록.csv"

$parts = if ($Part -eq "전부") { @("추가분", "85턴", "61턴") } else { @($Part) }
if ((Test-Path $record) -and -not $Again) {
    $doneBefore = @(Import-Csv $record -Encoding UTF8 | Where-Object { $_.코드지문 -eq $Fingerprint } | ForEach-Object { $_.파트 })
    $skip = @($parts | Where-Object { $doneBefore -contains $_ })
    foreach ($s in $skip) { Write-Host "이미 이 코드($Fingerprint)로 측정용 $s 을 돌린 기록이 있어 건너뜁니다 (다시 돌리려면 -Again)" }
    $parts = @($parts | Where-Object { $doneBefore -notcontains $_ })
    if ($parts.Count -eq 0) { Write-Host "돌릴 파트가 없습니다."; exit 1 }
}

$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$log = Join-Path $results "run_6th_test_$stamp.log"
Start-Transcript -Path $log | Out-Null

Add-Type -Namespace Win32 -Name Power -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint esFlags);'
[Win32.Power]::SetThreadExecutionState([uint32]2147483649) | Out-Null

$lfOff = @()
if ($NoLangfuse) { $lfOff = @("--no-langfuse") }
$allOutputs = @()

function Save-Record($partName, $outs) {
    $line = [pscustomobject]@{ 시각 = (Get-Date -Format "yyyyMMdd_HHmmss"); 파트 = $partName; 코드지문 = $Fingerprint; 결과 = ($outs -join " · ") }
    if (Test-Path $record) { $line | Export-Csv $record -Append -NoTypeInformation -Encoding UTF8 }
    else { $line | Export-Csv $record -NoTypeInformation -Encoding UTF8 }
}

function Latest-Add {
    Get-ChildItem $results -Directory -Filter "run4th_측정용추가_*" -ErrorAction SilentlyContinue |
        Sort-Object Name -Descending | Select-Object -First 1
}

function Run-Add($label, $partArgs) {
    $runArgs = @("scripts\run_4th_261112.py", "--set", "측정용추가") + $lfOff + $partArgs
    $before = Latest-Add
    Write-Host ""
    Write-Host "===== $label ====="
    & $py @runArgs | Out-Host
    $run = Latest-Add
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

function Run-Dev($label, $devArgs, $filter) {
    Write-Host ""
    Write-Host "===== $label ====="
    $start = Get-Date
    $runArgs = @("eval\run_dev.py") + $devArgs + $lfOff
    & $py @runArgs | Tee-Object -Variable devOut | Out-Host
    $errCount = @($devOut | Where-Object { "$_" -match "\] \S+ 오류: " }).Count
    $file = Get-ChildItem $results -File -Filter $filter |
        Where-Object { $_.Name -notmatch "기준채점" -and $_.LastWriteTime -ge $start } |
        Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if (-not $file) { Write-Host "결과 파일을 찾지 못했습니다. 위 메시지를 붙여 주세요."; return $null }
    if ($errCount -gt 0) { Write-Host "API 오류가 난 턴: $errCount 개 (결과 파일의 '오류' 칸). 끝난 뒤 Claude에게 알려 주세요." }
    return $file
}

try {
    Write-Host "돌릴 파트: $($parts -join ' → ')"
    Write-Host ""
    Write-Host "===== 0. 오프라인 테스트 ====="
    $t = & $py tests\test_offline.py 2>&1
    $t | Select-Object -Last 3 | Out-Host
    $ok = @($t | Where-Object { "$_" -match "통과 \d+ · 실패 0\s*$" }).Count -gt 0
    if (-not $ok) { Write-Host "오프라인 테스트에 실패가 있어 멈춥니다. 위 결과를 붙여 주세요."; exit 1 }

    Write-Host ""
    Write-Host "===== 1. 코드 지문 확인 ====="
    $fp = (& $py -c "import sys; sys.path.insert(0, 'scripts'); import run_4th_261112 as m; print(m.code_fingerprint())" 2>&1 | Select-Object -Last 1).ToString().Trim()
    Write-Host "지금 코드 지문: $fp (6차 평가용과 같은 코드: $Fingerprint)"
    if ($fp -ne $Fingerprint) {
        Write-Host "코드가 6차 평가용 때와 달라 멈춥니다. 이 두 값을 Claude에게 알려 주세요."
        exit 3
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

    foreach ($p in $parts) {
        $outs = @()
        if ($p -eq "추가분") {
            $r1 = Run-Add "추가분 (T5 + T6) 규칙 · 자연 3회" @("--part", "규칙", "자연", "--repeat", "3", "--repeat-all")
            if ($r1) { $outs += $r1 }
            $r2 = Run-Add "추가분 (T5 + T6) 검수 단독 10회" @("--part", "단독", "--repeat", "10", "--repeat-all")
            if ($r2) { $outs += $r2 }
            $okPart = ($r1 -and $r2)
        }
        elseif ($p -eq "85턴") {
            $f = Run-Dev "측정용 85턴 × 3회" @("--set", "test", "--mode", "D", "--fast-path", "--repeat", "3") "test_D_x3_*.xlsx"
            $okPart = [bool]$f
            if ($f) {
                $outs += ("results\" + $f.Name)
                Write-Host ""
                Write-Host "===== 85턴 원래 기준 · 4차 기준으로 다시 채점 ====="
                & $py scripts\rescore_test_4th_261116.py ("results\" + $f.Name) | Out-Host
                $re = Get-ChildItem $results -File -Filter ($f.BaseName + "_4차기준채점*.xlsx") | Select-Object -First 1
                if ($re) { $outs += ("results\" + $re.Name) } else { Write-Host "다시 채점한 파일을 찾지 못했습니다." }
                Write-Host ""
                Write-Host "===== 85턴 검수 단독 20건 (질문 없이 / 질문과 함께) ====="
                foreach ($wq in @($false, $true)) {
                    $s2 = Get-Date
                    $cArgs = @("eval\run_compliance.py") + $lfOff
                    if ($wq) { $cArgs += "--with-question" }
                    & $py @cArgs | Out-Host
                    $c = Get-ChildItem $results -File -Filter "compliance_*.xlsx" | Where-Object { $_.LastWriteTime -ge $s2 } |
                        Sort-Object LastWriteTime -Descending | Select-Object -First 1
                    if ($c) { $outs += ("results\" + $c.Name) } else { Write-Host "검수 단독 결과 파일을 찾지 못했습니다." }
                }
            }
        }
        else {
            $f = Run-Dev "기존 개발용 61턴 × 3회" @("--mode", "D", "--fast-path", "--repeat", "3") "dev_D_x3_*.xlsx"
            $okPart = [bool]$f
            if ($f) { $outs += ("results\" + $f.Name) }
        }
        if ($okPart) { Save-Record $p $outs; $allOutputs += $outs }
        else { Write-Host "측정용 $p 이 끝까지 돌지 않아 기록에 남기지 않습니다. 위 메시지를 Claude에게 붙여 주세요." }
    }
}
finally {
    [Win32.Power]::SetThreadExecutionState([uint32]2147483648) | Out-Null
    Write-Host ""
    if ($allOutputs.Count -eq 0) { Write-Host "이번에는 측정용 결과가 새로 생기지 않았습니다. 위에서 멈춘 단계를 보세요." }
    foreach ($o in $allOutputs) { Write-Host "결과: $o" }
    Write-Host "기록 파일: $log"
    Write-Host "끝나면 Claude에게 '다 돌았음'이라고 알려 주세요. 5차 코드 기준점과 같은 문항으로 견줘 정리합니다."
    Stop-Transcript | Out-Null
}
