#!/usr/bin/env python3
"""
Six Sense - Blacklist Management Tool
Manage blacklist patterns for filtering URLs
"""

import sys
import json
from pathlib import Path
from datetime import datetime

BLACKLIST_FILE = Path.home() / ".six-sense" / "blacklist.json"


def load_blacklist():
    """Load blacklist from file"""
    if BLACKLIST_FILE.exists():
        with open(BLACKLIST_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
            return data.get('patterns', [])
    return []


def save_blacklist(patterns):
    """Save blacklist to file"""
    # Ensure directory exists
    BLACKLIST_FILE.parent.mkdir(parents=True, exist_ok=True)

    data = {
        'patterns': patterns,
        'last_updated': datetime.now().isoformat()
    }
    with open(BLACKLIST_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def add_pattern(pattern):
    """Add a pattern to blacklist"""
    patterns = load_blacklist()

    if pattern in patterns:
        print(f"❌ Pattern '{pattern}' already exists in blacklist")
        return False

    patterns.append(pattern)
    save_blacklist(patterns)
    print(f"✅ Added '{pattern}' to blacklist")
    return True


def remove_pattern(pattern):
    """Remove a pattern from blacklist"""
    patterns = load_blacklist()

    if pattern not in patterns:
        print(f"❌ Pattern '{pattern}' not found in blacklist")
        return False

    patterns.remove(pattern)
    save_blacklist(patterns)
    print(f"✅ Removed '{pattern}' from blacklist")
    return True


def list_patterns():
    """List all blacklist patterns"""
    patterns = load_blacklist()

    if not patterns:
        print("📋 Blacklist is empty")
        return

    print(f"📋 Blacklist ({len(patterns)} patterns):")
    for i, pattern in enumerate(patterns, 1):
        print(f"  {i}. {pattern}")


def clear_blacklist():
    """Clear all blacklist patterns"""
    save_blacklist([])
    print("✅ Blacklist cleared")


def main():
    """Main CLI interface"""
    if len(sys.argv) < 2:
        print("Usage:")
        print("  python3 manage_blacklist.py add <pattern>     # Add a pattern")
        print("  python3 manage_blacklist.py remove <pattern>  # Remove a pattern")
        print("  python3 manage_blacklist.py list              # List all patterns")
        print("  python3 manage_blacklist.py clear             # Clear all patterns")
        print()
        print("Examples:")
        print("  python3 manage_blacklist.py add '*.ads.com'")
        print("  python3 manage_blacklist.py add 'localhost'")
        print("  python3 manage_blacklist.py add '*.tracking.example.com'")
        sys.exit(1)

    command = sys.argv[1].lower()

    if command == 'add':
        if len(sys.argv) < 3:
            print("❌ Error: Please provide a pattern to add")
            sys.exit(1)
        pattern = sys.argv[2]
        add_pattern(pattern)

    elif command == 'remove':
        if len(sys.argv) < 3:
            print("❌ Error: Please provide a pattern to remove")
            sys.exit(1)
        pattern = sys.argv[2]
        remove_pattern(pattern)

    elif command == 'list':
        list_patterns()

    elif command == 'clear':
        clear_blacklist()

    else:
        print(f"❌ Unknown command: {command}")
        sys.exit(1)


if __name__ == "__main__":
    main()
