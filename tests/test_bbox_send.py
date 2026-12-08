import unittest

from tools.bbox_send import frame


class TestBboxStimulus(unittest.TestCase):
    def test_classic_can_dlc_and_little_endian_sequence(self):
        import struct
        encoded = frame(0x12345678)
        self.assertEqual(len(encoded), 16)
        self.assertEqual(struct.unpack("=IB3x", encoded[:8]), (0x123, 4))
        self.assertEqual(encoded[8:], bytes.fromhex("7856341200000000"))
        with self.assertRaises(struct.error):
            frame(2**32)
