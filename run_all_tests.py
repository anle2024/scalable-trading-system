#!/usr/bin/env python3
"""
🧪 Trading System Test Runner
=============================
Run all tests for the trading system

Usage:
    python run_all_tests.py                    # Run all tests
    python run_all_tests.py --type unit        # Run unit tests only
    python run_all_tests.py --type integration # Run integration tests only
    python run_all_tests.py --type api         # Run API tests only
"""

import asyncio
import subprocess
import sys
import time
import os
from pathlib import Path
import argparse


def print_test_banner(title: str):
    """Print a banner for test sections."""
    print(f"\n🧪 {title}")
    print("=" * (len(title) + 4))


def run_unit_tests():
    """Run unit tests for domain logic and services."""
    print_test_banner("UNIT TESTS - Domain Logic & Services")

    try:
        env = {"PYTHONPATH": str(Path.cwd())}
        result = subprocess.run(
            ["python3", "-m", "pytest", "tests/unit/", "-v", "--tb=short"],
            env={**os.environ, **env},
        )

        return result.returncode == 0

    except Exception as e:
        print(f"❌ Error running unit tests: {e}")
        return False


def run_integration_tests():
    """Run integration tests for repositories and infrastructure."""
    print_test_banner("INTEGRATION TESTS - Repositories & Infrastructure")

    try:
        env = {"PYTHONPATH": str(Path.cwd())}
        result = subprocess.run(
            ["python3", "-m", "pytest", "tests/integration/", "-v", "--tb=short"],
            env={**os.environ, **env},
        )

        return result.returncode == 0

    except Exception as e:
        print(f"❌ Error running integration tests: {e}")
        return False


def run_api_tests():
    """Run API endpoint tests."""
    print_test_banner("API TESTS - HTTP Endpoints")

    try:
        env = {"PYTHONPATH": str(Path.cwd())}
        result = subprocess.run(
            ["python3", "-m", "pytest", "tests/api/", "-v", "--tb=short"],
            env={**os.environ, **env},
        )

        return result.returncode == 0

    except Exception as e:
        print(f"❌ Error running API tests: {e}")
        return False


def run_architecture_tests():
    """Run clean architecture validation tests."""
    print_test_banner("ARCHITECTURE TESTS - Clean Architecture Validation")

    try:
        env = {"PYTHONPATH": str(Path.cwd())}
        result = subprocess.run(
            ["python3", "tests/test_clean_architecture.py"], env={**os.environ, **env}
        )

        return result.returncode == 0

    except Exception as e:
        print(f"❌ Error running architecture tests: {e}")
        return False


def run_all_tests():
    """Run all test suites."""
    print("🧪 SCALABLE TRADING SYSTEM - FULL TEST SUITE")
    print("=" * 55)
    print("Running comprehensive test coverage for all system components\n")

    test_results = []

    # Run all test categories
    tests = [
        ("Unit Tests", run_unit_tests),
        ("Integration Tests", run_integration_tests),
        ("API Tests", run_api_tests),
        ("Architecture Tests", run_architecture_tests),
    ]

    for test_name, test_func in tests:
        print(f"\n{'='*60}")
        success = test_func()
        test_results.append((test_name, success))

        if test_func != tests[-1][1]:  # Not the last test
            time.sleep(1)

    # Test Summary
    print(f"\n🏁 TEST RESULTS SUMMARY")
    print("=" * 35)

    total_tests = len(test_results)
    passed_tests = sum(1 for _, success in test_results if success)

    for test_name, success in test_results:
        status = "✅ PASSED" if success else "❌ FAILED"
        print(f"{test_name:<20} {status}")

    print(f"\nOverall: {passed_tests}/{total_tests} test suites passed")

    if passed_tests == total_tests:
        print("🎉 ALL TESTS PASSED!")
        print("Your trading system is well-tested and reliable! 🚀")
    else:
        print("⚠️ Some tests failed. Please review the output above.")

    return passed_tests == total_tests


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description="Run trading system tests")
    parser.add_argument(
        "--type",
        choices=["unit", "integration", "api", "architecture", "all"],
        default="all",
        help="Which test type to run",
    )

    args = parser.parse_args()

    success = True

    if args.type == "unit":
        success = run_unit_tests()
    elif args.type == "integration":
        success = run_integration_tests()
    elif args.type == "api":
        success = run_api_tests()
    elif args.type == "architecture":
        success = run_architecture_tests()
    else:  # "all"
        success = run_all_tests()

    if success:
        print(f"\n🎉 Test(s) completed successfully!")
        sys.exit(0)
    else:
        print(f"\n❌ Test(s) failed")
        sys.exit(1)


if __name__ == "__main__":
    main()
