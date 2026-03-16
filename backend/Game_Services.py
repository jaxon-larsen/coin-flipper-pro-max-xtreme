import sqlite3

from database import get_conn

# flip coin (probabilty can be taken into account but up to suggestions)
# Also do we plan on doing the calculation for the coin flip in front or backend

# update flips
def update_flips(username):
    conn = get_conn()
    cursor = conn.cursor()
    
    # First check if user_stats entry exists for this user
    cursor.execute(
        "SELECT User_stats.flips, Users.user_id FROM User_stats JOIN Users ON User_stats.user_id = Users.user_id WHERE username = ?",
        (username,)
    )

    results = cursor.fetchone()
    if results:
        user_id = results['user_id']
        current_flips = results['flips']

        cursor.execute(
            "UPDATE User_stats SET flips = ? WHERE user_id = ?",
            (current_flips + 1, user_id)
        )
        conn.commit()
        print(f"Updated flips for user_id {user_id} to {current_flips + 1}")  # Debug log
    else:
        print(f"No user_stats found for username: {username}")  # Debug log

    conn.close()


