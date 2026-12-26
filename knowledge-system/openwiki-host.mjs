// Project-local MCP entry point. No provider, credential or agent is started.
import path from 'node:path';
import {fileURLToPath} from 'node:url';
const here=path.dirname(fileURLToPath(import.meta.url));
Object.assign(process.env,{
  OPENWIKI_CONFIG_DIR:path.join(here,'.local','openwiki-state'),
  OPENWIKI_TELEMETRY_DISABLED:'1',DO_NOT_TRACK:'1',
  LANGSMITH_TRACING:'false',LANGCHAIN_TRACING_V2:'false'
});
const {runOpenWikiMcp}=await import('./tools/openwiki/node_modules/openwiki/dist/integrations/mcp/stdio.js');
await runOpenWikiMcp({host:'codex'});
