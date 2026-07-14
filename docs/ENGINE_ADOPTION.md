# Adopting an external app as an engine

> SKELETON — finalized in Phase 5. Written for ClipForge (creator clipping:
> handle → top videos → clips → queue) and rezclips (Reddit story → TTS →
> karaoke captions → gameplay background, with a used-segments non-repeat
> registry) as the first adoptees.

## Procedure (a future session follows this exactly)

1. **Pre-adoption E2E snapshot.** Run the app's existing flow unmodified on
   this machine (its own venv) with fixed inputs. Record outputs — video
   hashes, durations, caption files — as the acceptance baseline.
2. **Vendor drop.** Copy the app to `engines/<name>/vendor/` untouched. Write
   `engine.toml`. Wrap its entry point in an `Engine` adapter that shells out
   to the app's own venv (subprocess). At this step the app works unmodified
   inside the platform; the UI panel is just status + trigger.
3. **Swap subsystems to core, ONE at a time, re-running the E2E after each:**
   1. Publishing → approval queue + core connectors (kills the app's own
      upload code first; gains gating immediately).
   2. TTS → `core.api` TTS provider.
   3. Captions/rendering → core media utilities via the render queue.
   4. UI → dashboard panel descriptor.
   The app's pipeline logic is KEPT — that's the asset being adopted.
4. **State migration.** App-private state moves to the engine-scoped KV store
   (`ctx.kv`) — e.g. rezclips' used-segments registry. ClipForge binds to the
   core creator registry, so the permission gate applies automatically.
5. **Exit criteria.** Pre-adoption baseline matches post-adoption output;
   smoke test registered (compat matrix picks it up automatically);
   per-engine README written; DECISIONS.md updated.

## rez-mature note
A second isolated instance of the rezclips engine: own config, own channel
bindings/credentials, compliance pass enabled via its `publish_rules.yaml`
(hooks built in core Phase 3).
