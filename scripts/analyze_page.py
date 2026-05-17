#!/usr/bin/env python3
"""
Page Analyzer - Helper script for AI Agent to analyze web pages
This script should be called by the AI Agent after fetching page content
"""

import json
import sys
from pathlib import Path
from insights_analyzer import save_insights


def analyze_and_save(url, page_content, analysis_result):
    """
    Save AI-generated insights for a URL

    Args:
        url: The page URL
        page_content: Raw page content (for reference)
        analysis_result: AI-generated insights dict with:
            - summary: Brief description
            - keywords: List of key topics
            - type: Page type (article, documentation, code, etc.)
            - metadata: Additional structured data

    Returns:
        dict with save status
    """
    # Validate insights structure
    required_fields = ['summary', 'type', 'keywords']
    for field in required_fields:
        if field not in analysis_result:
            return {
                'status': 'error',
                'message': f'Missing required field: {field}'
            }

    # Save to cache
    result = save_insights(url, analysis_result)

    return result


def main():
    """
    CLI interface for AI Agent

    Usage:
        python3 analyze_page.py <url> <insights_json>

    Example:
        python3 analyze_page.py "https://example.com" '{"summary":"...","type":"article","keywords":["a","b"]}'
    """
    if len(sys.argv) < 3:
        print("Usage: python3 analyze_page.py <url> <insights_json>")
        sys.exit(1)

    url = sys.argv[1]
    insights_json = sys.argv[2]

    try:
        insights = json.loads(insights_json)
    except json.JSONDecodeError as e:
        print(f"Error: Invalid JSON - {e}")
        sys.exit(1)

    result = analyze_and_save(url, None, insights)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
