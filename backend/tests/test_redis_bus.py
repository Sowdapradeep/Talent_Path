"""C18 Redis Streams bus against an in-memory Redis (fakeredis): delivery, retry, dead letter, replicas."""
import fakeredis
import pytest

from app.agents.bus import MAX_DELIVERIES, Event, RedisStreamsBus


@pytest.fixture
def server():
    return fakeredis.FakeServer()


def bus(server, **kw):
    return RedisStreamsBus(client=fakeredis.FakeRedis(server=server, decode_responses=True), **kw)


def test_each_agent_group_gets_every_event_once(server):
    b = bus(server)
    got = {"tutor": [], "planner": []}
    b.subscribe("code.executed", lambda ev: got["tutor"].append(ev.payload["n"]), consumer="tutor")
    b.subscribe("*", lambda ev: got["planner"].append(ev.topic), consumer="planner")
    b.publish(Event("code.executed", {"n": 1}, source="api", user_id=7))
    b.publish(Event("goal.selected", {"n": 2}, source="api"))
    assert b.poll_once("tutor", block_ms=0) == 2 and b.poll_once("planner", block_ms=0) == 2
    assert got == {"tutor": [1], "planner": ["code.executed", "goal.selected"]}
    # acknowledged: nothing is delivered twice
    assert b.poll_once("tutor", block_ms=0) == 0 and b.poll_once("planner", block_ms=0) == 0


def test_failed_message_is_retried_then_succeeds(server):
    b = bus(server, retry_idle_ms=0)
    calls = []

    def flaky(ev):
        calls.append(ev.id)
        if len(calls) == 1:
            raise RuntimeError("database briefly unavailable")

    b.subscribe("x", flaky, consumer="tutor")
    b.publish(Event("x", {}, source="api"))
    b.poll_once("tutor", block_ms=0)  # fails, stays pending
    b.poll_once("tutor", block_ms=0)  # reclaimed and handled
    assert len(calls) == 2 and calls[0] == calls[1]
    assert b.r.xpending(b.STREAM, "tutor")["pending"] == 0 and b.dead_letters() == []


def test_poison_message_goes_to_dead_letter_after_max_deliveries(server):
    b = bus(server, retry_idle_ms=0)
    calls = []

    def broken(ev):
        calls.append(1)
        raise ValueError("bad payload")

    b.subscribe("x", broken, consumer="tutor")
    b.publish(Event("x", {"k": 1}, source="api"))
    for _ in range(MAX_DELIVERIES + 2):
        b.poll_once("tutor", block_ms=0)
    assert len(calls) == MAX_DELIVERIES
    dead = b.dead_letters()
    assert len(dead) == 1 and dead[0]["consumer"] == "tutor" and "bad payload" in dead[0]["error"]
    assert b.r.xpending(b.STREAM, "tutor")["pending"] == 0


def test_message_of_a_crashed_replica_is_taken_over(server):
    crashed, alive = bus(server, retry_idle_ms=0), bus(server, retry_idle_ms=0)
    crashed.instance, alive.instance = "host-a:1", "host-b:2"
    seen = []
    crashed.subscribe("x", lambda ev: None, consumer="tutor")
    alive.subscribe("x", lambda ev: seen.append(ev.payload["n"]), consumer="tutor")
    crashed.publish(Event("x", {"n": 5}, source="api"))
    # the first replica reads the message and dies before acknowledging it
    crashed.r.xreadgroup("tutor", "tutor@host-a:1", {crashed.STREAM: ">"}, count=10)
    assert alive.poll_once("tutor", block_ms=0) == 1 and seen == [5]


def test_subscribing_twice_keeps_the_group(server):
    b = bus(server)
    b.subscribe("x", lambda ev: None, consumer="tutor")
    bus(server).subscribe("x", lambda ev: None, consumer="tutor")  # second process, same group: no error
    assert [g["name"] for g in b.r.xinfo_groups(b.STREAM)] == ["tutor"]


def test_agent_chain_runs_in_a_separate_worker_over_redis(server, session_factory):
    """The Compose layout: the API only publishes; a worker process runs the seven agents."""
    from fastapi.testclient import TestClient

    from app.agents.runtime import AgentRuntime
    from app.ai.llm import FakeLLM
    from app.core.code_runner import LocalRunner
    from app.main import create_app
    from tests.conftest import login

    api = create_app(session_factory, llm=FakeLLM(), runner_factory=LocalRunner, seed_demo=True, bus=bus(server))
    worker = AgentRuntime(session_factory, bus=bus(server, retry_idle_ms=0), llm=FakeLLM())
    client = TestClient(api)
    h = login(client, "student@demo.talentpath.dev")
    client.post("/api/goals", json={"entry_option": "technology", "technology_ids": ["python"]}, headers=h)
    assert client.get("/api/goals/active", headers=h).json()["diagnostic"] is None  # nothing ran in the API

    for _ in range(10):  # run every agent consumer until no agent has work left
        if sum(worker.bus.poll_once(name, block_ms=0) for name in worker.agents) == 0:
            break
    diag = client.get("/api/goals/active", headers=h).json()["diagnostic"]
    assert diag and diag["status"] == "open"
    assert client.get("/api/notifications", headers=h).json() == []  # agent steps are internal, not notifications
