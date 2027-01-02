"""StarAI: run AI jobs 24/7.

Each job is a supervised systemd unit (starai-<id>) with CPU and memory limits. The daemon:
  * restarts jobs after crashes, reboots and power cuts (jobs go on from their checkpoints)
  * freezes jobs when the Jetson is too hot and thaws them when it cools down
  * starts 'night' jobs only between 22:00 and 07:00
  * publishes /run/jstarx/ai.json for the dynamic island and AI Center
The kits run as the user 'starai'. A program or model of your own runs as you, like in the Terminal: nobody else may
read your home folder.
Socket: /run/starai.sock (group jstarx).
"""
import glob
import grp
import json
import os
import pwd
import re
import shutil
import socket
import socketserver
import struct
import sys
import threading
import time
import uuid

from .common import RUN, log, read_json, run, write_json

ROOT = os.environ.get("STARAI_ROOT", "/var/lib/starai")
JOBS_FILE = os.path.join(ROOT, "jobs.json")
SOCKET = os.environ.get("STARAI_SOCKET", "/run/starai.sock")
PYTHON = os.environ.get("STARAI_PYTHON", sys.executable)
TRAINER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "trainer.py")
USER = os.environ.get("STARAI_USER", "starai")
SYS = os.environ.get("JSTARX_SYSFS", "/sys")
STARTED = os.path.join(RUN, "starai-started")  # /run is empty after every start of the computer

TEMPLATES = [
    {"id": "train-tinystar", "name": "Train TinyStar", "kind": "train", "icon": "chip", "fields": ["steps"],
     "description": "A small language model that learns to write short texts. Saves its progress and goes on after a power cut.",
     "defaults": {"name": "TinyStar training", "steps": 3000}},
    {"id": "serve-model", "name": "Serve a model 24/7", "kind": "serve", "icon": "sparkle", "fields": ["script"],
     "description": "Keep a .gguf model answering on your network (port 8091). Leave the path empty for Spark 1.",
     "defaults": {"name": "Model server", "command": ""}},
    {"id": "custom", "name": "Your own script", "kind": "script", "icon": "terminal", "fields": ["script"],
     "description": "Runs a Python script or a command, like in the Terminal, but day and night.",
     "defaults": {"name": "My AI job", "command": ""}},
]


class Jobs:
    def __init__(self):
        self.lock = threading.RLock()
        self.cfg = read_json(os.path.join(ROOT, "config.json"))
        self.cfg.setdefault("thermal_limit", 75)
        self.jobs = read_json(JOBS_FILE, default={"jobs": []}).get("jobs", [])
        self.temp = None
        self.cpu_prev = None
        self.last_pub = None
        self.ran, self.clock = set(), time.monotonic()  # who ran when we looked last, and when that was
        self.before = set()  # jobs from before the last start of the computer, until systemd says what became of them
        self.kept = (None, 0)  # what the file says, and since when

    # ---------------------------------------------------------------- persistence
    def save(self, now=True):
        """now=False: a running job alone is no reason to write on the SD card every ten seconds."""
        key = json.dumps([{k: v for k, v in j.items() if k not in ("runtime", "progress") and (k, j["state"]) != ("message", "running")} for j in self.jobs])
        if now or key != self.kept[0] or time.monotonic() - self.kept[1] > 300:
            write_json(JOBS_FILE, {"jobs": self.jobs})
            self.kept = (key, time.monotonic())

    def get(self, jid):
        for j in self.jobs:
            if j["id"] == jid:
                return j
        raise KeyError("no such job")

    # ---------------------------------------------------------------- creating
    def create(self, spec, uid=0):
        """A new job. uid: who asks for it; a program or model of their own runs as them."""
        tpl = next((t for t in TEMPLATES if t["id"] == spec.get("template")), None)
        if not tpl:
            raise ValueError("unknown template")
        jid, text, mine, place = uuid.uuid4().hex[:8], str(spec.get("command") or "").strip(), False, None
        workdir = os.path.join(ROOT, "jobs", jid)
        home = pwd.getpwuid(uid).pw_dir
        path = os.path.join(home, text[2:]) if text.startswith("~/") else text
        # {words} are our own programs: see command()
        if tpl["id"] == "train-tinystar":
            steps = max(100, min(200000, int(spec.get("steps") or 3000)))
            cmd = ["{python}", "{trainer}", "--steps", str(steps), "--out", workdir]
        elif tpl["id"] == "serve-model":
            model, mine = path or self._spark_model(), bool(path)
            if not model:
                raise ValueError("No model found. Install Spark 1 first or type the path to a .gguf file.")
            cmd = ["llama-server", "--model", model, "--host", "0.0.0.0", "--port", "8091", "--threads", "3", "--no-ui", "--cache-ram", "128"]
        else:
            if not text:
                raise ValueError("Type the script or command to run")
            mine, place = True, home
            cmd = ["{bash}", "-lc", text]  # -l: with the apps from the Star Store
            if path.endswith(".py") and (" " not in path or os.path.exists(path)):
                path = os.path.join(home, path)
                place = os.path.dirname(path)
                cmd = ["{bash}", "-lc", 'exec "$(command -v python3 || echo "$1")" "$0"', path, "{python}"]
        if mine and path.startswith("/") and path.endswith((".py", ".gguf")) and not os.path.isfile(path):
            raise ValueError(f"There is no file {path}")
        again = ("on-failure", "never") if tpl["kind"] == "train" else ("always", "on-failure", "never")  # a training has an end
        os.makedirs(workdir, exist_ok=True)
        job = {"id": jid, "name": str(spec.get("name") or tpl["name"])[:60], "kind": tpl["kind"], "template": tpl["id"],
               "cmd": cmd, "dir": workdir, "place": place, "uid": uid if mine and uid else None,
               "schedule": spec.get("schedule", "now") if spec.get("schedule") in ("now", "night") else "now",
               "restart": spec.get("restart") if spec.get("restart") in again else "on-failure",
               "cpu_quota": max(25, min(400, int(spec.get("cpu_quota") or 300))), "mem_max": spec.get("mem_max", "75%"),
               "state": "queued", "created": time.time(), "runtime": 0, "restarts": 0, "progress": 0, "message": ""}
        with self.lock:
            self.jobs.append(job)
            self.save()
        self.tick()
        return job

    @staticmethod
    def _spark_model():
        ggufs = sorted(glob.glob("/var/lib/spark/models/**/*.gguf", recursive=True), key=os.path.getsize, reverse=True)
        return ggufs[0] if ggufs else None

    # ---------------------------------------------------------------- systemd control
    def unit(self, job):
        return f"starai-{job['id']}.service"

    @staticmethod
    def command(job):
        """What to run, put together at every start: an update of the system moves our own programs to another folder.
        (Jobs from before version 3 have the folder of that time in them.)"""
        bash = next((p for p in ("/run/current-system/sw/bin/bash", "/bin/bash") if os.path.exists(p)), "bash")
        ours = {"{python}": PYTHON, "{trainer}": TRAINER, "{bash}": bash}
        cmd = [ours.get(part, part) for part in job["cmd"]]
        if re.match(r"/nix/store/[^/]+/bin/python3[.\d]*$", cmd[0]):
            cmd[0] = PYTHON
        if len(cmd) > 1 and re.match(r"/nix/store/.+/trainer\.py$", cmd[1]):
            cmd[1] = TRAINER
        return cmd

    def launch(self, job):
        props = [f"CPUQuota={job['cpu_quota']}%", f"MemoryMax={job['mem_max']}", "Nice=10", "IOSchedulingClass=idle",
                 f"Restart={'on-failure' if job['restart'] == 'on-failure' else ('always' if job['restart'] == 'always' else 'no')}",
                 "RestartSec=10", "KillSignal=SIGINT", "TimeoutStopSec=30"]
        user, group = (str(job["uid"]), str(pwd.getpwuid(job["uid"]).pw_gid)) if job.get("uid") else (USER, USER)
        place = job.get("place") if os.path.isdir(job.get("place") or "") else job["dir"]
        args = ["systemd-run", f"--unit={self.unit(job)}", f"--uid={user}", f"--gid={group}",
                f"--working-directory={place}", f"--setenv=STARAI_PROGRESS={job['dir']}/progress.json",
                f"--setenv=STARAI_CHECKPOINT_DIR={job['dir']}", "--setenv=PYTHONUNBUFFERED=1", f"--description=StarAI job {job['name']}"]
        for p in props:
            args += ["-p", p]
        run(["chown", "-R", f"{user}:{group}", job["dir"]], timeout=30)
        run(["systemctl", "reset-failed", self.unit(job)], timeout=20)  # systemd keeps a unit that failed, and its name
        r = run(args + ["--"] + self.command(job), timeout=30)
        if r is None or r.returncode != 0:
            job["state"], job["message"] = "failed", (r.stderr.strip()[:200] if r else "could not start")
            return False
        job["state"], job["message"], job["restarts_base"] = "running", "", job["restarts"]
        return True

    def start_over(self, job):
        """A finished job runs again from the beginning. (A job that was stopped goes on from its checkpoint.)"""
        job.update(progress=0, runtime=0, restarts=0, message="")
        for name in ("progress.json", "tinystar.npz"):
            try:
                os.remove(os.path.join(job["dir"], name))
            except OSError:
                pass

    def unit_state(self, job):
        r = run(["systemctl", "show", self.unit(job), "-p", "ActiveState,Result,NRestarts"], timeout=10)
        out = {}
        for line in (r.stdout if r else "").splitlines():
            k, _, v = line.partition("=")
            out[k] = v
        return out

    def hold(self, job, u):
        """Make a job stand still. Freezing needs Linux 5.2; on the Jetson's own 4.9 its programs are stopped one by one."""
        r = run(["systemctl", "freeze", self.unit(job)], timeout=20)
        if r is None or r.returncode != 0:
            run(["systemctl", "kill", "--signal=SIGSTOP", self.unit(job)], timeout=20)
        job["held"] = u.get("NRestarts")  # after a crash systemd starts it anew, and then it does not stand still any more

    @staticmethod
    def let_go(unit):
        run(["systemctl", "thaw", unit], timeout=20)
        run(["systemctl", "kill", "--signal=SIGCONT", unit], timeout=20)

    def action(self, jid, action, value=None):
        if jid == "*" and action == "thermal":
            self.cfg["thermal_limit"] = max(50, min(95, int(value)))
            write_json(os.path.join(ROOT, "config.json"), self.cfg)
            self.tick()
            return self.cfg
        with self.lock:
            job = self.get(jid)
            unit = self.unit(job)
            if action == "pause":
                self.hold(job, self.unit_state(job))
                job["state"], job["message"], job["user_paused"] = "paused", "Paused by you", True
            elif action == "resume":
                job["user_paused"] = False
                if job["state"] == "paused" and self.unit_state(job).get("ActiveState", "inactive") not in ("inactive", "failed"):
                    self.let_go(unit)
                    job["state"], job["message"] = "running", ""
                else:
                    if job["state"] == "finished":
                        self.start_over(job)
                    job["state"] = "queued"
            elif action == "stop":
                self.let_go(unit)
                run(["systemctl", "stop", unit], timeout=60)
                job["state"], job["message"] = "stopped", ""
            elif action == "delete":
                self.let_go(unit)
                run(["systemctl", "stop", unit], timeout=60)
                run(["systemctl", "reset-failed", unit], timeout=20)
                self.jobs = [j for j in self.jobs if j["id"] != jid]
                if os.path.dirname(job["dir"]) == os.path.join(ROOT, "jobs"):
                    shutil.rmtree(job["dir"], ignore_errors=True)
            else:
                raise ValueError("unknown action")
            self.save()
        self.tick()
        return True

    def log(self, jid, lines=200):
        job = self.get(jid)
        r = run(["journalctl", "-u", self.unit(job), "-n", str(max(10, min(2000, int(lines)))), "--no-pager", "-o", "cat"], timeout=20)
        return {"text": r.stdout if r else ""}

    # ---------------------------------------------------------------- the loop
    @staticmethod
    def night():
        h = time.localtime().tm_hour
        return h >= 22 or h < 7

    def read_temp(self):
        """The hottest real sensor. The power chip of a Jetson (PMIC-Die) always says 100 °C: with it no job would ever start."""
        temps = []
        for zone in glob.glob(f"{SYS}/class/thermal/thermal_zone*"):
            try:
                with open(f"{zone}/type") as f:
                    if f.read().startswith("PMIC"):
                        continue
                with open(f"{zone}/temp") as f:
                    v = int(f.read().strip()) / 1000
                if 0 < v < 150:
                    temps.append(v)
            except (OSError, ValueError):
                pass
        return max(temps) if temps else None

    def read_cpu(self):
        try:
            nums = [int(x) for x in open("/proc/stat").readline().split()[1:]]
        except OSError:
            return None
        total, idle = sum(nums), nums[3] + (nums[4] if len(nums) > 4 else 0)
        prev, self.cpu_prev = self.cpu_prev, (total, idle)
        if not prev or total == prev[0]:
            return None
        return round(100 * (1 - (idle - prev[1]) / (total - prev[0])), 1)

    def look_after(self, job, hot, cool):
        """One job that was started: does it still run, and may it?"""
        u = self.unit_state(job)
        if not u:
            return  # systemd is too busy to answer: look again later
        cut_off = job["id"] in self.before
        self.before.discard(job["id"])
        if u.get("ActiveState", "inactive") in ("inactive", "failed"):
            if job["state"] == "paused":  # it stood still when the Jetson went off: it goes on from its last checkpoint
                if not job.get("user_paused"):
                    job["state"], job["message"] = "queued", ""
            elif cut_off and job["restart"] == "never":
                job["state"], job["message"] = "stopped", "It was cut off when the Jetson went off"
            elif cut_off:
                job["state"], job["restarts"] = "queued", job["restarts"] + 1
            elif u.get("Result", "success") == "success":
                job["state"], job["message"], job["progress"] = "finished", "", 100
            else:
                job["state"], job["message"] = "failed", u["Result"]
            return
        job["restarts"] = job.get("restarts_base", 0) + int(u.get("NRestarts") or 0)
        resting = job["state"] == "paused"
        if job.get("user_paused"):
            why = job["message"]
        elif job["schedule"] == "night" and not self.night():
            why = "Waiting for night"
        elif hot or (resting and not cool and job["message"].startswith("Cooling")):
            why = f"Cooling down, it is {round(self.temp)} °C"
        else:
            why = ""
        if why:
            if not resting or job.get("held") != u.get("NRestarts"):
                self.hold(job, u)
            job["state"], job["message"] = "paused", why
        elif resting:
            self.let_go(self.unit(job))
            job["state"], job["message"] = "running", ""

    def progress(self, job):
        """How far a job is, if it says so. (Your own program writes that file: it can be anything.)"""
        path = os.path.join(job["dir"], "progress.json")
        said = read_json(path) if os.path.isfile(path) else {}
        if isinstance(said, dict) and isinstance(said.get("progress"), (int, float)):
            job["progress"] = max(0, min(100, said["progress"]))
            if said.get("message") and job["state"] == "running":
                job["message"] = str(said["message"])[:80]

    def tick(self):
        with self.lock:
            now = time.monotonic()  # (not the clock on the wall: that one jumps when a Jetson hears the time from the internet)
            passed, self.clock = now - self.clock, now
            self.temp = self.read_temp()
            limit = self.cfg["thermal_limit"]
            hot = self.temp is not None and self.temp >= limit
            cool = self.temp is None or self.temp <= limit - 8
            for job in self.jobs:
                if job["id"] in self.ran:
                    job["runtime"] += passed
                if job["state"] in ("running", "paused"):
                    self.look_after(job, hot, cool)
                if job["state"] in ("queued", "waiting"):
                    if job["schedule"] == "night" and not self.night():
                        job["state"] = "waiting"
                    elif hot:
                        job["state"], job["message"] = "queued", f"It starts when the Jetson has cooled down, it is {round(self.temp)} °C"
                    else:
                        self.launch(job)
                if job["state"] != "finished":
                    self.progress(job)
            self.ran = {job["id"] for job in self.jobs if job["state"] == "running"}
            self.save(now=False)
            self.publish()

    def summary(self):
        mem = {}
        for line in open("/proc/meminfo"):
            k, _, v = line.partition(":")
            mem[k] = int(v.split()[0]) * 1024
        return {"jobs": [{k: j.get(k) for k in ("id", "name", "kind", "state", "progress", "runtime", "restarts", "schedule", "message")} for j in self.jobs],
                "temp": self.temp, "thermal_limit": self.cfg["thermal_limit"], "cpu": self.read_cpu(),
                "mem_used": mem.get("MemTotal", 0) - mem.get("MemAvailable", 0)}

    def publish(self):
        data = self.summary()
        key = json.dumps({k: data[k] for k in ("jobs", "thermal_limit")}, sort_keys=True) + str(round(data["temp"] or 0))
        if key != self.last_pub:  # only write when something changed (no needless wakeups)
            self.last_pub = key
            data["time"] = time.time()
            write_json(os.path.join(RUN, "ai.json"), data)


# ---------------------------------------------------------------- socket API
class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        uid = who(self.request)
        if uid is None:
            self.wfile.write(b'{"ok": false, "error": "not allowed"}\n')
            return
        try:
            req = json.loads(self.rfile.readline(1 << 20) or b"{}")
            op, args = req.get("op"), req.get("args") or {}
            J = self.server.jobs
            if op == "status":
                res = J.summary()
            elif op == "templates":
                res = TEMPLATES
            elif op == "create":
                res = J.create(args.get("job") or {}, uid)
            elif op == "action":
                res = J.action(args.get("id"), args.get("action"), args.get("value"))
            elif op == "log":
                res = J.log(args.get("id"), args.get("lines", 200))
            else:
                raise ValueError("unknown operation")
            self.wfile.write((json.dumps({"ok": True, "result": res}) + "\n").encode())
        except Exception as e:
            self.wfile.write((json.dumps({"ok": False, "error": str(e)}) + "\n").encode())


def who(sock):
    """The user at the other end, or None: only root and members of the 'jstarx' group may talk to the AI service."""
    try:
        creds = sock.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize("3i"))
        _pid, uid, gid = struct.unpack("3i", creds)
        if uid == 0:
            return uid
        g = grp.getgrnam("jstarx")
        return uid if gid == g.gr_gid or pwd.getpwuid(uid).pw_name in g.gr_mem else None
    except (OSError, KeyError):
        return None


class Server(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = True


def main():
    for folder in (ROOT, os.path.join(ROOT, "jobs")):  # your own programs must get to the folder of their job, but need no list
        os.makedirs(folder, exist_ok=True)
        os.chmod(folder, 0o751)
    jobs = Jobs()
    try:
        os.unlink(SOCKET)
    except OSError:
        pass
    srv = Server(SOCKET, Handler)
    srv.jobs = jobs
    try:
        os.chown(SOCKET, 0, grp.getgrnam("jstarx").gr_gid)
    except (KeyError, PermissionError):
        pass
    os.chmod(SOCKET, 0o660)
    if not os.path.exists(STARTED):
        jobs.before = {job["id"] for job in jobs.jobs}
    jobs.tick()
    os.makedirs(RUN, exist_ok=True)
    open(STARTED, "w").close()
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    log("StarAI ready with", len(jobs.jobs), "job(s)")
    while True:
        busy = any(j["state"] in ("running", "paused", "queued", "waiting") for j in jobs.jobs)
        time.sleep(10 if busy else 60)  # sleep longer when there is nothing to watch
        try:
            jobs.tick()
        except Exception as e:
            log("tick error:", e)


if __name__ == "__main__":
    main()
