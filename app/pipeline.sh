#!/bin/sh
# Weekly pipeline. A subject blocked from publishing still loads (from its answer keys), so its extraction is skipped.
set -e
for subject in semis metals; do
  if SUBJECT=$subject python app/load.py --publishes; then
    SUBJECT=$subject python app/extract.py
    SUBJECT=$subject python app/verify.py
  fi
  SUBJECT=$subject python app/load.py
done
