"""Single-variable comparisons require the same frozen task/model/budget inputs."""
from dataclasses import asdict, dataclass

from ..tasks.spec import canonical_json, digest
from .metrics import compute_metrics


@dataclass(frozen=True)
class RunSpec:
    dataset_hash: str
    admission_hash: str
    engine_source_hash: str
    model_mode: str
    model: str
    model_script_hash: str | None
    budget_hash: str
    image_id: str
    selection_hash: str
    enhancement: str = 'none'
    enhancement_hash: str | None = None
    model_configuration_hash: str | None = None

    def __post_init__(self):
        hashes = [self.dataset_hash, self.admission_hash, self.engine_source_hash, self.budget_hash, self.selection_hash]
        if self.model_script_hash is not None:
            hashes.append(self.model_script_hash)
        if self.enhancement_hash is not None:
            hashes.append(self.enhancement_hash)
        if self.model_configuration_hash is not None:
            hashes.append(self.model_configuration_hash)
        if any(not isinstance(value, str) or len(value) != 64 or any(char not in '0123456789abcdef' for char in value) for value in hashes):
            raise ValueError('exact frozen SHA256 inputs required')
        if (self.model_mode not in {'scripted', 'api'} or not isinstance(self.model, str) or not 0 < len(self.model) <= 200
                or self.model_mode == 'scripted' and self.model_script_hash is None
                or self.model_mode == 'api' and self.model_script_hash is not None
                or self.model_mode == 'api' and self.model_configuration_hash is None
                or self.enhancement not in {'none', 'skills', 'repomap', 'memory'}
                or (self.enhancement == 'none') != (self.enhancement_hash is None)
                or not isinstance(self.image_id, str) or not self.image_id.startswith('sha256:')
                or len(self.image_id) != 71 or any(char not in '0123456789abcdef' for char in self.image_id[7:])):
            raise ValueError('explicit model mode, enhancement and actual image ID required')

    @property
    def sha256(self):
        return digest(canonical_json(asdict(self)).encode())


def compare_runs(baseline_spec, enhanced_spec, baseline_results, enhanced_results, frozen_ids):
    frozen_ids = list(frozen_ids)
    if digest(canonical_json(frozen_ids).encode()) != baseline_spec.selection_hash:
        raise ValueError('comparison denominator differs from the frozen selection')
    before, after = asdict(baseline_spec), asdict(enhanced_spec)
    before.pop('enhancement_hash')
    after.pop('enhancement_hash')
    if before.pop('enhancement') != 'none' or after.pop('enhancement') == 'none' or before != after:
        raise ValueError('comparison must change only one enhancement from the same no-enhancement baseline')
    baseline = compute_metrics(baseline_results, frozen_ids)
    enhanced = compute_metrics(enhanced_results, frozen_ids)
    return {'baseline_spec_hash': baseline_spec.sha256, 'enhanced_spec_hash': enhanced_spec.sha256,
            'enhancement': enhanced_spec.enhancement, 'baseline': baseline, 'enhanced': enhanced,
            'verified_rate_delta': enhanced['verified_rate'] - baseline['verified_rate'] if baseline['denominator'] else None,
            'scope': 'public_synthetic_protocol' if baseline_spec.model_mode == 'scripted' else 'explicit_model_experiment',
            'real_model_effect_measured': baseline_spec.model_mode == 'api'
                and any(row.get('received_model_response') is True for row in baseline_results)
                and any(row.get('received_model_response') is True for row in enhanced_results),
            'limitations': ['Public synthetic tasks are not blind evaluation.',
                            'Known-answer scripts do not measure autonomous reasoning or real-world repair ability.']}
