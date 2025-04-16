<#
  永久刪除 tingsung@msi.com 信箱「刪除的郵件」與「可疑郵件待審」兩個資料夾裡的所有項目（含子資料夾裡的項目）。
  使用者要求不經確認直接永久刪除（2026-12-18）。這是唯一「無法用 Undo-MailOp 復原」的工具：
  每個項目照樣寫一筆操作紀錄（動作「刪除」、新位置「永久刪除」，記下主旨／寄件者／收信時間），但沒有復原資訊。

  做法：先把「可疑郵件待審」和「刪除的郵件」子資料夾裡的項目集中搬到「刪除的郵件」根目錄、刪除子資料夾，
  再逐一刪除根目錄的項目（在「刪除的郵件」根目錄刪除＝永久刪除，等同 Shift+Delete），重新掃描最多 3 輪直到清空。
  「可疑郵件待審」資料夾本身保留。紀錄的「原位置」是項目原本所在的資料夾。

  用法：
    pwsh -NoProfile -ExecutionPolicy Bypass -File tools\Clear-TrashFolders.ps1            直接永久刪除
    pwsh -NoProfile -ExecutionPolicy Bypass -File tools\Clear-TrashFolders.ps1 -Preview   只列出會刪除的項目
  Outlook 沒開就不做（不在背景啟動 Outlook）。
#>
param(
  [switch]$Preview,
  [string]$Mailbox = 'tingsung@msi.com',
  [string]$SuspiciousFolder = '可疑郵件待審',
  [ValidateSet('Claude', '使用者')][string]$Actor = 'Claude'
)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
if (-not (Get-Process OUTLOOK -ErrorAction SilentlyContinue)) { Write-Host 'Outlook 沒有開，不做。'; return }
$OpLog = Join-Path (Split-Path -Parent $PSScriptRoot) 'Write-OpLog.ps1'
$ns = (New-Object -ComObject Outlook.Application).GetNamespace('MAPI')
$root = $ns.Folders.Item($Mailbox)
$deleted = $root.Store.GetDefaultFolder(3)
$susp = $null; try { $susp = $root.Folders.Item($SuspiciousFolder) } catch { Write-Host "找不到資料夾「$SuspiciousFolder」，只處理刪除的郵件" }

function Get-Desc($it) {
  $s = [string]$it.Subject; if (-not $s) { $s = '（無主旨）' }
  $who = ''; try { $who = [string]$it.SenderName } catch {}
  $t = $null; foreach ($p in 'ReceivedTime', 'Start', 'CreationTime') { try { $t = $it.$p; if ($t) { break } } catch {} }
  $x = @(); if ($who) { $x += "寄件者 $who" }; if ($t) { $x += ('收信 {0:yyyy-MM-dd HH:mm:ss}' -f $t) }
  if ($x) { "$s（$($x -join '，')）" } else { $s }
}
# 收集資料夾（含子資料夾）裡的所有項目：@{ Item; Desc; Path }
function Get-AllItems($f) {
  $list = @()
  $items = $f.Items
  for ($i = $items.Count; $i -ge 1; $i--) { $it = $items.Item($i); $list += [pscustomobject]@{ Item = $it; Desc = (Get-Desc $it); Path = $f.FolderPath } }
  foreach ($sub in $f.Folders) { $list += Get-AllItems $sub }
  $list
}

$suspItems = @(); if ($susp) { $suspItems = @(Get-AllItems $susp) }
$delItems = @(Get-AllItems $deleted)
$delSubs = @($deleted.Folders | ForEach-Object { $_ })
Write-Host ("「{0}」{1} 個項目；「{2}」{3} 個項目、{4} 個子資料夾" -f $SuspiciousFolder, $suspItems.Count, '刪除的郵件', $delItems.Count, $delSubs.Count)
if ($Preview) {
  foreach ($x in $suspItems + $delItems) { Write-Host "  將永久刪除：$($x.Path)｜$($x.Desc)" }
  foreach ($s in $delSubs) { Write-Host "  將永久刪除子資料夾：$($s.FolderPath)" }
  return
}

$ok = 0; $fail = 0
$note = '永久刪除（使用者要求不經確認；無法用 Undo-MailOp 復原）'
# 1. 「可疑郵件待審」與「刪除的郵件」子資料夾裡的項目：先集中搬到「刪除的郵件」根目錄，記下原位置
#    （只有在「刪除的郵件」根目錄裡刪除才是永久刪除；子資料夾裡刪除只會掉到根目錄）
$origin = @{}   # 搬過去後的 EntryID → 原資料夾
$originByDesc = @{}
foreach ($x in @($suspItems) + @($delItems | Where-Object { $_.Path -ne $deleted.FolderPath })) {
  try {
    $moved = $x.Item.Move($deleted)
    $origin[$moved.EntryID] = $x.Path
    if (-not $originByDesc.ContainsKey($x.Desc)) { $originByDesc[$x.Desc] = New-Object System.Collections.Queue }
    $originByDesc[$x.Desc].Enqueue($x.Path)
  } catch { Write-Host "  ✘ 搬到刪除的郵件失敗：$($x.Path)｜$($x.Desc)：$($_.Exception.Message)" -ForegroundColor Red; $fail++ }
}
# 2. 刪除的郵件底下的子資料夾（裡面的項目已搬出）
foreach ($s in $delSubs) {
  try {
    $p = $s.FolderPath; $s.Delete()
    $id = & $OpLog -Actor $Actor -Category '郵件資料夾' -Action '刪除' -Target $p -From $deleted.FolderPath -To '永久刪除' -Note $note
    Write-Host "  ✔ $id｜子資料夾 $p"; $ok++
  } catch { Write-Host "  ✘ 子資料夾 $($s.FolderPath)：$($_.Exception.Message)" -ForegroundColor Red; $fail++ }
}
# 3. 「刪除的郵件」根目錄逐一刪除＝永久刪除；刪完重新掃描，最多 3 輪（刪子資料夾時掉下來的項目也會清掉）
$logged = @{}
for ($pass = 1; $pass -le 3; $pass++) {
  $items = $deleted.Items
  if ($items.Count -eq 0) { break }
  for ($i = $items.Count; $i -ge 1; $i--) {
    $it = $items.Item($i); $eid = $it.EntryID; $desc = Get-Desc $it
    $from = $deleted.FolderPath
    if ($origin.ContainsKey($eid)) { $from = $origin[$eid] }
    elseif ($originByDesc.ContainsKey($desc) -and $originByDesc[$desc].Count) { $from = $originByDesc[$desc].Dequeue() }
    try {
      $it.Delete()
      if (-not $logged.ContainsKey($eid)) {
        $logged[$eid] = 1
        $id = & $OpLog -Actor $Actor -Category '郵件' -Action '刪除' -Target $desc -From $from -To '永久刪除' -Note $note
        Write-Host "  ✔ $id｜$from｜$desc"; $ok++
      }
    } catch { Write-Host "  ✘ $from｜$desc：$($_.Exception.Message)" -ForegroundColor Red; $fail++ }
  }
}
# 4. 確認
$left1 = $(if ($susp) { $susp.Items.Count } else { 0 }); $left2 = $deleted.Items.Count; $left3 = $deleted.Folders.Count
Write-Host ("完成：永久刪除 {0} 個，失敗 {1} 個；剩餘「{2}」{3} 個、「刪除的郵件」{4} 個項目／{5} 個子資料夾" -f $ok, $fail, $SuspiciousFolder, $left1, $left2, $left3)
if ($left1 -or $left2 -or $left3) { Write-Host '!! 還有沒刪掉的項目，請檢查' -ForegroundColor Yellow }
