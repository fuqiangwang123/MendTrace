"""Task transitions; terminal tasks never silently reopen."""
TERMINAL = frozenset({'verified', 'failed', 'stopped', 'cancelled'})
TRANSITIONS = {
    'created': {'preparing', 'blocked', 'failed', 'cancelled'},
    'preparing': {'ready', 'blocked', 'failed', 'cancelled'},
    'ready': {'running', 'blocked', 'failed', 'cancelled'},
    'running': {'verifying', 'blocked', 'failed', 'stopped', 'cancelled'},
    'verifying': {'running', 'verified', 'blocked', 'failed', 'stopped', 'cancelled'},
    'blocked': {'preparing', 'ready', 'failed', 'stopped', 'cancelled'},
    **{state: set() for state in TERMINAL},
}


class StateConflict(ValueError):
    """State, ownership or input changed; do not replay the external action."""
