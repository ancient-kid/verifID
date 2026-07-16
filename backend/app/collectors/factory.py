from app.config import settings
from app.collectors.base import BaseCollector
from app.collectors.mock import MockCollector
from app.collectors.rapidapi import RapidAPICollector
from app.collectors.playwright_collector import PlaywrightCollector

def get_collector() -> BaseCollector:
    """
    Instantiate the configured data collector based on application settings.
    """
    provider = settings.collector_provider.lower().strip()

    if provider == "rapidapi":
        return RapidAPICollector(api_key=settings.scraper_api_key)

    if provider == "playwright":
        return PlaywrightCollector()

    # Default to mock
    return MockCollector()
