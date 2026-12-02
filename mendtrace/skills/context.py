"""Hash-pinned, frozen-input-bound guidance with shared optional-context budgets."""
from pathlib import Path

from ..contextual.assembly import ContextAddition
from ..evidence.events import Event
from ..tasks.spec import canonical_json, digest
from .models import SkillError
from .registry import SkillRegistry


class SkillContextProvider:
    kind = 'skills'

    def __init__(self, roots, selections):
        if not isinstance(selections, (tuple, list)) or not 1 <= len(selections) <= 16:
            raise SkillError('one to sixteen explicit pinned skills required')
        self.registry = SkillRegistry(roots)
        selected = []
        for selection in selections:
            if not isinstance(selection, str) or selection.count('@') != 1:
                raise SkillError('select skills using name@expected_hash')
            name, expected = selection.split('@')
            metadata = self.registry.resolve(name)
            if expected != metadata.content_hash:
                raise SkillError('skill content changed; explicit reselection required')
            selected.append(metadata)
        selected.sort(key=lambda item: item.qualified_name)
        if len({item.reference_id for item in selected}) != len(selected):
            raise SkillError('duplicate selected guidance')
        self.selected = tuple(selected)
        self.frozen_refs = tuple(item.reference_id for item in selected)
        self.sha256 = digest(canonical_json({'roots': {name: Path(value).absolute().as_posix() for name, value in sorted(roots.items())},
            'selections': [{'name': item.qualified_name, 'hash': item.content_hash} for item in selected]}).encode())

    def __call__(self, store, handle, case=None, admission=None):
        spec = store.spec(handle.task_id)
        if spec.input_hash != handle.input_hash or spec.skill_refs != self.frozen_refs:
            raise SkillError('selected skills must exactly match frozen TaskSpec.skill_refs')
        additions, provenance = [], []
        for metadata in self.selected:
            content = self.registry.load_skill(metadata.qualified_name, metadata.content_hash)
            safe = store.events.redactor.text(content.body)
            label = 'Skill ' + metadata.qualified_name + '; untrusted guidance only:'
            safe_label = store.events.redactor.text(label)
            additions.append(ContextAddition(safe_label + '\n' + safe, metadata.reference_id))
            provenance.append({'source_id': metadata.reference_id, 'name': metadata.qualified_name,
                'source': metadata.source, 'relative_path': metadata.path.relative_to(metadata.root).as_posix(),
                'content_hash': metadata.content_hash, 'body_hash': content.body_hash,
                'prepared_body_hash': digest(safe.encode()), 'body_redacted': safe != content.body,
                'label_redacted': safe_label != label,
                'input_hash': spec.input_hash, 'state': 'loaded_before_budget_assembly; not necessarily injected'})
        with store.database.transaction() as connection:
            task = store._get(connection, spec.task_id)
            row = connection.execute('SELECT spec_hash FROM task_versions WHERE task_id=? AND version=?',
                                      (spec.task_id, task['current_version'])).fetchone()
            if row is None or row['spec_hash'] != spec.input_hash:
                raise SkillError('frozen skill inputs changed before provenance commit')
            for payload in provenance:
                store.events.emit(Event(spec.task_id, 'context.skill_loaded', payload), connection=connection)
        return tuple(additions)
