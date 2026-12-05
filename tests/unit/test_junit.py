"""JUnit IDs and suite summaries must agree, independent of model prose."""
import pytest

from mendtrace.verification.junit import parse_junit


def xml(body='', *, tests='1', failures='0', case='tests/test_app.py::test_bug'):
    return (f'<testsuites><testsuite tests="{tests}" failures="{failures}" errors="0" skipped="0">'
            f'<testcase name="test_bug"><properties><property name="mendtrace_case_id" value="{case}"/></properties>'
            f'{body}</testcase></testsuite></testsuites>').encode()


def test_pass_and_failure_require_actual_case_properties_and_summary():
    assert parse_junit(xml())[0].outcome == 'passed'
    assert parse_junit(xml('<failure/>', failures='1'))[0].outcome == 'failed'


@pytest.mark.parametrize('raw', [b'not XML', b'<testsuites/>', xml(tests='0'), xml('<failure/>'),
                               xml('<failure/><error/>'), xml(case='../escape::test_bug'),
                               b'<!DOCTYPE x [<!ENTITY a "value">]><testsuite/>',
                               xml().replace(b'mendtrace_case_id', b'forged_id'), b'x' * (512 * 1024 + 1)])
def test_corrupt_empty_forged_or_oversized_results_rejected(raw):
    with pytest.raises(ValueError):
        parse_junit(raw)


@pytest.mark.parametrize('raw', [
    ('<?xml version="1.0" encoding="utf-16"?><!DOCTYPE x [<!ENTITY a "value">]><testsuite/>').encode('utf-16'),
    b'<?xml version="1.0" encoding="ISO-8859-1"?><testsuite/>',
    xml().replace(b'<testsuites>', b'<testsuites tests="0">'),
    xml().replace(b'</properties>', b'<property name="mendtrace_case_id" value="tests/test_app.py::test_bug"/></properties>'),
])
def test_encoding_bypass_aggregate_lies_and_duplicate_properties_rejected(raw):
    with pytest.raises(ValueError):
        parse_junit(raw)
