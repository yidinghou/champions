"""For tests that need champions-rs: build it once, or skip them with the reason."""
import functools
import unittest

from champions import rustbin


@functools.lru_cache(maxsize=None)
def why_not():
    """Why the Rust binary can't be used here, or None. With cargo it is built first, so no test meets a stale one."""
    reason = rustbin.unavailable()
    if reason is None:
        rustbin.build()
    return reason


def needs_rust(test):
    return unittest.skipIf(why_not(), str(why_not()))(test)
