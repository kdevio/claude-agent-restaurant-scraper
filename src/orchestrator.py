"""
Pipeline orchestration for the multi-stage scraping pipeline.

Coordinates execution of all three stages:
1. URL Discovery: Find restaurant URLs via Google search
2. Restaurant Scrape: Scrape restaurant pages for contact info and menus
3. File Parsing: Extract structured data from captured menus
"""

import asyncio
import json
import logging
import shutil
from datetime import datetime
from pathlib import Path

from src.stages import run_url_discovery, run_restaurant_scrape, run_file_parsing
from src.stages.url_discovery import load_cache as load_url_discovery_cache
from src.stages.restaurant_scrape import load_cache as load_restaurant_scrape_cache
from src.stages.file_parsing import is_parsing_complete

logger = logging.getLogger(__name__)


# ==============================================================================
# Private Helper Functions - Metadata Aggregation
# ==============================================================================

def _aggregate_restaurant_scrape_metadata(
    scrape_dir: Path,
    scrape_results: list[dict],
    total_cost: float
) -> tuple[int, int]:
    """
    Aggregate metadata from all Restaurant Scrape tasks.

    Args:
        scrape_dir: Base restaurant_scrape directory
        scrape_results: List of results from restaurant scrape tasks
        total_cost: Total cost for this stage

    Returns:
        Tuple of (total_restaurants, successful_restaurants)
    """
    outputs_dir = scrape_dir / "outputs"
    metadata_dir = scrape_dir / "metadata"

    aggregated_tool_calls = []
    aggregated_agent_text = []
    successful_restaurants = 0

    for result in scrape_results:
        if "error" in result:
            continue

        restaurant_index = result["restaurant_index"]
        restaurant_dir = outputs_dir / f"restaurant_{restaurant_index}"
        restaurant_metadata_dir = restaurant_dir / "metadata"

        # Check if restaurant was marked as successful
        if (restaurant_metadata_dir / "_SUCCESS").exists():
            successful_restaurants += 1

            # Aggregate tool calls
            tool_calls_file = restaurant_metadata_dir / "tool_calls.json"
            if tool_calls_file.exists():
                with open(tool_calls_file, "r") as f:
                    restaurant_tool_calls = json.load(f)
                    aggregated_tool_calls.append(restaurant_tool_calls)

            # Aggregate agent text
            agent_text_file = restaurant_metadata_dir / "agent_text.json"
            if agent_text_file.exists():
                with open(agent_text_file, "r") as f:
                    restaurant_agent_text = json.load(f)
                    aggregated_agent_text.append(restaurant_agent_text)

    # Save aggregated metadata
    summary_tool_calls = metadata_dir / "tool_calls.json"
    with open(summary_tool_calls, "w") as f:
        json.dump({
            "stage": "restaurant_scrape_summary",
            "timestamp": datetime.now().isoformat(),
            "total_restaurants": len(scrape_results),
            "successful_restaurants": successful_restaurants,
            "total_cost_usd": total_cost,
            "restaurants": aggregated_tool_calls
        }, f, indent=2)

    summary_agent_text = metadata_dir / "agent_text.json"
    with open(summary_agent_text, "w") as f:
        json.dump({
            "stage": "restaurant_scrape_summary",
            "timestamp": datetime.now().isoformat(),
            "total_restaurants": len(scrape_results),
            "successful_restaurants": successful_restaurants,
            "restaurants": aggregated_agent_text
        }, f, indent=2)

    # Only create _SUCCESS if all restaurants succeeded
    if successful_restaurants == len(scrape_results):
        success_file = metadata_dir / "_SUCCESS"
        success_file.touch()
        logger.info(f"Restaurant Scrape completed successfully: {successful_restaurants}/{len(scrape_results)} restaurants")
    else:
        logger.warning(f"Restaurant Scrape partially completed: {successful_restaurants}/{len(scrape_results)} restaurants succeeded")

    return len(scrape_results), successful_restaurants


def _aggregate_file_parsing_metadata(
    parsing_dir: Path,
    parsing_results: list[dict],
    total_cost: float,
    total_menus: int
) -> tuple[int, int]:
    """
    Aggregate metadata from all File Parsing tasks.

    Args:
        parsing_dir: Base file_parsing directory
        parsing_results: List of results from parsing tasks
        total_cost: Total cost for this stage
        total_menus: Total number of menus processed

    Returns:
        Tuple of (total_menus, successful_menus)
    """
    outputs_dir = parsing_dir / "outputs"
    metadata_dir = parsing_dir / "metadata"

    aggregated_tool_calls = []
    aggregated_agent_text = []
    successful_menus = 0

    for result in parsing_results:
        if "error" in result:
            continue

        menu_index = result["menu_index"]
        menu_output_dir = result.get("menu_output_dir")
        if not menu_output_dir:
            continue

        menu_metadata_dir = menu_output_dir / "metadata"

        # Check if menu was marked as successful
        if (menu_metadata_dir / "_SUCCESS").exists():
            successful_menus += 1

            # Aggregate tool calls
            tool_calls_file = menu_metadata_dir / "tool_calls.json"
            if tool_calls_file.exists():
                with open(tool_calls_file, "r") as f:
                    menu_tool_calls = json.load(f)
                    aggregated_tool_calls.append(menu_tool_calls)

            # Aggregate agent text
            agent_text_file = menu_metadata_dir / "agent_text.json"
            if agent_text_file.exists():
                with open(agent_text_file, "r") as f:
                    menu_agent_text = json.load(f)
                    aggregated_agent_text.append(menu_agent_text)

    # Save aggregated metadata
    summary_tool_calls = metadata_dir / "tool_calls.json"
    with open(summary_tool_calls, "w") as f:
        json.dump({
            "stage": "file_parsing_summary",
            "timestamp": datetime.now().isoformat(),
            "total_menus": total_menus,
            "successful_menus": successful_menus,
            "total_cost_usd": total_cost,
            "menus": aggregated_tool_calls
        }, f, indent=2)

    summary_agent_text = metadata_dir / "agent_text.json"
    with open(summary_agent_text, "w") as f:
        json.dump({
            "stage": "file_parsing_summary",
            "timestamp": datetime.now().isoformat(),
            "total_menus": total_menus,
            "successful_menus": successful_menus,
            "menus": aggregated_agent_text
        }, f, indent=2)

    # Only create _SUCCESS if all menus succeeded
    if total_menus > 0 and successful_menus == total_menus:
        success_file = metadata_dir / "_SUCCESS"
        success_file.touch()
        logger.info(f"File Parsing completed successfully: {successful_menus}/{total_menus} menus")
    elif total_menus > 0:
        logger.warning(f"File Parsing partially completed: {successful_menus}/{total_menus} menus succeeded")
    else:
        logger.info("File Parsing: No menus to process")

    return total_menus, successful_menus


def _create_consolidated_tool_calls(
    output_dir: Path,
    search_query: str,
    cumulative_cost: float,
    num_restaurants: int,
    total_menus: int
):
    """
    Create consolidated tool_calls.json from all stages.

    Args:
        output_dir: Base output directory
        search_query: Search query used
        cumulative_cost: Total cost across all stages
        num_restaurants: Number of restaurants processed
        total_menus: Number of menus processed
    """
    consolidated_tool_calls = {
        "pipeline_execution": {
            "timestamp": datetime.now().isoformat(),
            "search_query": search_query,
            "total_cost_usd": cumulative_cost,
            "num_restaurants": num_restaurants,
            "total_menus": total_menus
        },
        "stages": {}
    }

    # Include URL Discovery tool calls
    discovery_tool_calls_file = output_dir / "url_discovery" / "metadata" / "tool_calls.json"
    if discovery_tool_calls_file.exists():
        with open(discovery_tool_calls_file, "r") as f:
            consolidated_tool_calls["stages"]["url_discovery"] = json.load(f)

    # Include Restaurant Scrape tool calls
    scrape_outputs_dir = output_dir / "restaurant_scrape" / "outputs"
    if scrape_outputs_dir.exists():
        scrape_calls = []
        for restaurant_dir in sorted(scrape_outputs_dir.glob("restaurant_*")):
            scrape_file = restaurant_dir / "metadata" / "tool_calls.json"
            if scrape_file.exists():
                with open(scrape_file, "r") as f:
                    scrape_calls.append(json.load(f))
        if scrape_calls:
            consolidated_tool_calls["stages"]["restaurant_scrape"] = scrape_calls

    # Include File Parsing tool calls
    parsing_outputs_dir = output_dir / "file_parsing" / "outputs"
    if parsing_outputs_dir.exists():
        parsing_calls = []
        for restaurant_dir in sorted(parsing_outputs_dir.glob("restaurant_*")):
            menus_dir = restaurant_dir / "menus"
            if menus_dir.exists():
                for menu_dir in menus_dir.rglob("*"):
                    if menu_dir.is_dir():
                        parsing_file = menu_dir / "metadata" / "tool_calls.json"
                        if parsing_file.exists():
                            with open(parsing_file, "r") as f:
                                parsing_calls.append(json.load(f))
        if parsing_calls:
            consolidated_tool_calls["stages"]["file_parsing"] = parsing_calls

    # Save consolidated tool calls
    tool_calls_file = output_dir / "tool_calls.json"
    with open(tool_calls_file, "w") as f:
        json.dump(consolidated_tool_calls, f, indent=2)

    logger.info(f"Saved consolidated tool calls: {tool_calls_file}")


# ==============================================================================
# Private Helper Functions - Cache Detection
# ==============================================================================

def _detect_cache_dir(output_path: Path) -> Path | None:
    """
    Detect if output_path contains a previous run to use as cache.

    Args:
        output_path: Path provided by user (could be base dir or existing run dir)

    Returns:
        Path to cache directory if detected, None for new run
    """
    # Check if this directory has stage subdirectories (indicates previous run)
    has_stages = (
        (output_path / "url_discovery").exists() or
        (output_path / "restaurant_scrape").exists() or
        (output_path / "file_parsing").exists()
    )

    if has_stages:
        logger.info(f"Detected existing run at {output_path} - will use cached results where available")
        return output_path

    return None


def _load_search_query_from_cache(cache_dir: Path) -> str | None:
    """
    Load the original search query from cached results.

    Args:
        cache_dir: Cache directory from previous run

    Returns:
        Search query if found, None otherwise
    """
    # Try to load from results.json first
    results_file = cache_dir / "results.json"
    if results_file.exists():
        try:
            with open(results_file, "r") as f:
                results = json.load(f)
                query = results.get("metadata", {}).get("search_query")
                if query:
                    logger.info(f"Loaded search query from cache: {query}")
                    return query
        except (json.JSONDecodeError, KeyError) as e:
            logger.warning(f"Failed to load search query from results.json: {e}")

    # Fallback: try tool_calls.json
    tool_calls_file = cache_dir / "tool_calls.json"
    if tool_calls_file.exists():
        try:
            with open(tool_calls_file, "r") as f:
                tool_calls = json.load(f)
                query = tool_calls.get("pipeline_execution", {}).get("search_query")
                if query:
                    logger.info(f"Loaded search query from tool_calls.json: {query}")
                    return query
        except (json.JSONDecodeError, KeyError) as e:
            logger.warning(f"Failed to load search query from tool_calls.json: {e}")

    logger.warning("Could not load search query from cache")
    return None


# ==============================================================================
# Private Helper Functions - Results Compilation
# ==============================================================================

def _compile_final_results(
    output_dir: Path,
    search_query: str,
    cumulative_cost: float,
    scrape_results: list[dict]
) -> dict:
    """
    Compile final results.json with complete consolidated data.

    Args:
        output_dir: Base output directory
        search_query: Search query used
        cumulative_cost: Total cost across all stages
        scrape_results: Results from restaurant scrape stage

    Returns:
        Complete results dictionary
    """
    logger.info("=" * 80)
    logger.info("COMPILING FINAL RESULTS")
    logger.info("=" * 80)

    results = {
        "metadata": {
            "scrape_date": datetime.now().isoformat() + "Z",
            "search_query": search_query,
            "total_cost_usd": cumulative_cost
        },
        "url_discovery": {
            "summary": {
                "total_restaurants": 0,
                "total_menus": 0,
                "total_items": 0
            },
            "tool_calls": None
        },
        "restaurant_scrape": {
            "restaurants": []
        },
        "file_parsing": {
            "restaurants": []
        }
    }

    # Load URL Discovery tool calls
    discovery_tool_calls_file = output_dir / "url_discovery" / "metadata" / "tool_calls.json"
    if discovery_tool_calls_file.exists():
        with open(discovery_tool_calls_file, "r") as f:
            results["url_discovery"]["tool_calls"] = json.load(f)

    # File Parsing outputs directory
    parsing_outputs_dir = output_dir / "file_parsing" / "outputs"

    # Process each restaurant
    restaurant_index = 0
    for scrape_result in scrape_results:
        if "error" in scrape_result:
            continue

        restaurant_index += 1
        contact_info = scrape_result["contact_info"]

        # Restaurant Scrape data for this restaurant
        restaurant_data = {
            "index": restaurant_index,
            "name": contact_info.get("name"),
            "url": contact_info.get("url"),
            "phone": contact_info.get("phone"),
            "email": contact_info.get("email"),
            "address": contact_info.get("address"),
            "menus_summary": []
        }

        # Load Restaurant Scrape tool calls
        scrape_dir = output_dir / "restaurant_scrape" / "outputs" / f"restaurant_{restaurant_index}"
        scrape_tool_calls_file = scrape_dir / "metadata" / "tool_calls.json"
        if scrape_tool_calls_file.exists():
            with open(scrape_tool_calls_file, "r") as f:
                restaurant_data["tool_calls"] = json.load(f)

        # Process each menu - read from File Parsing outputs
        parsing_restaurant_dir = parsing_outputs_dir / f"restaurant_{restaurant_index}" / "menus"

        # Create File Parsing restaurant entry
        parsing_restaurant_data = {
            "restaurant_index": restaurant_index,
            "restaurant_name": contact_info.get("name"),
            "restaurant_url": contact_info.get("url"),
            "menus": []
        }

        if parsing_restaurant_dir.exists():
            # Iterate through each menu type directory
            for menu_type_dir in sorted(parsing_restaurant_dir.iterdir()):
                if not menu_type_dir.is_dir():
                    continue

                # File Parsing creates: file_parsing/outputs/restaurant_N/menus/{menu_type}/outputs/menu_items.json
                menu_items_file = menu_type_dir / "outputs" / "menu_items.json"
                # File Parsing copies metadata to: file_parsing/outputs/restaurant_N/menus/{menu_type}/inputs/metadata.json
                metadata_file = menu_type_dir / "inputs" / "metadata.json"

                if menu_items_file.exists() and metadata_file.exists():
                    with open(menu_items_file, "r") as f:
                        menu_items = json.load(f)
                    with open(metadata_file, "r") as f:
                        metadata = json.load(f)

                    menu_type = metadata.get("menu_type", "unknown")
                    items_count = len(menu_items.get("items", []))

                    # Add to restaurant menus summary (Restaurant Scrape)
                    restaurant_data["menus_summary"].append({
                        "type": menu_type,
                        "url": metadata.get("menu_url", ""),
                        "extraction_source": menu_items.get("extraction_source", "unknown"),
                        "items_count": items_count
                    })

                    # Load File Parsing tool calls for this menu
                    parsing_tool_calls = None
                    parsing_tool_calls_file = menu_type_dir / "metadata" / "tool_calls.json"
                    if parsing_tool_calls_file.exists():
                        with open(parsing_tool_calls_file, "r") as f:
                            parsing_tool_calls = json.load(f)

                    # Add complete menu data to File Parsing restaurant
                    menu_complete = {
                        "menu_type": menu_type,
                        "menu_url": metadata.get("menu_url", ""),
                        "extraction_source": menu_items.get("extraction_source", "unknown"),
                        "items_count": items_count,
                        "metadata": metadata,
                        "items": menu_items.get("items", []),
                        "tool_calls": parsing_tool_calls
                    }

                    parsing_restaurant_data["menus"].append(menu_complete)
                    results["url_discovery"]["summary"]["total_items"] += items_count

        # Add File Parsing restaurant data if it has menus
        if parsing_restaurant_data["menus"]:
            results["file_parsing"]["restaurants"].append(parsing_restaurant_data)

        results["restaurant_scrape"]["restaurants"].append(restaurant_data)
        results["url_discovery"]["summary"]["total_menus"] += len(restaurant_data["menus_summary"])

    results["url_discovery"]["summary"]["total_restaurants"] = len(results["restaurant_scrape"]["restaurants"])

    return results


def _save_results(output_dir: Path, results: dict):
    """
    Save compiled results to results.json.

    Args:
        output_dir: Base output directory
        results: Results dictionary to save
    """
    results_file = output_dir / "results.json"
    with open(results_file, "w") as f:
        json.dump(results, f, indent=2)

    logger.info(f"✅ Pipeline complete! Results saved to: {results_file}")
    logger.info(f"   Restaurants: {results['url_discovery']['summary']['total_restaurants']}")
    logger.info(f"   Total menus: {results['url_discovery']['summary']['total_menus']}")
    logger.info(f"   Total items: {results['url_discovery']['summary']['total_items']}")
    logger.info(f"   Total cost: ${results['metadata']['total_cost_usd']:.4f}")
    logger.info(f"   📊 Upload {results_file} to frontend/viewer.html for easy viewing!")


# ==============================================================================
# Stage Execution Functions
# ==============================================================================


async def execute_url_discovery_stage(
    search_query: str,
    num_restaurants: int,
    output_dir: Path,
    model: str,
    max_turns: int,
    max_cost_usd: float,
    use_cache: bool
) -> tuple[list[str], float]:
    """
    Execute or load cached URL Discovery stage.

    Args:
        search_query: Google search query
        num_restaurants: Number of restaurants to find
        output_dir: Base output directory
        model: Claude model to use
        max_turns: Maximum agent turns
        max_cost_usd: Maximum cost in USD
        use_cache: Whether to use cached results if available

    Returns:
        Tuple of (list of URLs, cost in USD)

    Raises:
        RuntimeError: If URL discovery fails
    """
    # Check cache
    if use_cache:
        urls = load_url_discovery_cache(output_dir)
        if urls:
            logger.info("Skipping URL Discovery (using cache)")
            return urls, 0.0

    # Run URL Discovery
    urls, discovery_cost = await run_url_discovery(
        search_query=search_query,
        num_restaurants=num_restaurants,
        output_dir=output_dir,
        model=model,
        max_turns=max_turns,
        max_cost_usd=max_cost_usd
    )

    if not urls:
        raise RuntimeError("URL Discovery failed: No URLs collected")

    return urls, discovery_cost


async def execute_restaurant_scrape_stage(
    urls: list[str],
    output_dir: Path,
    model: str,
    max_turns: int,
    use_cache: bool
) -> tuple[list[dict], float]:
    """
    Execute Restaurant Scrape stage with per-restaurant caching.

    IMPORTANT: Runs sequentially (not in parallel) due to Playwright MCP limitation.

    Args:
        urls: List of restaurant URLs to scrape
        output_dir: Base output directory
        model: Claude model to use
        max_turns: Maximum agent turns
        use_cache: Whether to use cached results if available

    Returns:
        Tuple of (list of scrape results, total cost in USD)
    """
    logger.info("=" * 80)
    logger.info("RESTAURANT SCRAPE STAGE")
    logger.info("=" * 80)

    # Create directory structure
    scrape_dir = output_dir / "restaurant_scrape"
    outputs_dir = scrape_dir / "outputs"
    metadata_dir = scrape_dir / "metadata"
    inputs_dir = scrape_dir / "inputs"

    outputs_dir.mkdir(parents=True, exist_ok=True)
    metadata_dir.mkdir(parents=True, exist_ok=True)
    inputs_dir.mkdir(parents=True, exist_ok=True)

    # Copy URLs from url_discovery outputs to restaurant_scrape inputs
    discovery_urls_file = output_dir / "url_discovery" / "outputs" / "urls.txt"
    scrape_urls_file = inputs_dir / "urls.txt"
    if discovery_urls_file.exists() and not scrape_urls_file.exists():
        shutil.copy2(discovery_urls_file, scrape_urls_file)
        logger.info("Copied urls.txt from url_discovery outputs to restaurant_scrape inputs")

    # MUST use semaphore with limit of 1 (Playwright only supports one session)
    semaphore = asyncio.Semaphore(1)

    async def scrape_with_semaphore(url, index):
        async with semaphore:
            restaurant_dir = outputs_dir / f"restaurant_{index}"

            # Check cache
            if use_cache:
                cached_result = load_restaurant_scrape_cache(restaurant_dir, index)
                if cached_result:
                    return cached_result

            # Run restaurant scrape
            return await run_restaurant_scrape(
                restaurant_url=url,
                restaurant_index=index,
                output_dir=restaurant_dir,
                model=model,
                max_turns=max_turns
            )

    # Execute all tasks (sequentially via semaphore)
    scrape_results = await asyncio.gather(
        *[scrape_with_semaphore(url, i) for i, url in enumerate(urls, 1)]
    )

    # Calculate total cost
    scrape_cost = sum(result.get("cost_usd", 0.0) for result in scrape_results if "error" not in result)

    # Aggregate metadata
    _aggregate_restaurant_scrape_metadata(scrape_dir, scrape_results, scrape_cost)

    return scrape_results, scrape_cost


async def execute_file_parsing_stage(
    scrape_results: list[dict],
    output_dir: Path,
    model: str,
    max_turns: int,
    max_workers: int,
    use_cache: bool
) -> tuple[list[dict], float]:
    """
    Execute File Parsing stage with per-menu caching.

    Runs in parallel (unlike Restaurant Scrape) since it doesn't use Playwright.

    Args:
        scrape_results: Results from restaurant scrape stage
        output_dir: Base output directory
        model: Claude model to use
        max_turns: Maximum agent turns
        max_workers: Maximum parallel workers
        use_cache: Whether to use cached results if available

    Returns:
        Tuple of (list of parsing results, total cost in USD)
    """
    logger.info("=" * 80)
    logger.info("FILE PARSING STAGE")
    logger.info("=" * 80)

    # Create directory structure
    parsing_dir = output_dir / "file_parsing"
    outputs_dir = parsing_dir / "outputs"
    metadata_dir = parsing_dir / "metadata"

    outputs_dir.mkdir(parents=True, exist_ok=True)
    metadata_dir.mkdir(parents=True, exist_ok=True)

    # Build list of menu parsing tasks
    menu_tasks = []
    menu_index = 1

    for result in scrape_results:
        if "error" in result:
            continue

        contact_info = result["contact_info"]
        restaurant_name = contact_info.get("name", "Unknown")
        restaurant_url = contact_info.get("url", "")
        restaurant_index = result["restaurant_index"]

        for menu_source_dir in result["menu_dirs"]:
            # Determine menu type from source directory name
            menu_type = menu_source_dir.name

            # Create parsing output directory for this menu
            menu_output_dir = outputs_dir / f"restaurant_{restaurant_index}" / "menus" / menu_type
            menu_output_dir.mkdir(parents=True, exist_ok=True)

            # Check cache
            if use_cache and is_parsing_complete(menu_output_dir):
                logger.info(f"Menu {menu_index}: Already complete ({menu_type}), skipping")
                menu_index += 1
                continue

            menu_tasks.append((
                menu_source_dir,
                menu_output_dir,
                restaurant_name,
                restaurant_url,
                menu_index
            ))
            menu_index += 1

    if not menu_tasks:
        logger.info("All menus already parsed, nothing to do in File Parsing")
        return [], 0.0

    # Execute in parallel with semaphore
    semaphore = asyncio.Semaphore(max_workers)

    async def parse_with_semaphore(menu_source_dir, menu_output_dir, name, url, index):
        async with semaphore:
            return await run_file_parsing(
                menu_source_dir=menu_source_dir,
                menu_output_dir=menu_output_dir,
                restaurant_name=name,
                restaurant_url=url,
                menu_index=index,
                model=model,
                max_turns=max_turns
            )

    # Wait for all tasks to complete
    parsing_results = await asyncio.gather(
        *[parse_with_semaphore(*task) for task in menu_tasks]
    )

    # Calculate total cost
    parsing_cost = sum(result.get("cost_usd", 0.0) for result in parsing_results if "error" not in result)

    # Aggregate metadata
    total_menus = len(menu_tasks)
    _aggregate_file_parsing_metadata(parsing_dir, parsing_results, parsing_cost, total_menus)

    return parsing_results, parsing_cost


async def run_pipeline(
    search_query: str,
    num_restaurants: int,
    output_base_dir: Path,
    model: str = "claude-sonnet-4-5-20250929",
    max_turns: int = None,
    max_cost_usd: float = 5.0,
    max_workers: int = 5,
    cache_dir: Path = None
):
    """
    Run the complete 3-stage scraping pipeline with automatic caching.

    Args:
        search_query: Google search query
        num_restaurants: Number of restaurants to scrape
        output_base_dir: Base output directory
        model: Claude model to use
        max_turns: Maximum turns per agent
        max_cost_usd: Maximum cost in USD before halting
        max_workers: Max parallel workers for File Parsing stage (Restaurant Scrape is always sequential)
        cache_dir: Path to existing output directory to use for caching (if None, create new)

    Note:
        Restaurant Scrape CANNOT run in parallel because it uses the Playwright MCP server,
        which only supports one browser session at a time. It will always run sequentially.
    """
    # Determine output directory
    if cache_dir:
        output_dir = cache_dir
        logger.info(f"Using cache directory: {output_dir}")
        use_cache = True
    else:
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        output_dir = output_base_dir / timestamp
        output_dir.mkdir(parents=True, exist_ok=True)
        logger.info(f"Created new output directory: {output_dir}")
        use_cache = False

    logger.info(f"Max cost limit: ${max_cost_usd:.2f}")

    # Track cumulative cost
    cumulative_cost = 0.0

    # ===== URL DISCOVERY STAGE =====
    urls, discovery_cost = await execute_url_discovery_stage(
        search_query=search_query,
        num_restaurants=num_restaurants,
        output_dir=output_dir,
        model=model,
        max_turns=max_turns,
        max_cost_usd=max_cost_usd,
        use_cache=use_cache
    )

    cumulative_cost += discovery_cost
    logger.info(f"URL Discovery cost: ${discovery_cost:.4f}")
    logger.info(f"Cumulative cost after URL Discovery: ${cumulative_cost:.4f}")

    # ===== RESTAURANT SCRAPE STAGE =====
    scrape_results, scrape_cost = await execute_restaurant_scrape_stage(
        urls=urls,
        output_dir=output_dir,
        model=model,
        max_turns=max_turns,
        use_cache=use_cache
    )

    cumulative_cost += scrape_cost
    logger.info(f"Restaurant Scrape cost: ${scrape_cost:.4f}")
    logger.info(f"Cumulative cost after Restaurant Scrape: ${cumulative_cost:.4f}")

    # Check if we've exceeded max cost
    if cumulative_cost >= max_cost_usd:
        logger.error("=" * 80)
        logger.error("⚠️  HARD STOP: Maximum cost exceeded after Restaurant Scrape")
        logger.error(f"   Cumulative cost: ${cumulative_cost:.4f}")
        logger.error(f"   Maximum allowed: ${max_cost_usd:.4f}")
        logger.error("=" * 80)
        return

    # ===== FILE PARSING STAGE =====
    parsing_results, parsing_cost = await execute_file_parsing_stage(
        scrape_results=scrape_results,
        output_dir=output_dir,
        model=model,
        max_turns=max_turns,
        max_workers=max_workers,
        use_cache=use_cache
    )

    cumulative_cost += parsing_cost
    logger.info(f"File Parsing cost: ${parsing_cost:.4f}")
    logger.info(f"Cumulative cost after File Parsing: ${cumulative_cost:.4f}")

    # Check if we've exceeded max cost (informational only - work is done)
    if cumulative_cost >= max_cost_usd:
        logger.warning("=" * 80)
        logger.warning("⚠️  WARNING: Maximum cost exceeded after File Parsing")
        logger.warning(f"   Cumulative cost: ${cumulative_cost:.4f}")
        logger.warning(f"   Maximum allowed: ${max_cost_usd:.4f}")
        logger.warning("=" * 80)

    # ===== COMPILE FINAL RESULTS =====
    results = _compile_final_results(
        output_dir=output_dir,
        search_query=search_query,
        cumulative_cost=cumulative_cost,
        scrape_results=scrape_results
    )

    _save_results(output_dir, results)

    # Create consolidated tool calls
    _create_consolidated_tool_calls(
        output_dir=output_dir,
        search_query=search_query,
        cumulative_cost=cumulative_cost,
        num_restaurants=results["url_discovery"]["summary"]["total_restaurants"],
        total_menus=results["url_discovery"]["summary"]["total_menus"]
    )

    logger.info(f"   Tool calls log: {output_dir / 'tool_calls.json'}")
