#!/usr/bin/env python
"""
MCP (Model Context Protocol) server configuration utilities.

This module provides configuration for MCP servers used in the pipeline:
- Playwright MCP server for browser automation
- Filesystem MCP server for file operations
"""

from typing import Dict, Any

# ==============================================================================
# MCP Server Configuration Constants
# ==============================================================================

# MCP server packages (installed via npx)
MCP_PACKAGES = {
    "playwright": "@playwright/mcp",
    "filesystem": "@modelcontextprotocol/server-filesystem",
}

# Playwright MCP flags
PLAYWRIGHT_IMAGE_RESPONSE_MODE = "omit"  # Prevents buffer overflow on large screenshots


def get_mcp_server_configs(
    current_dir: str,
    include_playwright: bool = True
) -> Dict[str, Dict[str, Any]]:
    """
    Get MCP server configurations for Playwright and Filesystem.

    Args:
        current_dir: Current working directory for filesystem access
        include_playwright: Whether to include Playwright MCP server (default: True)

    Returns:
        Dictionary of MCP server configurations
    """
    servers = {
        "filesystem": {
            "command": "npx",
            "args": ["-y", MCP_PACKAGES["filesystem"], current_dir],
        }
    }

    if include_playwright:
        servers["playwright"] = {
            "command": "npx",
            "args": [
                "-y",
                MCP_PACKAGES["playwright"],
                "--output-dir", current_dir,
                "--image-responses", PLAYWRIGHT_IMAGE_RESPONSE_MODE  # Prevent buffer overflow
            ],
        }

    return servers
