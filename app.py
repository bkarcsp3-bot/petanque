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
        "knockout": {
            "enabled": False,
            "team_count": 4,
            "slots": [],
            "rounds": [],
            "champion": "",
        },
        "matches": [],
        "next_team_id": 1,
        "next_match_id": 1,
    }


def load_data():
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                ko = data.get("knockout") or {}
                return {
                    "teams": data.get("teams", []),
                    "brackets": data.get("brackets", []),
                    "knockout": {
                        "enabled": bool(ko.get("enabled", False)),
                        "team_count": int(ko.get("team_count", 4)),
                        "slots": ko.get("slots", []),
                        "rounds": ko.get("rounds", []),
                        "champion": ko.get("champion", ""),
                    },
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


def next_power_of_two(n):
    n = max(2, int(n))
    p = 1
    while p < n:
        p *= 2
    return p


def ko_round_name(total_slots, round_index):
    remaining = total_slots // (2 ** round_index)
    if remaining == 2:
        return "النهائي"
    if remaining == 4:
        return "نصف النهائي"
    if remaining == 8:
        return "ربع النهائي"
    if remaining == 16:
        return "ثمن النهائي"
    return f"إقصائيات - دور {round_index + 1}"


def build_knockout_rounds(team_count, slots, next_match_id_ref):
    slots_count = next_power_of_two(team_count)
    padded_slots = [str(slots[i]).strip() if i < len(slots) else "" for i in range(slots_count)]
    total_rounds = int(math.log2(slots_count))
    rounds = []

    for r_idx in range(total_rounds):
        num_matches = slots_count // (2 ** (r_idx + 1))
        r_name = ko_round_name(slots_count, r_idx)
        r_matches = []
        for m_idx in range(num_matches):
            mid = next_match_id_ref[0]
            next_match_id_ref[0] += 1
            t1 = padded_slots[m_idx * 2] if r_idx == 0 else ""
            t2 = padded_slots[m_idx * 2 + 1] if r_idx == 0 else ""
            status = "جارية" if (t1 and t2) else "بانتظار الثلاثيات"
            r_matches.append({
                "id": mid,
                "bracket_id": 0,
                "bracket_name": "الإقصائيات",
                "side": "knockout",
                "round_index": r_idx,
                "match_index": m_idx,
                "round_name": r_name,
                "code_label": f"KO {r_idx + 1}-{m_idx + 1}",
                "pitch_number": f"ملعب {m_idx + 1}",
                "team1_name": t1,
                "team2_name": t2,
                "score1": 0,
                "score2": 0,
                "winner_name": "",
                "loser_name": "",
                "status": status,
            })
        rounds.append({"round_index": r_idx, "round_name": r_name, "matches": r_matches})

    return slots_count, padded_slots, rounds


def create_match_node(match_id, bracket_id, bracket_name, side, stage_name, round_idx, match_idx, code_label, pitch_num):
    return {
        "id": match_id,
        "bracket_id": bracket_id,
        "bracket_name": bracket_name,
        "side": side,
        "round_index": round_idx,
        "match_index": match_idx,
        "round_name": stage_name,
        "code_label": code_label,
        "pitch_number": pitch_num,
        "team1_name": "",
        "team2_name": "",
        "score1": 0,
        "score2": 0,
        "winner_name": "",
        "loser_name": "",
        "status": "بانتظار الثلاثيات",
    }


def build_dual_side_bracket(bracket_id, bracket_name, team_count, next_match_id_ref):
    slots_count = next_power_of_two(team_count)
    num_initial_matches = max(1, slots_count // 2)

    main_matches = []
    for i in range(num_initial_matches):
        mid = next_match_id_ref[0]
        next_match_id_ref[0] += 1
        main_matches.append(
            create_match_node(
                mid, bracket_id, bracket_name, "main",
                "المواجهات", 0, i, f"T {i + 1:02d}", f"ملعب {i + 1}"
            )
        )

    right_rounds = []
    curr_right = num_initial_matches
    r_idx = 0
    while curr_right >= 2:
        next_count = curr_right // 2
        r_matches = []
        for m_i in range(next_count):
            mid = next_match_id_ref[0]
            next_match_id_ref[0] += 1
            r_matches.append(
                create_match_node(
                    mid, bracket_id, bracket_name, "right_winners",
                    f"يمين - دور {r_idx + 1}", r_idx, m_i, f"R{r_idx + 1}-{m_i + 1}", f"ملعب {m_i + 1}"
                )
            )
        right_rounds.append({"round_index": r_idx, "round_name": f"يمين - دور {r_idx + 1}", "matches": r_matches})
        curr_right = next_count
        r_idx += 1

    left_rounds = []
    curr_left = num_initial_matches
    l_idx = 0
    while curr_left >= 2:
        next_count = curr_left // 2
        l_matches = []
        for m_i in range(next_count):
            mid = next_match_id_ref[0]
            next_match_id_ref[0] += 1
            l_matches.append(
                create_match_node(
                    mid, bracket_id, bracket_name, "left_losers",
                    f"يسار - دور {l_idx + 1}", l_idx, m_i, f"L{l_idx + 1}-{m_i + 1}", f"ملعب {m_i + 1}"
                )
            )
        left_rounds.append({"round_index": l_idx, "round_name": f"يسار - دور {l_idx + 1}", "matches": l_matches})
        curr_left = next_count
        l_idx += 1

    return {
        "id": bracket_id,
        "name": bracket_name,
        "team_count": int(team_count),
        "slots_count": slots_count,
        "slots": [""] * slots_count,
        "main_matches": main_matches,
        "right_rounds": right_rounds,
        "left_rounds": left_rounds,
        "qualifier_01": "",
        "qualifier_02": "",
    }


def iter_all_bracket_matches(bracket):
    for m in bracket.get("main_matches", []):
        yield m
    for r in bracket.get("right_rounds", []):
        for m in r.get("matches", []):
            yield m
    for r in bracket.get("left_rounds", []):
        for m in r.get("matches", []):
            yield m


def sync_matches_from_brackets(data):
    flat = []
    for b in data.get("brackets", []):
        for m in iter_all_bracket_matches(b):
            t1 = (m.get("team1_name") or "").strip()
            t2 = (m.get("team2_name") or "").strip()
            if m.get("status") == "منتهية":
                flat.append(m)
            elif t1 and t2:
                m["status"] = "جارية"
                flat.append(m)
            else:
                m["status"] = "بانتظار الثلاثيات"
                flat.append(m)

    ko = data.get("knockout") or {}
    for r in ko.get("rounds", []):
        for m in r.get("matches", []):
            t1 = (m.get("team1_name") or "").strip()
            t2 = (m.get("team2_name") or "").strip()
            if m.get("status") == "منتهية":
                flat.append(m)
            elif t1 and t2:
                m["status"] = "جارية"
                flat.append(m)
            else:
                m["status"] = "بانتظار الثلاثيات"
                flat.append(m)

    data["matches"] = flat


def assign_team_to_target_match(tm, target_slot, team_name):
    team_name = (team_name or "").strip()
    if not team_name or tm.get("status") == "منتهية":
        return

    t1 = (tm.get("team1_name") or "").strip()
    t2 = (tm.get("team2_name") or "").strip()
    if team_name in (t1, t2):
        return

    if target_slot == 1:
        if not t1:
            tm["team1_name"] = team_name
        elif not t2:
            tm["team2_name"] = team_name
    elif target_slot == 2:
        if not t2:
            tm["team2_name"] = team_name
        elif not t1:
            tm["team1_name"] = team_name

    if (tm.get("team1_name") or "").strip() and (tm.get("team2_name") or "").strip():
        tm["status"] = "جارية"
    else:
        tm["status"] = "بانتظار الثلاثيات"


def place_into_round_list(rounds_list, round_idx, match_idx, team_name):
    team_name = (team_name or "").strip()
    if not team_name or round_idx < 0 or round_idx >= len(rounds_list):
        return
    target_match_idx = match_idx // 2
    target_slot = 1 if (match_idx % 2 == 0) else 2
    matches_in_round = rounds_list[round_idx].get("matches", [])
    if target_match_idx < len(matches_in_round):
        assign_team_to_target_match(matches_in_round[target_match_idx], target_slot, team_name)


def place_loser_into_left_bracket(bracket, loser_name, source_match_idx=0):
    loser_name = (loser_name or "").strip()
    if not loser_name:
        return
    left_rounds = bracket.get("left_rounds", [])
    if not left_rounds:
        return

    first_left_matches = left_rounds[0].get("matches", [])
    preferred_match_idx = min(max(0, source_match_idx // 2), max(0, len(first_left_matches) - 1))
    preferred_slot = 1 if (source_match_idx % 2 == 0) else 2

    if first_left_matches:
        assign_team_to_target_match(first_left_matches[preferred_match_idx], preferred_slot, loser_name)
        lm = first_left_matches[preferred_match_idx]
        if loser_name in ((lm.get("team1_name") or "").strip(), (lm.get("team2_name") or "").strip()):
            return

    for r in left_rounds:
        for lm in r.get("matches", []):
            if lm.get("status") == "منتهية":
                continue
            if not (lm.get("team1_name") or "").strip():
                assign_team_to_target_match(lm, 1, loser_name)
                return
            if not (lm.get("team2_name") or "").strip():
                assign_team_to_target_match(lm, 2, loser_name)
                return


def route_match_outcomes(bracket, m, winner_name, loser_name):
    side = m.get("side")
    r_idx = int(m.get("round_index", 0))
    m_idx = int(m.get("match_index", 0))

    if side == "main":
        right_rounds = bracket.get("right_rounds", [])
        if right_rounds:
            place_into_round_list(right_rounds, 0, m_idx, winner_name)
        else:
            bracket["qualifier_01"] = winner_name

        place_loser_into_left_bracket(bracket, loser_name, m_idx)

    elif side == "right_winners":
        r_rounds = bracket.get("right_rounds", [])
        if r_idx + 1 < len(r_rounds):
            place_into_round_list(r_rounds, r_idx + 1, m_idx, winner_name)
        else:
            bracket["qualifier_01"] = winner_name
        place_loser_into_left_bracket(bracket, loser_name, m_idx)

    elif side == "left_losers":
        l_rounds = bracket.get("left_rounds", [])
        if l_idx + 1 < len(l_rounds):
            place_into_round_list(l_rounds, l_idx + 1, m_idx, winner_name)
        else:
            bracket["qualifier_02"] = winner_name


def route_knockout_outcome(ko, m, winner_name):
    rounds = ko.get("rounds", [])
    r_idx = int(m.get("round_index", 0))
    m_idx = int(m.get("match_index", 0))
    if r_idx + 1 < len(rounds):
        place_into_round_list(rounds, r_idx + 1, m_idx, winner_name)
    else:
        ko["champion"] = winner_name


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


@app.route('/results')
@app.route('/board')
def results_viewer():
    try:
        return render_template('viewer.html')
    except Exception as e:
        return f"خطأ في شاشة عرض النتائج: {e}", 500


@app.route('/api/state', methods=['GET'])
def get_state():
    data = load_data()
    sync_matches_from_brackets(data)
    save_data(data)
    return jsonify({
        "teams": data["teams"],
        "brackets": data["brackets"],
        "knockout": data["knockout"],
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
        b_name = f"جدول رقم {b_id:02d}"
        brackets.append(build_dual_side_bracket(b_id, b_name, teams_per_bracket, next_id_ref))

    data["brackets"] = brackets
    data["next_match_id"] = next_id_ref[0]
    sync_matches_from_brackets(data)
    save_data(data)
    return jsonify({"status": "ok", "brackets": brackets})


@app.route('/api/brackets/<int:bracket_id>/reserve', methods=['POST'])
def reserve_bracket_teams(bracket_id):
    payload = request.get_json(silent=True) or {}
    slots_input = payload.get("slots", [])

    data = load_data()
    target = next((b for b in data["brackets"] if b["id"] == bracket_id), None)
    if not target:
        return jsonify({"status": "error", "message": "الجدول غير موجود"}), 404

    slots_count = target["slots_count"]
    cleaned_slots = [str(slots_input[i]).strip() if i < len(slots_input) else "" for i in range(slots_count)]
    target["slots"] = cleaned_slots
    target["qualifier_01"] = ""
    target["qualifier_02"] = ""

    for r in target.get("right_rounds", []):
        for rm in r.get("matches", []):
            rm["team1_name"] = ""
            rm["team2_name"] = ""
            rm["score1"] = 0
            rm["score2"] = 0
            rm["winner_name"] = ""
            rm["loser_name"] = ""
            rm["status"] = "بانتظار الثلاثيات"

    for r in target.get("left_rounds", []):
        for lm in r.get("matches", []):
            lm["team1_name"] = ""
            lm["team2_name"] = ""
            lm["score1"] = 0
            lm["score2"] = 0
            lm["winner_name"] = ""
            lm["loser_name"] = ""
            lm["status"] = "بانتظار الثلاثيات"

    for m_idx, m in enumerate(target.get("main_matches", [])):
        t1 = cleaned_slots[m_idx * 2] if m_idx * 2 < len(cleaned_slots) else ""
        t2 = cleaned_slots[m_idx * 2 + 1] if m_idx * 2 + 1 < len(cleaned_slots) else ""
        m["team1_name"] = t1
        m["team2_name"] = t2
        m["score1"] = 0
        m["score2"] = 0
        m["winner_name"] = ""
        m["loser_name"] = ""
        m["status"] = "جارية" if (t1 and t2) else "بانتظار الثلاثيات"

    sync_matches_from_brackets(data)
    save_data(data)
    return jsonify({"status": "ok"})


@app.route('/api/knockout/setup', methods=['POST'])
def setup_knockout():
    payload = request.get_json(silent=True) or {}
    team_count = max(2, min(256, int(payload.get("team_count", 4))))
    slots = payload.get("slots") or []

    data = load_data()
    next_id_ref = [data.get("next_match_id", 1)]
    slots_count, padded_slots, rounds = build_knockout_rounds(team_count, slots, next_id_ref)

    data["knockout"] = {
        "enabled": True,
        "team_count": team_count,
        "slots_count": slots_count,
        "slots": padded_slots,
        "rounds": rounds,
        "champion": "",
    }
    data["next_match_id"] = next_id_ref[0]
    sync_matches_from_brackets(data)
    save_data(data)
    return jsonify({"status": "ok", "knockout": data["knockout"]})


@app.route('/api/matches/update/<int:match_id>', methods=['POST'])
def update_match(match_id):
    payload = request.get_json(silent=True) or {}
    data = load_data()
    s1 = int(payload.get("score1", 0))
    s2 = int(payload.get("score2", 0))
    status = payload.get("status", "جارية")
    chosen_winner = (payload.get("winner_name") or "").strip()

    for b in data.get("brackets", []):
        for m in iter_all_bracket_matches(b):
            if m["id"] == match_id:
                m["score1"] = s1
                m["score2"] = s2
                m["status"] = status
                if status == "منتهية":
                    t1 = (m.get("team1_name") or "").strip()
                    t2 = (m.get("team2_name") or "").strip()
                    if s1 > s2:
                        winner = t1
                        loser = t2
                    elif s2 > s1:
                        winner = t2
                        loser = t1
                    else:
                        winner = chosen_winner if chosen_winner in (t1, t2) else t1
                        loser = t2 if winner == t1 else t1

                    m["winner_name"] = winner
                    m["loser_name"] = loser
                    route_match_outcomes(b, m, winner, loser)

                sync_matches_from_brackets(data)
                save_data(data)
                return jsonify({"status": "ok", "score1": s1, "score2": s2, "match_status": m["status"]})

    ko = data.get("knockout") or {}
    for r in ko.get("rounds", []):
        for m in r.get("matches", []):
            if m["id"] == match_id:
                m["score1"] = s1
                m["score2"] = s2
                m["status"] = status
                if status == "منتهية":
                    t1 = (m.get("team1_name") or "").strip()
                    t2 = (m.get("team2_name") or "").strip()
                    if s1 > s2:
                        winner = t1
                        loser = t2
                    elif s2 > s1:
                        winner = t2
                        loser = t1
                    else:
                        winner = chosen_winner if chosen_winner in (t1, t2) else t1
                        loser = t2 if winner == t1 else t1

                    m["winner_name"] = winner
                    m["loser_name"] = loser
                    route_knockout_outcome(ko, m, winner)

                sync_matches_from_brackets(data)
                save_data(data)
                return jsonify({"status": "ok", "score1": s1, "score2": s2, "match_status": m["status"]})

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

    ko = payload.get("knockout") or {}
    save_data({
        "teams": payload.get("teams", []),
        "brackets": payload.get("brackets", []),
        "knockout": {
            "enabled": bool(ko.get("enabled", False)),
            "team_count": int(ko.get("team_count", 4)),
            "slots": ko.get("slots", []),
            "rounds": ko.get("rounds", []),
            "champion": ko.get("champion", ""),
        },
        "matches": payload.get("matches", []),
        "next_team_id": int(payload.get("next_team_id", 1)),
        "next_match_id": int(payload.get("next_match_id", 1)),
    })
    return jsonify({"status": "ok"})


if __name__ == '__main__':
    port = int(os.environ.get("PORT", 5000))
    app.run(host='0.0.0.0', port=port, debug=True)