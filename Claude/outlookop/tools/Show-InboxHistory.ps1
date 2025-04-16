<#
  列出收件匣每封信，並統計每位寄件者過去的信被歸到哪些資料夾，作為手動分類或新增規則的參考（唯讀）。
  也會顯示分類程式對這封信的判斷（本月分類紀錄）。掃描全部信箱與 PST 可能要幾分鐘。
  用法：pwsh -File tools\Show-InboxHistory.ps1 [-StoreMatch '^(2026|2025)$']
#>
param([string]$StoreMatch = '')   # 只掃顯示名稱符合的 PST／信箱（正規表示式），空白＝全部
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$Root = Split-Path -Parent $PSScriptRoot
$ns = (New-Object -ComObject Outlook.Application).GetNamespace('MAPI'); $inbox = $ns.GetDefaultFolder(6)
function Get-Addr($m) {
  $a = ([string]$m.SenderEmailAddress).ToLower()
  if ($m.SenderEmailType -eq 'EX') { try { $u = $m.Sender.GetExchangeUser(); if ($u) { $a = ([string]$u.PrimarySmtpAddress).ToLower() } } catch {} }
  if ($a -match '/cn=(?:[^/]*-)?([^/-]+)$') { $a = $Matches[1] }
  $a
}
$items = @(foreach ($m in $inbox.Items) { $m })
"收件匣 {0} 封" -f $items.Count
if (-not $items.Count) { return }
$want = @{}; foreach ($m in $items) { $want[(Get-Addr $m)] = @{} }
# 歷史：不含收件匣、刪除的郵件、垃圾郵件、可疑郵件待審
$skip = @($ns.GetDefaultFolder(6).EntryID, $ns.GetDefaultFolder(3).EntryID, $ns.GetDefaultFolder(23).EntryID)
function Scan($f, $path) {
  if ($skip -contains $f.EntryID -or $f.Name -eq '可疑郵件待審') { return }
  if ($f.DefaultItemType -eq 0) {
    foreach ($it in $f.Items) {
      try { $a = Get-Addr $it } catch { continue }
      if ($want.ContainsKey($a)) { $want[$a][$path] = 1 + [int]$want[$a][$path] }
    }
  }
  foreach ($sf in $f.Folders) { Scan $sf "$path\$($sf.Name)" }
}
foreach ($st in $ns.Stores) {
  if ($StoreMatch -and $st.DisplayName -notmatch $StoreMatch) { continue }
  $r = $st.GetRootFolder(); foreach ($f in $r.Folders) { Scan $f "\\$($st.DisplayName)\$($f.Name)" }
}
$clsPath = Join-Path $Root "紀錄\$(Get-Date -Format yyyy-MM)\分類紀錄.csv"
$cls = if (Test-Path $clsPath) { @(Import-Csv $clsPath -Encoding UTF8) } else { @() }
foreach ($m in $items) {
  $a = Get-Addr $m
  "`n■ {0:MM-dd HH:mm}｜{1}（{2}）" -f $m.ReceivedTime, $m.SenderName, $a
  "  主旨：{0}" -f $m.Subject
  "  收件者：{0}｜副本：{1}" -f $m.To, $m.CC
  $r = $cls | Where-Object { $_.'主旨' -eq $m.Subject } | Select-Object -Last 1
  if ($r) { "  分類程式：{0}｜{1}｜學習建議：{2}" -f $r.'規則', $r.'動作', $r.'學習建議' }
  $h = $want[$a]
  if ($h.Count) { "  過去歸檔：" + (($h.GetEnumerator() | Sort-Object Value -Descending | ForEach-Object { "$($_.Key) $($_.Value) 封" }) -join '、') } else { "  過去歸檔：無" }
  $b = ([string]$m.Body) -replace '\s+', ' '; "  內文開頭：" + $b.Substring(0, [Math]::Min(150, $b.Length))
}
