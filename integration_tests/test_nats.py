import asyncio
import os
import typing
import uuid

from faststream import FastStream, StreamMessage
from faststream.nats import NatsBroker
from modern_di import Container, Group, Scope, providers

from modern_di_faststream import FromDI, setup_di


async def test_real_nats_delivery_and_cleanup() -> None:
    url = os.environ["FASTSTREAM_TEST_NATS_URL"]
    subject = f"di.{uuid.uuid4().hex}"

    class Root:
        pass

    class Resource:
        def __init__(self, root: Root, message: StreamMessage) -> None:
            self.root = root
            self.message = message

    finalized: list[Resource] = []
    resolved: dict[str, Resource] = {}
    finished = asyncio.Event()
    root_closed: list[Root] = []

    expected_messages = 2

    def close(resource: Resource) -> None:
        finalized.append(resource)
        if len(finalized) == expected_messages:
            finished.set()

    class Dependencies(Group):
        root = providers.Factory(Root, scope=Scope.APP, cache=providers.CacheSettings(finalizer=root_closed.append))
        resource = providers.Factory(
            Resource,
            scope=Scope.REQUEST,
            cache=providers.CacheSettings(finalizer=close),
        )

    broker = NatsBroker(url)
    app = FastStream(broker)
    container = Container(groups=[Dependencies])
    container.close_sync()
    setup_di(app, container)

    @broker.subscriber(subject)
    async def work(label: str, resource: typing.Annotated[Resource, FromDI(Resource)]) -> None:
        resolved[label] = resource
        if label == "fail":
            msg = "message failure"
            raise ValueError(msg)

    await app.start()
    try:
        async with NatsBroker(url) as publisher:
            await publisher.publish("success", subject, correlation_id="success")
            await publisher.publish("fail", subject, correlation_id="fail")
            await asyncio.wait_for(finished.wait(), timeout=15)

        first = resolved["success"]
        second = resolved["fail"]
        assert first is not second
        assert first.root is second.root
        assert first.message.correlation_id == "success"
        assert second.message.correlation_id == "fail"
        assert {id(resource) for resource in finalized} == {id(first), id(second)}
        assert root_closed == []
    finally:
        await app.stop()

    assert container.closed
    assert root_closed == [first.root]
