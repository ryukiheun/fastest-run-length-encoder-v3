"""Fastest run-length encoder.

Reads the single line of lowercase letters from /input/<id>.in and
writes its run-length encoding (letter followed by run length, so
aaabbc becomes a3b2c1) to /output/<id>.out.

Two encoders, chosen from a small sample of the input:

* Segment encoder, for inputs where long runs are rare (alternating
  or near-random letters, or a few very long runs).  The output for
  one-letter runs is just each letter followed by "1", which a
  bytearray slice assignment builds in C.  Long runs are located
  with a big-integer XOR: a byte of ``data`` XOR ``data`` shifted by
  one position is zero exactly where two neighbours are equal.
  The final answer copies the one-letter segments out of the
  prebuilt interleaving and writes each long run once, so the
  Python loop runs once per long run, not once per letter.

* Plain loop, for inputs dense with short runs (run lengths two to
  about fifteen), where the segment loop would run too often.  It
  walks the bytes once, appending to a bytearray.

Standard library only; in fact the only import is os, for finding
the input file.  No regular expressions: importing re costs more
than it saves here.
"""

import os

# Decimal spellings of small run lengths, built once.  Runs of a
# thousand or more are rare enough to format on the spot.
_COUNT = [str(i).encode() for i in range(1000)]

# Translate table mapping a zero byte to 1 and every other byte to
# 0, used to find the end of a run of zero bytes with bytes.find.
_INVERT_ZERO = bytes([1] + [0] * 255)


def _count_bytes(run):
    if run < 1000:
        return _COUNT[run]
    return str(run).encode()


def _encode_plain(data):
    out = bytearray()
    append = out.append
    extend = out.extend
    counts = _COUNT
    previous = -1
    run = 0
    for letter in data:
        if letter == previous:
            run += 1
        else:
            if run:
                append(previous)
                extend(counts[run] if run < 1000 else str(run).encode())
            previous = letter
            run = 1
    append(previous)
    extend(counts[run] if run < 1000 else str(run).encode())
    return bytes(out)


def _encode_segment(data):
    size = len(data)
    # mask[i] is zero exactly when data[i] == data[i + 1].  The last
    # byte is data[-1] XOR 0, which is never zero for a letter.
    mask = (int.from_bytes(data) ^ int.from_bytes(data[1:] + b"\0")).to_bytes(size)
    # The encoding of the whole line if every run had length one.
    interleaved = bytearray(2 * size)
    interleaved[0::2] = data
    interleaved[1::2] = b"1" * size
    zero = mask.find(0)
    if zero == -1:
        # No two neighbours are equal, so the interleaving is
        # already the answer.
        return bytes(interleaved)
    inverted = mask.translate(_INVERT_ZERO)
    view = memoryview(interleaved)
    out = bytearray()
    pos = 0
    long_runs = 0
    while zero != -1:
        # The zero run [zero, end) marks the equal neighbours inside
        # one maximal letter run data[zero:end + 1].
        end = inverted.find(0, zero)
        if zero > pos:
            out += view[2 * pos:2 * zero]
        out.append(data[zero])
        run = end - zero + 1
        out += _COUNT[run] if run < 1000 else str(run).encode()
        pos = end + 1
        long_runs += 1
        if long_runs > 100000:
            # The sample misjudged this input; the plain loop is
            # faster when long runs are this dense.
            return _encode_plain(data)
        zero = mask.find(0, pos)
    if pos < size:
        out += view[2 * pos:]
    return bytes(out)


def _long_run_density(data):
    """Fraction of sampled positions that start a run of length >= 2."""
    size = len(data)
    chunk = 2048
    starts = [0, size // 2 - chunk // 2, size - chunk]
    long_runs = 0
    sampled = 0
    for start in starts:
        piece = data[start:start + chunk]
        sampled += len(piece)
        before_previous = -2
        previous = -1
        for letter in piece:
            if letter == previous and previous != before_previous:
                long_runs += 1
            before_previous = previous
            previous = letter
    return long_runs / sampled


def encode(data):
    if len(data) < 20000:
        return _encode_plain(data)
    if _long_run_density(data) <= 0.06:
        return _encode_segment(data)
    return _encode_plain(data)


def main():
    name = next(entry for entry in os.listdir("/input") if entry.endswith(".in"))
    with open("/input/" + name, "rb") as handle:
        data = handle.read().rstrip(b"\r\n")
    answer = encode(data) if data else b""
    os.makedirs("/output", exist_ok=True)
    with open("/output/" + name[:-3] + ".out", "wb") as handle:
        handle.write(answer + b"\n")


if __name__ == "__main__":
    main()
