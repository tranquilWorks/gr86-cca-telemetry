"""Reconstruct SD attempts without consulting the reported recovery counters.

Times are Decimal milliseconds on the A01 common clock. Each endpoint has
uncertainty tick. The worker's unobserved first read and polling latency
must not be inferred from nominal RTOS sleeps.
"""
from inspect_run import check
from sd_start import ERRORS


def empty():
    return dict(slower=0, seated=0, ceiling=20000, interrupted=0, errno=None, errors=0)


class Recovery:
    def __init__(self, tick):
        self.pair = 2*tick
        self.expected = empty()
        self.slow = False
        self.used = False

    def attempt(self, length):
        # The lower clock is counted at begin(), never at detect or enable.
        if length < 3:
            self.expected['interrupted'] += 1
            self.slow = False
            if self.used:
                # A missed top-of-loop HIGH after a short interruption can
                # leave the one-shot set. Do not infer a fresh entitlement.
                self.used = None
            return
        self.expected['ceiling'] = 10000 if self.slow else 20000
        self.expected['slower'] += int(self.slow)

    def failed(self, attempt, length, off, abort, opening, contacts, next_detect):
        """Return the earliest next detect, including both endpoint errors."""
        pair = self.pair
        shutdown = max(off, abort)
        prior = shutdown + 150 + pair
        removed = opening is not None and opening < next_detect
        if removed:
            # A cluster of unresolved openings cannot be ascribed to a
            # particular read. Require one resolved absence and reinsertion.
            edges = [start for start, _ in contacts if opening < start <= next_detect+pair]
            check(len(edges) == 1 and opening+pair <= edges[0] <= next_detect-pair,
                  'SD uncertain reinsertion')
            closed, = edges
        if length == 3:
            if self.slow:
                # begin failed at 10 MHz. No file was opened. The common
                # failure path stores the cleared errno and parks for removal.
                check(removed, 'second mount failure needs removal')
                self.expected.update(errno=None, errors=self.expected['errors']+1)
                prior = max(prior, opening+150+pair)
                self.used = False
            elif removed:
                # A failed 20 MHz initialization has its own 150 ms monitor.
                # Its cancellation counts as an interrupted insertion.
                check(opening > shutdown+pair and opening+pair < off+150
                      and closed-opening >= 5+pair, 'SD ambiguous initialization interruption')
                self.expected['interrupted'] += 1
            self.slow = not removed
            return prior

        cause = attempt.get('media_error')
        check(isinstance(cause, str) and cause, 'missing media error')
        check(cause in ERRORS, 'SD unsupported media errno')
        self.expected.update(errno=cause, errors=self.expected['errors']+1)
        eligible = cause in ('ETIMEDOUT','EAGAIN')
        if eligible:
            check(self.used is not None, 'SD ambiguous retry history')
        if not eligible or self.used:
            check(removed, 'unauthorized seated media retry')
            self.used = self.slow = False
            return max(prior, opening+150+pair)

        if removed:
            # Counterfactuals independent of UART. A HIGH at the entry
            # decision would require a *new* 150 ms after that opening.
            # A missed pulse or completed backoff needs at least 500 ms.
            # Demand strict separation even with errors in our favor.
            check(opening > shutdown+pair and closed-opening >= 5+pair
                  and next_detect-opening+pair < 150
                  and next_detect-min(off,abort)+pair < 500,
                  'SD ambiguous backoff entry or cancellation')
        else:
            prior = shutdown+500+pair
        self.expected['seated'] += 1
        self.slow = self.used = not removed
        return prior
