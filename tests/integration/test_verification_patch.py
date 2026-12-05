"""Only independently reconstructed and verified patches may commit verified."""
import pytest

from mendtrace.evidence.artifacts import EvidenceError
from mendtrace.verification.verifier import Verifier
from tests.integration.test_verification_baseline import frozen_profile


def verifier_for(repair_input, cli, image):
    _, _, handle, store, lease, tests = repair_input
    return Verifier(store, handle, lease, frozen_profile(image, tests), cli=cli)


def test_real_empty_wrong_and_standard_patch_have_distinct_verdicts(repair_input, docker_cli, docker_image):
    source, spec, handle, store, _, original_tests = repair_input
    verifier = verifier_for(repair_input, docker_cli, docker_image)
    assert verifier.run_baseline()['verdict'] == 'reproduced'
    with pytest.raises(ValueError, match='empty'):
        verifier.verify_patch()
    (handle.checkout / 'src/app.py').write_bytes(b'def add(a, b):\n    return a * b\n')
    wrong = verifier.verify_patch()
    assert wrong['verdict'] == 'failed' and store.get(spec.task_id)['state'] == 'running'
    (handle.checkout / 'src/app.py').write_bytes(b'def add(a, b):\n    return a + b\n')
    correct = verifier.verify_patch()
    assert correct['verdict'] == 'verified' and store.get(spec.task_id)['state'] == 'verified'
    assert correct['patch_hash'] != wrong['patch_hash'] and correct['patch_artifact']['sha256'] == correct['patch_hash']
    assert correct['verification_workspace_id'] != wrong['verification_workspace_id']
    assert {row['outcome'] for row in correct['outcomes']} == {'passed'}
    assert (source / 'src/app.py').read_bytes() == b'def add(a, b):\n    return a - b\n'
    assert (source / 'tests/test_app.py').read_bytes() == original_tests


def test_real_new_allowed_source_file_reconstructs_without_candidate_cache(repair_input, docker_cli, docker_image):
    _, spec, handle, store, _, _ = repair_input
    verifier = verifier_for(repair_input, docker_cli, docker_image)
    assert verifier.run_baseline()['verdict'] == 'reproduced'
    (handle.checkout / 'src/app.py').write_bytes(b'from .new import add\n')
    (handle.checkout / 'src/new.py').write_bytes(b'def add(a, b):\n    return a + b\n')
    result = verifier.verify_patch()
    assert result['verdict'] == 'verified' and store.get(spec.task_id)['state'] == 'verified'
    assert (verifier.last_workspace.checkout / 'src/new.py').read_bytes() == (handle.checkout / 'src/new.py').read_bytes()


def test_real_concurrent_user_edit_is_retained_and_cannot_be_verified(repair_input, docker_cli, docker_image, monkeypatch):
    _, spec, handle, store, _, _ = repair_input
    verifier = verifier_for(repair_input, docker_cli, docker_image)
    assert verifier.run_baseline()['verdict'] == 'reproduced'
    (handle.checkout / 'src/app.py').write_bytes(b'def add(a, b):\n    return a + b\n')
    persist = verifier._persist
    def concurrent(result, version):
        (handle.checkout / 'src/app.py').write_bytes(b'user edit retained\n')
        return persist(result, version)
    monkeypatch.setattr(verifier, '_persist', concurrent)
    result = verifier.verify_patch()
    assert result['verdict'] == 'blocked' and store.get(spec.task_id)['state'] == 'blocked'
    assert (handle.checkout / 'src/app.py').read_bytes() == b'user edit retained\n'


def test_real_corrupt_baseline_evidence_is_rejected_before_new_execution(repair_input, docker_cli, docker_image):
    _, spec, handle, store, _, _ = repair_input
    verifier = verifier_for(repair_input, docker_cli, docker_image)
    baseline = verifier.run_baseline()
    ref = baseline['artifact_refs'][0]
    (verifier.artifacts.root / ref['relative_path']).write_bytes(b'corrupt evidence')
    (handle.checkout / 'src/app.py').write_bytes(b'def add(a, b):\n    return a + b\n')
    with pytest.raises(EvidenceError, match='hash mismatch'):
        verifier.verify_patch()
    assert store.get(spec.task_id)['state'] == 'running'
    assert len(verifier.last_backend.inspect()) == 1
