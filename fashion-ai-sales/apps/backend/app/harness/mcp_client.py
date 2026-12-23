from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from app.config import MCP_SERVER_SCRIPT, PROJECT_ROOT
from app.db.repository import SalesRepository
from app.llm.types import ToolSpec

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from mcp_server.schemas import MCP_RESOURCES, MCP_TOOLS  # noqa: E402
from mcp_server.server import execute_tool, read_resource_content  # noqa: E402


class SalesMCPClient:
    """Connects to sales-mcp over JSON-RPC stdio (with optional in-process mode for fast unit tests)."""

    def __init__(
        self,
        repo: SalesRepository,
        use_stdio: bool = True,
        server_script: Path = MCP_SERVER_SCRIPT,
    ) -> None:
        self.repo = repo
        self.use_stdio = use_stdio
        self.server_script = server_script
        self._proc: Optional[subprocess.Popen[str]] = None
        self._lock = threading.Lock()
        self._next_id = 1
        self._initialized = False

    def list_tools(self) -> List[ToolSpec]:
        raw_tools = self._rpc_list_tools() if self.use_stdio else MCP_TOOLS
        return [
            ToolSpec(
                name=t["name"],
                description=t["description"],
                parameters=t["inputSchema"],
                permission=t.get("permission", "read"),
            )
            for t in raw_tools
        ]

    def list_resources(self) -> List[Dict[str, Any]]:
        if not self.use_stdio:
            return list(MCP_RESOURCES)
        resp = self._send_rpc("resources/list")
        return list((resp.get("result") or {}).get("resources") or [])

    def read_resource(self, uri: str) -> Tuple[Dict[str, Any], bool]:
        if not self.use_stdio:
            try:
                return read_resource_content(self.repo, uri), False
            except Exception as exc:
                return {"error": {"code": getattr(exc, "code", "RESOURCE_ERROR"), "message": str(exc)}}, True
        resp = self._send_rpc("resources/read", {"uri": uri})
        if "error" in resp:
            return {"error": resp["error"]}, True
        contents = (resp.get("result") or {}).get("contents") or []
        return (contents[0] if contents else {}), False

    def call_tool(self, name: str, arguments: Dict[str, Any]) -> Tuple[Dict[str, Any], bool]:
        if not self.use_stdio:
            try:
                return execute_tool(self.repo, name, arguments), False
            except Exception as exc:
                code = getattr(exc, "code", "TOOL_EXECUTION_ERROR")
                msg = getattr(exc, "message", str(exc))
                return {"error": {"code": code, "message": msg}}, True

        resp = self._send_rpc("tools/call", {"name": name, "arguments": arguments})
        if "error" in resp:
            return {"error": resp["error"]}, True
        result = resp.get("result") or {}
        is_error = bool(result.get("isError", False))
        content = result.get("content") or []
        text = content[0].get("text", "{}") if content else "{}"
        try:
            return json.loads(text), is_error
        except json.JSONDecodeError:
            return {"raw": text}, is_error

    def _ensure_process(self) -> subprocess.Popen[str]:
        if self._proc is not None and self._proc.poll() is None:
            return self._proc
        env = os.environ.copy()
        env["SALES_DB_PATH"] = str(self.repo.db_path)
        self._proc = subprocess.Popen(
            [sys.executable, str(self.server_script)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=env,
        )
        self._initialized = False
        return self._proc

    def _send_rpc(self, method: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        with self._lock:
            proc = self._ensure_process()
            if not self._initialized and method != "initialize":
                self._initialized = True
                self._raw_send(proc, "initialize", {"clientInfo": {"name": "sales-harness", "version": "0.1.0"}})
            return self._raw_send(proc, method, params)

    def _raw_send(
        self,
        proc: subprocess.Popen[str],
        method: str,
        params: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        req_id = self._next_id
        self._next_id += 1
        payload: Dict[str, Any] = {"jsonrpc": "2.0", "id": req_id, "method": method}
        if params is not None:
            payload["params"] = params
        assert proc.stdin is not None and proc.stdout is not None
        proc.stdin.write(json.dumps(payload, ensure_ascii=False) + "\n")
        proc.stdin.flush()
        line = proc.stdout.readline()
        if not line:
            stderr = proc.stderr.read() if proc.stderr else ""
            raise RuntimeError(f"MCP server exited unexpectedly: {stderr[:300]}")
        return json.loads(line)

    def _rpc_list_tools(self) -> List[Dict[str, Any]]:
        resp = self._send_rpc("tools/list")
        return list((resp.get("result") or {}).get("tools") or [])

    def close(self) -> None:
        with self._lock:
            if self._proc is not None and self._proc.poll() is None:
                self._proc.terminate()
                try:
                    self._proc.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    self._proc.kill()
            self._proc = None
            self._initialized = False
