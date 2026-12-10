import sqlite3
from flask import Flask, render_template, request, jsonify, redirect, url_for

app = Flask(__name__)
DB_NAME = "tournament.db"

ADMIN_PIN = "2026"
REFEREE_PIN = "1212"

def get_db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS teams (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS matches (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            round_name TEXT NOT NULL,
            pitch_number TEXT,
            team1_name TEXT NOT NULL,
            team2_name TEXT NOT NULL,
            score1 INTEGER DEFAULT 0,
            score2 INTEGER DEFAULT 0,
            status TEXT DEFAULT 'جارية'
        )
    ''')
    conn.commit()
    conn.close()

init_db()

@app.route('/')
def index():
    return redirect(url_for('admin_panel'))

@app.route('/admin')
def admin_panel():
    conn = get_db()
    teams = conn.execute('SELECT * FROM teams ORDER BY id DESC').fetchall()
    conn.close()
    return render_template('admin.html', teams=teams, pin=ADMIN_PIN)

@app.route('/referee')
def referee_panel():
    return render_template('referee.html', pin=REFEREE_PIN)

@app.route('/api/matches', methods=['GET'])
def get_matches():
    conn = get_db()
    matches = conn.execute('SELECT * FROM matches ORDER BY id DESC').fetchall()
    conn.close()
    return jsonify([dict(m) for m in matches])

@app.route('/api/teams/bulk', methods=['POST'])
def add_teams_bulk():
    data = request.json
    names = data.get('names', [])
    conn = get_db()
    for name in names:
        clean_name = name.strip()
        if clean_name:
            conn.execute('INSERT INTO teams (name) VALUES (?)', (clean_name,))
    conn.commit()
    conn.close()
    return jsonify({"status": "ok"})

@app.route('/api/matches/create', methods=['POST'])
def create_match():
    data = request.json
    conn = get_db()
    conn.execute('''
        INSERT INTO matches (round_name, pitch_number, team1_name, team2_name, score1, score2, status)
        VALUES (?, ?, ?, ?, 0, 0, 'جارية')
    ''', (data['round_name'], data['pitch_number'], data['team1'], data['team2']))
    conn.commit()
    conn.close()
    return jsonify({"status": "ok"})

@app.route('/api/matches/update/<int:match_id>', methods=['POST'])
def update_match(match_id):
    data = request.json
    conn = get_db()
    conn.execute('''
        UPDATE matches
        SET score1 = ?, score2 = ?, status = ?
        WHERE id = ?
    ''', (int(data['score1']), int(data['score2']), data['status'], match_id))
    conn.commit()
    conn.close()
    return jsonify({"status": "ok"})

@app.route('/api/matches/delete/<int:match_id>', methods=['DELETE'])
def delete_match(match_id):
    conn = get_db()
    conn.execute('DELETE FROM matches WHERE id = ?', (match_id,))
    conn.commit()
    conn.close()
    return jsonify({"status": "ok"})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)