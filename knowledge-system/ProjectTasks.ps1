param([ValidateSet('setup','start','stop','status')][string]$Action='status')
$ErrorActionPreference='Stop'
$runtime=Get-Content -Raw -LiteralPath (Join-Path $PSScriptRoot '.local\runtime.json') | ConvertFrom-Json
$script=Join-Path $PSScriptRoot 'project_operator.py'
if($Action -eq 'start'){
  $status=(& $runtime.python $script status) | ConvertFrom-Json
  if($LASTEXITCODE -ne 0){throw 'Configure the project service first.'}
  if($status.service.status -eq 'ready'){Write-Output 'Project service already running.'; return}
  Start-Process -FilePath $runtime.python -ArgumentList ('"{0}" serve' -f $script) -WorkingDirectory $PSScriptRoot -WindowStyle Hidden -RedirectStandardOutput (Join-Path $PSScriptRoot '.local\project-worker.out.log') -RedirectStandardError (Join-Path $PSScriptRoot '.local\project-worker.err.log')
  Write-Output 'Project service requested on 127.0.0.1:4372. Use status to verify.'
}else{ & $runtime.python $script $Action }
