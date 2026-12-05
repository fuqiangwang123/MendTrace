"""Reject private/staged credentials and broken links without excluding product fixtures."""
from scripts.check_engineering import boundary_error, inspect_tree


def test_public_boundary_rejects_private_records_and_runtime_state():
    for path in ('AGENTS.md', '.codex/config.toml', '.vscode/settings.json',
                 'docs/specs/contract.md', 'docs/development/tasks.md', '.local/state.json',
                 'scripts/development_guard.py', 'logs/session.sqlite', '.env', 'mendtrace/.local/session.json'):
        assert boundary_error(path), path
    for path in ('mendtrace/prompt.py', 'mendtrace/skills/models.py',
                 'tests/fixtures/indexing/mixed_python.txt', '.env.example'):
        assert boundary_error(path) is None, path


def test_links_resolve_against_public_snapshot_including_examples():
    files = {'README.md': b'[example](examples/demo.md)', 'examples/demo.md': b'[back](../README.md)'}
    assert inspect_tree(files) == ([], 2)
    assert inspect_tree({'README.md': b'[escape](../../README.md)'})[0]
    files['examples/demo.md'] = b'[private](../.local/report.md)'
    assert inspect_tree(files)[0]
    files['examples/demo.md'] = b'![image](missing.png)'
    assert inspect_tree(files)[0]


def test_staged_content_scan_reports_path_without_disclosing_secret():
    fake = 'ghp_' + 'a' * 36
    problems, _ = inspect_tree({'config.txt': fake.encode()})
    assert problems and 'config.txt' in problems[0] and fake not in problems[0]


def test_renaming_private_queue_does_not_bypass_content_guard():
    marker = b"<!-- development-" + b"queue -->"
    assert inspect_tree({"docs/renamed.md": marker})[0]
