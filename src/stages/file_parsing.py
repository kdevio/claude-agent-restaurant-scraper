"""
File Parsing Stage: Extract structured menu data from captured content.

This is the third and final stage of the pipeline that:
1. Reads menu files (HTML, PDF, or screenshots) from restaurant scrape
2. Extracts structured menu items (name, price, description, category)
3. Saves JSON output with all menu items
"""

import json
import logging
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

from claude_agent_sdk import ClaudeSDKClient, ClaudeAgentOptions

from src.config.prompts import get_file_parsing_prompt
from src.config.tools import get_file_parsing_tools
from src.config.mcp import get_mcp_server_configs
from src.utils.agent_execution import execute_agent_with_logging
from src.utils.stage_logging import setup_stage_logging, cleanup_stage_logging, StdoutStderrCapture
from src.utils.pdf_processor import split_pdf_to_pages, should_split_pdf

logger = logging.getLogger(__name__)

# Timeout: 5 minutes max per menu extraction
FILE_PARSING_TIMEOUT_SECONDS = 300

# Max PDF size before splitting (1MB buffer limit)
MAX_PDF_SIZE_BYTES = 1_000_000

# Max PDF page size before converting to PNG (750KB to account for base64 overhead)
MAX_PDF_PAGE_SIZE = 750_000


def setup_menu_directories(menu_output_dir: Path) -> tuple[Path, Path, Path]:
    """
    Create directory structure for a single menu.

    Args:
        menu_output_dir: Base output directory for this menu

    Returns:
        Tuple of (inputs_dir, outputs_dir, metadata_dir)
    """
    inputs_dir = menu_output_dir / "inputs"
    outputs_dir = menu_output_dir / "outputs"
    metadata_dir = menu_output_dir / "metadata"

    inputs_dir.mkdir(parents=True, exist_ok=True)
    outputs_dir.mkdir(parents=True, exist_ok=True)
    metadata_dir.mkdir(parents=True, exist_ok=True)

    return inputs_dir, outputs_dir, metadata_dir


def copy_menu_inputs(
    menu_source_dir: Path,
    menu_inputs_dir: Path,
    stage_logger: logging.Logger
):
    """
    Copy menu files from restaurant scrape outputs to extraction inputs.

    Args:
        menu_source_dir: Source directory from restaurant_scrape/outputs
        menu_inputs_dir: Destination inputs directory for extraction
        stage_logger: Logger instance
    """
    for file_name in ["menu.html", "menu.png", "menu.pdf", "metadata.json"]:
        source_file = menu_source_dir / file_name
        if source_file.exists():
            shutil.copy2(source_file, menu_inputs_dir / file_name)
            stage_logger.info(f"Copied {file_name} to extraction inputs")


def handle_large_pdf_splitting(
    pdf_file: Path,
    inputs_dir: Path,
    menu_index: int,
    stage_logger: logging.Logger
) -> list[Path] | None:
    """
    Split large PDF files into pages to avoid buffer overflow.

    Args:
        pdf_file: Path to the PDF file
        inputs_dir: Directory to save split pages
        menu_index: Index of this menu (for logging)
        stage_logger: Logger instance

    Returns:
        List of page paths if split was successful, None otherwise
    """
    if not should_split_pdf(pdf_file, MAX_PDF_SIZE_BYTES):
        return None

    from src.utils.pdf_processor import convert_pdf_page_to_image

    pdf_size = pdf_file.stat().st_size
    stage_logger.info(f"Menu {menu_index}: PDF too large ({pdf_size:,} bytes). Splitting into pages...")

    # Split PDF into single-page PDFs
    pdf_pages = split_pdf_to_pages(pdf_file, inputs_dir, MAX_PDF_SIZE_BYTES)

    if pdf_pages is None or len(pdf_pages) == 0:
        error_msg = (
            f"Failed to split large PDF ({pdf_size:,} bytes). "
            f"Install pypdf with: pip install pypdf"
        )
        stage_logger.error(f"Menu {menu_index}: {error_msg}")
        return None

    stage_logger.info(f"Menu {menu_index}: Successfully split PDF into {len(pdf_pages)} pages")

    # Convert oversized PDF pages to PNG images
    converted_pages = []
    for page_path in pdf_pages:
        page_size = page_path.stat().st_size

        if page_size > MAX_PDF_PAGE_SIZE:
            # Convert to PNG
            png_path = page_path.with_suffix('.png')
            stage_logger.info(f"Menu {menu_index}: Converting {page_path.name} ({page_size:,} bytes) to PNG...")

            if convert_pdf_page_to_image(page_path, png_path):
                png_size = png_path.stat().st_size
                stage_logger.info(f"Menu {menu_index}: Converted to PNG ({png_size:,} bytes)")
                # Delete the oversized PDF, keep the PNG
                page_path.unlink()
                converted_pages.append(png_path)
            else:
                stage_logger.warning(f"Menu {menu_index}: Failed to convert {page_path.name}, keeping PDF")
                converted_pages.append(page_path)
        else:
            # Page is small enough, keep as PDF
            converted_pages.append(page_path)

    # Delete original large PDF
    pdf_file.unlink()
    stage_logger.info(f"Menu {menu_index}: Deleted original menu.pdf from inputs after split")

    return converted_pages


def save_metadata(
    metadata_dir: Path,
    menu_index: int,
    menu_source_dir: Path,
    menu_url: str,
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
        menu_index: Index of this menu
        menu_source_dir: Source directory from restaurant scrape
        menu_url: Menu URL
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
            "stage": "file_parsing",
            "menu_index": menu_index,
            "menu_source_dir": str(menu_source_dir),
            "menu_url": menu_url,
            "timestamp": datetime.now().isoformat(),
            "total_tool_calls": len(tool_call_history),
            "cost_usd": total_cost_usd,
            "tool_calls": tool_call_history,
            "execution_error": execution_error
        }, f, indent=2)

    stage_logger.info(f"Menu {menu_index}: Saved {len(tool_call_history)} tool calls to metadata/tool_calls.json")

    # Save agent text
    agent_text_file = metadata_dir / "agent_text.json"
    with open(agent_text_file, "w") as f:
        json.dump({
            "stage": "file_parsing",
            "menu_index": menu_index,
            "menu_source_dir": str(menu_source_dir),
            "menu_url": menu_url,
            "timestamp": datetime.now().isoformat(),
            "total_text_blocks": len(agent_text_history),
            "agent_text": agent_text_history,
            "execution_error": execution_error
        }, f, indent=2)
    stage_logger.info(f"Menu {menu_index}: Saved {len(agent_text_history)} text blocks to metadata/agent_text.json")


async def run_file_parsing(
    menu_source_dir: Path,
    menu_output_dir: Path,
    restaurant_name: str,
    restaurant_url: str,
    menu_index: int,
    model: str,
    max_turns: int
) -> dict[str, Any]:
    """
    File Parsing Stage: Extract structured data from single menu.

    Args:
        menu_source_dir: Source directory from restaurant_scrape/outputs containing menu files
        menu_output_dir: Output directory in file_parsing/outputs for this menu
        restaurant_name: Name of the restaurant
        restaurant_url: Main restaurant URL
        menu_index: Index of this menu
        model: Claude model to use
        max_turns: Maximum agent turns

    Returns:
        Dictionary with extraction results:
        - menu_items: Extracted menu items
        - items_count: Number of items extracted
        - menu_index: Index of this menu
        - menu_output_dir: Output directory path
        - cost_usd: Cost incurred
        - error: Error message if failed (optional)
    """
    # Validate menu source directory has required files
    metadata_file = menu_source_dir / "metadata.json"
    if not metadata_file.exists():
        logger.warning(f"File Parsing {menu_index}: Skipping {menu_source_dir} - no metadata.json found (incomplete capture)")
        return {
            "error": "incomplete_capture",
            "menu_dir": str(menu_source_dir),
            "menu_index": menu_index,
            "cost_usd": 0.0
        }

    # Create directory structure
    inputs_dir, outputs_dir, metadata_dir = setup_menu_directories(menu_output_dir)

    # Setup file-based logging with isolated logger
    stage_logger, file_handler = setup_stage_logging(f"file_parsing_menu_{menu_index}", menu_output_dir)

    # Copy menu files from restaurant scrape to extraction inputs
    copy_menu_inputs(menu_source_dir, inputs_dir, stage_logger)

    # Read metadata
    with open(inputs_dir / "metadata.json", "r") as f:
        metadata = json.load(f)

    menu_url = metadata.get("menu_url", restaurant_url)
    stage_logger.info(f"File Parsing {menu_index}: Extracting menu from {menu_url}")

    # Handle large PDF splitting
    pdf_file = inputs_dir / "menu.pdf"
    pdf_pages = None

    if pdf_file.exists():
        pdf_pages = handle_large_pdf_splitting(pdf_file, inputs_dir, menu_index, stage_logger)

        if pdf_pages is None and should_split_pdf(pdf_file, MAX_PDF_SIZE_BYTES):
            # Split failed
            error_msg = f"Failed to split large PDF ({pdf_file.stat().st_size:,} bytes)"
            error_file = metadata_dir / "error.json"
            with open(error_file, "w") as f:
                json.dump({
                    "error": "pdf_split_failed",
                    "pdf_size_bytes": pdf_file.stat().st_size,
                    "max_size_bytes": MAX_PDF_SIZE_BYTES,
                    "message": error_msg,
                    "timestamp": datetime.now().isoformat()
                }, f, indent=2)

            cleanup_stage_logging(stage_logger, file_handler)
            return {
                "error": "pdf_split_failed",
                "menu_dir": str(menu_source_dir),
                "menu_index": menu_index,
                "pdf_size_bytes": pdf_file.stat().st_size,
                "cost_usd": 0.0
            }

        # Update metadata if PDF was split
        if pdf_pages:
            metadata["pdf_split"] = True
            metadata["pdf_pages_count"] = len(pdf_pages)
            metadata["pdf_pages_files"] = [p.name for p in pdf_pages]
            with open(inputs_dir / "metadata.json", "w") as f:
                json.dump(metadata, f, indent=2)

    # Get prompt
    prompt = get_file_parsing_prompt(
        menu_inputs_dir=inputs_dir,
        restaurant_name=restaurant_name,
        restaurant_url=restaurant_url,
        menu_url=menu_url,
        pdf_pages=pdf_pages
    )

    # Configure MCP servers - root filesystem at menu outputs directory
    # Stage 3 does NOT need Playwright - extraction is from already-saved files
    mcp_servers = get_mcp_server_configs(str(outputs_dir.resolve()), include_playwright=False)

    # Create agent options with MCP filesystem restrictions and security validation
    options = ClaudeAgentOptions(
        allowed_tools=get_file_parsing_tools(),
        model=model,
        max_turns=max_turns,
        mcp_servers=mcp_servers,
        permission_mode="acceptEdits",
    )

    # Run agent with tool call tracking and timeout protection
    tool_call_history: list[dict[str, Any]] = []
    agent_text_history: list[dict[str, Any]] = []
    total_cost_usd = 0.0
    execution_error = None

    # Capture stdout/stderr to log file
    with StdoutStderrCapture(stage_logger):
        try:
            async with ClaudeSDKClient(options) as client:
                await client.query(prompt)

                # Execute agent with logging and timeout
                total_cost_usd, execution_error = await execute_agent_with_logging(
                    client=client,
                    stage_logger=stage_logger,
                    stage_name=f"File Parsing - Menu {menu_index}",
                    timeout_seconds=FILE_PARSING_TIMEOUT_SECONDS,
                    tool_call_history=tool_call_history,
                    agent_text_history=agent_text_history
                )

        except Exception as e:
            execution_error = f"Agent execution failed: {type(e).__name__}: {str(e)}"
            stage_logger.error(f"Menu {menu_index}: {execution_error}")
            import traceback
            stage_logger.error(f"Menu {menu_index}: Full traceback:\n{traceback.format_exc()}")

    # Save metadata (always save, even on error)
    save_metadata(
        metadata_dir=metadata_dir,
        menu_index=menu_index,
        menu_source_dir=menu_source_dir,
        menu_url=menu_url,
        tool_call_history=tool_call_history,
        agent_text_history=agent_text_history,
        total_cost_usd=total_cost_usd,
        execution_error=execution_error,
        stage_logger=stage_logger
    )

    # If agent execution failed, save error and return gracefully
    if execution_error:
        error_file = metadata_dir / "error.json"
        with open(error_file, "w") as f:
            json.dump({
                "error": "agent_execution_failed",
                "error_message": execution_error,
                "total_tool_calls": len(tool_call_history),
                "cost_usd": total_cost_usd,
                "timestamp": datetime.now().isoformat()
            }, f, indent=2)

        cleanup_stage_logging(stage_logger, file_handler)
        return {
            "error": "agent_execution_failed",
            "error_message": execution_error,
            "menu_dir": str(menu_source_dir),
            "menu_index": menu_index,
            "cost_usd": total_cost_usd
        }

    # Check if menu_items.json was created in outputs
    menu_items_file = outputs_dir / "menu_items.json"
    if not menu_items_file.exists():
        error_msg = "menu_items.json not created (agent completed but didn't produce output)"
        stage_logger.warning(f"Menu {menu_index}: {error_msg}")

        # Save error
        error_file = metadata_dir / "error.json"
        with open(error_file, "w") as f:
            json.dump({
                "error": "no_output_file",
                "error_message": error_msg,
                "total_tool_calls": len(tool_call_history),
                "cost_usd": total_cost_usd,
                "timestamp": datetime.now().isoformat()
            }, f, indent=2)

        cleanup_stage_logging(stage_logger, file_handler)
        return {
            "error": "no_output_file",
            "error_message": error_msg,
            "menu_index": menu_index,
            "cost_usd": total_cost_usd
        }

    with open(menu_items_file, "r") as f:
        menu_items = json.load(f)

    items_count = len(menu_items.get("items", []))
    stage_logger.info(f"Menu {menu_index}: Extracted {items_count} items")

    # Mark menu as complete
    success_file = metadata_dir / "_SUCCESS"
    success_file.touch()
    stage_logger.info(f"Menu {menu_index} marked complete: {success_file}")

    # Cleanup file handler
    cleanup_stage_logging(stage_logger, file_handler)

    return {
        "menu_items": menu_items,
        "items_count": items_count,
        "menu_index": menu_index,
        "menu_output_dir": menu_output_dir,
        "cost_usd": total_cost_usd
    }


def is_parsing_complete(menu_output_dir: Path) -> bool:
    """
    Check if menu parsing has been completed for a specific menu.

    Args:
        menu_output_dir: Output directory for this menu in file_parsing stage

    Returns:
        True if menu parsing is complete, False otherwise
    """
    success_file = menu_output_dir / "metadata" / "_SUCCESS"
    return success_file.exists()
