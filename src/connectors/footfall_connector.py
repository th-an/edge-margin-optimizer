from __future__ import annotations

from pathlib import Path

import pandas as pd

from ..shared.config_loader import get_config
from ..shared.logging_config import get_logger
from ..shared.models import FootfallRecord

logger = get_logger(__name__)


class FootfallConnector:
    def __init__(self, source_path: Path | None = None) -> None:
        if source_path:
            self.source_path = source_path
        else:
            config = get_config()
            self.source_path = Path(config.footfall.csv_path)
            if not self.source_path.is_absolute():
                from ..shared.constants import PROJECT_ROOT
                self.source_path = PROJECT_ROOT / self.source_path

    def load_all(self) -> list[FootfallRecord]:
        if not self.source_path.exists():
            logger.warning("footfall data not found, returning empty list", path=str(self.source_path))
            return []
        df = pd.read_parquet(self.source_path)
        return [FootfallRecord(**row) for row in df.to_dict(orient="records")]

    def get_average_footfall(self, region: str | None = None) -> float:
        records = self.load_all()
        if not records:
            return 0.0
        if region:
            records = [r for r in records if r.region == region]
        if not records:
            return 0.0
        return sum(r.daily_visitors for r in records) / len(records)
