# bricklib-video

Plan timelines, compose frames and encode output using FFmpeg or an image sequence. Keep assembly replay separate from encoding.

[Implementation](src/bricklib_video) · [Manifest](pyproject.toml) · [Focused tests](../../../../tests/test_video_frames.py)

## Direct workspace dependencies

[assets](../../libs/assets/README.md), [core](../../libs/core/README.md), [manuals](../../libs/manuals/README.md), [rendering](../../libs/rendering/README.md)

## Check from the root

Run `just architecture` and `just test-python`. For a focused run after building Studio, use

```sh
src/python/.venv/bin/python -m unittest discover -s tests -p test_video_frames.py
```
