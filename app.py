from flask import Flask, render_template, request, redirect, url_for, jsonify
import uuid
import json
from pathlib import Path

app = Flask(__name__)

# Simple in-memory session store for hackathon/demo
SESSIONS = {}

BASE_DIR = Path(__file__).parent
QUESTIONS_FILE = BASE_DIR / "questions.json"

with open(QUESTIONS_FILE, "r", encoding="utf-8") as f:
    QUESTIONS = json.load(f)


def init_session(role):
    sid = str(uuid.uuid4())
    pool = QUESTIONS.get(role, [])
    # start with basics first
    session = {
        "role": role,
        "id": sid,
        "pool": pool,
        "index": 0,
        "answers": [],
        "scores": [],
        "profile": {"technical": 0, "communication": 0, "problem_solving": 0},
    }
    SESSIONS[sid] = session
    return session


def evaluate_answer(question, answer):
    # Very simple heuristic evaluator for demo purposes
    text = answer.lower()
    technical_keywords = ["api", "database", "sql", "async", "thread", "optimization", "algorithm", "model", "training"]
    problem_keywords = ["edge", "case", "complexity", "trade-off", "performance", "scalability"]

    tech_score = sum(1 for k in technical_keywords if k in text)
    prob_score = sum(1 for k in problem_keywords if k in text)
    comm_score = min(5, max(1, len(text.split()) // 8))

    # normalize to 0-10
    tech = min(10, tech_score * 3)
    prob = min(10, prob_score * 3)
    comm = min(10, comm_score * 2)

    weighted = {
        "technical": tech,
        "problem_solving": prob,
        "communication": comm,
    }

    # simple qualitative feedback
    feedback = []
    if tech > 6:
        feedback.append("Strong technical detail")
    elif tech > 0:
        feedback.append("Needs deeper technical detail")
    else:
        feedback.append("Lacking technical details")

    if prob > 6:
        feedback.append("Good problem-solving and edge-case thinking")
    elif prob > 0:
        feedback.append("Consider discussing trade-offs and edge cases")
    else:
        feedback.append("No problem-solving details found")

    if comm > 6:
        feedback.append("Clear communicator")
    else:
        feedback.append("Could be clearer or more structured")

    total = (tech * 0.5) + (prob * 0.3) + (comm * 0.2)

    return {
        "weights": weighted,
        "score": round(total, 2),
        "feedback": feedback,
    }


@app.route("/")
def index():
    roles = list(QUESTIONS.keys())
    return render_template("index.html", roles=roles)


@app.route("/start", methods=["POST"])
def start():
    role = request.form.get("role")
    session = init_session(role)
    return redirect(url_for("interview", sid=session["id"]))


@app.route("/interview/<sid>")
def interview(sid):
    session = SESSIONS.get(sid)
    if not session:
        return "Session not found", 404
    idx = session["index"]
    if idx >= len(session["pool"]):
        return redirect(url_for("scorecard", sid=sid))
    q = session["pool"][idx]
    return render_template("interview.html", session=session, question=q, idx=idx)


@app.route("/answer/<sid>", methods=["POST"])
def answer(sid):
    session = SESSIONS.get(sid)
    if not session:
        return "Session not found", 404
    ans = request.form.get("answer", "")
    idx = session["index"]
    q = session["pool"][idx]
    eval_res = evaluate_answer(q, ans)
    session["answers"].append({"question": q, "answer": ans, "eval": eval_res})

    # update profile (simple average)
    for k, v in eval_res["weights"].items():
        session["profile"][k] = round(((session["profile"][k] * len(session["answers"])) + v) / len(session["answers"]), 2)

    session["scores"].append(eval_res["score"])

    # Adaptive follow-up logic
    # If total score low, insert a probing question next
    if eval_res["score"] < 6:
        probe = {
            "id": f"probe-{uuid.uuid4().hex[:6]}",
            "text": "Can you explain the trade-offs or edge-cases for your approach?",
            "difficulty": "followup",
            "competency": "problem_solving",
        }
        session["pool"].insert(idx + 1, probe)
    else:
        # if strong, optionally unlock advanced question (if available)
        # For demo, we skip complex unlocking and just continue
        pass

    session["index"] += 1
    return redirect(url_for("interview", sid=sid))


@app.route("/score/<sid>")
def scorecard(sid):
    session = SESSIONS.get(sid)
    if not session:
        return "Session not found", 404
    # overall decision
    avg = round(sum(session["scores"]) / len(session["scores"]) if session["scores"] else 0, 2)
    decision = "Recommend" if avg >= 7 else ("Consider" if avg >= 5 else "Not Recommended")
    return render_template("scorecard.html", session=session, average=avg, decision=decision)


if __name__ == "__main__":
    app.run(debug=True)
from flask import Flask, request, session, redirect, url_for, render_template_string
import random

app = Flask(__name__)
app.secret_key = "supersecretkey"

# Question bank with adaptive follow-ups
QUESTION_BANK = {
    "Frontend Developer": [
        {"q": "Explain the difference between React state and props.", "competency": "technical", "weight": 0.3,
         "followup": "Can you give a practical example from your projects?"},
        {"q": "How do you optimize a large web app for performance?", "competency": "problem-solving", "weight": 0.4,
         "followup": "What specific tools or techniques did you use?"},
        {"q": "Describe a time you collaborated with designers.", "competency": "communication", "weight": 0.3,
         "followup": "How did you resolve disagreements in that collaboration?"}
    ],
    "Backend Developer": [
        {"q": "Explain REST vs GraphQL.", "competency": "technical", "weight": 0.3,
         "followup": "Which one did you prefer in practice and why?"},
        {"q": "How do you handle database scaling?", "competency": "problem-solving", "weight": 0.4,
         "followup": "Can you share a real scaling challenge you solved?"},
        {"q": "Describe how you debug production issues.", "competency": "communication", "weight": 0.3,
         "followup": "How do you communicate debugging progress to non-technical stakeholders?"}
    ]
}

# Home page
HOME_HTML = """
<!DOCTYPE html>
<html>
<head><title>AI Interview</title></head>
<body style="font-family:Arial; background:#f3f4f6; text-align:center; padding:50px;">
  <h1>AI Interview</h1>
  <p>Adaptive questions & HR-grade scorecard</p>
  <form action="/start" method="post">
    <label>Select Role:</label>
    <select name="role" required>
      <option value="">--Choose--</option>
      <option>Frontend Developer</option>
      <option>Backend Developer</option>
    </select><br><br>
    <button type="submit">Start Interview</button>
  </form>
</body>
</html>
"""

# Interview page
INTERVIEW_HTML = """
<!DOCTYPE html>
<html>
<head><title>Interview</title></head>
<body style="font-family:Arial; background:#fff; padding:50px;">
  <h2>Question {{ idx }}:</h2>
  <p>{{ question.q }}</p>
  <form action="/answer" method="post">
    <textarea name="answer" rows="5" cols="60" required></textarea><br><br>
    <button type="submit">Submit Answer</button>
  </form>
</body>
</html>
"""

# Follow-up page
FOLLOWUP_HTML = """
<!DOCTYPE html>
<html>
<head><title>Follow-up</title></head>
<body style="font-family:Arial; background:#fff; padding:50px;">
  <h2>Follow-up Question:</h2>
  <p>{{ followup }}</p>
  <form action="/followup_answer" method="post">
    <textarea name="answer" rows="5" cols="60" required></textarea><br><br>
    <button type="submit">Submit Follow-up</button>
  </form>
</body>
</html>
"""

# Scorecard page
SCORECARD_HTML = """
<!DOCTYPE html>
<html>
<head>
  <title>Scorecard</title>
  <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
  <style>
    .bar {height:20px; background:#22c55e;}
    .container {width:300px; background:#ddd; margin:5px auto;}
  </style>
</head>
<body style="font-family:Arial; background:#f3f4f6; padding:50px; text-align:center;">
  <h1>Interview Scorecard</h1>
  <p>Role: {{ role }}</p>
  <p>Final Score: {{ score }}/100</p>
  <p>Decision: {{ decision }}</p>
  <h3>Competency Breakdown</h3>
  {% for comp, val in breakdown.items() %}
    <p>{{ comp }}: {{ val }}%</p>
    <div class="container"><div class="bar" style="width:{{ val }}%"></div></div>
  {% endfor %}
  <h3>Feedback</h3>
  <ul style="text-align:left; display:inline-block;">
    {% for fb in feedback %}
      <li>{{ fb }}</li>
    {% endfor %}
  </ul>
  <h3>Confidence Trend</h3>
  <canvas id="trendChart" width="400" height="200"></canvas>
  <script>
    const ctx = document.getElementById('trendChart');
    new Chart(ctx, {
      type: 'line',
      data: {
        labels: {{ labels|safe }},
        datasets: [{
          label: 'Answer Quality',
          data: {{ trend|safe }},
          borderColor: '#22c55e',
          fill: false
        }]
      }
    });
  </script>
  <br><br>
  <a href="/">Back to Home</a>
</body>
</html>
"""

@app.route("/")
def home():
    return render_template_string(HOME_HTML)

@app.route("/start", methods=["POST"])
def start():
    role = request.form.get("role")
    session["role"] = role
    session["answers"] = []
    session["followups"] = []
    session["questions"] = random.sample(QUESTION_BANK[role], len(QUESTION_BANK[role]))
    return redirect(url_for("interview"))

@app.route("/interview")
def interview():
    idx = len(session["answers"])
    if idx < len(session["questions"]):
        question = session["questions"][idx]
        return render_template_string(INTERVIEW_HTML, question=question, idx=idx+1)
    else:
        return redirect(url_for("scorecard"))

@app.route("/answer", methods=["POST"])
def answer():
    ans = request.form.get("answer")
    idx = len(session["answers"])
    question = session["questions"][idx]
    session["answers"].append(ans)
    # Adaptive follow-up: if answer is short, ask follow-up
    if len(ans) < 30:
        session["pending_followup"] = question["followup"]
        return render_template_string(FOLLOWUP_HTML, followup=question["followup"])
    return redirect(url_for("interview"))

@app.route("/followup_answer", methods=["POST"])
def followup_answer():
    ans = request.form.get("answer")
    session["followups"].append(ans)
    return redirect(url_for("interview"))

@app.route("/scorecard")
def scorecard():
    role = session["role"]
    questions = session["questions"]
    answers = session["answers"]
    followups = session.get("followups", [])

    total_score = 0
    feedback = []
    breakdown = {"technical":0, "problem-solving":0, "communication":0}
    trend = []
    labels = []

    for i, (q, ans) in enumerate(zip(questions, answers)):
        length_score = min(len(ans)/50, 1.0)
        weighted = length_score * q["weight"] * 100
        total_score += weighted
        breakdown[q["competency"]] += int(length_score * 100 * q["weight"])
        fb = f"Q: {q['q']} → {'Strong answer' if length_score > 0.7 else 'Needs more detail'}"
        feedback.append(fb)
        labels.append(f"Q{i+1}")
        trend.append(int(length_score*100))

    final_score = int(total_score)
    decision = "Recommended" if final_score >= 70 else "Not Recommended"

    return render_template_string(SCORECARD_HTML,
                                  role=role,
                                  score=final_score,
                                  feedback=feedback,
                                  decision=decision,
                                  breakdown=breakdown,
                                  trend=trend,
                                  labels=labels)

if __name__ == "__main__":
    app.run(debug=True)
