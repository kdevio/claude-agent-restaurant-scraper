"""
PDF utilities for handling large PDF files in Claude Agent SDK scraper.

This module provides utilities to automatically detect and split large PDF files
into single-page partitions to work around the Claude Agent SDK's 1MB buffer limit.
"""

import logging
from pathlib import Path
from typing import List, Optional

logger = logging.getLogger(__name__)

import fitz  # PyMuPDF
from pypdf import PdfReader, PdfWriter


def split_pdf_to_pages(
    pdf_path: Path,
    output_dir: Path,
    max_file_size_bytes: int = 1_000_000
) -> Optional[List[Path]]:
    """
    Split a large PDF into single-page PDFs if it exceeds size limit.

    Args:
        pdf_path: Path to the source PDF file
        output_dir: Directory to save split PDF pages
        max_file_size_bytes: Maximum file size before splitting (default: 1MB)

    Returns:
        List of paths to split PDF pages if splitting occurred, None if no split needed
        Returns empty list if splitting failed

    Example:
        >>> pages = split_pdf_to_pages(Path("menu.pdf"), Path("menu_pages"))
        >>> if pages:
        ...     print(f"Split into {len(pages)} pages")
        ... else:
        ...     print("No split needed or splitting failed")
    """
    if not pdf_path.exists():
        logger.error(f"PDF file not found: {pdf_path}")
        return []

    # Check if PDF exceeds size limit
    pdf_size = pdf_path.stat().st_size
    if pdf_size <= max_file_size_bytes:
        logger.info(f"PDF {pdf_path.name} ({pdf_size:,} bytes) is under limit ({max_file_size_bytes:,} bytes). No split needed.")
        return None

    logger.info(f"PDF {pdf_path.name} ({pdf_size:,} bytes) exceeds limit ({max_file_size_bytes:,} bytes). Splitting into pages...")

    try:
        # Create output directory
        output_dir.mkdir(parents=True, exist_ok=True)

        # Read PDF
        reader = PdfReader(pdf_path)
        num_pages = len(reader.pages)
        logger.info(f"PDF has {num_pages} pages")

        # Split into single-page PDFs
        split_pages = []
        for page_num in range(num_pages):
            # Create writer for this page
            writer = PdfWriter()
            writer.add_page(reader.pages[page_num])

            # Save single-page PDF
            output_file = output_dir / f"page_{page_num + 1}.pdf"
            with open(output_file, "wb") as f:
                writer.write(f)

            page_size = output_file.stat().st_size
            logger.info(f"Created {output_file.name} ({page_size:,} bytes)")
            split_pages.append(output_file)

        logger.info(f"Successfully split PDF into {len(split_pages)} pages")
        return split_pages

    except Exception as e:
        logger.error(f"Failed to split PDF {pdf_path}: {e}")
        return []


def should_split_pdf(pdf_path: Path, max_file_size_bytes: int = 1_000_000) -> bool:
    """
    Check if a PDF file should be split based on size.

    Args:
        pdf_path: Path to the PDF file
        max_file_size_bytes: Maximum file size threshold (default: 1MB)

    Returns:
        True if PDF exists and exceeds size limit, False otherwise
    """
    if not pdf_path.exists():
        return False

    pdf_size = pdf_path.stat().st_size
    return pdf_size > max_file_size_bytes


def convert_pdf_page_to_image(
    pdf_path: Path,
    output_path: Path,
    dpi: int = 150
) -> bool:
    """
    Convert a single-page PDF to PNG image using PyMuPDF.

    Args:
        pdf_path: Path to the single-page PDF file
        output_path: Path where PNG should be saved
        dpi: DPI for rendering (default: 150 for good quality with smaller size)

    Returns:
        True if conversion succeeded, False otherwise
    """
    if not pdf_path.exists():
        logger.error(f"PDF file not found: {pdf_path}")
        return False

    try:
        # Open PDF with PyMuPDF
        doc = fitz.open(pdf_path)

        if len(doc) == 0:
            logger.error(f"PDF has no pages: {pdf_path}")
            doc.close()
            return False

        # Get first (and should be only) page
        page = doc[0]

        # Render at desired DPI (72 is default DPI)
        zoom = dpi / 72
        mat = fitz.Matrix(zoom, zoom)
        pix = page.get_pixmap(matrix=mat)

        # Save as PNG
        pix.save(str(output_path))
        doc.close()

        output_size = output_path.stat().st_size
        logger.info(f"Converted {pdf_path.name} to PNG ({output_size:,} bytes)")
        return True

    except Exception as e:
        logger.error(f"Failed to convert PDF {pdf_path} to image: {e}")
        return False
