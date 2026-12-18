<#
.SYNOPSIS
    Automatic setup script for MCP-Projects-Bundle on any Windows PC.
    - Installs uv if missing
    - Runs `uv sync --python 3.12` for all 5 local MCP servers
    - Auto-detects local paths (SNAP gpt.exe, ArcMap Python 2.7, uv/uvx)
    - Installs the Adobe Premiere Pro CEP bridge extension
    - Generates & installs mcp_config.json with this PC's exact paths (backing up existing config)
#>
$ErrorActionPreference = "Stop"

$bundleRoot = $PSScriptRoot
$projectsDir = Join-Path $bundleRoot "projects"

Write-Host "=============================================" -ForegroundColor Cyan
Write-Host "  MCP Projects Bundle - Automatic Installer  " -ForegroundColor Cyan
Write-Host "=============================================" -ForegroundColor Cyan

# 1. Ensure uv is installed
$uvCmd = Get-Command uv -ErrorAction SilentlyContinue
if (-not $uvCmd) {
    $fallbackUv = Join-Path $env:USERPROFILE ".local\bin\uv.exe"
    if (Test-Path $fallbackUv) {
        $uvExe = $fallbackUv
    } else {
        Write-Host "[1/4] Installing uv..." -ForegroundColor Yellow
        Invoke-RestMethod https://astral.sh/uv/install.ps1 | Invoke-Expression
        $uvExe = Join-Path $env:USERPROFILE ".local\bin\uv.exe"
    }
} else {
    $uvExe = $uvCmd.Source
}
$uvxExe = Join-Path (Split-Path $uvExe -Parent) "uvx.exe"
Write-Host "[1/4] Using uv: $uvExe" -ForegroundColor Green

# 2. Sync virtual environments for all 5 local projects
Write-Host "[2/4] Creating Python 3.12 virtual environments via uv sync..." -ForegroundColor Yellow
$localProjects = @("esa-snap-mcp", "MCP-ArcGISPro", "arcmap-mcp", "window-capture-mcp", "premiere-mcp")
foreach ($proj in $localProjects) {
    $pPath = Join-Path $projectsDir $proj
    if (Test-Path $pPath) {
        Write-Host "  -> Syncing $proj..."
        Push-Location $pPath
        & $uvExe sync --python 3.12
        Pop-Location
    }
}

# 3. Install Premiere Pro CEP extension
$installCep = Join-Path $projectsDir "premiere-mcp\install_cep.ps1"
if (Test-Path $installCep) {
    Write-Host "[3/4] Installing Adobe Premiere Pro CEP Bridge extension..." -ForegroundColor Yellow
    powershell -ExecutionPolicy Bypass -File $installCep
}

# 4. Auto-detect SNAP & ArcMap paths and generate mcp_config.json for this PC
Write-Host "[4/4] Generating mcp_config.json for this PC..." -ForegroundColor Yellow

$snapGpt = "C:\Program Files\esa-snap\bin\gpt.exe"
$arcmapPy = (Get-ChildItem "C:\Python27\ArcGIS*\python.exe" -ErrorAction SilentlyContinue | Select-Object -First 1 -ExpandProperty FullName)
if (-not $arcmapPy) {
    $arcmapPy = "C:\Python27\ArcGIS10.8\python.exe"
}

$mcpServers = [ordered]@{
    "illustrator" = [ordered]@{
        "command" = "cmd"
        "args"    = @("/c", "npx", "-y", "illustrator-mcp-server@latest")
    }
    "figma" = [ordered]@{
        "serverUrl" = "https://mcp.figma.com/mcp"
    }
    "photoshop" = [ordered]@{
        "command" = $uvxExe
        "args"    = @("photoshop-mcp-server")
    }
    "esa-snap" = [ordered]@{
        "command" = (Join-Path $projectsDir "esa-snap-mcp\.venv\Scripts\python.exe")
        "args"    = @((Join-Path $projectsDir "esa-snap-mcp\server.py"))
        "env"     = [ordered]@{ "SNAP_GPT_PATH" = $snapGpt }
    }
    "arcgis-pro" = [ordered]@{
        "command" = $uvExe
        "args"    = @("--directory", (Join-Path $projectsDir "MCP-ArcGISPro"), "run", "arcgis_mcp_server.py")
    }
    "arcmap" = [ordered]@{
        "command" = (Join-Path $projectsDir "arcmap-mcp\.venv\Scripts\python.exe")
        "args"    = @((Join-Path $projectsDir "arcmap-mcp\server.py"))
        "env"     = [ordered]@{ "ARCMAP_PYTHON_PATH" = $arcmapPy }
    }
    "window-capture" = [ordered]@{
        "command" = (Join-Path $projectsDir "window-capture-mcp\.venv\Scripts\python.exe")
        "args"    = @((Join-Path $projectsDir "window-capture-mcp\server.py"))
    }
    "premiere" = [ordered]@{
        "command" = (Join-Path $projectsDir "premiere-mcp\.venv\Scripts\python.exe")
        "args"    = @((Join-Path $projectsDir "premiere-mcp\server.py"))
        "env"     = [ordered]@{ "PREMIERE_MCP_PORT" = "8787" }
    }
}

$configObj = [ordered]@{ "mcpServers" = $mcpServers }
$jsonText = $configObj | ConvertTo-Json -Depth 6

# Save generated config locally inside bundle AND install into ~/.gemini/config/mcp_config.json
$localGenerated = Join-Path $bundleRoot "mcp_config.generated.json"
[System.IO.File]::WriteAllText($localGenerated, $jsonText, (New-Object System.Text.UTF8Encoding($false)))

$agyConfigDir = Join-Path $env:USERPROFILE ".gemini\config"
$agyConfigFile = Join-Path $agyConfigDir "mcp_config.json"
New-Item -ItemType Directory -Force -Path $agyConfigDir | Out-Null
if (Test-Path $agyConfigFile) {
    $backup = "$agyConfigFile.backup.$(Get-Date -Format 'yyyyMMdd-HHmmss')"
    Copy-Item -Force $agyConfigFile $backup
    Write-Host "  -> Backed up existing mcp_config.json to: $backup" -ForegroundColor DarkGray
}
[System.IO.File]::WriteAllText($agyConfigFile, $jsonText, (New-Object System.Text.UTF8Encoding($false)))

Write-Host ""
Write-Host "Setup complete!" -ForegroundColor Green
Write-Host "Installed mcp_config.json to: $agyConfigFile" -ForegroundColor Green
Write-Host ""
Write-Host "Next steps:" -ForegroundColor Cyan
Write-Host "  1. Restart / Refresh MCP servers in Antigravity."
Write-Host "  2. For ArcGIS Pro: Add Toolbox -> $(Join-Path $projectsDir 'MCP-ArcGISPro\MCP_Bridge.pyt') -> run 'Start MCP Bridge'."
Write-Host "  3. For Adobe Premiere Pro: Window -> Extensions -> Premiere MCP Bridge."
