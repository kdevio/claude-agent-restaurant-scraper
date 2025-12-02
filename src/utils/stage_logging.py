"""
Logging utilities for stage-specific logging with isolation.

Provides functions for setting up isolated loggers for each pipeline stage
to prevent log cross-contamination when stages run in parallel.
"""

import io
import logging
import sys
from pathlib import Path


def setup_stage_logging(stage_name: str, output_dir: Path) -> tuple[logging.Logger, logging.FileHandler]:
    """
    Setup file-based logging for a specific stage with isolated logger.

    Creates a stage-specific logger to prevent log cross-contamination when
    multiple stages run in parallel (e.g., menu extraction tasks).

    Args:
        stage_name: Name of the stage (e.g., "url_discovery", "restaurant_scrape_restaurant_1")
        output_dir: Output directory for the stage

    Returns:
        Tuple of (logger, file_handler) for this stage
    """
    log_dir = output_dir / "metadata"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "execution.log"

    # Create stage-specific logger (not root logger) to isolate logs
    stage_logger = logging.getLogger(stage_name)
    stage_logger.setLevel(logging.INFO)

    # Remove any existing handlers to prevent duplicates if function is called multiple times
    stage_logger.handlers.clear()

    # Prevent propagation to root logger (complete isolation)
    stage_logger.propagate = False

    # Create file handler
    file_handler = logging.FileHandler(log_file, mode='a')
    file_handler.setLevel(logging.INFO)
    file_handler.setFormatter(logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    ))

    # Add handler to stage-specific logger (not root logger)
    stage_logger.addHandler(file_handler)

    stage_logger.info(f"Stage logging initialized: {log_file}")
    return stage_logger, file_handler


def cleanup_stage_logging(stage_logger: logging.Logger, file_handler: logging.FileHandler):
    """
    Remove file handler from stage-specific logger and close it.

    Args:
        stage_logger: The stage-specific logger
        file_handler: The file handler to remove and close
    """
    stage_logger.removeHandler(file_handler)
    file_handler.close()


class StdoutStderrCapture:
    """
    Context manager to capture stdout and stderr to a logger.

    This ensures all print statements and error output from the agent
    execution are captured in the log file alongside logger calls.
    """

    def __init__(self, logger: logging.Logger):
        self.logger = logger
        self.stdout_buffer = io.StringIO()
        self.stderr_buffer = io.StringIO()
        self.old_stdout = None
        self.old_stderr = None

    def __enter__(self):
        # Save original streams
        self.old_stdout = sys.stdout
        self.old_stderr = sys.stderr

        # Redirect to buffers
        sys.stdout = self.stdout_buffer
        sys.stderr = self.stderr_buffer

        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        # Restore original streams
        sys.stdout = self.old_stdout
        sys.stderr = self.old_stderr

        # Log captured stdout
        stdout_content = self.stdout_buffer.getvalue()
        if stdout_content:
            for line in stdout_content.splitlines():
                if line.strip():  # Skip empty lines
                    self.logger.info(f"[STDOUT] {line}")

        # Log captured stderr
        stderr_content = self.stderr_buffer.getvalue()
        if stderr_content:
            for line in stderr_content.splitlines():
                if line.strip():  # Skip empty lines
                    self.logger.error(f"[STDERR] {line}")

        # Close buffers
        self.stdout_buffer.close()
        self.stderr_buffer.close()

        return False  # Don't suppress exceptions
