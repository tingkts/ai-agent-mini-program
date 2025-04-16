<#
  控制「Outlook 郵件分類」排程
    雙擊 Control-MailClassify.cmd 會出現選單；也可以直接帶參數：
    .\Control-MailClassify.ps1 -Action Start    開始（啟用每 5 分鐘檢查）
    .\Control-MailClassify.ps1 -Action Stop     停止（停用排程，並中止正在跑的那一次）
    .\Control-MailClassify.ps1 -Action Status   查看狀態
    .\Control-MailClassify.ps1 -Action RunNow   立刻執行一次檢查
  停止只是「停用」，設定與紀錄都保留，隨時可以再開始。
#>
param([ValidateSet('Start', 'Stop', 'Status', 'RunNow', '')][string]$Action = '')

$TaskName = 'Outlook 郵件分類'
$Here     = Split-Path -Parent $MyInvocation.MyCommand.Path
$RunLog   = Join-Path $Here 'run.log'

function Get-Task { Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue }

function Write-Ctl([string]$msg) {
  Add-Content -Path $RunLog -Value ("{0}  [控制] {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $msg) -Encoding UTF8
}

function Show-Status {
  $t = Get-Task
  if (-not $t) { Write-Host "找不到排程工作「$TaskName」。" -ForegroundColor Red; return }
  $i = Get-ScheduledTaskInfo -TaskName $TaskName
  $stateText = switch ($t.State) { 'Ready' { '執行中（已啟用，每 5 分鐘檢查）' } 'Running' { '執行中（正在檢查）' } 'Disabled' { '已停止（停用）' } default { [string]$t.State } }
  $color = if ($t.State -eq 'Disabled') { 'Yellow' } else { 'Green' }
  Write-Host ''
  Write-Host "排程狀態：$stateText" -ForegroundColor $color
  Write-Host ("上次執行：{0}（結果 {1}）" -f $i.LastRunTime, $(if ($i.LastTaskResult -eq 0) { '成功' } else { $i.LastTaskResult }))
  if ($t.State -ne 'Disabled') { Write-Host ("下次執行：{0}" -f $i.NextRunTime) }
  Write-Host ("Outlook：{0}" -f $(if (Get-Process OUTLOOK -ErrorAction SilentlyContinue) { '開著' } else { '沒開（沒開時會自動跳過檢查）' }))
  $cfg = Get-Content (Join-Path $Here 'rules.json') -Raw -Encoding UTF8 | ConvertFrom-Json
  Write-Host ("模式：{0}" -f $(if ($cfg.Mode -eq 'Live') { "正式（依 rules.json 搬信，可用 ..\Undo-MailOp.ps1 復原）" } else { '試跑（只寫分類紀錄，不搬信）' }))
  if (Test-Path $RunLog) { Write-Host "`n最近紀錄："; Get-Content $RunLog -Encoding UTF8 -Tail 5 | ForEach-Object { Write-Host "  $_" } }
  Write-Host ''
}

function Start-Check {
  $t = Get-Task; if (-not $t) { Write-Host "找不到排程工作「$TaskName」。" -ForegroundColor Red; return }
  Enable-ScheduledTask -TaskName $TaskName | Out-Null
  Write-Ctl '開始（啟用排程）'
  Write-Host '已開始：每 5 分鐘分類一次。' -ForegroundColor Green
}

function Stop-Check {
  $t = Get-Task; if (-not $t) { Write-Host "找不到排程工作「$TaskName」。" -ForegroundColor Red; return }
  if ($t.State -eq 'Running') { Stop-ScheduledTask -TaskName $TaskName }
  Disable-ScheduledTask -TaskName $TaskName | Out-Null
  Write-Ctl '停止（停用排程）'
  Write-Host '已停止：不會再自動分類（設定與紀錄都保留，隨時可再開始）。' -ForegroundColor Yellow
}

function Invoke-Now {
  $t = Get-Task; if (-not $t) { Write-Host "找不到排程工作「$TaskName」。" -ForegroundColor Red; return }
  if ($t.State -eq 'Disabled') { Write-Host '排程目前是停止狀態，請先選「開始」。' -ForegroundColor Yellow; return }
  Start-ScheduledTask -TaskName $TaskName
  Write-Host '已觸發，檢查中…'
  $n = 0; do { Start-Sleep -Seconds 1; $n++ } while ((Get-Task).State -eq 'Running' -and $n -lt 120)
  Write-Ctl '手動立即執行一次'
  Write-Host '檢查完成。' -ForegroundColor Green
  Show-Status
}

switch ($Action) {
  'Start'  { Start-Check; Show-Status }
  'Stop'   { Stop-Check;  Show-Status }
  'Status' { Show-Status }
  'RunNow' { Invoke-Now }
  default {
    while ($true) {
      Show-Status
      Write-Host '1. 開始    2. 停止    3. 立刻分類一次    4. 重新整理狀態    0. 離開'
      $c = Read-Host '請選擇'
      switch ($c) {
        '1' { Start-Check } '2' { Stop-Check } '3' { Invoke-Now } '4' { } '0' { return }
        default { Write-Host '請輸入 0–4' -ForegroundColor Red }
      }
    }
  }
}
