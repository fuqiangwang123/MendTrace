"""Managed worktree indexing reads only current, registered, policy-filtered bytes."""
import os
from dataclasses import replace
from pathlib import Path

import pytest

from mendtrace.indexing.source import IndexSource
from mendtrace.storage.database import Database
from mendtrace.tasks.store import TaskStore


@pytest.fixture
def reader(owned_workspace, tmp_path):
    _, spec, handle = owned_workspace
    store = TaskStore(Database(tmp_path / 'source-index.sqlite'))
    store.create(spec)
    return IndexSource(store,handle), handle, store


def write(handle, name, raw):
    path = handle.checkout / name
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(raw)
    return path


def test_current_edit_add_delete_rename_and_manifest_revalidation(reader):
    source, handle, _ = reader
    first = source.collect()
    assert list(first.files) == ['src/app.py'] and first.files['src/app.py'] == b'value = 1\n'
    write(handle,'src/app.py',b'def changed(): pass\n')
    write(handle,'src/new.py',b'class New: pass\n')
    second = source.collect()
    assert first.sha256 != second.sha256 and list(second.files) == ['src/app.py','src/new.py']
    with pytest.raises(ValueError,match='source_changed'):
        source.revalidate(first)
    (handle.checkout/'src/new.py').rename(handle.checkout/'src/renamed.py')
    (handle.checkout/'src/app.py').unlink()
    final = source.collect()
    assert list(final.files) == ['src/renamed.py']
    source.revalidate(final)


def test_tracked_and_untracked_ignored_sensitive_and_hidden_content_is_not_read(reader,monkeypatch):
    source,handle,_ = reader
    write(handle,'.gitignore',b'src/app.py\nsrc/ignored.py\n')
    for name in ['src/ignored.py','.hidden/secret.py','credentials/private.py','.venv/noise.py','__pycache__/noise.py']:
        write(handle,name,b'FAKE_PRIVATE_SOURCE_DO_NOT_READ')
    write(handle,'src/visible.py',b'def visible(): pass\n')
    original = source._read
    def only_visible(name,mapper):
        assert name == 'src/visible.py'
        return original(name,mapper)
    monkeypatch.setattr(source,'_read',only_visible)
    assert list(source.collect().files) == ['src/visible.py']


def test_hardlink_and_escaping_scope_are_rejected_before_returning_bytes(reader,tmp_path):
    source,handle,_ = reader
    for scope in ['../outside','.env','C:/outside']:
        with pytest.raises(ValueError):
            source.collect(scope)
    os.link(handle.checkout/'src/app.py',tmp_path/'alias')
    with pytest.raises(ValueError):
        source.collect()


def test_descriptor_replacement_does_not_read_foreign_fixture(reader,tmp_path,monkeypatch):
    source,handle,_ = reader
    foreign=tmp_path/'foreign'
    foreign.write_bytes(b'FAKE_PRIVATE_SOURCE_NOT_AUTHORIZED')
    original = Path.open
    def swapped(self,*args,**kwargs):
        return original(foreign if self == handle.checkout/'src/app.py' and args and args[0]=='rb' else self,*args,**kwargs)
    monkeypatch.setattr(Path,'open',swapped)
    with pytest.raises(ValueError):
        source.collect()


def test_persistent_cancel_and_unbound_handle_never_read_source(reader,monkeypatch):
    source,handle,store = reader
    monkeypatch.setattr(source,'_read',lambda *a:pytest.fail('must not read'))
    store.request_cancel(handle.task_id)
    with pytest.raises(ValueError):
        source.collect()
    other=replace(handle,input_hash='a'*64)
    with pytest.raises(ValueError):
        IndexSource(store,other).collect()


def test_oversized_source_refuses_an_incomplete_snapshot(reader):
    source,handle,_ = reader
    write(handle,'src/oversized.py',b'x'*1048577)
    with pytest.raises(ValueError):
        source.collect()
