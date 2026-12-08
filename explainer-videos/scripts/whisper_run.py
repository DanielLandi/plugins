# /// script
# requires-python = ">=3.11,<3.15"
# dependencies = [
#   "mlx-whisper",
# ]
# ///
"""Hear one audio or video file with mlx-whisper (Apple Silicon only) and print {"text": ...} as the last line.

Run only through `uv run`, by the transcribe commands: `whisper_run.py FILE --model REPO --language CODE`.
"""
import argparse
import json


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("audio")
    p.add_argument("--model", required=True)
    p.add_argument("--language", required=True)
    a = p.parse_args()
    import mlx_whisper
    result = mlx_whisper.transcribe(a.audio, path_or_hf_repo=a.model, language=a.language)
    print(json.dumps({"text": result["text"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
