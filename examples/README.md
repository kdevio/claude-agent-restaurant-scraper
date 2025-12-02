# Example Output Structure

This directory demonstrates the **actual output structure** from a real scraping run. This mirrors what you'll see when you run the scraper yourself.

## About This Example

**Source:** Real run from November 11, 2025
**Query:** "top rated Indian restaurants NYC"
**Full Results:** 3 restaurants, 9 menus, 523 items extracted
**Total Cost:** $4.54

**This example shows:** 2 restaurants with 3 total menus
- **Restaurant 1** (Cloves Indian): food menu + drinks menu
- **Restaurant 2** (Bungalow): dinner menu

---

## Directory Structure

```
examples/
├── README.md                                      # 📖 This file
├── results.json                                   # 📊 Consolidated pipeline results
│
├── url_discovery/                                 # Stage 1: URL Collection
│   ├── outputs/
│   │   └── urls.txt                              # 3 restaurant URLs
│   └── metadata/
│       ├── tool_calls.json                       # Agent tool call log
│       ├── agent_text.json                       # Agent text responses
│       └── _SUCCESS                              # ✓ Stage completion marker
│
├── restaurant_scrape/                             # Stage 2: Restaurant Scraping
│   └── outputs/
│       ├── restaurant_1/                         # Cloves Indian Cuisine
│       │   ├── inputs/
│       │   │   └── url.txt                       # Input: restaurant URL
│       │   ├── outputs/
│       │   │   ├── contact_info.json             # 📇 Contact information
│       │   │   └── menus/
│       │   │       ├── food/
│       │   │       │   └── metadata.json         # Menu capture metadata
│       │   │       └── drinks/
│       │   │           └── metadata.json
│       │   └── metadata/
│       │       ├── tool_calls.json
│       │       ├── agent_text.json
│       │       └── _SUCCESS                      # ✓ Restaurant completed
│       │
│       └── restaurant_2/                         # Bungalow
│           ├── inputs/
│           │   └── url.txt
│           ├── outputs/
│           │   ├── contact_info.json
│           │   └── menus/
│           │       └── dinner/
│           │           └── metadata.json
│           └── metadata/
│               ├── tool_calls.json
│               ├── agent_text.json
│               └── _SUCCESS
│
└── file_parsing/                                  # Stage 3: Menu Extraction
    └── outputs/
        ├── restaurant_1/
        │   └── menus/
        │       ├── food/
        │       │   ├── inputs/                    # Files from Stage 2
        │       │   ├── outputs/
        │       │   │   └── menu_items.json       # 🍽️ 69 menu items
        │       │   └── metadata/
        │       │       ├── tool_calls.json
        │       │       ├── agent_text.json
        │       │       └── _SUCCESS              # ✓ Menu completed
        │       │
        │       └── drinks/
        │           ├── inputs/
        │           ├── outputs/
        │           │   └── menu_items.json       # 🍷 5 drink items
        │           └── metadata/
        │               ├── tool_calls.json
        │               ├── agent_text.json
        │               └── _SUCCESS
        │
        └── restaurant_2/
            └── menus/
                └── dinner/
                    ├── inputs/
                    ├── outputs/
                    │   └── menu_items.json       # 🍽️ 33 menu items
                    └── metadata/
                        ├── tool_calls.json
                        ├── agent_text.json
                        └── _SUCCESS
```

---

## Quick Start: Key Files to Check

### 1. 📊 [results.json](results.json) - **START HERE**
Consolidated output with all restaurants, menus, and statistics in one file.

### 2. 📇 Contact Information
- [restaurant_1/contact_info.json](restaurant_scrape/outputs/restaurant_1/outputs/contact_info.json) - Cloves Indian
- [restaurant_2/contact_info.json](restaurant_scrape/outputs/restaurant_2/outputs/contact_info.json) - Bungalow

### 3. 🍽️ Extracted Menus
- [restaurant_1/food/menu_items.json](file_parsing/outputs/restaurant_1/menus/food/outputs/menu_items.json) - 69 food items
- [restaurant_1/drinks/menu_items.json](file_parsing/outputs/restaurant_1/menus/drinks/outputs/menu_items.json) - 5 drink items
- [restaurant_2/dinner/menu_items.json](file_parsing/outputs/restaurant_2/menus/dinner/outputs/menu_items.json) - 33 dinner items

---

## File Formats Explained

### Stage 1: URLs ([urls.txt](url_discovery/outputs/urls.txt))
```
http://clovesindiannyc.com/
https://www.bungalowny.com/
http://35.patialany.com/
```

### Stage 2: Contact Info
```json
{
  "url": "http://clovesindiannyc.com/",
  "name": "Cloves Indian Cuisine",
  "phone": "(646)-398-9444",
  "email": "clovesindian1@gmail.com",
  "address": "66 Madison Avenue, New York, NY 10016"
}
```

### Stage 2: Menu Metadata
Tells Stage 3 what files are available:
```json
{
  "menu_type": "Food Menu - Lunch & Dinner",
  "menu_url": "https://clovesindiannyc.com/...",
  "html_saved": false,
  "screenshot_saved": true,
  "pdf_saved": false
}
```

### Stage 3: Menu Items (THE GOLD!)
```json
{
  "restaurant_name": "Cloves Indian Cuisine",
  "restaurant_url": "http://clovesindiannyc.com/",
  "menu_url": "https://clovesindiannyc.com/...",
  "menu_type": "Food Menu - Lunch & Dinner",
  "extraction_source": "image",
  "items": [
    {
      "name": "Vegetable Samosa",
      "price": "$7.50",
      "description": "Crispy pastries filled with spiced potatoes and peas",
      "category": "Appetizers"
    },
    ...
  ]
}
```

---

## Understanding the Structure

### Three Stages = Three Directories

**Stage 1:** URL collection (1 agent run)
- Input: Google search query
- Output: List of restaurant URLs

**Stage 2:** Restaurant scraping (3 sequential runs, 1 per restaurant)
- Input: Single restaurant URL
- Output: Contact info + menu HTML/screenshots/PDFs

**Stage 3:** Menu extraction (9 parallel runs, 1 per menu)
- Input: Menu files from Stage 2
- Output: Structured JSON with menu items

### The `_SUCCESS` Marker Pattern

Every completed task gets a `_SUCCESS` marker file. This enables **automatic resume**:

```bash
# If your run crashes, just re-run with the same output directory
python src/main.py --output-dir data/20251111103110
```

The scraper will:
- ✓ Skip Stage 1 if `url_discovery/metadata/_SUCCESS` exists
- ✓ Skip Restaurant 1 if `restaurant_scrape/outputs/restaurant_1/metadata/_SUCCESS` exists
- ✓ Skip completed menus in Stage 3
- ⚠️ Continue from where it left off

### Metadata Files

Each stage/task creates metadata:
- `tool_calls.json` - Every tool the agent called (for debugging)
- `agent_text.json` - All text responses from the agent
- `_SUCCESS` - Empty file indicating completion

---

## Extraction Sources

The scraper adapts based on what's available:

| Source | When Used | Quality | Cost/Menu |
|--------|-----------|---------|-----------|
| `"html"` | HTML file available | Best | $0.06-0.19 |
| `"image"` | HTML too large/complex | Very good | $0.11-0.52 |
| `"pdf"` | Restaurant has PDF menu | Good | $0.13-0.37 |
| `"pdf_split"` | PDF >1MB (auto-split) | Good | $0.13-0.40 |

**In this example:**
- Restaurant 1 food menu: extracted from `"image"` (screenshot)
- Restaurant 1 drinks menu: extracted from `"image"`
- Restaurant 2 dinner menu: extracted from `"pdf_split"` (large PDF split into pages)

---

## What's NOT in This Example

To keep the download size small (~1.3MB), we excluded:
- Large HTML files (~50-200KB each)
- Full-page screenshots (~500KB-2MB each)
- PDF files (varies)
- Complete tool call logs (can be 1MB+)

Your real runs will include these files in their respective directories.

---

## Cost Breakdown (Full Run)

From the actual run that generated this example:

| Stage | Cost | Details |
|-------|------|---------|
| Stage 1 | $0.55 | Google search → 3 URLs |
| Stage 2 | $2.27 | 3 restaurants, 9 menus captured |
| Stage 3 | $1.73 | 523 items extracted from 9 menus |
| **Total** | **$4.54** | Complete pipeline |

**Per-item cost:** $0.0087 (less than 1¢ per menu item!)

---

## How to Use This Reference

1. **Browse the structure** - See how outputs are organized
2. **Check the JSON formats** - Understand the data schema
3. **Run your own scrape** - Compare your output to this structure
4. **Debug issues** - If your structure looks different, something went wrong

---

## Running Your Own Scrape

```bash
# Basic 3-restaurant run
python src/main.py \
  --query "top rated Italian restaurants Boston" \
  --num-restaurants 3 \
  --max-cost 5.0

# Output appears in: data/YYYYMMDDHHMMSS/
# Structure will match this example exactly!
```

---

## Next Steps

- See [../README.md](../README.md) for installation and usage
- Check [results.json](results.json) to see the consolidated output format
- Explore the stage directories to understand the data flow

**Questions?** Open an issue on GitHub!
