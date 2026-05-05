from datetime import datetime, timedelta, timezone

from .database import execute, fetch_one, transaction

BASE_FLIP_ANIMATION_MS = 1000
MIN_FLIP_ANIMATION_MS = 100
ANIMATION_SPEED_SCALE = 0.9
RATE_LIMIT_WINDOW_MINUTES = 1
RATE_LIMIT_TOLERANCE = 1.25


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class AntiCheatservice:
    """Calculates the animation time for a user's current upgrades."""

    def _get_animation_duration_ms(self, animation_speed_purchases: int) -> int:
        scale = ANIMATION_SPEED_SCALE ** max(0, animation_speed_purchases)
        duration = MIN_FLIP_ANIMATION_MS + (
            (BASE_FLIP_ANIMATION_MS - MIN_FLIP_ANIMATION_MS) * scale
        )
        return round(duration)

    """Builds the current flip rate limit for a user."""

    def _get_rate_limit(self, user_id: int, conn=None) -> dict[str, int]:
        if conn is not None:
            row = fetch_one(
                conn,
                """
                SELECT owned_coins, animation_speed_purchases
                FROM User_stats
                WHERE user_id = :user_id
                """,
                {
                    "user_id": user_id,
                },
            )
        else:
            with transaction() as conn:
                row = fetch_one(
                    conn,
                    """
                    SELECT owned_coins, animation_speed_purchases
                    FROM User_stats
                    WHERE user_id = :user_id
                    """,
                    {
                        "user_id": user_id,
                    },
                )

        owned_coins = int(row["owned_coins"] or 1) if row else 1
        animation_speed_purchases = int(row["animation_speed_purchases"] or 0) if row else 0
        animation_duration_ms = self._get_animation_duration_ms(
            animation_speed_purchases
        )

        requests_per_minute = max(
            1,
            round((60000 / animation_duration_ms) * RATE_LIMIT_TOLERANCE),
        )
        flips_per_minute = max(owned_coins, requests_per_minute * owned_coins)

        return {
            "owned_coins": owned_coins,
            "animation_speed_purchases": animation_speed_purchases,
            "animation_duration_ms": animation_duration_ms,
            "requests_per_minute": requests_per_minute,
            "flips_per_minute": flips_per_minute,
        }

    """Checks whether a flip request stays inside the current limit."""

    def validate_flips(self, user_id: int, num_flips: int, conn=None) -> tuple[bool, str]:
        if num_flips <= 0:
            return False, "Number of flips must be positive"

        rate_limit = self._get_rate_limit(user_id, conn)
        window_start = utcnow() - timedelta(minutes=RATE_LIMIT_WINDOW_MINUTES)

        if conn is not None:
            result = fetch_one(
                conn,
                """
                SELECT COALESCE(SUM(flips_requested), 0) AS total
                FROM Flip_history
                WHERE user_id = :user_id
                  AND flip_time > :window_start
                """,
                {
                    "user_id": user_id,
                    "window_start": window_start,
                },
            )
        else:
            with transaction() as conn:
                result = fetch_one(
                    conn,
                    """
                    SELECT COALESCE(SUM(flips_requested), 0) AS total
                    FROM Flip_history
                    WHERE user_id = :user_id
                      AND flip_time > :window_start
                    """,
                    {
                        "user_id": user_id,
                        "window_start": window_start,
                    },
                )

        total_flips = int(result["total"] or 0) if result else 0
        max_flips_per_minute = rate_limit["flips_per_minute"]

        if total_flips + num_flips > max_flips_per_minute:
            return (
                False,
                "Rate limit exceeded. "
                f"Max {max_flips_per_minute} flips per minute at your current "
                f"{rate_limit['owned_coins']} coin(s) and "
                f"{rate_limit['animation_duration_ms']} ms animation speed",
            )

        return True, "OK"

    """Validates an incoming flip request."""

    def validate_flip_request(self, user_id: int, num_flips: int, conn=None) -> tuple[bool, str]:
        return self.validate_flips(user_id, num_flips, conn)

    """Records a successful flip request for later rate limiting."""

    def record_flips(self, user_id: int, num_flips: int, conn=None):
        if conn is not None:
            execute(
                conn,
                """
                INSERT INTO Flip_history (user_id, flips_requested, flip_time)
                VALUES (:user_id, :num_flips, :flip_time)
                """,
                {
                    "user_id": user_id,
                    "num_flips": num_flips,
                    "flip_time": utcnow(),
                },
            )
        else:
            with transaction() as conn:
                execute(
                    conn,
                    """
                    INSERT INTO Flip_history (user_id, flips_requested, flip_time)
                    VALUES (:user_id, :num_flips, :flip_time)
                    """,
                    {
                        "user_id": user_id,
                        "num_flips": num_flips,
                        "flip_time": utcnow(),
                    },
                )

        return True, "OK"


anti_cheat = AntiCheatservice()
