"""
Stage-specific implementations for the multi-stage scraping pipeline.

Pipeline stages:
1. url_discovery: Find restaurant URLs via Google search
2. restaurant_scrape: Scrape restaurant pages (HTML/PDF/screenshots) using Playwright
3. file_parsing: Extract structured menu data from captured content
"""

from src.stages.url_discovery import run_url_discovery
from src.stages.restaurant_scrape import run_restaurant_scrape
from src.stages.file_parsing import run_file_parsing

__all__ = [
    "run_url_discovery",
    "run_restaurant_scrape",
    "run_file_parsing",
]
