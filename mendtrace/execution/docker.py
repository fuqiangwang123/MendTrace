"""Per-operation Docker Linux containers with durable intents and owned cleanup."""
import io
import json
import os
import re
import subprocess
import threading
import time
from dataclasses import replace

from ..evidence.artifacts import ArtifactStore, CapturedOutput, CaptureLimits, EvidenceError
from ..evidence.capture import capture_streams
from ..evidence.events import Event
from ..policy.paths import PolicyDenied
from ..repository.git import MAX_TREE_BYTES
from ..repository.workspace import verify_handle, write_json
from ..runtime.contracts import ArtifactRef, ToolErrorCode, ToolResult, ToolStatus
from ..tasks.lifecycle import StateConflict
from ..tasks.spec import _unique_object, canonical_json, digest
from .doctor import DockerCLI, ExecutionUnavailable
from .paths import MountPlan, mount_argument
from .profiles import bind_profile
from .protocol import FILE_OPERATIONS, MAX_PROTOCOL_BYTES
from .resources import ResourceStore

CID = re.compile(r'[0-9a-f]{64}\Z')


class _Cancelled(RuntimeError):
    pass


class _ProtocolCapture:
    """Control JSON is bounded memory, decoded before redacted evidence persistence."""
    def __init__(self, artifacts, stdout):
        self.artifacts, self.stdout = artifacts, stdout
        self.data, self.overflow = bytearray(), False

    def budget(self, *args, **kwargs):
        return self.artifacts.budget(*args, **kwargs)

    def capture_output(self, stream, *args, **kwargs):
        if stream is not self.stdout:
            return self.artifacts.capture_output(stream, *args, **kwargs)
        observed = 0
        for chunk in iter(lambda: stream.read(65536), b''):
            observed += len(chunk)
            self.data.extend(chunk[:max(0, MAX_PROTOCOL_BYTES - len(self.data))])
            self.overflow = self.overflow or observed > MAX_PROTOCOL_BYTES
        return CapturedOutput(None, '', observed, self.overflow, 'protocol_limit' if self.overflow else None)


def selected_inspection(info):
    state, config, host = info.get('State', {}), info.get('Config', {}), info.get('HostConfig', {})
    return {'container_id': info.get('Id'), 'running': state.get('Running'), 'status': state.get('Status'),
            'exit_code': state.get('ExitCode'), 'oom_killed': state.get('OOMKilled'),
            'started_at': state.get('StartedAt'), 'finished_at': state.get('FinishedAt'),
            'error_present': bool(state.get('Error')), 'user': config.get('User'), 'image_reference': config.get('Image'),
            'network_mode': host.get('NetworkMode'), 'readonly_root': host.get('ReadonlyRootfs'),
            'memory_bytes': host.get('Memory'), 'nano_cpus': host.get('NanoCpus'), 'pids': host.get('PidsLimit'),
            'cap_drop': host.get('CapDrop'), 'security_opt': host.get('SecurityOpt'), 'tmpfs': host.get('Tmpfs'),
            'argv_hash': digest(canonical_json({'entrypoint': config.get('Entrypoint'), 'cmd': config.get('Cmd')}).encode()),
            'mounts': [{'destination': mount.get('Destination'), 'rw': mount.get('RW')} for mount in info.get('Mounts', [])]}


class DockerBackend:
    def __init__(self, store, handle, lease, profile, *, cli=None, artifacts=None, kind='execution', task_deadline=None,
                 verification_profile=None):
        self.store, self.handle, self.lease, self.profile = store, handle, lease, profile
        self.spec = store.spec(lease.task_id)
        if handle.input_hash != self.spec.input_hash or handle.task_id != lease.task_id:
            raise PolicyDenied('backend_frozen_task_mismatch')
        if store.database.path.is_relative_to(handle.root):
            raise PolicyDenied('control_database_inside_task_workspace')
        self.cli = cli or DockerCLI(denied_roots=[handle.root])
        self.resources = ResourceStore(store, lease)
        self.artifacts = artifacts or ArtifactStore(store.database, store.database.path.parent / 'artifacts',
                                                   redactor=store.events.redactor, events=store.events)
        if self.artifacts.database is not store.database:
            raise PolicyDenied('artifact_database_context_mismatch')
        self.kind, self.task_deadline = kind, task_deadline
        self.verification_profile = verification_profile
        if kind not in {'execution', 'verification'}:
            raise ValueError('known backend capability required')
        if kind == 'verification':
            from ..verification.contracts import VerificationProfile
            if not isinstance(verification_profile, VerificationProfile) or verification_profile.execution != profile:
                raise PolicyDenied('frozen_verification_profile_required')
        elif verification_profile is not None:
            raise PolicyDenied('verification_profile_not_an_agent_capability')
        self.started = False
        self.current = self.process = None
        self.last_inspection = None
        self.last_capture = None
        self._cleanup_lock = threading.RLock()

    def start(self):
        spec, _ = verify_handle(self.handle)
        if spec.input_hash != self.store.spec(self.lease.task_id).input_hash:
            raise PolicyDenied('backend_frozen_task_mismatch')
        self.store.validate_lease(self.lease)
        bind_profile(self.store, self.lease.task_id, self.profile, kind=self.kind)
        result = self.profile.inspect_image(self.cli)
        self.started = True
        return result

    def resolve_command(self, command_id):
        if self.kind == 'verification':
            if command_id != 'verify_frozen':
                raise PolicyDenied('verification_command_not_registered')
            return ('python', '-I', '-B', '-m', 'mendtrace.verification.runner', '--profile', '/opt/mendtrace-control/profile.json')
        try:
            return self.profile.resolve(command_id)
        except ExecutionUnavailable:
            raise PolicyDenied('command_not_registered') from None

    def create_argv(self, plan, resource, *, command=None):
        arguments = ['create', '--pull=never', '--name', resource['container_name'], '--network', 'none', '--read-only',
                     '--user', '1000:1000', '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges',
                     '--cpus', str(self.profile.cpus), '--memory', str(self.profile.memory_bytes),
                     '--pids-limit', str(self.profile.pids), '--tmpfs', f'/tmp:rw,noexec,nosuid,size={self.profile.tmpfs_bytes},mode=1777',
                     '--ulimit', f'fsize={MAX_TREE_BYTES}:{MAX_TREE_BYTES}', '--workdir', '/workspace']
        for key, value in ResourceStore.labels(resource).items():
            arguments += ['--label', key + '=' + value]
        arguments += plan.mount_args(readonly_overlays=command is not None)
        if self.kind == 'verification':
            profile_file = plan.root / 'verification-profile.json'
            write_json(profile_file, json.loads(self.verification_profile.json))
            if os.name != 'nt':
                profile_file.chmod(0o444)
            arguments += ['--mount', mount_argument(profile_file, '/opt/mendtrace-control/profile.json', readonly=True)]
        if command is None:
            arguments += ['-i', self.profile.image_id, '--operation']
        else:
            arguments += ['--entrypoint', command[0], self.profile.image_id, *command[1:]]
        return arguments

    def _inspect_owned(self, resource):
        values = self.cli.json(['inspect', resource['container_id']])
        if not isinstance(values, list) or len(values) != 1:
            raise ExecutionUnavailable('owned_container_inspection_invalid')
        ResourceStore.verify(resource, values[0])
        return values[0]

    def _validate_limits(self, info, command=None):
        value = selected_inspection(info)
        expected = {'entrypoint': [command[0]] if command else ['python', '-I', '-m', 'mendtrace.execution.worker'],
                    'cmd': list(command[1:]) if command else ['--operation']}
        if (value['user'] != '1000:1000' or value['network_mode'] != 'none' or value['readonly_root'] is not True
                or value['memory_bytes'] != self.profile.memory_bytes or value['pids'] != self.profile.pids
                or value['nano_cpus'] != int(self.profile.cpus * 10 ** 9) or 'ALL' not in (value['cap_drop'] or [])
                or not any(option in {'no-new-privileges', 'no-new-privileges=true'} for option in value['security_opt'] or [])
                or value['tmpfs'] != {'/tmp': f'rw,noexec,nosuid,size={self.profile.tmpfs_bytes},mode=1777'}
                or value['argv_hash'] != digest(canonical_json(expected).encode())):
            raise ExecutionUnavailable('effective_container_constraints_mismatch')
        return value

    def _owned_ids(self, resource):
        arguments = ['ps', '-a', '--no-trunc']
        for key, value in ResourceStore.labels(resource).items():
            arguments += ['--filter', 'label=' + key + '=' + value]
        raw = self.cli.metadata([*arguments, '--format', '{{.ID}}']).decode().splitlines()
        if len(raw) > 1 or any(not CID.fullmatch(value) for value in raw):
            raise ExecutionUnavailable('owned_container_discovery_ambiguous')
        return raw

    def _stop_driver(self):
        process = self.process
        if process is not None and process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)

    def _stop_resource(self, resource):
        with self._cleanup_lock:
            return self._stop_owned_resource(resource)

    def _stop_owned_resource(self, resource):
        try:
            ids = self._owned_ids(resource)
            if not ids:
                if resource['container_id'] is not None:
                    existing = self.cli.metadata(['ps', '-a', '--no-trunc', '--filter',
                                                  'id=' + resource['container_id'], '--format', '{{.ID}}']).decode().splitlines()
                    if existing:
                        raise StateConflict('recorded container exists with mismatched ownership; cleanup refused')
                if self.resources.get(resource['id'])['state'] != 'removed':
                    self.resources.update(resource, 'removed', event_type='resource.released')
                return
            if resource['container_id'] is None:
                tentative = {**resource, 'container_id': ids[0]}
                self._inspect_owned(tentative)
                resource = self.resources.update(resource, 'created', container_id=ids[0], event_type='resource.created')
            elif resource['container_id'] != ids[0]:
                raise StateConflict('owned resource ID changed; cleanup refused')
            info = self._inspect_owned(resource)
            if info.get('State', {}).get('Running'):
                try:
                    self.cli.metadata(['kill', '--signal', 'KILL', resource['container_id']])
                except ExecutionUnavailable:
                    # A natural exit may race kill. Only a fresh owned observation
                    # can confirm it; daemon errors never count as a stopped resource.
                    if self._inspect_owned(resource).get('State', {}).get('Running'):
                        raise
                info = self._inspect_owned(resource)
            if info.get('State', {}).get('Running') is not False:
                raise ExecutionUnavailable('owned_container_stop_not_confirmed')
            self.last_inspection = selected_inspection(info)
            self.resources.update(resource, 'stopped', inspection=self.last_inspection, event_type='execution.finished')
            self.cli.metadata(['rm', resource['container_id']])
            if self._owned_ids(resource):
                raise ExecutionUnavailable('owned_container_removal_not_confirmed')
            self.resources.update(resource, 'removed', event_type='resource.released')
        finally:
            self._stop_driver()

    def _wait(self, timeout):
        deadline = time.monotonic() + timeout
        last_heartbeat = time.monotonic()
        while True:
            task = self.store.get(self.lease.task_id)
            if task['cancel_requested']:
                raise _Cancelled
            if task['state'] != ('verifying' if self.kind == 'verification' else 'running'):
                raise StateConflict('task stopped during container execution')
            if time.monotonic() >= deadline:
                raise TimeoutError
            if self.task_deadline is not None and time.time() >= self.task_deadline:
                raise TimeoutError
            if time.monotonic() - last_heartbeat >= 5:
                self.store.heartbeat(self.lease, ttl=min(3600, max(30, self.profile.command_timeout + 30)))
                last_heartbeat = time.monotonic()
            try:
                assert self.process is not None
                return self.process.wait(timeout=min(0.1, max(0.001, deadline - time.monotonic())))
            except subprocess.TimeoutExpired:
                continue

    def _artifact_refs(self, action_id):
        with self.store.database.transaction() as connection:
            rows = connection.execute('SELECT * FROM artifacts WHERE task_id=? AND action_id=? ORDER BY created_at,id',
                                      (self.lease.task_id, action_id)).fetchall()
        return tuple(ArtifactRef(row['id'], row['relative_path'], row['sha256'], row['media_type'], row['bytes'], bool(row['complete'])) for row in rows)

    def invoke(self, name, identity, arguments):
        if name not in FILE_OPERATIONS | {'run_command'}:
            raise PolicyDenied('unsupported_docker_operation')
        if canonical_json(self.store.events.redactor.sanitize(arguments)) != canonical_json(arguments):
            raise PolicyDenied('known_credential_in_execution_arguments')
        if not self.started:
            self.start()
        if self.kind == 'verification' and name != 'run_command':
            raise PolicyDenied('verification_backend_is_readonly')
        self.store.validate_lease(self.lease)
        self.last_inspection = None
        self.last_capture = None
        timeout = self.profile.command_timeout
        if self.task_deadline is not None:
            timeout = min(timeout, self.task_deadline - time.time())
        fields = {key: identity[key] for key in ('task_id', 'action_id', 'tool_call_id')}
        started = time.monotonic()
        if timeout <= 0:
            return ToolResult(tool_name=name, **fields, status=ToolStatus.TIMEOUT, error_code=ToolErrorCode.EXECUTION_TIMEOUT,
                              summary='task_deadline_before_container_execution')
        write_target = arguments['file_path'] if name in {'write_file', 'edit_file'} else None
        plan = MountPlan.prepare(self.handle, redactor=self.store.events.redactor, write_target=write_target)
        try:
            scope = json.loads(identity['operation_scope'])
            if (digest(identity['operation_scope'].encode()) != identity['operation_hash'] or scope['task_id'] != self.lease.task_id
                    or scope['input_hash'] != self.spec.input_hash or scope['tool'] != name
                    or scope['args_hash'] != digest(canonical_json(arguments).encode())
                    or name == 'run_command' and scope['preconditions']['.']['sha256'] != plan.candidate_hash):
                raise ValueError
        except (ValueError, TypeError, KeyError):
            raise PolicyDenied('authorized_operation_snapshot_changed') from None
        command = self.resolve_command(arguments['command_id']) if name == 'run_command' else None
        operation = {'tool_name': name, 'args_hash': digest(canonical_json(arguments).encode()), 'input_hash': self.spec.input_hash,
                     'candidate_hash': plan.candidate_hash, 'read_only': name in {'read_file', 'glob', 'grep'},
                     'command_id': arguments.get('command_id'), 'paths': [arguments['file_path']] if 'file_path' in arguments else []}
        operation['operation_scope'] = identity['operation_scope']
        if self.kind == 'verification':
            operation['verification_profile_hash'] = self.verification_profile.sha256
            if identity.get('verification_phase') not in {'baseline', 'candidate'}:
                raise PolicyDenied('frozen_verification_phase_required')
            for key in ('verification_phase', 'patch_hash', 'original_candidate_hash', 'verification_workspace_id'):
                operation[key] = identity[key]
        resource = self.resources.plan(identity, self.profile.sha256, operation, verification=self.kind == 'verification')
        self.current = resource
        writer = None
        writer_errors = []
        captured = None
        protocol = None
        try:
            cid = self.cli.metadata(self.create_argv(plan, resource, command=command)).decode().strip()
            if not CID.fullmatch(cid):
                raise ExecutionUnavailable('container_creation_identity_invalid')
            tentative = {**resource, 'container_id': cid}
            info = self._inspect_owned(tentative)
            self._validate_limits(info, command)
            resource = self.resources.update(resource, 'created', container_id=cid, event_type='resource.created')
            self.current = resource
            self.resources.update(resource, 'created', event_type='execution.start_requested')
            if self.store.get(self.lease.task_id)['cancel_requested']:
                raise _Cancelled
            if self.task_deadline is not None and time.time() >= self.task_deadline:
                raise TimeoutError
            self.store.heartbeat(self.lease, ttl=min(3600, max(30, self.profile.command_timeout + 30)))
            self.process = subprocess.Popen(self.cli.argv(['start', '-a', *(['-i'] if command is None else []), cid]),
                                            env=self.cli.env, stdin=subprocess.PIPE if command is None else subprocess.DEVNULL,
                                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, close_fds=True,
                                            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0) if os.name == 'nt' else 0)
            observed = self._inspect_owned(resource)
            if observed.get('State', {}).get('StartedAt', '').startswith('0001-'):
                # Attach may be scheduled slightly after the CLI process is created.
                for _ in range(50):
                    if self.process.poll() is not None:
                        break
                    time.sleep(0.02)
                    observed = self._inspect_owned(resource)
                    if not observed.get('State', {}).get('StartedAt', '').startswith('0001-'):
                        break
            if not observed.get('State', {}).get('StartedAt', '').startswith('0001-'):
                self.resources.update(resource, 'running' if observed.get('State', {}).get('Running') else 'stopped',
                                      inspection=selected_inspection(observed), event_type='execution.started')
            if command is None:
                placeholder = any(not overlay.directory and overlay.virtual_path == write_target and write_target not in plan.before for overlay in plan.overlays)
                request = {'schema_version': 1, **fields, 'input_hash': self.spec.input_hash, 'tool_name': name,
                           'arguments': arguments, 'scope': {key: list(getattr(self.spec, key)) for key in
                                                           ('allowed_write_files', 'allowed_write_dirs', 'protected_paths')},
                           'expected_sha256': identity.get('expected_sha256'), 'created_placeholder': placeholder}
                raw = canonical_json(request).encode()
                if len(raw) > MAX_PROTOCOL_BYTES:
                    raise ExecutionUnavailable('worker_request_exceeds_limit')
                input_pipe = self.process.stdin
                assert input_pipe is not None
                def send():
                    try:
                        if input_pipe.write(raw) != len(raw):
                            raise OSError('short worker protocol input')
                    except OSError:
                        writer_errors.append('worker_input_failed')
                    finally:
                        try:
                            input_pipe.close()
                        except OSError:
                            writer_errors.append('worker_input_close_failed')
                writer = threading.Thread(target=send, daemon=True, name='mendtrace-worker-input')
                writer.start()
                protocol = _ProtocolCapture(self.artifacts, self.process.stdout)
            if self.task_deadline is not None:
                timeout = max(0.001, min(timeout, self.task_deadline - time.time()))
            captured = capture_streams(protocol or self.artifacts, task_id=self.lease.task_id, action_id=identity['action_id'],
                                        stdout=self.process.stdout, stderr=self.process.stderr, wait=self._wait,
                                        stop=lambda: self._stop_resource(resource), timeout=timeout, limits=CaptureLimits())
            self.last_capture = captured
            if captured.timed_out:
                self.store.events.emit(Event(self.lease.task_id, 'execution.timed_out', {'resource_id': resource['id']},
                                             action_id=identity['action_id']))
                return ToolResult(tool_name=name, **fields, status=ToolStatus.TIMEOUT, error_code=ToolErrorCode.EXECUTION_TIMEOUT,
                                  summary='container_execution_timed_out', artifact_refs=self._artifact_refs(identity['action_id']))
            info = self._inspect_owned(resource)
            self.last_inspection = selected_inspection(info)
            if (self.last_inspection['running'] is not False or self.last_inspection['error_present']
                    or not self.last_inspection['started_at'] or self.last_inspection['started_at'].startswith('0001-')
                    or captured.exit_code != self.last_inspection['exit_code']):
                raise ExecutionUnavailable('container_execution_or_attachment_unconfirmed')
            if self.last_inspection['oom_killed']:
                return ToolResult(tool_name=name, **fields, status=ToolStatus.ERROR, error_code=ToolErrorCode.INTERNAL_ERROR,
                                  summary='container_oom_killed', exit_code=self.last_inspection['exit_code'],
                                  artifact_refs=self._artifact_refs(identity['action_id']))
            if command is None:
                assert protocol is not None
                if writer is not None:
                    writer.join(timeout=1)
                if writer_errors or writer is not None and writer.is_alive() or protocol.overflow or self.last_inspection['exit_code'] != 0:
                    raise ExecutionUnavailable('worker_protocol_exchange_failed')
                try:
                    frame = json.loads(bytes(protocol.data), object_pairs_hook=_unique_object)
                    result = ToolResult.from_dict(frame['result'])
                    if (set(frame) != {'schema_version', 'worker_protocol', 'input_hash', 'result', 'before_sha256', 'after_sha256'}
                            or type(frame['schema_version']) is not int or frame['schema_version'] != 1
                            or type(frame['worker_protocol']) is not int or frame['worker_protocol'] != 1 or frame['input_hash'] != self.spec.input_hash
                            or any(getattr(result, key) != value for key, value in fields.items()) or result.tool_name != name or result.artifact_refs):
                        raise ValueError
                except (ValueError, TypeError, KeyError):
                    raise ExecutionUnavailable('worker_result_identity_or_protocol_invalid') from None
                if captured.stderr.ref is None or not captured.stderr.ref.complete:
                    raise EvidenceError('worker stderr evidence incomplete')
                if result.status == ToolStatus.OK:
                    if write_target is not None:
                        output = plan.resulting_files().get(write_target)
                        if (output is None or frame['before_sha256'] != identity.get('expected_sha256')
                                or frame['after_sha256'] != digest(output.read_bytes())):
                            raise ExecutionUnavailable('worker_write_hash_not_confirmed')
                    # Filesystem promotion is a short control-plane operation.
                    # Fence it together with ownership/cancellation observation:
                    # a late worker cannot publish after recovery or cancellation.
                    with self.store.database.transaction() as connection:
                        self.store._lease(connection, self.lease.task_id, self.lease)
                        task = self.store._get(connection, self.lease.task_id)
                        if task['cancel_requested']:
                            raise _Cancelled
                        if task['state'] != 'running':
                            raise StateConflict('task stopped before candidate promotion')
                        plan.promote(target_path=write_target, readonly=write_target is None)
                summary_capture = self.artifacts.capture_output(io.BytesIO(result.summary.encode()), task_id=self.lease.task_id,
                                                                action_id=identity['action_id'], media_type='text/plain')
                refs = self._artifact_refs(identity['action_id'])
                if summary_capture.ref is None or not summary_capture.ref.complete:
                    raise EvidenceError('worker result evidence incomplete')
                return replace(result, artifact_refs=refs, stdout_preview=summary_capture.preview,
                               stderr_preview=captured.stderr.preview, truncated=result.truncated or summary_capture.preview_truncated,
                               captured_bytes=sum(ref.bytes for ref in refs), duration_ms=(time.monotonic() - started) * 1000)
            plan.promote(readonly=True)
            exit_code = self.last_inspection['exit_code']
            if type(exit_code) is not int or not captured.evidence_complete:
                raise EvidenceError('command output capture incomplete')
            return ToolResult(tool_name=name, **fields, status=ToolStatus.OK if exit_code == 0 else ToolStatus.ERROR,
                              error_code=None if exit_code == 0 else ToolErrorCode.OPERATION_FAILED, exit_code=exit_code,
                              summary='registered_command_finished', stdout_preview=captured.stdout.preview, stderr_preview=captured.stderr.preview,
                              artifact_refs=self._artifact_refs(identity['action_id']),
                              truncated=captured.stdout.preview_truncated or captured.stderr.preview_truncated,
                              captured_bytes=captured.stdout.ref.bytes + captured.stderr.ref.bytes,
                              observed_bytes=captured.stdout.observed_bytes + captured.stderr.observed_bytes,
                              duration_ms=(time.monotonic() - started) * 1000)
        except TimeoutError:
            self.store.events.emit(Event(self.lease.task_id, 'execution.timed_out', {'resource_id': resource['id']},
                                         action_id=identity['action_id']))
            return ToolResult(tool_name=name, **fields, status=ToolStatus.TIMEOUT, error_code=ToolErrorCode.EXECUTION_TIMEOUT,
                              summary='task_deadline_during_container_setup', artifact_refs=self._artifact_refs(identity['action_id']))
        except (_Cancelled, KeyboardInterrupt):
            self.store.request_cancel(self.lease.task_id)
            self.store.events.emit(Event(self.lease.task_id, 'execution.cancelled', {'resource_id': resource['id']},
                                         action_id=identity['action_id']))
            return ToolResult(tool_name=name, **fields, status=ToolStatus.CANCELLED, error_code=ToolErrorCode.CANCELLED,
                              summary='persistent_cancellation_requested', artifact_refs=self._artifact_refs(identity['action_id']))
        finally:
            try:
                self._stop_resource(resource)
            finally:
                if writer is not None:
                    writer.join(timeout=2)
                if self.process is not None:
                    for stream in (self.process.stdout, self.process.stderr):
                        if stream is not None:
                            stream.close()
                    if self.process.stdin is not None and (writer is None or not writer.is_alive()):
                        self.process.stdin.close()
                self.current = self.process = None

    def inspect(self):
        return self.resources.all()

    def cancel(self):
        self.store.request_cancel(self.lease.task_id)
        if self.current is not None:
            self._stop_resource(self.current)

    def close(self):
        if self.current is not None:
            self._stop_resource(self.current)
