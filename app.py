from flask import Flask, render_template, request

from sql_assistant import generate_and_run, MAX_ROWS

app = Flask(__name__)


@app.route("/", methods=["GET", "POST"])
def index():
    ctx = {"question": "", "sql": None, "cols": [], "rows": [],
           "error": None, "max_rows": MAX_ROWS}

    if request.method == "POST":
        question = request.form.get("question", "").strip()
        ctx["question"] = question
        if question:
            try:
                sql, result, error = generate_and_run(question)
                ctx["sql"] = sql
                ctx["error"] = error
                if result is not None:
                    ctx["cols"], ctx["rows"] = result
            except Exception as e:   # e.g. Ollama not running, timeout
                ctx["error"] = f"Model call failed: {e}"

    return render_template("index.html", **ctx)


if __name__ == "__main__":
    app.run(debug=False)   # debug=True starts a reloader and runs the module twice