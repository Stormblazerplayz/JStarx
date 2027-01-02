"""The services behind the desk: AI jobs, Spark's engine, updates, and what the two images must have in common.

Run: python3 -m pytest -q tests
"""
import contextlib
import hashlib
import importlib
import json
import os
import re
import socket
import ssl
import struct
import subprocess
import sys
import threading
import types
import urllib.error

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


def forget():
    for name in list(sys.modules):
        if name.split(".")[0] == "jstarx_core":
            del sys.modules[name]


@pytest.fixture(params=["os", "os-22"])
def core(request, tmp_path, monkeypatch):
    """Import a module of jstarx_core, from both images one after the other."""
    for name, value in {"JSTARX_STATE": "state", "JSTARX_RUN": "run", "JSTARX_BOOT": "boot", "JSTARX_SYSFS": "sys", "STARAI_ROOT": "starai",
                        "SPARK_ROOT": "spark", "JSTARX_FACTORY_LAYER": "factory", "JSTARX_NV_RELEASE": "no-release", "JSTARX_BOARD_BOOT": "no-board"}.items():
        monkeypatch.setenv(name, str(tmp_path / value))
    monkeypatch.delenv("JSTARX_LAYER_FIXED", raising=False)
    monkeypatch.setattr(sys, "path", [os.path.join(ROOT, request.param, "pkgs", "jstarx-core")] + sys.path)
    forget()
    yield lambda name: importlib.import_module("jstarx_core." + name)
    forget()


class Done:
    def __init__(self, stdout="", returncode=0, stderr=""):
        self.stdout, self.stderr, self.returncode = stdout, stderr, returncode


# ---------------------------------------------------------------- who may ask the services that run as root
class Caller:
    """The other end of a socket."""
    def __init__(self, uid, gid):
        self.who = struct.pack("3i", 4711, uid, gid)

    def getsockopt(self, *_):
        return self.who


@pytest.mark.parametrize("service, ask", [("starxd", "peer_uid"), ("starai", "who")])
def test_strangers_are_not_heard(core, monkeypatch, service, ask):
    m = core(service)
    who = getattr(m, ask)
    people = {1000: "storm", 1001: "guest", 33: "www"}
    monkeypatch.setattr(m.pwd, "getpwuid", lambda uid: types.SimpleNamespace(pw_name=people[uid]))
    monkeypatch.setattr(m.grp, "getgrnam", lambda name: types.SimpleNamespace(gr_gid={"jstarx": 990}[name], gr_mem=["storm"]))
    assert who(Caller(0, 0)) == 0  # the system itself
    assert who(Caller(1000, 100)) == 1000  # a member of the group "jstarx"
    assert who(Caller(1001, 990)) == 1001  # a program that runs as that group
    for uid, gid in ((1001, 100), (33, 33), (4242, 100)):  # another user, a web server, somebody nobody knows
        assert who(Caller(uid, gid)) is None
    monkeypatch.setattr(m.grp, "getgrnam", lambda name: {}[name])  # there is no such group
    assert who(Caller(1000, 990)) is None and who(Caller(0, 0)) == 0

    done = []
    if service == "starxd":
        monkeypatch.setitem(m.OPS, "power_set", lambda **kw: done.append(kw))
    for allowed in (False, True):
        monkeypatch.setattr(m, ask, lambda sock: 1000 if allowed else None)
        here, there = socket.socketpair()
        there.sendall(json.dumps({"op": "power_set", "args": {"profile": "max", "_uid": 0}} if service == "starxd" else {"op": "create", "args": {"job": {}}}).encode() + b"\n")
        m.Handler(here, None, types.SimpleNamespace(jobs=types.SimpleNamespace(create=lambda *a: done.append(a))))
        here.close()
        answer = json.loads(there.makefile().readline())
        there.close()
        assert answer["ok"] is allowed and len(done) == allowed, answer
        assert allowed or answer["error"] == "not allowed"
    assert done == ([{"profile": "max"}] if service == "starxd" else [({}, 1000)])  # nobody can say that they are somebody else


# ---------------------------------------------------------------- AI jobs, day and night
class Systemd:
    """What systemd does with the units of AI jobs, as far as the job runner sees it."""
    def __init__(self):
        self.units, self.said, self.can_freeze, self.answers = {}, [], True, True

    def run(self, args, timeout=30, **kw):
        self.said.append(" ".join(args))
        if args[0] == "systemd-run":
            name = next(a for a in args if a.startswith("--unit="))[7:]
            if name in self.units:
                return Done(returncode=1, stderr=f"Unit {name} already exists.")
            self.units[name] = {"ActiveState": "active", "SubState": "running", "Result": "success", "NRestarts": 0, "still": False, "args": args}
        elif args[:2] == ["systemctl", "show"]:
            if not self.answers:
                return None
            u = self.units.get(args[2], {"ActiveState": "inactive", "SubState": "dead", "Result": "success", "NRestarts": 0})
            return Done("".join(f"{k}={u[k]}\n" for k in ("ActiveState", "SubState", "Result", "NRestarts")))
        elif args[0] == "systemctl":
            what, unit = args[1], self.units.get(args[-1])
            if what == "freeze" and not self.can_freeze:
                return Done(returncode=1, stderr="Unknown operation freeze.")
            if unit is None:
                return Done(returncode=1)
            if what in ("freeze", "thaw") or "--signal=SIGSTOP" in args or "--signal=SIGCONT" in args:
                unit["still"] = what == "freeze" or "--signal=SIGSTOP" in args
            elif what == "stop" or (what == "reset-failed" and unit["ActiveState"] == "failed"):
                del self.units[args[-1]]
        return Done()

    def ends(self, name, result="success"):
        """A program ends. One that failed stays in the list of systemd until somebody forgets it; any other is gone."""
        if result == "success":
            del self.units[name]
        else:
            self.units[name].update(ActiveState="failed", SubState="failed", Result=result)

    def started(self):
        return [c for c in self.said if c.startswith("systemd-run")]


@pytest.fixture
def jobs(core, tmp_path, monkeypatch):
    """The job runner with a stand-in for systemd. restart(): the computer goes off and comes back."""
    starai = core("starai")
    for name in ("state", "run", "starai/jobs"):
        (tmp_path / name).mkdir(parents=True, exist_ok=True)
    pid1 = Systemd()
    monkeypatch.setattr(starai, "run", lambda args, **kw: pid1.run(args, **kw))

    def begin(started_before):
        j = starai.Jobs()
        if not started_before:
            j.before = {job["id"] for job in j.jobs}  # like main()
        j.systemd, j.module, j.said = pid1, starai, pid1.said
        return j

    def restart(off=True):
        if off:
            pid1.units.clear()
        pid1.said.clear()
        return begin(started_before=not off)
    j = begin(True)
    j.restart = restart
    return j


def zones(tmp_path, **temps):
    for n, (name, temp) in enumerate(sorted(temps.items())):
        folder = tmp_path / "sys" / "class" / "thermal" / f"thermal_zone{n}"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "type").write_text(name.replace("_", "-") + "\n")
        (folder / "temp").write_text(f"{temp * 1000}\n")


def add(jobs, **more):
    """A job that runs, as the AI Center makes it. more: what is different."""
    job = {"id": "j1", "name": "Count", "kind": "script", "cmd": ["python3", "x.py"], "dir": os.path.join(jobs.module.ROOT, "jobs", "j1"), "cpu_quota": 200,
           "mem_max": "1G", "restart": "on-failure", "schedule": "now", "state": "queued", "progress": 0, "runtime": 0, "restarts": 0, "message": ""}
    os.makedirs(job["dir"], exist_ok=True)
    jobs.jobs = [job]
    jobs.tick()
    assert job["state"] == "running"
    job.update(more)
    jobs.save()
    return job


UNIT = "starai-j1.service"


def test_the_power_chip_that_always_says_100_degrees_does_not_stop_every_job(jobs, tmp_path):
    zones(tmp_path, CPU_therm=45, PMIC_Die=100, GPU_therm=43)
    assert jobs.read_temp() == 45
    job = add(jobs)
    jobs.tick()
    assert job["state"] == "running"
    zones(tmp_path, CPU_therm=90, PMIC_Die=100, GPU_therm=43)
    assert jobs.read_temp() == 90


def test_a_hot_jetson_pauses_its_jobs_and_goes_on_when_it_is_cool(jobs, tmp_path):
    limit = jobs.cfg["thermal_limit"]
    job = add(jobs)
    zones(tmp_path, CPU_therm=limit + 1)
    jobs.tick()
    assert job["state"] == "paused" and "Cooling down" in job["message"] and jobs.systemd.units[UNIT]["still"]
    zones(tmp_path, CPU_therm=limit - 3)
    jobs.tick()
    assert job["state"] == "paused"  # not on and off all the time
    zones(tmp_path, CPU_therm=limit - 8)
    jobs.tick()
    assert job["state"] == "running" and job["message"] == "" and not jobs.systemd.units[UNIT]["still"]


def test_a_new_job_on_a_hot_jetson_says_why_it_waits(jobs, tmp_path):
    job = add(jobs)
    jobs.action("j1", "stop")
    zones(tmp_path, CPU_therm=90)
    jobs.action("j1", "resume")
    assert job["state"] == "queued" and "90 °C" in job["message"]
    zones(tmp_path, CPU_therm=50)
    jobs.tick()
    assert job["state"] == "running" and job["message"] == ""


@pytest.mark.parametrize("can_freeze", [True, False])
def test_pausing_works_on_the_old_kernel_of_the_board_too(jobs, can_freeze):
    jobs.systemd.can_freeze = can_freeze
    job = add(jobs)
    jobs.action("j1", "pause")
    assert job["state"] == "paused" and jobs.systemd.units[UNIT]["still"]
    assert any("SIGSTOP" in c for c in jobs.said) is not can_freeze
    jobs.action("j1", "resume")
    assert job["state"] == "running" and not jobs.systemd.units[UNIT]["still"]
    assert len(jobs.systemd.started()) == 1  # the same program goes on


def test_a_job_that_stands_still_can_be_stopped(jobs):
    job = add(jobs)
    jobs.action("j1", "pause")
    jobs.said.clear()
    jobs.action("j1", "stop")
    order = [c for c in jobs.said if "SIGCONT" in c or c.startswith("systemctl stop")]
    assert "SIGCONT" in order[0] and order[1].startswith("systemctl stop")  # a stopped program cannot hear "please end"
    assert job["state"] == "stopped" and not jobs.systemd.units


def test_a_job_you_paused_stays_paused(jobs, tmp_path):
    zones(tmp_path, CPU_therm=40)
    job = add(jobs)
    jobs.action("j1", "pause")
    jobs.tick()
    assert job["state"] == "paused" and job["message"] == "Paused by you"


def test_a_paused_job_that_systemd_starts_again_is_paused_again(jobs):
    """Paused in the ten seconds between a crash and the next try: the new program must not run in secret."""
    job = add(jobs)
    jobs.systemd.units[UNIT].update(ActiveState="activating", SubState="auto-restart")
    jobs.action("j1", "pause")
    jobs.systemd.units[UNIT].update(ActiveState="active", SubState="running", NRestarts=1, still=False)
    jobs.tick()
    assert job["state"] == "paused" and jobs.systemd.units[UNIT]["still"]
    jobs.said.clear()
    jobs.tick()
    assert not any("freeze" in c for c in jobs.said)  # once is enough


def test_the_heat_limit_is_kept_and_stays_sensible(jobs):
    assert jobs.action("*", "thermal", 70)["thermal_limit"] == 70
    assert jobs.action("*", "thermal", 500)["thermal_limit"] == 95
    with open(os.path.join(jobs.module.ROOT, "config.json")) as f:
        assert json.load(f)["thermal_limit"] == 95


def test_jobs_go_on_after_a_power_cut(jobs):
    add(jobs, progress=37, runtime=100)
    again = jobs.restart()
    job = again.jobs[0]
    again.tick()
    assert job["state"] == "running" and job["restarts"] == 1 and len(again.systemd.started()) == 1 and job["progress"] == 37
    again.tick()
    assert job["state"] == "running" and job["restarts"] == 1
    again.systemd.ends(UNIT)
    again.tick()
    assert job["state"] == "finished" and read_back(again)["state"] == "finished"  # and now it is really done


@pytest.mark.parametrize("why", ["Paused by you", "Cooling down, it is 80 °C", "Waiting for night"])
def test_a_job_that_stood_still_when_the_power_went_is_not_done(jobs, why, monkeypatch):
    """It was at 37 %. Saying "Done, 100 %" and never starting it again would lose the work of a night."""
    hour = {"night": False}
    monkeypatch.setattr(jobs.module.Jobs, "night", staticmethod(lambda: hour["night"]))
    add(jobs, progress=37, state="paused", message=why, user_paused="you" in why, schedule="night" if "night" in why else "now")
    again = jobs.restart()
    job = again.jobs[0]
    again.tick()
    assert job["state"] == {"P": "paused", "C": "running", "W": "waiting"}[why[0]] and job["progress"] == 37
    hour["night"] = True
    again.action("j1", "resume") if "you" in why else again.tick()
    assert job["state"] == "running" and len(again.systemd.started()) == 1


def test_a_job_that_may_not_start_again_says_that_it_was_cut_off(jobs):
    add(jobs, restart="never", progress=37)
    again = jobs.restart()
    again.tick()
    assert again.jobs[0]["state"] == "stopped" and "cut off" in again.jobs[0]["message"] and again.jobs[0]["progress"] == 37


def test_a_restart_of_the_service_alone_disturbs_nobody(jobs):
    add(jobs)
    again = jobs.restart(off=False)
    again.tick()
    assert again.jobs[0]["state"] == "running" and not again.systemd.started()
    again.systemd.ends(UNIT)
    again.tick()
    assert again.jobs[0]["state"] == "finished" and again.jobs[0]["progress"] == 100


def test_systemd_that_is_slow_to_answer_after_a_start_costs_no_job(jobs):
    job = add(jobs)
    jobs.systemd.answers = False
    jobs.tick()
    assert job["state"] == "running"  # nobody said that it ended
    jobs.systemd.answers = True
    again = jobs.restart()
    again.systemd.answers = False
    again.tick()
    again.systemd.answers = True
    again.tick()
    assert again.jobs[0]["state"] == "running" and len(again.systemd.started()) == 1


def test_a_job_that_crashed_says_so_and_can_run_again(jobs):
    job = add(jobs, restart="never", progress=20)
    jobs.systemd.ends(UNIT, "exit-code")
    jobs.tick()
    assert job["state"] == "failed" and job["message"] == "exit-code" and job["progress"] == 20
    jobs.action("j1", "resume")
    assert job["state"] == "running" and len(jobs.systemd.started()) == 2


def test_run_again_starts_a_finished_job_from_the_beginning_and_a_stopped_one_where_it_was(jobs):
    job = add(jobs)
    saved = [os.path.join(job["dir"], name) for name in ("tinystar.npz", "progress.json")]
    for path in saved:
        with open(path, "w") as f:
            f.write('{"progress": 60}')
    jobs.action("j1", "stop")
    jobs.action("j1", "resume")
    assert job["state"] == "running" and job["progress"] == 60 and all(map(os.path.exists, saved))
    jobs.systemd.ends(UNIT)
    jobs.tick()
    assert job["state"] == "finished" and job["progress"] == 100
    jobs.action("j1", "resume")
    assert job["state"] == "running" and job["progress"] == 0 and job["runtime"] < 5 and not any(map(os.path.exists, saved))


def test_throwing_a_job_away_ends_it_and_frees_the_card(jobs):
    job = add(jobs)
    jobs.action("j1", "delete")
    assert not jobs.jobs and not jobs.systemd.units and not os.path.exists(job["dir"])
    assert os.path.isdir(os.path.join(jobs.module.ROOT, "jobs"))


def test_the_time_a_job_ran_does_not_count_its_rests(jobs, monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(jobs.module.time, "monotonic", lambda: now[0])
    jobs.clock = now[0]
    job = add(jobs)
    for seconds, action in ((60, "pause"), (600, "resume"), (30, None)):
        now[0] += seconds
        jobs.action("j1", action) if action else jobs.tick()
    assert job["runtime"] == 90


def test_a_running_job_does_not_write_on_the_card_every_ten_seconds(jobs, monkeypatch):
    now, written = [1000.0], []
    monkeypatch.setattr(jobs.module.time, "monotonic", lambda: now[0])
    write = jobs.module.write_json
    monkeypatch.setattr(jobs.module, "write_json", lambda path, data: (written.append(os.path.basename(path)), write(path, data)))
    job = add(jobs)
    written.clear()
    for n in range(60):  # ten minutes
        now[0] += 10
        with open(os.path.join(job["dir"], "progress.json"), "w") as f:
            json.dump({"progress": n, "message": f"step {n}"}, f)
        jobs.tick()
    assert written.count("jobs.json") <= 2 and written.count("ai.json") == 60  # (ai.json is in the memory: the desk reads it)
    jobs.action("j1", "pause")
    assert written.count("jobs.json") >= 2 and read_back(jobs)["state"] == "paused"


def read_back(jobs):
    with open(jobs.module.JOBS_FILE) as f:
        return json.load(f)["jobs"][0]


def me(jobs, monkeypatch, home):
    """Somebody with the number 1000 and a home folder."""
    import pwd
    real = pwd.getpwuid
    monkeypatch.setattr(jobs.module.pwd, "getpwuid", lambda uid: type("User", (), dict(pw_dir=str(home), pw_gid=100, pw_name="maker")) if uid == 1000 else real(uid))


def test_your_own_program_runs_as_you_because_nobody_else_may_read_your_files(jobs, tmp_path, monkeypatch):
    home = tmp_path / "home"
    (home / "robot").mkdir(parents=True)
    me(jobs, monkeypatch, home)
    for name in ("train.py", "robot/arm.py", "my script.py"):
        (home / name).write_text("print(1)")
    for typed, folder in (("~/train.py", home), ("train.py", home), ("~/robot/arm.py", home / "robot"), (str(home / "my script.py"), home)):
        job = jobs.create({"template": "custom", "command": typed}, 1000)
        call = jobs.systemd.units[jobs.unit(job)]["args"]
        assert {"--uid=1000", "--gid=100", f"--working-directory={folder}"} <= set(call)
        words = call[call.index("--") + 1:]
        assert words[1] == "-lc" and words[3] == str(folder / os.path.basename(typed)) and words[4] == jobs.module.PYTHON
        out = subprocess.run(words, stdout=subprocess.PIPE, universal_newlines=True, env={"PATH": "/usr/bin:/bin", "HOME": str(home)}, timeout=30)
        assert out.stdout == "1\n" and out.returncode == 0  # it is a command that really works
    job = jobs.create({"template": "custom", "command": "python3 train.py --fast | tee log.txt"}, 1000)
    call = jobs.systemd.units[jobs.unit(job)]["args"]
    assert call[call.index("--") + 3:] == ["python3 train.py --fast | tee log.txt"] and f"--working-directory={home}" in call


def test_a_program_that_is_not_there_is_told_at_once(jobs, tmp_path, monkeypatch):
    me(jobs, monkeypatch, tmp_path)
    for spec in ({"template": "custom", "command": "~/nothing.py"}, {"template": "serve-model", "command": "/models/nothing.gguf"}):
        with pytest.raises(ValueError, match="There is no file"):
            jobs.create(spec, 1000)
    with pytest.raises(ValueError, match="Type the script"):
        jobs.create({"template": "custom", "command": " "}, 1000)
    assert not jobs.jobs and not os.listdir(os.path.join(jobs.module.ROOT, "jobs"))


def test_the_kits_do_not_run_as_you(jobs, tmp_path, monkeypatch):
    me(jobs, monkeypatch, tmp_path)
    job = jobs.create({"template": "train-tinystar", "steps": 500, "restart": "always"}, 1000)
    call = jobs.systemd.units[jobs.unit(job)]["args"]
    assert "--uid=starai" in call and job["restart"] == "on-failure"  # a training has an end
    assert call[call.index("--") + 1:] == [jobs.module.PYTHON, jobs.module.TRAINER, "--steps", "500", "--out", job["dir"]]


def test_an_update_of_the_system_does_not_lose_the_programs_of_a_job(jobs):
    """Every version of the system has its own folder. The one from the day a job was made is gone some updates later."""
    m = jobs.module
    old = "/nix/store/0c5x-python3-3.9.16-env/bin/python3"
    assert m.Jobs.command({"cmd": [old, "/nix/store/1b2c-jstarx-core-2.0.1/lib/jstarx_core/trainer.py", "--steps", "500"]}) == [m.PYTHON, m.TRAINER, "--steps", "500"]
    assert m.Jobs.command({"cmd": [old, "/home/storm/x.py"]}) == [m.PYTHON, "/home/storm/x.py"]
    job = jobs.create({"template": "train-tinystar"})
    assert not any(part.startswith("/nix/store") or part.endswith(".py") for part in job["cmd"])  # nothing of today's folder is written down


def test_only_you_and_root_may_talk_to_the_job_runner(jobs, monkeypatch):
    import struct
    m = jobs.module
    people = {1000: "maker", 1001: "guest"}
    monkeypatch.setattr(m.pwd, "getpwuid", lambda uid: type("User", (), {"pw_name": people[uid]}))
    monkeypatch.setattr(m.grp, "getgrnam", lambda name: type("Group", (), {"gr_gid": 500, "gr_mem": ["maker"]}))

    def caller(uid, gid=100):
        return m.who(type("Socket", (), {"getsockopt": lambda self, *a: struct.pack("3i", 1, uid, gid)})())
    assert caller(1000) == 1000 and caller(1001) is None and caller(1001, 500) == 1001 and caller(0) == 0


@pytest.mark.parametrize("said", ['{"progress": 250, "message": "x"}', '[1, 2]', '{"progress": "half"}', "", "null", "{"])
def test_whatever_your_program_writes_about_its_progress_the_runner_lives(jobs, said):
    job = add(jobs)
    with open(os.path.join(job["dir"], "progress.json"), "w") as f:
        f.write(said)
    jobs.tick()
    assert job["state"] == "running" and job["progress"] in (0, 100)


@pytest.mark.parametrize("tree", ["os", "os-22"])
def test_a_training_goes_on_where_it_was_and_a_finished_one_ends_well(tree, tmp_path):
    import numpy as np

    def train(steps):
        r = subprocess.run([sys.executable, os.path.join(ROOT, tree, "pkgs", "jstarx-core", "jstarx_core", "trainer.py"), "--steps", str(steps), "--out", str(tmp_path)],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, timeout=120, env=dict(os.environ, STARAI_PROGRESS=str(tmp_path / "progress.json")))
        assert r.returncode == 0, r.stdout
        return r.stdout, json.loads((tmp_path / "progress.json").read_text())
    def saved():
        with np.load(tmp_path / "tinystar.npz") as z:
            return {name: z[name] for name in z.files}
    said, far = train(120)
    assert "resuming" not in said and "TinyStar wrote" in said and far["progress"] == 100
    before = float(saved()["loss"])
    said, far = train(121)
    assert "resuming from step 120" in said and far["progress"] == 100 and "loss" in far["message"]
    assert saved()["step"] == 121 and .9 < float(saved()["loss"]) / before < 1  # the average goes on too, and it learned a little more
    for old in (False, True):  # old: a checkpoint from before version 3 does not know its loss
        if old:
            np.savez(tmp_path / "tinystar.npz", **{k: v for k, v in saved().items() if k != "loss"})
        for _ in range(2):  # nothing left to do
            said, far = train(121)
            assert "TinyStar wrote" in said and far["progress"] == 100


# ---------------------------------------------------------------- Spark's engine
def few_megabytes(command):
    """The limit for old talks. Without it llama-server keeps up to 8 GB of them: more than a Nano has."""
    return 0 <= int(command[command.index("--cache-ram") + 1]) <= 256 and "--no-webui" not in command


def test_spark_never_fills_the_memory_with_old_talks(core, monkeypatch, tmp_path):
    spark = core("spark")
    model = tmp_path / "small.gguf"
    model.write_bytes(b"GGUF")
    started = []

    class Stop(Exception):
        pass

    def popen(args, **kw):
        started.append(args)
        raise Stop
    monkeypatch.setattr(spark, "find_model", lambda: str(model))
    monkeypatch.setattr(spark.subprocess, "Popen", popen)
    with pytest.raises(Stop):
        spark.serve()
    command = started[0]
    assert few_megabytes(command) and command[command.index("--host") + 1] == "127.0.0.1"  # only for this computer


def test_an_ai_server_of_your_own_never_does_either(jobs, tmp_path):
    (tmp_path / "mine.gguf").write_bytes(b"GGUF")
    job = jobs.create({"template": "serve-model", "command": str(tmp_path / "mine.gguf")})
    assert job["cmd"][0] == "llama-server" and str(tmp_path / "mine.gguf") in job["cmd"] and few_megabytes(job["cmd"])


@pytest.fixture
def spark(core, tmp_path, monkeypatch):
    """Spark's service with a release on a web server of our own, which can lose the connection."""
    import http.server
    m = core("spark")
    (tmp_path / "run").mkdir(exist_ok=True)
    files, seen = {}, []

    class Web(http.server.BaseHTTPRequestHandler):
        cut = 0  # so many times the connection breaks in the middle
        ranges = True  # whether it can send the rest of a file

        def do_GET(self):
            data, start = files[self.path.strip("/")], 0
            if "Range" in self.headers and Web.ranges:
                start = int(self.headers["Range"].split("=")[1].rstrip("-"))
            seen.append((self.path.strip("/"), start))
            self.send_response(206 if start else 200)
            self.send_header("Content-Length", str(len(data) - start))
            self.end_headers()
            rest = data[start:]
            if Web.cut:
                Web.cut -= 1
                rest = rest[:len(rest) // 2]
            self.wfile.write(rest)

        def log_message(self, *a):
            pass
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Web)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    address = f"http://127.0.0.1:{server.server_port}/"
    monkeypatch.setattr(m, "resolve_assets", lambda url: [(n, address + n, len(d), hashlib.sha256(d).hexdigest()) for n, d in files.items()])
    monkeypatch.setattr(m, "_online", lambda: m.online)
    monkeypatch.setattr(m.time, "sleep", lambda s: None)
    monkeypatch.setattr(m, "run", lambda *a, **k: Done())
    m.online, m.files, m.seen, m.web = True, files, seen, Web
    yield m
    server.shutdown()
    server.server_close()


def finished(m, **state):
    """Wait until the download in the background is over; what does Spark say then?"""
    for _ in range(3000):
        if not m._at_work():
            break
        threading.Event().wait(.01)
    st = m.current_status()
    assert {k: st.get(k) for k in state} == state, st
    return st


def test_a_model_from_a_stick_arrives_whole_or_not_at_all(spark, monkeypatch, tmp_path):
    stick, copy, folder = tmp_path / "stick" / "spark-1.gguf", spark.shutil.copyfile, spark.MODELS
    stick.parent.mkdir()
    stick.write_bytes(b"GGUF" * 500)
    os.makedirs(folder, exist_ok=True)
    there = lambda: [n for n in os.listdir(folder) if n != ".busy.lock"]

    def pulled_out(src, dst):
        with open(dst, "wb") as f:
            f.write(b"GGUF")
        raise OSError(5, "Input/output error")
    monkeypatch.setattr(spark.shutil, "copyfile", pulled_out)
    with pytest.raises(OSError):
        spark.import_file(str(stick))
    assert there() == [] and spark.find_model() is None and not spark._at_work()
    monkeypatch.setattr(spark.shutil, "copyfile", copy)
    spark.import_file(str(stick))
    assert there() == ["spark-1.gguf"] and spark.current_status()["state"] == "installed"
    monkeypatch.setattr(spark.shutil, "copyfile", pulled_out)
    spark.import_file(os.path.join(folder, "spark-1.gguf"))  # the one that is there already is not copied onto itself
    with open(os.path.join(folder, "spark-1.gguf"), "rb") as f:
        assert f.read() == b"GGUF" * 500
    with pytest.raises(ValueError):
        spark.import_file(str(tmp_path / "not there.gguf"))


def test_a_tokenizer_that_is_added_to_the_release_later_is_noticed(spark, monkeypatch):
    """The model was there first, without its tokenizer. Spark stayed stuck then, even after the file was uploaded."""
    from importlib import import_module
    made, tried = [], []

    def convert(ck, folder, log):
        tried.append(ck)
        if not os.path.exists(os.path.join(folder, "tokenizer.json")):
            return {"state": "needs-tokenizer", "message": "One file is missing"}
        made.append(ck)
        gguf = os.path.join(folder, "spark-1-q8_0.gguf")
        with open(gguf, "w") as f:
            f.write("GGUF")
        return {"state": "ok", "gguf": gguf}
    monkeypatch.setattr(import_module("jstarx_core.spark_convert"), "convert", convert)
    spark.files["sft_best.pt"] = b"m" * 3000
    last = spark._auto_setup(0)
    finished(spark, state="needs-tokenizer", message="One file is missing")
    assert last > 0 and spark.seen == [("sft_best.pt", 0)]
    assert spark._auto_setup(last) == last  # not before an hour is over
    spark._auto_setup(0)
    finished(spark, state="needs-tokenizer")
    assert len(spark.seen) == len(tried) == 1  # nothing new: nothing is downloaded, and the big file is not read again for nothing
    with pytest.raises(RuntimeError, match="no new file"):  # and "Look again" says so
        spark.download("")
    spark.files["tokenizer.json"] = b"{}"
    spark.online = False
    assert spark._auto_setup(0) == 0  # try again soon
    spark.online = True
    spark._auto_setup(0)
    st = finished(spark, state="installed", model="spark-1-q8_0.gguf")
    assert spark.seen == [("sft_best.pt", 0), ("tokenizer.json", 0)] and len(made) == 1, st


def test_a_broken_connection_does_not_start_the_download_from_the_beginning(spark):
    data = bytes(range(256)) * 40000  # 10 MB
    spark.files["spark.gguf"] = data
    spark.web.cut = 3
    spark.download("")
    finished(spark, state="installed")
    starts = [start for _, start in spark.seen]
    assert len(starts) == 4 and starts == sorted(starts) and starts[-1] > len(data) // 2
    with open(os.path.join(spark.MODELS, "spark.gguf"), "rb") as f:
        assert f.read() == data


def test_a_server_that_cannot_send_the_rest_starts_again(spark):
    data = bytes(range(256)) * 40000
    spark.files["spark.gguf"], spark.web.cut, spark.web.ranges = data, 1, False
    spark.download("")
    finished(spark, state="installed")
    with open(os.path.join(spark.MODELS, "spark.gguf"), "rb") as f:
        assert f.read() == data and [start for _, start in spark.seen] == [0, 0]


def test_a_download_that_was_ended_goes_on_next_time(spark):
    data = b"0123456789" * 1000
    spark.files["spark.gguf"] = data
    os.makedirs(spark.MODELS)
    for have, start in ((data[:4000], 4000), (b"x" * 20000, 0)):  # (an old part of another file is not used)
        with open(os.path.join(spark.MODELS, "spark.gguf.part"), "wb") as f:
            f.write(have)
        spark.seen.clear()
        spark.download("")
        finished(spark, state="installed")
        assert spark.seen == [("spark.gguf", start)]
        os.remove(os.path.join(spark.MODELS, "spark.gguf"))
    with open(os.path.join(spark.MODELS, "spark.gguf.part"), "wb") as f:
        f.write(b"wrong" * 1000)
    spark.download("")
    assert "damaged" in finished(spark, state="error")["message"]
    assert not os.listdir(spark.MODELS) or set(os.listdir(spark.MODELS)) <= {".busy.lock"}  # and it does not stay that way
    spark.download("")
    finished(spark, state="installed")


def test_a_server_that_says_no_is_not_asked_forty_times(spark, monkeypatch):
    spark.files["spark.gguf"] = b"12"
    asked = []

    def no(req, timeout):
        asked.append(req)
        raise urllib.error.HTTPError("http://x", 404, "Not Found", {}, None)
    monkeypatch.setattr(spark.urllib.request, "urlopen", no)
    spark.download("")
    finished(spark, state="error")
    assert len(asked) == 1


def test_a_download_that_was_killed_does_not_keep_spark_busy_for_ever(spark, monkeypatch):
    """Its last words say "downloading", but nobody is working on it any more."""
    spark.status("spark", state="downloading", progress=12, message="Downloading sft_best.pt")
    assert not spark._at_work()
    steps = []

    class Enough(Exception):
        pass

    def auto(last):
        steps.append(spark.current_status()["state"])
        raise Enough
    monkeypatch.setattr(spark, "_auto_setup", auto)
    with pytest.raises(Enough):
        spark.serve()
    assert steps == ["none"]


def test_too_little_space_is_told_before_the_download(spark, monkeypatch):
    spark.files.update({"sft_best.pt": b"m" * 1000, "tokenizer.json": b"{}"})
    free = {"n": 2000}
    monkeypatch.setattr(spark.shutil, "disk_usage", lambda p: type("Disk", (), {"free": free["n"]}))
    with pytest.raises(RuntimeError, match="Not enough free space"):
        spark._download_all(spark.resolve_assets(""))
    assert not spark.seen
    free["n"] = 2300
    spark._download_all(spark.resolve_assets(""))
    free["n"] = 1300  # the big file is here now: only the small one counts, and the room for converting
    os.remove(os.path.join(spark.MODELS, "tokenizer.json"))
    spark._download_all(spark.resolve_assets(""))
    assert [name for name, _ in spark.seen] == ["sft_best.pt", "tokenizer.json", "tokenizer.json"]


@pytest.mark.parametrize("tree", ["os", "os-22"])
def test_spark_says_when_it_is_stopped_or_has_crashed(tree, tmp_path):
    """Both used to look like "ready" or "waking up" for ever."""
    (tmp_path / "models").mkdir()
    (tmp_path / "models" / "small.gguf").write_bytes(b"GGUF")
    (tmp_path / "bin").mkdir()
    engine = tmp_path / "bin" / "llama-server"
    code = "import sys; sys.path.insert(0, sys.argv[1]); from jstarx_core import spark; spark.serve()"
    env = dict(os.environ, SPARK_ROOT=str(tmp_path), JSTARX_RUN=str(tmp_path / "run"), PATH=f"{tmp_path}/bin:" + os.environ["PATH"], PYTHONDONTWRITEBYTECODE="1")

    def says():
        try:
            return json.loads((tmp_path / "run" / "spark.json").read_text())
        except (OSError, ValueError):
            return {}

    def start(script):
        engine.write_text("#!/bin/sh\n" + script)
        engine.chmod(0o755)
        return subprocess.Popen([sys.executable, "-c", code, os.path.join(ROOT, tree, "pkgs", "jstarx-core")], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    p = start("touch started; exec sleep 60\n".replace("started", str(tmp_path / "started")))
    for _ in range(1000):
        if (tmp_path / "started").exists():
            break
        threading.Event().wait(.02)
    assert says()["state"] == "starting"
    p.terminate()
    assert p.wait(20) == 0 and says()["state"] == "stopped" and says()["model"] == "small.gguf"
    p = start("kill -9 $$\n")
    assert p.wait(20) != 0 and says()["state"] == "error" and "not enough memory" in says()["message"]


def services(text):
    found = {}
    for match in re.finditer(r"\n  systemd\.services\.([\w-]+) = \{\n(.*?)\n  \};", text, re.S):
        found[match.group(1)] = match.group(2)
    return found


@pytest.mark.parametrize("tree, engine", [("os", "llama-cpp"), ("os-22", "sparkEngine")])
def test_every_service_that_runs_the_engine_can_find_it(tree, engine):
    s = services(read(tree, "modules", "jstarx.nix"))
    for name in ("starxd", "starai", "spark"):  # one makes the model smaller, one runs AI servers, one answers
        path = re.search(r"path = with pkgs; \[([^]]*)\]", s[name]).group(1)
        assert engine in path.split(), name


@pytest.mark.parametrize("tree", ["os", "os-22"])
def test_an_install_from_the_store_needs_only_its_own_parts(tree):
    """Nix read and copied the whole list of programs at every install, a minute on an SD card, unless its folder is called
    "source". And it asked GitHub for a list of other lists, and gave up without an answer."""
    assert 'name = "source";' in read(tree, "nixpkgs.nix")
    module = read(tree, "modules", "jstarx.nix")
    registry = re.search(r"flake-registry = pkgs\.writeText \"[^\"]+\" ''(.*?)'';", module).group(1)
    assert json.loads(registry) == {"flakes": [], "version": 2}
    assert 'nixpkgs.to = { type = "path"; path = nixpkgsSrc; }' in module
    assert "trusted-users" not in module  # that would be root without a password


def test_the_board_gets_the_engine_it_cannot_take_from_nixpkgs():
    main, module = read("default-22.nix"), read("os-22", "modules", "jstarx.nix")
    assert re.search(r"sparkEngine = .*callPackage \./os-22/llama", main) and "wifiModules sparkEngine" in re.sub(r"[;,]?\s+", " ", main)
    assert not re.search(r"\bllama-cpp\b", re.sub(r"#.*", "", module))  # nixpkgs 22.05 does not have it: the image could not be built
    recipe = read("os-22", "llama", "default.nix")
    assert {"llama-server", "llama-quantize", "llama-tokenize"} <= set(re.findall(r"llama-[a-z]+", recipe))
    assert '"-DGGML_NATIVE=OFF"' in recipe  # built on a PC, for the Jetson
    assert os.path.exists(os.path.join(ROOT, "os-22", "llama", "gcc9.patch"))


# ---------------------------------------------------------------- updates
@pytest.mark.parametrize("name", ["updater", "sysupdate"])
@pytest.mark.parametrize("error, state, words", [
    (urllib.error.URLError(OSError(-3, "Temporary failure in name resolution")), "offline", "no internet"),
    (TimeoutError("timed out"), "offline", "no internet"), (ConnectionResetError("reset"), "offline", "no internet"),
    (urllib.error.HTTPError("http://x", 403, "rate limit exceeded", {}, None), "error", "error 403"),
    (urllib.error.URLError(ssl.SSLCertVerificationError("certificate is not yet valid")), "error", "certificate"),
    (ValueError("not JSON"), "error", "not JSON")])
def test_no_internet_is_not_a_fault(core, monkeypatch, tmp_path, name, error, state, words):
    """A Jetson without internet showed a red light and a line of Python on the desk."""
    (tmp_path / "state").mkdir()
    m = core(name)

    def fail(*a, **k):
        raise error
    monkeypatch.setattr(m.urllib.request, "urlopen", fail)
    said = m.check()
    assert said["state"] == state and words in said["message"]
    with open(tmp_path / "run" / {"updater": "update.json", "sysupdate": "sysupdate.json"}[name]) as f:
        assert json.load(f)["state"] == state
    if state == "offline":
        assert "Error" not in said["message"] and "Errno" not in said["message"]


def test_a_lost_connection_is_no_failed_update(core, monkeypatch, tmp_path):
    (tmp_path / "state").mkdir()
    updater = core("updater")
    for error, told in ((ConnectionResetError("reset"), 0), (RuntimeError("no JStarx layer found in that branch"), 1)):
        def fail(*a, _e=error):
            raise _e
        monkeypatch.setattr(updater, "_download", fail)
        updater.apply()
        assert len(core("layers").state()["history"]) == told


def test_one_at_a_time_also_between_programs(core, tmp_path):
    common = core("common")
    with common.only_one("x", "it is busy"):
        with pytest.raises(common.Busy, match="it is busy"):
            with common.only_one("x", "it is busy"):
                raise AssertionError("two at once")
        with common.only_one("y", "another one"):  # something else may run
            pass
    with pytest.raises(ZeroDivisionError):
        with common.only_one("x", "it is busy"):
            1 / 0
    with common.only_one("x", "it is busy"):  # an error lets go of it
        pass


def test_on_the_board_only_the_whole_system_is_updated(core, monkeypatch):
    """JStarx comes along inside the system there. A second copy from GitHub would never be used, only downloaded."""
    updater = core("updater")
    asked = []
    for name in ("check", "apply"):
        monkeypatch.setattr(updater, name, lambda *a, _n=name, **k: asked.append(_n) or {"state": "up-to-date"})
    monkeypatch.setattr(core("sysupdate"), "auto", lambda: asked.append("system") or {"state": "up-to-date"})
    monkeypatch.setenv("JSTARX_PLATFORM", "nixos")
    monkeypatch.setenv("JSTARX_LAYER_FIXED", "1")
    updater.auto()
    assert asked == ["system"]
    asked.clear()
    monkeypatch.delenv("JSTARX_LAYER_FIXED")
    updater.auto()
    assert "system" in asked and "check" in asked


def test_the_board_shows_the_desk_that_came_with_its_system():
    module = read("os-22", "modules", "jstarx.nix")
    assert "export JSTARX_LAYER_FIXED=1 JSTARX_LAYER=${layer}" in module
    s = services(module)
    assert 'JSTARX_LAYER_FIXED = "1"' in s["starxd"] and 'JSTARX_LAYER_FIXED = "1"' in s["jstarx-update"]


def test_only_a_desk_that_appeared_makes_a_version_the_good_one():
    """A timer that says "fine" after 90 seconds would also keep a version whose desk never came."""
    module = read("os-22", "modules", "jstarx.nix") + read("os-22", "modules", "bootscreen.nix") + read("os-22", "modules", "image.nix")
    assert "jstarx-board-ok" not in module
    assert "session_healthy" in read("layer", "starx", "shell.py")
    assert "board.mark_ok()" in read("os-22", "pkgs", "jstarx-core", "jstarx_core", "starxd.py")


def test_the_boards_kernel_accepts_every_setting():
    """Linux 4.9 refuses a swappiness over 100, and then keeps its own 60."""
    value = int(re.search(r'"vm\.swappiness" = (\d+)', read("os-22", "modules", "jstarx.nix")).group(1))
    assert 60 < value <= 100


def test_a_crash_does_not_keep_the_desk_away_for_a_minute():
    """systemd reads and packs the whole memory of a program that crashed, and only then the program is gone. In the emulated
    board the desk was back after 88 seconds instead of 31, and three crashes were not "in a row" any more."""
    with open(os.path.join(ROOT, "os-22", "modules", "jstarx.nix")) as board, open(os.path.join(ROOT, "os", "modules", "jstarx.nix")) as other:
        assert 'systemd.coredump.extraConfig = "Storage=none\\nProcessSizeMax=0";' in board.read()
        assert 'systemd.coredump.settings.Coredump = { Storage = "none"; ProcessSizeMax = 0; };' in other.read()


def test_the_watchdog_that_the_repair_page_promises_is_on():
    for tree in ("os", "os-22"):
        assert "RuntimeWatchdogSec=30s" in read(tree, "modules", "jstarx.nix") or 'RuntimeWatchdogSec = "30s"' in read(tree, "modules", "jstarx.nix"), tree


def test_a_program_that_hangs_does_not_hold_up_a_restart_for_long():
    """In the emulated board, lightdm hung in one of some twenty restarts, and systemd waited 90 seconds for it."""
    assert "DefaultTimeoutStopSec=20s" in read("os-22", "modules", "jstarx.nix")
    assert 'DefaultTimeoutStopSec = "20s"' in read("os", "modules", "jstarx.nix")
    for tree in ("os", "os-22"):  # a training that is stopped writes down how far it is
        assert '"TimeoutStopSec=30"' in read(tree, "pkgs", "jstarx-core", "jstarx_core", "starai.py")


# ---------------------------------------------------------------- repair
# What Nix 2.8.1 says with -v (tried with a file system that refuses to read two files)
VERIFY = """reading the Nix store...
checking path existence...
path '/nix/store/dddddddddddddddddddddddddddddddd-gone-1.0' disappeared, but it still has valid referrers!
checking link hashes...
checking contents of '0xiwvra4960535rbq7vd3mnz9gcl4kiw9y2rcfv3c2cm91yzdxcb'
link '/nix/store/.links/0xiwvra4960535rbq7vd3mnz9gcl4kiw9y2rcfv3c2cm91yzdxcb' was modified! expected hash '0xiw', got '1wph'
checking store hashes...
checking contents of '/nix/store/n50izjd3krajcqr7jkyi6spafysmmijz-scrot-1.7'
path '/nix/store/n50izjd3krajcqr7jkyi6spafysmmijz-scrot-1.7' was modified! expected hash 'sha256:03lf', got 'sha256:1v3v'
checking contents of '/nix/store/yrhfk8ssv2q2j9ffmfkg9awd20s9v8wa-jstarx-layer'
path '/nix/store/yrhfk8ssv2q2j9ffmfkg9awd20s9v8wa-jstarx-layer' was modified! expected hash 'sha256:0lid', got 'sha256:1jlk'
checking contents of '/nix/store/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa-worn'
error: reading from file: Input/output error
checking contents of '/nix/store/bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb-fine'
warning: not all store errors were fixed
"""
# The same when the unreadable file has a second name in .links: then nothing else is looked at
STOPPED = """reading the Nix store...
checking path existence...
checking link hashes...
checking contents of '0y1v6w3qm2ns7mj4i8hgrnlpr895b6zs64kkg80by7pk527x80d7'
checking contents of '07hihh1pfw9p4vsvf3hlldfk7ph7wgr5vgks63l868f6v3ky1d90'
error: reading from file: Input/output error
"""
GONE, SCROT, DESK, WORN = ("/nix/store/dddddddddddddddddddddddddddddddd-gone-1.0", "/nix/store/n50izjd3krajcqr7jkyi6spafysmmijz-scrot-1.7",
                           "/nix/store/yrhfk8ssv2q2j9ffmfkg9awd20s9v8wa-jstarx-layer", "/nix/store/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa-worn")


class Mender:
    """repair.py with a stand-in for Nix and for the internet."""
    def __init__(self, core, tmp_path, monkeypatch):
        self.repair, self.layers, self.ran, self.verify, self.have = core("repair"), core("layers"), [], VERIFY, (GONE, SCROT, DESK, WORN)
        self.online, self.roots, self.taken = True, {}, []
        sysupdate = core("sysupdate")

        @contextlib.contextmanager
        def fresh_parts(parts):
            if not self.online:
                raise OSError("no connection")
            self.ran.append(("fetch", list(parts)))
            yield "/folder"
        monkeypatch.setattr(sysupdate, "fresh_parts", fresh_parts)
        monkeypatch.setattr(self.repair, "run", self.run)
        monkeypatch.setattr(self.repair, "check_units", lambda fixed, problems: None)
        monkeypatch.setattr(self.repair, "check_layer", lambda fixed, problems: None)

    def run(self, args, timeout=0):
        if args[:2] == ["nix-store", "--verify"]:
            assert "--repair" not in args  # Nix would throw a damaged part away before it knows whether there is a new one
            said = self.verify.pop(0) if isinstance(self.verify, list) else self.verify
            if "-v" not in args:  # then Nix does not name what it is about to read
                said = "".join(line for line in said.splitlines(True) if not line.startswith("checking contents of"))
            return Done(returncode=1 if said else 0, stderr=said)
        if args[0] == "unshare":
            self.taken.extend(args[6:])
            return Done()
        if args[:3] == ["nix-store", "--query", "--roots"]:
            return self.roots.get(args[3], Done(stdout="/run/current-system -> /nix/store/now\n"))
        assert args[:2] == ["nix-store", "--repair-path"]
        assert args[args.index("file:///folder") - 1] == "substituters"  # only what is on the card already, or a lost connection leaves a hole
        assert args[args.index("max-jobs") + 1] == "0"  # never try to build it on the Jetson
        assert args[args.index("auto-optimise-store") + 1] == "false"  # an unreadable file in .links would end the repair
        self.ran.append(("replace", args[2]))
        return Done(returncode=0 if args[2] in self.have else 1, stderr="error: cannot repair path")


@pytest.fixture
def mender(core, tmp_path, monkeypatch):
    return Mender(core, tmp_path, monkeypatch)


def test_the_deep_check_replaces_every_damaged_part(mender):
    rep = mender.repair.deep()
    assert mender.taken == ["0xiwvra4960535rbq7vd3mnz9gcl4kiw9y2rcfv3c2cm91yzdxcb"]  # or else the next version gets that file too
    assert mender.ran == [("fetch", [GONE, SCROT, DESK, WORN])] + [("replace", part) for part in (GONE, SCROT, DESK, WORN)]
    assert rep["state"] == "healthy" and len(rep["fixed"]) == 4 and not rep["problems"]
    assert "scrot-1.7" in rep["fixed"][1] and "the desk" in rep["fixed"][2] and "jstarx-layer" not in str(rep)


def test_the_deep_check_does_not_say_that_all_is_well_when_it_is_not(mender, monkeypatch):
    mender.have = (SCROT,)
    rep = mender.repair.deep()
    assert rep["state"] == "problems" and len(rep["fixed"]) == 1 and "gone-1.0, the desk, worn" in rep["problems"][0]
    mender.online, mender.ran = False, []
    rep = mender.repair.deep()
    assert rep["state"] == "problems" and not rep["fixed"] and "internet" in rep["problems"][0]
    assert mender.ran == []  # nothing was thrown away
    monkeypatch.setattr(mender.repair, "unreadable_links", lambda: [])
    mender.verify = "error: cannot open the database\n"
    rep = mender.repair.deep()
    assert rep["state"] == "problems" and "cannot open the database" in rep["problems"][0]
    # Nix was stopped half-way (no memory left): what comes after the first damaged part was never looked at
    mender.online, mender.have, mender.verify = True, (SCROT,), VERIFY[:VERIFY.index("checking contents of '" + DESK)].replace("disappeared, but", "is")
    rep = mender.repair.deep()
    assert len(rep["fixed"]) == 1 and rep["problems"] == ["The system file check could not read everything: it was stopped"]


def test_a_file_that_cannot_be_read_is_never_passed_over(mender, monkeypatch):
    """Nix does not name it. The name of the part is in the line before; without one, the person has to hear of it, also when
    the only damage that has a name is in an old version."""
    lines, finished = mender.repair.read_system()
    assert [line for line in lines if line.startswith("error:")] == [f"error: reading from file: Input/output error ('{WORN}')"]
    assert finished and len(lines) == 6  # and not the thousands of lines that say nothing
    mender.verify = VERIFY.replace(f"checking contents of '{WORN}'\n", "checking contents of 'something else'\n")
    mender.have, mender.roots = (), {part: Done() for part in (GONE, SCROT, DESK)}  # nothing needs those
    rep = mender.repair.deep()
    assert rep["problems"] == ["The system file check could not read everything: error: reading from file: Input/output error"]


def test_an_unreadable_second_name_does_not_end_the_check(mender, monkeypatch, tmp_path):
    """Files that several parts share have a second name in .links. One that could not be read ended Nix's whole check, and
    nothing was ever repaired."""
    links = tmp_path / "store" / ".links"
    links.mkdir(parents=True)
    for name in ("good1", "worn1", "good2", "worn2"):
        (links / name).write_bytes(name.encode() * 400000)  # bigger than one look
    (links / "link").symlink_to("../lib/gone.so")  # Nix keeps those there too, and from here they point anywhere
    (links / "link2").symlink_to(tmp_path)
    monkeypatch.setattr(mender.repair, "LINKS", f"{links}/")
    monkeypatch.setattr(mender.repair, "STORE", f"{links.parent}/")
    real, nix = open, mender.run

    class Worn:
        def __init__(self, f):
            self.f, self.looks = f, 0

        def __enter__(self):
            return self

        def __exit__(self, *_):
            self.f.close()

        def read(self, n):
            self.looks += 1
            if self.looks == 2:  # the bad spot is not at the beginning
                raise OSError(5, "Input/output error")
            return self.f.read(n)
    monkeypatch.setattr(mender.repair, "open", lambda path, *a: Worn(real(path, *a)) if "worn" in str(path) else real(path, *a), raising=False)

    def run(args, timeout=0):
        if args[0] != "unshare":
            return nix(args, timeout)
        assert args[1:4] == ["--mount", "sh", "-c"]  # the protection of the store stays for everybody else
        nix(args)
        return subprocess.run(args[2:], stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
    monkeypatch.setattr(mender.repair, "run", run)
    mender.verify = [STOPPED, VERIFY]
    rep = mender.repair.deep()
    assert sorted(mender.taken[:2]) == ["worn1", "worn2"] and sorted(os.listdir(links)) == ["good1", "good2", "link", "link2"]
    assert mender.verify == [] and len(rep["fixed"]) == 4 and rep["state"] == "healthy"
    # it can only be done once: should the check stop again, that is said
    (links / "worn3").write_bytes(b"x" * 3000000)
    mender.verify = [STOPPED, STOPPED]
    rep = mender.repair.deep()
    assert rep["state"] == "problems" and "Input/output error" in rep["problems"][0] and mender.verify == []
    # nothing in .links is broken: no second look at the whole card
    mender.verify = [STOPPED]
    assert mender.repair.deep()["state"] == "problems"


def test_damage_in_an_older_version_that_never_starts_is_no_problem(mender, core, tmp_path, monkeypatch):
    """Tried in an emulated board: the version of before shared a damaged file, GitHub no longer had it, and the page said that
    the desk is damaged, while the desk was fine."""
    monkeypatch.setattr(core("board"), "BOOT", str(tmp_path))
    monkeypatch.setattr(core("boot"), "BOOT_DIR", str(tmp_path))
    monkeypatch.setattr(mender.repair, "SYSTEM", str(tmp_path / "system"))
    for number in (1, 2):
        (tmp_path / f"sys{number}").mkdir()
        (tmp_path / f"system-{number}-link").symlink_to(tmp_path / f"sys{number}")
    (tmp_path / "system").symlink_to("system-2-link")
    older, newest = (f"{tmp_path}/system-{number}-link -> {tmp_path}/sys{number}\n" for number in (1, 2))

    def deep(desk, returncode=0):
        """The deep check finds four damaged parts. Only the desk is used by something else than the older version."""
        mender.ran, mender.have = [], ()
        mender.roots = {part: Done(stdout=older) for part in (SCROT, WORN)}
        mender.roots.update({GONE: Done(), DESK: Done(stdout=desk, returncode=returncode)})  # nothing at all needs the first
        rep = mender.repair.deep()
        assert rep["state"] == ("problems" if mender.ran else "healthy") and not rep["fixed"]
        return [part for kind, part in mender.ran if kind == "replace"]
    assert deep(older) == [] and mender.ran == []  # and no download either
    assert deep(newest) == [DESK]
    assert deep(older + "/home/maker/.nix-profile -> /nix/store/apps\n") == [DESK]  # an app from the store has it too
    assert deep("", returncode=1) == [DESK]  # not sure: then it counts
    for name, text in (("good", f"{tmp_path}/sys1"), ("next", f"{tmp_path}/sys1"), ("known-good", "1")):
        (tmp_path / name).write_text(text + "\n")  # the board (and the 26.05 image) can go back to the older one by itself
        assert deep(older) == [SCROT, DESK, WORN], name
        (tmp_path / name).unlink()
    assert deep(older) == []


def test_the_deep_check_of_a_healthy_system(mender):
    mender.verify = ""
    rep = mender.repair.deep()
    assert rep["state"] == "healthy" and rep["fixed"] == rep["problems"] == [] and mender.ran == []


@pytest.fixture
def desk(core, tmp_path, monkeypatch):
    """A small desk that came with the system, with one damaged file."""
    factory = tmp_path / "factory"
    factory.mkdir()
    (factory / "a.js").write_text("good")
    (factory / "layer.json").write_text('{"version": "3.0.0"}')
    layers = core("layers")
    good = {name: layers.sha256_file(str(factory / name)) for name in ("a.js", "layer.json")}
    (factory / "MANIFEST.json").write_text(json.dumps({"version": "3.0.0", "files": good}))
    (factory / "a.js").write_text("broken")
    monkeypatch.setattr(core("repair"), "check_units", lambda fixed, problems: None)
    return factory


def test_check_now_gets_a_new_copy_when_the_card_has_none(core, desk, monkeypatch):
    repair, starxd = core("repair"), core("starxd")
    monkeypatch.setattr(repair, "STORE", str(desk.parent) + "/")
    asked = []

    def fetch_again(parts, fixed, problems):
        asked.extend(parts)
        (desk / "a.js").write_text("good")
        fixed.append("Got a new copy")
    assert repair.quick()["problems"] == ["1 file of JStarx is damaged"]
    monkeypatch.setattr(repair, "fetch_again", fetch_again)
    rep = starxd.OPS["repair_run"](mode="quick")
    assert rep["state"] == "healthy" and rep["fixed"] == ["Got a new copy"] and len(asked) == 1
    rep = starxd.OPS["repair_run"](mode="quick")
    assert rep["state"] == "healthy" and rep["fixed"] == [] and len(asked) == 1  # all is well: nothing to download
    assert repair.mend() is None and len(asked) == 1  # the update timer asks every 6 hours, and our files are 100 MB


def test_the_update_timer_mends_the_desk(core, desk, monkeypatch):
    repair, updater, sysupdate = core("repair"), core("updater"), core("sysupdate")
    done = []
    monkeypatch.setenv("JSTARX_LAYER_FIXED", "1")
    monkeypatch.setattr(repair, "mend", lambda: done.append("mend") or 1 / 0)  # and trouble there does not stop the update
    monkeypatch.setattr(sysupdate, "auto", lambda: done.append("update") or {"state": "current"})
    assert updater.auto()["system"] == {"state": "current"} and done == ["mend", "update"]


def test_only_a_desk_from_the_system_can_be_mended(core, desk):
    """JetPack has no such parts: there the installer brings the files."""
    assert core("repair").mend() is None


def test_reset_says_when_the_desk_is_still_damaged(core, desk):
    rep = core("repair").factory()
    assert rep["state"] == "problems" and rep["problems"] == ["1 file of JStarx is damaged"]


def test_a_file_that_cannot_be_read_counts_as_damaged(core, desk, monkeypatch):
    layers = core("layers")
    real = layers.sha256_file

    def worn_out(path):
        if path.endswith("a.js"):
            raise OSError(5, "Input/output error")
        return real(path)
    monkeypatch.setattr(layers, "sha256_file", worn_out)
    assert layers.verify(str(desk)) == (False, [("a.js", "damaged")])


def test_the_desk_of_the_system_changes_with_the_system(core, desk, tmp_path, monkeypatch):
    """The link still pointed at the desk of the version before, which then came back after a crash."""
    layers = core("layers")
    assert layers.ensure_initialized() == "factory"
    newer = tmp_path / "newer"
    newer.mkdir()
    monkeypatch.setattr(layers, "FACTORY", str(newer))
    assert layers.ensure_initialized() == "factory"
    assert os.path.realpath(layers.CURRENT) == str(newer)


def test_the_board_never_leaves_the_desk_that_came_with_its_system():
    for tree in ("os", "os-22"):
        text = read(tree, "pkgs", "jstarx-core", "bin", "starx-shell-supervisor")
        assert re.search(r'if \[ -z "\$JSTARX_LAYER_FIXED" \] && .*"\$NEW"', text)


# ---------------------------------------------------------------- the name of the computer, and the boot screen
@pytest.fixture
def helper(core, tmp_path, monkeypatch):
    """starxd with its own /etc."""
    etc = tmp_path / "etc"
    etc.mkdir()
    monkeypatch.setenv("JSTARX_ETC", str(etc))
    return core("starxd")


@pytest.mark.parametrize("wish, name", [("Robo", "Robo"), ("  my robot!! ", "my-robot"), ("K\u00e4fer 2", "Kafer-2"), ("Lena's Jetson", "Lenas-Jetson"), ("-a-", "a"),
                                        ("a" * 39 + " b", "a" * 39), ("x" * 60, "x" * 40)])
def test_a_name_for_the_computer(helper, wish, name, tmp_path, monkeypatch):
    monkeypatch.setenv("JSTARX_PLATFORM", "nixos")
    assert helper.OPS["system_set"](key="hostname", value=wish) == {"hostname": name}
    assert (tmp_path / "state" / "hostname").read_text() == name + "\n"
    assert os.listdir(tmp_path / "etc") == []  # NixOS writes its own files there: see the next test but one


@pytest.mark.parametrize("wish", ["", " ", "!!!", "\u673a\u5668\u4eba"])
def test_a_name_needs_letters(helper, wish, tmp_path):
    with pytest.raises(ValueError, match="letters"):
        helper.OPS["system_set"](key="hostname", value=wish)
    assert not (tmp_path / "state" / "hostname").exists()


def test_the_name_on_jetpack(helper, tmp_path, monkeypatch):
    monkeypatch.setenv("JSTARX_PLATFORM", "jetpack")
    (tmp_path / "etc" / "hostname").write_text("nano\n")
    (tmp_path / "etc" / "hosts").write_text("127.0.0.1\tlocalhost\n127.0.1.1\tnano\n10.0.0.1 nano\n")
    helper.OPS["system_set"](key="hostname", value="Robo")
    assert (tmp_path / "etc" / "hostname").read_text() == "Robo\n"
    assert (tmp_path / "etc" / "hosts").read_text() == "127.0.0.1\tlocalhost\n127.0.1.1\tRobo\n10.0.0.1 nano\n"
    assert sorted(os.listdir(tmp_path / "etc")) == ["hostname", "hosts"]


@pytest.mark.parametrize("tree", ["os", "os-22"])
def test_the_sd_card_systems_take_the_name_at_the_start(tree, tmp_path):
    """Their start step, run here in folders of its own. NixOS has just put its own name there, as a link."""
    module = read(tree, "modules", "jstarx.nix")
    step = re.search(r"activationScripts\.jstarx-name = lib\.stringAfter \[ \"etc\" \] ''\n(.*?)'';", module, re.S).group(1)
    assert "exit" not in step  # that would end the whole start
    assert re.search(r'services\.avahi = \{[^;]*;\s*hostName = "";', module)  # Avahi asks the system
    (tmp_path / "static").write_text("jstarx\n")
    script = step.replace("/var/lib/jstarx/hostname", str(tmp_path / "picked")).replace("/etc/hostname", str(tmp_path / "hostname"))
    for picked, name in ((None, "jstarx"), ("Robo", "Robo"), ("", "jstarx"), ("a; reboot", "jstarx"), ("two\nlines", "two")):
        if picked is not None:
            (tmp_path / "picked").write_text(picked + "\n")
        if os.path.lexists(tmp_path / "hostname"):
            os.remove(tmp_path / "hostname")
        os.symlink(tmp_path / "static", tmp_path / "hostname")
        subprocess.run(["sh", "-euc", script], check=True)
        assert (tmp_path / "hostname").read_text() == name + "\n", picked
        assert (tmp_path / "static").read_text() == "jstarx\n"


def test_the_switch_of_the_boot_screen(helper, tmp_path):
    with pytest.raises(RuntimeError, match="cannot switch"):  # this system has no such boot screen
        helper.OPS["system_set"](key="boot_screen", value=False)
    note = tmp_path / "state" / "boot-screen"
    note.parent.mkdir(exist_ok=True)
    note.write_text("works\n")
    assert helper.OPS["system_set"](key="boot_screen", value=False) == {"boot_screen": False}
    assert note.read_text() == "off\n"
    assert helper.OPS["system_set"](key="boot_screen", value=True) == {"boot_screen": True}
    assert note.read_text() == "again\n"
