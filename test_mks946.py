import argparse
import unittest

from epicsdev_vac_mks946 import __main__ as mks


class MKS946ProtocolTests(unittest.TestCase):
    def setUp(self):
        mks.C.pargs = argparse.Namespace(address=253, simulation=True)

    def test_ack_parser(self):
        self.assertEqual(mks._parse_response("@253ACK7.602E+2;FF"), "7.602E+2")

    def test_malformed_reply(self):
        with self.assertRaisesRegex(RuntimeError, "Malformed"):
            mks._parse_response("timeout")

    def test_nak_parser(self):
        with self.assertRaisesRegex(RuntimeError, "NAK"):
            mks._parse_response("@253NAK181;FF")

    def test_pressure_format(self):
        payload = mks._parse_float("7.602E+2")
        self.assertAlmostEqual(payload, 760.2)

    def test_simulation_queries(self):
        self.assertIn("E", mks._simulate("PR1?"))
        self.assertEqual(mks._simulate("U?"), "Torr")
        self.assertEqual(mks._simulate("VMD?"), "MANUAL")


if __name__ == "__main__":
    unittest.main()
