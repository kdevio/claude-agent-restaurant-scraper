"""
Configuration constants for the scraping pipeline.

Only contains constants that are actually used in the codebase.
"""

# Model configuration
DEFAULT_MODEL = "claude-sonnet-4-5-20250929"
HAIKU_MODEL = "claude-haiku-4-20250514"

# Cost and budget settings
DEFAULT_MAX_COST_USD = 5.0
DEFAULT_MAX_TURNS = None  # None = unlimited turns

# Parallelism configuration
DEFAULT_MAX_WORKERS = 5  # Maximum parallel workers for file parsing stage
