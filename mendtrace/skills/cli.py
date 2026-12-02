"""Inspect explicitly registered guidance without executing it or granting permission."""
import argparse
import json
from pathlib import Path

from .models import SkillError
from .registry import SkillRegistry


def metadata_dict(item):
    return {**{key: getattr(item, key) for key in ('name', 'description', 'qualified_name', 'source', 'content_hash', 'trust_state')},
            'reference_id': item.reference_id}


def main(argv=None):
    parser = argparse.ArgumentParser(prog='mendtrace skills')
    parser.add_argument('--user-root', type=Path)
    parser.add_argument('--project-root', type=Path, help='Explicit registered source; never automatically scans target repository')
    actions = parser.add_subparsers(dest='action', required=True)
    listing = actions.add_parser('list')
    listing.add_argument('--query')
    show = actions.add_parser('show')
    show.add_argument('name')
    show.add_argument('--expected-hash')
    args = parser.parse_args(argv)
    try:
        roots = {source: root for source, root in [('user', args.user_root), ('project', args.project_root)] if root is not None}
        registry = SkillRegistry(roots)
        if args.action == 'list':
            entries = registry.keyword_candidates(args.query) if args.query is not None else registry.metadata
            result = {'skills': [metadata_dict(item) for item in entries], 'body_loaded': False, 'execution_started': False}
        else:
            item = registry.resolve(args.name)
            content = registry.load_skill(args.name, args.expected_hash or item.content_hash)
            result = {**metadata_dict(item), 'body': content.body, 'body_hash': content.body_hash, 'execution_started': False}
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except ValueError as error:
        reason = str(error) if isinstance(error, SkillError) else 'invalid skill source or selection'
        print(json.dumps({'error': reason, 'execution_started': False}, ensure_ascii=False))
        return 2
