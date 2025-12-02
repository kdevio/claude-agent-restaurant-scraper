"""
Claude Agent SDK Scraper Module - Multi-Stage Pipeline

This module provides a 3-stage restaurant scraper implementation using Claude Agent SDK:
- URL Discovery: Find restaurant URLs via Google search
- Restaurant Scrape: Scrape restaurant pages for contact info and menus
- File Parsing: Extract structured menu data from captured files

Main components:
- pipeline_prompts: Stage-specific prompts for URL discovery, restaurant scrape, and file parsing
- pipeline_orchestration: High-level pipeline coordination
- stages/: Stage-specific implementations
- utils/: Reusable utilities (agent execution, logging, cache, MCP, cost estimation, etc.)
- config: Centralized configuration and constants
"""

from .config.mcp import get_mcp_server_configs

from .config.prompts import (
    get_url_discovery_prompt,
    get_restaurant_scrape_prompt,
    get_file_parsing_prompt,
)

from .config.tools import (
    get_url_discovery_tools,
    get_restaurant_scrape_tools,
    get_file_parsing_tools,
)

from .config import (
    DEFAULT_MODEL,
    HAIKU_MODEL,
    DEFAULT_MAX_COST_USD,
    DEFAULT_MAX_TURNS,
    DEFAULT_MAX_WORKERS,
)

from .utils.pdf_processor import (
    split_pdf_to_pages,
    should_split_pdf,
)

__all__ = [
    # Utilities
    "get_mcp_server_configs",
    # Pipeline prompts
    "get_url_discovery_prompt",
    "get_restaurant_scrape_prompt",
    "get_file_parsing_prompt",
    "get_url_discovery_tools",
    "get_restaurant_scrape_tools",
    "get_file_parsing_tools",
    # Configuration
    "DEFAULT_MODEL",
    "HAIKU_MODEL",
    "DEFAULT_MAX_COST_USD",
    "DEFAULT_MAX_TURNS",
    "DEFAULT_MAX_WORKERS",
    # PDF utilities
    "split_pdf_to_pages",
    "should_split_pdf",
]
