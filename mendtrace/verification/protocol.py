"""Finite, strict runner frames. Failures expose fixed codes, not target output."""
import json

from ..tasks.spec import _unique_object, canonical_json
from .contracts import TestOutcome, case_path
from .junit import parse_junit


class VerificationProtocolError(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def parse_runner_output(raw, profile):
    try:
        if not isinstance(raw, bytes) or len(raw) > 1024 * 1024 or b'\0' in raw:
            raise ValueError
        frame = json.loads(raw.decode('utf-8'), object_pairs_hook=_unique_object)
        canonical_json(frame)
        if (not isinstance(frame, dict) or set(frame) != {'schema_version', 'profile_hash', 'runner_hash', 'config_hash',
                                                        'collected_ids', 'reported_outcomes', 'junit', 'pytest_exit_code',
                                                        'integrity', 'log', 'log_complete'}
                or type(frame['schema_version']) is not int or frame['schema_version'] != 1
                or frame['profile_hash'] != profile.sha256 or frame['runner_hash'] != profile.runner_hash
                or frame['config_hash'] != profile.config_hash or frame['integrity'] is not True
                or frame['log_complete'] is not True or not isinstance(frame['log'], str)
                or len(frame['log'].encode()) > 65536 or type(frame['pytest_exit_code']) is not int
                or frame['pytest_exit_code'] not in range(6) or not isinstance(frame['junit'], str)
                or not isinstance(frame['collected_ids'], list) or len(frame['collected_ids']) > 1000
                or not isinstance(frame['reported_outcomes'], list) or len(frame['reported_outcomes']) > 1000):
            raise ValueError
        for case in frame['collected_ids']:
            case_path(case)
        if not frame['collected_ids']:
            raise VerificationProtocolError('zero_test_collection' if frame['pytest_exit_code'] in {0, 5} else 'pytest_collection_or_infrastructure_failed')
        if len(set(frame['collected_ids'])) != len(frame['collected_ids']):
            raise VerificationProtocolError('duplicate_collected_case')
        try:
            outcomes = parse_junit(frame['junit'].encode())
        except ValueError:
            raise VerificationProtocolError('invalid_junit') from None
        reported = tuple(TestOutcome(**item) for item in frame['reported_outcomes'])
        if sorted((item.case_id, item.outcome) for item in outcomes) != sorted((item.case_id, item.outcome) for item in reported):
            raise VerificationProtocolError('junit_outcomes_disagree')
        return frame, outcomes
    except VerificationProtocolError:
        raise
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
        raise VerificationProtocolError('invalid_runner_frame') from None
