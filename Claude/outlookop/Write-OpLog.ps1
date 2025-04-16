<#
  寫一筆操作紀錄到 紀錄\<yyyy-MM>\操作紀錄.csv（本檔所在資料夾底下，逐月一個資料夾），並輸出這筆的「操作ID」。
  凡是對郵件／郵件資料夾／PST／Outlook 規則／行事曆的新增、刪除、修改、移動，
  以及 D:\msimail\ 底下的任何檔案操作，都要呼叫本工具記錄。

  -UndoInfo：讓 Undo-MailOp.ps1 能復原這筆操作的 JSON，例如搬信：
     {"type":"move","entryId":"<新位置的 EntryID>","storeId":"<新位置 StoreID>",
      "origFolderId":"<原資料夾 EntryID>","origStoreId":"<原資料夾 StoreID>","removeCategory":"可疑郵件"}
  -UndoOf：這筆是「復原」時，填被復原的操作ID。
  -Time 可指定（補記用），預設為現在。
  例：
    $id = .\Write-OpLog.ps1 -Actor Claude -Category 郵件 -Action 移動 -Target '主旨…' -From '收件匣' -To '\\2026\broadcast' -UndoInfo $json
#>
param(
  [Parameter(Mandatory)][ValidateSet('Claude', '背景程式', '使用者', '復原工具')][string]$Actor,
  [Parameter(Mandatory)][ValidateSet('郵件', '郵件資料夾', 'PST', 'Outlook規則', 'Outlook類別', '行事曆', '檔案')][string]$Category,
  [Parameter(Mandatory)][ValidateSet('新增', '刪除', '修改', '移動', '複製', '改名', '復原')][string]$Action,
  [Parameter(Mandatory)][string]$Target,
  [string]$From = '',
  [string]$To = '',
  [string]$Note = '',
  [string]$Time = '',
  [string]$UndoInfo = '',
  [string]$UndoOf = ''
)
$now = Get-Date
$monthDir = Join-Path (Join-Path (Split-Path -Parent $MyInvocation.MyCommand.Path) '紀錄') $now.ToString('yyyy-MM')
if (-not (Test-Path $monthDir)) { [void](New-Item -ItemType Directory -Path $monthDir -Force) }
$csv = Join-Path $monthDir '操作紀錄.csv'
if (-not $Time) { $Time = $now.ToString('yyyy-MM-dd HH:mm:ss') }
$opId = '{0}-{1}' -f $now.ToString('yyyyMMddHHmmss'), ([guid]::NewGuid().ToString('N').Substring(0, 4))
$row = [pscustomobject][ordered]@{
  '操作ID' = $opId; '時間' = $Time; '執行者' = $Actor; '類別' = $Category; '動作' = $Action
  '對象' = $Target; '原位置' = $From; '新位置' = $To; '說明' = $Note; '復原資訊' = $UndoInfo; '復原對象' = $UndoOf
}
for ($i = 0; $i -lt 10; $i++) {
  try {
    # 一律寫成含 BOM 的 UTF-8，Excel 開啟中文才不會亂碼（PowerShell 5.1 / 7 都一樣）
    if (-not (Test-Path $csv)) { [IO.File]::WriteAllText($csv, (($row | ConvertTo-Csv -NoTypeInformation -WarningAction SilentlyContinue)[0] + "`r`n"), [Text.UTF8Encoding]::new($true)) }
    [IO.File]::AppendAllText($csv, (($row | ConvertTo-Csv -NoTypeInformation -WarningAction SilentlyContinue)[1] + "`r`n"), [Text.UTF8Encoding]::new($false))
    break
  }
  catch { Start-Sleep -Milliseconds 300 }
}
$opId
