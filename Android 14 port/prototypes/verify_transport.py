"""Offline R9-05 regression suite. Requires firmware and the built API 34 ELF."""

import unittest, struct, random
from android34 import Android34, prepare, decode
from writer34 import Writer, STATUS
from pcm_boundary import Boundary


class Transport(unittest.TestCase):
    def opened(self, rate=44100):
        a = Android34()
        self.assertEqual(a.open(rate), 0)
        return a

    def writer(self, size=64, rate=44100):
        a = self.opened(rate)
        prepare(a, size, 8)
        return Writer(a)

    def test_beta_parity(self):
        from verify_open import FIX, STRINGS
        from open_stream import Open, Address
        from fiio_client import Client

        for msg in (
            Open(),
            FIX,
            STRINGS,
            Open(device=Address(bus="bus")),
            Open(device=Address(submix="0"), tracks=((1, 2, 1.0),)),
        ):
            a = Android34()
            d = msg.device
            self.assertEqual(
                a.open(
                    handle=msg.handle,
                    device=d.device,
                    address=d.union,
                    bus=d.bus,
                    submix=d.submix,
                    tracks=msg.tracks,
                    flags=msg.flags,
                    config=msg.config.pack(),
                ),
                0,
            )
            beta = Client(msg)
            self.assertEqual(beta.checked_open(), (0, True, msg.config))
            self.assertEqual(a.ops, beta.ops)
            self.assertEqual(a.device.calls, beta.server.calls)
            self.assertEqual(a.device.reply, beta.server.reply)

    def test_prepare(self):
        a = self.opened()
        self.assertIsNone(prepare(a, 64, 0))
        prepare(a, 64, 80)
        self.assertEqual(a.prepared.calls, [(1, 80)])
        self.assertEqual(a.prepared.completions, 1)
        with self.assertRaises(ValueError):
            prepare(a, 64, 8)

    def test_prepare_errors(self):
        for fault in [
            dict(result=2),
            dict(callbacks=0),
            dict(callbacks=2),
            dict(fault="native"),
            dict(fault="grants"),
        ]:
            with self.subTest(fault=fault), self.assertRaises(RuntimeError):
                prepare(self.opened(), 64, 8, **fault)

    def test_descriptors(self):
        a = self.opened()
        prepare(a, 64, 8)
        for index, offset in [(2, 24), (3, 16), (6, 80), (7, 4), (8, 28), (11, 0)]:
            reply = a.prepared.reply.copy()
            key, v = reply[index]
            reply[index] = (key, v[:offset] + bytes(4) + v[offset + 4 :])
            with self.subTest(index=index), self.assertRaises(ValueError):
                decode(reply, 64)

    def test_pcm(self):
        hal = Boundary()
        rng = random.Random(905)
        for rate in (44100, 96000):
            w = self.writer(4096, rate)
            for frames in [511, 512, 15, 490, 512, 512, 512, 512, 512, 8]:
                x = [-8388608, 8388607, 0, 1, -1, 0x123457] + [
                    rng.randrange(-8388608, 8388608) for _ in range(2 * frames - 6)
                ]
                pcm = b"".join(struct.pack("<f", s / 8388608) for s in x)
                self.assertEqual(w.submit(0, pcm), len(pcm))
                w.step()
                rc, status = w.receive(0, len(pcm))
                self.assertEqual((rc, status[:3]), (0, (0, 0, len(pcm))))
                self.assertEqual(w.captured[-1], pcm)
                self.assertEqual(
                    hal.convert(w.captured[-1]),
                    b"".join(struct.pack("<i", s << 8) for s in x),
                )
            print(rate, "Hz", sum(map(len, w.captured)) // 8, "stereo frames verified")

    def test_backpressure(self):
        w = self.writer()
        self.assertEqual(w.submit(0, b"bad"), -22)
        self.assertEqual(w.submit(0, bytes(range(80))), 64)
        self.assertEqual(w.receive(0, 64), (-11, None))
        self.assertEqual(w.submit(2), -11)
        w.step()
        self.assertEqual(w.submit(2), -11)
        self.assertEqual(w.receive(0, 64)[0], 0)
        self.assertEqual(w.captured, [bytes(range(64))])

    def test_short_and_failed_write(self):
        w = self.writer()
        for ret, rc in [(8, 0), (-22, 2), (24, -71)]:
            w.write_result = ret
            self.assertEqual(w.submit(0, bytes(16)), 16)
            w.step()
            code, status = w.receive(0, 16)
            self.assertEqual(code, rc)
            if not code:
                self.assertEqual(status[2], 8)

    def test_queries(self):
        w = self.writer()
        for cmd in (1, 2):
            self.assertEqual(w.submit(cmd), 0)
            w.step()
            rc, status = w.receive(cmd, 0)
            self.assertEqual((rc, status[:2]), (0, (0, cmd)))
            if cmd == 1:
                self.assertEqual(status[2:], (128, 9, 456))
            else:
                self.assertEqual(status[2] & 0xFFFFFFFF, 23)
        self.assertFalse(w.captured)

    def test_wrong_reply(self):
        w = self.writer()
        w.submit(2)
        w.step()
        w.put(STATUS + 20, 1)
        self.assertEqual(w.receive(2, 0), (-71, None))


if __name__ == "__main__":
    unittest.main(verbosity=2)
