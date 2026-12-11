# Open Model Zoo

Selected upstream open models packaged for convenient local experiments. Model archives are published as **GitHub Release assets**, not stored in the Git tree. The repository contains the source catalog and a reproducible packaging script.

The first planned package is `all-MiniLM-L6-v2` for English sentence embeddings. The catalog will list each package's exact Hugging Face repository, immutable commit and license. Every archive includes the selected upstream files in their original relative paths, the upstream README, any upstream LICENSE file and `SOURCE.json` with file sizes and SHA-256 hashes.

To build one archive locally: `python3 scripts/build_asset.py minilm-l6-v2`. To build everything: `python3 scripts/build_asset.py --all`. Both commands create local `assets/` tar files; they do not upload anything. The tar contains model files; you must install an appropriate runtime separately. This is an independent mirror, not a release by any model author.
