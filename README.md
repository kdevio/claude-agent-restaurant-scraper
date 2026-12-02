# Claude Agent Scraper - Agentic Web Scraping with MCP

A production-ready restaurant menu scraper built with Anthropic's Claude Agent SDK. This system demonstrates intelligent web scraping using AI agents that navigate websites like humans, adapting to different structures without brittle CSS selectors.

📖 **Read the write-up:** [Building an Agentic Web Scraper with the Claude Agent SDK + Playwright MCP (Medium)](https://medium.com/@sal_50154/building-an-agentic-web-scraper-with-the-claude-agent-sdk-playwright-mcp-tips-tricks-and-06238776abc0)

![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)
![Claude Agent SDK](https://img.shields.io/badge/Claude-Agent%20SDK-orange.svg)
![MCP](https://img.shields.io/badge/MCP-Playwright-green.svg)

## Overview

This scraper operates as a three-stage pipeline:

1. **Stage 1: URL Collection** - Searches Google and collects restaurant URLs
2. **Stage 2: Restaurant Scraping** - Extracts contact info and captures menu HTML/screenshots (sequential)
3. **Stage 3: Menu Extraction** - Extracts structured data from menus (parallel)

### Key Features

- **Intelligent Navigation**: Adapts to different website structures semantically
- **Multi-modal Processing**: Handles HTML, screenshots, and PDFs
- **Automatic Resume**: Detects partial failures and resumes from checkpoints
- **Cost Tracking**: Real-time API cost monitoring with budget limits
- **Security Guardrails**: Validates operations to prevent dangerous file/network access
- **Comprehensive Logging**: Complete audit trail of every agent action

### Architecture Highlights

- **Stage 2 runs sequentially** due to Playwright MCP single-browser limitation
- **Stage 3 runs in parallel** (configurable workers) for fast menu extraction
- **Checkpoint-based resume** via `_SUCCESS` marker files
- **Structured output** with consolidated JSON results

---

## Quick Start

### Prerequisites

Before installation, ensure you have:

#### 1. Python 3.10 or higher
```bash
python --version  # Should show Python 3.10+
```

**Installation:**
- **macOS**: `brew install python@3.10` or download from [python.org](https://www.python.org/downloads/)
- **Linux**: `sudo apt install python3.10 python3.10-venv` (Ubuntu/Debian)
- **Windows**: Download from [python.org](https://www.python.org/downloads/)

#### 2. Node.js 18+ and npm
```bash
node --version  # Should show v18+
npm --version   # Should show 9+
```

**Why needed?** The scraper uses MCP (Model Context Protocol) servers that run via `npx`:
- `@playwright/mcp` - Browser automation with Chromium
- `@modelcontextprotocol/server-filesystem` - Sandboxed file operations

**Installation:**
- **macOS**: `brew install node`
- **Linux**:
  ```bash
  curl -fsSL https://deb.nodesource.com/setup_20.x | sudo -E bash -
  sudo apt-get install -y nodejs
  ```
- **Windows**: Download from [nodejs.org](https://nodejs.org/)

#### 3. Anthropic API Key

You'll need a Claude API key with access to Claude Sonnet 4.5:

1. Sign up at [console.anthropic.com](https://console.anthropic.com/)
2. Generate an API key
3. Set environment variable:
   ```bash
   export ANTHROPIC_API_KEY="sk-ant-..."
   ```

Add to your shell profile (`~/.bashrc`, `~/.zshrc`, etc.) to persist:
```bash
echo 'export ANTHROPIC_API_KEY="sk-ant-..."' >> ~/.zshrc
source ~/.zshrc
```

### Installation

1. **Clone the repository:**
   ```bash
   git clone https://github.com/kdevio/claude-agent-scraper.git
   cd claude-agent-scraper
   ```

2. **Create virtual environment:**
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # On Windows: .venv\Scripts\activate
   ```

3. **Install Python dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Verify MCP servers are accessible:**
   ```bash
   # Test Playwright MCP (first run installs packages + downloads Chromium browser)
   npx @playwright/mcp --help

   # Test Filesystem MCP
   npx @modelcontextprotocol/server-filesystem --help
   ```

   **First run behavior:**
   - MCP packages install automatically via `npx -y` (auto-accept)
   - **Playwright automatically downloads Chromium browser** (~100MB) on first use
   - Browser is cached at `~/.cache/ms-playwright/` (Linux/macOS) or `%USERPROFILE%\AppData\Local\ms-playwright` (Windows)
   - **No manual Chrome/ChromeDriver installation needed** - Playwright handles everything

   This takes 1-2 minutes on first run. Subsequent runs use the cached browser and are instant.

### Usage

#### Basic Example: Scrape 3 Restaurants

```bash
python -m src.main \
  --query "top rated Indian restaurants NYC" \
  --max-restaurants 3 \
  --max-cost 5.0
```

**Output:**
```
Stage 1: URL COLLECTION
  ✓ Collected 3 restaurant URLs (Cost: $0.51)

Stage 2: RESTAURANT SCRAPING (SEQUENTIAL)
  ✓ Restaurant 1: Cloves Indian Cuisine - 3 menus found
  ✓ Restaurant 2: Tamarind Tribeca - 2 menus found
  ✓ Restaurant 3: Junoon - 3 menus found

Stage 3: MENU EXTRACTION (PARALLEL)
  ✓ Extracted 8 menus (Cost: $0.80)

✅ Pipeline complete!
   Results: data/20251111002129/results.json
   Total cost: $2.51
```

#### Resume from Previous Run

If the scraper stops (network issue, cost limit, etc.), resume using the output directory:

```bash
python -m src.main --output-dir data/20251111002129
```

The scraper detects completed stages via `_SUCCESS` marker files and skips them.

#### Advanced Options

```bash
python -m src.main \
  --query "best pizza NYC" \
  --max-restaurants 10 \
  --max-cost 10.0 \
  --max-workers 10 \
  --max-turns 30 \
  --model claude-sonnet-4-5-20250929
```

**Parameters:**
- `--query` - Google search query (required for new runs)
- `--max-restaurants` - Number of restaurants to scrape (default: 3)
- `--max-cost` - Maximum USD cost before halting (default: $5.00)
- `--max-workers` - Parallel workers for Stage 3 (default: 5)
- `--max-turns` - Max turns per agent (default: None/unlimited)
- `--model` - Claude model to use (default: claude-sonnet-4-5-20250929)
- `--output-dir` - Output directory (creates timestamped dir or resumes existing)

### Output Structure

```
data/20251128012243/
├── results.json                    # Consolidated results
├── tool_calls.json                 # All tool calls across stages
├── url_discovery/
│   ├── outputs/
│   │   └── urls.txt               # Collected URLs
│   └── metadata/
│       ├── _SUCCESS               # Completion marker
│       ├── tool_calls.json
│       ├── agent_text.json
│       └── execution.log
├── restaurant_scrape/
│   ├── inputs/
│   │   └── urls.txt               # URLs from url_discovery
│   ├── outputs/
│   │   ├── restaurant_1/
│   │   │   ├── inputs/
│   │   │   │   └── url.txt
│   │   │   ├── outputs/
│   │   │   │   ├── contact_info.json
│   │   │   │   └── menus/
│   │   │   │       ├── dinner/
│   │   │   │       │   ├── menu.pdf
│   │   │   │       │   └── metadata.json
│   │   │   │       └── drinks/
│   │   │   │           └── ...
│   │   │   └── metadata/
│   │   │       ├── _SUCCESS
│   │   │       ├── tool_calls.json
│   │   │       ├── agent_text.json
│   │   │       └── execution.log
│   │   └── restaurant_2/
│   │       └── ...
│   └── metadata/
│       ├── _SUCCESS
│       ├── tool_calls.json
│       └── agent_text.json
└── file_parsing/
    ├── outputs/
    │   └── restaurant_1/
    │       └── menus/
    │           └── dinner/
    │               ├── inputs/    # Copied from restaurant_scrape
    │               │   ├── menu.pdf
    │               │   └── metadata.json
    │               ├── outputs/
    │               │   └── menu_items.json  # Structured menu data
    │               └── metadata/
    │                   ├── _SUCCESS
    │                   ├── tool_calls.json
    │                   ├── agent_text.json
    │                   └── execution.log
    └── metadata/
        ├── _SUCCESS
        ├── tool_calls.json
        └── agent_text.json
```

---

## Example Output

### Extracted Menu Items (`menu_items.json`)

```json
{
  "restaurant_name": "Cloves Indian Cuisine",
  "restaurant_url": "http://clovesindiannyc.com/",
  "menu_url": "http://clovesindiannyc.com/menu",
  "menu_type": "food",
  "extraction_source": "html",
  "items": [
    {
      "name": "Vegetable Samosa",
      "price": "$7.95",
      "description": "Crispy pastry stuffed with spiced potatoes and peas",
      "category": "Appetizers"
    },
    {
      "name": "Chicken Tikka Masala",
      "price": "$18.95",
      "description": "Tender chicken in creamy tomato sauce",
      "category": "Entrees"
    }
  ]
}
```

### Contact Information (`contact_info.json`)

```json
{
  "url": "http://clovesindiannyc.com/",
  "name": "Cloves Indian Cuisine",
  "phone": "(646)-398-9444",
  "email": "clovesindian1@gmail.com",
  "address": "66 Madison Avenue, New York, NY 10016"
}
```

---

## Security Features

### Built-in Guardrails

1. **File Operation Validation** (`validate_file_operations()`):
   - Blocks executable files (.exe, .sh, .bat)
   - Blocks sensitive filenames (.env, credentials, tokens)
   - Prevents writes to private/internal URLs

2. **Tool Whitelisting**:
   - Stage 1: Only Playwright navigation + filesystem write
   - Stage 2: Adds screenshot capabilities
   - Stage 3: Only Read + filesystem write (no browser)

3. **Sandboxed MCP Servers**:
   - Filesystem MCP rooted at stage-specific directories
   - Cannot write outside designated workspace

### Security Best Practices

- Never commit API keys (use environment variables)
- Review `tool_calls.json` to audit agent actions
- Set `max-cost` to prevent unexpected charges
- Run in isolated virtual environment

---

## Troubleshooting

### Issue: "ANTHROPIC_API_KEY not set"

**Solution:**
```bash
export ANTHROPIC_API_KEY="sk-ant-..."
```

### Issue: "Playwright browser not found"

**Cause:** First-time MCP server usage downloads Chromium automatically, but may have been interrupted.

**Solution:**
Playwright MCP handles browser installation automatically - no manual setup needed. If installation was interrupted, run:
```bash
npx playwright install chromium
```

**Note:** You do NOT need Chrome or ChromeDriver installed separately. Playwright bundles its own Chromium browser.

### Issue: Google CAPTCHA Blocking

**Cause:** Google detected bot-like behavior.

**Solutions:**
1. Increase delays in Stage 1 prompt (already configured with human-like pauses)
2. Use residential IP or VPN
3. Manually solve CAPTCHA if you see it during execution

### Issue: "Stage 2 very slow"

**Expected:** Stage 2 is **intentionally sequential** due to Playwright MCP limitation (single browser session). Each restaurant is processed one at a time.

**Average:** ~40-60 seconds per restaurant

### Issue: Menu extraction incomplete

**Check:**
```bash
cat data/TIMESTAMP/file_parsing/outputs/restaurant_1/menus/food/metadata/tool_calls.json
```

Look for errors in tool results. Common causes:
- HTML too large (truncation)
- Screenshot failed to load
- PDF parsing issues

### Issue: "Cost limit exceeded"

**Expected behavior** - prevents runaway costs.

**Solutions:**
1. Increase `--max-cost` if intentional
2. Review `tool_calls.json` for inefficient agent behavior
3. Consider using fewer restaurants or `--max-turns` limit

---

## License

MIT License - see LICENSE file for details

