"""Finite task budgets; all controlled model attempts share one durable ledger."""
import json
import math
import time
import uuid
from dataclasses import asdict, dataclass

from ..evidence.events import Event
from ..tasks.spec import canonical_json


class BudgetStop(RuntimeError):
    """A bounded model operation cannot continue; reason is a non-sensitive code."""


@dataclass(frozen=True)
class BudgetLimits:
    max_requests: int = 20
    max_total_tokens: int = 100000
    max_rounds: int = 20
    max_output_tokens: int = 4096
    request_timeout: float = 30
    task_timeout: float = 300
    max_cost: float | None = None

    def __post_init__(self):
        for name, upper in [('max_requests', 10000), ('max_total_tokens', 10 ** 9),
                            ('max_rounds', 10000), ('max_output_tokens', 10 ** 6)]:
            value = getattr(self, name)
            if type(value) is not int or not 0 < value <= upper:
                raise ValueError('positive bounded integer budget required')
        for value in (self.request_timeout, self.task_timeout):
            if type(value) not in (int, float) or not math.isfinite(value) or not 0 < value <= 86400:
                raise ValueError('finite positive deadline required')
        if self.max_cost is not None and (type(self.max_cost) not in (int, float)
                                         or not math.isfinite(self.max_cost) or self.max_cost <= 0):
            raise ValueError('finite positive cost limit required')
        if self.max_output_tokens > self.max_total_tokens:
            raise ValueError('output reservation exceeds total token limit')

    @classmethod
    def from_spec(cls, spec, *, ceiling=None):
        """Frozen task input can lower an explicit trusted ceiling, never raise it."""
        ceiling = ceiling or cls()
        values = asdict(ceiling)
        for name, value in spec.budget_limits.items():
            if name not in values:
                raise ValueError('unknown task budget field')
            if values[name] is not None and (value is None or type(value) not in (int, float) or value > values[name]):
                raise ValueError('task input cannot enlarge trusted budget')
            values[name] = value
        return cls(**values)


@dataclass(frozen=True)
class Reservation:
    id: str
    task_id: str
    model: str
    timeout: float


class BudgetManager:
    def __init__(self, store, task_id, limits=None, *, prices=None, clock=time.time):
        self.store, self.task_id, self.clock = store, task_id, clock
        self.limits = BudgetLimits.from_spec(store.spec(task_id), ceiling=limits)
        prices = prices or {}
        if not isinstance(prices, dict):
            raise TypeError('trusted model prices must be a mapping')
        for model, rates in prices.items():
            if (not isinstance(model, str) or not model or len(model) > 128 or not isinstance(rates, (tuple, list))
                    or len(rates) != 2 or any(type(rate) not in (int, float) or not math.isfinite(rate)
                                             or not 0 <= rate <= 10 ** 9 for rate in rates)):
                raise ValueError('invalid explicit per-million model prices')
        self._prices_json = canonical_json(prices)
        with store.database.transaction() as connection:
            store._get(connection, task_id)
            encoded = canonical_json(asdict(self.limits))
            previous = connection.execute('SELECT * FROM budget_usage WHERE task_id=?', (task_id,)).fetchone()
            if previous is None:
                connection.execute('INSERT INTO budget_usage VALUES (?,?,?,?,0,NULL)',
                                   (task_id, encoded, self._prices_json, self._now()))
            elif previous['limits_json'] != encoded or previous['prices_json'] != self._prices_json:
                raise BudgetStop('frozen_budget_configuration_changed')

    def _now(self):
        value = self.clock()
        if type(value) not in (int, float) or not math.isfinite(value):
            raise BudgetStop('invalid_budget_clock')
        return value

    def _facts(self, connection):
        row = dict(connection.execute('SELECT * FROM budget_usage WHERE task_id=?', (self.task_id,)).fetchone())
        task = self.store._get(connection, self.task_id)
        now = self._now()
        reason = row['stop_reason']
        if task['cancel_requested']:
            reason = 'cancellation_requested'
        elif task['state'] != 'running':
            reason = 'task_not_executable'
        elif now < row['started_at'] or now - row['started_at'] >= self.limits.task_timeout:
            reason = 'task_deadline'
        return row, reason, max(0, self.limits.task_timeout - (now - row['started_at']))

    def _stop(self, connection, reason):
        connection.execute('UPDATE budget_usage SET stop_reason=? WHERE task_id=?', (reason, self.task_id))
        self.store.events.emit(Event(self.task_id, 'budget.stopped', {'reason': reason}), connection=connection)

    @staticmethod
    def _usage(attempts):
        active = [row for row in attempts if row['state'] != 'released']
        tokens = sum(row['prompt_tokens'] + row['completion_tokens'] if row['usage_known'] else
                     row['estimated_input'] + row['output_reserved'] for row in active)
        cost = sum(row['cost'] if row['cost'] is not None else row['reserved_cost'] or 0 for row in active)
        return len(active), tokens, cost

    def begin_round(self):
        with self.store.database.transaction() as connection:
            row, reason, _ = self._facts(connection)
            reason = reason or ('round_limit' if row['rounds'] >= self.limits.max_rounds else None)
            if reason:
                self._stop(connection, reason)
            else:
                connection.execute('UPDATE budget_usage SET rounds=rounds+1 WHERE task_id=?', (self.task_id,))
        if reason:
            raise BudgetStop(reason)

    def reserve(self, model, input_tokens, *, purpose='reasoning', parent_id=None, request_purpose=None):
        if (not isinstance(model, str) or not model or len(model) > 128 or purpose not in {'reasoning', 'summary', 'retry', 'fallback'}
                or type(input_tokens) is not int or not 0 <= input_tokens <= 10 ** 9
                or request_purpose is not None and request_purpose not in {'reasoning', 'summary'}):
            raise ValueError('bounded model attempt metadata required')
        prices = json.loads(self._prices_json)
        rates = prices.get(model)
        cost = (input_tokens * rates[0] + self.limits.max_output_tokens * rates[1]) / 1000000 if rates else None
        with self.store.database.transaction() as connection:
            if parent_id is not None and not connection.execute('SELECT 1 FROM llm_attempts WHERE id=? AND task_id=?',
                                                                (parent_id, self.task_id)).fetchone():
                raise BudgetStop('attempt_parent_identity_mismatch')
            _, reason, remaining = self._facts(connection)
            attempts = [dict(row) for row in connection.execute('SELECT * FROM llm_attempts WHERE task_id=?', (self.task_id,))]
            requests, tokens, spent = self._usage(attempts)
            if reason is None:
                if any(row['state'] in {'reserved', 'running'} for row in attempts):
                    reason = 'unfinished_model_attempt'
                elif requests >= self.limits.max_requests:
                    reason = 'request_limit'
                elif tokens + input_tokens + self.limits.max_output_tokens > self.limits.max_total_tokens:
                    reason = 'token_limit'
                elif self.limits.max_cost is not None and cost is None:
                    reason = 'trusted_price_missing'
                elif self.limits.max_cost is not None and spent + cost > self.limits.max_cost:
                    reason = 'cost_limit'
            if reason:
                self._stop(connection, reason)
            else:
                attempt_id = uuid.uuid4().hex
                connection.execute('INSERT INTO llm_attempts VALUES (?,?,?,?,?,?,?,?,?,NULL,NULL,NULL,0,NULL,NULL,NULL)',
                                   (attempt_id, self.task_id, purpose, model, 'reserved', input_tokens,
                                    self.limits.max_output_tokens, cost, self._now()))
                self.store.events.emit(Event(self.task_id, 'model.attempt_reserved', {'attempt_id': attempt_id, 'model': model,
                                             'purpose': purpose, 'request_purpose': request_purpose or purpose,
                                             'estimated_input': input_tokens, 'output_reserved': self.limits.max_output_tokens}, parent_id=parent_id),
                                       connection=connection)
        if reason:
            raise BudgetStop(reason)
        return Reservation(attempt_id, self.task_id, model, min(self.limits.request_timeout, remaining))

    def remaining_time(self):
        with self.store.database.transaction() as connection:
            _, reason, remaining = self._facts(connection)
        if reason:
            raise BudgetStop(reason)
        return remaining

    def stop(self, reason):
        if reason not in {'authentication', 'invalid_request'}:
            raise ValueError('explicit terminal model configuration error required')
        with self.store.database.transaction() as connection:
            self._stop(connection, reason)

    def _attempt(self, connection, reservation):
        if not isinstance(reservation, Reservation) or reservation.task_id != self.task_id:
            raise BudgetStop('attempt_identity_mismatch')
        row = connection.execute('SELECT * FROM llm_attempts WHERE id=? AND task_id=?', (reservation.id, self.task_id)).fetchone()
        if row is None or row['model'] != reservation.model:
            raise BudgetStop('attempt_identity_mismatch')
        return dict(row)

    def start(self, reservation):
        with self.store.database.transaction() as connection:
            row = self._attempt(connection, reservation)
            _, reason, remaining = self._facts(connection)
            if reason or row['state'] != 'reserved':
                raise BudgetStop(reason or 'attempt_already_started')
            connection.execute("UPDATE llm_attempts SET state='running' WHERE id=?", (reservation.id,))
            self.store.events.emit(Event(self.task_id, 'model.attempt_started', {'attempt_id': row['id'], 'model': row['model'],
                                         'purpose': row['purpose']}), connection=connection)
        return min(self.limits.request_timeout, remaining)

    def release(self, reservation):
        with self.store.database.transaction() as connection:
            row = self._attempt(connection, reservation)
            if row['state'] != 'reserved':
                raise BudgetStop('only_unstarted_reservation_can_be_released')
            connection.execute("UPDATE llm_attempts SET state='released',finished_at=? WHERE id=?", (self._now(), row['id']))
            self.store.events.emit(Event(self.task_id, 'model.attempt_released', {'attempt_id': row['id']}), connection=connection)

    def record(self, reservation, *, state='succeeded', prompt_tokens=None, completion_tokens=None, usage_known=False, error=None):
        if state not in {'succeeded', 'failed', 'unknown', 'cancelled'} or type(usage_known) is not bool:
            raise ValueError('invalid model result metadata')
        if usage_known and any(type(value) is not int or not 0 <= value < 2 ** 63 for value in (prompt_tokens, completion_tokens)):
            usage_known, error = False, 'invalid_usage'
        if not usage_known:
            prompt_tokens = completion_tokens = None
            error = error or 'usage_missing'
        errors = {'usage_missing', 'invalid_usage', 'request_failed', 'stream_interrupted', 'cancelled', 'timeout',
                  'rate_limit', 'server_error', 'invalid_request', 'authentication', 'output_limit', 'client_error'}
        error = error if error in errors or error is None else 'request_failed'
        with self.store.database.transaction() as connection:
            row = self._attempt(connection, reservation)
            if row['state'] != 'running':
                raise BudgetStop('attempt_result_already_recorded_or_not_started')
            rates = json.loads(self._prices_json).get(row['model'])
            cost = (prompt_tokens * rates[0] + completion_tokens * rates[1]) / 1000000 if usage_known and rates else None
            now = self._now()
            connection.execute('UPDATE llm_attempts SET state=?,finished_at=?,prompt_tokens=?,completion_tokens=?,usage_known=?,duration_ms=?,cost=?,error=? WHERE id=?',
                               (state, now, prompt_tokens, completion_tokens, int(usage_known), max(0, now - row['started_at']) * 1000,
                                cost, error, row['id']))
            self.store.events.emit(Event(self.task_id, 'model.attempt_finished', {'attempt_id': row['id'], 'model': row['model'],
                                         'state': state, 'usage_known': usage_known, 'prompt_tokens': prompt_tokens,
                                         'completion_tokens': completion_tokens, 'cost': cost, 'error': error}), connection=connection)

    def snapshot(self):
        with self.store.database.transaction() as connection:
            usage = dict(connection.execute('SELECT * FROM budget_usage WHERE task_id=?', (self.task_id,)).fetchone())
            attempts = [dict(row) for row in connection.execute('SELECT * FROM llm_attempts WHERE task_id=? ORDER BY started_at,id', (self.task_id,))]
        requests, charged, _ = self._usage(attempts)
        active = [row for row in attempts if row['state'] != 'released']
        return {'task_id': self.task_id, 'requests': requests, 'rounds': usage['rounds'], 'charged_or_reserved_tokens': charged,
                'usage_unknown_attempts': sum(not row['usage_known'] for row in active),
                'cost': sum(row['cost'] for row in active) if all(row['cost'] is not None for row in active) else None,
                'stop_reason': usage['stop_reason'], 'attempts': attempts}
