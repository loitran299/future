# Chạy đêm trên Windows: lên kế hoạch + làm video cho ngày đăng (chạy sau 12 giờ trưa thì là ngày mai), ghi nhật ký ra logs\night_<ngày>.log
# Đăng ký với Task Scheduler (chạy 1 lần trong PowerShell, sửa giờ nếu cần):
#   schtasks /Create /SC DAILY /ST 23:30 /TN "aff-night" /TR "powershell -NoProfile -ExecutionPolicy Bypass -File C:\Project\future\scripts\night.ps1"
# Cần: muse-bridge đang chạy, máy không ngủ (Power Options), ffmpeg trong PATH.
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
New-Item -ItemType Directory -Force -Path "$root\logs" | Out-Null
$now = Get-Date
if ($now.Hour -ge 12) { $now = $now.AddDays(1) }  # chạy tối nay để sáng mai đăng
$day = $now.ToString("yyyy-MM-dd")
& "$root\.venv\Scripts\aff.exe" night --date $day *>> "$root\logs\night_$day.log"
exit $LASTEXITCODE
