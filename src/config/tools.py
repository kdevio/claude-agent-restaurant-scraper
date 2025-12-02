#!/usr/bin/env python
"""
Tool permissions configuration for each pipeline stage.

Defines which tools (Playwright, Filesystem, Bash commands) are allowed
for each stage of the scraping pipeline.
"""


def get_url_discovery_tools() -> list[str]:
    """Get list of tools allowed for URL Discovery stage."""
    return [
        "mcp__playwright__browser_navigate",
        "mcp__playwright__browser_navigate_back",
        "mcp__playwright__browser_click",
        "mcp__playwright__browser_type",
        "mcp__playwright__browser_press_key",
        "mcp__playwright__browser_evaluate",
        "mcp__playwright__browser_snapshot",
        "mcp__playwright__browser_wait_for",
        "mcp__playwright__browser_close",
        "mcp__filesystem__create_directory",
        "mcp__filesystem__write_file",
        "Read",  # For reading files to validate output
        "Glob",  # For finding files
        # Safe bash commands for debugging
        "Bash(ls:*)",
        "Bash(grep:*)",
    ]


def get_restaurant_scrape_tools() -> list[str]:
    """
    Get list of tools allowed for Restaurant Scrape stage.
    """
    return [
        "mcp__playwright__browser_navigate",
        "mcp__playwright__browser_navigate_back",
        "mcp__playwright__browser_click",
        "mcp__playwright__browser_type",
        "mcp__playwright__browser_press_key",
        "mcp__playwright__browser_evaluate",
        "mcp__playwright__browser_take_screenshot",
        "mcp__playwright__browser_snapshot",
        "mcp__playwright__browser_wait_for",
        "mcp__playwright__browser_tabs",  # For handling PDF tabs
        "mcp__playwright__browser_close",
        "mcp__filesystem__create_directory",
        "mcp__filesystem__write_file",
        "Read",  # For reading files to validate captures
        "Glob",  # For finding files
        # Safe bash commands for debugging and downloading
        "Bash(ls:*)",
        "Bash(grep:*)",
        "Bash(curl:*)",  # For downloading PDFs and HTML
    ]


def get_file_parsing_tools() -> list[str]:
    """
    Get list of tools allowed for File Parsing stage.

    SECURITY NOTE: Only specific Bash commands are allowed (ls, grep).
    Commands like python3, rm, curl, find -exec, etc. are blocked.
    """
    return [
        "Read",   # For reading HTML, PDFs, and images
        "mcp__filesystem__write_file",  # For writing menu_items.json
        "Glob",   # For finding files in menu directory
        "Bash(ls:*)",
        "Bash(grep:*)",
    ]
