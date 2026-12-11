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
                    mid, bracket_id, bracket_name, "right_side",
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
                    mid, bracket_id, bracket_name, "left_side",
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


def place_into_round_list(rounds_list, round_idx, match_idx, team_name, slot_override=None):
    team_name = (team_name or "").strip()
    if not team_name or round_idx < 0 or round_idx >= len(rounds_list):
        return
    target_match_idx = match_idx // 2
    target_slot = slot_override if slot_override in (1, 2) else (1 if (match_idx % 2 == 0) else 2)
    matches_in_round = rounds_list[round_idx].get("matches", [])
    if target_match_idx < len(matches_in_round):
        assign_team_to_target_match(matches_in_round[target_match_idx], target_slot, team_name)


def route_match_outcomes(bracket, m, winner_name, loser_name):
    side = m.get("side")
    r_idx = int(m.get("round_index", 0))
    m_idx = int(m.get("match_index", 0))

    if side == "main":
        right_rounds = bracket.get("right_rounds", [])
        left_rounds = bracket.get("left_rounds", [])

        # مقابلة زوجية (0, 2, 4...): الفائز يمين، والخاسر يسار
        # مقابلة فردية (1, 3, 5...): يعكس — الفائز يسار، والخاسر يمين
        if m_idx % 2 == 0:
            if right_rounds:
                place_into_round_list(right_rounds, 0, m_idx, winner_name, slot_override=1)
            else:
                bracket["qualifier_01"] = winner_name

            if left_rounds:
                place_into_round_list(left_rounds, 0, m_idx, loser_name, slot_override=1)
            else:
                bracket["qualifier_02"] = loser_name
        else:
            if left_rounds:
                place_into_round_list(left_rounds, 0, m_idx, winner_name, slot_override=2)
            else:
                bracket["qualifier_02"] = winner_name

            if right_rounds:
                place_into_round_list(right_rounds, 0, m_idx, loser_name, slot_override=2)
            else:
                bracket["qualifier_01"] = loser_name

    elif side == "right_side":
        r_rounds = bracket.get("right_rounds", [])
        if r_idx + 1 < len(r_rounds):
            place_into_round_list(r_rounds, r_idx + 1, m_idx, winner_name)
        else:
            bracket["qualifier_01"] = winner_name

    elif side == "left_side":
        l_rounds = bracket.get("left_rounds", [])
        if l_idx + 1 < len(l_rounds):
            place_into_round_list(l_rounds, l_idx + 1, m_idx, winner_name)
        else:
            bracket["qualifier_02"] = winner_name