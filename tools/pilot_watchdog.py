"""Session-independent watchdog for the battery pilot (5b), run every 5 minutes by launchd.

Randall 2026-12-04: "keep an eye on this process. don't let it die and keep billing." The pilot runs as one
detached process; a Claude session cannot be relied on to notice if it dies (the Watchdog Rule in the global
CLAUDE.md). Each run of this script makes exactly one decision:

  deadline   past DEADLINE: stop the pilot if it is running, notify, retire the watchdog. Batches already
             submitted cannot be cancelled by the harness; the providers expire them within 24 h and bill only
             the requests they completed.
  alive      the pilot process is running: nothing to do (a heartbeat line once an hour).
  finished   not running and every pilot draw has a record: notify, retire the watchdog.
  stopped    not running, and the log ends in a budget stop or a STOP/refusal meant for Randall
             (BudgetStop, BudgetExceeded, INVALID: budget, STOP, Randall): do not restart (the plan: a budget
             stop is not resumed without Randall); notify, retire.
  restart    not running, not finished, no stop: restart the same command (a restart collects batches already
             submitted and re-reads cached replies free, so it does not pay twice), at most MAX_RESTARTS times.
  give_up    MAX_RESTARTS used up: notify, retire.

The decision is a pure function (decide) so it can be tested without touching the run. Usage:
  python tools/pilot_watchdog.py check      one pass (what launchd runs)
  python tools/pilot_watchdog.py status     print the decision only, change nothing
"""
import datetime as dt
import json
import os
import re
import signal
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOGDIR = os.path.join(REPO, "runs/llm_battery_v1/private/logs")
PILOT_LOG = os.path.join(LOGDIR, "pilot.log")
WD_LOG = os.path.join(LOGDIR, "watchdog.log")
STATE = os.path.join(LOGDIR, "watchdog_state.json")
LABEL = "com.bazaarmarkets.pilot-watchdog"
PLIST = os.path.expanduser(f"~/Library/LaunchAgents/{LABEL}.plist")
DEADLINE = dt.datetime(2026, 12, 7, 10, 30)    # start 2026-12-04 ~10:30 + 72 h (three batches at the 24 h SLA + Muse)
MAX_RESTARTS = 3
CMD = ["/usr/bin/caffeinate", "-i", "/opt/homebrew/bin/direnv", "exec", REPO, "env", "PYTHONPATH=.",
       ".venv/bin/python", "-u", "analysis/llm_battery.py", "--phase", "pilot", "--allow-spend"]
PROC_RE = re.compile(r"(python\S*|caffeinate)\s.*analysis/llm_battery\.py --phase pilot")
STOP_RE = re.compile(r"BudgetStop|BudgetExceeded|INVALID: budget|\bSTOP\b|Randall")


def decide(now: dt.datetime, alive: bool, finished: bool, log_tail: str, restarts: int) -> str:
    if now >= DEADLINE:
        return "deadline"
    if alive:
        return "alive"
    if finished:
        return "finished"
    if STOP_RE.search(log_tail):
        return "stopped"
    return "restart" if restarts < MAX_RESTARTS else "give_up"


def pilot_pids() -> list[int]:
    out = subprocess.run(["ps", "-axo", "pid=,command="], capture_output=True, text=True).stdout
    return [int(l.split(None, 1)[0]) for l in out.splitlines() if PROC_RE.search(l)]


def is_finished() -> bool:
    sys.path.insert(0, REPO)
    os.chdir(REPO)
    from analysis import llm_battery as LB
    man, models, states = LB.manifest(), LB.load_models(), LB.bank()
    pm, P, R = LB.phase_manifest("pilot", man)
    keys = {d["key"] for d in LB.design("pilot", states, models, pm, dev=pm["dev"], P=P, R=R)}
    return keys <= LB.done_keys(LB.PHASE_RECORDS["pilot"])


def tail(path: str, n: int = 4000) -> str:
    try:
        with open(path, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - n))
            return f.read().decode("utf-8", "replace")
    except FileNotFoundError:
        return ""


def log(msg: str) -> None:
    with open(WD_LOG, "a") as f:
        f.write(f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} {msg}\n")


def notify(msg: str) -> None:
    log("NOTIFY " + msg)
    subprocess.run(["osascript", "-e", f'display notification "{msg}" with title "Bazaar pilot watchdog" '
                    'sound name "Glass"'], capture_output=True)


def retire(why: str) -> None:
    log(f"retiring: {why}")
    try:
        os.remove(PLIST)
    except FileNotFoundError:
        pass
    subprocess.run(["launchctl", "bootout", f"gui/{os.getuid()}/{LABEL}"], capture_output=True)


def main(mode: str) -> None:
    st = json.load(open(STATE)) if os.path.exists(STATE) else {"restarts": 0, "last_heartbeat": ""}
    now = dt.datetime.now()
    pids = pilot_pids()
    alive = bool(pids)
    finished = False if alive else is_finished()
    log_tail = "" if alive else tail(PILOT_LOG)
    action = decide(now, alive, finished, log_tail, st["restarts"])
    if mode == "status":
        print(json.dumps({"action": action, "pids": pids, "finished": finished, "restarts": st["restarts"],
                          "deadline": DEADLINE.isoformat()}))
        return
    if action == "alive":
        if st.get("last_heartbeat", "")[:13] != now.isoformat()[:13]:
            log(f"alive, pids {pids}")
            st["last_heartbeat"] = now.isoformat()
    elif action == "deadline":
        for p in pids:
            try:
                os.kill(p, signal.SIGTERM)
            except ProcessLookupError:
                pass
        notify(f"Deadline {DEADLINE:%b %d %H:%M} reached: pilot stopped (pids {pids}). Open batches expire at the provider.")
        retire("deadline")
    elif action == "finished":
        notify("Pilot finished: every draw has a record.")
        retire("finished")
    elif action == "stopped":
        notify("Pilot stopped itself (budget stop or STOP in the log); not restarted. Needs Randall.")
        retire("stopped")
    elif action == "restart":
        st["restarts"] += 1
        with open(PILOT_LOG, "a") as f:
            f.write(f"\n=== watchdog restart {st['restarts']} of {MAX_RESTARTS} at {now:%Y-%m-%d %H:%M:%S} ===\n")
            f.flush()
            p = subprocess.Popen(CMD, cwd=REPO, stdout=f, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                 start_new_session=True)
        notify(f"Pilot was not running and not finished: restarted ({st['restarts']} of {MAX_RESTARTS}), pid {p.pid}.")
    elif action == "give_up":
        notify(f"Pilot died again after {MAX_RESTARTS} restarts: not restarting. Needs a look.")
        retire("give_up")
    json.dump(st, open(STATE, "w"))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "check")
