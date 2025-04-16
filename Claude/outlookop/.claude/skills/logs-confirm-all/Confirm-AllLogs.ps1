<#
  把操作紀錄、分類紀錄、可疑信件紀錄（所有月份）的未確認列全部標記為已確認，並自我檢查。
  1. 備份每個月份的 已確認.json
  2. 用 Review-Logs.ps1 -ConfirmAll 標記（和 UI「全部標記已確認」按鈕同一段程式）
  3. 比對備份：只能新增，不能有消失或被改的確認
  4. 截圖（預設畫面＋各紀錄全部列）供檢查
  輸出最後一行是截圖資料夾路徑。
#>
param([string]$LogRoot = '')   # 測試用：指定別的紀錄資料夾
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$ErrorActionPreference = 'Stop'
$Root = 'C:\Users\tingsung\Desktop\trash\ai-agent-mini-program\Claude\outlookop'
if (-not $LogRoot) { $LogRoot = Join-Path $Root '紀錄' }
$Types = @('操作紀錄', '分類紀錄', '可疑信件紀錄')
# 備份與截圖放在紀錄資料夾底下（不放 TEMP，以免被系統清掉；紀錄\ 不進 git）
$work = Join-Path $LogRoot ("確認備份\" + (Get-Date -Format 'yyyyMMdd-HHmmss'))
New-Item -ItemType Directory -Force $work | Out-Null

function Read-ConfJson($p) {
  $h = @{}; foreach ($t in $Types) { $h[$t] = @{} }
  if (Test-Path $p) { $j = Get-Content $p -Raw -Encoding UTF8 | ConvertFrom-Json; foreach ($t in $Types) { if ($j.$t) { foreach ($q in $j.$t.PSObject.Properties) { $h[$t][$q.Name] = [string]$q.Value } } } }
  $h
}

# 1. 備份
$months = @(Get-ChildItem $LogRoot -Directory | Where-Object { $_.Name -match '^\d{4}-\d{2}$' } | ForEach-Object Name)
$before = @{}
foreach ($m in $months) {
  $p = Join-Path $LogRoot "$m\已確認.json"
  if (Test-Path $p) { Copy-Item $p (Join-Path $work "已確認-備份-$m.json") }
  $before[$m] = Read-ConfJson $p
}
"備份：$work"

# 2. 標記（Windows PowerShell，STA，和 Review-Logs.cmd 相同）
& powershell.exe -NoProfile -STA -ExecutionPolicy Bypass -File (Join-Path $Root 'Review-Logs.ps1') -ConfirmAll -SnapshotDir $work -LogRoot $LogRoot
if ($LASTEXITCODE) { throw "Review-Logs.ps1 -ConfirmAll 失敗（$LASTEXITCODE）" }

# 3. 比對
$bad = 0
foreach ($m in $months) {
  $after = Read-ConfJson (Join-Path $LogRoot "$m\已確認.json")
  foreach ($t in $Types) {
    $b = $before[$m][$t]; $a = $after[$t]
    $added = @($a.Keys | Where-Object { -not $b.ContainsKey($_) }).Count
    $lost = @($b.Keys | Where-Object { -not $a.ContainsKey($_) }).Count
    $chg = @($b.Keys | Where-Object { $a.ContainsKey($_) -and $a[$_] -ne $b[$_] }).Count
    "檢查 $m $t：原有 $($b.Count)，新增 $added，消失 $lost，被改 $chg"
    $bad += $lost + $chg
  }
}
if ($bad) { "!! 有 $bad 筆原有確認消失或被改，請用備份還原：$work" } else { "檢查通過：只新增確認，原有確認都沒動" }
"截圖：$work"
