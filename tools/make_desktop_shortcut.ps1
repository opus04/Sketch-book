param(
    [string]$AppDir = (Get-Location).Path,
    [string]$Name = "Sketchbook"
)

$ErrorActionPreference = "Stop"

# 끝에 붙은 백슬래시를 떼어 경로를 깔끔하게 만든다
$AppDir = $AppDir.TrimEnd('\')
$pythonw = Join-Path $AppDir ".venv\Scripts\pythonw.exe"
$icon = Join-Path $AppDir "assets\app_icon.ico"

if (-not (Test-Path $pythonw)) {
    Write-Host "[X] pythonw.exe 를 찾지 못했습니다: $pythonw"
    exit 1
}

$desktop = [Environment]::GetFolderPath('Desktop')
$linkPath = Join-Path $desktop "$Name.lnk"

$shell = New-Object -ComObject WScript.Shell
$link = $shell.CreateShortcut($linkPath)
$link.TargetPath = $pythonw
$link.Arguments = "-m sketchbook"
$link.WorkingDirectory = $AppDir
if (Test-Path $icon) {
    $link.IconLocation = "$icon,0"
}
$link.Description = "Sketchbook - 화면을 함께 보는 AI"
$link.WindowStyle = 7   # 최소화로 시작(콘솔 없이 아이콘만)
$link.Save()

Write-Host "[OK] 바탕화면에 '$Name' 바로가기를 만들었습니다."
Write-Host "     $linkPath"
Write-Host "     이제 이 아이콘을 누르면 콘솔 창 없이 로봇 아이콘만 뜹니다."
