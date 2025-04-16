<#
  手動把收件匣的一封信搬到指定資料夾，寫操作紀錄並附復原資訊（可用 Undo-MailOp.ps1 復原）。
  預設只在剛好找到 1 封時才搬；-Preview 只列出符合的信不搬。
  用法：
    pwsh -File tools\Move-MailWithLog.ps1 -SubjectMatch '宣導' -Dest '\\2026\broadcast' -Note '使用者指示歸到 broadcast'
    pwsh -File tools\Move-MailWithLog.ps1 -SubjectMatch '^Jira ticket update$' -SenderMatch 'leonlin' -Dest '\\2025-10：ms5586-barco-god-mtk-g520-mt8371-android15-mdep\android-15/14' -Note '…'
  -Dest 寫法：\\<PST 或信箱顯示名稱>\<資料夾>\<子資料夾>
#>
param(
  [Parameter(Mandatory)][string]$SubjectMatch,   # 主旨正規表示式
  [string]$SenderMatch = '',                     # 寄件者（名稱或地址）正規表示式，選填
  [Parameter(Mandatory)][string]$Dest,
  [string]$Note = '手動分類',
  [switch]$Preview
)
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$ns = (New-Object -ComObject Outlook.Application).GetNamespace('MAPI'); $inbox = $ns.GetDefaultFolder(6)
$hits = @(foreach ($x in $inbox.Items) { if ([string]$x.Subject -match $SubjectMatch -and (-not $SenderMatch -or "$($x.SenderName) $($x.SenderEmailAddress)" -match $SenderMatch)) { $x } })
foreach ($x in $hits) { "符合：{0:MM-dd HH:mm}｜{1}｜{2}" -f $x.ReceivedTime, $x.SenderName, $x.Subject }
if ($Preview) { return }
if ($hits.Count -ne 1) { throw "符合 $($hits.Count) 封，不是 1 封，未搬移（請把條件寫精確一點）" }
$parts = $Dest.TrimStart('\').Split('\')
$store = $ns.Stores | Where-Object { $_.DisplayName -eq $parts[0] } | Select-Object -First 1
if (-not $store) { throw "找不到「$($parts[0])」" }
# 2026-12-23 修正：原本用 $dest，和 [string]$Dest 參數是同一個變數（不分大小寫），資料夾物件被轉成字串而永遠找不到子資料夾
$destFolder = $store.GetRootFolder()
for ($i = 1; $i -lt $parts.Count; $i++) { $next = $null; foreach ($f in $destFolder.Folders) { if ($f.Name -eq $parts[$i]) { $next = $f } }; if (-not $next) { throw "找不到資料夾「$($parts[$i])」" }; $destFolder = $next }
$m = $hits[0]
# 搬移前先記下欄位（搬移後原物件會失效）
$subj = $m.Subject; $sender = "$($m.SenderName) $($m.SenderEmailAddress)"; $recv = ([datetime]$m.ReceivedTime).ToString('yyyy-MM-dd HH:mm:ss'); $fromPath = $inbox.FolderPath
$origFolderId = $inbox.EntryID; $origStoreId = $inbox.StoreID
$new = $m.Move($destFolder)
$undo = [pscustomobject]@{ type = 'move'; entryId = $new.EntryID; storeId = $destFolder.StoreID; origFolderId = $origFolderId; origStoreId = $origStoreId; removeCategory = '' } | ConvertTo-Json -Compress
$id = & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $Root 'Write-OpLog.ps1') -Actor Claude -Category 郵件 -Action 移動 -Target "$subj（寄件者 $sender，收信 $recv）" -From $fromPath -To $destFolder.FolderPath -Note $Note -UndoInfo $undo
"已搬移：{0} → {1}" -f $fromPath, $destFolder.FolderPath
"操作ID：$id"
"收件匣剩 {0} 封" -f $inbox.Items.Count
