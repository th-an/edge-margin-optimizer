from __future__ import annotations

from pathlib import Path

import yaml

from .constants import CATEGORIES_PATH, COMPETITORS_PATH, SETTINGS_PATH
from .logging_config import get_logger
from .models import (
    AppConfig,
    CategoryDefinition,
    CompetitorConfig,
    CompetitorSelectorConfig,
)

logger = get_logger(__name__)

_config: AppConfig | None = None


def load_config(
    settings_path: Path | None = None,
    categories_path: Path | None = None,
    competitors_path: Path | None = None,
) -> AppConfig:
    global _config
    if _config is not None:
        return _config

    settings_path = settings_path or SETTINGS_PATH
    categories_path = categories_path or CATEGORIES_PATH
    competitors_path = competitors_path or COMPETITORS_PATH

    settings_data = {}
    if settings_path.exists():
        with open(settings_path) as f:
            settings_data = yaml.safe_load(f) or {}
        logger.info("loaded settings", path=str(settings_path))
    else:
        logger.warning("settings.yaml not found, using defaults", path=str(settings_path))

    categories = []
    if categories_path.exists():
        with open(categories_path) as f:
            cat_data = yaml.safe_load(f) or {}
        categories = [
            CategoryDefinition(**c) for c in cat_data.get("categories", [])
        ]
        logger.info("loaded categories", count=len(categories), path=str(categories_path))

    competitors = []
    if competitors_path.exists():
        with open(competitors_path) as f:
            comp_data = yaml.safe_load(f) or {}
        for c in comp_data.get("competitors", []):
            selectors = CompetitorSelectorConfig(**c.pop("selectors", {}))
            competitors.append(CompetitorConfig(selectors=selectors, **c))
        logger.info("loaded competitors", count=len(competitors), path=str(competitors_path))

    _config = AppConfig(
        **settings_data,
        categories=categories,
        competitors=competitors,
    )

    logger.info("configuration loaded successfully")
    return _config


def get_config() -> AppConfig:
    if _config is None:
        return load_config()
    return _config


def reset_config() -> None:
    global _config
    _config = None
