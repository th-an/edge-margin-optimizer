from __future__ import annotations

import os
from datetime import UTC, datetime

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from ..shared.config_loader import get_config
from ..shared.exceptions import WeatherConnectorError
from ..shared.logging_config import get_logger
from ..shared.models import WeatherAlert

logger = get_logger(__name__)


class WeatherConnector:
    def __init__(self, api_url: str | None = None) -> None:
        config = get_config()
        self.api_url = api_url or config.weather.api_url
        self.api_key = os.environ.get(config.weather.api_key_env, "")
        self.retry_attempts = config.scraping.retry_attempts
        self.retry_delay = config.scraping.retry_delay_seconds
        self._client = httpx.Client(timeout=10)

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type((httpx.TimeoutException, httpx.NetworkError)),
        reraise=True,
    )
    def fetch_alerts(self, lat: float, lon: float) -> list[WeatherAlert]:
        if not self.api_key:
            logger.warning("no OPENWEATHER_API_KEY set — returning empty alerts")
            return []

        try:
            # Use free Current Weather API instead of paid One Call 3.0
            current_weather_url = "https://api.openweathermap.org/data/2.5/weather"
            response = self._client.get(
                current_weather_url,
                params={
                    "lat": lat,
                    "lon": lon,
                    "appid": self.api_key,
                    "units": "metric",
                },
            )
            if response.status_code == 401:
                logger.warning("OpenWeatherMap API key is invalid — returning empty alerts")
                return []
            response.raise_for_status()
            data = response.json()
            
            # Convert current weather to a WeatherAlert format
            weather = data.get("weather", [{}])[0]
            main = data.get("main", {})
            wind = data.get("wind", {})
            rain = data.get("rain", {})
            
            alert = WeatherAlert(
                alert_id=str(data.get("id", "")),
                region=data.get("name", "unknown"),
                description=weather.get("description", "clear sky"),
                severity="normal",
                precipitation_mm=rain.get("1h", 0.0),
                temperature_c=main.get("temp", 20.0),
                wind_speed_kmh=wind.get("speed", 0.0) * 3.6,  # m/s to km/h
                issued_at=datetime.now(tz=UTC),
                valid_until=datetime.now(tz=UTC),
            )
            return [alert]
        except httpx.HTTPError as e:
            logger.warning(f"Weather API request failed: {e} — returning empty alerts")
            return []

    def get_weather_description(self, alerts: list[WeatherAlert]) -> str:
        if not alerts:
            return "clear and mild conditions"
        severities = [a.severity for a in alerts]
        precip = sum(a.precipitation_mm for a in alerts)
        desc_parts = []
        if "extreme" in severities or "severe" in severities:
            desc_parts.append("severe weather warning")
        if precip > 10:
            desc_parts.append("heavy precipitation")
        elif precip > 2:
            desc_parts.append("moderate rain")
        if not desc_parts:
            desc_parts.append(alerts[0].description.lower())
        return ", ".join(desc_parts)

    def close(self) -> None:
        self._client.close()
