"""Idle sleep protection and transfer progress. Also watches older running jobs."""
import contextlib
import ctypes
import os
import subprocess
import threading
import time


@contextlib.contextmanager
def awake():
    """A thread-scoped request leaves the user's power plan and display alone."""
    if os.name != 'nt':
        yield
        return
    request = ctypes.windll.kernel32.SetThreadExecutionState
    request.argtypes = [ctypes.c_uint32]
    request.restype = ctypes.c_uint32
    if not request(0x80000001):
        raise OSError('Could not block Windows idle sleep')
    try:
        print('Idle sleep blocked for this job. Keep the lid open and power connected.', flush=True)
        yield
    finally:
        request(0x80000000)
        print('Idle sleep request released.', flush=True)


class Progress:
    """Report phase counts and activity even during a slow filesystem operation."""
    def __init__(self):
        self.stop = threading.Event()
        self.started = time.monotonic()
        self.state = ('Starting', 0, 0, '', self.started)
        self.last = self.started

    def update(self, phase, done=0, total=0, name=''):
        now = time.monotonic()
        changed = self.state[0] != phase
        self.state = (phase, done, total, name, now)
        if changed or now-self.last >= 5 or (total and done == total):
            self.report()

    def report(self):
        phase, done, total, name, stamp = self.state
        self.last = now = time.monotonic()
        count = f'{done}/{total} ({100*done/total:.1f}%)' if total else str(done)
        wait = f' | no new file completed for {now-stamp:.0f}s' if now-stamp >= 10 else ''
        print(f'[{now-self.started:.0f}s] {phase}: {count} files | {name}{wait}', flush=True)

    def heartbeat(self):
        while not self.stop.wait(5):
            if time.monotonic()-self.last >= 10:
                self.report()

    def __enter__(self):
        self.thread = threading.Thread(target=self.heartbeat, daemon=True)
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.stop.set()
        self.thread.join()


def watch():
    """Observe live Python jobs without walking the SMB tree or modifying data."""
    if os.name != 'nt':
        raise SystemExit('Run this monitor on the Windows PC doing the transfer.')
    cmd = r"""Get-CimInstance Win32_Process -Filter "Name='python.exe' OR Name='pythonw.exe'" |
        Where-Object { $_.CommandLine -match 'move_msb_recovery\.py|show_pc_traffic\.py.*(copy-ha|move-ha)' } |
        Select-Object -ExpandProperty ProcessId"""
    ids = subprocess.check_output(['powershell.exe','-NoProfile','-Command',cmd],text=True).split()
    if not ids:
        raise SystemExit('No matching transfer found. Check the original window.')
    k = ctypes.WinDLL('kernel32', use_last_error=True)
    handle = ctypes.c_void_p
    word = ctypes.c_uint32
    counters = ctypes.c_uint64 * 6
    k.OpenProcess.argtypes = [word, ctypes.c_int, word]
    k.OpenProcess.restype = handle
    k.WaitForSingleObject.argtypes = [handle, word]
    k.WaitForSingleObject.restype = word
    k.GetProcessIoCounters.argtypes = [handle, ctypes.POINTER(counters)]
    k.CloseHandle.argtypes = [handle]
    with awake(), contextlib.ExitStack() as stack:
        jobs = {}
        for pid in ids:
            h = k.OpenProcess(0x101000, False, int(pid))
            if not h:
                raise ctypes.WinError(ctypes.get_last_error())
            stack.callback(k.CloseHandle, h)
            jobs[pid] = h
        print('Process I/O totals include verification reads. These are not completion percentages.')
        while jobs:
            for pid, h in list(jobs.items()):
                status = k.WaitForSingleObject(h, 0)
                if status == 0:
                    del jobs[pid]
                    continue
                if status != 258:
                    raise ctypes.WinError(ctypes.get_last_error())
                io = counters()
                if k.GetProcessIoCounters(h, ctypes.byref(io)):
                    print(f'{time.strftime("%I:%M:%S %p")} PID {pid} | reads {io[0]:,} | writes {io[1]:,} | '
                          f'read {io[3]/1048576:.2f} MiB | wrote {io[4]/1048576:.2f} MiB', flush=True)
                else:
                    print(f'PID {pid} still running. I/O counters unavailable.', flush=True)
            if jobs:
                time.sleep(10)
    print('Process exited. Check the original window for success or errors.')


if __name__ == '__main__':
    watch()
