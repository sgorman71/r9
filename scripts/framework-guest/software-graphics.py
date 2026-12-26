"""Build the ARM64 guest's software-only Surface and Picture adapters."""
import hashlib
import io
import struct
import zipfile
import zlib


def software_framework(original):
    """Only rewrite the three rendering methods of the pinned private GSI."""
    if hashlib.sha256(original).hexdigest() != "4cad23d69359df78cfc49e1afd50cbc22d15bda1c335ced8d73e44b412eb28d7":
        raise ValueError("Unexpected framework.jar")
    jar = bytearray(original)
    with zipfile.ZipFile(io.BytesIO(original)) as archive:
        directory = archive.start_dir
        for entry in archive.infolist():
            current = directory
            directory += 46 + sum(struct.unpack_from("<HHH", jar, directory + 28))
            if entry.filename not in ("classes.dex", "classes4.dex"):
                continue
            local = entry.header_offset
            offset = local + 30 + sum(struct.unpack_from("<HH", jar, local + 26))
            if entry.compress_type or entry.flag_bits or offset % 4:
                raise ValueError("Unexpected graphics DEX storage")
            dex = bytearray(archive.read(entry))
            if entry.filename == "classes.dex":
                # Bitmap.createBitmap(Picture) delegates to its existing overload.
                # Use Bitmap.Config.ARGB_8888 instead of HARDWARE for icon rasters.
                pos = 0x3f4754 + 32
                if dex[pos:pos+4] != bytes.fromhex("62 02 c6 74"):
                    raise ValueError("Unexpected Picture configuration")
                dex[pos+2] = 0xc5
            else:
                # Surface.lockHardwareCanvas and lockHardwareWideColorGamutCanvas.
                # Keep the original monitor, release check, result and handler.
                # const/4 v2, null ; invoke-virtual {v5,v2}, Surface.lockCanvas(Rect)
                # move-result-object v1. All code item sizes remain unchanged.
                call = bytes.fromhex("12 02 6e 20 75 21 25 00 0c 01")
                for base, units in ((0x1d7178, 41), (0x1d71e8, 59)):
                    start = base + 16 + 12
                    end = base + 16 + 2*units - 10
                    if (struct.unpack_from("<I", dex, base + 12)[0] != units or
                            dex[end:end+10] != bytes.fromhex("1e 00 11 01 0d 01 1e 00 27 01")):
                        raise ValueError("Unexpected Surface method")
                    dex[start:end] = call.ljust(end-start, b"\0")
            dex[12:32] = hashlib.sha1(dex[32:]).digest()
            struct.pack_into("<I", dex, 8, zlib.adler32(dex[12:]))
            crc = zlib.crc32(dex)
            struct.pack_into("<I", jar, local+14, crc)
            struct.pack_into("<I", jar, current+16, crc)
            jar[offset:offset+len(dex)] = dex
    return bytes(jar)
