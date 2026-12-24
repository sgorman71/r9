"""Run explicitly after extracting the original beta. Offline only."""

from dataclasses import replace
import struct
import unittest
from fiio_client import Client
from fiio_stub import Stub
from open_stream import Address, Config, Open, OpenReply

FULL = Config(
    96000,
    3,
    5,
    44100,
    0x80000003,
    0x81000001,
    -1,
    320000,
    12345678901,
    True,
    False,
    24,
    8192,
    1,
    2,
    17,
    -7,
    4294967312,
)
FIX = Open(-23, Address.alsa(0x4000, 3, 5), FULL, 9, ((1, 2, 0.5), (4, 1, 0.75)))
STRINGS = replace(FIX, device=Address(0x1000000, b"12345678", "β-test", "remote/1"))


class Firmware(unittest.TestCase):
    def test_cross_arch(self):
        for msg in (
            Open(),
            FIX,
            STRINGS,
            Open(device=Address(bus="bus")),
            Open(device=Address(submix="0"), tracks=((1, 2, 1.0),)),
        ):
            with self.subTest(msg=msg):
                client = Client(msg)
                self.assertEqual(client.checked_open(), (0, True, msg.config))
                self.assertEqual(client.ops, msg.operations())
                s = client.server
                self.assertEqual(s.ops, [])
                self.assertEqual(s.completions, 1)
                self.assertEqual(s.events[-3:], ["endpoint", "callback", "complete"])
                self.assertEqual(
                    client.reads, ["status", "result", "binder", "suggested"]
                )
                self.assertEqual(len(s.calls), 1)
                handle, addr, strings, raw, flags, tracks = s.calls[0]
                self.assertEqual(handle, msg.handle & 0xFFFFFFFF)
                self.assertEqual(flags, msg.flags)
                self.assertEqual(
                    addr, struct.pack("<I", msg.device.device) + msg.device.union
                )
                self.assertEqual(
                    strings, (msg.device.bus.encode(), msg.device.submix.encode())
                )
                self.assertEqual(Config.unpack(raw), msg.config)
                self.assertEqual(tuple(struct.iter_unpack("<iIf", tracks)), msg.tracks)
                self.assertEqual(OpenReply.decode(s.reply).suggested, msg.config)

    def test_config_offsets(self):
        golden = bytearray(88)
        for offset, fmt, value in [
            (0, "I", 96000),
            (4, "I", 3),
            (8, "I", 5),
            (16, "I", 44100),
            (20, "I", 0x80000003),
            (24, "I", 0x81000001),
            (28, "i", -1),
            (32, "I", 320000),
            (40, "q", 12345678901),
            (48, "B", 1),
            (52, "I", 24),
            (56, "I", 8192),
            (60, "i", 1),
            (64, "i", 2),
            (68, "i", 17),
            (72, "i", -7),
            (80, "Q", 4294967312),
        ]:
            struct.pack_into("<" + fmt, golden, offset, value)
        self.assertEqual(FULL.pack(), golden)

    def test_hal_results(self):
        for result in (1, 2, 3, 4):
            c = Client(FIX, result=result, stream=False, suggested=Config(48000))
            self.assertEqual(c.checked_open(), (result, False, Config(48000)))
            self.assertEqual(c.server.completions, 1)

    def test_inconsistent_result(self):
        for result, stream in [(0, False), (2, True)]:
            c = Client(result=result, stream=stream)
            with self.assertRaisesRegex(ValueError, "inconsistent"):
                c.checked_open()
            self.assertEqual(len(c.results), 1)

    def test_service_reads(self):
        for field, _ in FIX.operations():
            c = Client(FIX, fault=field)
            self.assertEqual(c.run(), -2147483647 if field == "token" else -22)
            self.assertFalse(c.server.calls or c.server.completions or c.results)

    def test_client_writes(self):
        for field, _ in FIX.operations():
            c = Client(FIX, fail="write_" + field)
            self.assertEqual(c.run(), -22)
            self.assertIsNone(c.server)

    def test_string_terminator(self):
        for idx in (3, 4):
            ops = STRINGS.operations()
            name, raw = ops[idx]
            ops[idx] = (name, raw[:-1] + b"X")
            s = Stub(operations=ops)
            self.assertEqual(s.run(), -22)
            self.assertIn("string rejection", s.events)
            self.assertFalse(s.calls)

    def test_incomplete_buffers(self):
        for idx in (2, 3, 4, 5, 7, 8):
            ops = STRINGS.operations()
            name, raw = ops[idx]
            ops[idx] = (name, raw[:-1])
            s = Stub(operations=ops)
            self.assertEqual(s.run(), -22)
            self.assertFalse(s.calls)

    def test_reply_writes(self):
        for field in ("result", "binder", "suggested", "cache"):
            c = Client(fault=field)
            self.assertEqual(c.run(), -2147483648 if field == "cache" else -22)
            self.assertEqual(len(c.server.calls), 1)
            self.assertFalse(c.results or c.server.completions)

    def test_reply_reads(self):
        for field in ("status", "result", "binder", "suggested"):
            c = Client(fail="read_" + field)
            with self.assertRaisesRegex(RuntimeError, "incomplete callback"):
                c.checked_open()
            self.assertEqual(c.reply_read_status, -22)
            self.assertFalse(c.results)

    def test_transport_exception(self):
        with self.assertRaisesRegex(RuntimeError, "proxy status"):
            Client(fail="exception").checked_open()

    def test_missing_duplicate(self):
        for count, expected in [(0, "missing callback"), (2, "duplicate callback")]:
            s = Stub(callbacks=count)
            self.assertEqual(s.run(), expected)
            self.assertEqual(s.completions, int(count == 2))

    def test_assertion_boundary(self):
        s = Stub(fault="return_status")
        self.assertEqual(s.run(), "assertOk")
        self.assertEqual(s.completions, 1)

    def test_status_write(self):
        # The generated callback proceeds after the failed Status write.
        c = Client(fault="status")
        with self.assertRaisesRegex(RuntimeError, "incomplete callback"):
            c.checked_open()
        self.assertEqual(c.server.completions, 1)
        self.assertEqual(
            [k for k, _ in c.server.reply], ["result", "binder", "suggested"]
        )
        self.assertFalse(c.results)

    def test_null_exception(self):
        # Android UNEXPECTED_NULL translated by the outer onTransact.
        s = Stub(fault="config", error=-2147483640)
        self.assertEqual(s.run(), 0)
        self.assertEqual(s.reply, [("status", 0xFFFFFFFC)])
        self.assertFalse(s.calls or s.completions)

    def test_empty_completion(self):
        self.assertEqual(Stub(fault="empty_completion").run(), "empty completion")


if __name__ == "__main__":
    unittest.main(verbosity=2)
