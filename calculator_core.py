"""
NIMACT Advanced Calculator  (Python + Tkinter)
===========================================
Tabs : Calculator | Graph | Algebra & Calculus | Matrix | Statistics |
       Converter | Programmer | Dates | Finance (EMI / SIP / GST / Interest)

Sirf Python 3.9+ chahiye. Extra features ke liye (optional) libraries:
    pip install sympy numpy matplotlib SpeechRecognition pyaudio

  sympy              -> Algebra & Calculus tab
  numpy              -> Matrix tab
  matplotlib         -> Graph tab
  SpeechRecognition  -> Voice input (internet + microphone chahiye)

Chalane ke liye:   python advanced_calculator_pro.py
Windows EXE:        pip install pyinstaller
                    pyinstaller --onefile --windowed advanced_calculator_pro.py
Note: Android APK / Web App ke liye alag UI/backend conversion zaroori hai.
"""
import ast
import calendar
import cmath
import datetime as dt
import json
import math
import operator
import re
import statistics
import threading
from pathlib import Path

try:
    import sympy as sp
    from sympy.parsing.sympy_parser import (parse_expr, standard_transformations,
                                            implicit_multiplication_application,
                                            convert_xor)
    HAS_SYMPY = True
except Exception:          # sympy install nahi hai
    HAS_SYMPY = False

try:
    import numpy as np
    HAS_NP = True
except Exception:
    HAS_NP = False


# =====================================================================
#  PART 1 : LOGIC  (GUI se alag, taaki test karna aasan ho)
# =====================================================================

# ---------- 1.1  Safe expression evaluator (eval() use nahi hota) ----------
BIN_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
           ast.Div: operator.truediv, ast.Pow: operator.pow, ast.Mod: operator.mod}
UN_OPS = {ast.USub: operator.neg, ast.UAdd: operator.pos}


def to_int(x):
    if isinstance(x, complex) or int(x) != x:
        raise ValueError("integer chahiye")
    return int(x)


def is_prime(n):
    n = to_int(n)
    if n < 2:
        return 0
    if n % 2 == 0:
        return 1 if n == 2 else 0
    i = 3
    while i * i <= n:
        if n % i == 0:
            return 0
        i += 2
    return 1


def make_env(deg=True, cplx=False, variables=None):
    """(functions, constants, variables) return karta hai."""
    k = math.pi / 180
    to_rad = (lambda v: v * k) if deg else (lambda v: v)
    from_rad = (lambda v: v / k) if deg else (lambda v: v)
    M = cmath if cplx else math

    def fact(n):
        n = to_int(n)
        if n < 0 or n > 500:
            raise ValueError("factorial range")
        return math.factorial(n)

    def cbrt(v):
        if isinstance(v, complex):
            return v ** (1 / 3)
        return math.copysign(abs(v) ** (1 / 3), v)

    def perm(n, r):
        n, r = to_int(n), to_int(r)
        if n > 5000:
            raise ValueError("n bahut bada")
        return math.perm(n, r)

    def comb(n, r):
        n, r = to_int(n), to_int(r)
        if n > 5000:
            raise ValueError("n bahut bada")
        return math.comb(n, r)

    def lcm(a, b):
        a, b = to_int(a), to_int(b)
        return abs(a * b) // math.gcd(a, b) if a and b else 0

    funcs = {
        "sin": lambda v: M.sin(to_rad(v)), "cos": lambda v: M.cos(to_rad(v)),
        "tan": lambda v: M.tan(to_rad(v)),
        "asin": lambda v: from_rad(M.asin(v)), "acos": lambda v: from_rad(M.acos(v)),
        "atan": lambda v: from_rad(M.atan(v)),
        "sinh": M.sinh, "cosh": M.cosh, "tanh": M.tanh,
        "asinh": M.asinh, "acosh": M.acosh, "atanh": M.atanh,
        "log": M.log10, "ln": M.log, "sqrt": M.sqrt, "exp": M.exp, "cbrt": cbrt,
        "abs": abs, "fact": fact,
        "floor": lambda v: math.floor(v), "ceil": lambda v: math.ceil(v),
        "round": lambda v, n=0: round(v, to_int(n)),
        "nPr": perm, "nCr": comb,
        "gcd": lambda a, b: math.gcd(to_int(a), to_int(b)), "lcm": lcm,
        "isprime": is_prime,
        "re": lambda v: v.real, "im": lambda v: v.imag,
        "conj": lambda v: v.conjugate(),
        "arg": lambda v: from_rad(cmath.phase(v)),
    }
    consts = {"pi": math.pi, "e": math.e}
    if cplx:
        consts["i"] = 1j
    return funcs, consts, (variables if variables is not None else {})


_PRE_REPLACE = (("×", "*"), ("÷", "/"), ("−", "-"), ("–", "-"), ("^", "**"),
                ("π", "pi"), ("√", "sqrt"), ("∛", "cbrt"), ("²", "**2"), ("³", "**3"))


def preprocess(expr, ans=0):
    s = re.sub(r"√\s*(\d+(?:\.\d+)?)", r"sqrt(\1)", expr)
    s = re.sub(r"∛\s*(\d+(?:\.\d+)?)", r"cbrt(\1)", s)
    for a, b in _PRE_REPLACE:
        s = s.replace(a, b)
    # Scientific notation: 1e5, 2.5E-3 -> (1*10**5), (2.5*10**-3)
    s = re.sub(
        r"(?<![A-Za-z_0-9.])(\d+(?:\.\d+)?)[eE]([+-]?\d+)(?![A-Za-z_0-9])",
        lambda m: f"({m.group(1)}*10**({m.group(2)}))",
        s,
    )
    # 50% -> (50/100), lekin 7%3 (mod) ko na chhede
    s = re.sub(r"(\d+(?:\.\d+)?)%(?!\s*[\d(A-Za-z.])", r"(\1/100)", s)
    # 5! aur (2+3)!
    s = re.sub(r"(\d+(?:\.\d+)?|\([^()]*\))!", r"fact(\1)", s)
    # implicit multiplication: 2pi, 2(3), 2x, (a)(b), (a)3
    s = re.sub(r"(?<=[\d\)])\s*(?=[A-Za-z(])", "*", s)
    s = re.sub(r"(?<=\))\s*(?=[\d.])", "*", s)
    s = s.replace("Ans", "(%r)" % (ans,))
    return s.strip()


def prepare(expr, ans=0):
    return ast.parse(preprocess(expr, ans), mode="eval")


def run(node, env):
    funcs, consts, variables = env
    if isinstance(node, ast.Expression):
        return run(node.body, env)
    if isinstance(node, ast.Constant) and type(node.value) in (int, float, complex):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in BIN_OPS:
        a, b = run(node.left, env), run(node.right, env)
        if isinstance(node.op, ast.Pow) and (abs(b) > 1000 or (abs(a) > 1e6 and abs(b) > 50)):
            raise OverflowError("power too large")
        return BIN_OPS[type(node.op)](a, b)
    if isinstance(node, ast.UnaryOp) and type(node.op) in UN_OPS:
        return UN_OPS[type(node.op)](run(node.operand, env))
    if isinstance(node, ast.Name):
        if node.id in consts:
            return consts[node.id]
        if node.id in variables:
            return variables[node.id]
        raise ValueError("unknown name: " + node.id)
    if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
            and node.func.id in funcs and not node.keywords):
        return funcs[node.func.id](*[run(a, env) for a in node.args])
    raise ValueError("invalid expression")


def _cf(x, as_int=False):
    x = 0.0 if abs(x) < 1e-12 else float(f"{x:.12g}")
    return int(x) if as_int and x.is_integer() and abs(x) < 1e15 else x


def clean(v):
    """Floating point noise hatata hai (0.1+0.2 -> 0.3, sin(180) -> 0)."""
    if isinstance(v, bool):
        return int(v)
    if isinstance(v, complex):
        if abs(v.imag) < 1e-12:
            v = v.real
        else:
            return complex(_cf(v.real), _cf(v.imag))
    if isinstance(v, float):
        if not math.isfinite(v):
            raise ValueError("not finite")
        return _cf(v, as_int=True)
    return v


_ASSIGN = re.compile(r"\s*([A-Za-z_][A-Za-z_0-9]*)\s*=(?!=)\s*(.+)")


def evaluate(expr, deg=True, ans=0, variables=None, cplx=False):
    """Expression evaluate karta hai. 'x = 5' likhne par variable save hota hai."""
    if variables is None:
        variables = {}
    name = None
    m = _ASSIGN.fullmatch(expr)
    if m:
        name, expr = m.group(1), m.group(2)
        funcs, consts, _ = make_env(deg, True)
        if name == "Ans" or name in funcs or name in consts:
            raise ValueError("reserved name")
    env = make_env(deg, cplx, variables)
    value = run(prepare(expr, ans), env)
    if isinstance(value, complex) and not cplx:
        raise ValueError("complex result (Cplx mode ON karein)")
    value = clean(value)
    if name:
        variables[name] = value
    return value


def fmt_real(v):
    if isinstance(v, int):
        s = str(v)
        if len(s) > 40:
            sign = "-" if v < 0 else ""
            d = s.lstrip("-")
            return f"{sign}{d[0]}.{d[1:11]}e+{len(d) - 1}"
        return s
    return f"{v:.12g}"


def fmt(v):
    if isinstance(v, complex):
        sign = "+" if v.imag >= 0 else "−"
        return f"{fmt_real(v.real)} {sign} {fmt_real(abs(v.imag))}i"
    return fmt_real(v)


def num(text):
    """Text/expression ko float banata hai (form fields ke liye)."""
    v = evaluate(str(text), True)
    if isinstance(v, complex):
        raise ValueError("real number chahiye")
    return float(v)


# ---------- 1.2  Graph sampling ----------
def sample_function(expr, xmin, xmax, n=1000, variables=None):
    expr = re.sub(r"^\s*(y|f\(x\))\s*=", "", expr)
    tree = prepare(expr)
    env = make_env(False, False, dict(variables or {}))
    xs, ys = [], []
    prev = None
    good = 0
    for k in range(n + 1):
        x = xmin + (xmax - xmin) * k / n
        env[2]["x"] = x
        try:
            y = run(tree, env)
            y = float(y) if not isinstance(y, complex) else math.nan
            if not math.isfinite(y) or abs(y) > 1e6:
                y = math.nan
        except Exception:
            y = math.nan
        if y == y:
            good += 1
            if prev is not None and abs(y - prev) > 100:   # asymptote (tan x)
                xs.append(x)
                ys.append(math.nan)
        prev = y if y == y else None
        xs.append(x)
        ys.append(y)
    if good == 0:
        raise ValueError("Is range mein koi valid point nahi mila - expression check karein")
    return xs, ys


# ---------- 1.3  Algebra & Calculus (SymPy) ----------
if HAS_SYMPY:
    _TRANSF = standard_transformations + (implicit_multiplication_application, convert_xor)


def _need_sympy():
    if not HAS_SYMPY:
        raise RuntimeError("SymPy install nahi hai.  Terminal mein chalayein:  pip install sympy")


def sym_parse(text):
    _need_sympy()
    t = text.strip()
    for a, b in (("×", "*"), ("÷", "/"), ("−", "-"), ("√", "sqrt"), ("π", "pi"),
                 ("²", "**2"), ("³", "**3")):
        t = t.replace(a, b)
    return parse_expr(t, local_dict={"e": sp.E, "pi": sp.pi, "inf": sp.oo},
                      transformations=_TRANSF)


def sym_text(res):
    s = str(res).replace("**", "^")
    s = re.sub(r"\bI\b", "i", s)
    return s


def sym_show(res):
    out = sym_text(res)
    try:
        if getattr(res, "is_number", False) and not getattr(res, "is_Integer", False):
            out += "\n≈ " + sym_text(sp.N(res, 10))
    except Exception:
        pass
    return out


def _var(name):
    _need_sympy()
    return sp.Symbol((name or "x").strip() or "x")


def sym_solve(text, var="x"):
    _need_sympy()
    parts = [p for p in re.split(r"[;\n]", text) if p.strip()]
    if not parts:
        raise ValueError("equation likhein")
    eqs = []
    for p in parts:
        if "=" in p:
            l, r = p.split("=", 1)
            eqs.append(sp.Eq(sym_parse(l), sym_parse(r)))
        else:
            eqs.append(sym_parse(p))
    if len(eqs) == 1:
        v = _var(var)
        sols = sp.solve(eqs[0], v)
        if not sols:
            return "Koi solution nahi mila"
        lines = []
        for s in sols:
            line = f"{v} = {sym_text(s)}"
            try:
                if s.is_real and not s.is_Integer:
                    line += f"   (≈ {sym_text(sp.N(s, 8))})"
            except Exception:
                pass
            lines.append(line)
        return "\n".join(lines)
    syms = sorted(set().union(*[(e.free_symbols if hasattr(e, "free_symbols") else set())
                                for e in eqs]), key=str)
    sols = sp.solve(eqs, syms, dict=True)
    if not sols:
        return "Koi solution nahi mila"
    return "\n".join(", ".join(f"{k} = {sym_text(v)}" for k, v in s.items()) for s in sols)


def sym_diff(text, var="x", order="1"):
    f = sym_parse(text)
    return "d/d{}: ".format(var or "x") + sym_show(sp.diff(f, _var(var), int(order or 1)))


def sym_integrate(text, var="x"):
    return sym_show(sp.integrate(sym_parse(text), _var(var))) + " + C"


def sym_def_integrate(text, var, a, b):
    if not a.strip() or not b.strip():
        raise ValueError("a aur b (limits) bharein")
    return sym_show(sp.integrate(sym_parse(text), (_var(var), sym_parse(a), sym_parse(b))))


def sym_limit(text, var, point, direction="+-"):
    if not point.strip():
        raise ValueError("'a' mein point bharein (jaise 0 ya inf)")
    return sym_show(sp.limit(sym_parse(text), _var(var), sym_parse(point), direction or "+-"))


def sym_simplify(text, kind):
    f = sym_parse(text)
    fn = {"simplify": sp.simplify, "expand": sp.expand, "factor": sp.factor}[kind]
    return sym_show(fn(f))


# ---------- 1.4  Matrix (NumPy) ----------
def _need_np():
    if not HAS_NP:
        raise RuntimeError("NumPy install nahi hai.  Terminal mein chalayein:  pip install numpy")


def parse_matrix(text):
    _need_np()
    rows = []
    for line in text.strip().splitlines():
        line = line.strip()
        if line:
            rows.append([num(tok) for tok in re.split(r"[,\s;]+", line) if tok])
    if not rows:
        raise ValueError("matrix khali hai")
    if len({len(r) for r in rows}) != 1:
        raise ValueError("har row mein barabar numbers hone chahiye")
    return np.array(rows, dtype=float)


def _cell(v):
    return fmt(clean(complex(v)))


def matrix_str(M):
    M = np.atleast_2d(M)
    cells = [[_cell(v) for v in row] for row in M]
    w = max(len(c) for row in cells for c in row)
    return "\n".join("  ".join(c.rjust(w) for c in row) for row in cells)


def matrix_compute(op, ta, tb=""):
    A = parse_matrix(ta)
    needs_b = op in ("add", "sub", "mul", "solve", "pow")
    B = parse_matrix(tb) if needs_b else None
    square = lambda M: M.shape[0] == M.shape[1]
    if op in ("add", "sub") and A.shape != B.shape:
        raise ValueError("Addition/subtraction ke liye A aur B ka size same hona chahiye")
    if op == "mul" and A.shape[1] != B.shape[0]:
        raise ValueError("Multiplication ke liye A ke columns = B ki rows hone chahiye")
    if op == "add":
        return matrix_str(A + B)
    if op == "sub":
        return matrix_str(A - B)
    if op == "mul":
        return matrix_str(A @ B)
    if op == "T":
        return matrix_str(A.T)
    if op == "rank":
        return "Rank = " + str(int(np.linalg.matrix_rank(A)))
    if not square(A):
        raise ValueError("A square matrix hona chahiye")
    if op == "det":
        return "det(A) = " + _cell(np.linalg.det(A))
    if op == "inv":
        if abs(np.linalg.det(A)) < 1e-12:
            raise ValueError("Matrix singular hai (det = 0), inverse nahi hai")
        return matrix_str(np.linalg.inv(A))
    if op == "eig":
        vals = np.linalg.eigvals(A)
        return "Eigenvalues:\n" + "\n".join(_cell(v) for v in vals)
    if op == "solve":
        rhs = B.reshape(-1, 1) if B.ndim == 1 else B
        if rhs.shape[0] != A.shape[0]:
            raise ValueError("Ax=b ke liye b mein A ki rows jitni values honi chahiye")
        return "x =\\n" + matrix_str(np.linalg.solve(A, rhs))
    if op == "pow":
        exponent = float(B[0][0])
        if not exponent.is_integer():
            raise ValueError("Matrix power ke liye integer exponent chahiye")
        return matrix_str(np.linalg.matrix_power(A, int(exponent)))
    raise ValueError("unknown operation")


# ---------- 1.5  Statistics ----------
def parse_numbers(text):
    return [float(x) for x in re.findall(r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?", text)]


def describe(data):
    n = len(data)
    if n == 0:
        raise ValueError("data bharein")
    lines = [f"Count            : {n}", f"Sum              : {fmt(clean(sum(data)))}",
             f"Mean             : {fmt(clean(statistics.mean(data)))}",
             f"Median           : {fmt(clean(statistics.median(data)))}"]
    modes = statistics.multimode(data)
    lines.append("Mode             : " + ("koi nahi (sab alag)" if len(modes) == n and n > 1
                                          else ", ".join(fmt(clean(m)) for m in modes)))
    lines += [f"Min / Max        : {fmt(clean(min(data)))} / {fmt(clean(max(data)))}",
              f"Range            : {fmt(clean(max(data) - min(data)))}",
              f"Variance (pop.)  : {fmt(clean(statistics.pvariance(data)))}",
              f"Std dev (pop.)   : {fmt(clean(statistics.pstdev(data)))}"]
    if n > 1:
        q = statistics.quantiles(data, n=4, method="inclusive")
        lines += [f"Variance (sample): {fmt(clean(statistics.variance(data)))}",
                  f"Std dev (sample) : {fmt(clean(statistics.stdev(data)))}",
                  f"Q1 / Q3          : {fmt(clean(q[0]))} / {fmt(clean(q[2]))}",
                  f"IQR              : {fmt(clean(q[2] - q[0]))}"]
    return "\n".join(lines)


def regression(xs, ys):
    if len(xs) != len(ys) or len(xs) < 2:
        raise ValueError("X aur Y mein barabar (kam se kam 2) values chahiye")
    mx, my = statistics.fmean(xs), statistics.fmean(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    syy = sum((y - my) ** 2 for y in ys)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    if sxx == 0:
        raise ValueError("X ki saari values same hain")
    b = sxy / sxx
    a = my - b * mx
    r = sxy / math.sqrt(sxx * syy) if syy else 0.0
    return (f"Linear regression:  y = {fmt(clean(a))} + {fmt(clean(b))}·x\n"
            f"Slope = {fmt(clean(b))}   Intercept = {fmt(clean(a))}\n"
            f"Correlation r = {fmt(clean(r))}   R² = {fmt(clean(r * r))}")


# ---------- 1.6  Unit converter ----------
CURRENCY = {"INR": 1.0, "USD": 85.0, "EUR": 92.0, "GBP": 108.0, "AED": 23.1,
            "SAR": 22.7, "JPY": 0.57, "AUD": 55.0, "CAD": 62.0, "SGD": 63.0}  # 1 unit = ? INR (sample)

UNITS = {
    "Length": {"mm": 0.001, "cm": 0.01, "m": 1, "km": 1000, "inch": 0.0254,
               "foot": 0.3048, "yard": 0.9144, "mile": 1609.344},
    "Mass": {"mg": 1e-6, "g": 1e-3, "kg": 1, "quintal": 100, "tonne": 1000,
             "ounce": 0.028349523125, "pound": 0.45359237},
    "Temperature": {"°C": None, "°F": None, "K": None},
    "Speed": {"m/s": 1, "km/h": 1 / 3.6, "mph": 0.44704, "knot": 1852 / 3600},
    "Area": {"cm²": 1e-4, "m²": 1, "sq ft": 0.09290304, "sq yard": 0.83612736,
             "hectare": 10000, "acre": 4046.8564224, "km²": 1e6},
    "Volume": {"mL": 0.001, "L": 1, "m³": 1000, "cup": 0.2365882365,
               "gallon (US)": 3.785411784, "gallon (UK)": 4.54609},
    "Time": {"second": 1, "minute": 60, "hour": 3600, "day": 86400,
             "week": 604800, "year": 31557600},
    "Data": {"bit": 0.125, "byte": 1, "KB": 1024, "MB": 1024 ** 2,
             "GB": 1024 ** 3, "TB": 1024 ** 4},
    "Currency": CURRENCY,
}


def convert(cat, value, from_u, to_u):
    if cat == "Temperature":
        c = (value if from_u == "°C" else (value - 32) * 5 / 9 if from_u == "°F"
             else value - 273.15)
        return c if to_u == "°C" else (c * 9 / 5 + 32 if to_u == "°F" else c + 273.15)
    u = UNITS[cat]
    return value * u[from_u] / u[to_u]


# ---------- 1.7  Programmer ----------
BASES = {"DEC": 10, "HEX": 16, "BIN": 2, "OCT": 8}


def parse_int_base(text, base):
    t = text.strip().replace("_", "").replace(" ", "").lower()
    if not t:
        raise ValueError("value khali hai")
    if t[0] in "+-":
        sign = -1 if t[0] == "-" else 1
        t = t[1:]
        if not t or t[0] in "+-":
            raise ValueError("invalid sign")
    else:
        sign = 1
    for p in ("0x", "0b", "0o"):
        if t.startswith(p):
            t = t[2:]
    n = int(t, BASES[base])
    return sign * n


def show_bases(n, bits=None):
    if bits and n < 0:
        n &= (1 << bits) - 1
    return f"DEC : {n}\nHEX : {n:X}\nBIN : {n:b}\nOCT : {n:o}"


def prog_op(op, a, b, bits=None):
    if op == "NOT" and not bits:
        bits = 32
    mask = (1 << bits) - 1 if bits else None
    table = {"AND": lambda: a & b, "OR": lambda: a | b, "XOR": lambda: a ^ b,
             "NAND": lambda: ~(a & b), "NOT": lambda: ~a,
             "<<": lambda: a << b, ">>": lambda: a >> b,
             "+": lambda: a + b, "−": lambda: a - b, "×": lambda: a * b,
             "÷ (int)": lambda: a // b, "MOD": lambda: a % b}
    if op in ("<<", ">>") and not (0 <= b <= 4096):
        raise ValueError("shift amount 0..4096 hona chahiye")
    r = table[op]()
    if mask is not None and op in ("AND", "OR", "XOR", "NAND", "NOT", "<<", ">>"):
        r &= mask
    return r


# ---------- 1.8  Dates ----------
def parse_date(s):
    s = s.strip()
    for f in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d", "%d.%m.%Y"):
        try:
            return dt.datetime.strptime(s, f).date()
        except ValueError:
            pass
    raise ValueError(f"date samajh nahi aayi: '{s}'  (format: YYYY-MM-DD ya DD-MM-YYYY)")


def ymd_diff(a, b):
    if a > b:
        a, b = b, a
    y, m, d = b.year - a.year, b.month - a.month, b.day - a.day
    if d < 0:
        m -= 1
        pm, py = (b.month - 1, b.year) if b.month > 1 else (12, b.year - 1)
        d += calendar.monthrange(py, pm)[1]
    if m < 0:
        y -= 1
        m += 12
    return y, m, d


def business_days(a, b):
    return sum(1 for i in range((b - a).days) if (a + dt.timedelta(i)).weekday() < 5)


def date_diff_text(a_s, b_s):
    a, b = parse_date(a_s), parse_date(b_s)
    if a > b:
        a, b = b, a
    days = (b - a).days
    y, m, d = ymd_diff(a, b)
    return (f"{a:%a, %d %b %Y}  →  {b:%a, %d %b %Y}\n\n"
            f"Kul din        : {days}  ({days // 7} hafte {days % 7} din)\n"
            f"Saal-mahine-din: {y} saal, {m} mahine, {d} din\n"
            f"Working days   : {business_days(a, b)}  (Mon-Fri)")


def date_shift(d, years=0, months=0, days=0, sign=1):
    total = d.year * 12 + (d.month - 1) + sign * (years * 12 + months)
    y, m = divmod(total, 12)
    m += 1
    day = min(d.day, calendar.monthrange(y, m)[1])
    return dt.date(y, m, day) + dt.timedelta(days=sign * days)


def age_text(dob_s, on_s):
    dob, on = parse_date(dob_s), parse_date(on_s)
    if dob > on:
        raise ValueError("Janm tithi 'aaj' se baad ki nahi ho sakti")
    y, m, d = ymd_diff(dob, on)
    nxt = dt.date(on.year, dob.month, min(dob.day, calendar.monthrange(on.year, dob.month)[1]))
    if nxt < on:
        ny = on.year + 1
        nxt = dt.date(ny, dob.month, min(dob.day, calendar.monthrange(ny, dob.month)[1]))
    return (f"Umar            : {y} saal, {m} mahine, {d} din\n"
            f"Kul din jiye    : {(on - dob).days}\n"
            f"Janm ka din     : {dob:%A}\n"
            f"Agla birthday   : {nxt:%d %b %Y} ({(nxt - on).days} din baad)")


# ---------- 1.9  Finance ----------
def inr(x):
    """Indian digit grouping: 1234567.5 -> ₹12,34,567.50"""
    sign = "-" if x < 0 else ""
    s = f"{abs(x):.2f}"
    whole, frac = s.split(".")
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        whole = ",".join(parts + [tail])
    return f"{sign}₹{whole}.{frac}"


def emi_calc(p, annual_rate, months):
    if not all(math.isfinite(float(v)) for v in (p, annual_rate, months)):
        raise ValueError("Loan values finite numbers hone chahiye")
    n = int(months)
    if p <= 0 or n <= 0 or annual_rate < 0:
        raise ValueError("Principal/tenure positive aur interest rate non-negative hona chahiye")
    r = annual_rate / 1200
    emi = p / n if r == 0 else p * r * (1 + r) ** n / ((1 + r) ** n - 1)
    return emi, emi * n, emi * n - p


def emi_schedule(p, annual_rate, months):
    emi, _, _ = emi_calc(p, annual_rate, months)
    r = annual_rate / 1200
    bal = p
    rows = []
    for m in range(1, int(months) + 1):
        interest = bal * r
        principal = emi - interest
        bal = max(bal - principal, 0)
        rows.append((m, interest, principal, bal))
    return rows


def sip_calc(monthly, annual_rate, years):
    if not all(math.isfinite(float(v)) for v in (monthly, annual_rate, years)):
        raise ValueError("SIP values finite numbers hone chahiye")
    if monthly <= 0 or annual_rate < 0 or years <= 0:
        raise ValueError("Monthly SIP aur years positive; return rate zero ya positive hona chahiye")
    n = int(round(years * 12))
    if n <= 0:
        raise ValueError("SIP duration kam se kam 1 month honi chahiye")
    i = annual_rate / 1200
    fv = monthly * n if i == 0 else monthly * (((1 + i) ** n - 1) / i) * (1 + i)
    invested = monthly * n
    return invested, fv - invested, fv


def gst_calc(amount, rate, inclusive):
    if not all(math.isfinite(float(v)) for v in (amount, rate)):
        raise ValueError("Amount aur GST rate finite numbers hone chahiye")
    if amount < 0 or rate < 0 or rate >= 10000:
        raise ValueError("Amount non-negative aur GST rate 0 se 10000% ke beech hona chahiye")
    if inclusive:
        base = amount * 100 / (100 + rate)
        gst = amount - base
        total = amount
    else:
        base = amount
        gst = amount * rate / 100
        total = amount + gst
    return base, gst, total


def interest_calc(p, rate, years, n):
    if not all(math.isfinite(float(v)) for v in (p, rate, years)):
        raise ValueError("Interest values finite numbers hone chahiye")
    if p <= 0 or rate < 0 or years <= 0 or int(n) <= 0:
        raise ValueError("Principal aur time positive; rate non-negative; compounding frequency 1 ya zyada honi chahiye")
    n = int(n)
    si = p * rate * years / 100
    amount = p * (1 + rate / (100 * n)) ** (n * years)
    return si, p + si, amount - p, amount


# ---------- 1.10  Voice text -> expression ----------
_SPOKEN = [("multiplied by", "×"), ("divided by", "÷"), ("raised to the power of", "^"),
           ("raised to the power", "^"), ("raised to", "^"), ("to the power of", "^"),
           ("to the power", "^"), ("square root of", "√"), ("plus", "+"), ("minus", "−"),
           ("times", "×"), ("into", "×"), ("over", "÷"), ("percent", "%"), ("point", "."),
           ("jod", "+"), ("ghata", "−"), ("guna", "×"), ("bhag", "÷")]


def spoken_to_expr(text):
    s = text.lower()
    for w, sym in _SPOKEN:
        s = re.sub(r"\b" + re.escape(w) + r"\b", f" {sym} ", s)
    s = re.sub(r"(?<=\d)\s*x\s*(?=\d)", " × ", s)
    s = re.sub(r"(?<=\d),(?=\d{3})", "", s)
    return re.sub(r"\s+", " ", s).strip()


# ---------- 1.11  Settings / history save ----------
CONFIG_PATH = Path.home() / ".advanced_calculator_pro.json"


def load_config():
    try:
        data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_config(data):
    try:
        CONFIG_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    except Exception:
        pass


# =====================================================================
#  PART 2 : GUI
# =====================================================================
