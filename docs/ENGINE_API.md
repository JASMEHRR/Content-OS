# Engine API (core API version 1.0)

> SKELETON — fleshed out in Phase 4 with the demo engine as the living example.

Engines are self-contained packages under `engines/<name>/`. They may import
**only `core.api`** from the platform (enforced by tests/test_isolation.py)
and never another engine.

## Manifest — `engines/<name>/engine.toml`

```toml
[engine]
name = "demo"
version = "0.1.0"
core_api = "1.0"          # must match core.CORE_API_VERSION
module = "engines.demo.engine"
class = "DemoEngine"
```

## Engine class

```python
from core.api import Engine, JobContext

class DemoEngine(Engine):
    name = "demo"
    version = "0.1.0"

    def run(self, ctx: JobContext) -> None: ...
    def smoke_test(self, ctx: JobContext) -> None:
        # fast, no credentials, no publishing; raise on failure.
        ...
```

## JobContext (grows with core)

| Attribute | Since | Description |
|---|---|---|
| `engine_name` | 1.0 | The engine's manifest name |
| `work_dir` | 1.0 | Isolated job folder under the data dir |
| `logger` | 1.0 | Namespaced logger (secret-scrubbed) |
| `kv` | 1.0 | Engine-scoped persistent JSON KV store |
| media / tts / llm / queue | Phase 2 | render + AI services |
| approvals / creators | Phase 3 | submit content, creator registry |

Publishing is NOT reachable from engines: finished content is submitted to
the approval queue; only `core/publish/gate.py` can touch connectors.
