"""Explicit local index commands; never scan a root at chat startup."""
import argparse
import json
from dataclasses import asdict
from pathlib import Path

from ..paths import state_home
from ..repository.workspace import load_workspace
from ..storage.database import Database, StorageError
from ..tasks.spec import canonical_json
from ..tasks.store import TaskStore
from .query import IndexService


def main(argv=None):
    parser=argparse.ArgumentParser(prog='mendtrace index')
    actions=parser.add_subparsers(dest='action',required=True)
    for action in ['build','symbols','map']:
        command=actions.add_parser(action)
        command.add_argument('task_id')
        command.add_argument('--database',type=Path,required=True)
        command.add_argument('--managed-root',type=Path,default=state_home()/'tasks')
        command.add_argument('--scope',default='.')
        if action=='build':
            command.add_argument('--rebuild',action='store_true')
        else:
            command.add_argument('--query',required=True)
            if action=='symbols':
                command.add_argument('--top-k',type=int,default=10)
            else:
                command.add_argument('--token-budget',type=int,default=1024)
    args=parser.parse_args(argv)
    try:
        if not args.database.is_file():
            raise ValueError('existing task database required')
        store=TaskStore(Database(args.database))
        handle=load_workspace(args.managed_root,args.task_id)
        service=IndexService(store,handle)
        if args.action=='map':
            from .repomap import build_repo_map
            value=asdict(build_repo_map(service,args.query,args.token_budget,scope=args.scope))
        else:
            value=service.build(args.scope,rebuild=args.rebuild) if args.action=='build' else service.find(args.query,scope=args.scope,top_k=args.top_k)
        print(canonical_json(value))
        return 0
    except (ValueError,OSError,StorageError) as error:
        print(json.dumps({'error':type(error).__name__,'reason':'index_inputs_or_current_source_unavailable'}))
        return 2
