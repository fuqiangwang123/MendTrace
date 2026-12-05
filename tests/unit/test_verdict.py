"""Model completion text and exit zero cannot substitute for independent evidence."""
from dataclasses import replace

import pytest

from mendtrace.execution.profiles import ExecutionProfile
from mendtrace.verification.contracts import TestOutcome, VerificationAsset, VerificationProfile, judge_verdict


def profile():
    return VerificationProfile('verify', ExecutionProfile('verify', 'sha256:' + 'a' * 64),
                               (VerificationAsset('tests/test_app.py', 'b' * 64),),
                               ('tests/test_app.py::test_bug', 'tests/test_app.py::test_regression'),
                               ('tests/test_app.py::test_bug',), 'c' * 64, 'd' * 64)


def facts(item=None, **changes):
    item = item or profile()
    return dict(phase='candidate', exit_code=0, collected_ids=item.case_ids,
                outcomes=tuple(TestOutcome(case, 'passed') for case in item.case_ids),
                integrity=True, evidence_complete=True, image_id=item.execution.image_id,
                runner_hash=item.runner_hash, config_hash=item.config_hash, patch_hash='e' * 64, **changes)


def test_exact_success_requires_all_facts_and_baseline_reproduces_expected_failure():
    item = profile()
    assert judge_verdict(item, **facts(item)) == ('verified', 'all_frozen_cases_passed')
    inputs = facts(item)
    inputs.update(phase='baseline', exit_code=1, patch_hash=None,
                  outcomes=(TestOutcome(item.case_ids[0], 'failed'), TestOutcome(item.case_ids[1], 'passed')))
    assert judge_verdict(item, **inputs) == ('reproduced', 'expected_baseline_failures')
    inputs.update(outcomes=tuple(TestOutcome(case, 'passed') for case in item.case_ids), exit_code=0)
    assert judge_verdict(item, **inputs)[0] == 'blocked'


@pytest.mark.parametrize('changes', [
    {'exit_code': 1}, {'exit_code': None}, {'exit_code': False}, {'collected_ids': ()},
    {'collected_ids': ('tests/test_app.py::test_bug',)}, {'integrity': False}, {'evidence_complete': False},
    {'runner_hash': 'f' * 64}, {'config_hash': 'f' * 64}, {'image_id': 'sha256:' + 'f' * 64}, {'patch_hash': None},
    {'outcomes': ()}, {'outcomes': (TestOutcome('tests/test_app.py::test_bug', 'passed'),) * 2},
    {'collected_ids': ({'invalid': 'unhashable'},)},
])
def test_missing_or_inconsistent_evidence_never_verifies(changes):
    inputs = facts()
    inputs.update(changes)
    assert judge_verdict(profile(), **inputs)[0] != 'verified'


@pytest.mark.parametrize('outcome', ['skipped', 'xfailed', 'xpassed', 'error'])
def test_skips_xfails_and_errors_cannot_be_success(outcome):
    item = profile()
    inputs = facts(item)
    inputs['outcomes'] = (TestOutcome(item.case_ids[0], outcome), TestOutcome(item.case_ids[1], 'passed'))
    assert judge_verdict(item, **inputs)[0] == 'blocked'


def test_wrong_patch_is_failure_and_persistent_cancel_wins():
    item = profile()
    inputs = facts(item)
    inputs.update(exit_code=1, outcomes=(TestOutcome(item.case_ids[0], 'failed'), TestOutcome(item.case_ids[1], 'passed')))
    assert judge_verdict(item, **inputs)[0] == 'failed'
    inputs['cancelled'] = True
    assert judge_verdict(item, **inputs)[0] == 'cancelled'


@pytest.mark.parametrize('changes', [{'case_ids': ()}, {'baseline_failed': ()}, {'case_ids': ('../escape::test_x',)},
                                     {'case_ids': profile().case_ids * 2}, {'runner_hash': 'bad'},
                                     {'id': 'other'}, {'assets': ()}])
def test_profile_cannot_relax_frozen_test_contract(changes):
    with pytest.raises(ValueError):
        replace(profile(), **changes)
