<#
  復原工具：依 操作紀錄.csv 復原操作（可疑郵件檢查、郵件分類、Claude 手動操作都適用）
    - 搬信 → 搬回原資料夾（必要時移除「可疑郵件」類別）
    - Outlook 規則啟用／停用 → 改回原本狀態
    - Outlook 類別刪除 → 加回類別
    - 郵件已讀／未讀（readState）→ 改回原本狀態
    - 新增的項目（itemCreate，例如行事曆約會）→ 刪除（移到「刪除的郵件」，還能救回）

  預設只「預覽」，加 -Apply 才會真的復原。復原本身也會寫進操作紀錄（執行者「復原工具」）。
  操作紀錄逐月存放在 紀錄\<yyyy-MM>\操作紀錄.csv，本工具會讀取所有月份。

  用法（在本資料夾開 PowerShell）：
    .\Undo-MailOp.ps1                          列出最近 20 筆可復原的操作
    .\Undo-MailOp.ps1 -List -Count 50          列出最近 50 筆
    .\Undo-MailOp.ps1 -OpId 20261209105727-ab12          預覽復原這一筆
    .\Undo-MailOp.ps1 -OpId 20261209105727-ab12 -Apply   真的復原
    .\Undo-MailOp.ps1 -Since '2026-12-09 10:00' -Apply   復原這個時間之後的全部
    .\Undo-MailOp.ps1 -Last 3 -Apply                     復原最近 3 筆
    .\Undo-MailOp.ps1 -Last 5 -Actor 背景程式 -Apply     只復原背景程式做的最近 5 筆
  一律從最新的往回復原。已經復原過的操作不會重複復原。
#>
param(
  [string[]]$OpId,
  [int]$Last = 0,
  [string]$Since = '',
  [string]$Actor = '',
  [switch]$List,
  [int]$Count = 20,
  [switch]$Apply,
  [ValidateSet('Claude', '使用者', '復原工具')][string]$By = '復原工具'
)
$ErrorActionPreference = 'Stop'
$Here  = Split-Path -Parent $MyInvocation.MyCommand.Path
$LogRoot = Join-Path $Here '紀錄'
$OpLog = Join-Path $Here 'Write-OpLog.ps1'

# 讀取所有月份資料夾的 操作紀錄.csv（紀錄\<yyyy-MM>\操作紀錄.csv）
$rows = @(Get-ChildItem -Path $LogRoot -Filter '操作紀錄.csv' -Recurse -File | Sort-Object FullName | ForEach-Object { Import-Csv $_.FullName -Encoding UTF8 })
$undone = @{}; foreach ($r in $rows) { if ($r.'動作' -eq '復原' -and $r.'復原對象') { $undone[$r.'復原對象'] = $r.'操作ID' } }
$undoable = @($rows | Where-Object { $_.'復原資訊' -and $_.'動作' -ne '復原' -and -not $undone.ContainsKey($_.'操作ID') })

function Show-Row($r) {
  $t = $r.'對象'; if ($t.Length -gt 60) { $t = $t.Substring(0, 60) + '…' }
  "{0}  {1}  [{2}] {3}  {4} → {5}" -f $r.'操作ID', $r.'時間', $r.'執行者', $t, $r.'原位置', $r.'新位置'
}

# ---------- 選出要復原的 ----------
$sel = @()
if ($OpId) {
  foreach ($id in $OpId) {
    $r = $rows | Where-Object { $_.'操作ID' -eq $id } | Select-Object -First 1
    if (-not $r) { Write-Host "找不到操作ID $id" -ForegroundColor Red; continue }
    if ($undone.ContainsKey($id)) { Write-Host "$id 已經復原過（復原操作 $($undone[$id])），略過" -ForegroundColor Yellow; continue }
    if (-not $r.'復原資訊') { Write-Host "$id 沒有復原資訊，無法自動復原：$($r.'說明')" -ForegroundColor Yellow; continue }
    $sel += $r
  }
}
elseif ($Last -gt 0 -or $Since) {
  $pool = $undoable
  if ($Actor) { $pool = @($pool | Where-Object { $_.'執行者' -eq $Actor }) }
  if ($Since) { $s = [datetime]$Since; $pool = @($pool | Where-Object { [datetime]$_.'時間' -ge $s }) }
  if ($Last -gt 0) { $pool = @($pool | Select-Object -Last $Last) }
  $sel = $pool
}
else { $List = $true }

if ($List) {
  $show = $undoable; if ($Actor) { $show = @($show | Where-Object { $_.'執行者' -eq $Actor }) }
  Write-Host ("可復原的操作（共 {0} 筆，顯示最近 {1} 筆）：" -f $show.Count, [Math]::Min($Count, $show.Count))
  $show | Select-Object -Last $Count | ForEach-Object { Write-Host ('  ' + (Show-Row $_)) }
  Write-Host "`n用 -OpId <操作ID> 預覽，加 -Apply 才會真的復原。"
  return
}
if (-not $sel) { Write-Host '沒有要復原的操作。'; return }

# 從最新的往回復原
$sel = @($sel | Sort-Object { [datetime]$_.'時間' }, '操作ID' -Descending)
Write-Host ($(if ($Apply) { "開始復原 {0} 筆：" } else { "預覽（沒有加 -Apply，不會改動）— 將復原 {0} 筆：" }) -f $sel.Count)
$sel | ForEach-Object { Write-Host ('  ' + (Show-Row $_)) }
if (-not $Apply) { return }

$ns = (New-Object -ComObject Outlook.Application).GetNamespace('MAPI')
$ok = 0; $fail = 0; $rulesObj = $null
foreach ($r in $sel) {
  try {
    $u = $r.'復原資訊' | ConvertFrom-Json
    if ($u.type -eq 'ruleEnabled') {
      # Outlook 規則的啟用／停用：把規則改回原本的狀態
      if (-not $rulesObj) { $rulesObj = $ns.DefaultStore.GetRules() }
      $rule = $null; foreach ($x in $rulesObj) { if ($x.Name -eq $u.name) { $rule = $x; break } }
      if (-not $rule) { throw "找不到 Outlook 規則「$($u.name)」（可能已被刪除或改名）" }
      $rule.Enabled = [bool]$u.enabled
      $rulesObj.Save($false)
      $state = $(if ($u.enabled) { '啟用' } else { '停用' })
      $newId = & $OpLog -Actor $By -Category 'Outlook規則' -Action '復原' -Target $u.name -Note "規則改回「$state」" -UndoOf $r.'操作ID'
      Write-Host ("  ✔ {0} 已復原：規則「{1}」改回{2}（復原操作 {3}）" -f $r.'操作ID', $u.name, $state, $newId) -ForegroundColor Green
      $ok++; continue
    }
    if ($u.type -eq 'categoryDelete') {
      # Outlook 類別被刪除：用原本的名稱、顏色、快速鍵加回類別清單
      $exists = $false; foreach ($c in $ns.Categories) { if ($c.Name -eq $u.name) { $exists = $true; break } }
      if ($exists) { throw "類別「$($u.name)」已經存在，不需要復原" }
      [void]$ns.Categories.Add([string]$u.name, [int]$u.color, [int]$u.shortcutKey)
      $newId = & $OpLog -Actor $By -Category 'Outlook類別' -Action '復原' -Target $u.name -Note "類別加回（顏色代碼 $($u.color)）" -UndoOf $r.'操作ID'
      Write-Host ("  ✔ {0} 已復原：類別「{1}」加回（復原操作 {2}）" -f $r.'操作ID', $u.name, $newId) -ForegroundColor Green
      $ok++; continue
    }
    if ($u.type -eq 'readState') {
      # 已讀／未讀狀態：改回原本的狀態（unread=true 表示原本是未讀）
      $item = $null
      try { $item = $ns.GetItemFromID($u.entryId, $u.storeId) } catch { throw '找不到這封信（可能已被刪除、清除，或之後又被移動過）' }
      $item.UnRead = [bool]$u.unread; $item.Save()
      $state = $(if ($u.unread) { '未讀' } else { '已讀' })
      $newId = & $OpLog -Actor $By -Category '郵件' -Action '復原' -Target $r.'對象' -From $item.Parent.FolderPath -To $item.Parent.FolderPath -Note "改回「$state」" -UndoOf $r.'操作ID'
      Write-Host ("  ✔ {0} 已復原：改回{1}（復原操作 {2}）" -f $r.'操作ID', $state, $newId) -ForegroundColor Green
      $ok++; continue
    }
    if ($u.type -eq 'itemCreate') {
      # 新增的項目（例如行事曆約會）：刪除它（Outlook 會移到「刪除的郵件」）
      $item = $null
      try { $item = $ns.GetItemFromID($u.entryId, $u.storeId) } catch { throw '找不到這個項目（可能已被刪除）' }
      $from = $item.Parent.FolderPath
      $item.Delete()
      $newId = & $OpLog -Actor $By -Category $r.'類別' -Action '復原' -Target $r.'對象' -From $from -To '刪除的郵件' -Note '刪除當初新增的項目' -UndoOf $r.'操作ID'
      Write-Host ("  ✔ {0} 已復原：刪除「{1}」（復原操作 {2}）" -f $r.'操作ID', $r.'對象', $newId) -ForegroundColor Green
      $ok++; continue
    }
    if ($u.type -ne 'move') { throw "不支援的復原類型：$($u.type)" }
    $item = $null
    try { $item = $ns.GetItemFromID($u.entryId, $u.storeId) } catch { throw '找不到這封信（可能已被刪除、清除，或之後又被移動過）' }
    $orig = $ns.GetFolderFromID($u.origFolderId, $u.origStoreId)
    $from = $item.Parent.FolderPath
    $note = '搬回原位置'
    if ($u.removeCategory) {
      $cats = @(([string]$item.Categories) -split '\s*,\s*' | Where-Object { $_ -and $_ -ne $u.removeCategory })
      $item.Categories = $cats -join ', '; $item.Save(); $note += "，移除類別「$($u.removeCategory)」"
    }
    $back = $item.Move($orig)
    $newId = & $OpLog -Actor $By -Category '郵件' -Action '復原' -Target $r.'對象' -From $from -To $orig.FolderPath -Note $note -UndoOf $r.'操作ID'
    Write-Host ("  ✔ {0} 已復原 → {1}（復原操作 {2}）" -f $r.'操作ID', $orig.FolderPath, $newId) -ForegroundColor Green
    $ok++
  }
  catch { Write-Host ("  ✘ {0} 復原失敗：{1}" -f $r.'操作ID', $_.Exception.Message) -ForegroundColor Red; $fail++ }
}
Write-Host ("完成：成功 {0} 筆，失敗 {1} 筆。" -f $ok, $fail)
