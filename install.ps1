# roundtable-discussion-skill 安装/更新脚本（Windows PowerShell）
# 用法：
#   .\install.ps1                                  安装/更新到 ~\.agents\skills（默认）
#   .\install.ps1 -Target <目录>                   安装/更新到指定 skills 目录
#   .\install.ps1 -Ref <tag|分支>                  安装指定版本（默认最新 main）
#   .\install.ps1 -Uninstall                       卸载
param(
  [string]$Target = (Join-Path $env:USERPROFILE ".agents\skills"),
  [string]$Ref = "",
  [switch]$Uninstall
)

$ErrorActionPreference = "Stop"
$RepoUrl = "https://github.com/Arshdelight/roundtable-discussion-skill.git"
$SkillName = "roundtable-discussion"
$CacheDir = Join-Path $env:USERPROFILE ".cache\roundtable-discussion-skill"

if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
  Write-Error "未找到 git，请先安装 git。"
}

if ($Uninstall) {
  Remove-Item -Recurse -Force -ErrorAction SilentlyContinue (Join-Path $Target $SkillName)
  Write-Host "✅ 已卸载：$(Join-Path $Target $SkillName)（缓存副本保留在 $CacheDir，可手动删除）"
  exit 0
}

# 1) 准备仓库副本：有缓存就更新，没缓存就克隆；指定 -Ref 时总是全新克隆
if ($Ref -ne "") {
  if (Test-Path $CacheDir) { Remove-Item -Recurse -Force $CacheDir }
  git clone --depth 1 --branch $Ref $RepoUrl $CacheDir | Out-Host
}
elseif (Test-Path (Join-Path $CacheDir ".git")) {
  git -C $CacheDir fetch --depth 1 origin main | Out-Host
  git -C $CacheDir reset --hard FETCH_HEAD | Out-Host
}
else {
  git clone --depth 1 $RepoUrl $CacheDir | Out-Host
}

# 2) 校验 skill 存在
$SkillSrc = Join-Path $CacheDir "skills\$SkillName"
if (-not (Test-Path (Join-Path $SkillSrc "SKILL.md"))) {
  Write-Error "仓库里找不到 skills/$SkillName/SKILL.md"
}

# 3) 覆盖式安装（重复执行即更新；会覆盖本地已有的同名 skill）
New-Item -ItemType Directory -Force -Path $Target | Out-Null
$Dest = Join-Path $Target $SkillName
if (Test-Path $Dest) { Remove-Item -Recurse -Force $Dest }
Copy-Item -Recurse -Force $SkillSrc $Dest

$Version = "unknown"
$VersionFile = Join-Path $CacheDir "VERSION"
if (Test-Path $VersionFile) {
  $Version = (Get-Content $VersionFile -Raw).Trim()
}
Write-Host "✅ $SkillName v$Version 已安装到 $Dest"
Write-Host "   更新：重新运行本脚本即可拉取最新版本。"
