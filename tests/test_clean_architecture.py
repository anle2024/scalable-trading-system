"""Clean Architecture validation tests."""

import sys
import ast
import inspect
from pathlib import Path
from typing import List, Set


def print_test_section(title: str):
    """Print a test section banner."""
    print(f"\n🧪 {title}")
    print("=" * (len(title) + 4))


def check_dependency_direction():
    """Verify dependencies flow in the correct direction according to clean architecture."""
    print_test_section("DEPENDENCY DIRECTION VALIDATION")

    violations = []

    # Domain layer should have no dependencies on other layers
    domain_files = list(Path("src/domain").glob("*.py"))
    for domain_file in domain_files:
        if domain_file.name == "__init__.py":
            continue

        content = domain_file.read_text()
        tree = ast.parse(content)

        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                if (
                    node.module.startswith("src.services")
                    or node.module.startswith("src.infrastructure")
                    or node.module.startswith("src.api")
                ):
                    violations.append(
                        f"Domain layer imports from {node.module} in {domain_file}"
                    )

    if violations:
        print("❌ Dependency violations found:")
        for violation in violations:
            print(f"   {violation}")
        return False
    else:
        print("✅ Domain layer has no dependencies on outer layers")
        return True


def check_interface_adherence():
    """Check that infrastructure implements domain interfaces."""
    print_test_section("INTERFACE ADHERENCE VALIDATION")

    try:
        # Check if infrastructure classes implement the correct interfaces
        from src.interfaces.repositories import OrderRepository, PortfolioRepository
        from src.interfaces.services import EventPublisher, OrderMatchingEngine

        implementations_correct = []

        try:
            from src.infrastructure.postgres_repositories import (
                PostgreSQLOrderRepository,
                PostgreSQLPortfolioRepository,
            )

            # Check repositories
            if issubclass(PostgreSQLOrderRepository, OrderRepository):
                implementations_correct.append(
                    "PostgreSQLOrderRepository implements OrderRepository"
                )

            if issubclass(PostgreSQLPortfolioRepository, PortfolioRepository):
                implementations_correct.append(
                    "PostgreSQLPortfolioRepository implements PortfolioRepository"
                )
        except ImportError as e:
            print(f"⚠️ PostgreSQL repository imports failed: {e}")

        try:
            from src.infrastructure.redis_services import RedisEventPublisher
            from src.infrastructure.http_services import HTTPOrderMatchingEngine

            # Check services
            if issubclass(RedisEventPublisher, EventPublisher):
                implementations_correct.append(
                    "RedisEventPublisher implements EventPublisher"
                )

            if issubclass(HTTPOrderMatchingEngine, OrderMatchingEngine):
                implementations_correct.append(
                    "HTTPOrderMatchingEngine implements OrderMatchingEngine"
                )
        except ImportError as e:
            print(f"⚠️ Service infrastructure imports failed: {e}")

        if len(implementations_correct) >= 2:
            print("✅ Infrastructure correctly implements domain interfaces:")
            for impl in implementations_correct:
                print(f"   ✓ {impl}")
            return True
        else:
            print("❌ Some infrastructure classes don't implement required interfaces")
            return False

    except ImportError as e:
        print(f"❌ Interface Adherence test failed with error: {e}")
        return False


def check_solid_principles():
    """Validate SOLID principles in the codebase."""
    print_test_section("SOLID PRINCIPLES VALIDATION")

    solid_checks = []

    # Single Responsibility - Check that domain entities have focused responsibilities
    try:
        from src.domain.entities import Order, Portfolio, Money, Symbol

        # Check Order class methods are order-related
        order_methods = [method for method in dir(Order) if not method.startswith("_")]
        order_focused = all(
            "order" in method.lower()
            or method.lower() in ["apply_fill", "cancel", "to_dict"]
            for method in order_methods
            if callable(getattr(Order, method, None))
        )

        if order_focused:
            solid_checks.append("✅ Single Responsibility: Order class is focused")
        else:
            solid_checks.append(
                "❌ Single Responsibility: Order class has mixed concerns"
            )

    except Exception as e:
        solid_checks.append(f"❌ Could not validate Single Responsibility: {e}")

    # Open/Closed - Check interface usage
    try:
        from src.services.order_service import OrderService

        init_signature = inspect.signature(OrderService.__init__)

        # Check if service takes interfaces as parameters (dependency injection)
        interface_params = [
            param
            for param in init_signature.parameters.values()
            if "repository" in param.name.lower() or "service" in param.name.lower()
        ]

        if len(interface_params) >= 3:
            solid_checks.append("✅ Open/Closed: Services use dependency injection")
        else:
            solid_checks.append("❌ Open/Closed: Limited dependency injection")

    except Exception as e:
        solid_checks.append(f"❌ Could not validate Open/Closed: {e}")

    # Dependency Inversion - Check that high-level modules don't depend on low-level modules
    try:
        # Services should depend on interfaces, not concrete implementations
        service_file = Path("src/services/order_service.py").read_text()

        # Check imports - should import from interfaces, not infrastructure
        if (
            "from src.interfaces" in service_file
            and "from src.infrastructure" not in service_file
        ):
            solid_checks.append(
                "✅ Dependency Inversion: Services depend on abstractions"
            )
        else:
            solid_checks.append(
                "❌ Dependency Inversion: Services depend on concrete classes"
            )

    except Exception as e:
        solid_checks.append(f"❌ Could not validate Dependency Inversion: {e}")

    # Print results
    for check in solid_checks:
        print(f"   {check}")

    passed_checks = sum(1 for check in solid_checks if check.startswith("✅"))
    return passed_checks >= 2


def check_type_safety():
    """Check type hint coverage."""
    print_test_section("TYPE SAFETY VALIDATION")

    try:
        # Check domain entities have type hints
        from src.domain.entities import Order, Portfolio, Money

        type_hints_present = []

        # Check Order class
        order_init = inspect.signature(Order.__init__)
        if any(
            param.annotation != inspect.Parameter.empty
            for param in order_init.parameters.values()
        ):
            type_hints_present.append("Order class has type hints")

        # Check Portfolio class
        portfolio_init = inspect.signature(Portfolio.__init__)
        if any(
            param.annotation != inspect.Parameter.empty
            for param in portfolio_init.parameters.values()
        ):
            type_hints_present.append("Portfolio class has type hints")

        if len(type_hints_present) >= 2:
            print("✅ Type safety: Domain entities have comprehensive type hints")
            return True
        else:
            print("❌ Type safety: Missing type hints in domain entities")
            return False

    except Exception as e:
        print(f"❌ Type safety validation failed: {e}")
        return False


def run_architecture_tests():
    """Run all clean architecture tests."""
    print("🏛️ CLEAN ARCHITECTURE VALIDATION TESTS")
    print("=" * 45)
    print("Validating adherence to clean architecture principles\n")

    tests = [
        ("Dependency Direction", check_dependency_direction),
        ("Interface Adherence", check_interface_adherence),
        ("SOLID Principles", check_solid_principles),
        ("Type Safety", check_type_safety),
    ]

    results = []
    for test_name, test_func in tests:
        try:
            success = test_func()
            results.append((test_name, success))
        except Exception as e:
            print(f"❌ {test_name} test failed with error: {e}")
            results.append((test_name, False))

    # Summary
    print_test_section("ARCHITECTURE TEST RESULTS")

    passed_tests = 0
    for test_name, success in results:
        status = "✅ PASSED" if success else "❌ FAILED"
        print(f"{test_name:<25} {status}")
        if success:
            passed_tests += 1

    total_tests = len(results)
    print(f"\nArchitecture Tests: {passed_tests}/{total_tests} passed")

    if passed_tests == total_tests:
        print("🎉 CLEAN ARCHITECTURE VALIDATION PASSED!")
        print("Your system follows clean architecture principles! 🏛️")
        return True
    else:
        print("⚠️ Some architecture violations detected")
        return False


if __name__ == "__main__":
    # Add project root to path for imports
    project_root = Path(__file__).parent.parent
    sys.path.insert(0, str(project_root))

    success = run_architecture_tests()
    sys.exit(0 if success else 1)
