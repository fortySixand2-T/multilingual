#!/bin/sh
# Real STT/TTS integration (tests/test_speech_integration.py) on the self-host box.
# The image ships neither tests nor pytest, so this runs them in a THROWAWAY container
# of the deployed image (docker run --rm, no network, no data volume): no running app
# container is touched. Default image is the Spanish one; it carries every pack's
# voice (the image is shared), so both languages are tested.
#
#   bash scripts/run_speech_integration.sh                       # fr + es
#   SPEECH_LANGS=es bash scripts/run_speech_integration.sh       # one language
set -eu
HOST=${HOST:-rohith@10.0.0.54}
IMAGE=${IMAGE:-multilingual-es-app}
DIR=/tmp/speechtest-$$
cd "$(dirname "$0")/.."

tar -cf - tests/test_speech_integration.py qa/fixtures/speech |
  ssh -o BatchMode=yes "$HOST" "mkdir -p $DIR && tar -xf - -C $DIR"

# pytest needs PyPI once (into the box-side cache dir), then the tests run offline.
ssh -o BatchMode=yes "$HOST" "
  docker run --rm -v $DIR:/t -v \$HOME/.cache/speechtest-pytest:/pt $IMAGE \
    sh -c '[ -f /pt/pytest/__init__.py ] || uv pip install -q --target /pt pytest' &&
  docker run --rm --network none -v $DIR:/t:ro -v \$HOME/.cache/speechtest-pytest:/pt:ro \
    -e RUN_SPEECH_INTEGRATION=1 -e SPEECH_LANGS=${SPEECH_LANGS:-fr,es} -w /t $IMAGE \
    sh -c 'PYTHONPATH=/app:/pt /app/.venv/bin/python -m pytest -q -p no:cacheprovider -rs tests/test_speech_integration.py'
  status=\$?; rm -rf $DIR; exit \$status"
