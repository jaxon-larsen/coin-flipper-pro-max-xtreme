from typing import Dict, Optional

from database import get_conn

BASE_HEADS_CHANCE = 50
MAX_HEADS_CHANCE = 95


SHOP_ITEMS = {
    "heads_boost": {
        "cost": 5,
        "boost": 2,
    },
    "extra_coin": {
        "cost": 12,
        "owned_coin_delta": 1,
    },
}


def get_effective_heads_chance(heads_boost: int) -> int:
    return min(MAX_HEADS_CHANCE, BASE_HEADS_CHANCE + max(0, heads_boost))


def get_user_progression(user_id: int) -> Optional[Dict[str, int]]:
    conn = get_conn()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT flips, coins, heads_boost, owned_coins, heads_total, tails_total
        FROM User_stats
        WHERE user_id = ?
        """,
        (user_id,),
    )
    row = cursor.fetchone()
    conn.close()

    if not row:
        return None

    heads_boost = int(row["heads_boost"] or 0)
    return {
        "user_id": user_id,
        "flips": int(row["flips"] or 0),
        "heads_currency": int(row["coins"] or 0),
        "heads_boost": heads_boost,
        "owned_coins": int(row["owned_coins"] or 1),
        "heads_total": int(row["heads_total"] or 0),
        "tails_total": int(row["tails_total"] or 0),
        "base_heads_chance": BASE_HEADS_CHANCE,
        "effective_heads_chance": get_effective_heads_chance(heads_boost),
        "max_multi_flip": int(row["owned_coins"] or 1),
    }


def apply_purchase(user_id: int, item: str) -> Optional[Dict[str, int]]:
    item_config = SHOP_ITEMS.get(item)
    if not item_config:
        raise ValueError("Unknown shop item")

    conn = get_conn()
    cursor = conn.cursor()

    cursor.execute(
        "SELECT coins, heads_boost, owned_coins FROM User_stats WHERE user_id = ?",
        (user_id,),
    )
    row = cursor.fetchone()

    if not row:
        conn.close()
        return None

    current_currency = int(row["coins"] or 0)
    cost = int(item_config["cost"])
    if current_currency < cost:
        conn.close()
        raise PermissionError("Insufficient heads currency")

    new_currency = current_currency - cost
    new_heads_boost = int(row["heads_boost"] or 0) + int(item_config.get("boost", 0))
    new_owned_coins = int(row["owned_coins"] or 1) + int(
        item_config.get("owned_coin_delta", 0)
    )

    cursor.execute(
        """
        UPDATE User_stats
        SET coins = ?, heads_boost = ?, owned_coins = ?
        WHERE user_id = ?
        """,
        (new_currency, new_heads_boost, new_owned_coins, user_id),
    )
    conn.commit()
    conn.close()

    return get_user_progression(user_id)


def apply_flip_results(
    user_id: int, requested_flips: int, heads_count: int, tails_count: int
) -> Optional[Dict[str, int]]:
    conn = get_conn()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT flips, coins, heads_total, tails_total FROM User_stats WHERE user_id = ?",
        (user_id,),
    )
    row = cursor.fetchone()

    if not row:
        conn.close()
        return None

    updated_flips = int(row["flips"] or 0) + requested_flips
    updated_currency = int(row["coins"] or 0) + heads_count
    updated_heads_total = int(row["heads_total"] or 0) + heads_count
    updated_tails_total = int(row["tails_total"] or 0) + tails_count

    cursor.execute(
        """
        UPDATE User_stats
        SET flips = ?, coins = ?, heads_total = ?, tails_total = ?
        WHERE user_id = ?
        """,
        (
            updated_flips,
            updated_currency,
            updated_heads_total,
            updated_tails_total,
            user_id,
        ),
    )
    conn.commit()
    conn.close()

    return get_user_progression(user_id)
