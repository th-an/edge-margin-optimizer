from __future__ import annotations

import signal
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor

from ..shared.config_loader import get_config
from ..shared.exceptions import DispatchError
from ..shared.logging_config import get_logger

logger = get_logger(__name__)


class CategorySupervisor:
    def __init__(self, timeout_seconds: int | None = None) -> None:
        self.timeout_seconds = timeout_seconds or get_config().engine.category_timeout_seconds

    def run_with_timeout(self, fn: Callable, *args, **kwargs):
        with ThreadPoolExecutor(max_workers=1) as executor:
            future: Future = executor.submit(fn, *args, **kwargs)
            try:
                return future.result(timeout=self.timeout_seconds)
            except TimeoutError:
                future.cancel()
                raise DispatchError(
                    f"Category execution exceeded timeout of {self.timeout_seconds}s"
                )

    @staticmethod
    def register_signal_handlers() -> None:
        def handler(signum, frame):
            logger.info("received shutdown signal", signal=signum)
            raise SystemExit(0)

        signal.signal(signal.SIGTERM, handler)
        signal.signal(signal.SIGINT, handler)
