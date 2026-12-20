import os

# Fastest run-length encoder.
# Adjacent-equal detection uses a big-int XOR: byte i of x ^ (x >> 8) is
# d[i] ^ d[i+1], which is zero exactly where a run continues.  That gives
# C-speed shortcuts for a single run and for all-runs-of-one, a split+cache
# path for most large inputs, and a token-table counting loop otherwise.


class _Cache(dict):
    def __missing__(self, run):
        token = run[:1] + str(len(run)).encode()
        self[run] = token
        return token


def _encode(d):
    n = len(d)
    if not n:
        return b""
    # Single run?  A strided sample must all match before we pay for count().
    sample = d[:: max(1, n // 16)][:17]
    if sample == d[:1] * len(sample) and d.count(d[:1]) == n:
        return d[:1] + str(n).encode()
    # All runs of length one?  Only pay for the full XOR check when the
    # first chunk already has no repeated neighbour.
    head = d[:8192]
    hx = int.from_bytes(head, "little")
    if b"\x00" not in (hx ^ (hx >> 8)).to_bytes(len(head), "little"):
        x = hx if len(head) == n else int.from_bytes(d, "little")
        if b"\x00" not in (x ^ (x >> 8)).to_bytes(n, "little"):
            out = bytearray(b"\x001" * n)
            out[0::2] = d
            return bytes(out)
    if len(set(d[:1024])) <= 2:
        # Two-letter random data: the counting loop beats split+cache.
        table = [[bytes([c]) + str(k).encode() for k in range(20)]
                 for c in range(97, 123)]
        parts = []
        append = parts.append
        prev = d[0]
        count = 0
        for ch in d:
            if ch != prev:
                append(table[prev - 97][count] if count < 20
                       else bytes([prev]) + str(count).encode())
                prev = ch
                count = 1
            else:
                count += 1
        append(table[prev - 97][count] if count < 20
               else bytes([prev]) + str(count).encode())
        return b"".join(parts)
    # General path: interleave the data with its boundary mask, turn mask
    # bytes (xor values 1..31) into separators, delete the zero mask bytes
    # inside runs, split into runs and map each run through a token cache.
    x = int.from_bytes(d, "little")
    mask = (x ^ (x >> 8)).to_bytes(n, "little")
    buf = bytearray(2 * n)
    buf[0::2] = d
    buf[1::2] = mask
    buf[-1] = 124
    runs = bytes(buf).translate(b"|" * 32 + bytes(range(32, 256)),
                                 b"\x00").split(b"|")
    runs.pop()
    cache = _Cache({bytes([c]) * k: bytes([c]) + str(k).encode()
                    for c in range(97, 123) for k in range(1, 21)})
    return b"".join(map(cache.__getitem__, runs))


def _main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    name = os.listdir(in_dir)[0]
    with open(os.path.join(in_dir, name), "rb") as fh:
        data = fh.read().rstrip(b"\r\n")
    dest = os.path.join(out_dir, name[:-2] + "out")
    with open(dest, "wb") as fh:
        fh.write(_encode(data) + b"\n")
    os.chmod(dest, 0o644)


_main()
