<#
  回測可疑郵件判斷：對「正常信」資料夾逐一用 Check-SuspiciousMail.ps1 的測試模式計分（唯讀），列出會被誤判（達門檻）的信。
  預設資料夾：Outlook 有開著的年度 PST（2024–2027）每個第一層郵件資料夾、ms5586 專案 PST。
  用法：pwsh -File tools\Test-SuspiciousBacktest.ps1 [-Pst 'D:\msimail\2026.pst', …] [-ShowAll]
        -ShowAll：連 1 分以上未達門檻的信也列出（看分數分布用）
  另外請自己跑：收件匣（-TestDefaultFolder 6）看漏掉的信是否已達門檻；自我測試（-SelfTest）。
#>
param([string[]]$Pst = @(), [switch]$ShowAll)
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$Root = Split-Path -Parent $PSScriptRoot
$chk = Join-Path $Root 'suspicious-mail\Check-SuspiciousMail.ps1'
$ns = (New-Object -ComObject Outlook.Application).GetNamespace('MAPI')
if (-not $Pst.Count) {
  $Pst = @($ns.Stores | Where-Object { $_.FilePath -match '\\(202[4-7]|2025-10：ms5586[^\\]*)\.pst$' } | ForEach-Object { $_.FilePath })
}
"PST：" + ($Pst -join '、')
$total = 0; $hit = 0
$extra = @(); if ($ShowAll) { $extra = @('-ShowAll') }
function Show-Out($lines) {
  foreach ($o in $lines) {
    $l = [string]$o   # Write-Host 的輸出是 InformationRecord，先轉成字串
    if ($l -match '^==.*檢查 (\d+) 封，達門檻\(\d+\) (\d+) 封') { $script:total += [int]$Matches[1]; $script:hit += [int]$Matches[2] }
    if ($l -match '^\[|^      |^==') { $l }
  }
}
foreach ($p in $Pst) {
  $st = $ns.Stores | Where-Object { $_.FilePath -eq $p }
  if (-not $st) { "（$p 沒有在 Outlook 開著，略過）"; continue }
  foreach ($f in $st.GetRootFolder().Folders) {
    if ($f.DefaultItemType -ne 0 -or $f.Items.Count -eq 0) { continue }
    Show-Out (& $chk -TestStorePath $p -TestFolder $f.Name @extra *>&1)
  }
}
"== 合計：檢查 $total 封正常信，達門檻（會被誤判） $hit 封"
