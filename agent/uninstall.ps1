<#
.SYNOPSIS
  Gỡ OGK Agent và trả máy về như trước khi cài. Chạy lại nhiều lần không lỗi.
.PARAMETER KeepCa
  Giữ lại chứng chỉ CA của phòng lab trong Cert:\LocalMachine\Root.
.PARAMETER NetworkOnly
  Chỉ tắt + dừng service rồi trả phần mạng về như cũ (DNS, luật tường lửa OGK-*, policy DoH của
  trình duyệt); không gỡ service hay file. install.ps1 dùng khi service khởi động lỗi.
  Mã thoát 0 = mạng đã về như cũ; 2 = còn thứ chưa trả lại được (in ra stdout dạng "card:<tên>",
  "rule:<tên>", "policy:<khóa>", "service:running", "service:enabled" để install.ps1 báo lại).
.NOTES
  Cần quyền quản trị. Cũng được service tự chạy sau khi phụ huynh xác nhận gỡ bằng mật khẩu.
#>
param([switch]$KeepCa, [switch]$NetworkOnly)
$ErrorActionPreference = 'Continue'

$Svc         = 'OGKAgent'
$InstallRoot = Join-Path $env:ProgramFiles 'OGK'
$InstallDir  = Join-Path $InstallRoot 'agent'
$DataDir     = Join-Path $env:ProgramData 'OGK'
$NetClass    = 'HKLM:\SYSTEM\CurrentControlSet\Control\Network\{4D36E972-E325-11CE-BFC1-08002BE10318}'
$PolicyValues = @(
    @('HKLM:\SOFTWARE\Policies\Google\Chrome', 'DnsOverHttpsMode'),
    @('HKLM:\SOFTWARE\Policies\Microsoft\Edge', 'DnsOverHttpsMode'),
    @('HKLM:\SOFTWARE\Policies\Mozilla\Firefox\DNSOverHTTPS', 'Enabled'),
    @('HKLM:\SOFTWARE\Policies\Mozilla\Firefox\DNSOverHTTPS', 'Locked')
)

# Những gì CHƯA trả lại được; mỗi phần tử là "card:<tên>", "rule:<tên>", "policy:<khóa>",
# "service:running", "service:enabled", "ca:<thumbprint>", "dir:<đường dẫn>".
$script:Left = @()

$StepLog = Join-Path $env:windir 'Temp\ogk-uninstall-steps.log'
function LogLine([string]$msg) { Add-Content -Path $StepLog -Value "$(Get-Date -Format 'HH:mm:ss') $msg" -Encoding UTF8 -ErrorAction SilentlyContinue }
function Step([int]$n, [string]$text) { LogLine "[$n/5] $text"; Write-Host "[$n/5] $text" -ForegroundColor Cyan }
function Ok([string]$text) { LogLine "  OK: $text"; Write-Host "      $text" }
function Warn([string]$text) { LogLine "  WARN: $text"; Write-Host "      CHƯA XONG: $text" -ForegroundColor Yellow }

function Stop-OgkService([int]$TimeoutSec) {
    # Tắt trước để Service Recovery không bật lại; chờ tiến trình service thoát hẳn (có giới hạn) để
    # nó không đặt lại DNS sau lưng script.
    $svcPid = (Get-CimInstance Win32_Service -Filter "Name='$Svc'" -ErrorAction SilentlyContinue).ProcessId
    if (-not (Get-Service -Name $Svc -ErrorAction SilentlyContinue)) { Ok 'Không có service OGKAgent.'; return }
    sc.exe config $Svc start= disabled | Out-Null
    Stop-Service -Name $Svc -Force -ErrorAction SilentlyContinue
    $deadline = (Get-Date).AddSeconds($TimeoutSec)
    while ((Get-Service -Name $Svc -ErrorAction SilentlyContinue).Status -ne 'Stopped' -and (Get-Date) -lt $deadline) {
        Start-Sleep -Seconds 1
    }
    # pythonservice.exe nằm trong thư mục Python chung: chỉ đụng tới đúng PID của OGKAgent, kiểm tra
    # tên để không giết nhầm tiến trình khác nếu PID đã được dùng lại.
    if ($svcPid) {
        $p = Get-Process -Id $svcPid -ErrorAction SilentlyContinue | Where-Object { $_.ProcessName -eq 'pythonservice' }
        if ($p) { $p | Stop-Process -Force -ErrorAction SilentlyContinue; Start-Sleep -Seconds 1 }
        $p = Get-Process -Id $svcPid -ErrorAction SilentlyContinue | Where-Object { $_.ProcessName -eq 'pythonservice' }
        if ($p) { Warn "tiến trình service (PID $svcPid) vẫn đang chạy."; $script:Left += 'service:running'; return }
    }
    if ((Get-Service -Name $Svc -ErrorAction SilentlyContinue).Status -ne 'Stopped') {
        Warn 'service chưa về trạng thái Stopped.'; $script:Left += 'service:running'; return
    }
    if ((Get-CimInstance Win32_Service -Filter "Name='$Svc'" -ErrorAction SilentlyContinue).StartMode -ne 'Disabled') {
        Warn 'service đã dừng nhưng chưa đặt được Disabled (có thể tự chạy lại).'; $script:Left += 'service:enabled'
        return
    }
    Ok 'Service OGKAgent đã tắt (Disabled) và đã dừng.'
}

function Get-OgkDnsCards {
    # Mọi card (kể cả card đang tắt) còn DNS tĩnh trỏ vào OGK — đọc registry, không phụ thuộc ngôn ngữ
    # hay trạng thái card. Trả tên card (hoặc GUID nếu không tìm được tên).
    $found = @(foreach ($stack in 'Tcpip', 'Tcpip6') {
        Get-ChildItem -Path "HKLM:\SYSTEM\CurrentControlSet\Services\$stack\Parameters\Interfaces" -ErrorAction SilentlyContinue |
            ForEach-Object {
                $ns = (Get-ItemProperty -Path $_.PSPath -Name NameServer -ErrorAction SilentlyContinue).NameServer
                if ($ns -and (@($ns -split '[,\s]+') -contains '127.0.0.1' -or @($ns -split '[,\s]+') -contains '::1')) {
                    $name = (Get-ItemProperty -Path "$NetClass\$($_.PSChildName)\Connection" -Name Name -ErrorAction SilentlyContinue).Name
                    if ($name) { $name } else { $_.PSChildName }
                }
            }
    })
    return @($found | Select-Object -Unique)
}

function Restore-Network {
    # Đảo ngược mọi thứ OGK đổi trên mạng, rồi KIỂM TRA LẠI trạng thái cuối; dòng in ra mô tả đúng
    # điều đã xảy ra. Chạy được nhiều lần.
    Get-NetFirewallRule -DisplayName 'OGK-*' -ErrorAction SilentlyContinue |
        Remove-NetFirewallRule -ErrorAction SilentlyContinue
    $fwErr = $null
    $rules = @(Get-NetFirewallRule -DisplayName 'OGK-*' -ErrorAction SilentlyContinue -ErrorVariable fwErr |
        Select-Object -ExpandProperty DisplayName -Unique)
    if ($fwErr) {
        Warn 'không đọc được danh sách luật tường lửa để kiểm tra.'; $script:Left += 'rule:(không kiểm tra được)'
    } elseif ($rules.Count -eq 0) { Ok 'Không còn luật tường lửa OGK-* nào.' }
    foreach ($r in $rules) { Warn "chưa xóa được luật tường lửa '$r'."; $script:Left += "rule:$r" }

    $before = @(Get-OgkDnsCards)
    foreach ($a in $before) {
        netsh interface ipv4 set dnsservers name="$a" source=dhcp | Out-Null
        netsh interface ipv6 set dnsservers name="$a" source=dhcp | Out-Null
    }
    $after = @(Get-OgkDnsCards)
    if ($before.Count -eq 0) { Ok 'Không có card nào trỏ DNS vào OGK (127.0.0.1).' }
    foreach ($a in $before) { if ($after -notcontains $a) { Ok "DNS của card '$a' -> tự động (DHCP)." } }
    foreach ($a in $after) { Warn "DNS của card '$a' vẫn trỏ vào 127.0.0.1."; $script:Left += "card:$a" }
    ipconfig /flushdns | Out-Null

    foreach ($pv in $PolicyValues) {
        Remove-ItemProperty -Path $pv[0] -Name $pv[1] -ErrorAction SilentlyContinue
        if ($null -ne (Get-ItemProperty -Path $pv[0] -Name $pv[1] -ErrorAction SilentlyContinue)) {
            Warn "chưa xóa được policy $($pv[0])\$($pv[1])."; $script:Left += "policy:$($pv[0])\$($pv[1])"
        }
    }
    if (-not @($script:Left | Where-Object { $_ -like 'policy:*' }).Count) { Ok 'Không còn policy DoH nào do OGK đặt.' }
    # Trạng thái "một lần chiếm DNS" của adapter: lần chạy sau phải đọc lại DNS gốc từ đầu.
    foreach ($f in 'upstreams.json', 'dns_dhcp_sources.json') {
        Remove-Item -Path (Join-Path $DataDir $f) -Force -ErrorAction SilentlyContinue
    }
}

function Show-ManualFix {
    $cards = @($script:Left | Where-Object { $_ -like 'card:*' } | ForEach-Object { $_.Substring(5) })
    $rules = @($script:Left | Where-Object { $_ -like 'rule:*' })
    if ($cards.Count) {
        Write-Host "  Card còn trỏ DNS vào 127.0.0.1: $($cards -join ', ')" -ForegroundColor Yellow
        Write-Host '  Sửa tay: Settings > Network & internet > (card) > DNS server assignment > Edit > Automatic (DHCP);'
        Write-Host '  card đang tắt thì bật lên trước rồi sửa.'
    }
    if ($rules.Count) {
        Write-Host '  Còn luật tường lửa OGK-*. Sửa tay trong PowerShell "Run as administrator":' -ForegroundColor Yellow
        Write-Host "    Remove-NetFirewallRule -DisplayName 'OGK-*'"
    }
    if ($script:Left -contains 'service:running') {
        Write-Host '  Tiến trình service vẫn chạy: khởi động lại máy rồi chạy lại uninstall.ps1.' -ForegroundColor Yellow
    }
    if ($script:Left -contains 'service:enabled') {
        Write-Host "  Service chưa bị tắt: chạy  sc.exe config $Svc start= disabled  (quyền quản trị)." -ForegroundColor Yellow
    }
}

$me = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
if (-not $me.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Write-Host "LỖI: cần quyền quản trị. Mở PowerShell bằng 'Run as administrator' rồi chạy lại." -ForegroundColor Red
    exit 1
}

if ($NetworkOnly) {
    Stop-OgkService -TimeoutSec 30
    Restore-Network
    $net = @($script:Left | Where-Object { $_ -like 'card:*' -or $_ -like 'rule:*' -or $_ -like 'service:*' -or $_ -like 'policy:*' })
    if ($net.Count) {
        $net | ForEach-Object { Write-Output $_ }  # stdout cho install.ps1; phần hiển thị đã ở trên
        exit 2
    }
    exit 0
}

# Nhật ký để xem lại khi script được service chạy (không có cửa sổ).
try { Start-Transcript -Path (Join-Path $env:windir 'Temp\ogk-uninstall.log') -Force | Out-Null } catch {}
Set-Location $env:SystemRoot  # không đứng trong thư mục sắp xóa

Step 1 'Dừng service OGKAgent và tray'
Stop-OgkService -TimeoutSec 60
Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object {
    ($_.CommandLine -like '*-m tray.main*') -or ($_.CommandLine -like '*-m tray.webview*')
} | ForEach-Object {
    Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue
    Invoke-CimMethod -InputObject $_ -MethodName Terminate -ErrorAction SilentlyContinue | Out-Null
}

Step 2 'Xóa service'
if (Get-Service -Name $Svc -ErrorAction SilentlyContinue) { sc.exe delete $Svc | Out-Null }
Remove-Item -Path "HKLM:\SYSTEM\CurrentControlSet\Control\SafeBoot\Network\$Svc" -Recurse -Force -ErrorAction SilentlyContinue
for ($i = 0; $i -lt 5 -and (Get-Service -Name $Svc -ErrorAction SilentlyContinue); $i++) { Start-Sleep -Seconds 1 }
if (Get-Service -Name $Svc -ErrorAction SilentlyContinue) {
    Ok 'Service đã được đánh dấu xóa; Windows xóa hẳn sau khi tiến trình thoát hoặc khi khởi động lại.'
} else { Ok 'Không còn service OGKAgent.' }

Step 3 'Trả mạng về như cũ: luật tường lửa, DNS, policy trình duyệt'
Restore-Network

Step 4 'Gỡ CA của phòng lab'
$ca = Join-Path $InstallDir 'ca.pem'
if ($KeepCa) {
    Ok 'Giữ lại CA (-KeepCa).'
} elseif (Test-Path $ca) {
    try {
        $b64 = (Get-Content -Path $ca -Raw) -replace '-----[^-]+-----', '' -replace '\s', ''
        $thumb = [System.Security.Cryptography.X509Certificates.X509Certificate2]::new([Convert]::FromBase64String($b64)).Thumbprint
        Remove-Item -Path "Cert:\LocalMachine\Root\$thumb" -ErrorAction SilentlyContinue
        if (Test-Path "Cert:\LocalMachine\Root\$thumb") { Warn "chưa gỡ được CA $thumb (certlm.msc > Trusted Root)."; $script:Left += "ca:$thumb" }
        else { Ok "Không còn CA $thumb trong Trusted Root." }
    } catch { Warn "không đọc được $ca để gỡ CA (certlm.msc > Trusted Root)."; $script:Left += 'ca:unknown' }
} else {
    Ok 'Không thấy ca.pem (có thể đã gỡ trước đó).'
}

Step 5 "Xóa $InstallRoot và $DataDir"
foreach ($d in $InstallRoot, $DataDir) {
    for ($i = 0; $i -lt 5 -and (Test-Path $d); $i++) {
        try { Remove-Item -Path $d -Recurse -Force -ErrorAction Stop }
        catch { LogLine "  ERR($d): $($_.Exception.Message)" }
        if (Test-Path $d) { Start-Sleep -Seconds 1 }
    }
    if (Test-Path $d) { Warn "còn thư mục $d (file đang được dùng?); xóa tay sau khi khởi động lại."; $script:Left += "dir:$d" }
    else { Ok "Đã xóa $d." }
}

Write-Host ''
if ($script:Left.Count -eq 0) {
    Write-Host 'Đã gỡ OGK xong. Máy đã trở lại như trước khi cài.' -ForegroundColor Green
} else {
    Write-Host 'Đã gỡ OGK, NHƯNG còn vài thứ chưa trả lại được (xem các dòng CHƯA XONG ở trên):' -ForegroundColor Yellow
    Show-ManualFix
}
try { Stop-Transcript | Out-Null } catch {}
if ($script:Left.Count) { exit 2 }
