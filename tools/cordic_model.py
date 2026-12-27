"""
cordic_model.py - Python copy of the assembly library (same integer steps),
so its results must be the same as the Keil output.
    python cordic_model.py
"""
import math

from gen_tables import ATAN_TAB, CONSTANTS, LIN_TAB, ONE

CIRCULAR, LINEAR = 1, 0
ROTATION, VECTORING = 0, 1
INV_K = CONSTANTS["CORDIC_INV_K"][0]
PI = CONSTANTS["CORDIC_PI"][0]
HALF_PI = CONSTANTS["CORDIC_HALF_PI"][0]
TWO_PI = CONSTANTS["CORDIC_TWO_PI"][0]
INT32_MAX = 0x7FFFFFFF
Q16_MAX = INT32_MAX / ONE


# ================================================================ helpers
def to_q16(v):                       # same rounding as to_q16() in main.c
    return math.floor(v * ONE + 0.5)


def to_dbl(q):
    return q / ONE


def tdiv(a, b):                      # C-style division (truncate toward zero), like SDIV
    q = abs(a) // abs(b)
    return q if (a >= 0) == (b >= 0) else -q


def clz(v):
    return 32 - v.bit_length()


# ================================================================ cordic_core.s
def cordic_core(x, y, z, mode, op, iters=16):
    tab = ATAN_TAB if mode == CIRCULAR else LIN_TAB
    for i in range(min(iters, 16)):
        tx, ty, e = x >> i, y >> i, tab[i]           # >> on Python ints = ASR
        decide = z if op == ROTATION else ~y
        if decide < 0:                               # d = -1
            tx, ty, e = -tx, -ty, -e
        y += tx
        z -= e
        if mode == CIRCULAR:
            x -= ty
    return x, y, z


# ================================================================ cordic_funcs.s
def m_sincos(a):
    a -= tdiv(a, TWO_PI) * TWO_PI                    # SDIV + MLS
    if a > PI:
        a -= TWO_PI
    if a < -PI:
        a += TWO_PI
    neg = False
    if a > HALF_PI:
        a -= PI; neg = True
    if a < -HALF_PI:
        a += PI; neg = True
    c, s, _ = cordic_core(INV_K, 0, a, CIRCULAR, ROTATION)
    return (-s, -c) if neg else (s, c)


def m_sin(a): return m_sincos(a)[0]
def m_cos(a): return m_sincos(a)[1]


def m_tan(a):
    s, c = m_sincos(a)
    return m_div(s, c)


def m_atan2(y, x):
    if x == 0 and y == 0:
        return 0
    corr = 0
    if x < 0:
        corr = -PI if y < 0 else PI
        x, y = -x, -y
    _, _, z = cordic_core(x, y, 0, CIRCULAR, VECTORING)
    return z + corr


def m_magnitude(x, y):
    xr, _, _ = cordic_core(abs(x), abs(y), 0, CIRCULAR, VECTORING)
    return (xr * INV_K) >> 16                        # SMULL, >> 16


def scale_sat(v, s):
    if s > 0:
        return INT32_MAX if clz(v) <= s else v << s
    if s < 0:
        return (v + (1 << (-s - 1))) >> -s
    return v


def norm_hi(v):                                      # v * 2^k into [2^28, 2^29)
    k = clz(v) - 3
    return (v << k, k) if k >= 0 else (v >> -k, k)


def m_mul(a, b):
    neg = (a < 0) != (b < 0)
    a, b = abs(a), abs(b)
    if a == 0 or b == 0:
        return 0
    a, ka = norm_hi(a)
    kb = 16 - clz(b)
    b = b >> kb if kb >= 0 else b << -kb
    _, y, _ = cordic_core(a, 0, b, LINEAR, ROTATION)
    r = scale_sat(y, kb - ka)
    return -r if neg else r


def m_div(a, b):
    neg = (a < 0) != (b < 0)
    a, b = abs(a), abs(b)
    if b == 0:
        return -INT32_MAX if neg else INT32_MAX
    if a == 0:
        return 0
    a, ka = norm_hi(a)
    b, kb = norm_hi(b)
    _, _, z = cordic_core(b, a, 0, LINEAR, VECTORING)
    r = scale_sat(z, kb - ka)
    return -r if neg else r


# ================================================================ tests (mirror main.c)
TESTS = [
    ("sin", 0, 0), ("sin", 30, 0), ("sin", 45, 0), ("sin", 90, 0), ("sin", -150, 0), ("sin", 750, 0),
    ("cos", 0, 0), ("cos", 60, 0), ("cos", 200, 0),
    ("tan", 30, 0), ("tan", 45, 0), ("tan", -60, 0), ("tan", 80, 0), ("tan", 135, 0),
    ("atan2", 1, 1), ("atan2", 1, -1), ("atan2", -1, -1), ("atan2", -1, 1),
    ("atan2", 0, -1), ("atan2", 1, 0), ("atan2", -1, 0), ("atan2", 300, -400), ("atan2", 0.01, 0.02),
    ("mag", 3, 4), ("mag", -3, -4), ("mag", 1, 0), ("mag", 100, 200), ("mag", 5000, 12000),
    ("mag", 0.01, 0.01),
    ("mul", 1.5, 1.25), ("mul", -2.5, 4), ("mul", 0.001, 1000), ("mul", 100, 100), ("mul", -0.5, -0.5),
    ("mul", 3, 0), ("mul", 181, 181), ("mul", 200, 200), ("mul", -200, 200),
    ("div", 3, 4), ("div", 1, 3), ("div", -10, 4), ("div", 1000, 0.5), ("div", 5, -0.001),
    ("div", 22, 7), ("div", 1, 0), ("div", -1, 0),
]
FUNCS = {"sin": lambda a, b: m_sin(a), "cos": lambda a, b: m_cos(a), "tan": lambda a, b: m_tan(a),
         "atan2": m_atan2, "mag": m_magnitude, "mul": m_mul, "div": m_div}


def g(v):                                            # like C's %g
    return f"{v:g}"


def t1_cases():
    """[(name, got)] for every T1 test case."""
    out = []
    for f, a, b in TESTS:
        angle = f in ("sin", "cos", "tan")
        qa = to_q16(a * math.pi / 180.0 if angle else a)
        got = to_dbl(FUNCS[f](qa, to_q16(b)))
        name = f"{f}({g(a)})" if angle else f"{f}({g(a)},{g(b)})"
        out.append((name, got))
    return out


class Lcg:                                           # same as random_in() in main.c
    def __init__(self, seed=12345):
        self.state = seed

    def range(self, lo, hi):
        self.state = (self.state * 1664525 + 1013904223) & 0xFFFFFFFF
        return lo + (hi - lo) * (self.state >> 8) / 16777216.0


def error_of(got, ref):
    e = abs(got - ref)
    return e / abs(ref) if abs(ref) > 1.0 else e


def t2_stats():
    """{name: (inputs, max error, mean error)} - same as T2 in main.c."""
    errs = {k: [] for k in ("sin", "cos", "tan", "atan2", "magnitude", "mul", "div")}
    sc = []
    for d in range(-360, 361):
        a = to_q16(d * math.pi / 180.0)
        s, c = m_sincos(a)
        errs["sin"].append(error_of(to_dbl(s), math.sin(to_dbl(a))))
        errs["cos"].append(error_of(to_dbl(c), math.cos(to_dbl(a))))
        sc.append((d, to_dbl(s) - math.sin(to_dbl(a)), to_dbl(c) - math.cos(to_dbl(a))))
    for d in range(-80, 81):
        a = to_q16(d * math.pi / 180.0)
        errs["tan"].append(error_of(to_dbl(m_tan(a)), math.tan(to_dbl(a))))
    for r in (0.1, 1, 100, 10000):
        for d in range(-180, 180, 5):
            t = d * math.pi / 180.0
            x, y = to_q16(r * math.cos(t)), to_q16(r * math.sin(t))
            errs["atan2"].append(error_of(to_dbl(m_atan2(y, x)), math.atan2(to_dbl(y), to_dbl(x))))
            errs["magnitude"].append(error_of(to_dbl(m_magnitude(x, y)), math.hypot(to_dbl(x), to_dbl(y))))
    rng = Lcg()
    for _ in range(500):
        a, b = to_q16(rng.range(-150, 150)), to_q16(rng.range(-150, 150))
        errs["mul"].append(error_of(to_dbl(m_mul(a, b)), to_dbl(a) * to_dbl(b)))
        a = to_q16(rng.range(-1000, 1000))
        while True:
            b = to_q16(rng.range(-100, 100))
            if not (-6554 < b < 6554):
                break
        errs["div"].append(error_of(to_dbl(m_div(a, b)), to_dbl(a) / to_dbl(b)))
    stats = {k: (len(v), max(v), sum(v) / len(v)) for k, v in errs.items()}
    return stats, sc


if __name__ == "__main__":
    print("=== T1: test cases ===")
    for name, got in t1_cases():
        print(f"{name:<18} {got:13.6f}")
    print("\n=== T2: accuracy ===")
    for k, (n, mx, mean) in t2_stats()[0].items():
        print(f"{k:<10} {n:5d} inputs   max {mx:.6f}   mean {mean:.6f}")
