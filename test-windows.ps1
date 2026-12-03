# SnowSMP - lokalny serwer testowy na Windows (Minecraft 1.21.1 NeoForge)
# Uruchom: powershell -ExecutionPolicy Bypass -File .\test-windows.ps1
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$MC = '1.21.1'
$Root = if ($PSScriptRoot) { $PSScriptRoot } else { (Get-Location).Path }
$Dir = Join-Path $Root 'snowsmp-test'
$UA = 'SnowSMP-installer/0.1'
New-Item -ItemType Directory -Force "$Dir\mods" | Out-Null
Set-Location $Dir

# Java 21
$java = Get-ChildItem "$env:ProgramFiles\Microsoft\jdk-21*\bin\java.exe", "$env:ProgramFiles\Eclipse Adoptium\jdk-21*\bin\java.exe" -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $java) {
    Write-Host 'Instaluje Java 21 (winget)...'
    winget install -e --id Microsoft.OpenJDK.21
    $java = Get-ChildItem "$env:ProgramFiles\Microsoft\jdk-21*\bin\java.exe" | Select-Object -First 1
}
if (-not $java) { throw 'Nie znaleziono Javy 21. Zainstaluj ja i odpal skrypt jeszcze raz.' }
$javaExe = $java.FullName
$env:JAVA_HOME = Split-Path (Split-Path $javaExe)
$env:Path = "$env:JAVA_HOME\bin;$env:Path"

# NeoForge 21.1.x
[xml]$meta = (Invoke-WebRequest -UseBasicParsing 'https://maven.neoforged.net/releases/net/neoforged/neoforge/maven-metadata.xml').Content
$NF = $meta.metadata.versioning.versions.version | Where-Object { $_ -match '^21\.1\.\d+$' } |
    Sort-Object { [version]$_ } | Select-Object -Last 1
Write-Host "NeoForge $NF"
if (-not (Test-Path "libraries\net\neoforged\neoforge\$NF")) {
    Invoke-WebRequest -UseBasicParsing "https://maven.neoforged.net/releases/net/neoforged/neoforge/$NF/neoforge-$NF-installer.jar" -OutFile nf.jar
    & $javaExe -jar nf.jar --installServer
    if ($LASTEXITCODE -ne 0) { throw 'Instalator NeoForge sie wywalil.' }
}

# Mody z Modrinth (razem z wymaganymi zaleznosciami)
$script:done = @{}
$script:missing = @()
function Get-Mod($id) {
    if ($script:done[$id]) { return }
    $script:done[$id] = $true
    $url = "https://api.modrinth.com/v2/project/$id/version?game_versions=" +
        [uri]::EscapeDataString("[`"$MC`"]") + '&loaders=' + [uri]::EscapeDataString('["neoforge"]')
    try { $list = Invoke-RestMethod $url -UserAgent $UA } catch { $script:missing += $id; return }
    $all = @($list | ForEach-Object { $_ } | Sort-Object date_published -Descending)
    if ($all.Count -eq 0) { $script:missing += $id; return }
    $ver = $all | Where-Object { $_.version_type -eq 'release' } | Select-Object -First 1
    if (-not $ver) { $ver = $all[0] }
    $file = $ver.files | Where-Object { $_.primary } | Select-Object -First 1
    if (-not $file) { $file = $ver.files[0] }
    $out = Join-Path "$Dir\mods" $file.filename
    Invoke-WebRequest -UseBasicParsing $file.url -OutFile $out -UserAgent $UA
    if ((Get-FileHash -LiteralPath $out -Algorithm SHA512).Hash -ne $file.hashes.sha512) { throw "Zla suma kontrolna: $($file.filename)" }
    Write-Host "OK  $($file.filename)"
    foreach ($d in $ver.dependencies) {
        if ($d.dependency_type -eq 'required' -and $d.project_id) { Get-Mod $d.project_id }
    }
}
Get-ChildItem "$Dir\mods\*.jar" | Where-Object { $_.Name -notlike 'snowsmp*' } | Remove-Item
'simple-voice-chat','create','farmers-delight','supplementaries','snowy-spirit','waystones',
'sophisticated-backpacks','lithium','ferrite-core','chunky' | ForEach-Object { Get-Mod $_ }

Set-Content user_jvm_args.txt '-Xms4G -Xmx4G' -Encoding Ascii
if (-not (Test-Path server.properties)) {
    Set-Content server.properties -Encoding Ascii -Value 'motd=SnowSMP TEST', 'max-players=12', 'pvp=true', 'view-distance=8', 'simulation-distance=6', 'spawn-protection=0'
}
if ($script:missing) { Write-Warning "NIE POBRANO: $($script:missing -join ', ')" }
$a = Read-Host 'Akceptujesz EULA Minecrafta (https://aka.ms/MinecraftEULA)? [t/N]'
if ($a -ne 't') { Write-Host 'Bez EULA serwer nie wystartuje.'; return }
Set-Content eula.txt 'eula=true' -Encoding Ascii
Write-Host 'Startuje. W Minecrafcie wejdz na: localhost'
& .\run.bat nogui
