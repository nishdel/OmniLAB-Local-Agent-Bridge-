param([ValidateSet('view','status','install','uninstall')][string]$Action='status',[string]$Project=(Split-Path $PSScriptRoot),[int]$Port=4321)
$ErrorActionPreference='Stop'
$env:OPENWIKI_CONFIG_DIR=Join-Path $PSScriptRoot '.local\openwiki-state'
$env:OPENWIKI_TELEMETRY_DISABLED='1'
$env:DO_NOT_TRACK='1'
$env:LANGSMITH_TRACING='false'
$env:LANGCHAIN_TRACING_V2='false'
$node=(Get-Command node -ErrorAction Stop).Source
if($Action -eq 'view'){
  $wiki=Join-Path (Resolve-Path -LiteralPath $Project).Path 'openwiki'
  if(-not(Test-Path -LiteralPath $wiki)){throw 'No generated openwiki folder. Initialize through the Codex skill first.'}
  $cli=Join-Path $PSScriptRoot 'tools\openwiki\node_modules\openwiki\dist\cli\cli.js'
  & $node $cli visualize $wiki --port $Port --no-open
}else{
  & $node (Join-Path $PSScriptRoot 'install-openwiki.mjs') $Action $Project
}
if($LASTEXITCODE -ne 0){throw 'OpenWiki operation failed; inspect output without enabling credential debug logs.'}
