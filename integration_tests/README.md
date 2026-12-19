# Broker integration tests

Start a dedicated NATS 2 instance, then run from the repository root. CI starts its own service.

```bash
FASTSTREAM_TEST_NATS_URL=nats://127.0.0.1:4222 uv run pytest integration_tests
```
