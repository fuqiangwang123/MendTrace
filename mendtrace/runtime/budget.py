"""Finite task budgets; all controlled model attempts share one durable ledger."""
import math
from dataclasses import asdict, dataclass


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
