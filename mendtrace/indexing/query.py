"""Current-source symbol retrieval with static reasons and bounded redacted display."""
import bisect
import io
import re
import tokenize
from dataclasses import asdict, dataclass

from ..evidence.events import Event
from ..tasks.spec import canonical_json, digest
from ..tools.base import FILE_MUTATION_LOCK
from .cache import IndexCache
from .source import IndexSource


@dataclass(frozen=True)
class SymbolHit:
    path: str
    source_hash: str
    kind: str
    name: str
    qualified_name: str
    start_line: int
    end_line: int
    snippet: str
    score: int
    match_basis: str
    parser_version: str
    parse_error: str | None = None
    display_truncated: bool = False
    display_redacted: bool = False
    decorated_start_line: int | None = None


class _InvalidCachedLocation(ValueError):
    pass


def source_lines(raw):
    try:
        encoding, _ = tokenize.detect_encoding(io.BytesIO(raw).readline)
        text = raw.decode(encoding)
    except (SyntaxError,UnicodeError,LookupError):
        text = raw.decode('utf-8',errors='replace')
    # ast uses physical CR/LF lines; str.splitlines also splits valid Unicode string contents.
    return text.replace('\r\n','\n').replace('\r','\n').split('\n')


def _declared(lines,item):
    wanted = ['class',item.name] if item.kind=='class' else ['async','def',item.name] if item.kind.startswith('async') else ['def',item.name]
    found=[]
    try:
        for token in tokenize.generate_tokens(io.StringIO('\n'.join(lines[item.start_line-1:item.end_line])).readline):
            if token.type==tokenize.NAME:
                found.append(token.string)
                if len(found)==len(wanted):
                    return found==wanted
    except (tokenize.TokenError,IndentationError):
        return False
    return False


class IndexService:
    def __init__(self,store,handle):
        self.store,self.handle=store,handle
        self.reader=IndexSource(store,handle)
        self.cache=IndexCache(store)

    def _prepare(self,scope,rebuild=False):
        source=self.reader.collect(scope)
        spec=self.store.spec(self.handle.task_id)
        if spec.input_hash!=source.input_hash:
            raise ValueError('index_inputs_changed')
        indexed=self.cache.refresh(spec,dict(source.files),rebuild=rebuild)
        return source,indexed

    def _safe_reference(self,value):
        if self.store.events.redactor.text(value)!=value:
            raise ValueError('index_provenance_redaction_conflict')
        return value

    def _audit(self,event_type,payload):
        self.store.events.emit(Event(self.handle.task_id,event_type,payload))

    def build(self,scope='.',*,rebuild=False):
        with FILE_MUTATION_LOCK:
            source,indexed=self._prepare(scope,rebuild)
            self.reader.revalidate(source)
            value={'input_hash':self._safe_reference(source.input_hash),
                'source_manifest_hash':self._safe_reference(source.sha256),
                'index_manifest_hash':self._safe_reference(indexed.manifest_hash),'files':len(indexed.files),
                'cache_hits':indexed.cache_hits,'parsed_files':indexed.parsed_files,
                'parse_failures':sum(item.parsed.parse_error is not None for item in indexed.files)}
            self._audit('index.refreshed',value)
            return value

    def _display(self,text,limit):
        safe=self.store.events.redactor.text(text)
        return safe[:limit],len(safe)>limit,safe!=text

    def _hit(self,path,parsed,lines,kind,name,qualified,start,end,score,basis,decorated=None):
        if self.store.events.redactor.text(path)!=path:
            return None
        if not 1<=start<=end<=len(lines):
            raise _InvalidCachedLocation('cached_line_not_in_current_source')
        name,short1,red1=self._display(name,256)
        qualified,short2,red2=self._display(qualified,512)
        snippet,short3,red3=self._display(lines[start-1].strip(),400)
        return SymbolHit(path,self._safe_reference(parsed.content_hash),kind,name,qualified,start,end,snippet,score,basis,
            parsed.parser_version,parsed.parse_error,short1 or short2 or short3,red1 or red2 or red3,decorated)

    def _candidates(self,indexed,source,query):
        folded=query.casefold()
        terms=set(re.findall(r'\w+',folded))
        for file in indexed.files:
            parsed=file.parsed
            lines=source_lines(source.files[file.path])
            path_match=bool(terms & set(re.findall(r'\w+',file.path.casefold())))
            if parsed.parse_error:
                for number,line in enumerate(lines,1):
                    if folded in line.casefold():
                        yield self._hit(file.path,parsed,lines,'text_fallback',query,query,number,number,30,'literal_text_fallback_parse_error')
                continue
            for symbol in parsed.symbols:
                name,qualified=symbol.name.casefold(),symbol.qualified_name.casefold()
                if folded==qualified:
                    score,basis=100,'exact_qualified_name'
                elif folded==name:
                    score,basis=90,'exact_name'
                elif folded in qualified:
                    score,basis=60,'qualified_name_contains'
                elif terms and terms<=set(re.findall(r'\w+',qualified)):
                    score,basis=50,'name_terms'
                elif terms & set(re.findall(r'\w+',qualified)):
                    score,basis=35,'related_name_term'
                elif path_match:
                    score,basis=15,'related_path'
                else:
                    continue
                if not _declared(lines,symbol):
                    raise _InvalidCachedLocation('cached_definition_not_in_current_source')
                yield self._hit(file.path,parsed,lines,symbol.kind,symbol.name,symbol.qualified_name,symbol.start_line,
                    symbol.end_line,score,basis,symbol.decorated_start_line)
            for imported in parsed.imports:
                qualified='.'*imported.level+(imported.module or '')+('.'+imported.name if imported.name else '')
                name=imported.alias or imported.name or imported.module or ''
                if folded not in (name+' '+qualified).casefold() and not path_match:
                    continue
                yield self._hit(file.path,parsed,lines,'import',name,qualified,imported.start_line,imported.end_line,
                    55 if folded==name.casefold() else 40,'static_import_alias' if imported.alias else 'static_import_statement')

    def find(self,query,*,scope='.',top_k=10):
        if (not isinstance(query,str) or not query.strip() or len(query)>256 or any(ord(char)<32 for char in query)
                or type(top_k) is not int or not 1<=top_k<=20):
            raise ValueError('bounded_literal_query_and_top_k_required')
        if self.store.events.redactor.text(query)!=query:
            raise ValueError('sensitive_index_query_rejected')
        with FILE_MUTATION_LOCK:
            for rebuild in (False,True):
                source,indexed=self._prepare(scope,rebuild)
                selected: list[tuple[tuple[float, str, int, str], int, SymbolHit]] = []
                count=0
                try:
                    for hit in self._candidates(indexed,source,query.strip()):
                        if hit is None:
                            continue
                        count+=1
                        key=(-hit.score,hit.path,hit.start_line,hit.qualified_name)
                        bisect.insort(selected,(key,count,hit))
                        if len(selected)>top_k:
                            selected.pop()
                except _InvalidCachedLocation:
                    if not rebuild:
                        continue  # At most one cold rebuild, never return a suspect cached location.
                    raise
                break
            self.reader.revalidate(source)
            value={'query':query,'input_hash':self._safe_reference(source.input_hash),
                'source_manifest_hash':self._safe_reference(source.sha256),'index_manifest_hash':self._safe_reference(indexed.manifest_hash),
                'hits':[asdict(item[2]) for item in selected],'matched':count,'truncated':count>len(selected),
                'dynamic_call_graph_claimed':False,'trust_state':'untrusted_source_hints','permission_grant':False}
            while len(canonical_json(value).encode())>32768 and value['hits']:
                value['hits'].pop()
                value['truncated']=True
            self._audit('index.queried',{'input_hash':source.input_hash,'source_manifest_hash':source.sha256,
                'index_manifest_hash':indexed.manifest_hash,'query_hash':digest(query.encode()),
                'result_hash':digest(canonical_json(value).encode()),'returned_hits':len(value['hits']),'truncated':value['truncated'],
                'scope':'service_result; native tool display may be further bounded'})
            return value
