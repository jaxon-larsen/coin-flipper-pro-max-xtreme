export type Progression = {
  user_id: number;
  username: string;
  flips: number;
  heads_currency: number;
  heads_boost: number;
  owned_coins: number;
  heads_total: number;
  tails_total: number;
  base_heads_chance: number;
  effective_heads_chance: number;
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
  progression?: Progression | null;
};

export const SHOP_ITEMS = {
  heads_boost: {
    label: "Permanent Heads Boost (+2%)",
    cost: 5,
  },
  extra_coin: {
    label: "Extra Coin (+1 owned coin)",
    cost: 12,
  },
} as const;

let cachedShopConfig: typeof SHOP_ITEMS | null = null;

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
