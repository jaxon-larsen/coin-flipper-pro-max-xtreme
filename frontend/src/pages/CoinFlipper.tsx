import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  type ChangeEvent,
  type CSSProperties,
  type KeyboardEvent,
  type MouseEvent,
  type TouchEvent,
} from "react";
import { useNavigate } from "react-router-dom";
import headsImg from "../assets/heads.png";
import tailsImg from "../assets/tails.png";
import epicFlipAnimation from "../assets/flip_animation_removebg.gif";
import logoImg from "../assets/cfpmx_logo.png";
import {
  fetchProgression,
  flipCoins,
  getShopItemCost,
  logout,
  purchaseShopItem,
  SHOP_ITEMS,
  updateProbabilitySetting,
  type Progression,
} from "../services/gameApi";

const BASE_FLIP_ANIMATION_MS = 1000;
const MIN_FLIP_ANIMATION_MS = 100;
const BASE_BUBBLE_DURATION_MS = 500;
const BUBBLE_DURATION_STEP_MS = 125;
const MAX_BUBBLE_DURATION_MS = 5000;
const DEFAULT_COIN_SIZE = 100;
const MIN_COIN_SIZE = 25;
const COIN_GRID_GAP = 8;
const GUEST_TOTALS_KEY = "cfpmx_totals_guest";
const GUEST_PROGRESSION_KEY = "cfpmx_progress_guest";
const USER_TOTALS_PREFIX = "cfpmx_totals_user_";
const LAST_USER_ID_KEY = "cfpmx_last_user_id";

type StoredTotals = {
  heads: number;
  tails: number;
};

type GuestProgression = {
  headsCurrency: number;
  tailsCurrency: number;
  ownedCoins: number;
  selectedHeadsChance: number;
  sliderWigglePurchases: number;
  flipMultiplierPurchases: number;
  extraCoinPurchases: number;
  animationSpeedPurchases: number;
  streakBonusPurchases: number;
  headsStreakCurrent: number;
  tailsStreakCurrent: number;
  headsStreakBest: number;
  tailsStreakBest: number;
};

type LastCurrencyGain = {
  heads: number;
  tails: number;
  multiplier: number;
};

const DEFAULT_GUEST_PROGRESSION: GuestProgression = {
  headsCurrency: 0,
  tailsCurrency: 0,
  ownedCoins: 1,
  selectedHeadsChance: 50,
  sliderWigglePurchases: 0,
  flipMultiplierPurchases: 0,
  extraCoinPurchases: 0,
  animationSpeedPurchases: 0,
  streakBonusPurchases: 0,
  headsStreakCurrent: 0,
  tailsStreakCurrent: 0,
  headsStreakBest: 0,
  tailsStreakBest: 0,
};

/** Clamps a value to be within [min, max]. Used for probability slider bounds and currency amounts. */
function clamp(value: number, min: number, max: number) {
  return Math.max(min, Math.min(max, value));
}

/** Rounds a number to a specified decimal place. Used for currency and multiplier precision. */
function roundTo(value: number, decimals: number) {
  const factor = 10 ** decimals;
  return Math.round(value * factor) / factor;
}

/** Formats currency for display. */
function formatCurrency(value: number) {
  const rounded = roundTo(value, 2);
  if (Number.isInteger(rounded)) {
    return String(rounded);
  }
  return rounded.toFixed(2).replace(/0+$/, "").replace(/\.$/, "");
}

/** Calculates slider min/max bounds based on probability-wiggle purchases. */
function getSliderBounds(sliderWigglePurchases: number) {
  const wiggle = Math.max(0, sliderWigglePurchases) * 4;
  return {
    min: clamp(50 - wiggle, 0, 100),
    max: clamp(50 + wiggle, 0, 100),
  };
}

// Checks whether the slider already spans the full probability range.
function isSliderRangeMaxed(sliderWigglePurchases: number) {
  const bounds = getSliderBounds(sliderWigglePurchases);
  return bounds.min === 0 && bounds.max === 100;
}

// Calculates the current flip animation duration.
function getAnimationDurationMs(animationSpeedPurchases: number) {
  const scale = Math.pow(0.9, Math.max(0, animationSpeedPurchases));
  const duration =
    MIN_FLIP_ANIMATION_MS +
    (BASE_FLIP_ANIMATION_MS - MIN_FLIP_ANIMATION_MS) * scale;
  return Math.round(duration);
}

// Checks whether animation speed has reached its minimum duration.
function isAnimationSpeedMaxed(animationSpeedPurchases: number) {
  return getAnimationDurationMs(animationSpeedPurchases) <= MIN_FLIP_ANIMATION_MS;
}

// Calculates the current streak bonus multiplier.
function getStreakMultiplier(
  streakBonusPurchases: number,
  streakIndex: number,
) {
  const purchases = Math.max(0, streakBonusPurchases);
  const step = Math.max(0, streakIndex - 1);
  return roundTo(1 + purchases * 0.1 * step, 1);
}

// Calculates how long a streak bubble should stay visible.
function getBubbleDurationMs(streakIndex: number) {
  const extraDuration = Math.max(0, streakIndex - 1) * BUBBLE_DURATION_STEP_MS;
  return Math.min(
    MAX_BUBBLE_DURATION_MS,
    BASE_BUBBLE_DURATION_MS + extraDuration,
  );
}

// Chooses a coin size that fits the available display area.
function getFittedCoinSize(
  containerWidth: number,
  containerHeight: number,
  itemCount: number,
) {
  if (itemCount <= 0 || containerWidth <= 0 || containerHeight <= 0) {
    return DEFAULT_COIN_SIZE;
  }

  for (let size = DEFAULT_COIN_SIZE; size >= MIN_COIN_SIZE; size -= 1) {
    const columns = Math.max(
      1,
      Math.floor((containerWidth + COIN_GRID_GAP) / (size + COIN_GRID_GAP)),
    );
    const rows = Math.ceil(itemCount / columns);
    const requiredHeight = rows * size + Math.max(0, rows - 1) * COIN_GRID_GAP;

    if (requiredHeight <= containerHeight) {
      return size;
    }
  }

  return MIN_COIN_SIZE;
}

type StreakComputation = {
  headsGain: number;
  tailsGain: number;
  streakIndices: number[];
  headsStreakCurrent: number;
  tailsStreakCurrent: number;
  headsStreakBest: number;
  tailsStreakBest: number;
};

// Computes streaks and currency gains for a batch of results.
function computeStreakResults(
  results: string[],
  flipMultiplier: number,
  streakBonusPurchases: number,
  startingHeadsStreak: number,
  startingTailsStreak: number,
  startingHeadsBest: number,
  startingTailsBest: number,
): StreakComputation {
  let headsStreakCurrent = Math.max(0, startingHeadsStreak);
  let tailsStreakCurrent = Math.max(0, startingTailsStreak);
  let headsStreakBest = Math.max(0, startingHeadsBest);
  let tailsStreakBest = Math.max(0, startingTailsBest);
  const streakIndices: number[] = [];
  let headsGain = 0;
  let tailsGain = 0;

  results.forEach((outcome) => {
    if (outcome === "Heads") {
      if (tailsStreakCurrent > 0) {
        headsStreakCurrent = 1;
      } else {
        headsStreakCurrent += 1;
      }
      tailsStreakCurrent = 0;
      headsStreakBest = Math.max(headsStreakBest, headsStreakCurrent);
      const streakIndex = headsStreakCurrent;
      const streakMultiplier = getStreakMultiplier(
        streakBonusPurchases,
        streakIndex,
      );
      const totalMultiplier = roundTo(flipMultiplier * streakMultiplier, 1);
      headsGain += totalMultiplier;
      streakIndices.push(streakIndex);
      return;
    }

    if (headsStreakCurrent > 0) {
      tailsStreakCurrent = 1;
    } else {
      tailsStreakCurrent += 1;
    }
    headsStreakCurrent = 0;
    tailsStreakBest = Math.max(tailsStreakBest, tailsStreakCurrent);
    const streakIndex = tailsStreakCurrent;
    const streakMultiplier = getStreakMultiplier(
      streakBonusPurchases,
      streakIndex,
    );
    const totalMultiplier = roundTo(flipMultiplier * streakMultiplier, 1);
    tailsGain += totalMultiplier;
    streakIndices.push(streakIndex);
  });

  return {
    headsGain: roundTo(headsGain, 2),
    tailsGain: roundTo(tailsGain, 2),
    streakIndices,
    headsStreakCurrent,
    tailsStreakCurrent,
    headsStreakBest,
    tailsStreakBest,
  };
}

// Renders the main game screen and handles guest and authed play.
function CoinFlipper() {
  const [error, setError] = useState("");
  const [isFlipping, setIsFlipping] = useState(false);
  const [isHydrating, setIsHydrating] = useState(false);
  const [isPurchasing, setIsPurchasing] = useState(false);
  const [isUpdatingChance, setIsUpdatingChance] = useState(false);
  const [showFlipAnimation, setShowFlipAnimation] = useState(false);
  const [showOutcomeBubbles, setShowOutcomeBubbles] = useState(false);
  const [coinVisualSize, setCoinVisualSize] = useState(DEFAULT_COIN_SIZE);
  const [isAuthed, setIsAuthed] = useState(false);
  const [currentUserId, setCurrentUserId] = useState<number | null>(null);
  const [progression, setProgression] = useState<Progression | null>(null);
  const [activeFlipCount, setActiveFlipCount] = useState(1);
  const [lastFlipResults, setLastFlipResults] = useState<string[]>([]);
  const [lastStreakIndices, setLastStreakIndices] = useState<number[]>([]);
  const [displayHeadsTotal, setDisplayHeadsTotal] = useState(0);
  const [displayTailsTotal, setDisplayTailsTotal] = useState(0);
  const [lastCurrencyGain, setLastCurrencyGain] =
    useState<LastCurrencyGain | null>(null);
  const [sliderDraftValue, setSliderDraftValue] = useState(50);
  const [guestProgression, setGuestProgression] = useState<GuestProgression>(
    DEFAULT_GUEST_PROGRESSION,
  );
  const [username, setUsername] = useState<string | null>(null);
  const outcomeBubbleTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(
    null,
  );
  const visualAreaRef = useRef<HTMLDivElement | null>(null);
  const navigate = useNavigate();

  /** Generates localStorage key for storing flip totals (heads/tails counts).*/
  const getTotalsKey = useCallback(
    (userId: number | null) =>
      userId ? `${USER_TOTALS_PREFIX}${userId}` : GUEST_TOTALS_KEY,
    [],
  );

  /** Retrieves stored flip totals from localStorage. */
  const readStoredTotals = useCallback(
    (userId: number | null): StoredTotals => {
      try {
        const raw = window.localStorage.getItem(getTotalsKey(userId));
        if (!raw) {
          return { heads: 0, tails: 0 };
        }
        const parsed = JSON.parse(raw) as Partial<StoredTotals>;
        const heads = Number(parsed.heads ?? 0);
        const tails = Number(parsed.tails ?? 0);
        return {
          heads: Number.isNaN(heads) ? 0 : heads,
          tails: Number.isNaN(tails) ? 0 : tails,
        };
      } catch {
        return { heads: 0, tails: 0 };
      }
    },
    [getTotalsKey],
  );

  /** Persists flip totals to localStorage. */
  const writeStoredTotals = useCallback(
    (userId: number | null, heads: number, tails: number) => {
      window.localStorage.setItem(
        getTotalsKey(userId),
        JSON.stringify({ heads, tails }),
      );
    },
    [getTotalsKey],
  );

  /** Loads guest progression from localStorage, validating/clamping all values. */
  const readGuestProgression = useCallback((): GuestProgression => {
    try {
      const raw = window.localStorage.getItem(GUEST_PROGRESSION_KEY);
      if (!raw) {
        return DEFAULT_GUEST_PROGRESSION;
      }
      const parsed = JSON.parse(raw) as Partial<GuestProgression>;
      const parsedSelectedChance = Number(parsed.selectedHeadsChance ?? 50);
      return {
        headsCurrency: Math.max(0, Number(parsed.headsCurrency ?? 0) || 0),
        tailsCurrency: Math.max(0, Number(parsed.tailsCurrency ?? 0) || 0),
        ownedCoins: Math.max(1, Number(parsed.ownedCoins ?? 1) || 1),
        selectedHeadsChance: Number.isNaN(parsedSelectedChance)
          ? 50
          : clamp(parsedSelectedChance, 0, 100),
        sliderWigglePurchases: Math.max(
          0,
          Number(parsed.sliderWigglePurchases ?? 0) || 0,
        ),
        flipMultiplierPurchases: Math.max(
          0,
          Number(parsed.flipMultiplierPurchases ?? 0) || 0,
        ),
        extraCoinPurchases: Math.max(
          0,
          Number(parsed.extraCoinPurchases ?? 0) || 0,
        ),
        animationSpeedPurchases: Math.max(
          0,
          Number(parsed.animationSpeedPurchases ?? 0) || 0,
        ),
        streakBonusPurchases: Math.max(
          0,
          Number(parsed.streakBonusPurchases ?? 0) || 0,
        ),
        headsStreakCurrent: Math.max(
          0,
          Number(parsed.headsStreakCurrent ?? 0) || 0,
        ),
        tailsStreakCurrent: Math.max(
          0,
          Number(parsed.tailsStreakCurrent ?? 0) || 0,
        ),
        headsStreakBest: Math.max(0, Number(parsed.headsStreakBest ?? 0) || 0),
        tailsStreakBest: Math.max(0, Number(parsed.tailsStreakBest ?? 0) || 0),
      };
    } catch {
      return DEFAULT_GUEST_PROGRESSION;
    }
  }, []);

  /** Persists guest progression (purchases, currency, slider settings) to localStorage. */
  const writeGuestProgression = useCallback((next: GuestProgression) => {
    window.localStorage.setItem(GUEST_PROGRESSION_KEY, JSON.stringify(next));
  }, []);

  /** On login, attempts to fetch authenticated user progression. Falls back to guest state if not logged in. */
  /** Loads progression from the server or falls back to guest state. */
  const hydrateProgression = useCallback(async () => {
    try {
      setIsHydrating(true);
      const next = await fetchProgression();
      setProgression(next);
      setIsAuthed(true);
      setCurrentUserId(next.user_id);
      setUsername(next.username);
      window.localStorage.setItem(LAST_USER_ID_KEY, String(next.user_id));
      setDisplayHeadsTotal(next.heads_total);
      setDisplayTailsTotal(next.tails_total);
      writeStoredTotals(next.user_id, next.heads_total, next.tails_total);
      setActiveFlipCount((current) =>
        Math.max(1, Math.min(current, next.owned_coins)),
      );
    } catch {
      setProgression(null);
      setIsAuthed(false);
      setUsername(null);
      const lastUserIdRaw = window.localStorage.getItem(LAST_USER_ID_KEY);
      const lastUserId = lastUserIdRaw ? Number(lastUserIdRaw) : null;
      const userTotals =
        lastUserId !== null && !Number.isNaN(lastUserId)
          ? readStoredTotals(lastUserId)
          : { heads: 0, tails: 0 };
      const guestTotals = readStoredTotals(null);
      const fallbackHeads = Math.max(userTotals.heads, guestTotals.heads);
      const fallbackTails = Math.max(userTotals.tails, guestTotals.tails);
      const nextGuestProgression = readGuestProgression();
      setCurrentUserId(null);
      setDisplayHeadsTotal(fallbackHeads);
      setDisplayTailsTotal(fallbackTails);
      setGuestProgression(nextGuestProgression);
      setActiveFlipCount(1);
    } finally {
      setIsHydrating(false);
    }
  }, [readGuestProgression, readStoredTotals, writeStoredTotals]);

  useEffect(() => {
    void hydrateProgression();
  }, [hydrateProgression]);

  useEffect(() => {
    writeStoredTotals(currentUserId, displayHeadsTotal, displayTailsTotal);
  }, [currentUserId, displayHeadsTotal, displayTailsTotal, writeStoredTotals]);

  useEffect(() => {
    if (!isAuthed) {
      writeGuestProgression(guestProgression);
    }
  }, [guestProgression, isAuthed, writeGuestProgression]);

  useEffect(() => {
    if (!showFlipAnimation && lastFlipResults.length === 0) {
      setCoinVisualSize(DEFAULT_COIN_SIZE);
    }
  }, [showFlipAnimation, lastFlipResults.length]);

  useLayoutEffect(() => {
    const visualArea = visualAreaRef.current;
    const itemCount = showFlipAnimation
      ? activeFlipCount
      : lastFlipResults.length;

    if (!visualArea || itemCount <= 0) {
      if (coinVisualSize !== DEFAULT_COIN_SIZE) {
        setCoinVisualSize(DEFAULT_COIN_SIZE);
      }
      return;
    }

    const nextSize = getFittedCoinSize(
      visualArea.clientWidth,
      visualArea.clientHeight,
      itemCount,
    );

    if (nextSize !== coinVisualSize) {
      setCoinVisualSize(nextSize);
    }
  }, [
    coinVisualSize,
    showFlipAnimation,
    activeFlipCount,
    lastFlipResults.length,
  ]);

  useEffect(() => {
    const visualArea = visualAreaRef.current;
    if (!visualArea || typeof ResizeObserver === "undefined") {
      return;
    }

    const observer = new ResizeObserver(() => {
      const itemCount = showFlipAnimation
        ? activeFlipCount
        : lastFlipResults.length;

      if (itemCount <= 0) {
        setCoinVisualSize(DEFAULT_COIN_SIZE);
        return;
      }

      setCoinVisualSize(
        getFittedCoinSize(
          visualArea.clientWidth,
          visualArea.clientHeight,
          itemCount,
        ),
      );
    });

    observer.observe(visualArea);
    return () => {
      observer.disconnect();
    };
  }, [showFlipAnimation, activeFlipCount, lastFlipResults.length]);

  useEffect(() => {
    return () => {
      if (outcomeBubbleTimeoutRef.current) {
        clearTimeout(outcomeBubbleTimeoutRef.current);
      }
    };
  }, []);
  /** Displays outcome bubbles ("Heads!" / "Tails!"). */
  const triggerOutcomeBubbles = useCallback((streakIndices: number[]) => {
    setShowOutcomeBubbles(true);
    if (outcomeBubbleTimeoutRef.current) {
      clearTimeout(outcomeBubbleTimeoutRef.current);
    }
    const bubbleDurationMs = streakIndices.length
      ? Math.max(...streakIndices.map(getBubbleDurationMs))
      : BASE_BUBBLE_DURATION_MS;
    outcomeBubbleTimeoutRef.current = setTimeout(() => {
      setShowOutcomeBubbles(false);
      outcomeBubbleTimeoutRef.current = null;
    }, bubbleDurationMs);
  }, []);

  const currentSelectedHeadsChance = isAuthed
    ? (progression?.selected_heads_chance ?? 50)
    : guestProgression.selectedHeadsChance;
  const currentSliderWigglePurchases = isAuthed
    ? (progression?.slider_wiggle_purchases ?? 0)
    : guestProgression.sliderWigglePurchases;
  const sliderBounds = isAuthed
    ? {
        min: progression?.slider_min_heads_chance ?? 50,
        max: progression?.slider_max_heads_chance ?? 50,
      }
    : getSliderBounds(currentSliderWigglePurchases);
  const sliderUnlocked = isAuthed
    ? (progression?.probability_slider_unlocked ?? false)
    : currentSliderWigglePurchases > 0;
  const headsCurrency = isAuthed
    ? (progression?.heads_currency ?? 0)
    : guestProgression.headsCurrency;
  const tailsCurrency = isAuthed
    ? (progression?.tails_currency ?? 0)
    : guestProgression.tailsCurrency;
  const ownedCoins = isAuthed
    ? (progression?.owned_coins ?? 1)
    : guestProgression.ownedCoins;
  const headsChance = clamp(
    currentSelectedHeadsChance,
    sliderBounds.min,
    sliderBounds.max,
  );
  const displayedHeadsChance = clamp(
    sliderDraftValue,
    sliderBounds.min,
    sliderBounds.max,
  );
  const tailsChance = 100 - displayedHeadsChance;
  const maxSelectableFlips = Math.max(1, ownedCoins);
  const currentFlipMultiplier = isAuthed
    ? (progression?.flip_currency_multiplier ?? 1)
    : roundTo(1 + guestProgression.flipMultiplierPurchases * 0.1, 1);
  const currentAnimationSpeedPurchases = isAuthed
    ? (progression?.animation_speed_purchases ?? 0)
    : guestProgression.animationSpeedPurchases;
  const currentStreakBonusPurchases = isAuthed
    ? (progression?.streak_bonus_purchases ?? 0)
    : guestProgression.streakBonusPurchases;
  const headsStreakCurrent = isAuthed
    ? (progression?.heads_streak_current ?? 0)
    : guestProgression.headsStreakCurrent;
  const tailsStreakCurrent = isAuthed
    ? (progression?.tails_streak_current ?? 0)
    : guestProgression.tailsStreakCurrent;
  const headsStreakBest = isAuthed
    ? (progression?.heads_streak_best ?? 0)
    : guestProgression.headsStreakBest;
  const tailsStreakBest = isAuthed
    ? (progression?.tails_streak_best ?? 0)
    : guestProgression.tailsStreakBest;
  const headsNextBonus = getStreakMultiplier(
    currentStreakBonusPurchases,
    headsStreakCurrent + 1,
  );
  const tailsNextBonus = getStreakMultiplier(
    currentStreakBonusPurchases,
    tailsStreakCurrent + 1,
  );
  const animationDurationMs = getAnimationDurationMs(
    currentAnimationSpeedPurchases,
  );
  const probabilityWiggleCost = getShopItemCost(
    "probability_wiggle",
    isAuthed
      ? (progression?.slider_wiggle_purchases ?? 0)
      : guestProgression.sliderWigglePurchases,
  );
  const flipMultiplierCost = getShopItemCost(
    "flip_multiplier",
    isAuthed
      ? (progression?.flip_multiplier_purchases ?? 0)
      : guestProgression.flipMultiplierPurchases,
  );
  const extraCoinCost = getShopItemCost(
    "extra_coin",
    isAuthed
      ? (progression?.extra_coin_purchases ?? 0)
      : guestProgression.extraCoinPurchases,
  );
  const animationSpeedCost = getShopItemCost(
    "animation_speed",
    currentAnimationSpeedPurchases,
  );
  const streakBonusCost = getShopItemCost(
    "streak_bonus",
    currentStreakBonusPurchases,
  );
  const canAffordProbabilityWiggle =
    headsCurrency >= probabilityWiggleCost.heads &&
    tailsCurrency >= probabilityWiggleCost.tails;
  const probabilityRangeMaxed = isAuthed
    ? (progression?.slider_min_heads_chance ?? 50) === 0 &&
      (progression?.slider_max_heads_chance ?? 50) === 100
    : isSliderRangeMaxed(guestProgression.sliderWigglePurchases);
  const canAffordFlipMultiplier = tailsCurrency >= flipMultiplierCost.tails;
  const canAffordExtraCoin = headsCurrency >= extraCoinCost.heads;
  const canAffordAnimationSpeed = headsCurrency >= animationSpeedCost.heads;
  const animationSpeedMaxed = isAnimationSpeedMaxed(
    currentAnimationSpeedPurchases,
  );
  const canAffordStreakBonus = tailsCurrency >= streakBonusCost.tails;
  const coinGridStyle = {
    "--coin-size": `${coinVisualSize}px`,
  } as CSSProperties;

  useEffect(() => {
    setSliderDraftValue(headsChance);
  }, [headsChance]);

  /** Updates probability slider to new heads chance. */
  /** Updates the saved heads chance for the current player. */
  const commitProbabilityChange = async (nextChance: number) => {
    const boundedChance = clamp(nextChance, sliderBounds.min, sliderBounds.max);
    setError("");
    if (!sliderUnlocked) {
      return;
    }

    if (!isAuthed) {
      setGuestProgression((current) => ({
        ...current,
        selectedHeadsChance: boundedChance,
      }));
      return;
    }

    try {
      setIsUpdatingChance(true);
      const next = await updateProbabilitySetting(boundedChance);
      setProgression(next);
      setDisplayHeadsTotal(next.heads_total);
      setDisplayTailsTotal(next.tails_total);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to update probability",
      );
    } finally {
      setIsUpdatingChance(false);
    }
  };

  /** Performs a coin flip: animates, calculates outcomes (weighted by heads_chance), updates totals, and triggers outcome bubbles. */
  const flipCoin = async () => {
    const flipCount = Math.max(1, ownedCoins);
    setError("");
    setShowFlipAnimation(true);
    setShowOutcomeBubbles(false);
    if (outcomeBubbleTimeoutRef.current) {
      clearTimeout(outcomeBubbleTimeoutRef.current);
      outcomeBubbleTimeoutRef.current = null;
    }
    setActiveFlipCount(flipCount);
    setLastFlipResults([]);
    setLastStreakIndices([]);

    const animationDelay = new Promise((resolve) => {
      setTimeout(resolve, animationDurationMs);
    });

    try {
      setIsFlipping(true);

      if (!isAuthed) {
        const headsProbability = headsChance / 100;
        const guestResults = Array.from({ length: flipCount }, () =>
          Math.random() < headsProbability ? "Heads" : "Tails",
        );
        const headsCount = guestResults.filter(
          (value) => value === "Heads",
        ).length;
        const tailsCount = flipCount - headsCount;
        const streakResults = computeStreakResults(
          guestResults,
          currentFlipMultiplier,
          currentStreakBonusPurchases,
          guestProgression.headsStreakCurrent,
          guestProgression.tailsStreakCurrent,
          guestProgression.headsStreakBest,
          guestProgression.tailsStreakBest,
        );

        await animationDelay;
        setLastFlipResults(guestResults);
        setLastStreakIndices(streakResults.streakIndices);
        triggerOutcomeBubbles(streakResults.streakIndices);
        setLastCurrencyGain({
          heads: streakResults.headsGain,
          tails: streakResults.tailsGain,
          multiplier: currentFlipMultiplier,
        });
        setDisplayHeadsTotal((current) => current + headsCount);
        setDisplayTailsTotal((current) => current + tailsCount);
        setGuestProgression((current) => ({
          ...current,
          headsCurrency: roundTo(
            current.headsCurrency + streakResults.headsGain,
            2,
          ),
          tailsCurrency: roundTo(
            current.tailsCurrency + streakResults.tailsGain,
            2,
          ),
          headsStreakCurrent: streakResults.headsStreakCurrent,
          tailsStreakCurrent: streakResults.tailsStreakCurrent,
          headsStreakBest: streakResults.headsStreakBest,
          tailsStreakBest: streakResults.tailsStreakBest,
        }));
        return;
      }

      const data = await flipCoins(flipCount);
      const headsGain = roundTo(data.heads_currency_gain ?? 0, 2);
      const tailsGain = roundTo(data.tails_currency_gain ?? 0, 2);
      const streakIndices = data.streak_indices?.length
        ? data.streak_indices
        : (data.results?.map(() => 1) ?? []);
      await animationDelay;
      const nextMultiplier =
        data.progression?.flip_currency_multiplier ?? currentFlipMultiplier;
      setLastCurrencyGain({
        heads: headsGain,
        tails: tailsGain,
        multiplier: nextMultiplier,
      });
      setLastStreakIndices(streakIndices);
      setLastFlipResults(
        data.results?.length ? data.results : data.result ? [data.result] : [],
      );
      triggerOutcomeBubbles(streakIndices);
      if (data.progression) {
        setProgression(data.progression);
        setCurrentUserId(data.progression.user_id);
        setDisplayHeadsTotal(data.progression.heads_total);
        setDisplayTailsTotal(data.progression.tails_total);
      } else {
        setDisplayHeadsTotal((current) => current + data.heads_count);
        setDisplayTailsTotal((current) => current + data.tails_count);
      }
    } catch (err) {
      await animationDelay;
      setError(
        err instanceof Error ? err.message : "Failed to connect to server",
      );
      console.error(err);
    } finally {
      setShowFlipAnimation(false);
      setIsFlipping(false);
    }
  };

  /** Handles shop item purchases. */
  const handlePurchase = async (item: keyof typeof SHOP_ITEMS) => {
    const purchaseCounts = isAuthed
      ? {
          probability_wiggle: progression?.slider_wiggle_purchases ?? 0,
          flip_multiplier: progression?.flip_multiplier_purchases ?? 0,
          extra_coin: progression?.extra_coin_purchases ?? 0,
          animation_speed: progression?.animation_speed_purchases ?? 0,
          streak_bonus: progression?.streak_bonus_purchases ?? 0,
        }
      : {
          probability_wiggle: guestProgression.sliderWigglePurchases,
          flip_multiplier: guestProgression.flipMultiplierPurchases,
          extra_coin: guestProgression.extraCoinPurchases,
          animation_speed: guestProgression.animationSpeedPurchases,
          streak_bonus: guestProgression.streakBonusPurchases,
        };
    const purchaseCount = purchaseCounts[item];
    const itemCost = getShopItemCost(item, purchaseCount);

    if (!isAuthed) {
      setError("");
      if (headsCurrency < itemCost.heads || tailsCurrency < itemCost.tails) {
        setError("Insufficient currency");
        return;
      }

      setGuestProgression((current) => {
        const next = { ...current };
        next.headsCurrency -= itemCost.heads;
        next.tailsCurrency -= itemCost.tails;

        if (item === "probability_wiggle") {
          if (isSliderRangeMaxed(current.sliderWigglePurchases)) {
            return current;
          }
          next.sliderWigglePurchases += 1;
          const bounds = getSliderBounds(next.sliderWigglePurchases);
          next.selectedHeadsChance = clamp(
            next.selectedHeadsChance,
            bounds.min,
            bounds.max,
          );
        }

        if (item === "flip_multiplier") {
          next.flipMultiplierPurchases += 1;
        }

        if (item === "extra_coin") {
          next.extraCoinPurchases += 1;
          next.ownedCoins += 1;
        }

        if (item === "animation_speed") {
          if (isAnimationSpeedMaxed(current.animationSpeedPurchases)) {
            return current;
          }
          next.animationSpeedPurchases += 1;
        }

        if (item === "streak_bonus") {
          next.streakBonusPurchases += 1;
        }

        return next;
      });
      return;
    }

    try {
      setError("");
      setIsPurchasing(true);
      const next = await purchaseShopItem(item);
      setProgression(next);
      setIsAuthed(true);
      setCurrentUserId(next.user_id);
      setDisplayHeadsTotal(next.heads_total);
      setDisplayTailsTotal(next.tails_total);
      setActiveFlipCount((current) =>
        Math.max(1, Math.min(current, next.owned_coins)),
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Purchase failed");
    } finally {
      setIsPurchasing(false);
    }
  };

  /** Navigates user to the login page. */
  const handleLogin = () => {
    navigate("/login");
  };

  /** Logs out the current user, clears auth state, and reverts to guest progression. */
  const handleLogout = async () => {
    try {
      await logout();
      setIsAuthed(false);
      setUsername(null);
      setCurrentUserId(null);
      setProgression(null);
      setError("");
      setActiveFlipCount(1);
      const guestTotals = readStoredTotals(null);
      setDisplayHeadsTotal(guestTotals.heads);
      setDisplayTailsTotal(guestTotals.tails);
      setGuestProgression(readGuestProgression());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Logout failed");
    }
  };

  /** Updates probability slider on change event. */
  const sliderHandleChange = (event: ChangeEvent<HTMLInputElement>) => {
    setSliderDraftValue(Number(event.target.value));
  };

  /** Saves a released slider value to guest state or the backend. */
  const commitSliderValue = (nextChance: number) => {
    const boundedChance = clamp(nextChance, sliderBounds.min, sliderBounds.max);
    if (boundedChance === headsChance) {
      return;
    }
    setSliderDraftValue(boundedChance);
    void commitProbabilityChange(boundedChance);
  };

  /** Saves keyboard-driven slider changes. */
  const sliderHandleKeyUp = (event: KeyboardEvent<HTMLInputElement>) => {
    const nextChance = Number(event.currentTarget.value);
    if (
      event.key.startsWith("Arrow") ||
      event.key === "Home" ||
      event.key === "End" ||
      event.key === "PageUp" ||
      event.key === "PageDown"
    ) {
      commitSliderValue(nextChance);
    }
  };

  /** Saves mouse-driven slider changes when dragging ends. */
  const sliderHandleMouseUp = (event: MouseEvent<HTMLInputElement>) => {
    commitSliderValue(Number(event.currentTarget.value));
  };

  /** Saves touch-driven slider changes when dragging ends. */
  const sliderHandleTouchEnd = (event: TouchEvent<HTMLInputElement>) => {
    commitSliderValue(Number(event.currentTarget.value));
  };

  return (
    <>
      <div className="header">
        <img
          src={logoImg}
          alt="Coin Flipper Pro Max XTreme Logo"
          className="app-logo"
        />
        <div className="header-login-wrapper">
          {isAuthed && username && (
            <span className="welcome-text">Welcome, {username}!</span>
          )}

          {!isAuthed ? (
            <button className="login-button" onClick={handleLogin}>
              Login
            </button>
          ) : (
            <button className="login-button" onClick={handleLogout}>
              Logout
            </button>
          )}
        </div>
      </div>

      <div className="dashboard-grid">
        <section className="chance-panel">
          <h3>Stats</h3>
          <p className="chance-text">
            Heads {formatCurrency(headsCurrency)} | Tails{" "}
            {formatCurrency(tailsCurrency)}
          </p>
          <p className="chance-text">
            Flip multiplier: x{currentFlipMultiplier.toFixed(1)}
          </p>
          <p className="chance-text">
            Animation speed: {animationDurationMs} ms
          </p>
          <p className="chance-text">
            Heads streak: {headsStreakCurrent} (best {headsStreakBest}) (x
            {headsNextBonus.toFixed(1)} bonus)
          </p>
          <p className="chance-text">
            Tails streak: {tailsStreakCurrent} (best {tailsStreakBest}) (x
            {tailsNextBonus.toFixed(1)} bonus)
          </p>
          <p className="chance-text">
            Overall totals: Heads {displayHeadsTotal} | Tails{" "}
            {displayTailsTotal}
          </p>
          <div className="slider-panel">
            <p className="chance-text slider-title">Probability Slider</p>
            <p className="chance-text slider-value">
              Heads {displayedHeadsChance}% / Tails {tailsChance}%
            </p>
            <p className="chance-text">
              Range: {sliderBounds.min}% to {sliderBounds.max}%
            </p>
            <input
              type="range"
              min={sliderBounds.min}
              max={sliderBounds.max}
              step={1}
              value={displayedHeadsChance}
              disabled={!sliderUnlocked || isHydrating || isUpdatingChance}
              onChange={sliderHandleChange}
              onMouseUp={sliderHandleMouseUp}
              onTouchEnd={sliderHandleTouchEnd}
              onKeyUp={sliderHandleKeyUp}
            />
            {!sliderUnlocked && (
              <p className="chance-text subtle-text">
                Buy the "Change Probability" item to unlock.
              </p>
            )}
          </div>
        </section>

        <section className="flip-controls center-panel">
          <div ref={visualAreaRef} className="flip-visual-area">
            {showFlipAnimation && (
              <div className="coin-grid" style={coinGridStyle}>
                {Array.from({ length: activeFlipCount }, (_, index) => (
                  <img
                    key={`flip-anim-${index}`}
                    src={epicFlipAnimation}
                    alt="Flipping coin"
                    className="coin-visual"
                  />
                ))}
              </div>
            )}
            {!showFlipAnimation && lastFlipResults.length > 0 && (
              <div
                className="coin-grid result-bubble-grid"
                style={coinGridStyle}
              >
                {lastFlipResults.map((coinResult, index) => {
                  const streakIndex = lastStreakIndices[index] ?? 1;
                  const bubbleDurationMs = getBubbleDurationMs(streakIndex);
                  return (
                    <div
                      key={`flip-result-${index}`}
                      className="coin-result-stack"
                    >
                      <img
                        src={coinResult === "Heads" ? headsImg : tailsImg}
                        alt={coinResult}
                        className="coin-visual"
                      />
                      {showOutcomeBubbles && (
                        <span
                          className={`flip-bubble overlay ${coinResult === "Heads" ? "heads" : "tails"}`}
                          style={
                            {
                              "--bubble-duration-ms": `${bubbleDurationMs}ms`,
                            } as CSSProperties
                          }
                        >
                          {coinResult}!
                        </span>
                      )}
                    </div>
                  );
                })}
              </div>
            )}
            {!showFlipAnimation && lastFlipResults.length === 0 && (
              <div className="coin-visual coin-placeholder">Ready</div>
            )}
          </div>
          <button
            onClick={flipCoin}
            disabled={
              isFlipping || isHydrating || isPurchasing || isUpdatingChance
            }
            className="flip-option active"
          >
            {isFlipping
              ? "Flipping..."
              : `Flip ${maxSelectableFlips} coin${maxSelectableFlips === 1 ? "" : "s"}`}
          </button>
          {lastCurrencyGain && (
            <p className="chance-text subtle-text gain-text">
              Gained this flip: +{formatCurrency(lastCurrencyGain.heads)} heads
              currency, +{formatCurrency(lastCurrencyGain.tails)} tails currency
            </p>
          )}
        </section>

        <section className="shop-panel">
          <h3>Shop</h3>
          <button
            onClick={() => handlePurchase("extra_coin")}
            disabled={
              isPurchasing ||
              isFlipping ||
              isUpdatingChance ||
              !canAffordExtraCoin
            }
          >
            {SHOP_ITEMS.extra_coin.label} ({extraCoinCost.heads} Heads)
          </button>
          <button
            onClick={() => handlePurchase("animation_speed")}
            disabled={
              isPurchasing ||
              isFlipping ||
              isUpdatingChance ||
              !canAffordAnimationSpeed ||
              animationSpeedMaxed
            }
          >
            {SHOP_ITEMS.animation_speed.label} ({animationSpeedCost.heads}{" "}
            Heads)
          </button>
          {animationSpeedMaxed && (
            <p className="chance-text subtle-text">
              Animation speed fully unlocked.
            </p>
          )}
          <button
            onClick={() => handlePurchase("flip_multiplier")}
            disabled={
              isPurchasing ||
              isFlipping ||
              isUpdatingChance ||
              !canAffordFlipMultiplier
            }
          >
            {SHOP_ITEMS.flip_multiplier.label} ({flipMultiplierCost.tails}{" "}
            Tails)
          </button>
          <button
            onClick={() => handlePurchase("streak_bonus")}
            disabled={
              isPurchasing ||
              isFlipping ||
              isUpdatingChance ||
              !canAffordStreakBonus
            }
          >
            {SHOP_ITEMS.streak_bonus.label} ({streakBonusCost.tails} Tails)
          </button>
          <button
            onClick={() => handlePurchase("probability_wiggle")}
            disabled={
              isPurchasing ||
              isFlipping ||
              isUpdatingChance ||
              !canAffordProbabilityWiggle ||
              probabilityRangeMaxed
            }
          >
            {SHOP_ITEMS.probability_wiggle.label} ({probabilityWiggleCost.heads}{" "}
            Heads + {probabilityWiggleCost.tails} Tails)
          </button>
          {probabilityRangeMaxed && (
            <p className="chance-text subtle-text">
              Probability range fully unlocked.
            </p>
          )}
          {!isAuthed && (
            <p className="chance-text subtle-text">
              Guest progress saves locally. Login to sync server-side.
            </p>
          )}
        </section>
      </div>

      <div className="footer-actions">
        {error && <p className="error">{error}</p>}
      </div>
    </>
  );
}

export default CoinFlipper;
