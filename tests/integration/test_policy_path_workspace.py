"""Path mapping over an actual owned Git worktree; no backend execution."""
import pytest

from mendtrace.policy.paths import PathMapper, PolicyDenied
from mendtrace.tasks.spec import digest


def test_mapper_uses_owned_worktree_without_mutating_source(owned_workspace):
    source, spec, handle = owned_workspace
    mapper = PathMapper(handle, spec)
    baseline = (source / 'src/app.py').read_bytes()
    assert mapper.resolve('src/app.py').read_bytes() == baseline
    assert mapper.precondition('src/app.py')['sha256'] == digest(baseline)
    with pytest.raises(PolicyDenied):
        mapper.resolve('.git', write=True)
    with pytest.raises(PolicyDenied):
        mapper.resolve('tests/test_app.py', write=True)
    assert (source / 'src/app.py').read_bytes() == baseline
