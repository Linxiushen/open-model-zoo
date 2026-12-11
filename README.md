# Open Model Zoo

This repository holds a verified reserve of 27 version-pinned open models (129.44 GB of selected source files) from Hugging Face for local experiments and future API or industry deployments. Model assets live in [GitHub Releases](https://github.com/Linxiushen/open-model-zoo/releases); the Git repository holds the [small-model catalog](catalog.json), [large-model catalog](large-catalog.json), packaging and restore scripts, and a [commercial reserve plan](商业模型储备规划.md). The Git clone itself is small; download only the models you want to try.

Each single-archive package preserves the selected upstream paths and includes the upstream `README.md`, the applicable full license text, any upstream `NOTICE`, and a `SOURCE.json` manifest with the exact commit, license, file sizes, and SHA-256 checksums. The builder checks each downloaded file against its upstream LFS SHA-256 or Git blob SHA-1 before packaging it. These are independent mirrors, not releases by the original model authors. Refer to each upstream model card for use conditions and runtime instructions.

| Package | What to try | Archive size | Upstream | License |
| --- | --- | ---: | --- | --- |
| [`minilm-l6-v2`](https://github.com/Linxiushen/open-model-zoo/releases/download/v0.1/minilm-l6-v2-1110a243fdf4.tar) | English sentence embeddings | 92 MB | [sentence-transformers/all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/tree/1110a243fdf4706b3f48f1d95db1a4f5529b4d41) | Apache 2.0 |
| [`qwen3-5-0-8b-gguf`](https://github.com/Linxiushen/open-model-zoo/releases/download/v0.1/qwen3-5-0-8b-gguf-1c0b5292de5c.tar) | Small multilingual image and text assistant | 679 MB | [ggml-org/Qwen3.5-0.8B-GGUF](https://huggingface.co/ggml-org/Qwen3.5-0.8B-GGUF/tree/1c0b5292de5ccd62235595d1557c0d70d46c3d9d) | Apache 2.0 |
| [`minicpm5-1b-gguf`](https://github.com/Linxiushen/open-model-zoo/releases/download/v0.1/minicpm5-1b-gguf-5385560dd3e2.tar) | Small Chinese and English chat assistant | 688 MB | [openbmb/MiniCPM5-1B-GGUF](https://huggingface.co/openbmb/MiniCPM5-1B-GGUF/tree/5385560dd3e232bcc3577fd9442c332cad2facbd) | Apache 2.0 |
| [`kokoro-82m-mlx`](https://github.com/Linxiushen/open-model-zoo/releases/download/v0.1/kokoro-82m-mlx-a71e4d38b236.tar) | Multilingual text to speech with preset voices | 384 MB | [mlx-community/Kokoro-82M-bf16](https://huggingface.co/mlx-community/Kokoro-82M-bf16/tree/a71e4d38b236d968966a2002c4c895dbd12b1c3c) | Apache 2.0 |
| [`whisper-tiny`](https://github.com/Linxiushen/open-model-zoo/releases/download/v0.1/whisper-tiny-169d4a4341b3.tar) | Multilingual speech recognition | 155 MB | [openai/whisper-tiny](https://huggingface.co/openai/whisper-tiny/tree/169d4a4341b33bc18d8881c4b69c2e104e1cc0af) | MIT |
| [`smolvlm-256m`](https://github.com/Linxiushen/open-model-zoo/releases/download/v0.1/smolvlm-256m-d039ab0d4b93.tar) | Small vision and language assistant | 518 MB | [HuggingFaceTB/SmolVLM-256M-Instruct](https://huggingface.co/HuggingFaceTB/SmolVLM-256M-Instruct/tree/d039ab0d4b9311b617e8ffec1d06c8464364aeb3) | Apache 2.0 |
| [`birefnet`](https://github.com/Linxiushen/open-model-zoo/releases/download/v0.1/birefnet-e2bf8e4460fc.tar) | Image background removal | 445 MB | [ZhengPeng7/BiRefNet](https://huggingface.co/ZhengPeng7/BiRefNet/tree/e2bf8e4460fc8fa32bba5ea4d94b3233d367b0e4) | MIT |
| [`qwen3-asr-0-6b-mlx`](https://github.com/Linxiushen/open-model-zoo/releases/download/v0.1/qwen3-asr-0-6b-mlx-89e96d92ba34.tar) | Multilingual automatic speech recognition | 1.01 GB | [mlx-community/Qwen3-ASR-0.6B-8bit](https://huggingface.co/mlx-community/Qwen3-ASR-0.6B-8bit/tree/89e96d92ba34aca20b3e29fb10cc284097d1219f) | Apache 2.0 |
| [`qwen3-tts-0-6b`](https://github.com/Linxiushen/open-model-zoo/releases/download/v0.1/qwen3-tts-0-6b-50f45ef0047c.tar) | Cross-language voice cloning text to speech | 1.99 GB | [mlx-community/Qwen3-TTS-12Hz-0.6B-Base-8bit](https://huggingface.co/mlx-community/Qwen3-TTS-12Hz-0.6B-Base-8bit/tree/50f45ef0047cde7e84c2ef04326acb8ada2436a7) | Apache 2.0 |
| [`qwen3-embedding-0-6b`](https://github.com/Linxiushen/open-model-zoo/releases/download/v0.2/qwen3-embedding-0-6b-97b0c614be4d.tar) | Multilingual text embeddings for search and retrieval | 1.21 GB | [Qwen/Qwen3-Embedding-0.6B](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B/tree/97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3) | Apache 2.0 |
| [`qwen3-reranker-0-6b`](https://github.com/Linxiushen/open-model-zoo/releases/download/v0.2/qwen3-reranker-0-6b-e61197ed4502.tar) | Multilingual search result reranking | 1.21 GB | [Qwen/Qwen3-Reranker-0.6B](https://huggingface.co/Qwen/Qwen3-Reranker-0.6B/tree/e61197ed45024b0ed8a2d74b80b4d909f1255473) | Apache 2.0 |
| [`paddleocr-vl-1-5`](https://github.com/Linxiushen/open-model-zoo/releases/download/v0.2/paddleocr-vl-1-5-c58f4eb0888f.tar) | Document OCR and layout understanding | 1.93 GB | [PaddlePaddle/PaddleOCR-VL-1.5](https://huggingface.co/PaddlePaddle/PaddleOCR-VL-1.5/tree/c58f4eb0888f3eef2be7a5e9b093476b27f4af51) | Apache 2.0 |
| [`cohere-transcribe-2-nano`](https://github.com/Linxiushen/open-model-zoo/releases/download/v0.2/cohere-transcribe-2-nano-5c711e69110b.tar) | Multilingual automatic speech recognition | 916 MB | [CohereLabs/cohere-transcribe-2.0-nano](https://huggingface.co/CohereLabs/cohere-transcribe-2.0-nano/tree/5c711e69110b7a9759876fe2e1ad4d831ab7bdc8) | Apache 2.0 |
| [`qwen3-5-2b-gguf`](https://github.com/Linxiushen/open-model-zoo/releases/download/v0.2/qwen3-5-2b-gguf-f6d5376be1ed.tar) | Low-cost multilingual image and text assistant | 1.95 GB | [unsloth/Qwen3.5-2B-GGUF](https://huggingface.co/unsloth/Qwen3.5-2B-GGUF/tree/f6d5376be1edb4d416d56da11e5397a961aca8ae) | Apache 2.0 |
| [`sam2-1-small`](https://github.com/Linxiushen/open-model-zoo/releases/download/v0.2/sam2-1-small-ee5bba1d82bb.tar) | Image and video object segmentation | 184 MB | [facebook/sam2.1-hiera-small](https://huggingface.co/facebook/sam2.1-hiera-small/tree/ee5bba1d82bb8749febdf90f45e84b687142ba03) | Apache 2.0 |
| [`siglip2-base`](https://github.com/Linxiushen/open-model-zoo/releases/download/v0.2/siglip2-base-75de2d55ec2d.tar) | Image and text embeddings for visual search | 1.54 GB | [google/siglip2-base-patch16-224](https://huggingface.co/google/siglip2-base-patch16-224/tree/75de2d55ec2d0b4efc50b3e9ad70dba96a7b2fa2) | Apache 2.0 |

Package names above link to the uploaded Release assets. Whisper Tiny follows [OpenAI's official MIT statement for its model weights](https://github.com/openai/whisper/blob/86098128c0b4f24f0e2aa2994de830614b474227/README.md#license); the Hugging Face model card has a conflicting Apache 2.0 tag. Actual archive SHA-256 values from GitHub are in [SHA256SUMS.txt](SHA256SUMS.txt); compare the hash of any downloaded archive before extracting it. Sizes above are rounded; the Release lists exact bytes. All entries are pinned to full Hugging Face commit hashes in `catalog.json`, so the source stays identifiable even if an upstream branch moves. The GGUF packages are quantized variants; the MLX packages target Apple Silicon. Each model needs its own compatible runtime, and downloading an archive alone does not install one.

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

Archives are written to `assets/`; downloaded, verified source files are cached in `staging/`. Both directories are ignored by Git. Large files download in verified ranges and can resume after an interrupted run. Building all 16 single-archive packages requires roughly 14.9 GB for archives plus a similar staging cache, with additional temporary space during downloads. The script never uploads assets. All selected archives stay under GitHub's 2 GB per-asset limit.

Only model files and upstream documentation from the pinned repositories are packaged. Personal voice samples and outputs from the local voice cloning experiment are not included.

## Large model archives

Models larger than GitHub's per-asset limit are published as verified parts. A model is complete only when its `*.manifest.json` appears in the [v0.2 Release](https://github.com/Linxiushen/open-model-zoo/releases/tag/v0.2). The manifest records all original file paths, source hashes, part hashes, upstream commits and license documents. The [large-model catalog](large-catalog.json) lists the selected quantizations and complete component sets.

| Tier | Model | Use | Selected files | Verified manifest |
| --- | --- | --- | ---: | --- |
| entry | [phi4-mini-gguf](https://huggingface.co/unsloth/Phi-4-mini-instruct-GGUF/tree/78eb92a46fc37e6b524df991ed9aca9bc6aa7b80) | English language assistant alternative | 2.49 GB | [manifest](https://github.com/Linxiushen/open-model-zoo/releases/download/v0.2/phi4-mini-gguf-78eb92a46fc3.manifest.json) |
| standard | [deepseek-r1-qwen3-8b-gguf](https://huggingface.co/unsloth/DeepSeek-R1-0528-Qwen3-8B-GGUF/tree/eb48357c179d34dbf515983f798dfb8752a0f261) | Reasoning and structured analysis | 5.03 GB | [manifest](https://github.com/Linxiushen/open-model-zoo/releases/download/v0.2/deepseek-r1-qwen3-8b-gguf-eb48357c179d.manifest.json) |
| standard | [minicpm5-15b-a2-5b-gguf](https://huggingface.co/openbmb/MiniCPM5-15B-A2.5B-GGUF/tree/9f0e57b2c67d789c4d746ea10090653fa37886c9) | Chinese and English assistant at moderate inference cost | 9.12 GB | [manifest](https://github.com/Linxiushen/open-model-zoo/releases/download/v0.2/minicpm5-15b-a2-5b-gguf-9f0e57b2c67d.manifest.json) |
| standard | [qwen3-5-9b-gguf](https://huggingface.co/unsloth/Qwen3.5-9B-GGUF/tree/3885219b6810b007914f3a7950a8d1b469d598a5) | Multilingual chat and image understanding | 6.60 GB | [manifest](https://github.com/Linxiushen/open-model-zoo/releases/download/v0.2/qwen3-5-9b-gguf-3885219b6810.manifest.json) |
| standard | [qwen3-asr-1-7b](https://huggingface.co/Qwen/Qwen3-ASR-1.7B/tree/7278e1e70fe206f11671096ffdd38061171dd6e5) | Higher capacity multilingual speech recognition | 4.70 GB | [manifest](https://github.com/Linxiushen/open-model-zoo/releases/download/v0.2/qwen3-asr-1-7b-7278e1e70fe2.manifest.json) |
| standard | [qwen3-embedding-4b-gguf](https://huggingface.co/Qwen/Qwen3-Embedding-4B-GGUF/tree/f4602530db1d980e16da9d7d3a70294cf5c190be) | Higher quality multilingual semantic retrieval | 2.50 GB | [manifest](https://github.com/Linxiushen/open-model-zoo/releases/download/v0.2/qwen3-embedding-4b-gguf-f4602530db1d.manifest.json) |
| standard | [qwen3-tts-1-7b-voicedesign](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign/tree/5ecdb67327fd37bb2e042aab12ff7391903235d3) | Speech voice design and multilingual narration | 4.52 GB | [manifest](https://github.com/Linxiushen/open-model-zoo/releases/download/v0.2/qwen3-tts-1-7b-voicedesign-5ecdb67327fd.manifest.json) |
| premium | [flux2-klein-4b-complete](https://huggingface.co/black-forest-labs/FLUX.2-klein-4B/tree/e7b7dc27f91deacad38e78976d1f2b499d76a294) | Image generation and reference image editing | 15.98 GB | [manifest](https://github.com/Linxiushen/open-model-zoo/releases/download/v0.2/flux2-klein-4b-complete-e7b7dc27f91d.manifest.json) |
| premium | [gpt-oss-20b-gguf](https://huggingface.co/ggml-org/gpt-oss-20b-GGUF/tree/41e8a94d15d62070b36cf4553a0250717ecf46b8) | English-oriented general assistant and reasoning alternative | 12.11 GB | [manifest](https://github.com/Linxiushen/open-model-zoo/releases/download/v0.2/gpt-oss-20b-gguf-41e8a94d15d6.manifest.json) |
| premium | [qwen3-coder-30b-a3b-gguf](https://huggingface.co/ggml-org/Qwen3-Coder-30B-A3B-Instruct-GGUF/tree/ef85c7f175f00be8af4e1de0c14e59ce7e5d0db3) | Code assistant and agentic software development | 17.99 GB | [manifest](https://github.com/Linxiushen/open-model-zoo/releases/download/v0.2/qwen3-coder-30b-a3b-gguf-ef85c7f175f0.manifest.json) |
| premium | [qwen4-35b-a3b-gguf](https://huggingface.co/ggml-org/Qwen4-35B-A3B-GGUF/tree/a13293c9b6e09d4a3d767b3f5cad8e0b8491eb11) | Flagship multimodal assistant for complex tasks | 33.51 GB | [manifest](https://github.com/Linxiushen/open-model-zoo/releases/download/v0.2/qwen4-35b-a3b-gguf-a13293c9b6e0.manifest.json) |

```sh
python3 scripts/restore_large.py --slug phi4-mini-gguf \
  --repo Linxiushen/open-model-zoo --tag v0.2 --output ./models/phi4-mini
```

Run `python3 scripts/audit_release.py` to compare every published asset and manifest with GitHub's reported SHA-256 values. The [commercial reserve plan](商业模型储备规划.md) explains the entry, standard and premium service tiers. Model weights are a starting point for deployment; runtime memory, throughput and solution quality must be measured on the intended workload.
