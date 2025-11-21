#!/usr/bin/env python3
"""
🚀 Trading System Demo Runner
===============================================
Run all demos and see your trading system in action!

Usage:
    python run_all_demos.py                    # Run all demos
    python run_all_demos.py --demo basic       # Run basic demo only
    python run_all_demos.py --demo advanced    # Run advanced demo only
    python run_all_demos.py --demo simulation  # Run simulation only
"""

import asyncio
import argparse
import sys
import time
import subprocess
import os
from pathlib import Path


def print_banner(title: str, emoji: str = "🎯"):
    """Print a nice banner for each demo section."""
    print(f"\n{emoji} {title}")
    print("=" * (len(title) + 4))


def check_backend_running():
    """Check if the backend services are running."""
    try:
        import requests

        response = requests.get("http://localhost:8000/health", timeout=5)
        if response.status_code == 200:
            return True
    except ImportError:
        print("⚠️ requests library not found. Please install: pip install requests")
        return False
    except:
        pass
    return False


def start_backend():
    """Start the backend services if not running."""
    print("🔧 Backend not detected. Starting services...")
    print("   This may take 30-60 seconds...")

    try:
        # Run start.sh script
        result = subprocess.run(
            ["./start.sh"], capture_output=True, text=True, timeout=120
        )

        if result.returncode == 0:
            print("✅ Backend services started successfully!")
            # Wait a bit for services to be fully ready
            time.sleep(10)
            return True
        else:
            print(f"❌ Failed to start backend: {result.stderr}")
            return False

    except subprocess.TimeoutExpired:
        print("⏱️ Backend startup timed out")
        return False
    except Exception as e:
        print(f"❌ Error starting backend: {e}")
        return False


def run_basic_demo():
    """Run basic trading system demo."""
    print_banner("BASIC TRADING SYSTEM DEMO", "🚀")
    print("Testing core functionality: health check, prices, simple orders\n")

    try:
        result = subprocess.run(
            ["python3", "demos/simple_demo.py"], capture_output=False, text=True
        )

        if result.returncode == 0:
            print("\n✅ Basic demo completed successfully!")
        else:
            print("\n❌ Basic demo encountered issues")

        return result.returncode == 0

    except Exception as e:
        print(f"❌ Error running basic demo: {e}")
        return False


def run_comprehensive_demo():
    """Run comprehensive API testing demo."""
    print_banner("COMPREHENSIVE API TESTING DEMO", "🧪")
    print("Testing all endpoints: orders, cancellation, streaming, error handling\n")

    try:
        result = subprocess.run(
            ["python3", "demos/test_client.py"], capture_output=False, text=True
        )

        if result.returncode == 0:
            print("\n✅ Comprehensive demo completed successfully!")
        else:
            print("\n❌ Comprehensive demo encountered issues")

        return result.returncode == 0

    except Exception as e:
        print(f"❌ Error running comprehensive demo: {e}")
        return False


def run_simulation_demo():
    """Run trading simulation with multiple participants."""
    print_banner("TRADING SIMULATION DEMO", "📈")
    print("Running concurrent traders: market makers, retail traders, algorithms\n")

    try:
        env = {"PYTHONPATH": str(Path.cwd())}
        result = subprocess.run(
            ["python3", "demos/trading_simulation.py"],
            capture_output=False,
            text=True,
            env={**os.environ, **env},
        )

        if result.returncode == 0:
            print("\n✅ Simulation demo completed successfully!")
        else:
            print("\n❌ Simulation demo encountered issues")

        return result.returncode == 0

    except Exception as e:
        print(f"❌ Error running simulation demo: {e}")
        return False


def run_architecture_demo():
    """Run clean architecture showcase."""
    print_banner("CLEAN ARCHITECTURE SHOWCASE", "🏛️")
    print("Demonstrating SOLID principles and enterprise patterns (uses mocks)\n")

    try:
        env = {"PYTHONPATH": str(Path.cwd())}
        result = subprocess.run(
            ["python3", "demos/run_demo.py"],
            capture_output=False,
            text=True,
            env={**os.environ, **env},
        )

        if result.returncode == 0:
            print("\n✅ Architecture showcase completed successfully!")
        else:
            print("\n❌ Architecture showcase encountered issues")

        return result.returncode == 0

    except Exception as e:
        print(f"❌ Error running architecture demo: {e}")
        return False


def run_production_demo():
    """Run production-style client with trading strategies."""
    print_banner("PRODUCTION-STYLE CLIENT DEMO", "💼")
    print("This demo has been consolidated into the comprehensive demo")
    print("Running comprehensive API testing instead...\n")

    # Since examples folder was removed, redirect to comprehensive demo
    return run_comprehensive_demo()


def run_all_demos():
    """Run all demos in sequence."""
    print("🎯 SCALABLE TRADING SYSTEM - ALL DEMOS")
    print("=" * 50)
    print("This will run all available demos to showcase the trading system")
    print("Estimated time: 3-5 minutes\n")

    results = []

    # Check if backend is running, start if needed
    if not check_backend_running():
        if not start_backend():
            print(
                "❌ Cannot start backend services. Please run './start.sh' manually first."
            )
            return False
    else:
        print("✅ Backend services are running!\n")

    # Run all demos
    demos = [
        ("Architecture Showcase", run_architecture_demo),
        ("Basic Trading Demo", run_basic_demo),
        ("Comprehensive API Testing", run_comprehensive_demo),
        ("Trading Simulation", run_simulation_demo),
        ("Production Client Demo", run_production_demo),
    ]

    for demo_name, demo_func in demos:
        print(f"\n{'='*60}")
        success = demo_func()
        results.append((demo_name, success))

        # Brief pause between demos
        if demo_func != demos[-1][1]:  # Not the last demo
            print(f"\n⏳ Brief pause before next demo...")
            time.sleep(2)

    # Summary
    print(f"\n🏁 DEMO SUMMARY")
    print("=" * 30)

    total_demos = len(results)
    successful_demos = sum(1 for _, success in results if success)

    for demo_name, success in results:
        status = "✅ PASSED" if success else "❌ FAILED"
        print(f"{demo_name:<25} {status}")

    print(f"\nResults: {successful_demos}/{total_demos} demos successful")

    if successful_demos == total_demos:
        print("🎉 ALL DEMOS COMPLETED SUCCESSFULLY!")
        print("Your trading system is fully operational! 🚀")
    else:
        print("⚠️ Some demos had issues. Check individual outputs above.")

    return successful_demos == total_demos


def main():
    """Main entry point with command line argument handling."""
    parser = argparse.ArgumentParser(description="Run trading system demos")
    parser.add_argument(
        "--demo",
        choices=[
            "basic",
            "comprehensive",
            "simulation",
            "architecture",
            "production",
            "all",
        ],
        default="all",
        help="Which demo to run",
    )
    parser.add_argument(
        "--no-backend-check",
        action="store_true",
        help="Skip backend availability check",
    )

    args = parser.parse_args()

    # Check backend unless skipped or running architecture demo
    if not args.no_backend_check and args.demo not in ["architecture"]:
        if not check_backend_running():
            print("❌ Backend services not running!")
            print("Please start backend first: ./start.sh")
            print("Or run architecture demo only: --demo architecture")
            sys.exit(1)

    success = True

    if args.demo == "basic":
        success = run_basic_demo()
    elif args.demo == "comprehensive":
        success = run_comprehensive_demo()
    elif args.demo == "simulation":
        success = run_simulation_demo()
    elif args.demo == "architecture":
        success = run_architecture_demo()
    elif args.demo == "production":
        success = run_production_demo()
    else:  # "all"
        success = run_all_demos()

    if success:
        print(f"\n🎉 Demo(s) completed successfully!")
    else:
        print(f"\n❌ Demo(s) encountered issues")
        sys.exit(1)


if __name__ == "__main__":
    main()
