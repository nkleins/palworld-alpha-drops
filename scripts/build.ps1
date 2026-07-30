<#
.SYNOPSIS
  Baut die Alpha-Drops-Override-Pak aus einer Palworld Server-Pak in einem Rutsch.

.DESCRIPTION
  Pipeline: repak unpack -> UAssetGUI tojson -> transform.py -> UAssetGUI fromjson -> repak pack.
  Nach einem Spiel-Update: neue Pal-LinuxServer.pak nach work\ ziehen (ggf. neue
  Mappings.usmap nach work\tools\) und dieses Skript ausfuehren.

.EXAMPLE
  pwsh scripts\build.ps1
  pwsh scripts\build.ps1 -Pak "D:\pfad\Pal-LinuxServer.pak"
#>
param(
  [string]$Pak    = "$PSScriptRoot\..\work\Pal-LinuxServer.pak",
  [string]$Map    = "$PSScriptRoot\..\work\tools\Mappings.usmap",
  [string]$OutPak = "$PSScriptRoot\..\work\dist\zzz_AlphaDrops_P.pak",
  [string]$EngineVersion = "VER_UE5_1"
)
$ErrorActionPreference = "Stop"
$root   = Resolve-Path "$PSScriptRoot\.."
$repak  = "$root\work\tools\repak\repak.exe"
$uag    = "$root\work\tools\UAssetGUI.exe"
$tf     = "$root\scripts\transform.py"
$rel    = "Pal/Content/Pal/DataTable/Character"
$tables = @("DT_PalDropItem", "DT_PalDropItem_Common")

foreach ($p in @($Pak, $Map, $repak, $uag, $tf)) {
  if (-not (Test-Path $p)) { throw "Fehlt: $p" }
}

# frische Arbeitsordner
$ex = "$root\work\_bld\extracted"; $js = "$root\work\_bld\json"
$pt = "$root\work\_bld\patched";   $bd = "$root\work\_bld\build\AlphaDrops\$rel"
Remove-Item "$root\work\_bld" -Recurse -Force -ErrorAction SilentlyContinue
foreach ($d in @($ex, $js, $pt, $bd, (Split-Path $OutPak))) { New-Item -ItemType Directory -Force $d | Out-Null }

function Invoke-UAG([string[]]$a, [string]$tag) {
  $o = "$env:TEMP\uag_$tag.out"; $e = "$env:TEMP\uag_$tag.err"
  # Start-Process quotet Array-Args nicht selbst -> Pfade mit Leerzeichen manuell quoten
  $q = $a | ForEach-Object { if ($_ -match '\s') { '"' + $_ + '"' } else { $_ } }
  $p = Start-Process -FilePath $uag -ArgumentList $q -NoNewWindow -PassThru -RedirectStandardOutput $o -RedirectStandardError $e
  if (-not $p.WaitForExit(120000)) { $p.Kill(); throw "UAssetGUI haengt ($tag)" }
  if ($p.ExitCode -ne 0) { throw "UAssetGUI Fehler ($tag): $(Get-Content $e -Raw)" }
}

# 1) extract
$inc = @(); foreach ($t in $tables) { $inc += @("-i", "$rel/$t.uasset", "-i", "$rel/$t.uexp") }
& $repak unpack $Pak -o $ex -f @inc
$src = "$ex\$($rel -replace '/','\')"

foreach ($t in $tables) {
  Write-Host ">> $t" -ForegroundColor Cyan
  Invoke-UAG @("tojson", "$src\$t.uasset", "$js\$t.json", $EngineVersion, $Map) "tojson_$t"   # 2) uasset->json
  python $tf "$js\$t.json" "$pt\$t.json"                                                        # 3) transform
  if ($LASTEXITCODE -ne 0) { throw "transform.py Fehler bei $t" }
  Invoke-UAG @("fromjson", "$pt\$t.json", "$bd\$t.uasset", $Map) "fromjson_$t"                  # 4) json->uasset
}

# 5) pack
Remove-Item $OutPak -Force -ErrorAction SilentlyContinue
& $repak pack "$root\work\_bld\build\AlphaDrops" $OutPak --version V11 --mount-point "../../../"
Write-Host "`nFertig: $OutPak ($([math]::Round((Get-Item $OutPak).Length/1MB,2)) MB)" -ForegroundColor Green
& $repak list $OutPak
