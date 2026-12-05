"""Run admitted cases through the original Agent and independent verifier."""
import json
import sys
import time
import uuid
from dataclasses import asdict
from pathlib import Path

from ..evidence.artifacts import EvidenceError, checked_path
from ..evidence.report import ReportBuilder
from ..execution.profiles import ExecutionProfile
from ..llm import LLMResponse, ToolCall
from ..models.client import BudgetedModelClient
from ..models.scripted import ScriptedModel
from ..runtime.budget import BudgetLimits, BudgetManager
from ..tasks.controller import ScopedWriteApproval, TaskController
from ..tasks.spec import digest, relative_path
from ..verification.contracts import VerificationProfile
from .admission import load_admission, prepare_case_task
from .contracts import RunSpec
from .dataset import checksum
from .metrics import compute_metrics
from .results import decode_csv, encode_csv, read_document, verify_report_bundle, write_document


def run_case(case, admission, output, cli, *, additions=(), limits=None, context_factory=None):
    started = time.monotonic()
    output.mkdir()
    source = Path(admission['source'])
    verification = VerificationProfile.from_dict(admission['profile'])
    if verification.sha256 != admission['profile_hash']:
        raise ValueError('admitted profile changed')
    refs = getattr(context_factory, 'frozen_refs', ()) if context_factory is not None else ()
    store, spec, handle = prepare_case_task(case, source, admission['source_commit'], output, 'trial', skill_refs=refs)
    if spec.repository_id != admission['repository_id'] or admission['case_content_sha256'] != case.content_sha256:
        raise ValueError('admitted source identity changed')
    arguments = {'file_path': 'src/app.py', 'content': case.fixed_source}
    scripted = ScriptedModel([LLMResponse(tool_calls=[ToolCall('known-standard-patch', 'write_file', arguments)]),
                              LLMResponse(content='candidate submitted; independent verification decides')])
    budget = BudgetManager(store, spec.task_id, limits or BudgetLimits())
    if context_factory is not None:
        if additions:
            raise ValueError('one explicit enhancement source required')
        from ..indexing.repomap import RepoMapEvaluationProvider
        if type(context_factory) is not RepoMapEvaluationProvider:
            additions = tuple(context_factory(store, handle, case, admission))
    from ..indexing.repomap import RepoMapEvaluationProvider
    map_tokens = context_factory.token_budget if type(context_factory) is RepoMapEvaluationProvider else 0
    model = BudgetedModelClient(budget, scripted, 'scripted-repair')
    controller = TaskController(store, handle, model, ExecutionProfile('exec', verification.execution.image_id), verification,
                                cli=cli, approval_plan=((ScopedWriteApproval('write_file', arguments, digest(case.source.encode())),),),
                                context_additions=additions, repo_map_tokens=map_tokens)
    result = controller.run()
    assert controller.verifier is not None
    report = ReportBuilder(store, controller.verifier.artifacts).build(spec.task_id, output / 'report', handle=handle)
    exported = json.loads(report.result.read_text(encoding='utf-8'))
    usage = budget.snapshot()
    attempts = [item for item in usage['attempts'] if item['state'] != 'released']
    known = all(item['usage_known'] for item in attempts)
    actions = store.actions(spec.task_id)
    if (source / 'src/app.py').read_bytes() != case.source.encode():
        raise ValueError('original admitted source changed during execution')
    return {'case_id': case.id, 'split': case.split, 'task_id': spec.task_id, 'source_commit': spec.base_commit,
            'repository_id': spec.repository_id, 'profile_hash': verification.sha256, 'image_id': verification.execution.image_id,
            'verdict': ('verified' if exported['verdict'] == 'verified' else 'unknown') if result['state'] == 'verified'
                       else result['state'] if result['state'] in {'failed','blocked','stopped','cancelled'} else 'unknown',
            'evidence_verdict': exported['verdict'], 'reason': result.get('reason'),
            'requests': usage['requests'], 'prompt_tokens': sum(item['prompt_tokens'] for item in attempts) if known else None,
            'completion_tokens': sum(item['completion_tokens'] for item in attempts) if known else None,
            'cost_usd': usage['cost'], 'tool_failures': sum(item['state'] != 'succeeded' for item in actions),
            'actions': len(actions), 'elapsed_seconds': time.monotonic() - started, 'report': str(report.output),
            'report_sha256': digest(report.result.read_bytes()), 'manifest_sha256': digest(report.manifest.read_bytes()),
            'received_model_response': scripted.calls > 0, 'real_model_effect_measured': False}


def engine_source_hash():
    import mendtrace
    package = Path(mendtrace.__file__).resolve().parent
    files = [(path.relative_to(package).as_posix(), digest(path.read_bytes())) for path in sorted(package.rglob('*.py'))]
    own_package = Path(__file__).resolve().parent
    if not own_package.is_relative_to(package):
        files = [item for item in files if not item[0].startswith('evaluation/')]
        files += [('evaluation/' + path.relative_to(own_package).as_posix(), digest(path.read_bytes()))
                  for path in sorted(own_package.rglob('*.py'))]
    return checksum({'files': files, 'python': list(sys.version_info[:3]), 'platform': sys.platform})


class EvaluationRunner:
    def __init__(self, admission_path, cli, *, limits=None):
        self.dataset, self.admission = load_admission(admission_path)
        self.cli, self.limits = cli, limits if limits is not None else BudgetLimits()
        if not isinstance(self.limits, BudgetLimits):
            raise TypeError('validated task budget required')

    def run(self, output, *, case_ids=None, enhancement='none', context_factory=None):
        eligible = self.admission['eligible_case_ids']
        selected = list(eligible if case_ids is None else case_ids)
        if len(set(selected)) != len(selected) or set(selected) - set(eligible):
            raise ValueError('select cases from the already frozen eligible denominator')
        if enhancement != 'none' and context_factory is None or enhancement == 'none' and context_factory is not None:
            raise ValueError('explicit implemented enhancement provider and provenance required')
        if context_factory is not None and getattr(context_factory, 'kind', enhancement) != enhancement:
            raise ValueError('enhancement label must match the actual provider kind')
        cases = {case.id: case for case in self.dataset.cases}
        sources = {row['case_id']: row for row in self.admission['cases'] if row['admitted']}
        root = checked_path(Path(output).absolute())
        if any(root.is_relative_to(Path(row['source'])) for row in sources.values()):
            raise ValueError('evaluation output must remain outside admitted source repositories')
        script_hash = checksum({identifier: cases[identifier].content_sha256 for identifier in selected})
        spec = RunSpec(self.dataset.sha256, self.admission['admission_hash'], engine_source_hash(),
                       'scripted', 'scripted-repair', script_hash, checksum(asdict(self.limits)), self.admission['image_id'],
                       checksum(selected), enhancement, context_factory.sha256 if context_factory is not None else None)
        root.parent.mkdir(parents=True, exist_ok=True)
        root.mkdir()
        run_id = uuid.uuid4().hex
        run_hash = checksum({'run_id': run_id, 'spec': asdict(spec), 'selected_case_ids': selected})
        manifest = {'kind': 'synthetic_evaluation', 'run_id': run_id, 'run_hash': run_hash, 'spec': asdict(spec),
                    'selected_case_ids': selected, 'admitted_case_ids': eligible, 'budget': asdict(self.limits),
                    'source_kind': 'synthetic_original', 'public_evaluation_not_blind': True,
                    'model_script_contains_known_answer': True, 'real_model_effect_measured': False,
                    'started_at': time.time(), 'status': 'in_progress'}
        write_document(root / 'run.json', manifest)
        rows = {identifier: {'case_id': identifier, 'verdict': 'not_run', 'reason': 'pending_execution'} for identifier in selected}
        def save():
            write_document(root / 'results.json', {'run_hash': run_hash, 'results': list(rows.values())})
        save()
        for identifier in selected:
            rows[identifier] = {'case_id': identifier, 'verdict': 'unknown', 'reason': 'in_progress'}
            save()
            try:
                if engine_source_hash() != spec.engine_source_hash:
                    raise ValueError('engine source changed during frozen run')
                row = run_case(cases[identifier], sources[identifier], root / identifier, self.cli,
                               limits=self.limits, context_factory=context_factory)
                if engine_source_hash() != spec.engine_source_hash:
                    row = {**row, 'verdict': 'unknown', 'reason': 'engine_changed_during_run'}
                row['report'] = str(Path(row['report']).relative_to(root).as_posix())
                rows[identifier] = row
            except KeyboardInterrupt:
                rows[identifier] = {'case_id': identifier, 'verdict': 'cancelled', 'reason': 'evaluation_interrupted'}
                manifest['status'] = 'interrupted'
                save()
                break
            except Exception as error:  # noqa: BLE001
                rows[identifier] = {'case_id': identifier, 'verdict': 'unknown', 'reason': 'trial_exception', 'safe_error_type': type(error).__name__[:80]}
            save()
            if rows[identifier]['verdict'] == 'cancelled':
                manifest['status'] = 'interrupted'
                break
        else:
            manifest['status'] = 'completed'
        manifest['finished_at'] = time.time()
        write_document(root / 'run.json', manifest)
        projection = encode_csv(list(rows.values()))
        from ..repository.workspace import atomic_write
        atomic_write(root / 'results.csv', projection.encode())
        metrics = compute_metrics(list(rows.values()), selected)
        if metrics != compute_metrics(decode_csv(projection), selected):
            raise ValueError('CSV projection and original metrics disagree')
        write_document(root / 'summary.json', {'run_hash': run_hash, 'metrics': metrics,
                                               'real_model_effect_measured': False, 'scope': 'known_answer_synthetic_protocol'})
        return {'run': manifest, 'results': list(rows.values()), 'metrics': metrics, 'output': str(root)}


def summarize_run(output):
    root = checked_path(Path(output).absolute())
    manifest = read_document(root / 'run.json')
    records = read_document(root / 'results.json')
    if manifest.get('kind') != 'synthetic_evaluation':
        raise ValueError('not a frozen evaluation run')
    spec = RunSpec(**manifest['spec'])
    selected = manifest['selected_case_ids']
    expected = checksum({'run_id': manifest['run_id'], 'spec': asdict(spec), 'selected_case_ids': selected})
    if manifest['run_hash'] != expected or records.get('run_hash') != expected or checksum(selected) != spec.selection_hash:
        raise ValueError('run inputs, selected denominator or results identity changed')
    rows = records['results']
    if [row.get('case_id') for row in rows] != selected:
        raise ValueError('all pre-registered case records must remain, including interrupted ones')
    compute_metrics(rows, selected)
    projection = root / 'results.csv'
    if projection.is_file():
        with checked_path(projection).open('rb') as stream:
            raw = stream.read(65537)
        if len(raw) > 65536 or compute_metrics(decode_csv(raw.decode('utf-8')), selected) != compute_metrics(rows, selected):
            raise ValueError('CSV projection differs from the original per-case results')
    effective, issues = [], []
    for row in rows:
        value = dict(row)
        if row.get('verdict') == 'verified':
            try:
                relative_path(row['report'])
                path = checked_path(root / row['report'])
                if not path.is_relative_to(root):
                    raise ValueError('report escaped the owned run')
                report = verify_report_bundle(path, result_hash=row['report_sha256'], manifest_hash=row['manifest_sha256'])
                if (report['verdict'] != 'verified' or report['task']['id'] != row['task_id']
                        or report['input']['base_commit'] != row['source_commit']):
                    raise ValueError('report identity or independent verdict differs')
            except (ValueError, KeyError, OSError, TypeError, EvidenceError, RecursionError):
                value.update(verdict='unknown', reason='report_evidence_missing_or_changed')
                issues.append(row['case_id'])
        effective.append(value)
    return {'run': manifest, 'results': effective, 'metrics': compute_metrics(effective, selected),
            'evidence_issues': issues, 'real_model_effect_measured': False, 'scope': 'known_answer_synthetic_protocol'}
