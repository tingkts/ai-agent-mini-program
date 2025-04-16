<#
  讓收件匣裡主旨符合的信重新跑一次郵件分類（例如剛改完 rules.json）。
  做法：把這些信的 EntryID 從 mail-classifier\state.json 的 Seen 移除，再觸發排程「Outlook 郵件分類」。
  搬信、寫紀錄都由分類程式自己做（照常寫 log、可復原）。
  用法：pwsh -File tools\Invoke-Reclassify.ps1 -SubjectMatch '吉他社'      （-SubjectMatch 是正規表示式）
#>
param([Parameter(Mandatory)][string]$SubjectMatch)
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$Root = Split-Path -Parent $PSScriptRoot
$sp = Join-Path $Root 'mail-classifier\state.json'
$ns = (New-Object -ComObject Outlook.Application).GetNamespace('MAPI'); $inbox = $ns.GetDefaultFolder(6)
$ids = @(foreach ($m in $inbox.Items) { if ([string]$m.Subject -match $SubjectMatch) { $m.EntryID } })
"符合的信 {0} 封；收件匣 {1} 封" -f $ids.Count, $inbox.Items.Count
if (-not $ids.Count) { return }
$st = Get-Content $sp -Raw -Encoding UTF8 | ConvertFrom-Json
$st.Seen = @($st.Seen | Where-Object { $ids -notcontains $_ })
[IO.File]::WriteAllText($sp, ($st | ConvertTo-Json -Depth 3), [Text.UTF8Encoding]::new($true))
$month = Get-Date -Format yyyy-MM
$csv = Join-Path $Root "紀錄\$month\操作紀錄.csv"; $before = if (Test-Path $csv) { @(Import-Csv $csv -Encoding UTF8).Count } else { 0 }
$t = 'Outlook 郵件分類'; $prev = (Get-ScheduledTaskInfo $t).LastRunTime
Start-ScheduledTask $t
$i = 0; do { Start-Sleep 1; $i++; $info = Get-ScheduledTaskInfo $t } while (((Get-ScheduledTask $t).State -eq 'Running' -or $info.LastRunTime -eq $prev) -and $i -lt 180)
"▶ 郵件分類：{0:HH:mm:ss} 結果 {1}" -f $info.LastRunTime, $(if ($info.LastTaskResult -eq 0) { '成功' } else { $info.LastTaskResult })
"收件匣現在 {0} 封" -f $inbox.Items.Count
Get-Content (Join-Path $Root 'mail-classifier\run.log') -Encoding UTF8 -Tail 1
"--- 新增操作紀錄 ---"
if (Test-Path $csv) { Import-Csv $csv -Encoding UTF8 | Select-Object -Skip $before | ForEach-Object { "  {0}｜{1}｜{2} → {3}｜可復原 {4}" -f $_.'操作ID', $_.'對象', $_.'原位置', $_.'新位置', [bool]$_.'復原資訊' } }
"--- 最近分類紀錄 ---"
Import-Csv (Join-Path $Root "紀錄\$month\分類紀錄.csv") -Encoding UTF8 | Select-Object -Last $ids.Count | ForEach-Object { "  {0}｜{1}｜{2}｜{3}" -f $_.'主旨', $_.'規則', $_.'判斷依據', $_.'動作' }
