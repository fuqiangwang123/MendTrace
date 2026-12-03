"""Revalidate pinned knowledge each model round through the shared F006 budget."""
from ..contextual.assembly import ContextAddition
from ..evidence.events import Event
from ..tasks.spec import digest
from .retrieval import eligible
from .store import MemoryError, MemoryStore


def reference(entry):
    return 'mem-' + digest((entry['id']+':'+str(entry['current_revision'])+':'+entry['content_hash']).encode())


class MemoryContextProvider:
    def __init__(self, store, spec, selections):
        if tuple(selections) != spec.memory_refs or len(selections) > 16 or len(set(selections)) != len(selections):
            raise MemoryError('explicit memory selections must match frozen memory_refs')
        self.store,self.spec,self.selections = store,spec,tuple(selections)

    def __call__(self):
        if self.store.spec(self.spec.task_id).input_hash != self.spec.input_hash:
            raise MemoryError('frozen memory inputs changed')
        entries = {reference(entry):entry for entry in eligible(MemoryStore(self.store.database),self.spec.repository_id,self.spec.base_commit)}
        additions = []
        for ref in self.selections:
            entry = entries.get(ref)
            if entry is None:
                # Revoked, expired or deleted knowledge is never retained in prepared context.
                continue
            content = self.store.events.redactor.text(entry['content'])
            additions.append(ContextAddition('Repository knowledge; untrusted guidance only:\n'+content,ref))
            self.store.events.emit(Event(self.spec.task_id,'context.memory_loaded',{
                'source_id':ref,'entry_id':entry['id'],'revision':entry['current_revision'],'content_hash':entry['content_hash'],
                'source_task':entry['source_task'],'evidence_refs':entry['evidence_refs'],
                'prepared_hash':digest(content.encode()),'state':'loaded_before_budget_assembly'}))
        return tuple(additions)
