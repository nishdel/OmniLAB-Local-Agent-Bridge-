param([ValidateSet('start','stop','status','scan','sync-start','sync-stop','sync-status','sync-once')][string]$Action='status')
$ErrorActionPreference='Stop'
$configPath=Join-Path $PSScriptRoot '.local\runtime.json'
if(-not(Test-Path -LiteralPath $configPath)){throw 'Private runtime.json is missing. See docs/KNOWLEDGE-SYSTEM.md; this launcher never invents project paths.'}
$settings=Get-Content -Raw -LiteralPath $configPath | ConvertFrom-Json
switch($Action){
  'sync-start' {
    $script=Join-Path $PSScriptRoot 'sync_service.py'
    $ready = (& $settings.python $script ready) | ConvertFrom-Json
    if($LASTEXITCODE -ne 0){throw 'Previous sync worker has not finished stopping; no replacement was started.'}
    if($ready.status -eq 'running'){Write-Output 'Sync worker is already running.'; return}
    Start-Process -FilePath $settings.python -ArgumentList ('"{0}" run' -f $script) -WorkingDirectory $PSScriptRoot -WindowStyle Hidden -RedirectStandardOutput (Join-Path $PSScriptRoot '.local\sync-worker.out.log') -RedirectStandardError (Join-Path $PSScriptRoot '.local\sync-worker.err.log')
    Write-Output 'Sync worker requested. Use sync-status to verify; duplicate workers are excluded by a process-held SQLite lock.'
  }
  'sync-stop' { & $settings.python (Join-Path $PSScriptRoot 'sync_service.py') stop }
  'sync-status' { & $settings.python (Join-Path $PSScriptRoot 'sync_service.py') status }
  'sync-once' { & $settings.python (Join-Path $PSScriptRoot 'sync_service.py') once }
  'start' {
    $statusPath=Join-Path $PSScriptRoot '.local\service-status.json'
    if(Test-Path -LiteralPath $statusPath){
      $status=Get-Content -Raw -LiteralPath $statusPath | ConvertFrom-Json
      if($status.status -in @('starting','running','error')){
        try{$response=Invoke-WebRequest -Uri ('http://127.0.0.1:{0}/build.json' -f $settings.port) -TimeoutSec 2; if($response.StatusCode -eq 200){Write-Output ('Viewer already reachable: http://127.0.0.1:{0}' -f $settings.port); return}}catch{}
      }
    }
    $script=Join-Path $PSScriptRoot 'service.py'
    Start-Process -WindowStyle Hidden -FilePath $settings.python -WorkingDirectory $PSScriptRoot -ArgumentList @(('"{0}"' -f $script),'run','--config',('"{0}"' -f $configPath)) | Out-Null
    Write-Output ('Starting local documentation viewer at http://127.0.0.1:{0}. Use status to verify.' -f $settings.port)
  }
  'scan' { & $settings.python (Join-Path $PSScriptRoot 'catalog.py') scan --registry $settings.registry --state (Join-Path $PSScriptRoot '.local\state') }
  default { & $settings.python (Join-Path $PSScriptRoot 'service.py') $Action --config $configPath }
}
if($LASTEXITCODE -and $LASTEXITCODE -ne 0){throw ('Knowledge operation failed: '+$LASTEXITCODE)}
