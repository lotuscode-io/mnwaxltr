#!/usr/bin/env python3
"""Quick setup verification script."""
import sys

def test_imports():
    """Test that core modules can be imported."""
    errors = []

    try:
        print("[OK] Testing Python version...")
        assert sys.version_info >= (3, 11), "Python 3.11+ required"
        print(f"  Python {sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}")
    except AssertionError as e:
        errors.append(f"[FAIL] {e}")

    # Test basic imports
    modules_to_test = [
        ("api", "API package"),
        ("api.routes", "API routes"),
        ("api.config", "Configuration"),
        ("cli", "CLI package"),
        ("core", "Core processing"),
        ("workers", "Workers package"),
    ]

    for module, description in modules_to_test:
        try:
            __import__(module)
            print(f"[OK] {description} imported successfully")
        except ImportError as e:
            errors.append(f"[FAIL] Failed to import {module}: {e}")

    if errors:
        print("\n[FAIL] Setup verification failed:")
        for error in errors:
            print(f"  {error}")
        return False
    else:
        print("\n[SUCCESS] All basic structure checks passed!")
        print("\nNext steps:")
        print("  1. Install dependencies: pip install -r requirements.txt")
        print("  2. Start services: docker-compose up -d")
        print("  3. Test API: curl http://localhost:8000/health")
        return True

if __name__ == "__main__":
    success = test_imports()
    sys.exit(0 if success else 1)
