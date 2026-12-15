"""Run from backend_fastapi as python -m scripts.module2_benchmark ROOT."""
import argparse
import json
import platform
import statistics
import sys
import time
from pathlib import Path


def peak_mib():
    if sys.platform == "win32":
        import ctypes as c
        from ctypes import wintypes as w
        class Counters(c.Structure):
            _fields_ = [("cb",w.DWORD),("faults",w.DWORD),("peak",c.c_size_t),
                        ("remaining",c.c_size_t*7)]
        mem = Counters()
        mem.cb = c.sizeof(mem)
        kernel = c.WinDLL("kernel32")
        kernel.GetCurrentProcess.restype = w.HANDLE
        if not c.WinDLL("psapi").GetProcessMemoryInfo(w.HANDLE(kernel.GetCurrentProcess()),
                                                     c.byref(mem),mem.cb):
            raise c.WinError()
        return mem.peak/2**20
    import resource
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/(2**20 if sys.platform=="darwin" else 1024)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root",type=Path)
    parser.add_argument("--runs",type=int,default=3)
    parser.add_argument("--threads",type=int,default=2)
    parser.add_argument("--output",type=Path)
    parser.add_argument("--roles-test",type=Path,help="Use up to 100 held-out English segments")
    args = parser.parse_args()
    import torch
    from app.services.module2_cpu import predict
    torch.set_num_threads(args.threads)
    path = args.roles_test or Path("tests/module2_smoke.jsonl")
    rows = []
    with path.open(encoding="utf8") as source:
        for line in source:
            record = json.loads(line)
            if args.roles_test and record["split"]!="test":
                continue
            text = record["text"]
            for start in range(0,len(text),900):
                rows.append((len(rows),text[start:start+900]))
                if len(rows)>=100:
                    break
            if len(rows)>=100:
                break
    if not rows:
        raise ValueError("No input passages")
    report = dict(system=platform.system(),cpu=platform.processor(),torch=str(torch.__version__),
                  threads=args.threads,input=path.name,passages=len(rows),characters=sum(len(t) for _,t in rows),
                  initial_peak_mib=peak_mib(),seconds=[],checkpoints={})
    for task in ("ner","roles"):
        folder = args.root/task
        report["checkpoints"][task] = json.loads((folder/"metrics.json").read_text())["version"]
    for _ in range(args.runs):
        start = time.perf_counter()
        results = predict(args.root,rows)
        assert all("entities" in row and "role" in row for row in results.values())
        report["seconds"].append(round(time.perf_counter()-start,4))
    report.update(peak_working_set_mib=round(peak_mib(),2),
                  median_seconds=statistics.median(report["seconds"]))
    print(json.dumps(report,indent=2))
    if args.output:
        args.output.write_text(json.dumps(report,indent=2),encoding="utf8")
