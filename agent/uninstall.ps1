<#
.SYNOPSIS
  Gỡ OGK Agent và trả máy về như trước khi cài. Chạy lại nhiều lần không lỗi.
.PARAMETER KeepCa
  Giữ lại chứng chỉ CA của phòng lab trong Cert:\LocalMachine\Root.
.PARAMETER NetworkOnly
  Chỉ trả phần mạng về như cũ (DNS, luật tường lửa OGK-*, policy DoH của trình duyệt); không gỡ
  service hay file. install.ps1 dùng khi service khởi động lỗi.
.NOTES
  Cần quyền quản trị. Cũng được service tự chạy sau khi phụ huynh xác nhận gỡ bằng mật khẩu.
#>
param([switch]$KeepCa, [switch]$NetworkOnly)
$ErrorActionPreference = 'Continue'

$Svc         = 'OGKAgent'
$InstallRoot = Join-Path $env:ProgramFiles 'OGK'
$InstallDir  = Join-Path $InstallRoot 'agent'
$DataDir     = Join-Path $env:ProgramData 'OGK'

function Step([int]$n, [string]$text) { Write-Host "[$n/5] $text" -ForegroundColor Cyan }

function Restore-Network {
    # Đảo ngược mọi thứ OGK đổi trên mạng. Chạy được nhiều lần; card không trỏ vào OGK thì để nguyên.
    Get-NetFirewallRule -DisplayName 'OGK-*' -ErrorAction SilentlyContinue |
        Remove-NetFirewallRule -ErrorAction SilentlyContinue
    Write-Host '      Đã xóa các luật tường lửa OGK-*'
    $aliases = Get-DnsClientServerAddress -ErrorAction SilentlyContinue |
        Where-Object { $_.ServerAddresses -contains '127.0.0.1' -or $_.ServerAddresses -contains '::1' } |
        Select-Object -ExpandProperty InterfaceAlias -Unique
    foreach ($a in $aliases) {
        netsh interface ipv4 set dnsservers name="$a" source=dhcp | Out-Null
        netsh interface ipv6 set dnsservers name="$a" source=dhcp | Out-Null
        Write-Host "      DNS của card '$a' -> tự động (DHCP)"
    }
    if (-not $aliases) { Write-Host '      Không có card nào đang trỏ DNS vào OGK (127.0.0.1)' }
    ipconfig /flushdns | Out-Null
    Remove-ItemProperty -Path 'HKLM:\SOFTWARE\Policies\Google\Chrome' -Name 'DnsOverHttpsMode' -ErrorAction SilentlyContinue
    Remove-ItemProperty -Path 'HKLM:\SOFTWARE\Policies\Microsoft\Edge' -Name 'DnsOverHttpsMode' -ErrorAction SilentlyContinue
    Remove-ItemProperty -Path 'HKLM:\SOFTWARE\Policies\Mozilla\Firefox\DNSOverHTTPS' -Name 'Enabled', 'Locked' -ErrorAction SilentlyContinue
    Write-Host '      Đã xóa policy DoH của trình duyệt do OGK đặt'
    # Trạng thái "một lần chiếm DNS" của adapter: lần chạy sau phải đọc lại DNS gốc từ đầu.
    foreach ($f in 'upstreams.json', 'dns_dhcp_sources.json') {
        Remove-Item -Path (Join-Path $DataDir $f) -Force -ErrorAction SilentlyContinue
    }
}

$me = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
if (-not $me.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Write-Host "LỖI: cần quyền quản trị. Mở PowerShell bằng 'Run as administrator' rồi chạy lại." -ForegroundColor Red
    exit 1
}
if ($NetworkOnly) {
    Restore-Network
    exit 0
}
# Nhật ký để xem lại khi script được service chạy (không có cửa sổ).
try { Start-Transcript -Path (Join-Path $env:windir 'Temp\ogk-uninstall.log') -Force | Out-Null } catch {}
Set-Location $env:SystemRoot  # không đứng trong thư mục sắp xóa

Step 1 'Dừng service OGKAgent và tray'
$svcPid = (Get-CimInstance Win32_Service -Filter "Name='$Svc'" -ErrorAction SilentlyContinue).ProcessId
if (Get-Service -Name $Svc -ErrorAction SilentlyContinue) {
    sc.exe config $Svc start= disabled | Out-Null  # để Service Recovery không bật lại giữa chừng
    Stop-Service -Name $Svc -Force -ErrorAction SilentlyContinue
    $deadline = (Get-Date).AddSeconds(60)
    while ((Get-Service -Name $Svc -ErrorAction SilentlyContinue).Status -ne 'Stopped' -and (Get-Date) -lt $deadline) {
        Start-Sleep -Seconds 1
    }
}
# pythonservice.exe nằm trong thư mục Python chung: dừng theo PID của chính service OGKAgent.
# Kiểm tra tên để không giết nhầm tiến trình khác nếu PID đã được dùng lại.
if ($svcPid) {
    Get-Process -Id $svcPid -ErrorAction SilentlyContinue |
        Where-Object { $_.ProcessName -eq 'pythonservice' } | Stop-Process -Force -ErrorAction SilentlyContinue
}
Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object {
    ($_.CommandLine -like '*-m tray.main*') -or ($_.CommandLine -like '*-m tray.webview*')
} | ForEach-Object { Invoke-CimMethod -InputObject $_ -MethodName Terminate | Out-Null }

Step 2 'Xóa service'
if (Get-Service -Name $Svc -ErrorAction SilentlyContinue) { sc.exe delete $Svc | Out-Null }
Remove-Item -Path "HKLM:\SYSTEM\CurrentControlSet\Control\SafeBoot\Network\$Svc" -Recurse -Force -ErrorAction SilentlyContinue

Step 3 'Trả mạng về như cũ: luật tường lửa, DNS, policy trình duyệt'
Restore-Network

Step 4 'Gỡ CA của phòng lab'
$ca = Join-Path $InstallDir 'ca.pem'
if ($KeepCa) {
    Write-Host '      Giữ lại CA (-KeepCa).'
} elseif (Test-Path $ca) {
    $b64 = (Get-Content -Path $ca -Raw) -replace '-----[^-]+-----', '' -replace '\s', ''
    $bytes = [Convert]::FromBase64String($b64)
    $thumb = [System.Security.Cryptography.X509Certificates.X509Certificate2]::new($bytes).Thumbprint
    Remove-Item -Path "Cert:\LocalMachine\Root\$thumb" -ErrorAction SilentlyContinue
    Write-Host "      Đã gỡ CA $thumb"
} else {
    Write-Host '      Không thấy ca.pem (có thể đã gỡ trước đó).'
}

Step 5 "Xóa $InstallRoot và $DataDir"
Remove-Item -Path $InstallRoot -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item -Path $DataDir -Recurse -Force -ErrorAction SilentlyContinue
Write-Host ''
Write-Host 'Đã gỡ OGK xong. Máy đã trở lại như trước khi cài.' -ForegroundColor Green
try { Stop-Transcript | Out-Null } catch {}
