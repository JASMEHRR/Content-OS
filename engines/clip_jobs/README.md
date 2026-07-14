# clip_jobs

Clipping-marketplace scanner: fetches paid clipping campaigns from
contentrewards.com/discover into a dashboard inbox with per-campaign
tracking (status / payment / deadline / notes) and one-click entry into the
core creator registry (permission starts at `none` = publishing blocked).

- Run: dashboard → clip_jobs → Run now, or `run.bat cli clip_jobs run`.
- No media deps, no credentials. Discovery/organization only — never
  auto-applies or messages anyone.
- If the site's markup changes, the parser degrades to clearly-marked MOCK
  data and the panel says so; fix `sources.py` heuristics then.
- More sources (Whop needs Playwright, Vyro, Clipify…) slot in as new
  Source classes in `sources.py`.
