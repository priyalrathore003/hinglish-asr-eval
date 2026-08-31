#!/bin/bash
set -e
mkdir -p clean_wavs
for f in raw/*.m4a; do
  base=$(basename "$f" .m4a)
  ffmpeg -y -i "$f" -ar 16000 -ac 1 "clean_wavs/${base}.wav" -loglevel error
  echo "converted $base"
done
echo "done: $(ls clean_wavs/*.wav | wc -l | tr -d ' ') files in clean_wavs/"
