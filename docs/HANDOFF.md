# HANDOFF — daily workflow

1. Double-click `run.bat` → dashboard opens at http://127.0.0.1:8317.
2. **Approvals** — review finished content: `J/K` next/prev (autoplays the
   focused preview), `Space` play/pause, `A` approve, `R` reject. Blocked
   items show why (usually creator permission `none`); fix the permission in
   Settings, then Re-check. Approved items publish at their channel's next
   calendar slot (staged if the channel isn't credentialed yet).
3. **clip_jobs** page — check the campaign inbox for new paid clipping
   campaigns; set status/notes; "Add creator" puts a campaign's creator in
   the registry (permission `none` until you record it).
4. Done. Engines and the posting scheduler run only while the dashboard is
   open; missed slots roll forward.

## Maintenance notes
- **YouTube re-auth:** while a channel's Google Cloud consent screen is in
  Testing mode, refresh tokens die every 7 days — the channel's Ready column
  in Settings tells you when to click Connect again. Publish the consent
  screen to stop this.
- **Logs/data:** everything lives in `X:\ContentOS-Data\` (db, job folders,
  models, tokens). Safe to delete `jobs/` contents to reclaim space.
- **Tests:** `.venv\Scripts\python.exe -m pytest -q` (fast) ·
  `-m integration` (network + whisper).
- **New engine:** `run.bat cli` venv → `contentos new-engine <name>`; adopting
  ClipForge/rezclips → docs/ENGINE_ADOPTION.md.
- **Jarvis:** point Ascend tool declarations at docs/JARVIS_API.md; token is
  `CONTENTOS_API_TOKEN` in `.env`.
