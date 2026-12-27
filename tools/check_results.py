"""
check_results.py - reads the Keil output saved in a text file and checks it.

    python check_results.py keil_output.txt

1. every test line must say PASS
2. every value must match the Python golden model (cordic_model.py)
3. writes ../results/test_results.csv and the graphs
"""
import csv
import os
import re
import sys

import cordic_model as model
import plot_results as plot

RESULTS = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results"))
SUITES = {"T1": "Test cases", "T2": "Accuracy sweeps", "T3": "Iterations", "T4": "Speed"}
LINE_RE = re.compile(r"^(?P<name>.+?)\s+got\s+(?P<got>-?[\d.]+)\s+ref\s+(?P<ref>-?[\d.]+)"
                     r"\s+err\s+(?P<err>[\d.]+)\s+(?P<verdict>PASS|FAIL)")


def expected_values():
    vals = dict(model.t1_cases())
    for name, (_n, mx, mean) in model.t2_stats()[0].items():
        vals["STAT " + name] = (mx, mean)
    return vals


def check(text):
    expected = expected_values()
    cases, suite = [], ""
    for line in text.splitlines():
        hdr = re.match(r"^=== (T\d):", line)
        if hdr:
            suite = hdr.group(1)
            continue
        m = LINE_RE.match(line.strip())
        if m:
            got, exp = float(m["got"]), expected.get(m["name"].strip())
            match = "n/a" if exp is None else (
                "yes" if abs(got - exp) <= 2e-6 + 1e-7 * abs(exp) else f"NO (model {exp:.6f})")
            cases.append([suite, m["name"].strip(), m["got"], m["ref"], m["err"], m["verdict"], match])
        elif line.startswith("CSV,STAT,"):
            _, _, name, n, mx, mean = line.strip().split(",")
            mx, mean = float(mx), float(mean)
            exp = expected.get("STAT " + name)
            match = "n/a" if exp is None else (
                "yes" if abs(mx - exp[0]) < 2e-8 and abs(mean - exp[1]) < 2e-8 else "NO")
            cases.append([suite, f"{name} ({n} inputs)", f"{mx:.8f}", "max error", f"{mean:.8f}",
                          "PASS" if mx <= 1e-3 else "FAIL", match])
    return cases


def main():
    if len(sys.argv) < 2:
        sys.exit("usage: python check_results.py <keil output .txt>")
    text = open(sys.argv[1], encoding="utf-8", errors="ignore").read()
    os.makedirs(RESULTS, exist_ok=True)

    cases = check(text)
    if not cases:
        sys.exit("No test results found in the file.")
    with open(os.path.join(RESULTS, "test_results.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["suite", "test case", "result", "reference", "error", "verdict", "matches model"])
        w.writerows(cases)

    failed = [c for c in cases if c[5] != "PASS"]
    mismatch = [c for c in cases if c[6].startswith("NO")]
    compared = [c for c in cases if c[6] != "n/a"]
    for s, title in SUITES.items():
        sc = [c for c in cases if c[0] == s]
        ok = sum(c[5] == "PASS" for c in sc)
        print(f"{s} {title:<16} " + (f"{ok} / {len(sc)} passed" if sc else "measurement only"))
    print(f"matches Python model: {len(compared) - len(mismatch)} / {len(compared)}")
    for c in failed:
        print("FAIL:", c[0], c[1])
    for c in mismatch:
        print("MISMATCH:", c[0], c[1], c[6])

    data = plot.load_keil([sys.argv[1]])
    plot.chart_sincos(data, os.path.join(RESULTS, "sincos_error.png"))
    plot.chart_summary(data, os.path.join(RESULTS, "error_summary.png"))
    if data["iter"]:
        plot.chart_iterations(data, os.path.join(RESULTS, "error_vs_iterations.png"))
        plot.chart_cycles(data, os.path.join(RESULTS, "cycles_vs_iterations.png"))
    plot.chart_perf(data, os.path.join(RESULTS, "performance.png"))

    ok = not failed and not mismatch
    print(f"\n{len(cases)} test cases, {len(failed)} failed -> {'ALL PASSED' if ok else 'FAILED'}")
    print("results and graphs saved in results/")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
