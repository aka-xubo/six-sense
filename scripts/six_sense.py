#!/usr/bin/env python3
"""
Six Sense - Browser Tab Management Tool
Collects browser history data and generates visual dashboard
"""

import os
import sys
import json
import sqlite3
import shutil
import re
import argparse
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlparse
from jinja2 import Environment, FileSystemLoader
from insights_analyzer import InsightsCache

# Configuration
DATA_DIR = Path.home() / ".six-sense"
DATA_FILE = DATA_DIR / "data.json"
DASHBOARD_FILE = DATA_DIR / "dashboard.html"
BLACKLIST_FILE = DATA_DIR / "blacklist.json"
CHROME_HISTORY = Path.home() / "Library/Application Support/Google/Chrome/Default/History"
TEMP_HISTORY = "/tmp/History-six-sense"
DEFAULT_MONTHS = 2

# Default blacklist patterns (built-in)
DEFAULT_BLACKLIST = [
    "localhost",
    "*.ads.com",
    "*mp.weixin.qq.com/cgi-bin/*",
    "*google.com/search?*",
    "*baidu.com/s?*",
    "*creator.xiaohongshu.com*",
]


def ensure_data_dir():
    """Create data directory if it doesn't exist"""
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def load_existing_data():
    """Load existing data.json if it exists"""
    if DATA_FILE.exists():
        with open(DATA_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
            return data.get('pages', []), data.get('last_update_time'), data.get('earliest_visit_time')
    return [], None, None


def extract_domain(url):
    """Extract domain from URL"""
    try:
        parsed = urlparse(url)
        return parsed.netloc or parsed.path.split('/')[0]
    except:
        return ""


def get_favicon_url(domain):
    """Generate favicon URL from domain"""
    if domain:
        return f"https://{domain}/favicon.ico"
    return ""


def query_browser_history(since_timestamp=None, months=None):
    """
    Query Chrome browser history
    Returns list of (url, title, visit_count, last_visit_time)

    Args:
        since_timestamp: ISO timestamp for incremental updates
        months: Number of months to query (None = all history)
    """
    # Copy database to avoid lock issues
    if not CHROME_HISTORY.exists():
        print(f"Error: Chrome history not found at {CHROME_HISTORY}")
        sys.exit(1)

    try:
        shutil.copy2(CHROME_HISTORY, TEMP_HISTORY)
    except Exception as e:
        print(f"Error copying Chrome history: {e}")
        sys.exit(1)

    # Query the copy
    conn = sqlite3.connect(TEMP_HISTORY)
    cursor = conn.cursor()

    try:
        if since_timestamp:
            # Incremental update: query since last update
            # Chrome stores timestamps as microseconds since 1601-01-01
            chrome_timestamp = int((datetime.fromisoformat(since_timestamp).timestamp() + 11644473600) * 1000000)
            query = """
                SELECT url, title, visit_count,
                       datetime(last_visit_time/1000000-11644473600, 'unixepoch') as last_visit_time
                FROM urls
                WHERE last_visit_time > ?
                ORDER BY visit_count DESC
            """
            cursor.execute(query, (chrome_timestamp,))
        elif months is None:
            # Query ALL history
            query = """
                SELECT url, title, visit_count,
                       datetime(last_visit_time/1000000-11644473600, 'unixepoch') as last_visit_time
                FROM urls
                ORDER BY visit_count DESC
            """
            cursor.execute(query)
        else:
            # First run: query last N months
            query = """
                SELECT url, title, visit_count,
                       datetime(last_visit_time/1000000-11644473600, 'unixepoch') as last_visit_time
                FROM urls
                WHERE last_visit_time > (strftime('%s', 'now', '-{} months') + 11644473600) * 1000000
                ORDER BY visit_count DESC
            """.format(months)
            cursor.execute(query)

        results = cursor.fetchall()
    finally:
        conn.close()
        # Clean up temp file
        if os.path.exists(TEMP_HISTORY):
            os.remove(TEMP_HISTORY)

    return results


def load_blacklist():
    """Load blacklist from file and merge with default blacklist"""
    patterns = list(DEFAULT_BLACKLIST)  # Start with default patterns

    if BLACKLIST_FILE.exists():
        with open(BLACKLIST_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
            user_patterns = data.get('patterns', [])
            # Add user patterns (avoid duplicates)
            for pattern in user_patterns:
                if pattern not in patterns:
                    patterns.append(pattern)

    return patterns


def save_blacklist(patterns):
    """Save blacklist to file"""
    data = {
        'patterns': patterns,
        'last_updated': datetime.now().isoformat()
    }
    with open(BLACKLIST_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def is_blacklisted(url, blacklist_patterns):
    """
    Check if URL matches any blacklist pattern
    Supports wildcard patterns like *.example.com or *example.com/path/*
    """
    try:
        parsed = urlparse(url)
        domain = parsed.netloc

        for pattern in blacklist_patterns:
            # Convert wildcard pattern to regex
            regex_pattern = pattern.replace('.', r'\.').replace('*', '.*')
            regex_pattern = f'^{regex_pattern}$'

            # If pattern contains '/', match against full URL (without scheme)
            if '/' in pattern:
                url_without_scheme = f"{domain}{parsed.path}"
                if parsed.query:
                    url_without_scheme += f"?{parsed.query}"
                if re.match(regex_pattern, url_without_scheme, re.IGNORECASE):
                    return True
            else:
                # Pattern is domain-only, match against domain
                if re.match(regex_pattern, domain, re.IGNORECASE):
                    return True

        return False
    except:
        return False


def is_local_file(url):
    """Check if URL is a local file (file://)"""
    try:
        parsed = urlparse(url)
        return parsed.scheme == 'file'
    except:
        return False


def is_ip_address(url):
    """Check if URL uses IP address instead of domain"""
    try:
        parsed = urlparse(url)
        domain = parsed.netloc.split(':')[0]  # Remove port if present

        # Check if it's an IPv4 address (simple pattern)
        ipv4_pattern = r'^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}$'
        if re.match(ipv4_pattern, domain):
            return True

        # Check if it's an IPv6 address (contains colons)
        if ':' in domain and '[' in parsed.netloc:
            return True

        # Check for localhost
        if domain in ['localhost', '127.0.0.1', '::1']:
            return True

        return False
    except:
        return False


def is_homepage(url):
    """
    Check if URL is a homepage (path is empty or just '/')
    Returns True if it's a homepage (should be filtered out)
    """
    try:
        parsed = urlparse(url)
        path = parsed.path.strip()
        # Homepage: path is empty or just '/'
        return path == '' or path == '/'
    except:
        return False


def is_backend_page(url):
    """
    Check if URL is a backend/admin page (not actual content)
    Returns True if it should be filtered out
    """
    try:
        parsed = urlparse(url)

        # WeChat public account backend pages
        if 'mp.weixin.qq.com' in parsed.netloc:
            if '/cgi-bin/' in parsed.path:
                return True

        # Add more backend patterns here if needed
        # Example: admin panels, login pages, etc.
        backend_patterns = [
            '/admin/',
            '/login',
            '/logout',
            '/signin',
            '/signout',
            '/auth/',
            '/account/settings',
        ]

        for pattern in backend_patterns:
            if pattern in parsed.path.lower():
                return True

        return False
    except:
        return False


def should_filter(url, blacklist_patterns):
    """
    Check if URL should be filtered out
    Returns (should_filter, reason)
    """
    if is_homepage(url):
        return True, "homepage"
    if is_local_file(url):
        return True, "local_file"
    if is_ip_address(url):
        return True, "ip_address"
    if is_blacklisted(url, blacklist_patterns):
        return True, "blacklisted"
    return False, None


def calculate_heat_score(visit_count, last_visit_time):
    """
    Calculate heat score with time decay

    Formula: heat_score = visit_count × time_decay_factor

    Time decay factor:
    - Last 7 days: 1.0 (full weight)
    - 8-30 days: 0.5
    - 31-90 days: 0.2
    - 90+ days: 0.1
    """
    from datetime import datetime, timedelta

    try:
        last_visit = datetime.strptime(last_visit_time, "%Y-%m-%d %H:%M:%S")
        now = datetime.now()
        days_ago = (now - last_visit).days

        # Determine time decay factor
        if days_ago <= 7:
            decay_factor = 1.0
        elif days_ago <= 30:
            decay_factor = 0.5
        elif days_ago <= 90:
            decay_factor = 0.2
        else:
            decay_factor = 0.1

        return visit_count * decay_factor
    except:
        # If parsing fails, use minimum decay
        return visit_count * 0.1


def merge_data(existing_pages, new_results):
    """
    Merge new browser history with existing data
    Use the latest visit_count from Chrome (not cumulative)
    """
    # Create lookup dict for existing pages
    pages_dict = {page['url']: page for page in existing_pages}

    # Merge new results
    for url, title, visit_count, last_visit_time in new_results:
        if url in pages_dict:
            # Existing URL: use the latest visit_count from Chrome (not cumulative!)
            pages_dict[url]['visit_count'] = visit_count
            # Update to newer timestamp
            if last_visit_time > pages_dict[url]['last_visit_time']:
                pages_dict[url]['last_visit_time'] = last_visit_time
        else:
            # New URL: add entry
            domain = extract_domain(url)
            pages_dict[url] = {
                'url': url,
                'title': title or url,
                'domain': domain,
                'favicon': get_favicon_url(domain),
                'visit_count': visit_count,
                'last_visit_time': last_visit_time,
                'tags': []
            }

    # Calculate heat score for each page
    for page in pages_dict.values():
        page['heat_score'] = calculate_heat_score(page['visit_count'], page['last_visit_time'])

    # Sort by heat score (time-decayed) instead of raw visit_count
    pages = sorted(pages_dict.values(), key=lambda x: x['heat_score'], reverse=True)
    return pages


def save_data(pages, first_created_time=None):
    """Save data to data.json, returns the earliest visit time"""
    # Find the earliest visit time from all pages
    if pages:
        earliest_time = min(page['last_visit_time'] for page in pages)
    else:
        earliest_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    data = {
        'earliest_visit_time': earliest_time,
        'last_update_time': datetime.now().isoformat(),
        'total_pages': len(pages),
        'pages': pages
    }

    with open(DATA_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    return earliest_time


def calculate_relative_time(last_visit_time):
    """
    Calculate relative time and time level
    Returns (relative_time_str, time_level)
    """
    from datetime import datetime, timedelta

    try:
        last_visit = datetime.strptime(last_visit_time, "%Y-%m-%d %H:%M:%S")
        now = datetime.now()
        delta = now - last_visit

        # Calculate relative time
        seconds = delta.total_seconds()
        minutes = seconds / 60
        hours = minutes / 60
        days = delta.days

        if seconds < 60:
            relative_time = "刚刚"
            time_level = "today"
        elif minutes < 60:
            relative_time = f"{int(minutes)}分钟前"
            time_level = "today"
        elif hours < 24:
            relative_time = f"{int(hours)}小时前"
            time_level = "today"
        elif days == 1:
            relative_time = "昨天"
            time_level = "yesterday"
        elif days < 7:
            relative_time = f"{days}天前"
            time_level = "week"
        elif days < 30:
            weeks = days // 7
            relative_time = f"{weeks}周前"
            time_level = "month"
        elif days < 365:
            months = days // 30
            relative_time = f"{months}个月前"
            time_level = "old"
        else:
            years = days // 365
            relative_time = f"{years}年前"
            time_level = "old"

        return relative_time, time_level
    except:
        return "未知", "old"


def group_pages_by_domain(pages):
    """Group pages by domain and return sorted groups, preserving page order within each group"""
    from collections import OrderedDict

    # Use OrderedDict to preserve insertion order
    groups = OrderedDict()
    for page in pages:
        domain = page['domain']
        if domain not in groups:
            groups[domain] = []
        groups[domain].append(page)

    # Convert to list of dicts and sort by total pages in each group
    grouped = []
    for domain, domain_pages in groups.items():
        grouped.append({
            'domain': domain,
            'pages': domain_pages,  # Pages are in the same order as input
            'count': len(domain_pages),
            'total_visits': sum(p['visit_count'] for p in domain_pages)
        })

    # Sort groups by page count (descending)
    grouped.sort(key=lambda x: x['count'], reverse=True)

    return grouped


def generate_dashboard(pages, last_update_time, first_created_time, blacklist_patterns, insights_cache=None):
    """Generate HTML dashboard using Jinja2 template"""
    from datetime import datetime, timedelta

    # Filter pages based on current blacklist (apply filter at display time, not save time)
    filtered_pages = []
    for page in pages:
        should_remove, reason = should_filter(page['url'], blacklist_patterns)
        if not should_remove:
            # Add insights if available
            if insights_cache:
                cached_insights = insights_cache.get(page['url'])
                if cached_insights:
                    page['insights'] = cached_insights
            filtered_pages.append(page)

    # Split pages into two lists: recent (last 7 days) and frequent (all time)
    recent_pages = []
    frequent_pages = []

    if filtered_pages:
        now = datetime.now()
        seven_days_ago = now - timedelta(days=7)

        for page in filtered_pages:
            # Calculate relative time for each page
            relative_time, time_level = calculate_relative_time(page['last_visit_time'])
            page['relative_time'] = relative_time
            page['time_level'] = time_level

            try:
                last_visit = datetime.strptime(page['last_visit_time'], "%Y-%m-%d %H:%M:%S")
                page['is_recent'] = last_visit >= seven_days_ago

                if page['is_recent']:
                    recent_pages.append(page)
            except:
                page['is_recent'] = False

        # Sort recent pages: first by date (newest first), then by visit_count (descending)
        # This ensures pages from the same day are sorted by visit count
        recent_pages.sort(key=lambda x: (-int(x['last_visit_time'].replace('-', '').replace(':', '').replace(' ', '')), -x['visit_count']))

        # Frequent pages = all filtered pages sorted by visit count
        frequent_pages = sorted(filtered_pages, key=lambda x: x['visit_count'], reverse=True)

        # Calculate heat levels for frequent pages
        if frequent_pages:
            visit_counts = [p['visit_count'] for p in frequent_pages]
            max_visits = max(visit_counts)

            sorted_counts = sorted(visit_counts, reverse=True)
            p90 = sorted_counts[int(len(sorted_counts) * 0.1)] if len(sorted_counts) > 10 else max_visits
            p70 = sorted_counts[int(len(sorted_counts) * 0.3)] if len(sorted_counts) > 3 else max_visits * 0.5
            p40 = sorted_counts[int(len(sorted_counts) * 0.6)] if len(sorted_counts) > 1 else max_visits * 0.2

            for page in frequent_pages:
                count = page['visit_count']
                if count >= p90:
                    page['heat_level'] = 'extreme'
                elif count >= p70:
                    page['heat_level'] = 'high'
                elif count >= p40:
                    page['heat_level'] = 'medium'
                else:
                    page['heat_level'] = 'low'

    # Group pages by domain
    recent_groups = group_pages_by_domain(recent_pages)
    frequent_groups = group_pages_by_domain(frequent_pages)

    # Get the script directory and find templates folder
    script_dir = Path(__file__).parent.parent
    template_dir = script_dir / "templates"

    # Setup Jinja2 environment
    env = Environment(loader=FileSystemLoader(str(template_dir)))
    template = env.get_template('dashboard.html')

    # Render template with data
    html = template.render(
        last_update_time=last_update_time,
        first_created_time=first_created_time,
        total_pages=len(pages),
        recent_groups=recent_groups,
        frequent_groups=frequent_groups,
        recent_pages=recent_pages,  # 平铺数据：按时间+次数排序
        frequent_pages=frequent_pages,  # 平铺数据：按访问次数排序
        blacklist_patterns=blacklist_patterns
    )

    # Write to file
    with open(DASHBOARD_FILE, 'w', encoding='utf-8') as f:
        f.write(html)


def open_dashboard():
    """Open dashboard in default browser"""
    os.system(f'open "{DASHBOARD_FILE}"')


def get_recent_pages_for_analysis(pages, days=2, max_days=2):
    """
    Get pages from the last N days that need insights analysis

    SAFETY: Always limited to max 2 days to prevent analyzing too many pages

    Args:
        pages: List of page dicts
        days: Number of days requested by user (will be capped at max_days)
        max_days: Maximum allowed days (default: 2, hard limit)

    Returns:
        List of pages that need analysis
    """
    from datetime import datetime, timedelta

    # Safety: Cap at max_days regardless of user input
    if days > max_days:
        print(f"⚠️  安全限制：最多只能分析最近 {max_days} 天的页面（用户请求了 {days} 天）")
        days = max_days

    cutoff_time = datetime.now() - timedelta(days=days)
    recent_pages = []

    for page in pages:
        try:
            last_visit = datetime.strptime(page['last_visit_time'], "%Y-%m-%d %H:%M:%S")
            if last_visit >= cutoff_time:
                recent_pages.append(page)
        except:
            continue

    # Sort by visit count (analyze most visited first)
    recent_pages.sort(key=lambda x: x['visit_count'], reverse=True)

    return recent_pages


def analyze_pages_with_ai(pages_to_analyze):
    """
    Placeholder function for AI analysis
    This should be called by the AI Agent to analyze pages

    The AI Agent should:
    1. For each page URL, use WebFetch to get content
    2. Generate insights (summary, keywords, type)
    3. Return structured insights dict

    Args:
        pages_to_analyze: List of page dicts with 'url' field

    Returns:
        Dict mapping URL -> insights
    """
    print(f"\n🤖 需要分析 {len(pages_to_analyze)} 个页面")
    print("=" * 60)

    for i, page in enumerate(pages_to_analyze, 1):
        print(f"{i}. {page['title']}")
        print(f"   URL: {page['url']}")
        print(f"   访问次数: {page['visit_count']}")

    print("=" * 60)
    print("\n💡 AI Agent 将自动分析这些页面...")
    print("   每个页面将生成：摘要、关键词、页面类型等信息\n")

    # Return empty dict - actual analysis will be done by AI Agent
    return {}


def main():
    """Main execution flow"""
    # Parse command line arguments
    parser = argparse.ArgumentParser(
        description='Six Sense - Browser Tab Management Tool',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Normal incremental update (default)
  python3 six_sense.py

  # Rebuild with default 2 months
  python3 six_sense.py --rebuild

  # Rebuild with custom time range
  python3 six_sense.py --rebuild --months 6
  python3 six_sense.py --rebuild --months 12
  python3 six_sense.py --rebuild --months all

  # Analyze recent pages (last 1-2 days)
  python3 six_sense.py --analyze-recent
        """
    )
    parser.add_argument('--rebuild', action='store_true',
                        help='Rebuild database from scratch (clears existing data)')
    parser.add_argument('--months', type=str, default=str(DEFAULT_MONTHS),
                        help='Time range to scan: 2, 3, 6, 12, 24, or "all" (default: 2)')
    parser.add_argument('--analyze-recent', action='store_true',
                        help='Analyze recent pages (last 1-2 days) with AI')
    parser.add_argument('--analyze-days', type=int, default=2,
                        help='Number of days to analyze (default: 2)')
    parser.add_argument('--list-only', action='store_true',
                        help='Only list pages to analyze, do not generate dashboard')

    args = parser.parse_args()

    print("Six Sense - Collecting browser data...")

    # Step 1: Ensure data directory exists
    ensure_data_dir()

    # Handle rebuild mode
    if args.rebuild:
        print(f"🔄 REBUILD MODE: Clearing existing data and scanning {args.months} months")
        if DATA_FILE.exists():
            DATA_FILE.unlink()
        existing_pages = []
        last_update_time = None
        earliest_visit_time = None
    else:
        # Step 2: Load existing data and blacklist
        existing_pages, last_update_time, earliest_visit_time = load_existing_data()

    blacklist_patterns = load_blacklist()

    if last_update_time and not args.rebuild:
        print(f"Incremental update since {last_update_time}")
    else:
        months_str = args.months if args.rebuild else str(DEFAULT_MONTHS)
        if months_str.lower() == 'all':
            print(f"First run: querying ALL browser history")
        else:
            print(f"First run: querying last {months_str} months")

    if blacklist_patterns:
        print(f"Loaded {len(blacklist_patterns)} blacklist patterns")

    # Step 3: Query browser history
    try:
        # Determine time range
        if args.rebuild:
            if args.months.lower() == 'all':
                query_months = None  # Query all history
            else:
                query_months = int(args.months)
        else:
            query_months = DEFAULT_MONTHS if not last_update_time else None

        new_results = query_browser_history(last_update_time, query_months)
        print(f"Found {len(new_results)} new/updated entries")
    except Exception as e:
        print(f"Error querying browser history: {e}")
        sys.exit(1)

    # Step 4: Merge data
    merged_pages = merge_data(existing_pages, new_results)

    # Step 5: Save all data (no filtering at save time)
    # Filtering will be applied when generating dashboard
    earliest_visit_time = save_data(merged_pages, earliest_visit_time)
    print(f"Data saved to {DATA_FILE}")
    print(f"Total pages in database: {len(merged_pages)}")

    # Step 6: Analyze recent pages ONLY if explicitly requested
    insights_cache = InsightsCache()

    if args.analyze_recent:
        print(f"\n📊 分析最近 {args.analyze_days} 天的页面...")
        pages_to_analyze = get_recent_pages_for_analysis(merged_pages, args.analyze_days)

        if pages_to_analyze:
            # This will be handled by AI Agent
            analyze_pages_with_ai(pages_to_analyze)

            # If --list-only, stop here (don't generate dashboard)
            if args.list_only:
                print("\n✅ 页面列表已生成，请使用 AI 分析这些页面")
                print("分析完成后，运行 'python3 scripts/six_sense.py' 查看结果")
                return
        else:
            print(f"没有找到最近 {args.analyze_days} 天的页面")
            if args.list_only:
                return
    else:
        # Normal mode: just view, no analysis
        print("\n💡 提示：如需分析页面内容，请使用 --analyze-recent 参数")

    # Step 7: Generate dashboard (filtering applied here)
    current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    generate_dashboard(merged_pages, current_time, earliest_visit_time, blacklist_patterns, insights_cache)
    print(f"Dashboard generated at {DASHBOARD_FILE}")

    # Step 8: Open dashboard
    open_dashboard()
    print("Dashboard opened in browser")

    print("\n✅ Six Sense update complete!")


if __name__ == "__main__":
    main()
