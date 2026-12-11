import json
import math
import os
from flask import Flask, render_template, request, jsonify, redirect, url_for, Response

app = Flask(__name__, template_folder='.')

ADMIN_PIN = "2026"
REFEREE_PIN = "1212"
DATA_FILE = "/tmp/tournament_data.json"


def empty_state():
    return {
        "teams": [],
        "brackets": [],
        "matches": [],
        "next_team_id": 1,
        "next_match_id": 1,
    }


def load_data():
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return {
                    "teams": data.get("teams", []),
                    "brackets": data.get("brackets", []),
                    "matches": data.get("matches", []),
                    "next_team_id": int(data.get("next_team_id", 1)),
                    "next_match_id": int(data.get("next_match_id", 1)),
                }
        except Exception:
            pass
    return empty_state()


def save_data(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def round_label(total_slots, round_index):
    remaining_teams = total_slots // (2 ** round_index)
    if remaining_teams == 2:
        return "النهائي"
    if remaining_teams == 4:
        return "نصف النهائي"
    if remaining_teams == 8:
        return "ربع النهائي"
    if remaining_teams == 16:
        return "ثمن النهائي"
    return f"الدور {round_index + 1}"


def next_power_of_two(n):
    n = max(2, int(n))
    p = 1
    while p < n:
        p *= 2
    return p


def build_bracket_structure(bracket_id, bracket_name, team_count, next_match_id_ref):
    slots_count = next_power_of_two(team_count)
    total_rounds = int(math.log2(slots_count))
    slots = [""] * slots_count
    rounds = []

    for r_idx in range(total_rounds):
        num_matches = slots_count // (2 ** (r_idx + 1))
        r_name = round_label(slots_count, r_idx)
        r_matches = []
        for m_idx in range(num_matches):
            match_id = next_match_id_ref[0]
            next_match_id_ref[0] += 1
            m_obj = {
                "id": match_id,
                "bracket_id": bracket_id,
                "bracket_name": bracket_name,
                "round_index": r_idx,
                "match_index": m_idx,
                "round_name": r_name,
                "pitch_number": f"ملعب {m_idx + 1}",
                "team1_name": "",
                "team2_name": "",
                "score1": 0,
                "score2": 0,
                "winner_name": "",
                "status": "بانتظار الثلاثيات",
            }
            r_matches.append(m_obj)
        rounds.append({"round_index": r_idx, "round_name": r_name, "matches": r_matches})

    return {
        "id": bracket_id,
        "name": bracket_name,
        "team_count": int(team_count),
        "slots_count": slots_count,
        "slots": slots,
        "rounds": rounds,
    }


def sync_matches_from_brackets(data):
    flat = []
    for b in data.get("brackets", []):
        for r in b.get("rounds", []):
            for m in r.get("matches", []):
                t1 = (m.get("team1_name") or "").strip()
                t2 = (m.get("team2_name") or "").strip()
                if t1 and t2:
                    if m.get("status") == "بانتظار الثلاثيات":
                        m["status"] = "جارية"
                    flat.append(m)
                else:
                    if m.get("status") != "منتهية":
                        m["status"] = "بانتظار الثلاثيات"
    data["matches"] = flat


def advance_winner_in_bracket(bracket, round_index, match_index, winner_name):
    rounds = bracket.get("rounds", [])
    if round_index + 1 >= len(rounds):
        return
    next_round = rounds[round_index + 1]
    next_match_idx = match_index // 2
    target_slot = 1 if (match_index % 2 == 0) else 2
    if next_match_idx < len(next_round.get("matches", [])):
        nm = next_round["matches"][next_match_idx]
        if target_slot == 1:
            nm["team1_name"] = winner_name
        else:
            nm["team2_name"] = winner_name
        if nm["team1_name"] and nm["team2_name"] and nm["status"] == "بانتظار الثلاثيات":
            nm["status"] = "جارية"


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


@app.route('/api/state', methods=['GET'])
def get_state():
    data = load_data()
    sync_matches_from_brackets(data)
    save_data(data)
    return jsonify({
        "teams": data["teams"],
        "brackets": data["brackets"],
        "matches": list(reversed(data["matches"])),
    })


@app.route('/api/matches', methods=['GET'])
def get_matches():
    data = load_data()
    sync_matches_from_brackets(data)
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


@app.route('/api/brackets/setup', methods=['POST'])
def setup_brackets():
    payload = request.get_json(silent=True) or {}
    num_brackets = max(1, min(16, int(payload.get("num_brackets", 1))))
    teams_per_bracket = max(2, min(64, int(payload.get("teams_per_bracket", 8))))

    data = load_data()
    next_id_ref = [data.get("next_match_id", 1)]
    brackets = []
    for idx in range(num_brackets):
        b_id = idx + 1
        b_name = f"جدول {b_id:02d}"
        brackets.append(build_bracket_structure(b_id, b_name, teams_per_bracket, next_id_ref))

    data["brackets"] = brackets
    data["next_match_id"] = next_id_ref[0]
    sync_matches_from_brackets(data)
    save_data(data)
    return jsonify({"status": "ok", "brackets": brackets})


@app.route('/api/brackets/<int:bracket_id>/reserve', methods=['POST'])
def reserve_bracket_teams(bracket_id):
    payload = request.get_json(silent=True) or {}
    slots_input = payload.get("slots", [])
    pitches_input = payload.get("pitches", [])

    data = load_data()
    target = next((b for b in data["brackets"] if b["id"] == bracket_id), None)
    if not target:
        return jsonify({"status": "error", "message": "الجدول غير موجود"}), 404

    slots_count = target["slots_count"]
    cleaned_slots = [str(slots_input[i]).strip() if i < len(slots_input) else "" for i in range(slots_count)]
    target["slots"] = cleaned_slots

    for name in cleaned_slots:
        if name and not any(t["name"] == name for t in data["teams"]):
            data["teams"].append({"id": data["next_team_id"], "name": name})
            data["next_team_id"] += 1

    r0 = target["rounds"][0]
    for m_idx, m in enumerate(r0["matches"]):
        t1 = cleaned_slots[m_idx * 2]
        t2 = cleaned_slots[m_idx * 2 + 1]
        m["team1_name"] = t1
        m["team2_name"] = t2
        if m_idx < len(pitches_input) and str(pitches_input[m_idx]).strip():
            m["pitch_number"] = str(pitches_input[m_idx]).strip()
        if t1 and t2 and m["status"] == "بانتظار الثلاثيات":
            m["status"] = "جارية"

    sync_matches_from_brackets(data)
    save_data(data)
    return jsonify({"status": "ok"})


@app.route('/api/matches/update/<int:match_id>', methods=['POST'])
def update_match(match_id):
    payload = request.get_json(silent=True) or {}
    data = load_data()
    s1 = int(payload.get("score1", 0))
    s2 = int(payload.get("score2", 0))
    status = payload.get("status", "جارية")
    chosen_winner = (payload.get("winner_name") or "").strip()

    for b in data["brackets"]:
        for r in b["rounds"]:
            for m in r["matches"]:
                if m["id"] == match_id:
                    m["score1"] = s1
                    m["score2"] = s2
                    m["status"] = status
                    if status == "منتهية":
                        if s1 > s2:
                            winner = m["team1_name"]
                        elif s2 > s1:
                            winner = m["team2_name"]
                        else:
                            winner = chosen_winner if chosen_winner in (m["team1_name"], m["team2_name"]) else m["team1_name"]
                        m["winner_name"] = winner
                        advance_winner_in_bracket(b, r["round_index"], m["match_index"], winner)
                    sync_matches_from_brackets(data)
                    save_data(data)
                    return jsonify({"status": "ok"})

    return jsonify({"status": "error", "message": "المقابلة غير موجودة"}), 404


@app.route('/api/tournament/reset', methods=['POST'])
def reset_tournament():
    payload = request.get_json(silent=True) or {}
    keep_teams = bool(payload.get("keep_teams", False))
    data = load_data()
    new_data = empty_state()
    if keep_teams:
        new_data["teams"] = data.get("teams", [])
        new_data["next_team_id"] = data.get("next_team_id", 1)
    save_data(new_data)
    return jsonify({"status": "ok"})


@app.route('/api/tournament/export', methods=['GET'])
def export_tournament():
    data = load_data()
    content = json.dumps(data, ensure_ascii=False, indent=2)
    return Response(
        content,
        mimetype="application/json; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=petanque_kheither_backup.json"}
    )


@app.route('/api/tournament/import', methods=['POST'])
def import_tournament():
    payload = request.get_json(silent=True) or {}
    if not isinstance(payload.get("teams"), list) or not isinstance(payload.get("brackets"), list):
        return jsonify({"status": "error", "message": "صيغة ملف النسخة الاحتياطية غير صحيحة"}), 400

    save_data({
        "teams": payload.get("teams", []),
        "brackets": payload.get("brackets", []),
        "matches": payload.get("matches", []),
        "next_team_id": int(payload.get("next_team_id", 1)),
        "next_match_id": int(payload.get("next_match_id", 1)),
    })
    return jsonify({"status": "ok"})


if __name__ == '__main__':
    port = int(os.environ.get("PORT", 5000))
    app.run(host='0.0.0.0', port=port, debug=True)