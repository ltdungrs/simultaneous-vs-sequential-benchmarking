"""01_state_check.py - read the state of this machine; change nothing (protocol_lock.md P5, Appendix A, B).

Runs read-only commands at ordinary user rights (no sudo, no Administrator window, no setting changed), keeps the exact
output bytes' SHA-256 in state.json, writes the LF text to cmd_outputs.txt, and packs the folder
raw/state_<machine>_<UTC>/ with README.txt and SHA256SUMS.txt. Prints the lines to copy for the commit, then the two
last lines that Appendix A promises.
"""
import sys

sys.dont_write_bytecode = True

import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h02n1_lib as L  # noqa: E402


def main():
    machine = L.machine_id()
    L.ensure_staging()
    cur = L.lock_read()
    if cur and L.pid_alive(cur.get("pid")) and cur.get("pid") != os.getpid():
        print("STATE CHECK NOT RUN: a measurement holds the lock (pid %s, %s); read the state after it ends" % (
            cur.get("pid"), cur.get("kind")))
        return 3
    st = L.read_machine_state(machine)
    name = "state_%s_%s" % (machine, L.utc_now_str())
    stage = os.path.join(L.staging_root(), name)
    os.makedirs(stage)
    lines = []
    for c in st["commands"]:
        lines.append("$ " + " ".join(c["argv"]))
        lines.append("[exit %s]%s" % (c["rc"], (" [error %s]" % c["error"]) if c["error"] else ""))
        lines.append(c["text"].rstrip("\n"))
        lines.append("")
    L.write_text_lf(os.path.join(stage, "cmd_outputs.txt"), "\n".join(lines) + "\n")
    state_json = {"machine": machine, "hostname_sha256": L.hostname_sha256(), "utc": st["utc"], "class": st["class"], "fields": st["fields"],
                  "fingerprint": st["fingerprint"],
                  "commands": [{"argv": c["argv"], "rc": c["rc"], "error": c["error"], "bytes": c["bytes"],
                                "sha256_of_exact_bytes": c["sha256_of_exact_bytes"]} for c in st["commands"]],
                  "note": "cmd_outputs.txt holds the output text with CRLF turned into LF; the SHA-256 above is of the exact bytes."}
    L.write_json(os.path.join(stage, "state.json"), state_json)
    L.pack_folder(stage)
    problems, _info = L.verify_folder(stage)
    if problems:
        print("STATE CHECK ERROR: packed folder failed verification: " + "; ".join(problems))
        return 1
    open(os.path.join(L.staging_root(), name + ".FINALIZED"), "wb").close()
    ok, msg = L.copy_to_raw(stage, name)
    if not ok:
        print("STATE CHECK ERROR: " + msg)
        return 1
    print("Written: raw/%s" % name)
    print("Lines to copy:")
    for ln in L.printed_commit_lines(name):
        print("  " + ln)
    print("STATE CHECK %s: class=%s" % (machine, st["class"]))
    print("Nothing was changed on this machine.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
