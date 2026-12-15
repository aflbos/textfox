<#
.SYNOPSIS
  Instala, atualiza ou remove o textfox-waterfox como mod local do Sine.

.DESCRIPTION
  Use com o Waterfox fechado. O script valida o registro antes de trocar os
  arquivos e arquiva o registro anterior e a cópia substituída em
  <perfil>\chrome\textfox-sine-backups. Com -Uninstall, remove somente o
  pacote local e seu registro.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File tools\install-sine.ps1

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File tools\install-sine.ps1 -Uninstall
#>
[CmdletBinding()]
param(
  [string]$ProfilePath,
  [ValidatePattern('\A[a-zA-Z0-9][a-zA-Z0-9_-]{0,127}\z')]
  [string]$ModId = "textfox-waterfox",
  [switch]$Uninstall
)

$ErrorActionPreference = "Stop"
$utf8 = [Text.UTF8Encoding]::new($false, $true)
$repo = Split-Path -Parent $PSScriptRoot
$packageId = "textfox-waterfox"

function Get-DefaultProfile {
  $root = Join-Path $env:APPDATA "Waterfox"
  $ini = Join-Path $root "installs.ini"
  if (-not (Test-Path -LiteralPath $ini -PathType Leaf)) {
    throw "Não encontrei $ini. Informe -ProfilePath."
  }
  $defaults = @(
    Get-Content -LiteralPath $ini -Encoding UTF8 |
      Where-Object { $_ -match '^Default=.+$' } |
      ForEach-Object {
        $value = ($_ -replace '^Default=', '') -replace '/', '\'
        if (-not [IO.Path]::IsPathRooted($value)) { $value = Join-Path $root $value }
        [IO.Path]::GetFullPath($value)
      } |
      Select-Object -Unique
  )
  if ($defaults.Count -ne 1) {
    throw "O Waterfox não tem um único perfil padrão em installs.ini. Informe -ProfilePath."
  }
  return $defaults[0]
}

function Assert-RegularPath([string]$Path, [switch]$Directory) {
  $item = Get-Item -LiteralPath $Path -Force -ErrorAction SilentlyContinue
  if ($item -and (
      $item.PSIsContainer -ne $Directory.IsPresent -or
      ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)
    )) {
    throw "O caminho não tem o tipo esperado ou é um link: $Path"
  }
}

function Assert-ChromePackage([string]$Directory) {
  $list = Join-Path $Directory "required-files.txt"
  Assert-RegularPath $list
  $lines = [IO.File]::ReadAllLines($list, $utf8)
  if ($lines.Count -lt 2 -or $lines[0] -cne [string]($lines.Count - 1)) {
    throw "Inventário incompleto: required-files.txt"
  }
  $previous = ""
  foreach ($name in $lines[1..($lines.Count - 1)]) {
    if ([string]::CompareOrdinal($previous, $name) -ge 0 -or $name -eq "required-files.txt") {
      throw "Invalid required-files.txt order: $name"
    }
    $previous = $name
    if ($name -cnotmatch '\A((content|icons)/)?[a-zA-Z0-9_-][a-zA-Z0-9_.-]*\z') {
      throw "Caminho inválido no inventário: $name"
    }
    $file = [IO.FileInfo]::new((Join-Path $Directory $name))
    if (-not $file.Exists -or $file.Length -eq 0 -or ($file.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
      throw "Arquivo obrigatório ausente ou vazio: $name"
    }
  }
  return $lines[1..($lines.Count - 1)]
}

function Convert-RegistryValue($Value) {
  if ($Value -is [System.Dynamic.ExpandoObject]) {
    $fields = [ordered]@{}
    foreach ($field in $Value) {
      $fields.Add($field.Key, (Convert-RegistryValue $field.Value))
    }
    return [pscustomobject]$fields
  }
  if ($Value -is [Collections.IList]) {
    # The outer comma keeps single-item and empty JSON arrays from unwrapping.
    return ,@(foreach ($element in $Value) { Convert-RegistryValue $element })
  }
  return ,$Value
}

function Read-Registry([string]$Json) {
  if ($Json -notmatch '^\s*\{') { throw "mods.json deve conter um objeto JSON." }
  if ($PSVersionTable.PSEdition -ne "Core") {
    return ConvertFrom-Json -InputObject $Json
  }

  # Use PowerShell's bundled JSON parser without auto-converting timestamp strings.
  $settings = [Newtonsoft.Json.JsonSerializerSettings]::new()
  $settings.DateParseHandling = [Newtonsoft.Json.DateParseHandling]::None
  $settings.Converters.Add([Newtonsoft.Json.Converters.ExpandoObjectConverter]::new())
  $parsed = [Newtonsoft.Json.JsonConvert]::DeserializeObject($Json, [System.Dynamic.ExpandoObject], $settings)
  return Convert-RegistryValue $parsed
}

if ($ModId -match '^(CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])$') {
  throw "ModId usa um nome reservado do Windows: $ModId"
}
if (-not $ProfilePath) { $ProfilePath = Get-DefaultProfile }
$profile = (Resolve-Path -LiteralPath $ProfilePath).ProviderPath
$chromeDir = Join-Path $profile "chrome"
$modsDir = Join-Path $chromeDir "sine-mods"
$modsJson = Join-Path $modsDir "mods.json"
$dest = Join-Path $modsDir $ModId
$lockPath = Join-Path $modsDir ".textfox-sine.lock"
$backups = Join-Path $chromeDir "textfox-sine-backups"
$receipt = ".textfox-first-install"
$journal = Join-Path $backups ".pending-$ModId"

function Assert-TextfoxPackage([string]$Directory) {
  Assert-RegularPath $Directory -Directory
  $manifest = Join-Path $Directory "theme.json"
  Assert-RegularPath $manifest
  if (-not [IO.File]::Exists($manifest)) {
    throw "Não foi possível confirmar a identidade de '$ModId': falta $manifest."
  }
  $installed = Get-Content -LiteralPath $manifest -Raw -Encoding UTF8 | ConvertFrom-Json
  if ($installed.id -isnot [string] -or $installed.id -cne $packageId) {
    throw "O pacote em $Directory pertence a outro mod."
  }
}

function Get-RegistryDigest([byte[]]$Bytes) {
  $hash = [Security.Cryptography.SHA256]::Create()
  try { return [BitConverter]::ToString($hash.ComputeHash($Bytes)).Replace("-", "") }
  finally { $hash.Dispose() }
}

function Resume-Publication {
  Assert-RegularPath $journal
  if (-not [IO.File]::Exists($journal)) { return }
  $record = [IO.File]::ReadAllText($journal)
  if ($record -notmatch "\A$ModId/([0-9]{8}-[0-9]{6}-[0-9]{3}-[a-f0-9]{32})/([A-F0-9]{64})\z") {
    throw "Registro de operação inválido: $journal"
  }
  $runId = $Matches[1]
  $digest = $Matches[2]
  $run = Join-Path $backups $runId
  Assert-RegularPath $run -Directory
  $replacement = Join-Path $run "mods.new.json"
  $backup = Join-Path $run "mods.json"
  $previous = Join-Path $run "previous"
  Assert-RegularPath $replacement
  Assert-RegularPath $backup
  Assert-RegularPath $previous -Directory

  # File.Replace consumes mods.new.json on commit. Never replay the old registry
  # over an existing one, even if another mod changed between attempts.
  if ([IO.File]::Exists($replacement)) {
    if (-not [IO.File]::Exists($modsJson)) {
      if (-not [IO.File]::Exists($backup) -or (Get-RegistryDigest ([IO.File]::ReadAllBytes($backup))) -cne $digest) {
        throw "Não foi possível recuperar mods.json com segurança. Confira $run."
      }
      [IO.File]::Move($backup, $modsJson)
    }
    if ([IO.Directory]::Exists($previous)) {
      Assert-TextfoxPackage $previous
      $current = Read-Registry ($utf8.GetString([IO.File]::ReadAllBytes($modsJson)).TrimStart([char]0xfeff))
      Assert-LocalEntry $current.PSObject.Properties[$ModId]
      if ([IO.Directory]::Exists($dest)) {
        $marker = Join-Path $dest ".textfox-update"
        Assert-RegularPath $marker
        if (-not [IO.File]::Exists($marker) -or [IO.File]::ReadAllText($marker) -cne $record) {
          throw "A pasta ativa não pertence à atualização pendente. Confira $run."
        }
        Assert-TextfoxPackage $dest
        [IO.Directory]::Move($dest, (Join-Path $run "staged"))
      }
      [IO.Directory]::Move($previous, $dest)
      Write-Host "Pacote anterior restaurado após interrupção. Backup: $run"
    }
  } elseif (-not [IO.File]::Exists($backup) -or -not [IO.File]::Exists($modsJson)) {
    throw "Operação pendente sem registro verificável. Confira $run."
  }
  [IO.File]::Move($journal, (Join-Path $run "finished"))
}

function Assert-LocalEntry($Entry) {
  if (-not $Entry -or $Entry.Value.id -ne $ModId -or $Entry.Value.homepage -ne "" -or
      $Entry.Value.style.chrome -ne "chrome/userChrome.css" -or
      $Entry.Value.style.content -ne "chrome/userContent.css") {
    throw "O identificador '$ModId' está ausente ou pertence a outro mod no registro do Sine."
  }
}

Assert-RegularPath $chromeDir -Directory
Assert-RegularPath $modsDir -Directory
Assert-RegularPath $modsJson
Assert-RegularPath $backups -Directory
if (-not [IO.File]::Exists($modsJson) -and -not [IO.File]::Exists($journal)) {
  throw "Sine não encontrado: $modsJson não existe."
}

Assert-RegularPath $lockPath
try {
  $lock = [IO.File]::Open($lockPath, "OpenOrCreate", "ReadWrite", "None")
} catch {
  throw "Não consegui reservar a instalação em $modsDir. $($_.Exception.Message)"
}

try {
  Assert-RegularPath $dest -Directory
  Resume-Publication
  $before = [IO.File]::ReadAllBytes($modsJson)
  $raw = $utf8.GetString($before).TrimStart([char]0xfeff)
  $mods = Read-Registry $raw
  $existing = $mods.PSObject.Properties[$ModId]
  if ($existing) { Assert-LocalEntry $existing }
  $hasPackage = Test-Path -LiteralPath $dest -PathType Container
  if (-not $existing -and $hasPackage) {
    # A first install moves the package before File.Replace consumes mods.new.json.
    # Link both halves of that unfinished operation before touching an unregistered folder.
    $marker = Join-Path $dest $receipt
    Assert-RegularPath $marker
    if (-not [IO.File]::Exists($marker) -or
        [IO.File]::ReadAllText($marker) -notmatch "\A${ModId}/([0-9]{8}-[0-9]{6}-[0-9]{3}-[a-f0-9]{32})\z") {
      throw "A pasta $dest já existe e não tem comprovante de instalação pendente."
    }
    $pendingRun = Join-Path $backups $Matches[1]
    Assert-RegularPath $pendingRun -Directory
    $pendingRegistry = Join-Path $pendingRun "mods.new.json"
    Assert-RegularPath $pendingRegistry
    if (-not [IO.File]::Exists($pendingRegistry)) {
      throw "A pasta $dest já existe e não há publicação pendente para ela."
    }
  }
  if ($existing -or $hasPackage) {
    # ModId identifies the registry slot. The shipped manifest keeps the
    # package identity even when an older installation used a custom ModId.
    Assert-TextfoxPackage $dest
  }
  if (-not $existing -and $hasPackage) {
    # Return the unpublished package to its own backup. Never replay a stale registry.
    [IO.Directory]::Move($dest, (Join-Path $pendingRun "staged"))
    $hasPackage = $false
    Write-Host "Pacote da instalação interrompida arquivado em $pendingRun."
  }
  if ($Uninstall -and -not $existing) {
    Write-Host "O mod local '$ModId' já está ausente."
    return
  }

  $disabledMods = @()
  if ($Uninstall) {
    $mods.PSObject.Properties.Remove($ModId)
  } else {
    $theme = Get-Content -LiteralPath (Join-Path $repo "theme.json") -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($theme.id -isnot [string] -or $theme.id -cne $packageId -or
        $theme.name -isnot [string] -or [string]::IsNullOrWhiteSpace($theme.name) -or
        $theme.version -isnot [string] -or [string]::IsNullOrWhiteSpace($theme.version) -or
        $theme.preferences -cne "preferences.json" -or
        $theme.style.chrome -cne "chrome/userChrome.css" -or $theme.style.content -cne "chrome/userContent.css") {
      throw "O theme.json precisa declarar o ID do textfox, o nome, a versão, os caminhos CSS e preferences.json."
    }
    # Reinstalling a local package must not change the user's activation choice.
    $enabled = $true
    if ($existing -and $existing.Value.enabled -is [bool]) {
      $enabled = $existing.Value.enabled
    }
    $entry = [ordered]@{
      style        = [ordered]@{ chrome = $theme.style.chrome; content = $theme.style.content }
      id           = $ModId
      homepage     = ""
      name         = $theme.name
      version      = $theme.version
      description  = $theme.description
      updatedAt    = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
      preferences  = $theme.preferences
      scripts      = $theme.scripts
      "no-updates" = $true
      enabled      = $enabled
    }
    $mods | Add-Member -NotePropertyName $ModId -NotePropertyValue ([pscustomobject]$entry) -Force

    foreach ($property in $mods.PSObject.Properties) {
      $mod = $property.Value
      if ($enabled -and $mod.enabled -and $mod.homepage -match '^(?:(?:https?://)?(?:www\.)?github\.com/)?adriankarlen/textfox(?:\.git)?(?:[/?#]|$)') {
        $mod.enabled = $false
        $disabledMods += $property.Name
      }
    }
  }

  $runId = "$(Get-Date -Format 'yyyyMMdd-HHmmss-fff')-$([guid]::NewGuid().ToString('N'))"
  $run = Join-Path $backups $runId
  $staged = Join-Path $run "staged"
  $previous = Join-Path $run "previous"
  $replacement = Join-Path $run "mods.new.json"
  $backup = Join-Path $run "mods.json"
  $record = "$ModId/$runId/$(Get-RegistryDigest $before)"

  # Prepare the complete package and registry before moving anything active.
  [IO.Directory]::CreateDirectory($run) | Out-Null
  if (-not $Uninstall) {
    [IO.Directory]::CreateDirectory($staged) | Out-Null
    Copy-Item -LiteralPath (Join-Path $repo "chrome") -Destination (Join-Path $staged "chrome") -Recurse
    $inventory = @(Assert-ChromePackage (Join-Path $staged "chrome"))
    $stagedConfig = Join-Path $staged "chrome/config.css"
    $configBaseline = ".textfox-default-config.css"
    Copy-Item -LiteralPath $stagedConfig -Destination (Join-Path $staged $configBaseline)
    if ($hasPackage) {
      $installedChrome = Join-Path $dest "chrome"
      Assert-RegularPath $installedChrome -Directory
      $contentConfig = Join-Path $installedChrome "content-config.css"
      Assert-RegularPath $contentConfig
      if ([IO.File]::Exists($contentConfig)) {
        Copy-Item -LiteralPath $contentConfig -Destination (Join-Path $staged "chrome/content-config.css") -Force
      }
      $installedConfig = Join-Path $installedChrome "config.css"
      $installedBaseline = Join-Path $dest $configBaseline
      Assert-RegularPath $installedConfig
      Assert-RegularPath $installedBaseline
      # Without a recorded default, keep the legacy copy as a user override.
      if ([IO.File]::Exists($installedConfig) -and (
          -not [IO.File]::Exists($installedBaseline) -or
          (Get-FileHash -LiteralPath $installedConfig).Hash -ne
            (Get-FileHash -LiteralPath $installedBaseline).Hash
        )) {
        Copy-Item -LiteralPath $installedConfig -Destination $stagedConfig -Force
        if (-not [IO.File]::Exists($contentConfig)) {
          Write-Host "config.css preservado. Copie as variáveis pessoais das páginas about: para o bloco em content-config.css."
        }
      }
    }
    foreach ($name in "theme.json", $theme.preferences, "user.js", "LICENSE") {
      Copy-Item -LiteralPath (Join-Path $repo $name) -Destination $staged
    }
    if (-not $existing) {
      [IO.File]::WriteAllText((Join-Path $staged $receipt), "$ModId/$runId", $utf8)
    } else {
      [IO.File]::WriteAllText((Join-Path $staged ".textfox-update"), $record, $utf8)
    }
    $scripts = @($theme.scripts.chrome.PSObject.Properties)
    $requiredScripts = @($inventory | Where-Object { $_ -clike "*.uc.js" })
    if (!$requiredScripts.Count -or $requiredScripts.Count -ne $scripts.Count) {
      throw "Scripts do theme.json incompatíveis com required-files.txt"
    }
    foreach ($required in $requiredScripts) {
      if ($required -cnotin $scripts.Name) { throw "Script ausente no theme.json: $required" }
    }
    $files = @($theme.preferences)
    foreach ($script in $scripts) {
      $include = $script.Value.include
      if ($script.Name -cnotmatch '\A[a-zA-Z0-9_-]+\.uc\.js\z' -or $include -isnot [array] -or
          $include.Count -ne 1 -or $include[0] -cne "chrome://browser/content/browser.xhtml") {
        throw "Script inválido no theme.json: $($script.Name)"
      }
      $files += "chrome/$($script.Name)"
    }
    foreach ($file in $files) {
      $path = Join-Path $staged $file
      Assert-RegularPath $path
      if (-not [IO.File]::Exists($path) -or (Get-Item -LiteralPath $path).Length -eq 0) {
        throw "O pacote preparado está incompleto. Arquivo ausente: $file"
      }
    }
    $preferences = [IO.File]::ReadAllText((Join-Path $staged $theme.preferences), $utf8)
    if ($preferences -notmatch '^\s*\[' -or -not (ConvertFrom-Json -InputObject $preferences)) {
      throw "preferences.json precisa conter uma lista de preferências."
    }
  }
  [IO.File]::WriteAllText($replacement, (ConvertTo-Json -InputObject $mods -Depth 100 -Compress -WarningAction Stop), $utf8)

  $oldMoved = $false
  $newMoved = $false
  $prepared = Join-Path $run "prepared"
  [IO.File]::WriteAllText($prepared, $record, $utf8)
  [IO.File]::Move($prepared, $journal)
  try {
    if ($hasPackage) {
      [IO.Directory]::Move($dest, $previous)
      $oldMoved = $true
    }
    if (-not $Uninstall) {
      [IO.Directory]::Move($staged, $dest)
      $newMoved = $true
    }
    $current = [IO.File]::ReadAllBytes($modsJson)
    if ([Convert]::ToBase64String($current) -cne [Convert]::ToBase64String($before)) {
      throw "O mods.json mudou durante a operação. Feche o Waterfox e tente novamente."
    }
    # File.Replace swaps the registry atomically and saves the old bytes.
    [IO.File]::Replace($replacement, $modsJson, $backup)
  } catch {
    $failure = $_
    $recoveryErrors = @()
    try {
      # ReplaceFileW can throw after moving the active registry to the backup.
      if (-not [IO.File]::Exists($modsJson) -and [IO.File]::Exists($backup)) {
        [IO.File]::Move($backup, $modsJson)
      }
    } catch {
      $recoveryErrors += $_.Exception.Message
    }
    try {
      if ($newMoved) { [IO.Directory]::Move($dest, $staged) }
      if ($oldMoved) { [IO.Directory]::Move($previous, $dest) }
    } catch {
      $recoveryErrors += $_.Exception.Message
    }
    if ($recoveryErrors.Count) {
      throw "A operação falhou e a restauração automática também. Confira os arquivos em $run. Falha: $($failure.Exception.Message). Restauração: $($recoveryErrors -join '. ')"
    }
    [IO.File]::Move($journal, (Join-Path $run "finished"))
    throw $failure
  }
  [IO.File]::Move($journal, (Join-Path $run "finished"))

  foreach ($id in $disabledMods) { Write-Host "Mod original desabilitado: $id" }
  if ($Uninstall) {
    Write-Host "Mod local '$ModId' removido."
  } else {
    Write-Host "Mod local '$ModId' instalado em $dest"
  }
  Write-Host "Backup: $run"
} finally {
  $lock.Dispose()
}

if (Get-Process waterfox -ErrorAction SilentlyContinue) {
  Write-Host "O Waterfox está aberto. Reinicie-o para aplicar." -ForegroundColor Yellow
}
