"""Explicit human control plane; no model tool can confirm knowledge."""
import argparse
import json
from pathlib import Path

from ..storage.database import Database, StorageError
from .store import MemoryStore


def main(argv=None):
    parser = argparse.ArgumentParser(prog='mendtrace memory')
    parser.add_argument('--database', type=Path, required=True)
    commands = parser.add_subparsers(dest='action', required=True)
    propose = commands.add_parser('propose')
    propose.add_argument('--repository-id', required=True)
    propose.add_argument('--commit', required=True)
    propose.add_argument('--content-file', type=Path, required=True)
    propose.add_argument('--expires-at', type=float)
    confirm = commands.add_parser('confirm')
    confirm.add_argument('entry_id')
    confirm.add_argument('--revision', type=int, required=True)
    confirm.add_argument('--content-hash', required=True)
    confirm.add_argument('--human-confirmed', action='store_true', required=True)
    confirm.add_argument('--repository-scope', action='store_true')
    show = commands.add_parser('show')
    show.add_argument('entry_id')
    search = commands.add_parser('search')
    search.add_argument('--repository-id', required=True)
    search.add_argument('--commit', required=True)
    search.add_argument('--query', required=True)
    args = parser.parse_args(argv)
    try:
        if not args.database.is_file():
            raise ValueError('existing task database required')
        store = MemoryStore(Database(args.database))
        if args.action == 'propose':
            with args.content_file.open('rb') as stream:
                raw = stream.read(16385)
            result = store.propose(args.repository_id, args.commit, raw.decode('utf-8'), expires_at=args.expires_at)
        elif args.action == 'confirm':
            result = store.confirm(args.entry_id,args.revision,args.content_hash,
                                   human_confirmed=args.human_confirmed,repository_scope=args.repository_scope)
        elif args.action == 'search':
            from .retrieval import search
            result = search(store,args.repository_id,args.commit,args.query)
        else:
            result = store.get(args.entry_id)
        print(json.dumps(result,ensure_ascii=False))
        return 0
    except (ValueError,OSError,StorageError):
        print(json.dumps({'error':'memory_preconditions_failed'}))
        return 2
