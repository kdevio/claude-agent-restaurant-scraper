#!/usr/bin/env python
"""
Multi-stage pipeline prompts for Claude Agent SDK restaurant scraper.

This module provides specialized prompts for each stage of the scraping pipeline:
- URL Discovery: Find restaurant URLs via Google search
- Restaurant Scrape: Scrape restaurant pages (HTML/PDF/screenshots) using Playwright
- File Parsing: Extract structured menu data from captured content
"""

from pathlib import Path


def get_url_discovery_prompt(
    search_query: str,
    num_restaurants: int,
    output_dir: str
) -> str:
    """
    Generate prompt for URL Discovery stage: Find restaurant URLs via Google search.

    Args:
        search_query: Google search query
        num_restaurants: Number of restaurant URLs to collect
        output_dir: Output directory path

    Returns:
        Formatted prompt string
    """
    return f"""You are a web research specialist collecting restaurant URLs from Google search.

TASK: Collect {num_restaurants} restaurant website URLs for the search query: "{search_query}"

START IMMEDIATELY - DO NOT explain or plan, just begin executing the steps below.

PHASE 1: GOOGLE SEARCH (Human-like behavior to avoid CAPTCHA)
1. Navigate to Google homepage: https://www.google.com
2. Wait 1-2 seconds (human-like pause)
3. Click on the search input box
4. Type the search query slowly using browser_type with slowly=True: "{search_query}"
5. Submit the search (press Enter)
6. Wait for results to load
7. DO NOT navigate to the search URL again - you're already on the results page after submission

PHASE 2: LOCATE SEARCH RESULTS
- Look for Google Places section (structured business cards with names, ratings, addresses)
- Places section appears BEFORE organic search results
- IF Places section exists with multiple businesses:
  * Look for "More places" button
  * If "More places" button is NOT visible, scroll down until you can see it
  * If "More places" button exists, click it to expand the full Places list
  * AFTER clicking "More places", scroll to bottom to see all expanded businesses
- IF single business result (specific restaurant search):
  * Skip "More places" - it won't exist for single results
  * Proceed directly to URL collection

PHASE 3: COLLECT WEBSITE URLs (IN ORDER)
1. Process businesses in the EXACT ORDER they appear in Places section
2. Start with the FIRST business card (top-left)
3. Click on the business card to open Google info panel
4. Find and copy the business website URL from the panel
5. Close the panel
6. Move to the NEXT business card in order (left to right, top to bottom)
7. Repeat until you have {num_restaurants} website URLs
8. If you need more businesses, use pagination (click numbered pages or Next button)
9. DO NOT visit any websites yet - just collect the URLs

PHASE 4: SAVE URLs TO FILE
1. Create directory: create_directory(path="{output_dir}")
2. Write all collected URLs to file: write_file(path="{output_dir}/urls.txt", content="url1\\nurl2\\nurl3")
3. One URL per line, in the order collected

CRITICAL RULES:
- Process businesses in the EXACT ORDER they appear in Places section
- MUST create urls.txt with all URLs before finishing
- MUST visit actual business websites - do NOT extract info from Google Places panels
- Maintain the same order throughout
- Complete this task when urls.txt is saved

YOUR JOB IS COMPLETE when you have saved {output_dir}/urls.txt with {num_restaurants} URLs.
"""


def get_restaurant_scrape_prompt(
    restaurant_url: str,
    restaurant_index: int,
    output_dir: str
) -> str:
    """
    Generate prompt for Restaurant Scrape stage: Scrape restaurant pages.

    Args:
        restaurant_url: Single restaurant URL to scrape
        restaurant_index: Index of this restaurant (for logging)
        output_dir: Output directory path

    Returns:
        Formatted prompt string
    """
    return f"""You are a web scraping specialist collecting data for a single restaurant.

RESTAURANT: {restaurant_url}
OUTPUT DIRECTORY: {output_dir}

YOUR TASK: Collect contact information and save all menu HTML + screenshots

IMPORTANT FILE DOWNLOAD GUIDANCE:
- ✅ USE curl -L for downloading PDF and HTML files (e.g., curl -L -o "menu.pdf" "url")
- ✅ ALWAYS include -L flag to follow redirects (many URLs redirect to CDN locations)
- ✅ USE browser_evaluate for DOM operations only (extracting data, getting URLs, scrolling)
- ❌ DO NOT use browser_evaluate + Bash to download large files (causes buffer overflow due to command length limits)
- ✅ USE mcp__filesystem__write_file to save all files (PDFs, HTML, JSON)
- ✅ USE mcp__playwright__browser_take_screenshot to save screenshots
- Never download files to /tmp - save directly to the output directory

WHY:
- Passing large base64-encoded files through Bash commands hits command length limits and truncates data
- Many restaurant sites use redirects (302) to CDN URLs - without -L flag, curl saves 0-byte redirect responses
- curl -L handles large file downloads (2MB+ PDFs) and redirects perfectly

START IMMEDIATELY - DO NOT explain or plan, just begin executing the steps below.

PHASE 1: EXTRACT CONTACT INFORMATION
1. Navigate to: {restaurant_url}
2. Extract contact information:
   - Restaurant name
   - Phone number (formats: (XXX) XXX-XXXX, XXX-XXX-XXXX, XXX.XXX.XXXX)
   - Email address (contains @)
   - Physical address (street, city, state, zip)
3. If contact info is missing, check "Contact" or "About" pages
4. Save contact info to: write_file(path="{output_dir}/contact_info.json", content={{
     "url": "{restaurant_url}",
     "name": "..." or null,
     "phone": "..." or null,
     "email": "..." or null,
     "address": "..." or null
   }})

PHASE 2: COLLECT ALL MENU DATA
Look for ALL menu types available on the website (e.g., food menus, drink menus, seasonal menus, etc.)

IMPORTANT: Menus may be organized as:
- Separate pages with different URLs
- Tabs or buttons on the same page
- Expandable sections
- Dropdown selections

For EACH distinct menu found, follow this workflow:

1. ACCESS THE MENU:
   - If separate URL: Navigate to that URL
   - If tab/button on same page: Click the tab/button to reveal that menu section
   - If dropdown: Select the menu option from dropdown
   - Wait for content to fully load after clicking/navigating

2. DETERMINE MENU TYPE AND CREATE DIRECTORY:
   - Identify what type of menu this is (use the label/name from the website)
   - Create directory: create_directory(path="{output_dir}/menus/{{menu_type}}")
   - Use lowercase, hyphenated names
   - Examples: "lunch", "dinner", "drinks", "brunch", "happy-hour", "wine-list", "all-day"

3. CHECK IF MENU IS A PDF:
   - Check current URL with: browser_evaluate(function="() => window.location.href")
   - If URL ends with .pdf OR if you clicked a PDF link:
     a) Get the PDF URL: pdf_url = browser_evaluate(function="() => window.location.href")
     b) Download the PDF using curl with -L flag to follow redirects:
        Bash: curl -L -o "{output_dir}/menus/{{menu_type}}/menu.pdf" "{{pdf_url}}"
     c) Set pdf_saved: true in metadata
     d) SKIP steps 4 and 5 (HTML and screenshot) for PDFs
     e) Go directly to step 6 to save metadata

4. FOR NON-PDF MENUS - SAVE HTML:
   Choose the best method based on page type:

   OPTION A - For static pages (preferred):
   - Get the current URL: html_url = browser_evaluate(function="() => window.location.href")
   - Download with curl using -L flag to follow redirects: Bash: curl -L -s "{{html_url}}" -o "{output_dir}/menus/{{menu_type}}/menu.html"

   OPTION B - For dynamic/JavaScript-heavy pages only:
   - Extract rendered HTML: html = browser_evaluate(function="() => document.documentElement.outerHTML")
   - Save with: mcp__filesystem__write_file(path="{output_dir}/menus/{{menu_type}}/menu.html", content=html)

   Use OPTION A (curl) when possible - it's faster and captures the original HTML.
   Only use OPTION B when the page requires JavaScript rendering to show menu content.

5. FOR NON-PDF MENUS - TAKE SCREENSHOT:
   - Scroll through entire menu: browser_evaluate(function="() => window.scrollTo(0, document.body.scrollHeight)")
   - Wait for images to load: browser_evaluate(function="() => new Promise(resolve => setTimeout(resolve, 3000))")
   - CRITICAL: Take screenshot using mcp__playwright__browser_take_screenshot with RELATIVE PATH ONLY:

     ✅ CORRECT (relative path):
     mcp__playwright__browser_take_screenshot(filename="menus/{{menu_type}}/menu.png", fullPage=true)

     ❌ WRONG (absolute or full path - DO NOT DO THIS):
     mcp__playwright__browser_take_screenshot(filename="{output_dir}/menus/{{menu_type}}/menu.png", fullPage=true)
     mcp__playwright__browser_take_screenshot(filename="data/20251110232826/stage2/outputs/restaurant_1/outputs/menus/{{menu_type}}/menu.png", fullPage=true)

   - ALWAYS use ONLY the relative path starting with "menus/" - the MCP server handles the rest

6. Save metadata using mcp__filesystem__write_file:
   mcp__filesystem__write_file(path="{output_dir}/menus/{{menu_type}}/metadata.json", content={{
     "menu_url": "current page URL",
     "menu_type": "descriptive name",
     "pdf_saved": true (if PDF) or false (if HTML),
     "html_saved": true (if HTML saved) or false (if PDF),
     "screenshot_saved": true (if screenshot taken) or false (if PDF),
     "collection_date": "YYYY-MM-DD"
   }})

7. REPEAT for each distinct menu found - do NOT stop after first menu

CRITICAL RULES:
- For PDF menus: Use curl to download, skip HTML/screenshot
- For HTML menus: Use curl for static pages OR browser_evaluate for dynamic pages, plus take screenshot
- NEVER save files to /tmp - save directly to output directory
- Each distinct menu gets its own directory based on its type/name
- Use RELATIVE paths for screenshots: menus/{{menu_type}}/menu.png (NOT absolute paths)
- If menus are tabs/sections on same page, click through EACH one and capture separately
- Extract ALL menus available on the website
- Do NOT stop until all menus are captured
- Use null for missing contact data - do NOT make up information

YOUR JOB IS COMPLETE when you have:
1. Saved contact_info.json
2. For each menu found:
   - If PDF: Saved menu.pdf + metadata.json
   - If HTML: Saved menu.html + menu.png + metadata.json
"""


def get_file_parsing_prompt(
    menu_inputs_dir: Path,
    restaurant_name: str,
    restaurant_url: str,
    menu_url: str,
    pdf_pages: list = None
) -> str:
    """
    Generate prompt for File Parsing stage: Extract structured menu data.

    Args:
        menu_inputs_dir: Directory containing input menu files (menu.html, menu.png, etc.)
        restaurant_name: Name of the restaurant
        restaurant_url: Main restaurant URL
        menu_url: URL of this specific menu
        pdf_pages: Optional list of paths to split PDF pages (if PDF was split)

    Returns:
        Formatted prompt string
    """
    # Convert to absolute paths
    menu_inputs_abs = menu_inputs_dir.resolve()
    menu_outputs_abs = (menu_inputs_dir.parent / "outputs").resolve()

    return f"""You are a menu data extraction specialist.

INPUT DIRECTORY: {menu_inputs_abs}
OUTPUT DIRECTORY: {menu_outputs_abs}
RESTAURANT: {restaurant_name}
RESTAURANT URL: {restaurant_url}
MENU URL: {menu_url}

YOUR TASK: Extract structured menu data from PDF, HTML, or screenshot

IMPORTANT RESTRICTIONS:
- ONLY use the built-in Read tool to read files (NOT mcp__filesystem__read_text_file or mcp__filesystem__read_media_file)
- ONLY use mcp__filesystem__write_file to save the output JSON file
- The Read tool handles most file types (text, images, PDFs), but large files (>1MB) may fail
- NOTE: If this menu was filtered by main.py due to large PDF size, you won't see this prompt

START IMMEDIATELY - DO NOT explain or plan, just begin executing the extraction steps below.

AVAILABLE INPUT FILES (use these EXACT absolute paths):
- {menu_inputs_abs}/metadata.json (menu metadata - check this FIRST)
- {menu_inputs_abs}/menu.pdf (PDF file, if this was a PDF menu)
- {menu_inputs_abs}/menu.html (saved HTML, if this was an HTML menu)
- {menu_inputs_abs}/menu.png (screenshot, if this was an HTML menu)
{"- " + chr(10).join(f"{menu_inputs_abs}/{p.name} (split page {i+1})" for i, p in enumerate(pdf_pages)) if pdf_pages else ""}

EXTRACTION STRATEGY:
1. Use Read tool to read metadata.json and check pdf_saved, html_saved, screenshot_saved, pdf_split
2. IF PDF MENU (pdf_saved: true):
   a) Check metadata.json for "pdf_split" field
   b) IF pdf_split is true:
      - Read metadata.json to get "pdf_pages_files" (list of page filenames)
      - IMPORTANT: Read pages ONE AT A TIME, SEQUENTIALLY (not in parallel)
      - Use Read tool to read the first file, then the second, then the third, etc.
      - Files are in {menu_inputs_abs}/ directory (e.g., page_1.pdf, page_2.png, etc.)
      - Extract menu items from ALL pages and combine into single output
      - Set extraction_source: "pdf_split"
   c) IF pdf_split is false or missing:
      - Use Read tool to read menu.pdf file directly
      - Extract all menu items from the PDF
      - Set extraction_source: "pdf"
3. IF HTML MENU (html_saved: true):
   - FIRST: Use Read tool to read menu.html
   - Look for menu items (names, prices, descriptions, categories) in the HTML
   - If menu items are clearly visible in HTML, extract from HTML and set extraction_source: "html"
   - ONLY if menu items are NOT clear or visible in HTML: Use Read tool to read menu.png screenshot
   - Set extraction_source: "html" or "image" depending on which source you used

OUTPUT FORMAT:
Save to this EXACT absolute path: {menu_outputs_abs}/menu_items.json
(Use mcp__filesystem__write_file with path="{menu_outputs_abs}/menu_items.json")

{{
  "restaurant_name": "{restaurant_name}",
  "restaurant_url": "{restaurant_url}",
  "menu_url": "{menu_url}",
  "menu_type": "type from metadata",
  "extraction_source": "pdf | pdf_split | html | image" (which source you used),
  "items": [
    {{
      "name": "Grilled Salmon",
      "price": "$24.95",
      "description": "Fresh Atlantic salmon with seasonal vegetables",
      "category": "Entrees"
    }},
    {{
      "name": "Caesar Salad",
      "price": "$12.50",
      "description": "Romaine lettuce, parmesan, croutons, house-made dressing",
      "category": "Appetizers"
    }}
  ]
}}

EXTRACTION RULES:
- Clean up HTML entities like &amp; to &
- Remove special characters like ® © ™ from names
- Preserve all prices EXACTLY as they appear
- Group items by their menu sections/categories
- If an item has no description, use null
- If price is not visible, use null
- Extract EVERY item you can find

CRITICAL: Return ONLY valid JSON. No markdown, no explanations.

YOUR JOB IS COMPLETE when you have saved menu_items.json with all extracted items.
"""
