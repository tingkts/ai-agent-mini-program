<#
  「立刻執行」：先跑排程「Outlook 可疑郵件檢查」，跑完再跑「Outlook 郵件分類」，並列出前後差異。
  用法：pwsh -File tools\Invoke-RunNow.ps1
#>
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$Root = Split-Path -Parent $PSScriptRoot
$ns = (New-Object -ComObject Outlook.Application).GetNamespace('MAPI'); $inbox = $ns.GetDefaultFolder(6)
function Get-LogRows($name) { $p = Join-Path $Root ("紀錄\{0}\{1}.csv" -f (Get-Date -Format yyyy-MM), $name); if (Test-Path $p) { @(Import-Csv $p -Encoding UTF8) } else { @() } }
"執行前收件匣：{0} 封" -f $inbox.Items.Count
foreach ($m in $inbox.Items) { "  {0:MM-dd HH:mm} | {1} | {2}" -f $m.ReceivedTime, $m.SenderName, $m.Subject }
$suB = (Get-LogRows '可疑信件紀錄').Count; $clB = (Get-LogRows '分類紀錄').Count; $opB = (Get-LogRows '操作紀錄').Count

foreach ($t in 'Outlook 可疑郵件檢查', 'Outlook 郵件分類') {
  if ((Get-ScheduledTask $t).State -eq 'Disabled') { "⚠ $t 目前是停止狀態，略過"; continue }
  $prev = (Get-ScheduledTaskInfo $t).LastRunTime
  Start-ScheduledTask $t
  $i = 0; do { Start-Sleep 1; $i++; $info = Get-ScheduledTaskInfo $t } while (((Get-ScheduledTask $t).State -eq 'Running' -or $info.LastRunTime -eq $prev) -and $i -lt 180)
  "▶ {0}：{1:HH:mm:ss} 執行，結果 {2}" -f $t, $info.LastRunTime, $(if ($info.LastTaskResult -eq 0) { '成功' } else { $info.LastTaskResult })
}

"執行後收件匣：{0} 封" -f $inbox.Items.Count
foreach ($m in $inbox.Items) { "  {0:MM-dd HH:mm} | {1} | {2}" -f $m.ReceivedTime, $m.SenderName, $m.Subject }
$su = Get-LogRows '可疑信件紀錄'; $cl = Get-LogRows '分類紀錄'; $op = Get-LogRows '操作紀錄'
"--- 新增的可疑信件紀錄：{0} 筆 ---" -f ($su.Count - $suB)
$su | Select-Object -Skip $suB | ForEach-Object { "  [{0}] {1} | {2} | {3}" -f $_.'分數', $_.'寄件地址', $_.'主旨', $_.'動作' }
"--- 新增的分類紀錄：{0} 筆 ---" -f ($cl.Count - $clB)
$cl | Select-Object -Skip $clB | ForEach-Object { "  {0} | {1} | {2} | {3}{4}" -f $_.'寄件者', $_.'主旨', $_.'規則', $_.'動作', $(if ($_.'學習建議') { '｜' + $_.'學習建議' } else { '' }) }
"--- 新增的操作紀錄（實際改動）：{0} 筆 ---" -f ($op.Count - $opB)
$op | Select-Object -Skip $opB | ForEach-Object { "  {0} [{1}] {2} {3} | {4} → {5}" -f $_.'操作ID', $_.'執行者', $_.'動作', $_.'對象', $_.'原位置', $_.'新位置' }
