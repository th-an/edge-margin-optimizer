from __future__ import annotations

from pathlib import Path

from ..shared.logging_config import get_logger
from ..shared.models import CompetitorPrice

logger = get_logger(__name__)


def write_jsonl(records: list[CompetitorPrice], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "a") as f:
        for record in records:
            f.write(record.model_dump_json() + "\n")
    logger.info("wrote competitor prices", path=str(output_path), count=len(records))


def read_jsonl(input_path: Path) -> list[CompetitorPrice]:
    records: list[CompetitorPrice] = []
    if not input_path.exists():
        return records
    with open(input_path) as f:
        for line in f:
            line = line.strip()
            if line:
                records.append(CompetitorPrice.model_validate_json(line))
    return records
