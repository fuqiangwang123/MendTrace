"""Trusted image-only pytest entrypoint; target modules are never executed on host."""
import argparse
import contextlib
import io
import json
import os
import sys
import tempfile
from dataclasses import asdict
from pathlib import Path

from ..tasks.spec import _unique_object, canonical_json, digest
from .contracts import VerificationProfile, case_path
from .junit import MAX_JUNIT_BYTES

CONFIG = '[pytest]\naddopts =\njunit_family = xunit2\n'


def config_hash():
    return digest(CONFIG.encode())


def runner_hash():
    root = Path(__file__).parent
    return digest(canonical_json({name: digest((root / name).read_bytes()) for name in
                                  ('runner.py', 'junit.py', 'contracts.py')}).encode())


class BoundedLog(io.TextIOBase):
    def __init__(self, limit=65536):
        self.data, self.limit, self.overflow = bytearray(), limit, False
    def write(self, value):
        raw = value.encode('utf-8', errors='replace')
        available = self.limit - len(self.data)
        self.data.extend(raw[:available])
        self.overflow |= len(raw) > available
        return len(value)
    def text(self):
        return self.data.decode('utf-8', errors='ignore')
    def isatty(self):
        return False


def run(profile, root=Path('/workspace')):
    # Import trusted pytest BEFORE making target code importable. No repository
    # plugins, conftest or config are implicitly loaded in this first profile.
    import pytest

    class Observation:
        def __init__(self):
            self.collected, self.outcomes = [], {}
        def pytest_collection_finish(self, session):
            self.collected = [item.nodeid for item in session.items]
        @pytest.hookimpl(hookwrapper=True)
        def pytest_runtest_makereport(self, item, call):
            result = yield
            report = result.get_result()
            report.user_properties = [*report.user_properties, ('mendtrace_case_id', item.nodeid)]
            if report.when == 'call':
                self.outcomes[item.nodeid] = ('xfailed' if report.skipped else 'xpassed') if hasattr(report, 'wasxfail') else report.outcome
            elif report.failed or report.skipped:
                self.outcomes[item.nodeid] = 'error' if report.failed else 'skipped'

    if root != Path('/workspace') or Path.cwd() != root:
        raise ValueError('fixed container workdir required')
    integrity = all((root / asset.path).is_file() and not (root / asset.path).is_symlink()
                    and digest((root / asset.path).read_bytes()) == asset.sha256 for asset in profile.assets)
    if not integrity:
        raise ValueError('frozen verification assets differ')
    observer, log = Observation(), BoundedLog()
    with tempfile.TemporaryDirectory(prefix='mendtrace-verifier-', dir='/tmp') as temporary:
        folder = Path(temporary)
        config = folder / 'pytest.ini'
        config.write_text(CONFIG, encoding='utf-8')
        xml = folder / 'junit.xml'
        os.environ['PYTEST_DISABLE_PLUGIN_AUTOLOAD'] = '1'
        sys.path.insert(0, str(root))
        arguments = ['-q', '--no-header', '--noconftest', '--capture=sys', '-p', 'no:cacheprovider',
                     '-c', str(config), '--rootdir', str(root), '--junitxml', str(xml),
                     *sorted({case_path(case) for case in profile.case_ids})]
        with contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
            exit_code = int(pytest.main(arguments, plugins=[observer]))
        if not xml.is_file() or xml.stat().st_size > MAX_JUNIT_BYTES:
            raise ValueError('JUnit missing or exceeds limit')
        raw = xml.read_bytes()
        from .contracts import TestOutcome
        return {'schema_version': 1, 'profile_hash': profile.sha256, 'runner_hash': runner_hash(),
                'config_hash': config_hash(), 'collected_ids': observer.collected,
                'reported_outcomes': [asdict(TestOutcome(case, outcome)) for case, outcome in sorted(observer.outcomes.items())],
                'junit': raw.decode('utf-8'), 'pytest_exit_code': exit_code,
                'integrity': integrity, 'log': log.text(), 'log_complete': not log.overflow}


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--profile', required=True)
    args = parser.parse_args(argv)
    try:
        if args.profile != '/opt/mendtrace-control/profile.json':
            raise ValueError('fixed profile mount required')
        with Path(args.profile).open('rb') as stream:
            raw = stream.read(65537)
        if len(raw) > 65536:
            raise ValueError('verification profile exceeds limit')
        profile = VerificationProfile.from_dict(json.loads(raw, object_pairs_hook=_unique_object))
        result = run(profile)
        output = canonical_json(result)
        if len(output.encode()) > 1024 * 1024:
            raise ValueError('verification output exceeds bound')
        print(output)
        return 0
    except Exception:  # noqa: BLE001
        print('{"schema_version":1,"error":"trusted_runner_failed"}')
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
