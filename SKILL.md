---
name: six-sense
description: Browser tab management tool that helps users track and find frequently visited pages. Use when users want to view/find frequently visited pages, check browsing history, manage browser tabs, or say "查网页"/"我要查网页". Also supports AI-powered page content analysis when users explicitly request it with "分析页面"/"analyze pages". Use when users want to add/remove blacklist patterns or rebuild their browsing history database with custom time ranges.
compatibility:
  required_tools:
    - Bash
    - WebFetch (for page analysis)
  dependencies:
    - python3
    - jinja2 (pip install jinja2)
---

# Six Sense - Browser Tab Management

Helps users manage browser tabs by tracking visit frequency and providing visual dashboards with optional AI-powered content analysis.

## Core Philosophy

1. **Close tabs without worry** - All data is safely archived
2. **Find frequently used pages easily** - Sorted by visit count
3. **Understand page content** - AI-powered insights on demand

## Four Core Operations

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

### 2. Analyze Recent Pages (分析页面) - NEW

**When to use:**
- User **explicitly** says "分析页面", "analyze pages", "分析最近的网页"
- User wants AI-generated insights about page content
- User wants to understand what they've been reading

**IMPORTANT:** Only analyze when user explicitly requests it. Never analyze automatically.

**How to execute:**
```bash
# Analyze recent 1-2 days (default and maximum)
python3 scripts/six_sense.py --analyze-recent

# User can request more days, but it's capped at 2 days for safety
python3 scripts/six_sense.py --analyze-recent --analyze-days 5  # Will be capped to 2 days
```

**Safety limits:**
- Maximum 2 days of pages (hard limit to prevent analyzing too many pages)
- Even if user requests more, system caps at 2 days
- Analyzes most visited pages first

**What happens:**
1. Script lists pages from last 1-2 days
2. AI Agent uses WebFetch to analyze each page
3. Generates insights: summary, keywords, page type
4. Saves to cache (7-day TTL)
5. Dashboard shows insights with "💡 Insights" button

**AI Agent workflow:**
```python
# For each page URL:
1. Use WebFetch to get page content
2. Read templates/insights_prompt_template.md for analysis guidelines
3. Analyze following the strict template requirements:
   - summary: 20-40 characters, declarative sentence
   - type: Must be from predefined list (文档/文章/问答/代码/视频/新闻/工具/社区/其他)
   - keywords: Exactly 3 keywords, no duplicates
4. Generate structured JSON output
5. Save insights:
   python3 scripts/analyze_page.py <url> '<insights_json>'
```

**Quality assurance:**
- Use `templates/insights_prompt_template.md` as the authoritative guide
- Template ensures consistency in content, angle, style, and length
- Includes examples, quality standards, and edge case handling
- Validates output format before saving

**Example insights JSON:**
```json
{
  "summary": "GitHub PR修复OAuth 2.0认证相关bug",
  "type": "代码",
  "keywords": ["OAuth", "认证bug", "PR修复"]
}
```

### 3. Manage Blacklist

**When to use:**
- User wants to filter out specific domains
- User says "add X to blacklist", "remove X from blacklist", "把 X 加入黑名单"

**How to execute:**
```bash
# Add a pattern (supports wildcards)
python3 scripts/manage_blacklist.py add '*example*'
python3 scripts/manage_blacklist.py add '*.ads.com'

# Remove a pattern
python3 scripts/manage_blacklist.py remove 'localhost'

# List all patterns
python3 scripts/manage_blacklist.py list

# Clear all
python3 scripts/manage_blacklist.py clear
```

**Wildcard support:**
- `*example*` - Matches any domain containing "example"
- `*.ads.com` - Matches any subdomain of ads.com
- `localhost` - Exact match

### 4. Rebuild Database (重建/重构)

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
1. Website homepages (e.g.,ttps://example.com/`)
2. Local files (`file://` protocol)
3. IP addresses (including localhost)
4. Blacklisted domains (user-defined patterns)

## Data Storage

All data stored in `~/.six-sense/`:
- `data.json` - Tracked pages with visit counts
- `dashboard.html` - Visual dashboard (auto-generated)
- `blacklist.json` - User blacklist patterns
- `insights_cache.json` - AI-generated page insights (7-day TTL)

## What Happens When Executed

**Normal view (查网页):**
1. Queries Chrome browser history
2. Merges with existing data
3. Applies filtering rules
4. Generates HTML dashboard
5. Opens dashboard in browser automatically

**With analysis (分析页面):**
1-3. Same as above
4. Lists pages needing analysis
5. AI Agent analyzes each page with WebFetch
6. Saves insights to cache
7. Generates dashboard with insights embedded
8. Opens dashboard in browser

## Success Indicators

After execution, confirm to user:
- "Dashboard updated and opened"
- "Tracking [N] pages"
- "Data from: [earliest date] to [latest date]"
- If analyzed: "Analyzed [X] pages from last [N] days"
- If filtered: "[X] pages filtered ([breakdown])"

## Common User Requests

**"查网页"** → Run `python3 scripts/six_sense.py`

**"分析最近的网页"** → Run `python3 scripts/six_sense.py --analyze-recent`, then use WebFetch to analyze each listed page

**"把 example 加入黑名单"** → Run `python3 scripts/manage_blacklist.py add '*example*'`

**"重建基础库，扫描最近1年"** → Run `python3 scripts/six_sense.py --rebuild --months 12`

**"查看黑名单"** → Run `python3 scripts/manage_blacklist.py list`

## Error Handling

If browser history read fails:
- Explain the error clearly
- Suggest possible causes (permissions, browser not found)
- Inform user if existing data is still available

## Notes

- Default time range:s (first run or rebuild)
- Incremental updates are fast (only new data)
- Visit counts use latest value from Chrome (not cumulative)
- Chrome/Chromium only (currently)
- macOS paths (currently)
- **Analysis is opt-in**: Only analyze when user explicitly requests it
- **Analysis safety limit**: Maximum 2 days, regardless of user request
