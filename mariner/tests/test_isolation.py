"""What a test reads from the configuration must not outlast it.

``mariner.config._get_config`` keeps what it read for the rest of the
process. The tests that clear it before they run, to read a configuration
of their own (a file of a pretend filesystem), must clear it again after:
otherwise the next test, whichever it is, reads theirs. Run in the order
of discovery nothing shows; in another, tests of the web server fail on
the networks one of them called local.
"""

import importlib
import inspect
import io
import unittest
from pathlib import Path
from typing import List, Tuple
from unittest import TestCase

import mariner
from mariner import config
from mariner.server.providers.sdcp import identity

_CLEARS = "_get_config.cache_clear()"


def _clearing() -> List[Tuple[str, str]]:
    """The test classes whose own code, or that of the classes they stand on,
    clears the cache: found in the test modules, not listed by hand, so that
    a module added later is looked at too."""
    root = Path(mariner.__file__).parent
    found = []
    for path in sorted(root.rglob("test_*.py")):
        name = ".".join(path.relative_to(root.parent).with_suffix("").parts)
        if name == __name__:
            continue
        module = importlib.import_module(name)
        for class_name, case in vars(module).items():
            if (
                isinstance(case, type)
                and issubclass(case, TestCase)
                and case.__module__ == name
                and any(
                    _CLEARS in inspect.getsource(base)
                    for base in case.__mro__
                    if base.__module__.startswith("mariner")
                )
            ):
                found.append((name, class_name))
    return found


class ConfigurationIsolationTest(TestCase):
    def test_the_configuration_a_test_read_is_not_left_for_the_next(self) -> None:
        # Inside a test: what the others leave is not ours to judge.
        config._get_config.cache_clear()
        identity._machine_seed.cache_clear()
        self.addCleanup(config._get_config.cache_clear)
        self.addCleanup(identity._machine_seed.cache_clear)
        clearing = _clearing()
        # The search must find what it is made to find.
        self.assertIn(("mariner.tests.test_config", "ConfigurationTest"), clearing)
        self.assertIn(("mariner.tests.test_settings", "SettingsTest"), clearing)
        left_behind = []
        for module_name, class_name in clearing:
            case = getattr(importlib.import_module(module_name), class_name)
            suite = unittest.defaultTestLoader.loadTestsFromTestCase(case)
            result = unittest.TextTestRunner(stream=io.StringIO()).run(suite)
            # What this test is about is the cache, not these tests passing.
            self.assertTrue(result.wasSuccessful(), f"{class_name} failed")
            if (
                config._get_config.cache_info().currsize
                or identity._machine_seed.cache_info().currsize
            ):
                left_behind.append(class_name)
                config._get_config.cache_clear()
                identity._machine_seed.cache_clear()
        self.assertEqual(left_behind, [])


class HomeIsolationTest(TestCase):
    def test_each_package_of_tests_is_kept_out_of_the_home(self) -> None:
        # One that is run alone has nothing else to do it, and would write in
        # the folder of the service, or in that of whoever runs it.
        root = Path(mariner.__file__).parent
        packages = {path.parent for path in root.rglob("test_*.py")}
        self.assertIn(root / "server" / "links" / "tests", packages)
        for package in sorted(packages - {root / "tests"}):
            with self.subTest(package=str(package.relative_to(root))):
                self.assertIn(
                    "import mariner.tests", (package / "__init__.py").read_text()
                )
