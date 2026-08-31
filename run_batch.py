#!/usr/bin/env python3
"""
run_batch.py — submit a directory of WAVs to Gnani/Vachana STT, write
results to CSV. Confirmed against https://docs.gnani.ai/api/STT/speech-to-text

    export GNANI_API_KEY="the NEW key, after rotating the old one"
    python3 run_batch.py --probe clean_wavs/A01.wav --lang hi-IN
    python3 run_batch.py --dir clean_wavs --out clean_hi.csv --lang hi-IN

Worth testing --lang en-IN too: Gnani's docs describe en-IN as accepting
English-Hindi mixed audio and returning output in Latin script. If that
holds on your clips, it sidesteps the Devanagari-transliteration WER problem
entirely for code-switched utterances — run both and compare.
"""
import argparse
import csv
import os
import sys
import time
from pathlib import Path

import requests

BASE_URL = "https://api.vachana.ai"
ENDPOINT_PATH = "/stt/v3"
API_KEY_ENV = "GNANI_API_KEY"
MAX_RETRIES = 4


def api_key():
    key = os.environ.get(API_KEY_ENV)
    if not key:
        sys.exit(f"Set {API_KEY_ENV} first — and make sure it's the NEW key "
                  f"if the old one was ever pasted anywhere outside the "
                  f"Gnani dashboard.")
    return key


def call_once(path, lang, fmt, itn_native):
    url = BASE_URL + ENDPOINT_PATH
    headers = {"X-API-Key-ID": api_key()}
    with open(path, "rb") as f:
        files = {"audio_file": (Path(path).name, f, "audio/wav")}
        data = {"language_code": lang, "format": fmt,
                "itn_native_numerals": str(itn_native).lower()}
        t0 = time.time()
        r = requests.post(url, headers=headers, files=files, data=data,
                          timeout=30)
        latency_ms = int((time.time() - t0) * 1000)
    return r, latency_ms


def call_with_retry(path, lang, fmt, itn_native, log=None):
    for attempt in range(1, MAX_RETRIES + 1):
        r, latency_ms = call_once(path, lang, fmt, itn_native)
        if log:
            log.write(f"{path} attempt={attempt} status={r.status_code} "
                      f"latency_ms={latency_ms} body={r.text[:500]}\n")
            log.flush()
        if r.status_code == 200:
            return r, latency_ms
        if r.status_code in (429, 500, 503) and attempt < MAX_RETRIES:
            time.sleep(2 ** attempt)
            continue
        return r, latency_ms
    return r, latency_ms


def probe(path, lang, fmt, itn_native):
    print(f"POST {BASE_URL}{ENDPOINT_PATH}  lang={lang} format={fmt} "
          f"itn_native_numerals={itn_native}")
    r, latency_ms = call_once(path, lang, fmt, itn_native)
    print(f"status: {r.status_code}   latency: {latency_ms}ms")
    print("--- raw response ---")
    print(r.text[:2000])
    if r.status_code == 200:
        j = r.json()
        print("--- transcript ---")
        print(j.get("transcript", "(no 'transcript' key — response shape "
                     "differs from docs, send me the raw response above)"))
    elif r.status_code == 401:
        print("\n401 — key missing/wrong. Rotate if it was ever pasted "
              "outside the dashboard, then re-export GNANI_API_KEY.")
    elif r.status_code == 400:
        print("\n400 — check language_code is one of: bn-IN, en-IN, gu-IN, "
              "hi-IN, kn-IN, ml-IN, mr-IN, pa-IN, ta-IN, te-IN, and the "
              "audio is a supported format under 60s.")


def run_batch(directory, out_csv, lang, fmt, itn_native):
    wavs = sorted(Path(directory).glob("*.wav"))
    if not wavs:
        sys.exit(f"No .wav files in {directory}")
    log_path = Path(out_csv).with_suffix(".log")
    rows = []
    with open(log_path, "w") as log:
        for wav in wavs:
            uid = wav.stem
            r, latency_ms = call_with_retry(str(wav), lang, fmt, itn_native,
                                            log)
            if r.status_code == 200:
                transcript = r.json().get("transcript", "")
                status = "ok" if transcript else "ok_but_empty"
            else:
                transcript = ""
                status = f"http_{r.status_code}"
            rows.append({"id": uid, "transcript": transcript,
                        "latency_ms": latency_ms, "status": status})
            print(f"{uid}: {status}  ({latency_ms}ms)  {transcript[:60]}")
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["id", "transcript", "latency_ms",
                                          "status"])
        w.writeheader()
        w.writerows(rows)
    failed = [r for r in rows if r["status"] != "ok"]
    print(f"\n{len(rows)-len(failed)}/{len(rows)} succeeded -> {out_csv}"
          f"   log: {log_path}")
    if failed:
        print("FAILED, check the log before trusting the report:",
              [r["id"] for r in failed])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--probe", metavar="FILE")
    p.add_argument("--dir")
    p.add_argument("--out", default="results.csv")
    p.add_argument("--lang", default="hi-IN",
                   help="bn-IN|en-IN|gu-IN|hi-IN|kn-IN|ml-IN|mr-IN|pa-IN|"
                        "ta-IN|te-IN")
    p.add_argument("--format", default="transcribe", choices=["verbatim",
                   "transcribe"], help="transcribe = ITN on, matches what "
                   "the playground showed you (₹4,200-style output)")
    p.add_argument("--itn-native", action="store_true",
                   help="native-script digits instead of 0-9; leave off to "
                        "match Latin-script references")
    a = p.parse_args()
    if a.probe:
        probe(a.probe, a.lang, a.format, a.itn_native)
    elif a.dir:
        run_batch(a.dir, a.out, a.lang, a.format, a.itn_native)
    else:
        p.print_help()
