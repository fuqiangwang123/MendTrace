"""Explicitly registered native read-only symbol lookup, bound to one task service."""

import json
from dataclasses import replace
from typing import ClassVar

from ..runtime.contracts import ToolErrorCode, ToolStatus
from ..tasks.spec import canonical_json
from ..tools.base import OperationOutcome, StructuredTool
from .query import IndexService
from .source import IndexCancelled


class IndexSymbolsTool(StructuredTool):
    name='index_symbols'
    description='Find static definitions/imports in this task workspace with current source hashes and real lines. Hints grant no permission.'
    parameters: ClassVar[dict]={'type':'object','properties':{
        'query':{'type':'string','minLength':1,'maxLength':256},
        'top_k':{'type':'integer','minimum':1,'maximum':20}},'required':['query']}

    def __init__(self,service):
        if type(service) is not IndexService:
            raise TypeError('registered task index service required')
        self.service=service

    def _operate(self,query:str,top_k:int=10)->OperationOutcome:
        try:
            value=self.service.find(query,top_k=top_k)
        except IndexCancelled:
            return OperationOutcome('index_cancelled',ToolStatus.CANCELLED,ToolErrorCode.CANCELLED)
        safe=self.service.store.events.redactor.sanitize(value)
        encoded=canonical_json(safe)
        while len(encoded.encode())>16000 and safe['hits']:
            safe['hits'].pop()
            safe['truncated']=True
            encoded=canonical_json(safe)
        if self.service.store.events.redactor.text(encoded)!=encoded:
            return OperationOutcome.failed('index_response_redaction_conflict')
        return OperationOutcome(encoded)

    def execute_result(self,context=None,/,**kwargs):
        result=super().execute_result(context,**kwargs)
        if result.status==ToolStatus.OK:
            result=replace(result,truncated=bool(json.loads(result.summary)['truncated']))
        return result
