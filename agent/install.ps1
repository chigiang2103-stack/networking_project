<#
.SYNOPSIS
  Cài OGK Agent (phần mềm đồng hành cùng con) lên máy Windows của trẻ.
.EXAMPLE
  .\install.ps1 -ServerUrl https://ogk.lab -CaFile .\ca.pem -Spki <hex> -EnrollCode ABCD-1234
.NOTES
  Chạy trong PowerShell "Run as administrator". Mọi bước đều in ra màn hình; không có gì bị ẩn.
#>
param(
    [Parameter(Mandatory = $true)][string]$ServerUrl,
    [Parameter(Mandatory = $true)][string]$CaFile,
    [Parameter(Mandatory = $true)][string]$Spki,
    [string]$EnrollCode
)
$ErrorActionPreference = 'Stop'

$Svc        = 'OGKAgent'
$InstallDir = Join-Path $env:ProgramFiles 'OGK\agent'
$AssetsDir  = Join-Path $InstallDir 'data'
$DataDir    = Join-Path $env:ProgramData 'OGK'
$SourceDir  = $PSScriptRoot
$RepoData   = Join-Path (Split-Path $SourceDir -Parent) 'data'
$CodeItems  = 'ogk_core', 'ogk_win', 'service', 'tray', 'requirements.txt', 'requirements-core.txt',
              'uninstall.ps1', 'README.md', 'config.example.json'

function Step([int]$n, [string]$text) { Write-Host ''; Write-Host "[$n/6] $text" -ForegroundColor Cyan }
function Info([string]$text) { Write-Host "      $text" }
function Fail([string]$text) { Write-Host ''; Write-Host "LỖI: $text" -ForegroundColor Red; exit 1 }
function Check([string]$what) { if ($LASTEXITCODE -ne 0) { Fail "$what (mã lỗi $LASTEXITCODE)" } }

function Find-Python {
    # Trả về đường dẫn python.exe >= 3.11, hoặc $null.
    $probe = 'import sys; print(sys.executable); print(int(sys.version_info >= (3, 11)))'
    foreach ($try in @({ & py -3 -c $probe }, { & python -c $probe })) {
        try { $out = & $try 2>$null } catch { continue }
        if ($LASTEXITCODE -eq 0 -and $out.Count -ge 2 -and $out[1] -eq '1') { return $out[0] }
    }
    return $null
}

# ---------------------------------------------------------------- 1
Step 1 'Kiểm tra quyền quản trị và Python'
$me = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
if (-not $me.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Fail "Cần quyền quản trị. Hãy mở PowerShell bằng 'Run as administrator' rồi chạy lại."
}
$PyExe = Find-Python
if (-not $PyExe) { Fail 'Chưa có Python 3.11 trở lên. Cài từ python.org, chọn "Install for all users".' }
if ($PyExe -like "$env:SystemDrive\Users\*") {
    # Tài khoản của trẻ (Standard User) không đọc được Python cài trong hồ sơ người khác → tray không chạy.
    Fail "Python đang cài riêng cho một người dùng ($PyExe). Hãy cài lại Python với tùy chọn 'Install for all users'."
}
$Spki = ($Spki -replace '[:\s]', '').ToLower()
if ($Spki -notmatch '^[0-9a-f]{64}$') { Fail '-Spki phải là SHA-256 dạng hex (64 ký tự), lấy từ scripts\make_ca.py.' }
if (-not (Test-Path $CaFile)) { Fail "Không thấy file CA: $CaFile" }
Info "Python: $PyExe"

# ---------------------------------------------------------------- 2
Step 2 "Sao chép agent vào $InstallDir và cài thư viện vào Python chung"
if (Get-Service -Name $Svc -ErrorAction SilentlyContinue) {
    Info 'Đã có bản cài trước: dừng service để cập nhật.'
    Stop-Service -Name $Svc -Force -ErrorAction SilentlyContinue
}
New-Item -ItemType Directory -Force -Path $InstallDir, $AssetsDir | Out-Null
foreach ($item in $CodeItems) {
    $src = Join-Path $SourceDir $item
    if (-not (Test-Path $src)) { Fail "Thiếu $src trong bộ cài." }
    Remove-Item -Path (Join-Path $InstallDir $item) -Recurse -Force -ErrorAction SilentlyContinue
    Copy-Item -Path $src -Destination $InstallDir -Recurse -Force
}
Get-ChildItem -Path $InstallDir -Recurse -Directory -Filter '__pycache__' | Remove-Item -Recurse -Force
foreach ($f in 'categories.csv', 'default_policy.json') {
    $src = Join-Path $RepoData $f
    if (-not (Test-Path $src)) { Fail "Thiếu $src (thư mục data của repo)." }
    Copy-Item -Path $src -Destination $AssetsDir -Force
}
# Không dùng venv: service pywin32 chạy trong pythonservice.exe, cách chắc chắn nhất là cài thẳng
# vào Python "for all users" rồi chạy pywin32_postinstall (chép pywintypes/pythoncom vào System32).
Info 'Cài thư viện (pip)...'
& $PyExe -m pip install --disable-pip-version-check -q -r (Join-Path $InstallDir 'requirements.txt'); Check 'pip install thất bại'
$PyHome = Split-Path $PyExe -Parent
$PostInstall = Join-Path $PyHome 'Scripts\pywin32_postinstall.py'
Info 'Chạy pywin32_postinstall -install...'
if (Test-Path $PostInstall) { & $PyExe $PostInstall -install -silent | Out-Null } else { & $PyExe -m pywin32_postinstall -install -silent | Out-Null }
Check 'pywin32_postinstall thất bại'
# Tài khoản trẻ không ghi được vào Program Files, nên biên dịch sẵn .pyc cho tray chạy nhanh.
& $PyExe -m compileall -q (Join-Path $InstallDir 'ogk_core') (Join-Path $InstallDir 'ogk_win') `
    (Join-Path $InstallDir 'service') (Join-Path $InstallDir 'tray') | Out-Null

# ---------------------------------------------------------------- 3
Step 3 'Ghi config.json và tin cậy CA của phòng lab'
$CaDest = Join-Path $InstallDir 'ca.pem'
Copy-Item -Path $CaFile -Destination $CaDest -Force
$config = [ordered]@{
    server_url  = $ServerUrl.TrimEnd('/')
    spki_sha256 = $Spki
    ca_file     = $CaDest
    data_dir    = $DataDir
    assets_dir  = $AssetsDir
}
# UTF-8 KHÔNG BOM: Set-Content -Encoding UTF8 của PowerShell 5.1 thêm BOM làm json.load lỗi.
[System.IO.File]::WriteAllText((Join-Path $InstallDir 'config.json'), ($config | ConvertTo-Json),
    (New-Object System.Text.UTF8Encoding $false))
Info "Đã ghi $(Join-Path $InstallDir 'config.json')"
# Cửa sổ "Hôm nay em đã dùng gì" (WebView2) dùng kho chứng chỉ của Windows.
certutil.exe -f -addstore Root $CaDest | Out-Null; Check 'Không thêm được CA vào LocalMachine\Root'
Info 'Đã thêm CA lab vào Cert:\LocalMachine\Root'

# ---------------------------------------------------------------- 4
Step 4 'Cài Windows Service "OGKAgent" (tự khởi động, tự phục hồi)'
Push-Location $InstallDir
try {
    $verb = if (Get-Service -Name $Svc -ErrorAction SilentlyContinue) { 'update' } else { 'install' }
    & $PyExe -m service.win_service --startup auto $verb; Check "Cài service ($verb) thất bại"
} finally { Pop-Location }
sc.exe failure $Svc reset= 86400 actions= restart/5000/restart/5000/restart/5000 | Out-Null
Check 'Đặt Service Recovery thất bại'
sc.exe failureflag $Svc 1 | Out-Null
New-Item -Path "HKLM:\SYSTEM\CurrentControlSet\Control\SafeBoot\Network\$Svc" -Value 'Service' -Force | Out-Null
Info 'Service khởi động lại sau 5 giây nếu bị dừng bất thường; chạy cả trong Safe Mode có mạng.'

# ---------------------------------------------------------------- 5
Step 5 'Ghép đôi máy này với tài khoản phụ huynh'
Write-Host ''
Write-Host '  MINH BẠCH VỚI CON:' -ForegroundColor Yellow
Write-Host '  - Máy này sẽ luôn có biểu tượng OGK ở khay hệ thống (góc phải thanh tác vụ).'
Write-Host '  - Khi OGK khởi động, con được thông báo; con bấm vào biểu tượng để xem OGK ghi nhận gì.'
Write-Host '  - Con xem được dữ liệu của mình ("Hôm nay em đã dùng gì"). Dữ liệu tự xóa sau 90 ngày.'
Write-Host '  - Hãy nói chuyện với con trước khi bật OGK.'
Write-Host ''
if (-not $EnrollCode) { $EnrollCode = (Read-Host 'Nhập mã ghép đôi lấy từ trang phụ huynh (ví dụ ABCD-1234)').Trim() }
$Enrolled = $false
Push-Location $InstallDir
try {
    & $PyExe -m service.win_service enroll --code $EnrollCode
    $Enrolled = ($LASTEXITCODE -eq 0)
    if (-not $Enrolled) {
        Write-Host '  Chưa ghép đôi được (mã sai/hết hạn hoặc chưa tới được máy chủ).' -ForegroundColor Yellow
        Write-Host "  Làm lại sau: cd '$InstallDir'; & '$PyExe' -m service.win_service enroll --code <MÃ>"
        Write-Host '  rồi chạy: Restart-Service OGKAgent'
    } else { Info 'Đã ghép đôi.' }
} finally { Pop-Location }

# ---------------------------------------------------------------- 6
Step 6 'Khởi động OGK'
function Fail-Service([string]$why) {
    # Service có thể đã kịp chiếm DNS (127.0.0.1) rồi mới chết; khi đó không còn gì khôi phục DNS.
    # uninstall.ps1 -NetworkOnly: tắt service (Recovery không bật lại), chờ tiến trình thoát hẳn
    # (tối đa 30 giây), trả mạng về như cũ rồi KIỂM TRA LẠI; mã thoát 0 chỉ khi mọi thứ đã về như cũ.
    Write-Host ''
    Write-Host "LỖI: service OGKAgent $why." -ForegroundColor Red
    Write-Host '  Đang tắt service và trả mạng của máy về như trước khi cài...'
    $global:LASTEXITCODE = -1
    $left = @()
    try {
        $left = @(& (Join-Path $InstallDir 'uninstall.ps1') -NetworkOnly)
        $code = $global:LASTEXITCODE
    } catch {
        Write-Host "  $($_.Exception.Message)"
        $code = -1
    }
    Write-Host ''
    if ($code -eq 0 -and $left.Count -eq 0) {
        Write-Host '  - Service OGKAgent đã được TẮT (Disabled) và đã dừng.'
        Write-Host '  - Mạng đã trở lại như cũ: không còn card nào trỏ DNS vào 127.0.0.1, không còn luật tường lửa'
        Write-Host '    OGK-*, không còn policy DoH của OGK. Internet dùng bình thường.'
    } else {
        Write-Host '  CHƯA trả được mạng về như cũ hoàn toàn. Máy có thể chưa vào được Internet.' -ForegroundColor Yellow
        if ($code -eq 2 -and -not @($left | Where-Object { $_ -like 'service:*' }).Count) {
            Write-Host '  - Service OGKAgent đã được TẮT (Disabled) và đã dừng.'
        }
        $cards = @($left | Where-Object { $_ -like 'card:*' } | ForEach-Object { $_.Substring(5) })
        $rules = @($left | Where-Object { $_ -like 'rule:*' } | ForEach-Object { $_.Substring(5) })
        if ($code -ne 0 -and $code -ne 2) {
            Write-Host '  Không chạy được bước khôi phục; hãy làm cả hai việc dưới đây.'
        }
        if ($cards.Count) { Write-Host "  Card còn trỏ DNS vào 127.0.0.1: $($cards -join ', ')" }
        if ($rules.Count) { Write-Host "  Luật tường lửa còn lại: $($rules -join ', ')" }
        $pols = @($left | Where-Object { $_ -like 'policy:*' } | ForEach-Object { $_.Substring(7) })
        if ($pols.Count) { Write-Host "  Policy DoH của trình duyệt còn lại (xóa bằng regedit): $($pols -join ', ')" }
        if ($left -contains 'service:running') {
            Write-Host '  Tiến trình service vẫn chạy: khởi động lại máy, rồi làm các bước dưới đây.'
        }
        if ($left -contains 'service:enabled') {
            Write-Host "  Service chưa bị tắt: chạy  sc.exe config $Svc start= disabled"
        }
        Write-Host '  Sửa tay (quyền quản trị):'
        Write-Host '   1. Settings > Network & internet > (từng card ở trên, hoặc mọi card nếu không có tên) >'
        Write-Host '      DNS server assignment > Edit > chọn Automatic (DHCP). Card đang tắt thì bật lên trước.'
        Write-Host "   2. PowerShell 'Run as administrator':  Remove-NetFirewallRule -DisplayName 'OGK-*'"
        Write-Host "   (hoặc chạy cả bộ gỡ: & '$InstallDir\uninstall.ps1')"
    }
    Write-Host '  - Xem lý do service lỗi: Event Viewer > Windows Logs > Application, lọc nguồn "Python Service" và'
    Write-Host "    'OGKAgent'; hoặc chạy: cd '$InstallDir'; & '$PyExe' -m service.win_service debug"
    Write-Host "  - Sửa xong chạy lại install.ps1 (tự bật lại service), hoặc gỡ hẳn bằng '$InstallDir\uninstall.ps1'."
    exit 1
}
try { Start-Service -Name $Svc -ErrorAction Stop } catch { Fail-Service "không khởi động được ($($_.Exception.Message))" }
try { (Get-Service -Name $Svc).WaitForStatus('Running', [TimeSpan]::FromSeconds(30)) } catch { Fail-Service 'không vào trạng thái Running sau 30 giây' }
Start-Sleep -Seconds 5  # lỗi import/cấu hình thường làm service dừng ngay sau khi chạy
if ((Get-Service -Name $Svc).Status -ne 'Running') { Fail-Service 'dừng ngay sau khi khởi động' }
Info 'OGKAgent đang chạy.'
Write-Host ''
Write-Host 'KIỂM TRA NHANH:' -ForegroundColor Green
if ($Enrolled) {
    Write-Host '  1. nslookup example.com   -> dòng "Address:" của Server phải là 127.0.0.1 hoặc ::1 (đợi ~10 giây sau khi khởi động).'
} else {
    Write-Host '  1. Máy CHƯA ghép đôi nên OGK chưa lọc web, chưa đổi DNS. Ghép đôi (lệnh ở bước 5) rồi Restart-Service OGKAgent.' -ForegroundColor Yellow
}
Write-Host '  2. Đăng nhập tài khoản của con: thấy biểu tượng OGK (tròn xanh) và thông báo chào.'
Write-Host '     OGK tự đưa biểu tượng ra ngoài mũi tên ^ . Nếu vẫn bị giấu: Settings > Personalization > Taskbar >'
Write-Host '     Other system tray icons, bật OGK.'
if ($Enrolled) {
    Write-Host '  3. Windows Defender Firewall > Advanced settings > Outbound Rules: thấy các luật bắt đầu bằng OGK-.'
}
Write-Host "  Gỡ cài đặt: chạy '$InstallDir\uninstall.ps1' bằng quyền quản trị, hoặc từ biểu tượng OGK (cần mật khẩu phụ huynh)."
