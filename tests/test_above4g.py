import unittest
from unittest.mock import patch
import above4g as tool


class ValidationTests(unittest.TestCase):
    def setUp(self):
        self.setup = bytearray(1264)
        self.setup[:4] = bytes.fromhex('07000000')
        self.intel = bytearray(6097)
        self.intel[:4] = bytes.fromhex('07000000')
        self.profiles = {'fixture': (tool.sha(self.setup), tool.sha(self.intel))}

    def identify(self):
        with patch.object(tool, 'PROFILES', self.profiles):
            return tool.identify(self.setup, self.intel)

    def test_disabled_and_enabled_are_same_reviewed_profile(self):
        self.assertEqual(self.identify(), 'fixture')
        self.setup[tool.OFFSET] = 1
        self.assertEqual(self.identify(), 'fixture')

    def test_unrelated_setup_change_refused(self):
        self.setup[100] = 1
        with self.assertRaises(ValueError):
            self.identify()

    def test_companion_change_refused(self):
        self.intel[100] = 1
        with self.assertRaises(ValueError):
            self.identify()

    def test_bad_size_attributes_and_value_refused(self):
        for data in (self.setup[:-1], bytes(1264)):
            with self.assertRaises(ValueError):
                tool.shape(data)
        self.setup[tool.OFFSET] = 2
        with self.assertRaises(ValueError):
            self.identify()

    def test_write_refuses_multiple_changes_before_firmware_access(self):
        desired = self.setup.copy()
        desired[tool.OFFSET] = 1
        desired[100] = 1
        # Linux-only imports are intentionally not mocked on other platforms.
        import sys
        if not sys.platform.startswith('linux'):
            self.skipTest('write implementation imports Linux fcntl')
        with self.assertRaises(ValueError):
            tool.write(bytes(self.setup), bytes(desired), bytes(self.intel))


if __name__ == '__main__':
    unittest.main()
