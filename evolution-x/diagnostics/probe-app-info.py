#!/usr/bin/env python3
"""Open the ROM's App info screen over ADB and report a Settings crash."""

import argparse
import re
import subprocess
import sys
import time

SETTINGS = "com.android.settings"
APP_INFO_ACTION = "android.settings.APPLICATION_DETAILS_SETTINGS"
APP_INFO_COMPONENT = re.compile(r"com\.android\.settings/\S*InstalledAppDetails\w*")
FATAL = re.compile(r"^.*?AndroidRuntime\s*:\s*FATAL EXCEPTION:", re.MULTILINE)
SETTINGS_PROCESS = re.compile(r"\bProcess: com\.android\.settings(?:[:\w.-]*), PID:")


def settings_crash(log):
    starts = [match.start() for match in FATAL.finditer(log)]
    for start, end in zip(starts, starts[1:] + [len(log)]):
        block = log[start:end]
        if SETTINGS_PROCESS.search(block):
            return "\n".join(line for line in block.splitlines() if "AndroidRuntime" in line)
    return None


def probe(adb, package):
    def run(*args):
        result = subprocess.run([*adb, *args], capture_output=True, text=True, timeout=20)
        if result.returncode:
            raise RuntimeError(result.stderr.strip() or result.stdout.strip())
        return result.stdout

    if run("get-state").strip() != "device":
        raise RuntimeError("Connect the tablet in Android with USB debugging authorized.")
    if run("shell", "getprop", "sys.boot_completed").strip() != "1":
        raise RuntimeError("Wait for Android to finish booting, then run the probe again.")
    if not run("shell", "pm", "path", package).strip().startswith("package:"):
        raise RuntimeError(f"{package} is not installed on the tablet.")
    started = run("shell", "date '+%m-%d %H:%M:%S.000'").strip()
    launch = run("shell", "am", "start", "-W", "-a", APP_INFO_ACTION, "-d", f"package:{package}", "-p", SETTINGS)
    time.sleep(3)
    crash = settings_crash(run("logcat", "-b", "crash", "-d", "-T", started, "-v", "threadtime"))
    if crash:
        print(crash)
        print(f"FAIL: Settings crashed while opening App info for {package}.")
        return 1
    activities = run("shell", "dumpsys", "activity", "activities")
    resumed = [
        line for line in activities.splitlines()
        if "topResumedActivity" in line or "mResumedActivity" in line
    ]
    if any(APP_INFO_COMPONENT.search(line) for line in resumed):
        print(f"PASS: App info for {package} stayed in the foreground.")
        return 0
    print(launch.strip())
    print(f"INCONCLUSIVE: App info for {package} did not stay in the foreground.")
    return 2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", nargs="?", default=SETTINGS)
    parser.add_argument("--serial", help="ADB serial when multiple devices are connected")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)+", args.package):
        parser.error("supply a valid Android package name")
    adb = ["adb", "-s", args.serial] if args.serial else ["adb"]
    try:
        return probe(adb, args.package)
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
        print(f"INCONCLUSIVE: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
