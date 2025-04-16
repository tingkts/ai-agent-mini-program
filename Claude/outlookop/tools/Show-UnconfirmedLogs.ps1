<#
  列出紀錄檢視工具（Review-Logs）裡還沒確認的紀錄（所有月份、三種紀錄），唯讀。
  用法：pwsh -NoProfile -ExecutionPolicy Bypass -File tools\Show-UnconfirmedLogs.ps1 [-LogRoot <紀錄資料夾>]
  確認鍵算法和 Review-Logs.ps1 的 Get-RowKey 相同（整列內容 SHA1 前 16 碼）。
#>
param([string]$LogRoot = '')
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$Root = Split-Path -Parent $PSScriptRoot
if (-not $LogRoot) { $LogRoot = Join-Path $Root '紀錄' }
$Types = @('操作紀錄', '分類紀錄', '可疑信件紀錄')
$sha = [Security.Cryptography.SHA1]::Create()
function Get-RowKey($row, $cols) {
  $s = ($cols | ForEach-Object { [string]$row.$_ }) -join [char]31
  ([BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($s)))).Replace('-', '').Substring(0, 16)
}
$total = 0
foreach ($m in (Get-ChildItem $LogRoot -Directory | Where-Object { $_.Name -match '^\d{4}-\d{2}$' } | Sort-Object Name).Name) {
  $cp = Join-Path $LogRoot "$m\已確認.json"
  $j = if (Test-Path $cp) { Get-Content $cp -Raw -Encoding UTF8 | ConvertFrom-Json } else { $null }
  foreach ($t in $Types) {
    $p = Join-Path $LogRoot "$m\$t.csv"; if (-not (Test-Path $p)) { continue }
    $rows = @(Import-Csv $p -Encoding UTF8); if (-not $rows.Count) { continue }
    $cols = @($rows[0].PSObject.Properties.Name)
    $keys = @{}; if ($j -and $j.$t) { foreach ($q in $j.$t.PSObject.Properties) { $keys[$q.Name] = 1 } }
    $u = @($rows | Where-Object { -not $keys.ContainsKey((Get-RowKey $_ $cols)) })
    $total += $u.Count
    "=== $m $t：未確認 $($u.Count) / 共 $($rows.Count)"
    foreach ($r in $u) { ($cols | Where-Object { $_ -ne '復原資訊' -and [string]$r.$_ -ne '' } | ForEach-Object { "$_=$($r.$_)" }) -join ' | ' }
  }
}
"合計未確認 $total 筆"
