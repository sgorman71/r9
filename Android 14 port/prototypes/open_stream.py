"""R9-04. Portable typed fixtures at the HIDL Parcel operation boundary."""

from dataclasses import dataclass
import struct
from math import isfinite

TOKEN = "android.hardware.audio@6.0::IDevice"
OPEN = 17
CONFIG = struct.Struct("<III4xIIIiI4xq??2xIIiiii4xQ")
TRACK = struct.Struct("<iIf")
SLOT = struct.Struct("<QIB3x")
assert CONFIG.size == 88 and TRACK.size == 12 and SLOT.size == 16


@dataclass(frozen=True)
class Config:
    rate: int = 44100
    mask: int = 3
    format: int = 5
    offload_rate: int = 0
    offload_mask: int = 0
    offload_format: int = 0
    stream_type: int = 0
    bitrate: int = 0
    duration_us: int = 0
    video: bool = False
    streaming: bool = False
    width: int = 0
    buffer_size: int = 0
    usage: int = 0
    encapsulation: int = 0
    content_id: int = 0
    sync_id: int = 0
    frames: int = 0

    def pack(self):
        return CONFIG.pack(*vars(self).values())

    @classmethod
    def unpack(cls, data):
        return cls(*CONFIG.unpack(data))


@dataclass(frozen=True)
class Address:
    device: int = 2
    union: bytes = bytes(8)
    bus: str = ""
    submix: str = ""

    @classmethod
    def alsa(cls, device, card, port):
        return cls(device, struct.pack("<ii", card, port))

    def buffers(self):
        if len(self.union) != 8 or "\0" in self.bus + self.submix:
            raise ValueError("address")
        children = tuple(s.encode() + b"\0" for s in (self.bus, self.submix))
        head = struct.pack("<I8s4x", self.device, self.union)
        return head + b"".join(SLOT.pack(0, len(b) - 1, 0) for b in children), children


@dataclass(frozen=True)
class Open:
    handle: int = 1
    device: Address = Address()
    config: Config = Config()
    flags: int = 0
    tracks: tuple = ()

    def operations(self):
        addr, strings = self.device.buffers()
        payload = bytearray()
        for usage, content, gain in self.tracks:
            if not isfinite(gain) or gain < 0:
                raise ValueError("track gain")
            payload.extend(TRACK.pack(usage, content, gain))
        return [
            ("token", TOKEN),
            ("handle", struct.pack("<i", self.handle)),
            ("device", addr),
            ("bus", strings[0]),
            ("submix", strings[1]),
            ("config", self.config.pack()),
            ("flags", struct.pack("<i", self.flags)),
            ("metadata", SLOT.pack(0, len(self.tracks), 0)),
            ("tracks", bytes(payload)),
        ]


@dataclass(frozen=True)
class OpenReply:
    result: int
    stream: int
    suggested: Config

    @classmethod
    def decode(cls, parts):
        if [k for k, v in parts] != ["status", "result", "binder", "suggested"]:
            raise ValueError("incomplete or out-of-order callback")
        status, result, binder, suggested = [v for k, v in parts]
        if status:
            raise RuntimeError("transport failed", status)
        if result == 0 and not binder:
            raise ValueError("successful reply lacks a stream")
        return cls(result, binder, Config.unpack(suggested))
