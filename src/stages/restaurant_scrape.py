"""
Restaurant Scrape Stage: Scrape restaurant pages for contact info and menu content.

This is the second stage of the pipeline that:
1. Navigates to each restaurant URL
2. Extracts contact information (name, phone, email, address)
3. Captures all menu content (HTML, PDF, screenshots)
4. Saves everything for the extraction stage
"""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any

from claude_agent_sdk import ClaudeSDKClient, ClaudeAgentOptions

from src.config.prompts import get_restaurant_scrape_prompt
from src.config.tools import get_restaurant_scrape_tools
from src.config.mcp import get_mcp_server_configs
from src.utils.agent_execution import execute_agent_with_logging
from src.utils.stage_logging import setup_stage_logging, cleanup_stage_logging

logger = logging.getLogger(__name__)

# Timeout: 10 minutes max per restaurant
RESTAURANT_SCRAPE_TIMEOUT_SECONDS = 600


def setup_restaurant_directories(output_dir: Path) -> tuple[Path, Path, Path]:
    """
    Create directory structure for a single restaurant.

    Args:
        output_dir: Base output directory for this restaurant

    Returns:
        Tuple of (outputs_dir, metadata_dir, inputs_dir)
    """
    outputs_dir = output_dir / "outputs"
    metadata_dir = output_dir / "metadata"
    inputs_dir = output_dir / "inputs"

    outputs_dir.mkdir(parents=True, exist_ok=True)
    metadata_dir.mkdir(parents=True, exist_ok=True)
    inputs_dir.mkdir(parents=True, exist_ok=True)

    return outputs_dir, metadata_dir, inputs_dir


def save_metadata(
    metadata_dir: Path,
    restaurant_index: int,
    restaurant_url: str,
    tool_call_history: list[dict[str, Any]],
    agent_text_history: list[dict[str, Any]],
    total_cost_usd: float,
    execution_error: str | None,
    stage_logger: logging.Logger
):
    """
    Save tool calls and agent text metadata.

    Args:
        metadata_dir: Directory to save metadata files
        restaurant_index: Index of this restaurant
        restaurant_url: Restaurant URL
        tool_call_history: List of tool calls
        agent_text_history: List of agent text blocks
        total_cost_usd: Total cost incurred
        execution_error: Error message if execution failed
        stage_logger: Logger instance
    """
    # Save tool calls
    tool_calls_file = metadata_dir / "tool_calls.json"
    with open(tool_calls_file, "w") as f:
        json.dump({
            "stage": "restaurant_scrape",
            "restaurant_index": restaurant_index,
            "restaurant_url": restaurant_url,
            "timestamp": datetime.now().isoformat(),
            "total_tool_calls": len(tool_call_history),
            "cost_usd": total_cost_usd,
            "tool_calls": tool_call_history,
            "execution_error": execution_error
        }, f, indent=2)

    stage_logger.info(f"Restaurant {restaurant_index}: Saved {len(tool_call_history)} tool calls to metadata/tool_calls.json")

    # Save agent text
    agent_text_file = metadata_dir / "agent_text.json"
    with open(agent_text_file, "w") as f:
        json.dump({
            "stage": "restaurant_scrape",
            "restaurant_index": restaurant_index,
            "restaurant_url": restaurant_url,
            "timestamp": datetime.now().isoformat(),
            "total_text_blocks": len(agent_text_history),
            "agent_text": agent_text_history,
            "execution_error": execution_error
        }, f, indent=2)
    stage_logger.info(f"Restaurant {restaurant_index}: Saved {len(agent_text_history)} text blocks to metadata/agent_text.json")


def validate_outputs(
    outputs_dir: Path,
    restaurant_index: int,
    stage_logger: logging.Logger
) -> dict[str, Any] | None:
    """
    Validate that required outputs were created.

    Args:
        outputs_dir: Directory containing outputs
        restaurant_index: Index of this restaurant
        stage_logger: Logger instance

    Returns:
        Dictionary with contact_info and menu_dirs if successful, None otherwise
    """
    # Check for contact_info.json
    contact_file = outputs_dir / "contact_info.json"
    if not contact_file.exists():
        stage_logger.warning(f"Restaurant {restaurant_index}: contact_info.json not created")
        return None

    with open(contact_file, "r") as f:
        contact_info = json.load(f)

    # Find all menus
    menus_dir = outputs_dir / "menus"
    menu_dirs = []
    if menus_dir.exists():
        menu_dirs = [d for d in menus_dir.rglob("*") if d.is_dir() and (d / "metadata.json").exists()]

    stage_logger.info(f"Restaurant {restaurant_index}: Found {len(menu_dirs)} menu(s)")

    return {
        "contact_info": contact_info,
        "menu_dirs": menu_dirs
    }


async def run_restaurant_scrape(
    restaurant_url: str,
    restaurant_index: int,
    output_dir: Path,
    model: str,
    max_turns: int
) -> dict[str, Any]:
    """
    Restaurant Scrape Stage: Scrape single restaurant (contact info + menu HTML/screenshots).

    Args:
        restaurant_url: Restaurant URL to scrape
        restaurant_index: Index of this restaurant
        output_dir: Output directory for this restaurant
        model: Claude model to use
        max_turns: Maximum agent turns

    Returns:
        Dictionary with scraping results:
        - contact_info: Restaurant contact information
        - menu_dirs: List of menu directories
        - restaurant_index: Index of this restaurant
        - cost_usd: Cost incurred
        - error: Error message if failed (optional)
    """
    logger.info(f"Restaurant Scrape {restaurant_index}: Scraping {restaurant_url}")

    # Create restaurant directory structure
    outputs_dir, metadata_dir, inputs_dir = setup_restaurant_directories(output_dir)

    # Setup file-based logging for this stage
    stage_logger, file_handler = setup_stage_logging(f"restaurant_scrape_restaurant_{restaurant_index}", output_dir)

    # Save the input URL for this restaurant
    url_input_file = inputs_dir / "url.txt"
    with open(url_input_file, "w") as f:
        f.write(restaurant_url)

    # Get prompt
    prompt = get_restaurant_scrape_prompt(
        restaurant_url=restaurant_url,
        restaurant_index=restaurant_index,
        output_dir=str(outputs_dir)
    )

    # Configure MCP servers - root filesystem at restaurant outputs directory
    mcp_servers = get_mcp_server_configs(str(outputs_dir.resolve()))

    # Create agent options
    options = ClaudeAgentOptions(
        allowed_tools=get_restaurant_scrape_tools(),
        model=model,
        max_turns=max_turns,
        mcp_servers=mcp_servers,
    )

    # Run agent with tool call tracking and timeout protection
    tool_call_history: list[dict[str, Any]] = []
    agent_text_history: list[dict[str, Any]] = []
    total_cost_usd = 0.0
    execution_error = None

    try:
        async with ClaudeSDKClient(options) as client:
            await client.query(prompt)

            # Execute agent with logging and timeout
            total_cost_usd, execution_error = await execute_agent_with_logging(
                client=client,
                stage_logger=stage_logger,
                stage_name=f"Restaurant Scrape - Restaurant {restaurant_index}",
                timeout_seconds=RESTAURANT_SCRAPE_TIMEOUT_SECONDS,
                tool_call_history=tool_call_history,
                agent_text_history=agent_text_history
            )

    except Exception as e:
        execution_error = f"Agent execution failed: {type(e).__name__}: {str(e)}"
        stage_logger.error(f"Restaurant {restaurant_index}: {execution_error}")
        import traceback
        stage_logger.error(f"Restaurant {restaurant_index}: Full traceback:\n{traceback.format_exc()}")

    # Save metadata (always save, even on error)
    save_metadata(
        metadata_dir=metadata_dir,
        restaurant_index=restaurant_index,
        restaurant_url=restaurant_url,
        tool_call_history=tool_call_history,
        agent_text_history=agent_text_history,
        total_cost_usd=total_cost_usd,
        execution_error=execution_error,
        stage_logger=stage_logger
    )

    # If execution failed, return error immediately
    if execution_error:
        stage_logger.warning(f"Restaurant {restaurant_index}: Execution failed, returning error")
        cleanup_stage_logging(stage_logger, file_handler)
        return {
            "error": execution_error,
            "restaurant_index": restaurant_index,
            "restaurant_url": restaurant_url,
            "cost_usd": total_cost_usd
        }

    # Validate outputs
    validation_result = validate_outputs(outputs_dir, restaurant_index, stage_logger)
    if validation_result is None:
        cleanup_stage_logging(stage_logger, file_handler)
        return {
            "error": "contact_info.json not created",
            "restaurant_index": restaurant_index,
            "restaurant_url": restaurant_url,
            "cost_usd": total_cost_usd
        }

    # Only mark restaurant as complete if menus were found
    if len(validation_result["menu_dirs"]) > 0:
        success_file = metadata_dir / "_SUCCESS"
        success_file.touch()
        stage_logger.info(f"Restaurant {restaurant_index} marked complete: {success_file}")
    else:
        stage_logger.warning(f"Restaurant {restaurant_index}: NOT marking as complete - no menus found")

    # Cleanup file handler
    cleanup_stage_logging(stage_logger, file_handler)

    return {
        "contact_info": validation_result["contact_info"],
        "menu_dirs": validation_result["menu_dirs"],
        "restaurant_index": restaurant_index,
        "cost_usd": total_cost_usd
    }


def load_cache(restaurant_dir: Path, restaurant_index: int) -> dict | None:
    """
    Load cached restaurant scrape results for a single restaurant.

    Args:
        restaurant_dir: Directory for this restaurant
        restaurant_index: Index of this restaurant

    Returns:
        Dictionary with contact_info and menu_dirs if cache is valid, None otherwise
    """
    import json

    # Check if stage is complete (has _SUCCESS marker)
    success_file = restaurant_dir / "metadata" / "_SUCCESS"
    if not success_file.exists():
        return None

    logger.info(f"Restaurant {restaurant_index}: Loading from cache")

    contact_file = restaurant_dir / "outputs" / "contact_info.json"
    if not contact_file.exists():
        logger.warning(f"Restaurant {restaurant_index}: Marked complete but contact_info.json not found")
        return None

    with open(contact_file, "r") as f:
        contact_info = json.load(f)

    # Find all menus
    menus_dir = restaurant_dir / "outputs" / "menus"
    menu_dirs = []
    if menus_dir.exists():
        menu_dirs = [d for d in menus_dir.rglob("*") if d.is_dir() and (d / "metadata.json").exists()]

    return {
        "contact_info": contact_info,
        "menu_dirs": menu_dirs,
        "restaurant_index": restaurant_index,
        "cost_usd": 0.0  # No cost for cached result
    }
