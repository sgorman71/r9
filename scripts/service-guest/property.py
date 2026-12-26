"""Single-area Bionic property fixture with a fixed set of writable test values."""
import struct
import sys

area = bytearray(128 * 1024)
used = 0


def allocate(size):
    global used
    offset = used
    used += (size + 3) & ~3
    return offset


def child(parent, part):
    # Bionic prop_bt compares by length first and sorts siblings as a binary tree.
    pointer = 128 + parent + 16
    while True:
        node, = struct.unpack_from("<I", area, pointer)
        if not node:
            node = allocate(21 + len(part))
            struct.pack_into("<I", area, pointer, node)
            struct.pack_into("<I", area, 128 + node, len(part))
            area[148+node:148+node+len(part)] = part
            return node
        size, = struct.unpack_from("<I", area, 128 + node)
        other = area[148+node:148+node+size]
        if part == other:
            return node
        pointer = 128 + node + (8 if (len(part), part) < (size, other) else 12)


allocate(20)
properties = {"logd.ready": "true", "servicemanager.ready": "true", "ro.property_service.version": "2",
              "sys.boot_completed": "0", "vendor.fiio.factory.pending": "0",
              "sys.fiio.cd.state": "0", "sys.fiio.cd.run.state": "idle",
              **{f"sys.fiio.cd.sg{i}.state": "idle" for i in range(3)}}
properties.update({"vendor.fiio.cd.mask": "", "vendor.fiio.check.ready": "",
                   **{prefix + key: "" for prefix in ("vendor.fiio.check.", "pensir.check.file.")
                      for key in ("sn", "wifi", "bt", "nb")}})
for key, value in properties.items():
    node = 0
    for word in key.encode().split(b"."):
        node = child(node, word)
    offset = allocate(97 + len(key))
    struct.pack_into("<I", area, 132 + node, offset)
    struct.pack_into("<I92s", area, 128 + offset, len(value) << 24, value.encode())
    area[224+offset:224+offset+len(key)] = key.encode()
struct.pack_into("<4I", area, 0, used, 0, 0x504f5250, 0xfc6ed0ab)
sys.stdout.buffer.write(area)
