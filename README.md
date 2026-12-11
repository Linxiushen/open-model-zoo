# Open Model Zoo

A small, version-pinned collection of open model weights from Hugging Face for local experiments. Archives live in [GitHub Releases](https://github.com/Linxiushen/open-model-zoo/releases), while this Git repository holds the [catalog](catalog.json) and the [packaging script](scripts/build_asset.py). The Git clone itself is small; download only the models you want to try.

Each archive preserves the selected upstream paths and includes the upstream `README.md`, any upstream `LICENSE` file, and a `SOURCE.json` manifest with the exact commit, license, file sizes, and SHA-256 checksums. The builder checks each downloaded file against its upstream LFS SHA-256 or Git blob SHA-1 before packaging it. These are independent mirrors, not releases by the original model authors. Refer to each upstream model card for use conditions and runtime instructions.

| Package | What to try | Approx. archive size | Upstream | License |
| --- | --- | ---: | --- | --- |
| [`minilm-l6-v2`](https://github.com/Linxiushen/open-model-zoo/releases/download/v0.1/minilm-l6-v2-1110a243fdf4.tar) | English text embeddings and semantic search | 92 MB | [sentence-transformers/all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) | Apache 2.0 |
| [`qwen3-5-0-8b-gguf`](https://github.com/Linxiushen/open-model-zoo/releases/download/v0.1/qwen3-5-0-8b-gguf-1c0b5292de5c.tar) | Small multilingual chat and image understanding; includes vision projector | 679 MB | [ggml-org/Qwen3.5-0.8B-GGUF](https://huggingface.co/ggml-org/Qwen3.5-0.8B-GGUF) | Apache 2.0 |
| [`minicpm5-1b-gguf`](https://github.com/Linxiushen/open-model-zoo/releases/download/v0.1/minicpm5-1b-gguf-5385560dd3e2.tar) | Small Chinese and English chat | 688 MB | [openbmb/MiniCPM5-1B-GGUF](https://huggingface.co/openbmb/MiniCPM5-1B-GGUF) | Apache 2.0 |
| [`kokoro-82m-mlx`](https://github.com/Linxiushen/open-model-zoo/releases/download/v0.1/kokoro-82m-mlx-a71e4d38b236.tar) | Multilingual speech synthesis with preset voices | 384 MB | [mlx-community/Kokoro-82M-bf16](https://huggingface.co/mlx-community/Kokoro-82M-bf16) | Apache 2.0 |
| [`whisper-tiny`](https://github.com/Linxiushen/open-model-zoo/releases/download/v0.1/whisper-tiny-169d4a4341b3.tar) | Multilingual speech transcription | 156 MB | [openai/whisper-tiny](https://huggingface.co/openai/whisper-tiny) | Apache 2.0 |
| [`smolvlm-256m`](https://github.com/Linxiushen/open-model-zoo/releases/download/v0.1/smolvlm-256m-d039ab0d4b93.tar) | Image questions and short visual descriptions | 518 MB | [HuggingFaceTB/SmolVLM-256M-Instruct](https://huggingface.co/HuggingFaceTB/SmolVLM-256M-Instruct) | Apache 2.0 |
| [`birefnet`](https://github.com/Linxiushen/open-model-zoo/releases/download/v0.1/birefnet-e2bf8e4460fc.tar) | Image background removal | 445 MB | [ZhengPeng7/BiRefNet](https://huggingface.co/ZhengPeng7/BiRefNet) | MIT |
| [`qwen3-asr-0-6b-mlx`](https://github.com/Linxiushen/open-model-zoo/releases/download/v0.1/qwen3-asr-0-6b-mlx-89e96d92ba34.tar) | Multilingual speech transcription on Apple Silicon | 1.01 GB | [mlx-community/Qwen3-ASR-0.6B-8bit](https://huggingface.co/mlx-community/Qwen3-ASR-0.6B-8bit) | Apache 2.0 |
| [`qwen3-tts-0-6b`](https://github.com/Linxiushen/open-model-zoo/releases/download/v0.1/qwen3-tts-0-6b-50f45ef0047c.tar) | Speech generation and cross-language voice cloning on Apple Silicon | 1.99 GB | [mlx-community/Qwen3-TTS-12Hz-0.6B-Base-8bit](https://huggingface.co/mlx-community/Qwen3-TTS-12Hz-0.6B-Base-8bit) | Apache 2.0 |

Package names above link to the uploaded Release assets. Actual archive SHA-256 values from GitHub are in [SHA256SUMS.txt](SHA256SUMS.txt); compare the hash of any downloaded archive before extracting it. Sizes above are rounded; the Release lists exact bytes. All entries are pinned to full Hugging Face commit hashes in `catalog.json`, so the source stays identifiable even if an upstream branch moves. The GGUF packages are quantized variants; the MLX packages target Apple Silicon. Each model needs its own compatible runtime, and downloading an archive alone does not install one.

## Download and inspect

Choose an archive from [Releases](https://github.com/Linxiushen/open-model-zoo/releases), then extract it into a model directory:

```sh
mkdir -p models/minilm-l6-v2
tar -xf minilm-l6-v2-1110a243fdf4.tar -C models/minilm-l6-v2
cat models/minilm-l6-v2/SOURCE.json
```

The `SOURCE.json` file lists each file's SHA-256 for independent verification. Use the upstream model card linked above to choose a compatible runtime and learn its limitations.

## Rebuild an archive

Python 3's standard library is sufficient. Run from the repository root:

```sh
python3 scripts/build_asset.py minilm-l6-v2
python3 scripts/build_asset.py --all
```

Archives are written to `assets/`; downloaded, verified source files are cached in `staging/`. Both directories are ignored by Git. Large files download in verified ranges and can resume after an interrupted run. Building every package requires roughly 6 GB for archives plus 6 GB for the staging cache, with additional temporary space during downloads. The script never uploads assets. All selected archives stay under GitHub's 2 GB per-asset limit.

Only model files and upstream documentation from the pinned repositories are packaged. Personal voice samples and outputs from the local voice cloning experiment are not included.
