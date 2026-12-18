"""What a test reads from the configuration must not outlast it.

``mariner.config._get_config`` keeps what it read for the rest of the
process. The tests that clear it before they run, to read a configuration
of their own (a file of a pretend filesystem), must clear it again after:
otherwise the next test, whichever it is, reads theirs. Run in the order
of discovery nothing shows; in another, tests of the web server fail on
the networks one of them called local.
"""

import importlib
import io
import unittest
from unittest import TestCase

from mariner import config
from mariner.server.providers.sdcp import identity

# Classes whose ``setUp`` clears the cache to read a configuration of its own.
CLEARING = [
    ("mariner.tests.test_config", "ConfigurationTest"),
    ("mariner.tests.test_server", "MarinerServerTest"),
    ("mariner.server.tests.test_printer_access", "PrinterAccessTest"),
    ("mariner.server.tests.test_files", "ResolveInFilesDirectoryTest"),
    ("mariner.server.tests.test_files", "ResolveEntryInFilesDirectoryTest"),
    ("mariner.server.tests.test_files", "TransferInProgressTest"),
    ("mariner.server.tests.test_files", "PrintableRelativePathTest"),
    ("mariner.server.tests.test_files", "ScratchFilesTest"),
    ("mariner.server.providers.tests.test_uvtools", "UVToolsProviderTest"),
    ("mariner.server.providers.tests.test_sdcp", "MessageEnvelopeTest"),
    ("mariner.server.providers.tests.test_sdcp", "SDCPBridgeTest"),
    ("mariner.server.providers.tests.test_sdcp", "UploadManagerTest"),
    ("mariner.server.providers.tests.test_sdcp", "ThumbnailUrlTest"),
    ("mariner.server.providers.tests.test_sdcp", "PngToBmpTest"),
    ("mariner.server.providers.tests.test_sdcp", "RenderThumbnailTest"),
    ("mariner.server.providers.tests.test_sdcp", "HasPreviewTest"),
]


class ConfigurationIsolationTest(TestCase):
    def test_the_configuration_a_test_read_is_not_left_for_the_next(self) -> None:
        # Inside a test: what the others leave is not ours to judge.
        config._get_config.cache_clear()
        identity._machine_seed.cache_clear()
        self.addCleanup(config._get_config.cache_clear)
        self.addCleanup(identity._machine_seed.cache_clear)
        left_behind = []
        for module_name, class_name in CLEARING:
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
