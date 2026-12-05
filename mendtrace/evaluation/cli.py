"""Frozen synthetic evaluation commands; no implicit paid-model path."""
import argparse
import json
from pathlib import Path

from ..evidence.artifacts import EvidenceError
from ..execution.doctor import ExecutionUnavailable
from ..storage.database import StorageError


def main(argv=None):
    parser = argparse.ArgumentParser(prog='mendtrace eval')
    commands = parser.add_subparsers(dest='action', required=True)
    execute = commands.add_parser('run', help='Run admitted synthetic cases using known-answer scripts')
    execute.add_argument('--admission', type=Path, required=True)
    execute.add_argument('--output', type=Path, required=True)
    execute.add_argument('--case', dest='case_ids', action='append')
    execute.add_argument('--model', choices=['scripted'], default='scripted')
    execute.add_argument('--skill', action='append', default=[], help='Explicit qualified-name@hash')
    execute.add_argument('--skill-user-root', type=Path)
    execute.add_argument('--skill-project-root', type=Path)
    summary = commands.add_parser('summary', help='Recompute metrics from original case records and report evidence')
    summary.add_argument('output', type=Path)
    comparison = commands.add_parser('compare', help='Compare frozen runs changing exactly one enhancement')
    comparison.add_argument('baseline', type=Path)
    comparison.add_argument('enhanced', type=Path)
    args = parser.parse_args(argv)
    try:
        if args.action == 'compare':
            from .comparison import compare_outputs
            print(json.dumps(compare_outputs(args.baseline, args.enhanced), ensure_ascii=False, allow_nan=False))
            return
        from .runner import EvaluationRunner, summarize_run
        if args.action == 'run':
            from ..execution.doctor import DockerCLI
            options = {}
            if args.skill:
                from ..skills.context import SkillContextProvider
                roots = {name: path for name, path in [('user', args.skill_user_root), ('project', args.skill_project_root)] if path is not None}
                options = {'enhancement': 'skills', 'context_factory': SkillContextProvider(roots, args.skill)}
            elif args.skill_user_root or args.skill_project_root:
                raise ValueError('roots require explicit pinned skill selection')
            result = EvaluationRunner(args.admission, DockerCLI()).run(args.output, case_ids=args.case_ids, **options)
        else:
            result = summarize_run(args.output)
        print(json.dumps(result, ensure_ascii=False, allow_nan=False))
        metrics = result['metrics']
        if not metrics['denominator'] or metrics['verified'] != metrics['denominator']:
            raise SystemExit(1)
    except (ValueError, OSError, EvidenceError, ExecutionUnavailable, StorageError) as error:
        print(json.dumps({'error': type(error).__name__, 'reason': 'evaluation_inputs_or_evidence_unavailable'}))
        raise SystemExit(2) from None
