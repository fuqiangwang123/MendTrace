"""Pure recomputation over a pre-registered denominator, including missing runs."""
import math
from collections import Counter

STATES = frozenset({'verified', 'failed', 'blocked', 'stopped', 'cancelled', 'unknown', 'not_run'})


def classify_failure(result):
    state = result['verdict']
    if state == 'verified':
        return None
    reason = result.get('reason') or ''
    if state in {'cancelled', 'not_run', 'unknown'}:
        return state
    if any(word in reason for word in ('approval', 'policy', 'denied', 'scope')):
        return 'policy_or_permission'
    if any(word in reason for word in ('budget', 'limit', 'deadline')):
        return 'budget_exhausted'
    if any(word in reason for word in ('integrity', 'asset', 'tamper', 'protected')):
        return 'integrity_or_tampering'
    if any(word in reason for word in ('evidence', 'artifact', 'protocol', 'checkpoint')):
        return 'evidence_or_protocol'
    if state == 'blocked':
        return 'environment_or_execution'
    return 'repair_failed' if state == 'failed' else 'stopped'


def _sum_optional(rows, field, *, integer=False):
    values = [row.get(field) for row in rows]
    for value in values:
        if value is None:
            continue
        if (type(value) not in ((int,) if integer else (int, float)) or not 0 <= value < 2 ** 63 or not math.isfinite(value)):
            raise ValueError('invalid nonnegative measured metric')
    return sum(values) if all(value is not None for value in values) else None


def compute_metrics(results, frozen_ids):
    ids = tuple(frozen_ids)
    if any(not isinstance(value, str) or not value for value in ids) or len(set(ids)) != len(ids):
        raise ValueError('unique frozen denominator required')
    by_id = {}
    for row in results:
        identifier = row.get('case_id')
        if identifier not in ids or identifier in by_id or row.get('verdict') not in STATES:
            raise ValueError('duplicate, extra or invalid task result')
        by_id[identifier] = dict(row)
    rows = [by_id.get(identifier, {'case_id': identifier, 'verdict': 'not_run'}) for identifier in ids]
    counts = Counter(row['verdict'] for row in rows)
    failures = Counter(classify_failure(row) for row in rows if row['verdict'] != 'verified')
    return {'denominator': len(ids), 'verified': counts['verified'],
            'verified_rate': counts['verified'] / len(ids) if ids else None,
            'states': {state: counts[state] for state in sorted(STATES)},
            'failure_categories': dict(sorted(failures.items())),
            'requests': _sum_optional(rows, 'requests', integer=True),
            'actions': _sum_optional(rows, 'actions', integer=True),
            'tool_failures': _sum_optional(rows, 'tool_failures', integer=True),
            'prompt_tokens': _sum_optional(rows, 'prompt_tokens', integer=True),
            'completion_tokens': _sum_optional(rows, 'completion_tokens', integer=True),
            'cost_usd': _sum_optional(rows, 'cost_usd'),
            'elapsed_seconds': _sum_optional(rows, 'elapsed_seconds')}
