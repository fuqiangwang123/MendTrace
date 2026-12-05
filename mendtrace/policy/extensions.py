"""Opt-in trusted stdio MCP assembly with a minimal inherited environment."""
import math
import os
from dataclasses import dataclass
from pathlib import Path

from ..mcp import MCPClient
from ..runtime.validation import SchemaRegistry
from ..tasks.spec import identifier
from .engine import ToolBinding
from .paths import PolicyDenied

SAFE_ENVIRONMENT = frozenset({'PATH', 'SYSTEMROOT', 'WINDIR', 'TEMP', 'TMP', 'PATHEXT', 'LANG', 'LC_ALL'})


@dataclass(frozen=True)
class TrustedServer:
    name: str
    command: str
    args: tuple[str, ...]
    tools: frozenset[str]
    timeout: float = 30

    def __post_init__(self):
        identifier(self.name)
        command = Path(self.command)
        if not command.is_absolute() or not command.is_file():
            raise ValueError('trusted MCP command must be an explicit installed executable')
        if not isinstance(self.args, (list, tuple)) or any(not isinstance(arg, str) or '\0' in arg for arg in self.args):
            raise ValueError('invalid trusted process arguments')
        object.__setattr__(self, 'args', tuple(self.args))
        if not isinstance(self.tools, (set, frozenset, list, tuple)):
            raise TypeError('explicit allowed tool IDs required')
        object.__setattr__(self, 'tools', frozenset(identifier(name) for name in self.tools))
        for remote in self.tools:
            identifier(f'mcp__{self.name}__{remote}')
        if type(self.timeout) not in (int, float) or not math.isfinite(self.timeout) or not 0 < self.timeout <= 60:
            raise ValueError('bounded MCP call timeout required')


class TrustedExtensions:
    """Never searches target configuration, starts unknown servers, or trusts readOnlyHint."""
    def __init__(self, servers=()):
        self.servers: dict[str, TrustedServer] = {}
        self.clients = {}
        for server in servers:
            if not isinstance(server, TrustedServer) or server.name in self.servers:
                raise ValueError('invalid or duplicate trusted server')
            self.servers[server.name] = server

    def open(self, name, *, occupied=()):
        if name not in self.servers or name in self.clients:
            raise PolicyDenied('unknown_or_already_open_extension')
        server = self.servers[name]
        environment = {key: value for key, value in os.environ.items() if key.upper() in SAFE_ENVIRONMENT}
        client = MCPClient(name, server.command, list(server.args), environment, inherit_env=False)
        try:
            client.call_timeout = server.timeout
            registry = SchemaRegistry()
            advertised = {}
            for tool in client.tools:
                if tool.name in occupied or tool.name in advertised:
                    raise PolicyDenied('extension_tool_name_collision')
                registry.register(tool.name, tool.parameters, tool.argument_signature)
                advertised[tool.name] = tool
            expected = {f'mcp__{name}__{remote}' for remote in server.tools}
            if not expected.issubset(advertised):
                raise PolicyDenied('trusted_tool_missing_from_server')
            self.clients[name] = client
            return [ToolBinding(advertised[name], external=True) for name in sorted(expected)]
        except BaseException:
            client.close()
            raise

    def close(self):
        try:
            for client in self.clients.values():
                client.close()
        finally:
            self.clients.clear()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
