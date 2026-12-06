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

# Mody: ta sama lista co paczka graczy (tools/mrpack.py), bez modow tylko klienckich
Push-Location $Root
python tools\mrpack.py
python tools\install_mods.py SnowSMP.mrpack "$Dir\mods" server
Pop-Location
$script:missing = @()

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
