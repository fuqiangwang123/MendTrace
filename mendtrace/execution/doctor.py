"""Read-only Docker admission, pinned local endpoints and bounded metadata."""
import argparse
import json
import os
import re
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path

from ..tasks.spec import identifier

IMAGE_ID = re.compile(r'sha256:[0-9a-f]{64}\Z')
SAFE_ENV = frozenset({'PATH', 'SYSTEMROOT', 'WINDIR', 'HOME', 'USERPROFILE', 'TEMP', 'TMP',
                      'LOCALAPPDATA', 'APPDATA', 'DOCKER_CONFIG', 'LANG', 'LC_ALL'})


class ExecutionUnavailable(RuntimeError):
    """A non-sensitive admission code; never authorize a fallback execution."""


def local_endpoint(value):
    if not isinstance(value, str) or len(value) > 512:
        return False
    return ((value.startswith('unix:///') and not any(c in value for c in '\n\r\0'))
            or value.startswith('npipe:////./pipe/') and re.fullmatch(r'npipe:////\./pipe/[A-Za-z0-9._-]+', value) is not None)


def locate_docker(*, executable=None, search_path=None, denied_roots=()):
    """Avoid Windows shutil.which's implicit current-directory executable search."""
    if executable is not None:
        candidates = [Path(executable)]
    else:
        name = 'docker.exe' if os.name == 'nt' else 'docker'
        candidates = [Path(folder) / name for folder in (os.environ.get('PATH', '') if search_path is None else search_path).split(os.pathsep)
                      if folder and Path(folder).is_absolute()]
    for path in candidates:
        if not path.is_absolute() or not path.is_file() or not os.access(path, os.X_OK):
            continue
        resolved = path.resolve()
        if any(resolved.is_relative_to(Path(root).resolve()) for root in denied_roots):
            raise ExecutionUnavailable('docker_executable_inside_untrusted_workspace')
        return resolved
    raise ExecutionUnavailable('docker_executable_missing')


class DockerCLI:
    def __init__(self, *, executable=None, search_path=None, denied_roots=(), run=subprocess.run, endpoint=None):
        self.executable = locate_docker(executable=executable, search_path=search_path, denied_roots=denied_roots)
        self.env = {key: value for key, value in os.environ.items() if key.upper() in SAFE_ENV}
        self._run = run
        self.endpoint = None
        if endpoint is not None:
            if not local_endpoint(endpoint):
                raise ExecutionUnavailable('remote_or_unsupported_docker_endpoint')
            self.endpoint, self.context = endpoint, 'explicit-local-endpoint'
            return
        self.context = self.metadata(['context', 'show']).decode().strip()
        identifier(self.context)
        contexts = self.json(['context', 'inspect', self.context])
        try:
            endpoint = contexts[0]['Endpoints']['docker']['Host']
        except (KeyError, IndexError, TypeError):
            raise ExecutionUnavailable('docker_context_metadata_invalid') from None
        if not local_endpoint(endpoint):
            raise ExecutionUnavailable('remote_or_unsupported_docker_endpoint')
        self.endpoint = endpoint

    def argv(self, arguments):
        return [str(self.executable), *(['--host', self.endpoint] if self.endpoint is not None else []), *arguments]

    def metadata(self, arguments, *, timeout=15):
        # Only fixed CLI metadata operations use this small-output path. Target
        # stdout/stderr must use the F005 streaming collector in DockerBackend.
        try:
            result = self._run(self.argv(arguments), env=self.env, stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout, check=False)
        except (OSError, subprocess.TimeoutExpired):
            raise ExecutionUnavailable('docker_metadata_unavailable') from None
        if result.returncode != 0:
            raise ExecutionUnavailable('docker_metadata_command_failed')
        if len(result.stdout) > 512 * 1024 or len(result.stderr) > 65536:
            raise ExecutionUnavailable('docker_metadata_exceeds_limit')
        return result.stdout

    def json(self, arguments):
        try:
            return json.loads(self.metadata(arguments))
        except (ValueError, UnicodeError):
            raise ExecutionUnavailable('docker_metadata_invalid_json') from None


@dataclass(frozen=True)
class DoctorResult:
    available: bool
    reason: str
    client_version: str | None = None
    server_version: str | None = None
    server_os: str | None = None
    context: str | None = None
    image_present: bool | None = None
    image_id: str | None = None
    isolation_verified: bool = False


def doctor(*, cli=None, executable=None, image_id=None):
    if image_id is not None and (not isinstance(image_id, str) or not IMAGE_ID.fullmatch(image_id)):
        raise ValueError('an immutable local image ID is required')
    try:
        cli = cli or DockerCLI(executable=executable)
        version = cli.json(['version', '--format', '{{json .}}'])
        client = version.get('Client', {}).get('Version')
        server = version.get('Server', {})
        system, server_version = server.get('Os'), server.get('Version')
        if system != 'linux':
            return DoctorResult(False, 'linux_docker_engine_required', client, server_version, system, cli.context)
        if not isinstance(client, str) or not isinstance(server_version, str):
            raise ExecutionUnavailable('docker_version_metadata_invalid')
        if image_id is not None:
            try:
                images = cli.json(['image', 'inspect', image_id])
                if images[0]['Id'] != image_id or images[0].get('Os') != 'linux':
                    raise ExecutionUnavailable('immutable_linux_image_mismatch')
            except (ExecutionUnavailable, KeyError, TypeError, IndexError):
                return DoctorResult(False, 'pinned_local_image_unavailable', client, server_version, system, cli.context, False, image_id)
        return DoctorResult(True, 'engine_metadata_available_not_isolation_acceptance', client, server_version, system,
                            cli.context, True if image_id else None, image_id)
    except (ExecutionUnavailable, ValueError, TypeError, AttributeError) as error:
        return DoctorResult(False, str(error) if isinstance(error, ExecutionUnavailable) else 'docker_admission_metadata_invalid')


def main(argv=None):
    parser = argparse.ArgumentParser(prog='mendtrace doctor', description='Read-only local Docker Linux admission; never installs or starts containers')
    parser.add_argument('--docker-executable', type=Path)
    parser.add_argument('--image-id', help='Optional immutable local image ID; no implicit pull')
    args = parser.parse_args(argv)
    try:
        result = doctor(executable=args.docker_executable, image_id=args.image_id)
    except ValueError:
        parser.error('image ID must be canonical sha256:<64 lowercase hex>')
    print(json.dumps(asdict(result), ensure_ascii=False))
    return 0 if result.available else 2
