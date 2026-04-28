export type ShopItemConfig = {
  label: string;
  base_cost_heads: number;
  base_cost_tails: number;
  price_growth: number;
  effect: string;
};

export type Progression = {
  user_id: number;
  username: string;
  flips: number;
  heads_currency: number;
  tails_currency: number;
  heads_boost: number;
  owned_coins: number;
  heads_total: number;
  tails_total: number;
  base_heads_chance: number;
  selected_heads_chance: number;
  effective_heads_chance: number;
  slider_min_heads_chance: number;
  slider_max_heads_chance: number;
  probability_slider_unlocked: boolean;
  slider_wiggle_purchases: number;
  flip_multiplier_purchases: number;
  extra_coin_purchases: number;
  animation_speed_purchases: number;
  streak_bonus_purchases: number;
  heads_streak_current: number;
  tails_streak_current: number;
  heads_streak_best: number;
  tails_streak_best: number;
  flip_currency_multiplier: number;
};

export type FlipResponse = {
  result: string;
  results: string[];
  flip_count: number;
  heads_count: number;
  tails_count: number;
  heads_total: number;
  tails_total: number;
  effective_heads_chance: number;
  heads_currency_gain: number;
  tails_currency_gain: number;
  streak_indices: number[];
  progression?: Progression | null;
};

export const SHOP_ITEMS = {
  probability_wiggle: {
    label: "Change Probability",
    base_cost_heads: 2,
    base_cost_tails: 2,
    price_growth: 1.2,
    effect: "slider_wiggle",
  },
  flip_multiplier: {
    label: "Flip Multiplier",
    base_cost_heads: 0,
    base_cost_tails: 8,
    price_growth: 1.2,
    effect: "flip_multiplier",
  },
  extra_coin: {
    label: "Extra Coin",
    base_cost_heads: 10,
    base_cost_tails: 0,
    price_growth: 1.2,
    effect: "extra_coin",
  },
  animation_speed: {
    label: "Animation Speed",
    base_cost_heads: 6,
    base_cost_tails: 0,
    price_growth: 1.2,
    effect: "animation_speed",
  },
  streak_bonus: {
    label: "Streak Bonus",
    base_cost_heads: 0,
    base_cost_tails: 4,
    price_growth: 1.2,
    effect: "streak_bonus",
  },
} as const satisfies Record<string, ShopItemConfig>;

let cachedShopConfig: typeof SHOP_ITEMS | null = null;

// Calculates the current shop cost for an item.
export function getShopItemCost(
  item: keyof typeof SHOP_ITEMS,
  purchaseCount: number,
): { heads: number; tails: number } {
  const config = SHOP_ITEMS[item];
  const scale = Math.pow(config.price_growth, Math.max(0, purchaseCount));
  return {
    heads: config.base_cost_heads
      ? Math.ceil(config.base_cost_heads * scale)
      : 0,
    tails: config.base_cost_tails
      ? Math.ceil(config.base_cost_tails * scale)
      : 0,
  };
}

// Fetches and caches the server shop configuration.
export async function fetchShopConfig(): Promise<typeof SHOP_ITEMS> {
  if (cachedShopConfig) return cachedShopConfig;

  try {
    const response = await fetch("/api/shop-config");
    if (!response.ok) throw new Error("Failed to fetch shop config");
    const data = (await response.json()) as { items: typeof SHOP_ITEMS };
    cachedShopConfig = data.items;
    return cachedShopConfig;
  } catch {
    return SHOP_ITEMS;
  }
}

// Fetches the authenticated user's progression.
export async function fetchProgression(): Promise<Progression> {
  const response = await fetch("/api/player/stats", {
    credentials: "include",
  });

  if (!response.ok) {
    const error = await readApiError(response);
    throw new Error(error);
  }

  return (await response.json()) as Progression;
}

// Sends a shop purchase request to the backend.
export async function purchaseShopItem(
  item: keyof typeof SHOP_ITEMS,
): Promise<Progression> {
  const response = await fetch("/api/player/purchase", {
    method: "POST",
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ item }),
  });

  if (!response.ok) {
    const error = await readApiError(response);
    throw new Error(error);
  }

  const payload = (await response.json()) as { progression: Progression };
  return payload.progression;
}

// Saves the selected probability setting for the current user.
export async function updateProbabilitySetting(
  selectedHeadsChance: number,
): Promise<Progression> {
  const response = await fetch("/api/player/probability", {
    method: "POST",
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ selected_heads_chance: selectedHeadsChance }),
  });

  if (!response.ok) {
    const error = await readApiError(response);
    throw new Error(error);
  }

  const payload = (await response.json()) as { progression: Progression };
  return payload.progression;
}

// Requests one coin-flip action from the backend.
export async function flipCoins(flipCount: number): Promise<FlipResponse> {
  const response = await fetch(`/api/flip?flip_count=${flipCount}`, {
    credentials: "include",
  });

  if (!response.ok) {
    const error = await readApiError(response);
    throw new Error(error);
  }

  return (await response.json()) as FlipResponse;
}

// Reads a friendly error message from an API response.
async function readApiError(response: Response): Promise<string> {
  const fallbackMessage = "Request failed";
  try {
    const data = (await response.json()) as {
      detail?: string;
      message?: string;
    };
    return data.detail || data.message || fallbackMessage;
  } catch {
    return fallbackMessage;
  }
}

// Logs out the current session.
export async function logout(): Promise<void> {
  const response = await fetch("/api/logout", {
    method: "POST",
    credentials: "include",
  });

  if (!response.ok) {
    const error = await readApiError(response);
    throw new Error(error);
  }
}
