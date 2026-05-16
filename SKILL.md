---
name: six-sense
description: Browser tab management tool that helps users track and find frequently visited pages. Use when users want to view/find frequently visited pages, check browsing history, manage browser tabs, or say "查网页"/"我要查网页". Also use when users want to add/remove blacklist patterns or rebuild their browsing history database with custom time ranges.
compatibility:
  required_tools:
    - Bash
  dependencies:
    - python3
    - jinja2 (pip install jinja2)
---

# Six Sense - Browser Tab Management

Helps users manage browser tabs by tracking visit frequency and providing visual dashboards.

## Core Philosophy

1. **Close tabs without worry** - All data is safely archived
2. **Find frequently used pages easily** - Sorted by visit count

## Three Core Operations

### 1. View Frequently Visited Pages (查网页)

**When to use:**
- User says "查网页", "我要查网页", "Show me my frequently visited pages"
- User wants to find pages they've visited before
- User wants to see browsing patterns

**How to execute:**
```bash
python3 scripts/six_sense.py
```

This performs an **incremental update** - only queries new data since last run.

### 2. Manage Blacklist

**When to use:**
- User wants to filter out specific domains
- User says "add X to blacklist", "remove X from blacklist", "把 X 加入黑名单"

**How to execute:**
```bash
# Add a pattern (supports wildcards)
python3 scripts/manage_blacklist.py add '*gaiaworks*'
python3 scripts/manage_blacklist.py add '*.ads.com'

# Remove a pattern
python3 scripts/manage_blacklist.py remove 'localhost'

# List all patterns
python3 scripts/manage_blacklist.py list

# Clear all
python3 scripts/manage_blacklist.py clear
```

**Wildcard support:**
- `*gaiaworks*` - Matches any domain containing "gaiaworks"
- `*.ads.com` - Matches any subdomain of ads.com
- `localhost` - Exact match

### 3. Rebuild Database (重建/重构)

**When to use:**
- User says "重建基础库", "重构", "rebuild"
- User wants to scan a different time range
- First-time setup

**How to execute:**
```bash
# Default: 2 months
python3 scripts/six_sense.py --rebuild

# Custom time ranges
python3 scripts/six_sense.py --rebuild --months 3   # 3 months
python3 scripts/six_sense.py --rebuild --months 6   # 6 months (半年)
python3 scripts/six_sense.py --rebuild --months 12  # 1 year (1年)
python3 scripts/six_sense.py --rebuild --months 24  # 2 years (2年)
python3 scripts/six_sense.py --rebuild --months all # All history (所有)
```

**Important:** `--rebuild` clears existing data and rescans from scratch.

## Automatic Filtering

Six Sense automatically filters out:
1. Website homepages (e.g., `https://example.com/`)
2. Local files (`file://` protocol)
3. IP addresses (including localhost)
4. Blacklisted domains (user-defined patterns)

## Data Storage

All data stored in `~/.six-sense/`:
- `data.json` - Tracked pages with visit counts
- `dashboard.html` - Visual dashboard (auto-generated)
- `blacklist.json` - User blacklist patterns

## What Happens When Executed

1. Queries Chrome browser history
2. Merges with existing data (累加 visit counts)
3. Applies filtering rules
4. Generates HTML dashboard
5. Opens dashboard in browser automatically

## Success Indicators

After execution, confirm to user:
- "Dashboard updated and opened"
- "Tracking [N] pages"
- "Data from: [earliest date] to [latest date]"
- If filtered: "[X] pages filtered ([breakdown])"

## Common User Requests

**"查网页"** → Run `python3 scripts/six_sense.py`

**"把 gaiaworks 加入黑名单"** → Run `python3 scripts/manage_blacklist.py add '*gaiaworks*'`

**"重建基础库，扫描最近1年"** → Run `python3 scripts/six_sense.py --rebuild --months 12`

**"查看黑名单"** → Run `python3 scripts/manage_blacklist.py list`

## Error Handling

If browser history read fails:
- Explain the error clearly
- Suggest possible causes (permissions, browser not found)
- Inform user if existing data is still available

## Notes

- Default time range: 2 months (first run or rebuild)
- Incremental updates are fast (only new data)
- Visit counts accumulate across runs (累加 logic)
- Chrome/Chromium only (currently)
- macOS paths (currently)
