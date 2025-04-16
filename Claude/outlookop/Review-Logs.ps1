<#
  紀錄檢視與確認工具（雙擊 Review-Logs.cmd 開啟）
  - 選月份、選紀錄類型（操作紀錄／分類紀錄／可疑信件紀錄）
  - 單選、多選（Ctrl／Shift＋點選）、全選（Ctrl+A 或「全選」按鈕），標記為「已確認」
  - 已確認的列反灰顯示；未確認的列粗體顯示
  - 確認狀態存在同月份資料夾的 已確認.json，不會改動 CSV 本身
    （背景程式隨時在寫 CSV，分開存才不會互相覆蓋）
#>
param(
  [string]$LogRoot = '',   # 測試用：指定別的紀錄資料夾
  [switch]$SelfTest,       # 測試用：不顯示視窗，自動執行標記／取消並印出結果
  [string]$Snapshot = '',  # 測試用：自我測試時把畫面存成 PNG
  [switch]$ConfirmAll,     # 不開視窗，把所有月份、三種紀錄的未確認列全部標記為已確認
  [string]$SnapshotDir = ''  # 搭配 -ConfirmAll：把各畫面截圖存到這個資料夾，供檢查
)
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
[System.Windows.Forms.Application]::EnableVisualStyles()

$Here    = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not $LogRoot) { $LogRoot = Join-Path $Here '紀錄' }
$Types   = @('操作紀錄', '分類紀錄', '可疑信件紀錄')
$Hidden  = @('復原資訊')   # 太長、不適合閱讀的欄位，不顯示

# ---------- 資料 ----------
function Get-Months { @(Get-ChildItem $LogRoot -Directory -ErrorAction SilentlyContinue | Where-Object { $_.Name -match '^\d{4}-\d{2}$' } | Sort-Object Name -Descending | ForEach-Object Name) }
function Get-ConfPath($month) { Join-Path (Join-Path $LogRoot $month) '已確認.json' }
function Read-Conf($month) {
  $h = @{}; foreach ($t in $Types) { $h[$t] = @{} }
  $p = Get-ConfPath $month
  if (Test-Path $p) {
    $j = Get-Content $p -Raw -Encoding UTF8 | ConvertFrom-Json
    foreach ($t in $Types) { if ($j.$t) { foreach ($q in $j.$t.PSObject.Properties) { $h[$t][$q.Name] = [string]$q.Value } } }
  }
  return $h
}
function Save-Conf($month, $h) {
  $o = [ordered]@{}; foreach ($t in $Types) { $o[$t] = $h[$t] }
  $json = $o | ConvertTo-Json -Depth 4
  [IO.File]::WriteAllText((Get-ConfPath $month), $json, [Text.UTF8Encoding]::new($true))
}
$sha = [Security.Cryptography.SHA1]::Create()
function Get-RowKey($row, $cols) {
  # 列的識別碼＝整列內容的雜湊（CSV 只新增不修改，所以穩定）
  $s = ($cols | ForEach-Object { [string]$row.$_ }) -join [char]31
  ([BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($s)))).Replace('-', '').Substring(0, 16)
}
function Read-Rows($month, $type) {
  $p = Join-Path (Join-Path $LogRoot $month) "$type.csv"
  if (-not (Test-Path $p)) { return @() }
  @(Import-Csv $p -Encoding UTF8)
}
function Get-UnconfirmedCount($month, $type, $conf) {
  $rows = Read-Rows $month $type; if (-not $rows.Count) { return 0 }
  $cols = @($rows[0].PSObject.Properties.Name); $n = 0
  foreach ($r in $rows) { if (-not $conf[$type].ContainsKey((Get-RowKey $r $cols))) { $n++ } }
  $n
}

# ---------- 視窗 ----------
$form = New-Object System.Windows.Forms.Form
$form.Text = '郵件紀錄檢視與確認'
$form.Size = New-Object System.Drawing.Size(1400, 800)
$form.StartPosition = 'CenterScreen'
$form.Font = New-Object System.Drawing.Font('Microsoft JhengHei UI', 9.5)

$top = New-Object System.Windows.Forms.FlowLayoutPanel
$top.Dock = 'Top'; $top.Height = 44; $top.Padding = '8,8,8,0'; $top.WrapContents = $false
function New-Label($t) { $l = New-Object System.Windows.Forms.Label; $l.Text = $t; $l.AutoSize = $true; $l.Margin = '6,6,2,0'; $l }
$cbMonth = New-Object System.Windows.Forms.ComboBox; $cbMonth.DropDownStyle = 'DropDownList'; $cbMonth.Width = 110
$cbType  = New-Object System.Windows.Forms.ComboBox; $cbType.DropDownStyle = 'DropDownList'; $cbType.Width = 220
$chkOnly = New-Object System.Windows.Forms.CheckBox; $chkOnly.Text = '只顯示未確認'; $chkOnly.Checked = $true; $chkOnly.AutoSize = $true; $chkOnly.Margin = '16,5,0,0'
$lblCount = New-Label ''; $lblCount.Margin = '16,6,0,0'
$top.Controls.AddRange(@((New-Label '月份'), $cbMonth, (New-Label '紀錄'), $cbType, $chkOnly, $lblCount))

$bottom = New-Object System.Windows.Forms.FlowLayoutPanel
$bottom.Dock = 'Bottom'; $bottom.Height = 48; $bottom.Padding = '8,8,8,0'
function New-Btn($t, $w = 150) { $b = New-Object System.Windows.Forms.Button; $b.Text = $t; $b.Width = $w; $b.Height = 30; $b }
$btnMark    = New-Btn '✔ 標記已確認（選取的）' 190
$btnMarkAll = New-Btn '✔ 全部標記已確認' 160
$btnUnmark  = New-Btn '↺ 取消確認（選取的）' 170
$btnSelAll  = New-Btn '全選' 80
$btnReload  = New-Btn '重新整理' 100
$btnFolder  = New-Btn '開啟資料夾' 110
$lblHint = New-Label '　Ctrl／Shift＋點選可多選，Ctrl+A 全選　｜　反灰＝已確認，粗體＝未確認'
$lblHint.ForeColor = [System.Drawing.Color]::DimGray
$bottom.Controls.AddRange(@($btnMark, $btnMarkAll, $btnUnmark, $btnSelAll, $btnReload, $btnFolder, $lblHint))

$grid = New-Object System.Windows.Forms.DataGridView
$grid.Dock = 'Fill'; $grid.ReadOnly = $true; $grid.AllowUserToAddRows = $false; $grid.AllowUserToDeleteRows = $false
$grid.SelectionMode = 'FullRowSelect'; $grid.MultiSelect = $true; $grid.RowHeadersVisible = $false
$grid.AutoSizeColumnsMode = 'DisplayedCells'; $grid.BackgroundColor = [System.Drawing.Color]::White
$grid.DefaultCellStyle.WrapMode = 'False'

$form.Controls.Add($grid); $form.Controls.Add($top); $form.Controls.Add($bottom)

$fontBold = New-Object System.Drawing.Font($form.Font, [System.Drawing.FontStyle]::Bold)
$fontNorm = $form.Font
$script:conf = $null; $script:month = $null; $script:type = $null

$grid.Add_CellFormatting({
  param($s, $e)
  if ($e.RowIndex -lt 0) { return }
  $k = [string]$s.Rows[$e.RowIndex].Cells['_key'].Value
  if ($script:conf[$script:type].ContainsKey($k)) {
    $e.CellStyle.BackColor = [System.Drawing.Color]::Gainsboro
    $e.CellStyle.ForeColor = [System.Drawing.Color]::Gray
    $e.CellStyle.SelectionBackColor = [System.Drawing.Color]::DarkGray
    $e.CellStyle.SelectionForeColor = [System.Drawing.Color]::White
    $e.CellStyle.Font = $fontNorm
  } else {
    $e.CellStyle.BackColor = [System.Drawing.Color]::White
    $e.CellStyle.ForeColor = [System.Drawing.Color]::Black
    $e.CellStyle.Font = $fontBold
  }
})

function Update-TypeList {
  # 紀錄類型清單顯示各自的未確認筆數
  $sel = $cbType.SelectedIndex; if ($sel -lt 0) { $sel = 0 }
  $script:suppress = $true
  $cbType.Items.Clear()
  foreach ($t in $Types) {
    $n = Get-UnconfirmedCount $script:month $t $script:conf
    [void]$cbType.Items.Add($(if ($n) { "$t（未確認 $n）" } else { "$t（全部已確認）" }))
  }
  $cbType.SelectedIndex = $sel; $script:suppress = $false
}

function Show-Data {
  $script:month = [string]$cbMonth.SelectedItem
  $script:type  = $Types[[Math]::Max(0, $cbType.SelectedIndex)]
  if (-not $script:month) { $grid.DataSource = $null; $lblCount.Text = '還沒有任何紀錄'; return }
  $script:conf = Read-Conf $script:month
  $rows = Read-Rows $script:month $script:type
  $dt = New-Object System.Data.DataTable
  [void]$dt.Columns.Add('狀態'); [void]$dt.Columns.Add('_key')
  $cols = @(); if ($rows.Count) { $cols = @($rows[0].PSObject.Properties.Name) }
  foreach ($c in $cols) { if ($Hidden -notcontains $c) { [void]$dt.Columns.Add($c) } }
  $total = 0; $un = 0
  for ($i = $rows.Count - 1; $i -ge 0; $i--) {   # 最新的在最上面
    $r = $rows[$i]; $k = Get-RowKey $r $cols; $total++
    $done = $script:conf[$script:type].ContainsKey($k); if (-not $done) { $un++ }
    if ($chkOnly.Checked -and $done) { continue }
    $dr = $dt.NewRow()
    $dr['狀態'] = $(if ($done) { '✔ 已確認 ' + $script:conf[$script:type][$k] } else { '● 未確認' })
    $dr['_key'] = $k
    foreach ($c in $cols) { if ($Hidden -notcontains $c) { $dr[$c] = [string]$r.$c } }
    $dt.Rows.Add($dr)
  }
  $grid.DataSource = $dt
  if ($grid.Columns['_key']) { $grid.Columns['_key'].Visible = $false }
  $grid.ClearSelection()
  $lblCount.Text = "$($script:month)／$($script:type)：共 $total 筆，未確認 $un 筆"
}

function Set-Confirm([bool]$on, $rowsToSet) {
  if (-not $script:month) { return }
  $stamp = (Get-Date).ToString('yyyy-MM-dd HH:mm')
  $script:conf = Read-Conf $script:month    # 先重讀，避免覆蓋別處的變更
  $n = 0
  foreach ($row in $rowsToSet) {
    $k = [string]$row.Cells['_key'].Value; if (-not $k) { continue }
    if ($on) { if (-not $script:conf[$script:type].ContainsKey($k)) { $script:conf[$script:type][$k] = $stamp; $n++ } }
    else { if ($script:conf[$script:type].ContainsKey($k)) { $script:conf[$script:type].Remove($k); $n++ } }
  }
  if ($n) { Save-Conf $script:month $script:conf }
  Show-Data; Update-TypeList
}

$btnMark.Add_Click({
  $sel = @($grid.SelectedRows)
  if (-not $sel.Count) { [void][System.Windows.Forms.MessageBox]::Show('請先選取要標記的列（可用 Ctrl／Shift 多選）。', '提示'); return }
  Set-Confirm $true $sel
})
$btnMarkAll.Add_Click({
  $all = @($grid.Rows)
  if (-not $all.Count) { return }
  $r = [System.Windows.Forms.MessageBox]::Show("把目前顯示的 $($all.Count) 筆全部標記為已確認？", '確認', 'YesNo', 'Question')
  if ($r -eq 'Yes') { Set-Confirm $true $all }
})
$btnUnmark.Add_Click({
  $sel = @($grid.SelectedRows)
  if (-not $sel.Count) { [void][System.Windows.Forms.MessageBox]::Show('請先選取要取消確認的列。', '提示'); return }
  Set-Confirm $false $sel
})
$btnSelAll.Add_Click({ $grid.SelectAll(); $grid.Focus() })
$btnReload.Add_Click({ $m = $cbMonth.SelectedItem; $cbMonth.Items.Clear(); foreach ($x in Get-Months) { [void]$cbMonth.Items.Add($x) }; if ($m -and $cbMonth.Items.Contains($m)) { $cbMonth.SelectedItem = $m } elseif ($cbMonth.Items.Count) { $cbMonth.SelectedIndex = 0 }; Show-Data; Update-TypeList })
$btnFolder.Add_Click({ $p = if ($script:month) { Join-Path $LogRoot $script:month } else { $LogRoot }; Start-Process explorer.exe $p })
$cbMonth.Add_SelectedIndexChanged({ if (-not $script:suppress) { Show-Data; Update-TypeList } })
$cbType.Add_SelectedIndexChanged({ if (-not $script:suppress) { Show-Data } })
$chkOnly.Add_CheckedChanged({ Show-Data })

# ---------- 啟動 ----------
$script:suppress = $true
foreach ($x in Get-Months) { [void]$cbMonth.Items.Add($x) }
foreach ($t in $Types) { [void]$cbType.Items.Add($t) }
if ($cbMonth.Items.Count) { $cbMonth.SelectedIndex = 0 }
$cbType.SelectedIndex = 0
$script:suppress = $false
Show-Data
if ($script:month) { Update-TypeList }

if ($SelfTest) {
  # 不讓使用者看到：透明、不進工作列
  $form.Opacity = 0; $form.ShowInTaskbar = $false; $form.Show(); [System.Windows.Forms.Application]::DoEvents()
  $chkOnly.Checked = $false   # 自我測試從全部列開始（正式開啟預設只顯示未確認）
  Show-Data
  "啟動：" + $lblCount.Text + "｜類型清單：" + (@($cbType.Items) -join '、')
  $grid.Rows[0].Selected = $true; $grid.Rows[1].Selected = $true
  Set-Confirm $true @($grid.SelectedRows)
  "標記最新 2 筆後：" + $lblCount.Text + "｜第 1 列狀態：" + $grid.Rows[0].Cells['狀態'].Value
  $chkOnly.Checked = $true; [System.Windows.Forms.Application]::DoEvents()
  if ($Snapshot) {
    $chkOnly.Checked = $false; [System.Windows.Forms.Application]::DoEvents()
    $bmp = New-Object System.Drawing.Bitmap($form.Width, $form.Height)
    $form.DrawToBitmap($bmp, (New-Object System.Drawing.Rectangle(0, 0, $form.Width, $form.Height)))
    $bmp.Save($Snapshot, [System.Drawing.Imaging.ImageFormat]::Png); $bmp.Dispose()
    $chkOnly.Checked = $true
  }
  "只顯示未確認：畫面 {0} 列" -f $grid.Rows.Count
  $chkOnly.Checked = $false
  $grid.ClearSelection(); $grid.Rows[0].Selected = $true
  Set-Confirm $false @($grid.SelectedRows)
  "取消第 1 列後：" + $lblCount.Text
  Set-Confirm $true @($grid.Rows)
  "全部標記後：" + $lblCount.Text + "｜類型清單：" + (@($cbType.Items) -join '、')
  $cbType.SelectedIndex = 1; [System.Windows.Forms.Application]::DoEvents()
  "切到分類紀錄：" + $lblCount.Text
  "已確認.json：" + (Get-ConfPath $script:month)
  $form.Close()
  return
}
if ($ConfirmAll) {
  # 不開視窗：每個月份、每種紀錄都做一次「全部標記已確認」（和按鈕走同一段 Set-Confirm）
  $form.Opacity = 0; $form.ShowInTaskbar = $false; $form.Show(); [System.Windows.Forms.Application]::DoEvents()
  function Save-Shot($name) {
    if (-not $SnapshotDir) { return }
    $bmp = New-Object System.Drawing.Bitmap($form.Width, $form.Height)
    $form.DrawToBitmap($bmp, (New-Object System.Drawing.Rectangle(0, 0, $form.Width, $form.Height)))
    $bmp.Save((Join-Path $SnapshotDir "$name.png"), [System.Drawing.Imaging.ImageFormat]::Png); $bmp.Dispose()
  }
  for ($mi = 0; $mi -lt $cbMonth.Items.Count; $mi++) {
    $cbMonth.SelectedIndex = $mi; [System.Windows.Forms.Application]::DoEvents()
    for ($ti = 0; $ti -lt $cbType.Items.Count; $ti++) {
      $cbType.SelectedIndex = $ti; $chkOnly.Checked = $false; [System.Windows.Forms.Application]::DoEvents()
      "標記前：" + $lblCount.Text
      Set-Confirm $true @($grid.Rows); [System.Windows.Forms.Application]::DoEvents()
      "標記後：" + $lblCount.Text
      Save-Shot ("{0}-{1}-全部" -f $script:month, $Types[$ti])
    }
  }
  # 回到一打開的預設畫面（最新月份、操作紀錄、只顯示未確認）再拍一張
  $cbMonth.SelectedIndex = 0; $cbType.SelectedIndex = 0; $chkOnly.Checked = $true; [System.Windows.Forms.Application]::DoEvents()
  Save-Shot '預設畫面'
  "預設畫面：" + $lblCount.Text + "｜類型清單：" + (@($cbType.Items) -join '、')
  $form.Close()
  return
}
[void]$form.ShowDialog()
