import sqlite3

from backend.database import get_conn

# flip coin (probabilty can be taken into account but up to suggestions)
# Also do we plan on doing the calculation for the coin flip in front or backend

# update flips
def update_flips(username):
    conn = get_conn()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT User_stats.flips Users.user_id FROM users_stats JOIN Users ON User_stats.user_id = Users.user_id WHERE username = ?",
    (username,))

    results = cursor.fetchone()
    if results:
        user_id = results['user_id']
        current_flips = results['flips']

        cursor.execute(
            "UPDATE users_stats SET flips = ? WHERE user_id = ?",
            (current_flips +1, user_id)
                   )
        conn.commit()

    conn.close()

# add_coins
def add_coins(username):
    conn = get_conn()
    cursor = conn.cursor()

# calcuate score
def calculate_score(username):
    conn = get_conn()
    cursor = conn.cursor()