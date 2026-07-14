# demo engine

Proof engine exercising every platform socket end-to-end: media pipeline,
TTS, transcription, captions, render queue, approval queue, and (on approval)
a PRIVATE YouTube upload through the core connector.

- Run: dashboard → demo → Run now (~2 min on CPU), or `run.bat cli demo run`.
- Params: `video` (source path), `script` (text path), `channel` (channel name;
  default `test-youtube`).
- Until the `test-youtube` channel has a client secret + OAuth in Settings,
  approval leads to a STAGED publish (recorded, clearly marked, nothing leaves
  the machine).
