$ErrorActionPreference = 'Continue'
$root = 'C:\Users\Administrator\Desktop\dropbot'
$py = 'C:\Users\Administrator\AppData\Local\Programs\Python\Python310\python.exe'
$log = Join-Path $root 'autostart.log'
$cf = 'C:\Program Files (x86)\cloudflared\cloudflared.exe'
$cfConfig = 'C:\Users\Administrator\.cloudflared\config.yml'

function Write-Log([string]$message) {
  $line = '{0} {1}' -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $message
  Add-Content -Path $log -Value $line -Encoding UTF8
}

function Wait-Postgres {
  $deadline = (Get-Date).AddSeconds(90)
  while ((Get-Date) -lt $deadline) {
    $client = New-Object System.Net.Sockets.TcpClient
    try {
      $wait = $client.BeginConnect('127.0.0.1', 5432, $null, $null)
      if ($wait.AsyncWaitHandle.WaitOne(1000, $false) -and $client.Connected) {
        $client.EndConnect($wait) | Out-Null
        $client.Close()
        return $true
      }
    } catch {
    } finally {
      $client.Close()
    }
    Start-Sleep -Seconds 2
  }
  return $false
}

function Get-Procs {
  @(Get-CimInstance Win32_Process | Where-Object { $_.Name -match '^(python|cmd|cloudflared)\.exe$' })
}

function Test-Match([object[]]$procs, [string]$pattern) {
  foreach ($p in $procs) {
    if ([string]$p.CommandLine -match $pattern) { return $true }
  }
  return $false
}

function Test-DropBot([object[]]$procs) {
  if (Test-Match $procs 'Desktop\\dropbot\\bot\.py') { return $true }
  foreach ($p in $procs) {
    $cmd = [string]$p.CommandLine
    if ($p.Name -ne 'python.exe') { continue }
    if ($cmd -notmatch '(^|\s)-u\s+bot\.py(\s|$)' -and $cmd -notmatch '(^|\s)bot\.py(\s|$)') { continue }
    $parent = $procs | Where-Object { $_.ProcessId -eq $p.ParentProcessId } | Select-Object -First 1
    if ($parent -and [string]$parent.CommandLine -match 'Desktop\\dropbot' -and [string]$parent.CommandLine -match 'bot\.py') {
      return $true
    }
  }
  return $false
}

function Start-Detached([string]$command, [string]$workdir) {
  $result = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{
    CommandLine = $command
    CurrentDirectory = $workdir
  }
  if ($result.ReturnValue -ne 0) {
    Write-Log ("start failed code {0}: {1}" -f $result.ReturnValue, $command)
  } else {
    Write-Log ("started pid {0}" -f $result.ProcessId)
  }
}

Write-Log 'check'
if (Wait-Postgres) { Write-Log 'postgres ready' } else { Write-Log 'postgres not ready, continuing' }
$procs = Get-Procs

if (Test-DropBot $procs) {
  Write-Log 'bot already running'
} else {
  Start-Detached ('cmd.exe /c cd /d "{0}" && "{1}" -u "{0}\bot.py" >> "{0}\bot_boot.log" 2>&1' -f $root, $py) $root
}

if (Test-Match $procs 'webapp\.main:app') {
  Write-Log 'api already running'
} else {
  Start-Detached ('cmd.exe /c cd /d "{0}" && set PYTHONIOENCODING=utf-8&& set PYTHONUTF8=1&& "{1}" -m uvicorn webapp.main:app --host 127.0.0.1 --port 8080 >> "{0}\uvicorn_boxdate.out.log" 2>> "{0}\uvicorn_boxdate.err.log"' -f $root, $py) $root
}

if (Test-Match $procs 'serve_frontend\.py') {
  Write-Log 'miniapp already running'
} else {
  Start-Detached ('cmd.exe /c cd /d "{0}" && "{1}" "{0}\serve_frontend.py" >> "{0}\frontend_boot.log" 2>&1' -f $root, $py) $root
}

if (Test-Match $procs 'serve_site\.py') {
  Write-Log 'site already running'
} else {
  Start-Detached ('cmd.exe /c cd /d "{0}" && "{1}" "{0}\site\serve_site.py" >> "{0}\site_boot.log" 2>&1' -f $root, $py) $root
}

if (Test-Match $procs 'tunnel run drop-miniapp|cloudflared\\config\.yml') {
  Write-Log 'tunnel already running'
} else {
  Start-Detached ('cmd.exe /c "{0}" --config "{1}" tunnel run >> "{2}\cloudflared_boot.log" 2>&1' -f $cf, $cfConfig, $root) 'C:\Users\Administrator\.cloudflared'
}

Write-Log 'done'
