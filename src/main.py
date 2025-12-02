#!/usr/bin/env python
"""
Multi-stage pipeline orchestration for Claude Agent SDK restaurant scraper.

This script orchestrates a 3-stage scraping pipeline:
- URL Discovery: Find restaurant URLs via Google search
- Restaurant Scrape: Scrape restaurant pages for contact info and menus (SEQUENTIAL)
- File Parsing: Extract structured data from captured menus (PARALLEL)
"""

import asyncio
import argparse
import logging
from pathlib import Path

from src.orchestrator import run_pipeline, _detect_cache_dir, _load_search_query_from_cache

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def main() -> None:
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Multi-stage restaurant scraper pipeline with automatic caching"
    )
    parser.add_argument(
        "--query",
        help="Google search query (required for new runs)"
    )
    parser.add_argument(
        "--max-restaurants",
        type=int,
        default=3,
        help="Maximum number of restaurants to scrape (default: 3)"
    )
    parser.add_argument(
        "--output-dir",
        default="data",
        help="Output directory (creates timestamped subdir for new runs, or uses cache if existing run)"
    )
    parser.add_argument(
        "--model",
        default="claude-sonnet-4-5-20250929",
        help="Claude model to use (default: claude-sonnet-4-5-20250929)"
    )
    parser.add_argument(
        "--max-turns",
        type=int,
        default=None,
        help="Max turns per agent (default: None/unlimited)"
    )
    parser.add_argument(
        "--max-cost",
        type=float,
        default=5.0,
        help="Maximum cost in USD (default: $5.00)"
    )
    parser.add_argument(
        "--max-workers",
        type=int,
        default=5,
        help="Max parallel workers for File Parsing stage (Restaurant Scrape is always sequential)"
    )

    args = parser.parse_args()

    output_path = Path(args.output_dir)

    # Detect if this is a cache run or new run
    cache_dir = _detect_cache_dir(output_path)

    if cache_dir:
        # Using cache from existing run
        output_base_dir = output_path.parent

        # Try to load search query from cache, otherwise use --query argument
        search_query = _load_search_query_from_cache(cache_dir)
        if not search_query:
            search_query = args.query
            if not search_query:
                parser.error("--query is required (could not load from cache)")

        logger.info(f"Using cache directory with search query: {search_query}")
    else:
        # New run - output_path is the base directory
        output_base_dir = output_path
        search_query = args.query

        if not search_query:
            parser.error("--query is required for new runs")

    asyncio.run(run_pipeline(
        search_query=search_query,
        num_restaurants=args.max_restaurants,
        output_base_dir=output_base_dir,
        model=args.model,
        max_turns=args.max_turns,
        max_cost_usd=args.max_cost,
        max_workers=args.max_workers,
        cache_dir=cache_dir
    ))


if __name__ == "__main__":
    main()
