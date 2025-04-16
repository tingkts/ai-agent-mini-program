<#
  把 Outlook 所有開著的信箱／PST 中「未讀」的郵件標為已讀，每封寫一筆操作紀錄（可用 Undo-MailOp.ps1 改回未讀）。
  用法：
    pwsh -File tools\Set-MailRead.ps1 -Preview                 只列出未讀郵件，不改
    pwsh -File tools\Set-MailRead.ps1                          全部標為已讀
    pwsh -File tools\Set-MailRead.ps1 -FolderMatch 'broadcast' 只處理資料夾路徑符合的
    pwsh -File tools\Set-MailRead.ps1 -Actor 使用者            紀錄的執行者（預設 Claude）
  復原：Undo-MailOp.ps1 -OpId <操作ID> -Apply（或 -Since '<時間>' -Actor Claude -Apply）
  Outlook 沒開就不做（避免在背景啟動 Outlook）。
#>
param(
  [switch]$Preview,
  [string]$FolderMatch = '',
  [ValidateSet('Claude', '使用者')][string]$Actor = 'Claude'
)
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$Root = Split-Path -Parent $PSScriptRoot
$OpLog = Join-Path $Root 'Write-OpLog.ps1'
if (-not (Get-Process OUTLOOK -ErrorAction SilentlyContinue)) { Write-Host 'Outlook 沒開，停止（避免在背景啟動 Outlook）'; return }
$ns = (New-Object -ComObject Outlook.Application).GetNamespace('MAPI')

$found = New-Object System.Collections.ArrayList
function Find-Unread($f) {
  try {
    if ($f.DefaultItemType -eq 0 -and $f.UnReadItemCount -gt 0 -and (-not $FolderMatch -or $f.FolderPath -match $FolderMatch)) {
      foreach ($m in $f.Items.Restrict('[UnRead] = True')) { [void]$found.Add($m) }
    }
  } catch { Write-Host "!! $($f.FolderPath)：$($_.Exception.Message)" }
  foreach ($s in $f.Folders) { Find-Unread $s }
}
foreach ($st in $ns.Stores) { try { Find-Unread $st.GetRootFolder() } catch { Write-Host "!! $($st.DisplayName)：$($_.Exception.Message)" } }

Write-Host ("未讀郵件 {0} 封{1}" -f $found.Count, $(if ($Preview) { '（-Preview：只列出，不改）' } else { '' }))
$ok = 0; $fail = 0
foreach ($m in $found) {
  $folder = $m.Parent.FolderPath
  $recv = try { $m.ReceivedTime.ToString('yyyy-MM-dd HH:mm:ss') } catch { '' }
  $sender = try { $m.SenderEmailAddress } catch { '' }
  if ($sender -like '/o=*') { $sender = try { $m.SenderName } catch { $sender } }   # 內部舊式 Exchange 地址改顯示名稱
  $target = "{0}（寄件者 {1}，收信 {2}）" -f $m.Subject, $sender, $recv
  if ($Preview) { Write-Host "  $folder｜$target"; continue }
  try {
    $entryId = $m.EntryID; $storeId = $m.Parent.StoreID
    $m.UnRead = $false; $m.Save()
    $undo = @{ type = 'readState'; entryId = $entryId; storeId = $storeId; unread = $true } | ConvertTo-Json -Compress
    $id = & $OpLog -Actor $Actor -Category '郵件' -Action '修改' -Target $target -From $folder -To $folder -Note '標示為已讀（復原＝改回未讀）' -UndoInfo $undo
    Write-Host "  ✔ $id｜$folder｜$target"
    $ok++
  } catch { Write-Host "  ✘ $folder｜$target：$($_.Exception.Message)"; $fail++ }
}
if (-not $Preview) { Write-Host ("完成：標為已讀 {0} 封，失敗 {1} 封" -f $ok, $fail) }
