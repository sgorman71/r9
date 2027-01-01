"""Compare aligned, unpacked stereo PCM WAVs without decoding or resampling."""
import sys
import wave


def compare(reference, capture):
    with wave.open(str(reference)) as a, wave.open(str(capture)) as b:
        if a.getparams()[:4] != b.getparams()[:4] or a.getnchannels() != 2:
            raise ValueError("rate, channel count, sample width or frame count mismatch")
        size = a.getsampwidth()
        if size not in (2, 3, 4) or not a.getnframes():
            raise ValueError("expected nonempty 16/24/32-bit PCM")
        for pos in range(0, a.getnframes(), 4096):
            n = min(4096, a.getnframes() - pos)
            left, right = a.readframes(n), b.readframes(n)
            if min(len(left), len(right)) != n * size * 2:
                raise ValueError("truncated PCM")
            if left != right:
                i = next(i for i, pair in enumerate(zip(left, right)) if pair[0] != pair[1])
                frame, channel = divmod(i // size, 2)
                raise ValueError(f"mismatch at frame {pos + frame}, channel {channel}")
        return a.getframerate(), size * 8, a.getnframes()


if __name__ == "__main__":
    hz, bits, frames = compare(*sys.argv[1:])
    print(f"Identical PCM payloads for {frames} stereo frames at {hz} Hz, {bits} bit")
