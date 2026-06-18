from __future__ import annotations

import time

from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from ..shared.config_loader import get_config
from ..shared.constants import E2B_WORK_DIR
from ..shared.exceptions import SandboxExecutionError, SandboxTimeoutError
from ..shared.logging_config import get_logger

logger = get_logger(__name__)


class E2BExecutor:
    """
    Executes agent-generated Python scripts in an isolated E2B Firecracker sandbox.

    Each invocation creates a FRESH microVM — no state persists between calls.
    Agent-generated code NEVER touches the host filesystem. This is THE security boundary.
    """

    def __init__(self) -> None:
        self._sandbox_module = None

    @property
    def sandbox(self):
        if self._sandbox_module is None:
            try:
                from e2b import Sandbox
                self._sandbox_module = Sandbox
            except ImportError as e:
                raise SandboxExecutionError(
                    "e2b SDK not installed. Run: pip install e2b"
                ) from e
        return self._sandbox_module

    @retry(
        stop=stop_after_attempt(2),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type(SandboxExecutionError),
        reraise=True,
    )
    def execute(
        self,
        script_code: str,
        csv_data: str,
        timeout: int | None = None,
    ) -> str:
        config = get_config()
        timeout = timeout or config.sandbox.timeout_seconds

        logger.info("creating e2b sandbox", template=config.sandbox.template)
        sb = self.sandbox.create(template=config.sandbox.template)

        try:
            input_path = f"{E2B_WORK_DIR}/input.csv"
            script_path = f"{E2B_WORK_DIR}/elasticity.py"
            output_path = f"{E2B_WORK_DIR}/result.json"

            sb.files.write(input_path, csv_data.encode())
            sb.files.write(script_path, script_code.encode())

            logger.info("executing script in sandbox")
            start = time.monotonic()
            result = sb.commands.run(
                f"python {script_path} --input {input_path} --output {output_path}",
                timeout=timeout
            )

            elapsed = (time.monotonic() - start) * 1000
            logger.info("sandbox execution complete", elapsed_ms=round(elapsed))

            if result.exit_code != 0:
                raise SandboxExecutionError(
                    f"Sandbox script exited with code {result.exit_code}: {result.stderr}"
                )

            result_bytes = sb.files.read(output_path)
            return result_bytes if isinstance(result_bytes, str) else result_bytes.decode()

        except TimeoutError as e:
            raise SandboxTimeoutError(f"Sandbox execution timed out after {timeout}s") from e
        except SandboxExecutionError:
            raise
        except Exception as e:
            raise SandboxExecutionError(f"Sandbox execution failed: {e}") from e
        finally:
            try:
                sb.close()
            except Exception:
                pass
