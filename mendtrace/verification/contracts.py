"""Immutable verification inputs and an evidence-based verdict matrix."""
import re
from dataclasses import asdict, dataclass

from ..execution.profiles import ExecutionProfile, profile_from_dict
from ..tasks.spec import canonical_json, digest, identifier, relative_path

SHA256 = re.compile(r'[0-9a-f]{64}\Z')
OUTCOMES = frozenset({'passed', 'failed', 'error', 'skipped', 'xfailed', 'xpassed'})


def require_hash(value):
    if not isinstance(value, str) or not SHA256.fullmatch(value):
        raise ValueError('verification SHA256 required')


def case_path(value):
    if not isinstance(value, str) or len(value.encode()) > 512 or any(ord(c) < 32 for c in value):
        raise ValueError('bounded fixed case ID required')
    path, separator, node = value.partition('::')
    relative_path(path)
    if not path.endswith('.py') or not separator or not node:
        raise ValueError('fixed pytest node ID required')
    return path


@dataclass(frozen=True)
class VerificationAsset:
    path: str
    sha256: str

    def __post_init__(self):
        relative_path(self.path)
        require_hash(self.sha256)


@dataclass(frozen=True)
class TestOutcome:
    __test__ = False
    case_id: str
    outcome: str

    def __post_init__(self):
        case_path(self.case_id)
        if not isinstance(self.outcome, str) or self.outcome not in OUTCOMES:
            raise ValueError('known test outcome required')


@dataclass(frozen=True)
class VerificationProfile:
    id: str
    execution: ExecutionProfile
    assets: tuple[VerificationAsset, ...]
    case_ids: tuple[str, ...]
    baseline_failed: tuple[str, ...]
    runner_hash: str
    config_hash: str

    def __post_init__(self):
        identifier(self.id)
        if not isinstance(self.execution, ExecutionProfile) or self.execution.id != self.id or self.execution.commands:
            raise ValueError('matching trusted verification execution profile required')
        for name in ('assets', 'case_ids', 'baseline_failed'):
            value = getattr(self, name)
            if not isinstance(value, (tuple, list)) or not 1 <= len(value) <= 1000:
                raise ValueError('nonempty bounded frozen verification inputs required')
            object.__setattr__(self, name, tuple(value))
        for case in self.case_ids + self.baseline_failed:
            case_path(case)
        if (any(not isinstance(asset, VerificationAsset) for asset in self.assets)
                or len({asset.path for asset in self.assets}) != len(self.assets)
                or len(set(self.case_ids)) != len(self.case_ids)
                or len(set(self.baseline_failed)) != len(self.baseline_failed)
                or not set(self.baseline_failed) <= set(self.case_ids)
                or any(case_path(case) not in {asset.path for asset in self.assets} for case in self.case_ids)):
            raise ValueError('unique frozen test IDs and their assets required')
        require_hash(self.runner_hash)
        require_hash(self.config_hash)
        if len(self.json.encode()) > 65536:
            raise ValueError('frozen verification profile exceeds byte limit')

    @property
    def json(self):
        return canonical_json(asdict(self))

    @property
    def sha256(self):
        return digest(self.json.encode())

    @classmethod
    def from_dict(cls, value):
        values = dict(value)
        values['execution'] = profile_from_dict(values['execution'])
        values['assets'] = tuple(VerificationAsset(**asset) for asset in values['assets'])
        return cls(**values)


def judge_verdict(profile, *, phase, exit_code, collected_ids, outcomes, integrity, evidence_complete,
                  image_id, runner_hash, config_hash, patch_hash=None, cancelled=False):
    """No model text argument exists. The trusted verifier supplies every fact."""
    if not isinstance(phase, str) or phase not in {'baseline', 'candidate'}:
        raise ValueError('known verification phase required')
    if cancelled is True:
        return 'cancelled', 'persistent_cancellation_requested'
    if integrity is not True or evidence_complete is not True:
        return 'blocked', 'integrity_or_evidence_incomplete'
    if (image_id, runner_hash, config_hash) != (profile.execution.image_id, profile.runner_hash, profile.config_hash):
        return 'blocked', 'frozen_verifier_identity_changed'
    if (not isinstance(collected_ids, (list, tuple)) or any(not isinstance(case, str) for case in collected_ids)
            or len(collected_ids) != len(profile.case_ids) or set(collected_ids) != set(profile.case_ids)):
        return 'blocked', 'collected_case_set_changed'
    if (not isinstance(outcomes, (list, tuple)) or any(not isinstance(item, TestOutcome) for item in outcomes)
            or len(outcomes) != len(profile.case_ids) or {item.case_id for item in outcomes} != set(profile.case_ids)):
        return 'blocked', 'junit_case_set_changed'
    if any(item.outcome in {'skipped', 'xfailed', 'xpassed', 'error'} for item in outcomes):
        return 'blocked', 'unexpected_skip_xfail_or_error'
    failures = {item.case_id for item in outcomes if item.outcome == 'failed'}
    if type(exit_code) is not int or exit_code != (1 if failures else 0):
        return 'blocked', 'exit_code_and_outcomes_disagree'
    if phase == 'baseline':
        if failures == set(profile.baseline_failed):
            return 'reproduced', 'expected_baseline_failures'
        return 'blocked', 'baseline_not_reproduced'
    if not isinstance(patch_hash, str) or not SHA256.fullmatch(patch_hash):
        return 'blocked', 'empty_or_invalid_patch'
    return ('failed', 'frozen_cases_failed') if failures else ('verified', 'all_frozen_cases_passed')
