"""Strict independently parsed runner facts; malformed success output never passes."""
import json
import xml.etree.ElementTree as ET

import pytest

from mendtrace.verification.protocol import VerificationProtocolError, parse_runner_output
from tests.unit.test_verdict import profile


def output():
    item = profile()
    root = ET.Element('testsuites')
    suite = ET.SubElement(root, 'testsuite', tests='2', failures='0', errors='0', skipped='0')
    for case in item.case_ids:
        node = ET.SubElement(suite, 'testcase', name=case.split('::')[-1])
        props = ET.SubElement(node, 'properties')
        ET.SubElement(props, 'property', name='mendtrace_case_id', value=case)
    return {'schema_version': 1, 'profile_hash': item.sha256, 'runner_hash': item.runner_hash, 'config_hash': item.config_hash,
            'collected_ids': list(item.case_ids), 'reported_outcomes': [{'case_id': case, 'outcome': 'passed'} for case in item.case_ids],
            'junit': ET.tostring(root, encoding='unicode'), 'pytest_exit_code': 0, 'integrity': True, 'log': '', 'log_complete': True}


def test_exact_typed_frame_has_two_matching_junit_outcomes():
    frame, outcomes = parse_runner_output(json.dumps(output()).encode(), profile())
    assert frame['pytest_exit_code'] == 0 and len(outcomes) == 2 and all(item.outcome == 'passed' for item in outcomes)


@pytest.mark.parametrize('field,value', [('schema_version', True), ('profile_hash', 'bad'), ('runner_hash', 'e' * 64),
                                       ('config_hash', 'e' * 64), ('integrity', False), ('log_complete', False),
                                       ('log', ['wrong type']), ('log', 'x' * 65537), ('collected_ids', [None]),
                                       ('pytest_exit_code', False), ('pytest_exit_code', float('nan')),
                                       ('junit', 'not XML'), ('reported_outcomes', []), ('extra', 'not allowed')])
def test_bad_field_or_identity_never_parses(field, value):
    frame = output()
    frame[field] = value
    with pytest.raises(VerificationProtocolError):
        parse_runner_output(json.dumps(frame).encode(), profile())


@pytest.mark.parametrize('raw', [b'{}', b'[]', b'not JSON', b'x' * (1024 * 1024 + 1),
                               b'{"schema_version":1,"schema_version":1}', b'\xff', ('[' * 1500 + '0' + ']' * 1500).encode()])
def test_bad_json_duplicate_fields_size_and_depth_rejected(raw):
    with pytest.raises(VerificationProtocolError):
        parse_runner_output(raw, profile())


def test_zero_collection_and_report_disagreement_are_explicit():
    frame = output()
    frame.update(collected_ids=[], reported_outcomes=[], pytest_exit_code=5)
    with pytest.raises(VerificationProtocolError) as error:
        parse_runner_output(json.dumps(frame).encode(), profile())
    assert error.value.code == 'zero_test_collection'
    frame = output()
    frame['reported_outcomes'][0]['outcome'] = 'failed'
    with pytest.raises(VerificationProtocolError) as error:
        parse_runner_output(json.dumps(frame).encode(), profile())
    assert error.value.code == 'junit_outcomes_disagree'
