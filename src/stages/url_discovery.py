"""
URL Discovery Stage: Find restaurant URLs via Google search.

This is the first stage of the pipeline that:
1. Performs a Google search for restaurants
2. Extracts restaurant URLs from search results
3. Saves URLs to a text file for the next stage
"""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any

from claude_agent_sdk import ClaudeSDKClient, ClaudeAgentOptions

from src.config.prompts import get_url_discovery_prompt
from src.config.tools import get_url_discovery_tools
from src.config.mcp import get_mcp_server_configs
from src.utils.agent_execution import execute_agent_with_logging
from src.utils.stage_logging import setup_stage_logging, cleanup_stage_logging

logger = logging.getLogger(__name__)

# Timeout: 15 minutes max (Google search can be slow with CAPTCHA avoidance)
URL_DISCOVERY_TIMEOUT_SECONDS = 900


async def run_url_discovery(
    search_query: str,
    num_restaurants: int,
    output_dir: Path,
    model: str,
    max_turns: int,
    max_cost_usd: float
) -> tuple[list[str], float]:
    """
    URL Discovery Stage: Collect restaurant URLs from Google search.

    Args:
        search_query: Google search query
        num_restaurants: Number of restaurants to find
        output_dir: Output directory
        model: Claude model to use
        max_turns: Maximum agent turns
        max_cost_usd: Maximum cost in USD

    Returns:
        Tuple of (list of restaurant URLs, cost in USD)

    Raises:
        RuntimeError: If URL discovery fails or exceeds cost limit
    """
    logger.info("=" * 80)
    logger.info("URL DISCOVERY STAGE")
    logger.info("=" * 80)
    logger.info(f"Search query: {search_query}")
    logger.info(f"Target restaurants: {num_restaurants}")

    # Create directory structure
    discovery_dir = output_dir / "url_discovery"
    outputs_dir = discovery_dir / "outputs"
    metadata_dir = discovery_dir / "metadata"

    outputs_dir.mkdir(parents=True, exist_ok=True)
    metadata_dir.mkdir(parents=True, exist_ok=True)

    # Setup file-based logging for this stage
    stage_logger, file_handler = setup_stage_logging("url_discovery", discovery_dir)

    # Get prompt
    prompt = get_url_discovery_prompt(
        search_query=search_query,
        num_restaurants=num_restaurants,
        output_dir=str(outputs_dir)
    )

    # Configure MCP servers - root at outputs directory
    mcp_servers = get_mcp_server_configs(str(outputs_dir.resolve()))

    # Create agent options
    options = ClaudeAgentOptions(
        allowed_tools=get_url_discovery_tools(),
        model=model,
        max_turns=max_turns,
        mcp_servers=mcp_servers,
    )

    # Run agent with tool call tracking and timeout protection
    tool_call_history: list[dict[str, Any]] = []
    agent_text_history: list[dict[str, Any]] = []

    stage_logger.info("Starting URL discovery agent...")

    try:
        async with ClaudeSDKClient(options) as client:
            await client.query(prompt)

            # Execute agent with logging and timeout
            total_cost_usd, execution_error = await execute_agent_with_logging(
                client=client,
                stage_logger=stage_logger,
                stage_name="URL Discovery",
                timeout_seconds=URL_DISCOVERY_TIMEOUT_SECONDS,
                tool_call_history=tool_call_history,
                agent_text_history=agent_text_history,
                max_cost_usd=max_cost_usd,
                fatal_on_cost_exceeded=True
            )

            if execution_error:
                raise RuntimeError(execution_error)

    except Exception as e:
        stage_logger.error(f"URL Discovery failed: {str(e)}")
        cleanup_stage_logging(stage_logger, file_handler)
        raise

    # Read URLs from file
    urls_file = outputs_dir / "urls.txt"
    if not urls_file.exists():
        cleanup_stage_logging(stage_logger, file_handler)
        raise RuntimeError("URL discovery failed: urls.txt not created")

    with open(urls_file, "r") as f:
        urls = [line.strip() for line in f.readlines() if line.strip()]

    stage_logger.info(f"Collected {len(urls)} restaurant URLs")
    for i, url in enumerate(urls, 1):
        stage_logger.info(f"  {i}. {url}")

    # Save tool calls log to metadata directory
    tool_calls_file = metadata_dir / "tool_calls.json"
    with open(tool_calls_file, "w") as f:
        json.dump({
            "stage": "url_discovery",
            "timestamp": datetime.now().isoformat(),
            "total_tool_calls": len(tool_call_history),
            "cost_usd": total_cost_usd,
            "tool_calls": tool_call_history
        }, f, indent=2)
    stage_logger.info(f"Tool calls saved: {tool_calls_file}")

    # Save agent text to metadata directory
    agent_text_file = metadata_dir / "agent_text.json"
    with open(agent_text_file, "w") as f:
        json.dump({
            "stage": "url_discovery",
            "timestamp": datetime.now().isoformat(),
            "total_text_blocks": len(agent_text_history),
            "agent_text": agent_text_history
        }, f, indent=2)
    stage_logger.info(f"Agent text saved: {agent_text_file}")

    # Mark stage as complete
    success_file = metadata_dir / "_SUCCESS"
    success_file.touch()
    stage_logger.info(f"URL discovery marked complete: {success_file}")

    # Cleanup file handler
    cleanup_stage_logging(stage_logger, file_handler)

    return urls, total_cost_usd


def load_cache(output_dir: Path) -> list[str] | None:
    """
    Load cached restaurant URLs from URL Discovery stage.

    Args:
        output_dir: Base output directory

    Returns:
        List of URLs if cache exists and is valid, None otherwise
    """
    discovery_dir = output_dir / "url_discovery"

    # Check if stage is complete (has _SUCCESS marker)
    success_file = discovery_dir / "metadata" / "_SUCCESS"
    if not success_file.exists():
        return None

    urls_file = discovery_dir / "outputs" / "urls.txt"
    if not urls_file.exists():
        logger.warning(f"URL Discovery marked complete but urls.txt not found: {urls_file}")
        return None

    with open(urls_file, "r") as f:
        urls = [line.strip() for line in f.readlines() if line.strip()]

    logger.info(f"Loaded {len(urls)} URLs from cache: {urls_file}")
    return urls
