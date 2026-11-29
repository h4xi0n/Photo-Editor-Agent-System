param(
    [string]$TargetDir = "$env:USERPROFILE\.cursor\skills"
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$SkillsRoot = Join-Path $RepoRoot "skills"

if (-not (Test-Path $TargetDir)) {
    New-Item -ItemType Directory -Path $TargetDir -Force | Out-Null
}

Get-ChildItem -Path $SkillsRoot -Directory | ForEach-Object {
    $linkPath = Join-Path $TargetDir $_.Name
    if (Test-Path $linkPath) {
        Remove-Item -Path $linkPath -Force -Recurse
    }
    cmd /c mklink /J "`"$linkPath`"" "`"$($_.FullName)`"" | Out-Null
    Write-Host "Linked $($_.Name) -> $linkPath"
}
