from flask import Flask, render_template, request, jsonify
import math
import calculator_core as c

app = Flask(__name__)

@app.get("/")
def home():
    return render_template("index.html")

def required(data, *keys):
    for key in keys:
        if key not in data or data[key] is None or str(data[key]).strip() == "":
            raise ValueError("Please fill: " + ", ".join(keys))
    return [data[k] for k in keys]

@app.post("/api/calculate")
def calculate():
    d = request.get_json(silent=True) or {}
    action = d.get("action", "")
    try:
        if action == "calculator":
            expr = str(d.get("expression", "")).strip()
            if not expr:
                raise ValueError("Expression likhiye.")
            ans = float(d.get("ans", 0) or 0)
            value = c.evaluate(expr, deg=(d.get("angle") != "RAD"), ans=ans,
                               variables={}, cplx=bool(d.get("complex_mode", False)))
            return jsonify(ok=True, result=c.fmt(value))

        if action == "statistics":
            values = c.parse_numbers(str(d.get("data", "")))
            return jsonify(ok=True, result=c.describe(values))

        if action == "algebra":
            op = d.get("operation", "solve")
            expr = str(d.get("expression", ""))
            var = str(d.get("variable", "x") or "x")
            if op == "solve":
                result = c.sym_solve(expr, var)
            elif op == "differentiate":
                result = c.sym_diff(expr, var, str(d.get("order", "1")))
            elif op == "integrate":
                result = c.sym_integrate(expr, var)
            elif op == "definite_integral":
                result = c.sym_def_integrate(expr, var, str(d.get("a", "")), str(d.get("b", "")))
            elif op == "limit":
                result = c.sym_limit(expr, var, str(d.get("point", "")), str(d.get("direction", "+-")))
            elif op in ("simplify", "expand", "factor"):
                result = c.sym_simplify(expr, op)
            else:
                raise ValueError("Unknown algebra operation.")
            return jsonify(ok=True, result=result)

        if action == "matrix":
            result = c.matrix_compute(str(d.get("operation", "det")),
                                      str(d.get("matrix_a", "")),
                                      str(d.get("matrix_b", "")))
            return jsonify(ok=True, result=result)

        if action == "convert":
            cat, value, from_u, to_u = required(d, "category", "value", "from_unit", "to_unit")
            result = c.convert(str(cat), float(value), str(from_u), str(to_u))
            return jsonify(ok=True, result=c.fmt(result))

        if action == "programmer":
            op = str(d.get("operation", "AND"))
            base_a = str(d.get("base_a", "DEC"))
            base_b = str(d.get("base_b", "DEC"))
            a = c.parse_int_base(str(d.get("a", "0")), base_a)
            b = c.parse_int_base(str(d.get("b", "0")), base_b)
            bits = int(d.get("bits") or 0) or None
            result = c.prog_op(op, a, b, bits)
            return jsonify(ok=True, result=c.show_bases(result, bits))

        if action == "dates":
            op = d.get("operation", "difference")
            if op == "age":
                result = c.age_text(str(d.get("dob", "")), str(d.get("on_date", "")))
            elif op == "shift":
                date = c.parse_date(str(d.get("date", "")))
                result = str(c.date_shift(date, int(d.get("years", 0)), int(d.get("months", 0)),
                                          int(d.get("days", 0)), int(d.get("sign", 1))))
            else:
                result = c.date_diff_text(str(d.get("date_a", "")), str(d.get("date_b", "")))
            return jsonify(ok=True, result=result)

        if action == "finance":
            op = d.get("operation", "emi")
            if op == "emi":
                vals = required(d, "principal", "rate", "months")
                emi, total, interest = c.emi_calc(float(vals[0]), float(vals[1]), float(vals[2]))
                result = f"Monthly EMI: {c.inr(emi)}\\nTotal Payment: {c.inr(total)}\\nTotal Interest: {c.inr(interest)}"
            elif op == "sip":
                vals = required(d, "monthly", "rate", "years")
                invested, gain, future = c.sip_calc(float(vals[0]), float(vals[1]), float(vals[2]))
                result = f"Invested: {c.inr(invested)}\\nEstimated Gain: {c.inr(gain)}\\nFuture Value: {c.inr(future)}\\n\\nIllustrative calculation only; returns are not guaranteed."
            elif op == "gst":
                vals = required(d, "amount", "rate")
                base, tax, total = c.gst_calc(float(vals[0]), float(vals[1]), bool(d.get("inclusive")))
                result = f"Base Amount: {c.inr(base)}\\nGST: {c.inr(tax)}\\nTotal: {c.inr(total)}"
            elif op == "interest":
                vals = required(d, "principal", "rate", "years", "frequency")
                si, si_total, ci, ci_total = c.interest_calc(float(vals[0]), float(vals[1]), float(vals[2]), int(vals[3]))
                result = f"Simple Interest: {c.inr(si)}\\nSimple Amount: {c.inr(si_total)}\\nCompound Interest: {c.inr(ci)}\\nCompound Amount: {c.inr(ci_total)}"
            else:
                raise ValueError("Unknown finance operation.")
            return jsonify(ok=True, result=result)

        if action == "graph":
            expr = str(d.get("expression", "x"))
            xmin, xmax = float(d.get("xmin", -10)), float(d.get("xmax", 10))
            xs, ys = c.sample_function(expr, xmin, xmax, n=300)
            points = [{"x": x, "y": (y if math.isfinite(y) else None)} for x, y in zip(xs, ys)]
            return jsonify(ok=True, points=points)

        if action == "voice_text":
            return jsonify(ok=True, result=c.spoken_to_expr(str(d.get("text", ""))))

        raise ValueError("Unknown request.")
    except Exception as exc:
        return jsonify(ok=False, error=str(exc)), 400

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
