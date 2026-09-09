"""Pytest configuration and root sys.path setup for IBVAP tests."""
import sys
from pathlib import Path

# Add project root to sys.path so 'apps' and other top-level modules can be imported
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
