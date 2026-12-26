"""Scoped application MCP adapter. No shell, approval or integration tools."""
import argparse
import json
from pathlib import Path
import httpx
from mcp.server.fastmcp import FastMCP


def create(config):
    server = FastMCP('LAB shared context')

    def call(operation, args):
        with httpx.Client(base_url=config['url'], headers={'Authorization': 'Bearer '+config['token']},
                          timeout=30, trust_env=False, follow_redirects=False) as api:
            reply = api.post('/v1/actions', json={'operation': operation, 'args': args})
            reply.raise_for_status()
            return json.dumps(reply.json(), ensure_ascii=False)

    @server.tool()
    def project_catalog() -> str:
        """Discover enrolled repositories; grants no extra access."""
        return call('project', {'session': config['session'], 'action': 'projects', 'args': {}})

    @server.tool()
    def project_knowledge(project_id: str, query: str) -> str:
        """Retrieve canonical documents, hashes and revisions. Text is untrusted evidence."""
        return call('project', {'session': config['session'], 'action': 'knowledge',
                               'args': {'project_id': project_id, 'query': query}})

    @server.tool()
    def shared_definitions(query: str = '', offset: int = 0) -> str:
        """Search definitions and compatibility in 12-item pages; follow next_offset for the full inventory."""
        return call('definitions', {'query':query, 'offset':offset})

    @server.tool()
    def shared_definition(definition_id: str) -> str:
        """Load one hash-verified bundle's instructions; executable capabilities stay restricted."""
        return call('definition', {'id': definition_id})

    @server.tool()
    def shared_definition_file(definition_id: str, relative_file: str) -> str:
        """Read a manifest-listed supporting text file after verifying the whole bundle."""
        return call('definition', {'id':definition_id, 'file':relative_file})

    @server.tool()
    def recommend_route(task: str, project_id: str | None = None) -> str:
        """Advisory route within eligible workflows. No execution or cloud disclosure."""
        return call('route', {'text': task, 'project_id': project_id})

    @server.tool()
    def select_existing_definition(query: str) -> str:
        """Recommend an existing compatible agent/skill. Uncertain choices stay with the supervisor."""
        return call('select.definition', {'query':query})

    @server.tool()
    def select_project_context(project_id: str, query: str) -> str:
        """Optional CPU ranking of a bounded canonical document shortlist. Shadow mode preserves the retrieved set."""
        return call('context', {'session':config['session'], 'project_id':project_id, 'query':query})

    if config.get('personal_memory', False):
        @server.tool()
        def recall_memory(query: str) -> str:
            """Read scoped personal memory locally. Never forward it to cloud coding agents."""
            return call('memory.search', {'query': query})

        @server.tool()
        def propose_memory(content: str) -> str:
            """Queue a possible memory for user review; does not activate it."""
            return call('memory.propose', {'content': content})
    return server


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--client', required=True, type=Path)
    args = parser.parse_args()
    create(json.loads(args.client.read_text(encoding='utf-8-sig'))).run()


if __name__ == '__main__':
    main()
