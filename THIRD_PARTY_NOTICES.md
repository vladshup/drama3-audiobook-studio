# Third-party notices

## Fish Audio Drama 3 (model weights)

The GGUF models distributed for use with this app are derivative works of
`fishaudio/drama-3` and are licensed under the **Fish Audio Community License,
Version 1.0**. Copyright © 39 AI, INC. All Rights Reserved.

Built with Fish Audio. The quantized variants modify only tensor precision
(APEX-style per-tensor allocation); they are not fine-tunes. A copy of the
license and a NOTICE describing the modifications is included in the Hugging
Face model repository. Hosted-service use is not licensed by Fish Audio.

## llama.cpp

Inference runtime: [ggml-org/llama.cpp](https://github.com/ggml-org/llama.cpp),
MIT license. The Windows release archives are downloaded by `tools/fetch_runtime.ps1`.

## FFmpeg

MP3 encoding uses FFmpeg (LAME MP3 encoder). Depending on the build, FFmpeg is
licensed under LGPL or GPL. The runtime fetch script downloads a GPL build from
gyan.dev; comply with its license when redistributing the runtime bundle.

## Python packages

FastAPI, Uvicorn, Requests, Pydantic and PyInstaller are used under their
respective open-source licenses.
