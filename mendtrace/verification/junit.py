"""Bounded JUnit parsing with exact IDs and independently checked suite counts."""
import xml.etree.ElementTree as ET

from .contracts import TestOutcome

MAX_JUNIT_BYTES = 512 * 1024


def parse_junit(raw):
    if (not isinstance(raw, bytes) or len(raw) > MAX_JUNIT_BYTES
            or b'<!DOCTYPE' in raw.upper() or b'<!ENTITY' in raw.upper()):
        raise ValueError('bounded JUnit without DTD/entities required')
    try:
        root = ET.fromstring(raw)
    except ET.ParseError:
        raise ValueError('invalid JUnit XML') from None
    suites = [root] if root.tag == 'testsuite' else list(root) if root.tag == 'testsuites' else []
    if not suites or any(suite.tag != 'testsuite' or suite.findall('testsuite') for suite in suites):
        raise ValueError('flat JUnit suite layout required')
    if sum(1 for _ in root.iter()) > 16000:
        raise ValueError('JUnit element limit exceeded')
    result = []
    for suite in suites:
        cases = suite.findall('testcase')
        counts = {'tests': len(cases), 'failures': 0, 'errors': 0, 'skipped': 0}
        for case in cases:
            ids = [prop.get('value') for prop in case.findall('./properties/property') if prop.get('name') == 'mendtrace_case_id']
            if len(ids) != 1:
                raise ValueError('exactly one trusted case ID property required')
            states = [child for child in case if child.tag in {'failure', 'error', 'skipped'}]
            if len(states) > 1:
                raise ValueError('multiple JUnit outcomes for one test')
            outcome = 'passed'
            if states:
                state = states[0]
                key, outcome = {'failure': ('failures', 'failed'), 'error': ('errors', 'error'),
                                'skipped': ('skipped', 'xfailed' if state.get('type') == 'pytest.xfail' else 'skipped')}[state.tag]
                counts[key] += 1
            result.append(TestOutcome(ids[0], outcome))
            if len(result) > 1000:
                raise ValueError('JUnit case limit exceeded')
        for key, count in counts.items():
            if suite.get(key) != str(count):
                raise ValueError('JUnit suite summary disagrees with test outcomes')
    if not result or len({item.case_id for item in result}) != len(result):
        raise ValueError('nonempty unique JUnit cases required')
    return tuple(result)
