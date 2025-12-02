"""
Configuration package for the scraping pipeline.

Exports only the constants and functions that are actually used in the codebase.
"""

from .constants import (
    DEFAULT_MODEL,
    HAIKU_MODEL,
    DEFAULT_MAX_COST_USD,
    DEFAULT_MAX_TURNS,
    DEFAULT_MAX_WORKERS,
)

from .mcp import (
    get_mcp_server_configs,
)

from .prompts import (
    get_url_discovery_prompt,
    get_restaurant_scrape_prompt,
    get_file_parsing_prompt,
)

from .tools import (
    get_url_discovery_tools,
    get_restaurant_scrape_tools,
    get_file_parsing_tools,
)

__all__ = [
    # Constants (used by main.py, orchestrator.py)
    "DEFAULT_MODEL",
    "HAIKU_MODEL",
    "DEFAULT_MAX_COST_USD",
    "DEFAULT_MAX_TURNS",
    "DEFAULT_MAX_WORKERS",
    # MCP configuration (used by stages)
    "get_mcp_server_configs",
    # Prompts (used by stages)
    "get_url_discovery_prompt",
    "get_restaurant_scrape_prompt",
    "get_file_parsing_prompt",
    # Tools (used by stages)
    "get_url_discovery_tools",
    "get_restaurant_scrape_tools",
    "get_file_parsing_tools",
]
