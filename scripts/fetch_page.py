#!/usr/bin/env python3
"""
Fetch web page content using HTTP requests
Alternative to WebFetch for pages that may be blocked
"""

import sys
import json
import requests
from bs4 import BeautifulSoup
from urllib.parse import urlparse


def fetch_page_content(url, timeout=10):
    """
    Fetch page content using HTTP request

    Args:
        url: Page URL
        timeout: Request timeout in seconds

    Returns:
        dict with title, text content, and metadata
    """
    try:
        # Set user agent to avoid being blocked
        headers = {
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }

        response = requests.get(url, headers=headers, timeout=timeout)
        response.raise_for_status()

        # Parse HTML
        soup = BeautifulSoup(response.content, 'html.parser')

        # Extract title
        title = soup.title.string if soup.title else ""

        # Remove script and style elements
        for script in soup(["script", "style"]):
            script.decompose()

        # Get text content
        text = soup.get_text()

        # Clean up text
        lines = (line.strip() for line in text.splitlines())
        chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
        text = ' '.join(chunk for chunk in chunks if chunk)

        # Limit text length (first 5000 characters)
        if len(text) > 5000:
            text = text[:5000] + "..."

        return {
            'success': True,
            'url': url,
            'title': title.strip(),
            'text': text,
            'status_code': response.status_code
        }

    except requests.exceptions.Timeout:
        return {
            'success': False,
            'url': url,
            'error': 'Request timeout',
            'error_type': 'timeout'
        }
    except requests.exceptions.RequestException as e:
        return {
            'success': False,
            'url': url,
            'error': str(e),
            'error_type': 'request_error'
        }
    except Exception as e:
        return {
            'success': False,
            'url': url,
            'error': str(e),
            'error_type': 'parse_error'
        }


def main():
    """CLI interface"""
    if len(sys.argv) < 2:
        print("Usage: python3 fetch_page.py <url>")
        sys.exit(1)

    url = sys.argv[1]
    result = fetch_page_content(url)

    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
