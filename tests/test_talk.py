"""Talking with Spark: what is sent to its engine, and what the page hears back, however the engine behaves.

A small web server stands in for llama-server. What it answers was written down from the real one (b9190).
Run: python3 -m pytest -q tests/test_talk.py
"""
import http.server
import json
import threading

import pytest


def line(text=None, end=None):
    delta = {} if text is None else {"content": text}
    return b"data: " + json.dumps({"choices": [{"index": 0, "delta": delta, "finish_reason": end}]}).encode() + b"\n\n"


class Engine(http.server.BaseHTTPRequestHandler):
    """plan: what happens for each question, one after the other (the last one stays)."""
    plan, asked, held = [], [], None

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        Engine.asked.append(body)
        what = Engine.plan.pop(0) if len(Engine.plan) > 1 else Engine.plan[0]
        if callable(what):
            what = what(body)
        code, parts = what
        self.send_response(code)
        self.send_header("Content-Type", "text/event-stream" if code == 200 else "application/json")
        if code != 200:
            self.send_header("Content-Length", str(sum(map(len, parts))))
        self.end_headers()
        for part in parts:
            if part == "wait":
                Engine.held.wait(5)
                continue
            try:
                self.wfile.write(part)
                self.wfile.flush()
            except OSError:
                return  # nobody listens any more

    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'{"status":"ok"}')

    def log_message(self, *a):
        pass


@pytest.fixture
def talk(starx, monkeypatch, tmp_path):
    """talk(messages, answers...) -> (the text, how it ended), as the page hears it."""
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Engine)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    Engine.asked, Engine.held = [], threading.Event()
    monkeypatch.setenv("http_proxy", "http://127.0.0.1:9")  # a proxy is for the internet, never for this Jetson itself
    for name in ("no_proxy", "NO_PROXY"):
        monkeypatch.delenv(name, raising=False)
    paths, module = starx("paths"), starx("api")
    monkeypatch.setattr(paths, "SPARK_URL", f"http://127.0.0.1:{server.server_port}")
    api, over, heard = module.Api(), threading.Event(), []

    class Bridge:
        def emit_threadsafe(self, event, data=None, views=None):
            heard.append((event, data))
            if event == "spark-done":
                over.set()
    api.bridge = Bridge()

    def say(messages, *plan, **more):
        Engine.plan = list(plan)
        heard.clear(), over.clear()
        req = api.m_spark_chat(messages)["req"]
        if more.get("then"):
            more["then"](api, req, heard)
        assert over.wait(10), "the page never hears that it is over"
        done = [d for e, d in heard if e == "spark-done"]
        assert len(done) == 1 and heard[-1][0] == "spark-done" and {d["req"] for _, d in heard} == {req}
        return "".join(d["text"] for e, d in heard if e == "spark-token"), {k: v for k, v in done[0].items() if k != "req"}
    say.api, say.paths, say.module, say.state = api, paths, module, tmp_path
    yield say
    Engine.held.set()
    server.shutdown()
    server.server_close()


HELLO = [{"role": "user", "content": "Hi Spark"}]
WHOLE = (200, [line(""), line("Hello "), line("Maker"), line(end="stop"), b"data: [DONE]\n\n"])


def test_an_answer_arrives_piece_by_piece(talk):
    text, end = talk(HELLO, WHOLE)
    assert (text, end) == ("Hello Maker", {"error": None, "more": False, "broke": False})
    asked = Engine.asked[0]
    assert asked["messages"][0]["role"] == "system" and asked["messages"][1:] == HELLO and asked["stream"] is True and asked["max_tokens"] == 512


def test_an_answer_that_hits_its_limit_says_that_there_is_more(talk):
    text, end = talk(HELLO, (200, [line("One two"), line(end="length"), b"data: [DONE]\n\n"]))
    assert text == "One two" and end == {"error": None, "more": True, "broke": False}
    half = HELLO + [{"role": "assistant", "content": "One two", "cut": "long"}]
    text, end = talk(half, (200, [line(" three"), line(end="stop"), b"data: [DONE]\n\n"]))
    assert text == " three" and end["more"] is False
    assert Engine.asked[-1]["messages"][-1] == {"role": "assistant", "content": "One two"}  # the engine goes on with it


def test_an_engine_that_goes_away_in_the_middle(talk):
    text, end = talk(HELLO, (200, [line("Hel")]))
    assert text == "Hel" and end == {"error": None, "more": False, "broke": True}


def test_an_engine_that_still_loads_its_model(talk):
    (talk.state / "run").mkdir()
    (talk.state / "run" / "spark.json").write_text('{"state": "starting", "model": "spark-1.gguf"}')
    assert talk(HELLO, (503, [b'{"error":{"message":"Loading model"}}'])) == (
        "", {"error": None, "away": {"state": "starting", "model": "spark-1.gguf"}})


def test_an_engine_that_is_not_there(talk, monkeypatch):
    (talk.state / "run").mkdir()
    (talk.state / "run" / "spark.json").write_text('{"state": "needs-tokenizer"}')
    monkeypatch.setattr(talk.paths, "SPARK_URL", "http://127.0.0.1:9")
    assert talk(HELLO, WHOLE) == ("", {"error": None, "away": {"state": "needs-tokenizer"}})


def test_a_problem_of_the_engine_is_told_in_words(talk):
    assert "error 500" in talk(HELLO, (500, [b"{}"]))[1]["error"]
    bad = b'data: {"error": {"code": 500, "message": "out of memory"}}\n\n'
    assert talk(HELLO, (200, [b": ping\n\n", b"data: what?\n\n", bad]))[1]["error"] == "Spark 1 had a problem: out of memory"


def test_stop_ends_the_answer_and_keeps_what_was_said(talk):
    def stop(api, req, heard):
        for _ in range(500):
            if heard:
                break
            threading.Event().wait(.01)
        api.m_spark_stop(req)
        Engine.held.set()
    text, end = talk(HELLO, (200, [line("One"), "wait", line(" two"), line(" three"), line(end="stop")]), then=stop)
    assert text == "One" and end == {"error": None, "more": False, "broke": False}
    assert talk.api._spark_streams == {}


def test_a_talk_that_is_too_long_for_its_memory_is_sent_again_shorter(talk):
    """Letters are only a guess. The engine counts exactly, and says how much it was and how much fits."""
    def strict(body):
        letters = sum(len(m["content"]) for m in body["messages"])
        much, fits = letters, 2048  # here a token is a single letter, as in a talk in Chinese
        if much + body["max_tokens"] <= fits:
            return WHOLE
        return 400, [json.dumps({"error": {"code": 400, "type": "exceed_context_size_error", "message": "too long", "n_prompt_tokens": much, "n_ctx": fits}}).encode()]
    talk.api.settings.set("spark.ctx", 2048)
    long = [{"role": "user" if n % 2 == 0 else "assistant", "content": f"{n:03d} " + "x" * 300} for n in range(41)]
    assert talk(long, strict)[0] == "Hello Maker"
    sent = Engine.asked[-1]["messages"][1:]
    assert 1 < len(Engine.asked) <= 4 and sent[-1]["content"][:3] == "040" and sent[0]["role"] == "user" and len(sent) >= 3
    text, end = talk([{"role": "user", "content": "First words. " + "y" * 9000 + " The question?"}], strict)
    assert text == "Hello Maker"
    only = Engine.asked[-1]["messages"][1]["content"]
    assert only.startswith("First words.") and only.endswith("The question?") and "[...]" in only
    never = 400, [b'{"error": {"n_prompt_tokens": 99999, "n_ctx": 100}}']
    assert "more than Spark can remember" in talk(HELLO, never)[1]["error"]


def test_the_newest_messages_that_fit_are_sent(talk):
    fit = talk.module.fit_talk
    messages = [{"role": "user" if n % 2 == 0 else "assistant", "content": f"{n:03d} " + "x" * 196} for n in range(41)]
    for room, first in ((1000, "036"), (900, "038")):  # it never begins with an answer whose question is gone
        kept = fit(messages, room)
        assert kept[-1]["content"][:3] == "040" and kept[0]["content"][:3] == first and kept[0]["role"] == "user"
        assert sum(len(m["content"]) for m in kept) <= room
    giant = fit([{"role": "user", "content": "a" + "y" * 9000 + "z"}], 1001)[0]["content"]
    assert 990 <= len(giant) <= 1001 and giant[0] == "a" and giant[-1] == "z"
    assert fit([], 1000) == []


def test_a_cut_answer_is_kept_with_its_mark(talk):
    talk.api.m_spark_keep({"id": "t1", "messages": HELLO + [{"role": "assistant", "content": "One", "cut": "long", "extra": 1}]})
    assert talk.api.m_spark_talks()[0]["messages"] == HELLO + [{"role": "assistant", "content": "One", "cut": "long"}]


def test_spark_is_not_promised_where_it_has_no_engine(talk, monkeypatch):
    assert talk.api.m_spark_status()["engine"] == "ok"
    monkeypatch.setattr(talk.paths, "SPARK_URL", "http://127.0.0.1:9")
    for system, state in (("nixos", None), ("jetpack", "unsupported")):
        monkeypatch.setenv("JSTARX_PLATFORM", system)
        st = talk.api.m_spark_status()
        assert st["engine"] == "offline" and st.get("state") == state
