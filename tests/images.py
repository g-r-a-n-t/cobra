"""Hand-encoded v1 boundaries, independent of Cobra's source compiler."""


def image(pool, code):
    assert len(pool) % 32 == 0 and len(code) % 3 == 0
    return b"CB\x01" + bytes([len(pool) // 32]) + pool + code


def op(tag, arg=0):
    return bytes([tag]) + arg.to_bytes(2, "big")


def maximum_image():
    # Last legal constant, final instruction. Unreferenced words need not be text.
    one, out, length = op(0, 1), op(14), op(47)
    pool = b"\xff" * (254 * 32) + b"\x1f" + b"x" * 31
    code = op(6, 2045) + one * 2044 + op(39, 254) + length + out
    return image(pool, code)


def image_cases():
    """Each image returns an integer or fails with (CobraError code, instruction)."""
    one, out, length = op(0, 1), op(14), op(47)
    yield maximum_image(), 31
    yield maximum_image() + out, (9, 0)
    yield image(bytes(255 * 32), op(39, 255)), (9, 0)

    # Only the first string is executed. The second is checked even when
    # skipped, and a previous successful check does not cover its word.
    code = op(39) + length + out + op(6, 5) + op(39, 1)
    for b in (0, 9, 10, 13, 31, 32, 126, 127, 255):
        pool = bytes(32) + bytes([1, b]) + bytes(30)
        yield image(pool, code), 0 if b in (9, 10, 13, 32, 126) else (9, 4)

    # Distinct keys count even in skipped code. Repeated references are free.
    keys = b"".join(i.to_bytes(32, "big") for i in range(17))
    reads = b"".join(op(50, i) for i in range(16))
    code = one + out + op(6, 20) + reads
    yield image(keys, code + op(50, 0)), 1
    yield image(keys, code + op(50, 16)), (4, 19)

    yield image(b"", one * 64 + op(61, 64) + length + out), 64
    yield image(b"", one * 65), (4, 64)
    yield image(b"", op(40) * 65), (4, 64)
    # Store a 63-element tuple. Two live operands beneath it make UNPACK too wide.
    store = one * 63 + op(61, 63) + op(3)
    yield image(b"", store + one * 2 + op(2) + op(59, 63)), (4, 68)
