import hashlib
import os
from pathlib import Path

FIELDS = ("produced_by", "identity", "model", "prompt_hash", "commit")


def stamp(agent, prompt_file=None, model=None):
    # Who made this record: which agent, logged in as which identity, from which code, prompt and model.
    record = {
        "produced_by": agent,
        "identity": os.environ.get("RUN_IDENTITY", "local"),
        "commit": os.environ.get("GIT_COMMIT") or os.environ.get("GITHUB_SHA", "unknown"),
    }
    if prompt_file:
        record["prompt_hash"] = hashlib.sha256(Path(prompt_file).read_bytes()).hexdigest()[:12]
    if model:
        record["model"] = model
    return record