<#
  一次對多個資料夾跑 Classify-Inbox.ps1 -Backtest，列出各資料夾的摘要與「會被分到別的資料夾」的信（唯讀）。
  改 rules.json 後用來檢查有沒有新的誤判。-Highlight 只列判斷依據符合的行（例如新規則的關鍵字）。
  用法：
    pwsh -File tools\Test-RulesBacktest.ps1                         （2026 的所有郵件資料夾）
    pwsh -File tools\Test-RulesBacktest.ps1 -Targets '2026|broadcast','2025-10：ms5586-barco-god-mtk-g520-mt8371-android15-mdep|android-15/14' -Highlight '群組'
  -Targets 每項寫「PST 顯示名稱|資料夾名稱」；只寫 PST 顯示名稱＝該 PST 第一層所有郵件資料夾。
#>
param(
  [string[]]$Targets = @('2026'),
  [string]$Highlight = ''
)
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$Root = Split-Path -Parent $PSScriptRoot
$cls = Join-Path $Root 'mail-classifier\Classify-Inbox.ps1'
$ns = (New-Object -ComObject Outlook.Application).GetNamespace('MAPI')
$list = @()
foreach ($t in $Targets) {
  $storeName, $folder = $t -split '\|', 2
  $st = $ns.Stores | Where-Object { $_.DisplayName -eq $storeName } | Select-Object -First 1
  if (-not $st) { "⚠ 找不到 PST「$storeName」"; continue }
  if ($folder) { $list += ,@($st.FilePath, $folder) }
  else { foreach ($f in $st.GetRootFolder().Folders) { if ($f.DefaultItemType -eq 0 -and $f.Items.Count) { $list += ,@($st.FilePath, $f.Name) } } }
}
foreach ($x in $list) {
  $out = & $cls -Backtest -StorePath $x[0] -Folder $x[1] -ShowDiff 6>&1 2>&1 | ForEach-Object { "$_" }
  $out | Where-Object { $_ -like '== *' }
  $diff = @($out | Where-Object { $_ -match '^\s+\[R' })
  if ($Highlight) { $diff = @($diff | Where-Object { $_ -match $Highlight }) }
  $diff | ForEach-Object { "   $_" }
}
