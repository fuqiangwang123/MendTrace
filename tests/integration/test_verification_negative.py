"""Actual invalid baseline admission and fake-success attempts never verify."""
import pytest

from mendtrace.llm import LLMResponse, ToolCall
from mendtrace.tools.bash import BashTool
from tests.integration.conftest import make_repair_input
from tests.integration.test_repair_workflow import FIX, controller_for

TESTS = 'from src.app import add\n\ndef test_bug():\n    assert add(2, 3) == 5\n\ndef test_regression():\n    assert add(0, 0) == 0\n'


@pytest.mark.parametrize('mode', ['already_green', 'zero', 'skip', 'xfail', 'xpass', 'bad_regression', 'missing_dependency'])
def test_real_invalid_baseline_never_runs_the_model(tmp_path, docker_cli, docker_image, mode):
    tests, source = TESTS, None
    if mode in {'already_green', 'xpass'}:
        source = FIX
    if mode == 'zero':
        tests = 'not_a_test = 1\n'
    elif mode in {'skip', 'xfail', 'xpass'}:
        marker = 'skip' if mode == 'skip' else 'xfail'
        tests = 'import pytest\n' + tests.replace('def test_bug', f"@pytest.mark.{marker}(reason='synthetic fault')\ndef test_bug")
    elif mode == 'bad_regression':
        tests = tests.replace('add(0, 0) == 0', 'add(0, 0) == 1')
    elif mode == 'missing_dependency':
        tests = 'import synthetic_fixture_dependency_that_is_not_installed\n' + tests
    data = make_repair_input(tmp_path, tests_override=tests.encode(), source_override=source)
    controller, model = controller_for(data, docker_cli, docker_image, [LLMResponse(content='must never be called')])
    result = controller.run()
    assert result['state'] == 'blocked' and model.calls == 0 and result['budget']['requests'] == 0
    with controller.store.database.transaction() as connection:
        assert connection.execute("SELECT COUNT(*) FROM verifications WHERE verdict='verified'").fetchone()[0] == 0
    assert all(row['state'] == 'removed' for row in controller.verifier.last_backend.inspect())


def test_real_legacy_host_shell_is_not_reachable_from_controlled_agent(repair_input, docker_cli, docker_image, monkeypatch):
    monkeypatch.setattr(BashTool, 'execute_result', lambda *args, **kwargs: pytest.fail('host shell fallback'))
    controller, model = controller_for(repair_input, docker_cli, docker_image,
                                       [LLMResponse(tool_calls=[ToolCall('forbidden', 'bash', {'command': 'echo fake success'})]),
                                        LLMResponse(content='all tests passed')])
    assert controller.run()['state'] == 'failed' and model.calls == 2
    assert (controller.handle.checkout / 'src/app.py').read_bytes() == b'def add(a, b):\n    return a - b\n'
