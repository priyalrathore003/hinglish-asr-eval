#!/usr/bin/env python3
"""
to_telephony.py — round-trip a WAV through simulated 8kHz mulaw telephony.

Uses the stdlib `audioop` module directly for mulaw encode/decode and
resampling, rather than a hand-rolled G.711 implementation — audioop is
correct by construction (it's the reference), whereas a from-scratch
mulaw codec written under time pressure is exactly the kind of thing that
needs the exhaustive-value verification this evaluation is arguing for.

audioop was removed in Python 3.13. If import fails here:
    pip install audioop-lts
That package is a drop-in stdlib-compatible replacement.

Usage:
    python3 to_telephony.py input.wav output_telephony.wav

Mono 16-bit PCM WAV in, same format out — downsampled to 8kHz, mulaw
round-tripped, upsampled back to the input rate so both files stay directly
comparable by the harness. If your recordings are .m4a, convert first:
    ffmpeg -i input.m4a -ar 16000 -ac 1 input.wav
"""
import sys
import wave

try:
    import audioop
except ImportError:
    sys.exit("audioop not available on this Python (removed in 3.13+). "
             "Run: pip install audioop-lts")


def read_wav(path):
    with wave.open(path, "rb") as w:
        assert w.getsampwidth() == 2, f"{path}: expected 16-bit PCM"
        assert w.getnchannels() == 1, f"{path}: expected mono — downmix first"
        rate = w.getframerate()
        raw = w.readframes(w.getnframes())
    return raw, rate


def write_wav(path, raw, rate):
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(raw)


def to_telephony(in_path, out_path, telephony_rate=8000):
    raw, native_rate = read_wav(in_path)
    down, _ = audioop.ratecv(raw, 2, 1, native_rate, telephony_rate, None)
    mulaw = audioop.lin2ulaw(down, 2)
    decoded = audioop.ulaw2lin(mulaw, 2)
    up, _ = audioop.ratecv(decoded, 2, 1, telephony_rate, native_rate, None)
    write_wav(out_path, up, native_rate)
    return native_rate, telephony_rate, len(raw) // 2


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print(__doc__)
        sys.exit(1)
    rate_in, rate_tel, n = to_telephony(sys.argv[1], sys.argv[2])
    print(f"{sys.argv[1]}: {rate_in}Hz -> {rate_tel}Hz mulaw round-trip -> "
          f"{rate_in}Hz, {n} samples, written to {sys.argv[2]}")
