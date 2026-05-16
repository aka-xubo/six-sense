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
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse
from jinja2 import Environment, FileSystemLoader

# Configuration
DATA_DIR = Path.home() / ".six-sense"
DATA_FILE = DATA_DIR / "data.json"
DASHBOARD_FILE = DATA_DIR / "dashboard.html"
BLACKLIST_FILE = DATA_DIR / "blacklist.json"
CHROME_HISTORY = Path.home() / "Library/Application Support/Google/Chrome/Default/History"
TEMP_HISTORY = "/tmp/History-six-sense"
DEFAULT_MONTHS = 2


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
    """Load blacklist from file"""
    if BLACKLIST_FILE.exists():
        with open(BLACKLIST_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
            return data.get('patterns', [])
    return []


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
    Supports wildcard patterns like *.example.com
    """
    try:
        parsed = urlparse(url)
        domain = parsed.netloc

        for pattern in blacklist_patterns:
            # Convert wildcard pattern to regex
            # *.example.com -> ^.*\.example\.com$
            regex_pattern = pattern.replace('.', r'\.').replace('*', '.*')
            regex_pattern = f'^{regex_pattern}$'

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


def merge_data(existing_pages, new_results):
    """
    Merge new browser history with existing data
    累加 visit_count, update last_visit_time
    """
    # Create lookup dict for existing pages
    pages_dict = {page['url']: page for page in existing_pages}

    # Merge new results
    for url, title, visit_count, last_visit_time in new_results:
        if url in pages_dict:
            # Existing URL: 累加 visit_count, update timestamp
            pages_dict[url]['visit_count'] += visit_count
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

    # Convert back to list and sort by visit_count
    pages = sorted(pages_dict.values(), key=lambda x: x['visit_count'], reverse=True)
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


def generate_dashboard(pages, last_update_time, first_created_time, blacklist_patterns):
    """Generate HTML dashboard using Jinja2 template"""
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
        pages=pages,
        blacklist_patterns=blacklist_patterns
    )

    # Write to file
    with open(DASHBOARD_FILE, 'w', encoding='utf-8') as f:
        f.write(html)


def open_dashboard():
    """Open dashboard in default browser"""
    os.system(f'open "{DASHBOARD_FILE}"')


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
        """
    )
    parser.add_argument('--rebuild', action='store_true',
                        help='Rebuild database from scratch (clears existing data)')
    parser.add_argument('--months', type=str, default=str(DEFAULT_MONTHS),
                        help='Time range to scan: 2, 3, 6, 12, 24, or "all" (default: 2)')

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

    # Step 5: Filter pages with detailed statistics
    filtered_pages = []
    filter_stats = {
        'homepage': 0,
        'local_file': 0,
        'ip_address': 0,
        'blacklisted': 0
    }

    for page in merged_pages:
        should_remove, reason = should_filter(page['url'], blacklist_patterns)
        if should_remove:
            filter_stats[reason] += 1
        else:
            filtered_pages.append(page)

    # Print filter statistics
    total_filtered = sum(filter_stats.values())
    print(f"Total pages: {len(filtered_pages)} (filtered out {total_filtered})")
    if total_filtered > 0:
        print(f"  - Homepages: {filter_stats['homepage']}")
        print(f"  - Local files: {filter_stats['local_file']}")
        print(f"  - IP addresses: {filter_stats['ip_address']}")
        print(f"  - Blacklisted: {filter_stats['blacklisted']}")

    # Step 6: Save data
    earliest_visit_time = save_data(filtered_pages, earliest_visit_time)
    print(f"Data saved to {DATA_FILE}")

    # Step 7: Generate dashboard
    current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    generate_dashboard(filtered_pages, current_time, earliest_visit_time, blacklist_patterns)
    print(f"Dashboard generated at {DASHBOARD_FILE}")

    # Step 7: Open dashboard
    open_dashboard()
    print("Dashboard opened in browser")

    print("\n✅ Six Sense update complete!")


if __name__ == "__main__":
    main()
