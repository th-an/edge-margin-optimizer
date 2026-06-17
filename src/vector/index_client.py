from __future__ import annotations

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from ..shared.config_loader import get_config
from ..shared.models import AnalogueRequest, AnalogueResponse, AnalogueResult
from ..shared.exceptions import IndexNotReadyError, IndexQueryError
from ..shared.logging_config import get_logger

logger = get_logger(__name__)


class IndexClient:
    def __init__(self, host: str | None = None, port: int | None = None) -> None:
        config = get_config()
        self.host = host or config.vector.index_host
        self.port = port or config.vector.index_port
        self.base_url = f"http://{self.host}:{self.port}"
        self._client = httpx.Client(timeout=10)

    def health(self) -> bool:
        try:
            resp = self._client.get(f"{self.base_url}/health", timeout=5)
            return resp.status_code == 200
        except httpx.HTTPError:
            return False

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=5),
        retry=retry_if_exception_type((httpx.TimeoutException, httpx.NetworkError)),
        reraise=True,
    )
    def find_analogues(self, request: AnalogueRequest, k: int = 5) -> list[AnalogueResult]:
        try:
            resp = self._client.post(
                f"{self.base_url}/query",
                json={"context": request.model_dump(), "k": k},
            )
            if resp.status_code == 503:
                raise IndexNotReadyError("FAISS index is not loaded")
            resp.raise_for_status()
            data = AnalogueResponse(**resp.json())
            return data.analogues
        except httpx.ConnectError as e:
            raise IndexNotReadyError(f"FAISS index server unreachable at {self.base_url}") from e
        except httpx.HTTPStatusError as e:
            raise IndexQueryError(f"Index query failed: {e.response.status_code}") from e

    def close(self) -> None:
        self._client.close()
