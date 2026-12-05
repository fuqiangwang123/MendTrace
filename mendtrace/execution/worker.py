"""Trusted isolated Worker: finite JSON operations, no repository imports or eval."""
import argparse
import json
import os
import sys
import time
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

from .. import __version__
from ..policy.paths import PathMapper, PolicyDenied, check_glob
from ..repository.editing import TextChange, _replacement
from ..repository.git import MAX_TREE_BYTES, RepositoryError, bounded_files
from ..runtime.contracts import ToolErrorCode, ToolResult, ToolStatus
from ..runtime.validation import ArgumentsError
from ..tasks.spec import TaskSpecError, digest, intrinsic_protected
from ..tools.edit import EditFileTool
from ..tools.glob_tool import GlobTool
from ..tools.grep import GrepTool
from ..tools.read import ReadFileTool
from ..tools.write import WriteFileTool
from .protocol import MAX_PROTOCOL_BYTES, parse_request

PROTOCOL_VERSION = 1


def execute_operation(raw, *, root=Path('/workspace')):
    request = parse_request(raw)
    root = root.absolute()
    if root.resolve() != root or not root.is_dir():
        raise ValueError('canonical worker workspace required')
    identity = {key: request[key] for key in ('task_id', 'action_id', 'tool_call_id')}
    name = request['tool_name']
    tools = {tool.name: tool for tool in (ReadFileTool(), WriteFileTool(), EditFileTool(), GlobTool(), GrepTool())}
    before_hash = after_hash = None
    try:
        arguments = tools[name]._validate_call(request['arguments']).arguments
        mapper = PathMapper(SimpleNamespace(checkout=root), request['scope'])
        parameter = 'path' if name in {'glob', 'grep'} else 'file_path'
        virtual = arguments.get(parameter, '.')
        path = mapper.resolve(virtual, write=name in {'write_file', 'edit_file'}, directory=name in {'glob', 'grep'}, allow_file=name == 'grep')
        if name == 'glob':
            check_glob(arguments['pattern'])
        if name == 'grep' and arguments.get('include') is not None:
            check_glob(arguments['include'])
        # Bound native read/search inputs and reject aliasing before invoking the
        # shared algorithms. Target modules are never imported by this Worker.
        view_files = list(bounded_files(root, reject_hardlinks=True))
        if any(intrinsic_protected(path.relative_to(root).as_posix()) for path in view_files):
            raise PolicyDenied('control_file_in_worker_view')
        if path.is_file() and path.stat().st_size > MAX_TREE_BYTES:
            raise RepositoryError('worker file exceeds input limit')
        if name in {'write_file', 'edit_file'}:
            before = path.read_bytes() if path.is_file() else None
            if request['created_placeholder']:
                if request['expected_sha256'] is not None or before != b'':
                    raise PolicyDenied('invalid_owned_placeholder_precondition')
                before = None
            before_hash = digest(before) if before is not None else None
            if before_hash != request['expected_sha256']:
                raise PolicyDenied('worker_file_precondition_changed')
            change = TextChange(virtual, before_hash, arguments.get('old_string'),
                                arguments['content'] if name == 'write_file' else arguments['new_string'])
            after = _replacement(before, change)
            path.parent.mkdir(parents=True, exist_ok=True)
            # Writable file binds cannot be atomically replaced. This is an owned
            # disposable copy; the control plane promotes only verified bytes via F002.
            with path.open('wb') as output:
                if output.write(after) != len(after):
                    raise OSError('short worker write')
                output.flush()
                os.fsync(output.fileno())
            if path.read_bytes() != after:
                raise PolicyDenied('worker_write_not_confirmed')
            after_hash = digest(after)
            result = ToolResult(tool_name=name, **identity, status=ToolStatus.OK, summary=f'Applied {name} to {virtual}')
        else:
            # The old algorithms resolve relative paths from the fixed trusted cwd.
            previous_cwd = Path.cwd()
            try:
                os.chdir(root)
                result = tools[name].execute_result(identity, **arguments)
            finally:
                os.chdir(previous_cwd)
            if name in {'glob', 'grep'}:
                prefix = str(root) + os.sep
                lines = []
                for line in result.summary.splitlines():
                    if line.startswith(prefix):
                        path_part, separator, rest = line[len(prefix):].partition(':')
                        line = path_part.replace(os.sep, '/') + separator + rest
                    lines.append(line)
                result = replace(result, summary='\n'.join(lines))
        if len(result.summary.encode('utf-8')) > MAX_PROTOCOL_BYTES // 2:
            result = ToolResult(tool_name=name, **identity, status=ToolStatus.ERROR, error_code=ToolErrorCode.OPERATION_FAILED,
                                summary='worker_response_exceeds_limit; request fewer lines or matches', truncated=True)
    except ArgumentsError:
        result = ToolResult(tool_name=name, **identity, status=ToolStatus.ERROR, error_code=ToolErrorCode.INVALID_ARGUMENTS,
                            summary='invalid_worker_tool_arguments')
    except PolicyDenied as error:
        result = ToolResult(tool_name=name, **identity, status=ToolStatus.DENIED, error_code=ToolErrorCode.POLICY_DENIED, summary=str(error))
    except TaskSpecError:
        result = ToolResult(tool_name=name, **identity, status=ToolStatus.DENIED, error_code=ToolErrorCode.POLICY_DENIED,
                            summary='invalid_worker_virtual_path')
    except (RepositoryError, OSError):
        result = ToolResult(tool_name=name, **identity, status=ToolStatus.ERROR, error_code=ToolErrorCode.OPERATION_FAILED,
                            summary='worker_file_operation_failed')
    frame = {'schema_version': 1, 'worker_protocol': PROTOCOL_VERSION, 'input_hash': request['input_hash'],
             'result': result.to_dict(), 'before_sha256': before_hash, 'after_sha256': after_hash}
    if len(json.dumps(frame, ensure_ascii=False).encode()) > MAX_PROTOCOL_BYTES:
        frame['result'] = ToolResult(tool_name=name, **identity, status=ToolStatus.ERROR, error_code=ToolErrorCode.OPERATION_FAILED,
                                     summary='worker_protocol_response_exceeds_limit', truncated=True).to_dict()
    return frame


def main(argv=None):
    parser = argparse.ArgumentParser(prog='mendtrace worker')
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--protocol-version', action='store_true')
    group.add_argument('--idle', action='store_true')
    group.add_argument('--operation', action='store_true')
    args = parser.parse_args(argv)
    if args.protocol_version:
        print(json.dumps({'protocol_version': PROTOCOL_VERSION, 'package_version': __version__}))
        return
    if args.operation:
        raw = sys.stdin.buffer.read(MAX_PROTOCOL_BYTES + 1)
        try:
            result = execute_operation(raw)
            print(json.dumps(result, ensure_ascii=False, allow_nan=False))
        except Exception:  # noqa: BLE001
            print(json.dumps({'schema_version': 1, 'error': 'worker_protocol_or_internal_failure'}))
            raise SystemExit(2) from None
        return
    # No target code is imported. Containers are explicitly owned and externally
    # stopped by DockerBackend; this entrypoint never evaluates input text.
    while True:
        time.sleep(60)


if __name__ == '__main__':
    main()
