<#
  讓收件匣裡主旨符合、已經做過可疑檢查的信，重新跑一次可疑郵件檢查（例如剛改完判斷規則）。
  做法：
    1. 備份 suspicious-mail\state.json 到 封存\state-backup\
    2. 把這些信的 EntryID 從 Seen 移除，並把 LastCheck 調到最早那封收信時間的 1 分鐘前
       （排程只看 LastCheck−10 分鐘後收到的信；其他信都還在 Seen，不會重檢）
    3. 執行 tools\Invoke-RunNow.ps1（先可疑檢查、再郵件分類）。搬信、加類別、寫紀錄都由排程自己做（可復原）。
  用法：pwsh -File tools\Invoke-SuspiciousRecheck.ps1 -SubjectMatch 'Applying for|Service Technician' [-Preview]
        -SubjectMatch 是正規表示式；-Preview 只列出符合的信和它們目前的分數，不改任何東西。
#>
param([Parameter(Mandatory)][string]$SubjectMatch, [switch]$Preview)
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$sp = Join-Path $Root 'suspicious-mail\state.json'
$ns = (New-Object -ComObject Outlook.Application).GetNamespace('MAPI'); $inbox = $ns.GetDefaultFolder(6)
$hits = @(foreach ($m in $inbox.Items) { if ($m.Class -eq 43 -and [string]$m.Subject -match $SubjectMatch) { $m } })
"符合的信 {0} 封；收件匣 {1} 封" -f $hits.Count, $inbox.Items.Count
foreach ($m in $hits) { "  {0:MM-dd HH:mm} | {1} <{2}> | {3}" -f $m.ReceivedTime, $m.SenderName, $m.SenderEmailAddress, $m.Subject }
if (-not $hits.Count) { return }
if ($Preview) {
  "--- 目前分數（測試模式，唯讀）---"
  & (Join-Path $Root 'suspicious-mail\Check-SuspiciousMail.ps1') -TestDefaultFolder 6 -ShowAll *>&1 | ForEach-Object { [string]$_ } | Where-Object { $_ -match '^\[|^      |^==' }
  return
}
foreach ($t in 'Outlook 可疑郵件檢查', 'Outlook 郵件分類') { $i = 0; while ((Get-ScheduledTask $t).State -eq 'Running' -and $i -lt 90) { Start-Sleep 2; $i++ } }
$bk = Join-Path $Root '封存\state-backup'; New-Item -ItemType Directory -Force $bk | Out-Null
$bkFile = Join-Path $bk ("suspicious-state-{0}.json" -f (Get-Date -Format 'yyyyMMdd-HHmmss')); Copy-Item $sp $bkFile
"state 備份：$bkFile"
$ids = @($hits | ForEach-Object { $_.EntryID })
$oldest = ($hits | Measure-Object -Property ReceivedTime -Minimum).Minimum
$st = Get-Content $sp -Raw -Encoding UTF8 | ConvertFrom-Json
$n0 = @($st.Seen).Count
$st.Seen = @($st.Seen | Where-Object { $ids -notcontains $_ })
$st.LastCheck = ([datetime]$oldest).AddMinutes(-1).ToString('o')
[IO.File]::WriteAllText($sp, ($st | ConvertTo-Json -Depth 3), [Text.UTF8Encoding]::new($true))
"state：Seen {0} → {1}；LastCheck → {2}" -f $n0, @($st.Seen).Count, $st.LastCheck
& (Join-Path $PSScriptRoot 'Invoke-RunNow.ps1')
