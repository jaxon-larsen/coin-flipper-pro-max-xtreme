from __future__ import annotations

import math
from typing import Optional, TypedDict

from .database import execute, fetch_one, transaction

BASE_HEADS_CHANCE = 50
SLIDER_STEP_PERCENT = 2
BASE_FLIP_ANIMATION_MS = 1000
MIN_FLIP_ANIMATION_MS = 100
ANIMATION_SPEED_SCALE = 0.9


class ShopItemConfig(TypedDict):
    label: str
    base_cost_heads: int
    base_cost_tails: int
    price_growth: float
    effect: str


SHOP_ITEMS: dict[str, ShopItemConfig] = {
    "probability_wiggle": {
        "label": "Change Probability",
        "base_cost_heads": 2,
        "base_cost_tails": 2,
        "price_growth": 1.2,
        "effect": "slider_wiggle",
    },
    "flip_multiplier": {
        "label": "Flip Multiplier",
        "base_cost_heads": 0,
        "base_cost_tails": 8,
        "price_growth": 1.2,
        "effect": "flip_multiplier",
    },
    "extra_coin": {
        "label": "Extra Coin",
        "base_cost_heads": 10,
        "base_cost_tails": 0,
        "price_growth": 1.2,
        "effect": "extra_coin",
    },
    "animation_speed": {
        "label": "Animation Speed",
        "base_cost_heads": 6,
        "base_cost_tails": 0,
        "price_growth": 1.2,
        "effect": "animation_speed",
    },
    "streak_bonus": {
        "label": "Streak Bonus",
        "base_cost_heads": 0,
        "base_cost_tails": 4,
        "price_growth": 1.2,
        "effect": "streak_bonus",
    },
}

ITEM_PURCHASE_COLUMNS = {
    "probability_wiggle": "slider_wiggle_purchases",
    "flip_multiplier": "flip_multiplier_purchases",
    "extra_coin": "extra_coin_purchases",
    "animation_speed": "animation_speed_purchases",
    "streak_bonus": "streak_bonus_purchases",
}


def get_slider_bounds(wiggle_purchases: int) -> tuple[int, int]:
    wiggle_amount = max(0, wiggle_purchases) * SLIDER_STEP_PERCENT
    return max(0, BASE_HEADS_CHANCE - wiggle_amount), min(
        100, BASE_HEADS_CHANCE + wiggle_amount
    )


def is_slider_range_maxed(wiggle_purchases: int) -> bool:
    slider_min_heads_chance, slider_max_heads_chance = get_slider_bounds(
        wiggle_purchases
    )
    return slider_min_heads_chance == 0 and slider_max_heads_chance == 100


def get_animation_duration_ms(animation_speed_purchases: int) -> int:
    scale = ANIMATION_SPEED_SCALE ** max(0, animation_speed_purchases)
    duration = MIN_FLIP_ANIMATION_MS + (
        (BASE_FLIP_ANIMATION_MS - MIN_FLIP_ANIMATION_MS) * scale
    )
    return round(duration)


def is_animation_speed_maxed(animation_speed_purchases: int) -> bool:
    return get_animation_duration_ms(animation_speed_purchases) <= MIN_FLIP_ANIMATION_MS


def get_effective_heads_chance(selected_heads_chance: int) -> int:
    return max(0, min(100, selected_heads_chance))


def get_flip_currency_multiplier(flip_multiplier_purchases: int) -> float:
    return round(1 + (max(0, flip_multiplier_purchases) * 0.1), 1)


def get_streak_multiplier(streak_bonus_purchases: int, streak_index: int) -> float:
    purchases = max(0, streak_bonus_purchases)
    streak_step = max(0, streak_index - 1)
    return round(1 + (purchases * 0.1 * streak_step), 1)


def get_item_cost(item_config: ShopItemConfig, purchase_count: int) -> tuple[int, int]:
    growth = item_config["price_growth"]
    base_heads = item_config["base_cost_heads"]
    base_tails = item_config["base_cost_tails"]

    scale = growth ** max(0, purchase_count)
    heads_cost = int(math.ceil(base_heads * scale)) if base_heads else 0
    tails_cost = int(math.ceil(base_tails * scale)) if base_tails else 0
    return heads_cost, tails_cost


def _build_progression(row) -> dict[str, object]:
    selected_heads_chance = (
        int(row["selected_heads_chance"])
        if row["selected_heads_chance"] is not None
        else BASE_HEADS_CHANCE
    )
    slider_wiggle_purchases = int(row["slider_wiggle_purchases"] or 0)
    flip_multiplier_purchases = int(row["flip_multiplier_purchases"] or 0)
    extra_coin_purchases = int(row["extra_coin_purchases"] or 0)
    animation_speed_purchases = int(row["animation_speed_purchases"] or 0)
    streak_bonus_purchases = int(row["streak_bonus_purchases"] or 0)
    heads_streak_current = int(row["heads_streak_current"] or 0)
    tails_streak_current = int(row["tails_streak_current"] or 0)
    heads_streak_best = int(row["heads_streak_best"] or 0)
    tails_streak_best = int(row["tails_streak_best"] or 0)
    slider_min_heads_chance, slider_max_heads_chance = get_slider_bounds(
        slider_wiggle_purchases
    )

    return {
        "user_id": int(row["user_id"]),
        "username": row["username"],
        "flips": int(row["flips"] or 0),
        "heads_currency": round(float(row["heads_currency"] or 0), 2),
        "tails_currency": round(float(row["tails_currency"] or 0), 2),
        "heads_boost": int(row["heads_boost"] or 0),
        "owned_coins": int(row["owned_coins"] or 1),
        "heads_total": int(row["heads_total"] or 0),
        "tails_total": int(row["tails_total"] or 0),
        "base_heads_chance": BASE_HEADS_CHANCE,
        "selected_heads_chance": selected_heads_chance,
        "effective_heads_chance": get_effective_heads_chance(selected_heads_chance),
        "slider_min_heads_chance": slider_min_heads_chance,
        "slider_max_heads_chance": slider_max_heads_chance,
        "probability_slider_unlocked": slider_wiggle_purchases > 0,
        "slider_wiggle_purchases": slider_wiggle_purchases,
        "flip_multiplier_purchases": flip_multiplier_purchases,
        "extra_coin_purchases": extra_coin_purchases,
        "animation_speed_purchases": animation_speed_purchases,
        "streak_bonus_purchases": streak_bonus_purchases,
        "heads_streak_current": heads_streak_current,
        "tails_streak_current": tails_streak_current,
        "heads_streak_best": heads_streak_best,
        "tails_streak_best": tails_streak_best,
        "flip_currency_multiplier": get_flip_currency_multiplier(
            flip_multiplier_purchases
        ),
    }


def get_user_progression(user_id: int, conn=None) -> Optional[dict[str, object]]:
    def _load_progression(active_conn):
        return fetch_one(
            active_conn,
            """
            SELECT
                Users.user_id,
                Users.username,
                User_stats.flips,
                User_stats.heads_currency,
                User_stats.tails_currency,
                User_stats.heads_boost,
                User_stats.owned_coins,
                User_stats.heads_total,
                User_stats.tails_total,
                User_stats.selected_heads_chance,
                User_stats.slider_wiggle_purchases,
                User_stats.flip_multiplier_purchases,
                User_stats.extra_coin_purchases,
                User_stats.animation_speed_purchases,
                User_stats.streak_bonus_purchases,
                User_stats.heads_streak_current,
                User_stats.tails_streak_current,
                User_stats.heads_streak_best,
                User_stats.tails_streak_best
            FROM User_stats
            JOIN Users ON Users.user_id = User_stats.user_id
            WHERE User_stats.user_id = :user_id
            """,
            {
                "user_id": user_id,
            },
        )

    if conn is not None:
        row = _load_progression(conn)
    else:
        with transaction() as local_conn:
            row = _load_progression(local_conn)

    if not row:
        return None

    return _build_progression(row)


def set_selected_heads_chance(
    user_id: int, selected_heads_chance: int, conn=None
) -> Optional[dict[str, object]]:
    if conn is not None:
        row = fetch_one(
            conn,
            """
            SELECT slider_wiggle_purchases
            FROM User_stats
            WHERE user_id = :user_id
            """,
            {
                "user_id": user_id,
            },
        )

        if not row:
            return None

        slider_wiggle_purchases = int(row["slider_wiggle_purchases"] or 0)
        slider_min_heads_chance, slider_max_heads_chance = get_slider_bounds(
            slider_wiggle_purchases
        )
        if (
            selected_heads_chance < slider_min_heads_chance
            or selected_heads_chance > slider_max_heads_chance
        ):
            raise ValueError("Selected chance is outside the unlocked slider range")

        execute(
            conn,
            """
            UPDATE User_stats
            SET selected_heads_chance = :selected_heads_chance
            WHERE user_id = :user_id
            """,
            {
                "selected_heads_chance": selected_heads_chance,
                "user_id": user_id,
            },
        )
        return get_user_progression(user_id, conn)

    with transaction() as conn:
        row = fetch_one(
            conn,
            """
            SELECT slider_wiggle_purchases
            FROM User_stats
            WHERE user_id = :user_id
            """,
            {
                "user_id": user_id,
            },
        )

        if not row:
            return None

        slider_wiggle_purchases = int(row["slider_wiggle_purchases"] or 0)
        slider_min_heads_chance, slider_max_heads_chance = get_slider_bounds(
            slider_wiggle_purchases
        )
        if (
            selected_heads_chance < slider_min_heads_chance
            or selected_heads_chance > slider_max_heads_chance
        ):
            raise ValueError("Selected chance is outside the unlocked slider range")

        execute(
            conn,
            """
            UPDATE User_stats
            SET selected_heads_chance = :selected_heads_chance
            WHERE user_id = :user_id
            """,
            {
                "selected_heads_chance": selected_heads_chance,
                "user_id": user_id,
            },
        )

    return get_user_progression(user_id)


def apply_purchase(user_id: int, item: str, conn=None) -> Optional[dict[str, object]]:
    item_config = SHOP_ITEMS.get(item)
    if not item_config:
        raise ValueError("Unknown shop item")

    purchase_column = ITEM_PURCHASE_COLUMNS[item]
    if conn is None:
        with transaction() as conn:
            return apply_purchase(user_id, item, conn)

    row = fetch_one(
        conn,
        """
        SELECT
            heads_currency,
            tails_currency,
            owned_coins,
            selected_heads_chance,
            slider_wiggle_purchases,
            flip_multiplier_purchases,
            extra_coin_purchases,
            animation_speed_purchases,
            streak_bonus_purchases
        FROM User_stats
        WHERE user_id = :user_id
        """,
        {
            "user_id": user_id,
        },
    )

    if not row:
        return None

    current_heads_currency = float(row["heads_currency"] or 0)
    current_tails_currency = float(row["tails_currency"] or 0)
    current_selected_heads_chance = (
        int(row["selected_heads_chance"])
        if row["selected_heads_chance"] is not None
        else BASE_HEADS_CHANCE
    )
    current_purchase_count = int(row[purchase_column] or 0)
    heads_cost, tails_cost = get_item_cost(item_config, current_purchase_count)

    if current_heads_currency < heads_cost or current_tails_currency < tails_cost:
        raise PermissionError("Insufficient currency")

    new_heads_currency = round(current_heads_currency - heads_cost, 2)
    new_tails_currency = round(current_tails_currency - tails_cost, 2)
    new_owned_coins = int(row["owned_coins"] or 1)
    new_selected_heads_chance = current_selected_heads_chance
    slider_wiggle_purchases = int(row["slider_wiggle_purchases"] or 0)
    flip_multiplier_purchases = int(row["flip_multiplier_purchases"] or 0)
    extra_coin_purchases = int(row["extra_coin_purchases"] or 0)
    animation_speed_purchases = int(row["animation_speed_purchases"] or 0)
    streak_bonus_purchases = int(row["streak_bonus_purchases"] or 0)

    if item == "probability_wiggle":
        if is_slider_range_maxed(slider_wiggle_purchases):
            raise PermissionError("Probability range is already fully unlocked")
        slider_wiggle_purchases += 1
        slider_min_heads_chance, slider_max_heads_chance = get_slider_bounds(
            slider_wiggle_purchases
        )
        new_selected_heads_chance = max(
            slider_min_heads_chance,
            min(new_selected_heads_chance, slider_max_heads_chance),
        )
    elif item == "flip_multiplier":
        flip_multiplier_purchases += 1
    elif item == "extra_coin":
        extra_coin_purchases += 1
        new_owned_coins += 1
    elif item == "animation_speed":
        if is_animation_speed_maxed(animation_speed_purchases):
            raise PermissionError("Animation speed is already fully unlocked")
        animation_speed_purchases += 1
    elif item == "streak_bonus":
        streak_bonus_purchases += 1

    execute(
        conn,
        """
        UPDATE User_stats
        SET heads_currency = :heads_currency,
            tails_currency = :tails_currency,
            selected_heads_chance = :selected_heads_chance,
            slider_wiggle_purchases = :slider_wiggle_purchases,
            flip_multiplier_purchases = :flip_multiplier_purchases,
            extra_coin_purchases = :extra_coin_purchases,
            animation_speed_purchases = :animation_speed_purchases,
            streak_bonus_purchases = :streak_bonus_purchases,
            owned_coins = :owned_coins
        WHERE user_id = :user_id
        """,
        {
            "heads_currency": new_heads_currency,
            "tails_currency": new_tails_currency,
            "selected_heads_chance": new_selected_heads_chance,
            "slider_wiggle_purchases": slider_wiggle_purchases,
            "flip_multiplier_purchases": flip_multiplier_purchases,
            "extra_coin_purchases": extra_coin_purchases,
            "animation_speed_purchases": animation_speed_purchases,
            "streak_bonus_purchases": streak_bonus_purchases,
            "owned_coins": new_owned_coins,
            "user_id": user_id,
        },
    )

    return get_user_progression(user_id, conn)


def apply_flip_results(
    user_id: int, requested_flips: int, results: list[str], conn=None
) -> Optional[tuple[dict[str, object], float, float, list[int]]]:
    if conn is None:
        with transaction() as conn:
            return apply_flip_results(user_id, requested_flips, results, conn)

    row = fetch_one(
        conn,
        """
        SELECT
            flips,
            heads_currency,
            tails_currency,
            heads_total,
            tails_total,
            flip_multiplier_purchases,
            streak_bonus_purchases,
            heads_streak_current,
            tails_streak_current,
            heads_streak_best,
            tails_streak_best
        FROM User_stats
        WHERE user_id = :user_id
        """,
        {
            "user_id": user_id,
        },
    )

    if not row:
        return None

    flip_multiplier = get_flip_currency_multiplier(
        int(row["flip_multiplier_purchases"] or 0)
    )
    streak_bonus_purchases = int(row["streak_bonus_purchases"] or 0)
    heads_streak_current = int(row["heads_streak_current"] or 0)
    tails_streak_current = int(row["tails_streak_current"] or 0)
    heads_streak_best = int(row["heads_streak_best"] or 0)
    tails_streak_best = int(row["tails_streak_best"] or 0)
    heads_count = sum(1 for outcome in results if outcome == "Heads")
    tails_count = len(results) - heads_count
    streak_indices: list[int] = []
    heads_gain = 0.0
    tails_gain = 0.0

    for outcome in results:
        if outcome == "Heads":
            if tails_streak_current > 0:
                heads_streak_current = 1
            else:
                heads_streak_current = max(0, heads_streak_current) + 1
            tails_streak_current = 0
            streak_index = heads_streak_current
            heads_streak_best = max(heads_streak_best, heads_streak_current)
        else:
            if heads_streak_current > 0:
                tails_streak_current = 1
            else:
                tails_streak_current = max(0, tails_streak_current) + 1
            heads_streak_current = 0
            streak_index = tails_streak_current
            tails_streak_best = max(tails_streak_best, tails_streak_current)

        streak_multiplier = get_streak_multiplier(streak_bonus_purchases, streak_index)
        total_multiplier = round(flip_multiplier * streak_multiplier, 1)
        if outcome == "Heads":
            heads_gain += total_multiplier
        else:
            tails_gain += total_multiplier
        streak_indices.append(streak_index)

    heads_gain = round(heads_gain, 2)
    tails_gain = round(tails_gain, 2)
    updated_flips = int(row["flips"] or 0) + requested_flips
    updated_heads_currency = round(float(row["heads_currency"] or 0) + heads_gain, 2)
    updated_tails_currency = round(float(row["tails_currency"] or 0) + tails_gain, 2)
    updated_heads_total = int(row["heads_total"] or 0) + heads_count
    updated_tails_total = int(row["tails_total"] or 0) + tails_count

    execute(
        conn,
        """
        UPDATE User_stats
        SET flips = :flips,
            heads_currency = :heads_currency,
            tails_currency = :tails_currency,
            heads_total = :heads_total,
            tails_total = :tails_total,
            heads_streak_current = :heads_streak_current,
            tails_streak_current = :tails_streak_current,
            heads_streak_best = :heads_streak_best,
            tails_streak_best = :tails_streak_best
        WHERE user_id = :user_id
        """,
        {
            "flips": updated_flips,
            "heads_currency": updated_heads_currency,
            "tails_currency": updated_tails_currency,
            "heads_total": updated_heads_total,
            "tails_total": updated_tails_total,
            "heads_streak_current": heads_streak_current,
            "tails_streak_current": tails_streak_current,
            "heads_streak_best": heads_streak_best,
            "tails_streak_best": tails_streak_best,
            "user_id": user_id,
        },
    )

    progression = get_user_progression(user_id, conn)
    if not progression:
        return None

    return progression, heads_gain, tails_gain, streak_indices
