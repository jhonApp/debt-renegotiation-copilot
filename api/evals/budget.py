"""Cost guard of the real-mode run (spec Section 1, Real mode): the cap is enforced, not documented.

The cap is checked before every model call. Because the cost of a call is only known after it,
the check also refuses a call when the most expensive call so far would push the sum past the cap.
A response without a cost cannot be accounted for, so it aborts the run.
"""

from __future__ import annotations

MAX_COST_CAP_USD = 0.25  # hard maximum (owner decision); a larger --cost-cap is rejected


class CostCapReached(Exception):
    """The running cost reached the cap: stop calling the model."""


class CostUnknown(Exception):
    """A real-mode response carried no cost, so the cap cannot be proven."""


class CostGuard:
    def __init__(self, cap_usd: float = MAX_COST_CAP_USD, *, enforce: bool = True) -> None:
        if not 0 < cap_usd <= MAX_COST_CAP_USD:
            raise ValueError(f"cost cap must be greater than 0 and at most {MAX_COST_CAP_USD}")
        self.cap_usd = cap_usd
        self.enforce = enforce
        self.spent_usd = 0.0
        self.calls = 0
        self._largest = 0.0

    def check(self) -> None:
        """Raise before a call that could exceed the cap. Fake mode never raises."""
        if self.enforce and (
            self.spent_usd >= self.cap_usd or self.spent_usd + self._largest > self.cap_usd
        ):
            raise CostCapReached

    def record(self, cost_usd: float | None) -> None:
        """Account for one finished call. An unknown cost aborts a real-mode run."""
        self.calls += 1
        if cost_usd is None:
            if self.enforce:
                raise CostUnknown
            return
        self.spent_usd += cost_usd
        self._largest = max(self._largest, cost_usd)
