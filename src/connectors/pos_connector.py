from __future__ import annotations

from pathlib import Path

import pandas as pd

from ..shared.config_loader import get_config
from ..shared.exceptions import POSConnectorError
from ..shared.logging_config import get_logger
from ..shared.models import Category, POSRecord

logger = get_logger(__name__)


class POSConnector:
    def __init__(self, source_path: Path | None = None) -> None:
        if source_path:
            self.source_path = source_path
        else:
            config = get_config()
            self.source_path = Path(config.pos.csv_path)
            if not self.source_path.is_absolute():
                from ..shared.constants import PROJECT_ROOT
                self.source_path = PROJECT_ROOT / self.source_path

    def load_all(self) -> list[POSRecord]:
        if not self.source_path.exists():
            raise POSConnectorError(f"POS export not found: {self.source_path}")
        df = pd.read_parquet(self.source_path)
        return [POSRecord(**row) for row in df.to_dict(orient="records")]

    def load_by_category(self, category: Category) -> list[POSRecord]:
        if not self.source_path.exists():
            raise POSConnectorError(f"POS export not found: {self.source_path}")
        df = pd.read_parquet(self.source_path, filters=[("category", "==", category.value)])
        return [POSRecord(**row) for row in df.to_dict(orient="records")]
