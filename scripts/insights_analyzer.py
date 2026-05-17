#!/usr/bin/env python3
"""
Insights Analyzer - AI-powered page content analysis
Generates insights for web pages on demand
"""

import json
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlparse

# Configuration
DATA_DIR = Path.home() / ".six-sense"
INSIGHTS_CACHE_FILE = DATA_DIR / "insights_cache.json"
DEFAULT_CACHE_TTL_DAYS = 7


class InsightsCache:
    """Manage insights cache with TTL"""

    def __init__(self, cache_file=INSIGHTS_CACHE_FILE, ttl_days=DEFAULT_CACHE_TTL_DAYS):
        self.cache_file = cache_file
        self.ttl_days = ttl_days
        self.cache = self._load_cache()

    def _load_cache(self):
        """Load cache from file"""
        if self.cache_file.exists():
            try:
                with open(self.cache_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except:
                return {}
        return {}

    def _save_cache(self):
        """Save cache to file"""
        with open(self.cache_file, 'w', encoding='utf-8') as f:
            json.dump(self.cache, f, ensure_ascii=False, indent=2)

    def get(self, url):
        """Get cached insights for URL if not expired"""
        if url not in self.cache:
            return None

        entry = self.cache[url]
        cached_at = datetime.fromisoformat(entry['cached_at'])
        now = datetime.now()

        # Check if cache is expired
        if (now - cached_at).days > self.ttl_days:
            return None

        return entry['insights']

    def set(self, url, insights):
        """Cache insights for URL"""
        self.cache[url] = {
            'insights': insights,
            'cached_at': datetime.now().isoformat()
        }
        self._save_cache()

    def clear_expired(self):
        """Remove expired cache entries"""
        now = datetime.now()
        expired_urls = []

        for url, entry in self.cache.items():
            cached_at = datetime.fromisoformat(entry['cached_at'])
            if (now - cached_at).days > self.ttl_days:
                expired_urls.append(url)

        for url in expired_urls:
            del self.cache[url]

        if expired_urls:
            self._save_cache()

        return len(expired_urls)


def analyze_page_with_ai(url):
    """
    Analyze page content using AI Agent
    This function should be called by the AI Agent with WebFetch or browse tool

    Returns insights dict with:
    - summary: Brief description of the page content
    - keywords: List of key topics/tags
    - type: Page type (article, documentation, code, video, etc.)
    - metadata: Additional structured data
    """
    # This is a placeholder - the actual AI analysis will be done by the agent
    # The agent will call this function and then use WebFetch/browse to analyze

    return {
        "status": "pending",
        "message": "AI Agent should analyze this URL",
        "url": url
    }


def get_insights(url, force_refresh=False):
    """
    Get insights for a URL (from cache or generate new)

    Args:
        url: The URL to analyze
        force_refresh: If True, bypass cache and generate new insights

    Returns:
        dict with insights or error
    """
    cache = InsightsCache()

    # Check cache first (unless force refresh)
    if not force_refresh:
        cached = cache.get(url)
        if cached:
            return {
                "status": "cached",
                "insights": cached,
                "cached": True
            }

    # Generate new insights
    # Note: This should trigger AI Agent analysis
    insights = analyze_page_with_ai(url)

    return {
        "status": "analyzing",
        "insights": insights,
        "cached": False
    }


def save_insights(url, insights):
    """
    Save analyzed insights to cache
    Called by AI Agent after analysis is complete
    """
    cache = InsightsCache()
    cache.set(url, insights)

    return {
        "status": "saved",
        "url": url,
        "cached_at": datetime.now().isoformat()
    }


def main():
    """CLI interface for insights analyzer"""
    import argparse

    parser = argparse.ArgumentParser(description='Insights Analyzer')
    parser.add_argument('action', choices=['get', 'save', 'clear-expired'],
                        help='Action to perform')
    parser.add_argument('--url', help='URL to analyze')
    parser.add_argument('--force', action='store_true',
                        help='Force refresh (bypass cache)')
    parser.add_argument('--insights', help='Insights JSON (for save action)')

    args = parser.parse_args()

    if args.action == 'get':
        if not args.url:
            print("Error: --url required for get action")
            sys.exit(1)

        result = get_insights(args.url, args.force)
        print(json.dumps(result, ensure_ascii=False, indent=2))

    elif args.action == 'save':
        if not args.url or not args.insights:
            print("Error: --url and --insights required for save action")
            sys.exit(1)

        insights = json.loads(args.insights)
        result = save_insights(args.url, insights)
        print(json.dumps(result, ensure_ascii=False, indent=2))

    elif args.action == 'clear-expired':
        cache = InsightsCache()
        count = cache.clear_expired()
        print(f"Cleared {count} expired cache entries")


if __name__ == "__main__":
    main()
