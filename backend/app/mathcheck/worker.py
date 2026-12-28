"""Runs checks in a separate process and stops any that take too long."""

import multiprocessing as mp
import threading
from multiprocessing.connection import wait
from typing import Any

from app.mathcheck.check import Result, check_claim
from app.mathcheck.steps import check_step
from app.models import ClaimStatus

JOBS = {"claim": check_claim, "step": check_step}


def _loop(conn):
    while True:
        try:
            job, args = conn.recv()
        except EOFError:
            return
        try:
            conn.send(JOBS[job](*args))
        except Exception as e:  # a crash is never a confirmation
            conn.send(Result(ClaimStatus.unverifiable, f"The check failed: {type(e).__name__}"))


class Checker:
    def __init__(self, timeout: float = 5.0):
        self.timeout, self._lock, self._proc = timeout, threading.Lock(), None

    def _start(self):
        ctx = mp.get_context("spawn")
        self._conn, child = ctx.Pipe()
        self._proc = ctx.Process(target=_loop, args=(child,), daemon=True)
        self._proc.start()
        child.close()
        try:
            self._conn.send(("claim", ("identity", "1", "1", [])))  # wait until SymPy has loaded
            if self._answer(60) is None:
                raise EOFError
        except (EOFError, OSError) as e:
            self.close()
            raise RuntimeError("The math checker couldn't start.") from e

    def _answer(self, timeout: float) -> Result | None:
        """The next result, or None if time runs out. Raises EOFError at once if the worker is dead."""
        ready = wait([self._conn, self._proc.sentinel], timeout)
        if self._conn in ready:
            return self._conn.recv()
        if ready:
            raise EOFError
        return None

    def run(self, job: str, *args: Any) -> Result:
        with self._lock:
            if self._proc is None or not self._proc.is_alive():
                self._start()
            try:
                self._conn.send((job, args))
                if (answer := self._answer(self.timeout)) is not None:
                    return answer
            except (EOFError, OSError):
                self.close()
                return Result(ClaimStatus.unverifiable, "The check stopped unexpectedly.")
            self.close()
            return Result(ClaimStatus.unverifiable, f"The check took longer than {self.timeout:g} seconds.")

    def close(self):
        if self._proc is not None:
            self._proc.kill()
            self._proc.join()
            self._proc = None
