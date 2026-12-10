import json
import os
from flask import Flask, render_template, request, jsonify, redirect, url_for

app = Flask(__name__, template_folder='.')

ADMIN_PIN = "2026"
REFEREE_PIN = "1212"
DATA_FILE = "/tmp/tournament_data.json"


def load_data():
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return {
                    "teams": data.get("teams", []),
                    "matches": data.get("matches", []),
                    "next_team_id": data.get("next_team_id", 1),
                    "next_match_id": data.get("next_match_id", 1),
                }
        except Exception:
            pass
    return {"teams": [], "matches": [], "next_team_id": 1, "next_match_id": 1}


def save_data(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


@app.route('/')
def index():
    return redirect(url_for('admin_panel'))


@app.route('/admin')
def admin_panel():
    try:
        data = load_data()
        teams = list(reversed(data["teams"]))
        return render_template('admin.html', teams=teams, pin=ADMIN_PIN)
    except Exception as e:
        return f"خطأ في واجهة الإدارة: {e}", 500


@app.route('/teams')
def teams_panel():
    try:
        data = load_data()
        teams = list(reversed(data["teams"]))
        return render_template('teams.html', teams=teams, pin=ADMIN_PIN)
    except Exception as e:
        return f"خطأ في واجهة الثلاثيات: {e}", 500


@app.route('/referee')
def referee_panel():
    try:
        return render_template('referee.html', pin=REFEREE_PIN)
    except Exception as e:
        return f"خطأ في واجهة الحكم: {e}", 500


@app.route('/api/matches', methods=['GET'])
def get_matches():
    data = load_data()
    return jsonify(list(reversed(data["matches"])))


@app.route('/api/teams/bulk', methods=['POST'])
def add_teams_bulk():
    payload = request.get_json(silent=True) or {}
    names = payload.get('names', [])
    data = load_data()
    for name in names:
        clean_name = str(name).strip()
        if clean_name:
            data["teams"].append({"id": data["next_team_id"], "name": clean_name})
            data["next_team_id"] += 1
    save_data(data)
    return jsonify({"status": "ok"})


@app.route('/api/teams/clear', methods=['POST'])
def clear_teams():
    data = load_data()
    data["teams"] = []
    data["next_team_id"] = 1
    save_data(data)
    return jsonify({"status": "ok"})


@app.route('/api/matches/create', methods=['POST'])
def create_match():
    payload = request.get_json(silent=True) or {}
    data = load_data()
    match = {
        "id": data["next_match_id"],
        "round_name": payload.get("round_name", ""),
        "pitch_number": payload.get("pitch_number", "غير محدد"),
        "team1_name": payload.get("team1", ""),
        "team2_name": payload.get("team2", ""),
        "score1": 0,
        "score2": 0,
        "status": "جارية"
    }
    data["next_match_id"] += 1
    data["matches"].append(match)
    save_data(data)
    return jsonify({"status": "ok"})


@app.route('/api/matches/update/<int:match_id>', methods=['POST'])
def update_match(match_id):
    payload = request.get_json(silent=True) or {}
    data = load_data()
    for m in data["matches"]:
        if m["id"] == match_id:
            m["score1"] = int(payload.get("score1", m["score1"]))
            m["score2"] = int(payload.get("score2", m["score2"]))
            m["status"] = payload.get("status", m["status"])
            break
    save_data(data)
    return jsonify({"status": "ok"})


@app.route('/api/matches/delete/<int:match_id>', methods=['DELETE'])
def delete_match(match_id):
    data = load_data()
    data["matches"] = [m for m in data["matches"] if m["id"] != match_id]
    save_data(data)
    return jsonify({"status": "ok"})


if __name__ == '__main__':
    port = int(os.environ.get("PORT", 5000))
    app.run(host='0.0.0.0', port=port, debug=True)