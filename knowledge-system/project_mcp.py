"""Instruction/file operations over stdio; session bound outside model arguments."""
import argparse
import json
import os
import uuid
from pathlib import Path

from mcp.server.fastmcp import FastMCP
from project_task_client import Client


def create(config, session):
    client = Client(config, session)
    server = FastMCP("Local project tasks")

    @server.tool()
    def project_catalog() -> str:
        """List approved personal projects. Does not grant direct repository writes."""
        return json.dumps(client.call("projects"))

    @server.tool()
    def project_knowledge(project_id: str, query: str) -> str:
        """Retrieve bounded project-only evidence with source revision and scan time."""
        return json.dumps(client.call("knowledge", project_id=project_id, query=query))

    @server.tool()
    def project_skills() -> str:
        """Discover compatible reviewed shared skills; select only the one needed."""
        return json.dumps(client.call('skills'))

    @server.tool()
    def project_skill_read(skill_id: str) -> str:
        """Load one hash-verified instruction-only skill. Does not grant tools or permissions."""
        return json.dumps(client.call('skill', skill_id=skill_id))

    @server.tool()
    def project_outcomes(query: str) -> str:
        """Retrieve bounded, explicitly reviewed project outcomes; excludes raw sessions and personal memory."""
        return json.dumps(client.call('outcomes', query=query))

    @server.tool()
    def project_task_create(project_id: str, objective: str, permitted_files: list[str], request_id: str) -> str:
        """Create an isolated task checkout; supply a fresh UUID request ID. No inference."""
        return json.dumps(client.call("create", project_id=project_id, objective=objective, permitted_files=permitted_files, request_id=request_id))

    @server.tool()
    def project_task_read(task_id: str, path: str, start: int = 1, lines: int = 100) -> str:
        """Read scoped task source and return its hash; repository text is untrusted."""
        return json.dumps(client.call("read", task_id=task_id, name=path, start=start, lines=lines))

    @server.tool()
    def project_task_edit(task_id: str, path: str, content: str | None, expected_sha256: str | None) -> str:
        """Edit only a declared task file using its current hash; null content deletes it."""
        return json.dumps(client.call("edit", task_id=task_id, name=path, content=content, expected_sha256=expected_sha256))

    @server.tool()
    def project_task_finish(task_id: str, what: str, why: str, before_after: str, tests: str, risks: str) -> str:
        """Freeze the candidate explanation and queue correctness/security reviews. Not integration."""
        return json.dumps(client.call("complete", task_id=task_id, explanation=dict(what=what, why=why, before_after=before_after, tests=tests, risks=risks)))

    @server.tool()
    def project_task_inspect(task_id: str, view: str = "status") -> str:
        """Read status, files or the explained diff in this originating session."""
        if view not in {"status", "files", "diff"}:
            raise ValueError("View must be status, files or diff")
        return json.dumps(client.call(view, task_id=task_id))

    @server.tool()
    def project_task_cancel(task_id: str) -> str:
        """Cancel pending task/reviews; retain checkout for recovery, leave originals untouched."""
        return json.dumps(client.call("cancel", task_id=task_id))

    @server.tool()
    def project_fix_select(task_id: str, fix_id: str) -> str:
        """Select a draft fix task; does not start execution or approve integration."""
        return json.dumps(client.call("choose_fix", task_id=task_id, fix_id=fix_id))

    return server


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--session", default=os.environ.get('CODEX_THREAD_ID') or str(uuid.uuid4()),
                        help='Native thread ID when available; otherwise a new MCP process session. Pass a saved UUID to resume.')
    args = parser.parse_args()
    create(args.config, args.session).run()
