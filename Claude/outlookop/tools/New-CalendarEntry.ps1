<#
  在 Outlook 預設行事曆新增「整天」約會（只存在自己的行事曆，不寄邀請給任何人）。
  每個約會寫一筆操作紀錄（類別「行事曆」、動作「新增」），復原資訊 {"type":"itemCreate",...}，
  可用 Undo-MailOp.ps1 -OpId <操作ID> -Apply 刪除。同一天已有同主旨的約會就略過。
  -SkipHoliday：略過公司休假日（週六日＋ tools\holidays.json 的國定假日／調休，來源為 MSI 年度行事曆 PDF）；
                日期所在年份不在 holidays.json 時直接停止，要先把那年的行事曆加進去。

  用法：
    pwsh -File tools\New-CalendarEntry.ps1 -Subject 'March 休假' -From 2026-12-24 -To 2026-12-29 -SkipHoliday -Body '…' [-Busy Free] [-Preview]
  -Busy：Free（預設，別人的行程不佔自己的時間）/ Tentative / Busy / OutOfOffice
  -Preview：只列出會建立哪些日期，不建立
  -CompanyHolidays -Year 2026,2027：把 holidays.json 的公司休假日（Holidays＋WeekendNamed）建成整天約會，
                主旨「公司休假：<名稱>」，每天一筆（此時不需要 -Subject／-From）。
#>
param(
  [string]$Subject,
  [datetime]$From,
  [switch]$CompanyHolidays,
  [string[]]$Year,
  [datetime]$To,
  [switch]$SkipWeekend,
  [switch]$SkipHoliday,
  [string]$Body = '',
  [ValidateSet('Free', 'Tentative', 'Busy', 'OutOfOffice')][string]$Busy = 'Free',
  [switch]$Preview,
  [ValidateSet('Claude', '使用者')][string]$Actor = 'Claude'
)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
if (-not (Get-Process OUTLOOK -ErrorAction SilentlyContinue)) { Write-Host 'Outlook 沒有開，不做。'; return }
$OpLog = Join-Path (Split-Path -Parent $PSScriptRoot) 'Write-OpLog.ps1'
if (-not $CompanyHolidays -and -not $To) { $To = $From }
$busyCode = @{ Free = 0; Tentative = 1; Busy = 2; OutOfOffice = 3 }[$Busy]

$hol = $null
if ($SkipHoliday) {
  $SkipWeekend = $true
  $hol = Get-Content (Join-Path $PSScriptRoot 'holidays.json') -Raw -Encoding UTF8 | ConvertFrom-Json
  for ($y = $From.Year; $y -le $To.Year; $y++) { if ($hol.Years -notcontains $y) { throw "tools\holidays.json 沒有 $y 年的公司行事曆，請先加入" } }
}
$subj = @{}
if ($CompanyHolidays) {
  if (-not $Year) { throw '-CompanyHolidays 要搭配 -Year' }
  $Year = @($Year -split '[,\s]+' | Where-Object { $_ } | ForEach-Object { [int]$_ })  # pwsh -File 傳進來的 2026,2027 是一個字串
  $hj = Get-Content (Join-Path $PSScriptRoot 'holidays.json') -Raw -Encoding UTF8 | ConvertFrom-Json
  foreach ($y in $Year) { if ($hj.Years -notcontains $y) { throw "tools\holidays.json 沒有 $y 年的公司行事曆，請先加入" } }
  $days = @()
  foreach ($src in @($hj.Holidays, $hj.WeekendNamed)) {
    foreach ($p in $src.PSObject.Properties) {
      $d = [datetime]::ParseExact($p.Name, 'yyyy-MM-dd', $null)
      if ($Year -contains $d.Year) { $days += $d; $subj[$p.Name] = "公司休假：$($p.Value)" }
    }
  }
  $days = @($days | Sort-Object)
  $SkipHoliday = $false; $SkipWeekend = $false
  if (-not $Body) { $Body = '來源：MSI 年度行事曆 PDF（tools\holidays.json）。' }
}
elseif (-not $Subject -or -not $From) { throw '要給 -Subject 和 -From（或用 -CompanyHolidays -Year）' }
if (-not $CompanyHolidays) {
$days = @(); for ($d = $From.Date; $d -le $To.Date; $d = $d.AddDays(1)) {
  $key = $d.ToString('yyyy-MM-dd')
  $isWorkday = $hol -and $hol.Workdays.PSObject.Properties.Name -contains $key
  if ($SkipWeekend -and -not $isWorkday -and ($d.DayOfWeek -eq 'Saturday' -or $d.DayOfWeek -eq 'Sunday')) { Write-Host ("略過週末 {0} ({1})" -f $key, $d.DayOfWeek); continue }
  if ($hol -and $hol.Holidays.PSObject.Properties.Name -contains $key) { Write-Host ("略過假日 {0} ({1})｜{2}" -f $key, $d.DayOfWeek, $hol.Holidays.$key); continue }
  $days += $d
}
}
$ns = (New-Object -ComObject Outlook.Application).GetNamespace('MAPI')
$cal = $ns.GetDefaultFolder(9)
$ok = 0; $skip = 0
foreach ($d in $days) {
  $Subject = $(if ($subj.Count) { $subj[$d.ToString('yyyy-MM-dd')] } else { $Subject })
  $f = "[Start] >= '{0}' AND [Start] < '{1}'" -f $d.ToString('yyyy/MM/dd HH:mm'), $d.AddDays(1).ToString('yyyy/MM/dd HH:mm')
  $dup = @($cal.Items.Restrict($f) | Where-Object { $_.Subject -eq $Subject })
  if ($dup) { Write-Host ("已存在，略過 {0:yyyy-MM-dd}｜{1}" -f $d, $Subject); $skip++; continue }
  if ($Preview) { Write-Host ("將建立 {0:yyyy-MM-dd} ({1})｜{2}" -f $d, $d.DayOfWeek, $Subject); continue }
  $a = $cal.Items.Add(1)
  $a.Subject = $Subject; $a.AllDayEvent = $true; $a.Start = $d; $a.End = $d.AddDays(1)
  $a.BusyStatus = $busyCode; $a.ReminderSet = $false; $a.Body = $Body
  $a.Save()
  $undo = @{ type = 'itemCreate'; entryId = $a.EntryID; storeId = $cal.StoreID } | ConvertTo-Json -Compress
  $id = & $OpLog -Actor $Actor -Category '行事曆' -Action '新增' -Target ("{0}（{1:yyyy-MM-dd} 整天）" -f $Subject, $d) -To $cal.FolderPath -Note "整天約會、顯示為 $Busy、無提醒、不寄邀請" -UndoInfo $undo
  Write-Host ("✔ {0}｜{1:yyyy-MM-dd} ({2})｜{3}" -f $id, $d, $d.DayOfWeek, $Subject); $ok++
}
Write-Host ("完成：新增 {0} 筆，已存在略過 {1} 筆" -f $ok, $skip)
