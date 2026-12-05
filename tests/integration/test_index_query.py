"""Current source, true-line hits, deterministic ranking and safe bounded display."""
import json

import pytest

from mendtrace.indexing.query import IndexService
from mendtrace.storage.database import Database
from mendtrace.tasks.spec import digest
from mendtrace.tasks.store import TaskStore


@pytest.fixture
def query_input(owned_workspace,tmp_path):
    _,spec,handle=owned_workspace
    store=TaskStore(Database(tmp_path/'query.sqlite'))
    store.create(spec)
    return IndexService(store,handle),handle,store


def test_true_lines_current_hash_ranking_top_k_and_static_imports(query_input):
    service,handle,_=query_input
    raw=b'import os.path as paths\n\nclass A:\n def work(self): pass\n\ndef work(): pass\n'
    (handle.checkout/'src/app.py').write_bytes(raw)
    result=service.find('work',top_k=1)
    hit=result['hits'][0]
    assert hit['path']=='src/app.py' and hit['source_hash']==digest(raw)
    assert hit['start_line']==6 and hit['end_line']==6 and 'def work' in hit['snippet']
    assert hit['match_basis']=='exact_qualified_name' and result['truncated'] is True
    imports=service.find('paths')['hits']
    assert imports[0]['kind']=='import' and imports[0]['start_line']==1
    assert 'static' in imports[0]['match_basis']
    (handle.checkout/'src/app.py').write_bytes(b'\n\ndef moved(): pass\n')
    changed=service.find('moved')['hits'][0]
    assert changed['start_line']==3 and changed['source_hash']!=hit['source_hash']
    assert service.find('work')['hits']==[]


def test_syntax_failure_falls_back_to_literal_text_not_execution(query_input):
    service,handle,_=query_input
    raw=b'def broken(\n    target_name\n'
    (handle.checkout/'src/app.py').write_bytes(raw)
    result=service.find('target_name')
    hit=result['hits'][0]
    assert hit['kind']=='text_fallback' and hit['start_line']==2
    assert hit['source_hash']==digest(raw) and hit['parse_error']=='SyntaxError'
    assert result['dynamic_call_graph_claimed'] is False


def test_non_newline_unicode_separators_do_not_shift_ast_line_numbers(query_input):
    service,handle,_=query_input
    raw='label="a\u0085b"\ndef actual(): pass\n'.encode()
    (handle.checkout/'src/app.py').write_bytes(raw)
    hit=service.find('actual')['hits'][0]
    assert hit['start_line']==2 and hit['snippet']=='def actual(): pass'


def test_changed_source_before_return_never_publishes_stale_hits(query_input,monkeypatch):
    service,handle,_=query_input
    path=handle.checkout/'src/app.py'
    path.write_bytes(b'def before(): pass\n')
    original=service.reader.revalidate
    def raced(snapshot):
        path.write_bytes(b'def after(): pass\n')
        return original(snapshot)
    monkeypatch.setattr(service.reader,'revalidate',raced)
    with pytest.raises(ValueError,match='source_changed'):
        service.find('before')


def test_redaction_precedes_display_truncation_and_response_is_bounded(query_input):
    from mendtrace.evidence.redaction import Redactor

    service,handle,store=query_input
    secret='FAKE_PRIVATE_CREDENTIAL_CANARY_LONG'
    line='def target(): pass #'+('x'*375)+secret
    (handle.checkout/'src/app.py').write_text(line+'\n',encoding='utf-8')
    store.events.redactor=Redactor([secret])
    value=service.find('target')
    output=json.dumps(value)
    assert secret not in output and 'FAKE_PRIVATE' not in output
    assert value['hits'][0]['display_redacted'] is True
    assert len(json.dumps(value,ensure_ascii=False).encode())<=32768


@pytest.mark.parametrize('query,top_k',[('',5),('x'*257,5),('valid',True),('valid',21),('valid',0)])
def test_query_bounds_fail_before_any_source_read(query_input,monkeypatch,query,top_k):
    service,_,_=query_input
    monkeypatch.setattr(service.reader,'collect',lambda *a,**k:pytest.fail('invalid query must not read'))
    with pytest.raises(ValueError):
        service.find(query,top_k=top_k)


def test_semantically_wrong_cached_line_is_cold_rebuilt_before_return(query_input):
    from mendtrace.tasks.spec import canonical_json

    service,handle,store=query_input
    (handle.checkout/'src/app.py').write_bytes(b'def target(): pass\ndef another(): pass\n')
    assert service.find('target')['hits'][0]['start_line']==1
    with store.database.transaction() as connection:
        row=connection.execute('SELECT parsed_json FROM index_files').fetchone()
        value=json.loads(row[0])
        value['symbols'][0]['start_line']=2
        value['symbols'][0]['end_line']=2
        value['symbols'][0]['decorated_start_line']=2
        encoded=canonical_json(value)
        connection.execute('UPDATE index_files SET parsed_json=?,parsed_hash=?',(encoded,digest(encoded.encode())))
        connection.execute('UPDATE symbols SET payload_json=? WHERE ordinal=0',(canonical_json(value['symbols'][0]),))
    result=service.find('target')
    assert result['hits'][0]['start_line']==1 and result['hits'][0]['snippet']=='def target(): pass'
