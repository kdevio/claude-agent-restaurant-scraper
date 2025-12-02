"""
Shared agent execution logic for all pipeline stages.

This module provides common utilities for executing Claude agents with:
- Timeout protection
- Tool call tracking
- Cost monitoring
- Logging and error handling
"""

import asyncio
import json
import logging
from datetime import datetime
from typing import Any, Dict

from claude_agent_sdk import (
    AssistantMessage,
    TextBlock,
    ThinkingBlock,
    ToolUseBlock,
    ToolResultBlock,
)

logger = logging.getLogger(__name__)


def track_tool_calls(
    message: AssistantMessage,
    tool_call_history: list[dict[str, Any]],
    tool_call_counter: int
) -> int:
    """
    Track tool calls and results from a message.

    Args:
        message: Message from Claude Agent SDK
        tool_call_history: List to append tool calls to
        tool_call_counter: Current tool call counter

    Returns:
        Updated tool call counter
    """
    for block in message.content if hasattr(message, 'content') else []:
        if isinstance(block, ToolUseBlock):
            tool_call_counter += 1
            tool_call_record = {
                "call_number": tool_call_counter,
                "tool_name": block.name,
                "tool_id": block.id,
                "input": block.input,
                "timestamp": datetime.now().isoformat(),
            }
            tool_call_history.append(tool_call_record)
            logger.debug(f"Tool call #{tool_call_counter}: {block.name}")

        elif isinstance(block, ToolResultBlock):
            # Find matching tool call and add result
            for call in reversed(tool_call_history):
                if call["tool_id"] == block.tool_use_id and "result" not in call:
                    call["result"] = {
                        "content": block.content if hasattr(block, 'content') else str(block),
                        "is_error": block.is_error if hasattr(block, 'is_error') else False,
                        "timestamp": datetime.now().isoformat()
                    }
                    break

    return tool_call_counter


async def execute_agent_with_logging(
    client,
    stage_logger: logging.Logger,
    stage_name: str,
    timeout_seconds: int,
    tool_call_history: list[dict[str, Any]],
    agent_text_history: list[dict[str, Any]],
    max_cost_usd: float = None,
    fatal_on_cost_exceeded: bool = False
) -> tuple[float, str | None]:
    """
    Execute agent with comprehensive logging, timeout protection, and cost monitoring.

    Args:
        client: ClaudeSDKClient instance
        stage_logger: Logger instance for this stage
        stage_name: Name of the stage (for logging)
        timeout_seconds: Timeout in seconds
        tool_call_history: List to append tool calls to
        agent_text_history: List to append agent text to
        max_cost_usd: Maximum cost in USD (optional)
        fatal_on_cost_exceeded: If True, raise exception when cost exceeded

    Returns:
        Tuple of (total_cost_usd, execution_error)
        - total_cost_usd: Total cost incurred
        - execution_error: Error message if execution failed, None otherwise
    """
    total_cost_usd = 0.0
    tool_call_counter = 0
    execution_error = None

    async def run_agent():
        nonlocal total_cost_usd, tool_call_counter

        async for message in client.receive_response():
            if isinstance(message, AssistantMessage):
                # Log all content block types and collect agent text
                for block in message.content:
                    if isinstance(block, TextBlock):
                        stage_logger.info(f"[{stage_name}] Agent Text: {block.text}")
                        agent_text_history.append({
                            "type": "text",
                            "content": block.text,
                            "timestamp": datetime.now().isoformat()
                        })
                    elif isinstance(block, ThinkingBlock):
                        stage_logger.info(f"[{stage_name}] Agent Thinking: {block.thinking}")
                        print(f"\n[{stage_name} THINKING]\n{block.thinking}\n")
                        agent_text_history.append({
                            "type": "thinking",
                            "content": block.thinking,
                            "timestamp": datetime.now().isoformat()
                        })
                    elif isinstance(block, ToolUseBlock):
                        stage_logger.info(f"[{stage_name}] Tool Call: {block.name} (id: {block.id})")
                        stage_logger.info(f"[{stage_name}] Tool Args: {json.dumps(block.input, indent=2)}")
                    elif isinstance(block, ToolResultBlock):
                        result_preview = str(block.content)[:200] if block.content else "None"
                        stage_logger.info(f"[{stage_name}] Tool Result (id: {block.tool_use_id}): {result_preview}...")

                # Track tool calls
                tool_call_counter = track_tool_calls(message, tool_call_history, tool_call_counter)

            # Track cost
            if hasattr(message, 'total_cost_usd') and message.total_cost_usd:
                total_cost_usd = message.total_cost_usd
                stage_logger.info(f"{stage_name} cost: ${total_cost_usd:.4f}")

                # Check cost limit if specified
                if max_cost_usd and total_cost_usd > max_cost_usd:
                    error_msg = f"Cost limit exceeded: ${total_cost_usd:.4f} > ${max_cost_usd:.2f}"
                    stage_logger.error(f"{stage_name}: {error_msg}")
                    if fatal_on_cost_exceeded:
                        raise RuntimeError(error_msg)

    try:
        # Execute with timeout
        await asyncio.wait_for(run_agent(), timeout=timeout_seconds)
        stage_logger.info(f"{stage_name} complete - Cost: ${total_cost_usd:.4f} - Tool calls: {tool_call_counter}")
        return total_cost_usd, None

    except asyncio.TimeoutError:
        execution_error = f"Agent execution timed out after {timeout_seconds} seconds"
        stage_logger.error(f"{stage_name}: {execution_error}")
        return total_cost_usd, execution_error

    except Exception as e:
        execution_error = f"Agent execution failed: {type(e).__name__}: {str(e)}"
        stage_logger.error(f"{stage_name}: {execution_error}")
        # Log the full exception for debugging
        import traceback
        stage_logger.error(f"{stage_name}: Full traceback:\n{traceback.format_exc()}")
        return total_cost_usd, execution_error
