from datetime import UTC, datetime
from enum import StrEnum
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class Category(StrEnum):
    OUTERWEAR = "outerwear"
    SPORTSWEAR = "sportswear"
    ACCESSORIES = "accessories"


class PlaywrightConfig(BaseModel):
    headless: bool = True
    timeout_ms: int = 30000
    max_concurrent_pages: int = 3
    user_agent: str = (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
    )


class ScrapingConfig(BaseModel):
    playwright: PlaywrightConfig = Field(default_factory=PlaywrightConfig)
    output_dir: str = "data/raw"
    retry_attempts: int = 3
    retry_delay_seconds: int = 5


class POSConfig(BaseModel):
    type: str = "csv"
    csv_path: str = "data/processed/pos_export.parquet"
    date_column: str = "sale_date"
    sku_column: str = "sku"
    price_column: str = "unit_price"
    quantity_column: str = "quantity_sold"


class WeatherConfig(BaseModel):
    api_url: str = "https://api.openweathermap.org/data/2.5/weather"
    api_key_env: str = "OPENWEATHER_API_KEY"
    regions: list[str] = Field(
        default_factory=lambda: ["northeast", "midwest", "southeast", "west"]
    )
    poll_interval_minutes: int = 60
    lat: float = 40.7128
    lon: float = -74.0060


class FootfallConfig(BaseModel):
    source: str = "csv"
    csv_path: str = "data/processed/footfall.parquet"


class VectorConfig(BaseModel):
    embedding_model: str = "all-MiniLM-L6-v2"
    index_dim: int = 384
    index_host: str = "127.0.0.1"
    index_port: int = 8765
    top_k_analogues: int = 5
    similarity_threshold: float = 0.6


class SandboxConfig(BaseModel):
    template: str = "base"
    timeout_seconds: int = 30
    memory_mb: int = 512


class EngineConfig(BaseModel):
    max_workers: int | None = None
    category_timeout_seconds: int = 120


class ElasticityConfig(BaseModel):
    default_elasticity: float = -1.5
    min_markdown_pct: float = 5.0
    max_markdown_pct: float = 50.0
    revenue_impact_min_significant: float = 100.0


class OutputConfig(BaseModel):
    markdown_path: str = "data/outputs/recommendations.md"
    csv_path: str = "data/outputs/markdown_prices.csv"
    include_charts: bool = False


class AgentConfig(BaseModel):
    provider: str = "anthropic"
    model_id: str = "anthropic/claude-3-5-sonnet-20241022"
    api_key_env: str = "ANTHROPIC_API_KEY"
    max_steps: int = 10


class CategoryDefinition(BaseModel):
    name: str
    product_families: list[str] = Field(default_factory=list)
    seasonal_peak: str = ""
    typical_elasticity_range: list[float] = Field(default_factory=lambda: [-2.0, -0.5])
    margin_threshold_pct: float = 30.0


class CompetitorSelectorConfig(BaseModel):
    product_card: str = ""
    product_name: str = ""
    price: str = ""
    original_price: str = ""


class CompetitorConfig(BaseModel):
    name: str
    base_url: str
    category_urls: dict[str, str] = Field(default_factory=dict)
    selectors: CompetitorSelectorConfig = Field(default_factory=CompetitorSelectorConfig)
    currency: str = "USD"


class AppConfig(BaseModel):
    scraping: ScrapingConfig = Field(default_factory=ScrapingConfig)
    pos: POSConfig = Field(default_factory=POSConfig)
    weather: WeatherConfig = Field(default_factory=WeatherConfig)
    footfall: FootfallConfig = Field(default_factory=FootfallConfig)
    vector: VectorConfig = Field(default_factory=VectorConfig)
    sandbox: SandboxConfig = Field(default_factory=SandboxConfig)
    engine: EngineConfig = Field(default_factory=EngineConfig)
    elasticity: ElasticityConfig = Field(default_factory=ElasticityConfig)
    output: OutputConfig = Field(default_factory=OutputConfig)
    agent: AgentConfig = Field(default_factory=AgentConfig)
    categories: list[CategoryDefinition] = Field(default_factory=list)
    competitors: list[CompetitorConfig] = Field(default_factory=list)


class CompetitorPrice(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    competitor_name: str
    product_name: str
    sku: str
    category: Category
    price: float = Field(ge=0)
    currency: str = "USD"
    url: str
    scraped_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    raw_html_hash: str | None = None


class POSRecord(BaseModel):
    sku: str
    product_name: str
    category: Category
    current_price: float = Field(ge=0)
    current_quantity_sold: int = Field(ge=0)
    cost_price: float = Field(ge=0)
    historical_avg_daily_sales: float = Field(ge=0)
    stock_on_hand: int = Field(ge=0)


class WeatherAlert(BaseModel):
    alert_id: str
    region: str
    description: str
    severity: str
    precipitation_mm: float = Field(ge=0)
    temperature_c: float
    wind_speed_kmh: float = Field(ge=0)
    issued_at: datetime
    valid_until: datetime


class FootfallRecord(BaseModel):
    store_id: str
    date: datetime
    daily_visitors: int = Field(ge=0)
    region: str


class AnalogueRequest(BaseModel):
    weather_description: str
    footfall_avg: float = Field(ge=0)
    month: int = Field(ge=1, le=12)
    category: Category | None = None


class AnalogueResult(BaseModel):
    date: str
    weather_description: str
    footfall_avg: float
    markdown_pct: float
    elasticity_observed: float
    revenue_impact: float
    category: Category
    similarity_score: float


class AnalogueResponse(BaseModel):
    analogues: list[AnalogueResult]


class CategoryTask(BaseModel):
    category: Category
    skus: list[str]
    competitor_prices: list[CompetitorPrice]
    pos_records: list[POSRecord]
    analogues: list[AnalogueResult]


class ElasticityOutput(BaseModel):
    sku: str
    category: Category
    current_price: float
    competitor_avg_price: float
    price_elasticity: float
    optimal_price: float
    optimal_markdown_pct: float
    forecasted_quantity: int
    revenue_impact: float
    confidence: float = Field(ge=0, le=1)


class OptimizationResult(BaseModel):
    category: Category
    results: list[ElasticityOutput]
    aggregated_revenue_impact: float
    execution_time_ms: float
    error: str | None = None


class PipelineReport(BaseModel):
    run_id: UUID = Field(default_factory=uuid4)
    started_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    completed_at: datetime | None = None
    categories_processed: list[Category] = Field(default_factory=list)
    results: list[OptimizationResult] = Field(default_factory=list)
    total_revenue_impact: float = 0.0
    errors: list[str] = Field(default_factory=list)
