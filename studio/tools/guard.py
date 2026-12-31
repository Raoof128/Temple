"""Run one heavy job and stop it before it can choke the computer. macOS only (Linux has its own check in core.room).

  python studio/tools/guard.py [--gb 4.5] [--min-free 10] [--swap 1.5] [--minutes 60] -- python studio/render_world.py ...

Stops the job if its own memory stays over --gb for two checks (about 4 seconds; Blender peaks for a second while it sorts a scene) or passes it by 1 GB, if the free share of memory stays under --min-free percent for 20 seconds,
if swap grows by more than --swap GB, or if it runs longer than --minutes. Also keeps the Mac awake while the job runs.
Exit code 99 means the guard stopped it.
"""
import argparse, ctypes, os, re, signal, subprocess, sys, time


def sysctl(k): return subprocess.run(["sysctl", "-n", k], capture_output=True, text=True).stdout.strip()
def level(): return int(sysctl("kern.memorystatus_level") or 100)
def swap(): return float(re.search(r"used = ([\d.]+)M", sysctl("vm.swapusage"))[1]) / 1024


_lib = ctypes.CDLL("/usr/lib/libproc.dylib")
def footprint(pid):
    """Memory macOS charges to a process, graphics memory included, in GB (ri_phys_footprint of rusage_info_v2)."""
    b = (ctypes.c_uint64 * 64)()
    return b[2 + 7] / 2 ** 30 if _lib.proc_pid_rusage(pid, 2, ctypes.byref(b)) == 0 else 0.0  # 16-byte uuid, then the eighth counter


def tree(pid):
    kids = {}
    for l in subprocess.run(["ps", "-axo", "pid=,ppid="], capture_output=True, text=True).stdout.splitlines(): p, q = map(int, l.split()); kids.setdefault(q, []).append(p)
    out, todo = [], [pid]
    while todo: p = todo.pop(); out.append(p); todo += kids.get(p, [])
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--gb", type=float, default=4.5); ap.add_argument("--min-free", type=int, default=10); ap.add_argument("--swap", type=float, default=1.5); ap.add_argument("--minutes", type=float, default=60); ap.add_argument("cmd", nargs=argparse.REMAINDER)
    a = ap.parse_args(); cmd = a.cmd[1:] if a.cmd[:1] == ["--"] else a.cmd
    if not cmd: sys.exit(__doc__)
    s0, t0, peak, low, worst, over = swap(), time.time(), 0., 0, 100, 0; p = subprocess.Popen(cmd, start_new_session=True); subprocess.Popen(["caffeinate", "-i", "-w", str(p.pid)]); why = None
    try:
        while p.poll() is None:
            time.sleep(2); f = sum(footprint(q) for q in tree(p.pid)); peak = max(peak, f); v = level(); worst = min(worst, v); low = low + 1 if v < a.min_free else 0
            over = over + 1 if f > a.gb else 0
            if over >= 2 or f > a.gb + 1: why = f"it used {f:.1f} GB (limit {a.gb})"
            elif low >= 10: why = f"only {v}% of memory was free for 20 s"
            elif swap() - s0 > a.swap: why = f"swap grew by {swap() - s0:.1f} GB"
            elif time.time() - t0 > a.minutes * 60: why = f"it ran for {a.minutes:.0f} minutes"
            if why:
                os.killpg(p.pid, signal.SIGTERM)
                try: p.wait(10)
                except subprocess.TimeoutExpired: os.killpg(p.pid, signal.SIGKILL); p.wait()
                break
    except KeyboardInterrupt: os.killpg(p.pid, signal.SIGTERM); raise
    print(f"[guard] {'STOPPED: ' + why if why else 'finished'} | {time.time() - t0:.0f} s, peak {peak:.1f} GB, least free {worst}%, swap {swap() - s0:+.1f} GB", flush=True); sys.exit(99 if why else p.returncode)


if __name__ == "__main__": main()
