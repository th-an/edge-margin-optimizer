from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent

DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
INDEX_DIR = DATA_DIR / "index"
OUTPUTS_DIR = DATA_DIR / "outputs"

CONFIG_DIR = PROJECT_ROOT / "config"
SETTINGS_PATH = CONFIG_DIR / "settings.yaml"
CATEGORIES_PATH = CONFIG_DIR / "categories.yaml"
COMPETITORS_PATH = CONFIG_DIR / "competitors.yaml"

FAISS_INDEX_PATH = INDEX_DIR / "analogues.faiss"
FAISS_METADATA_PATH = INDEX_DIR / "metadata.pkl"

COMPETITOR_PRICES_FILE = RAW_DIR / "competitor_prices.jsonl"
POS_EXPORT_FILE = PROCESSED_DIR / "pos_export.parquet"
WEATHER_ALERTS_FILE = RAW_DIR / "weather_alerts.jsonl"
FOOTFALL_FILE = PROCESSED_DIR / "footfall.parquet"

E2B_WORK_DIR = "/tmp"

OPTIMIZATION_TEMPLATE = "optimization.py.j2"
