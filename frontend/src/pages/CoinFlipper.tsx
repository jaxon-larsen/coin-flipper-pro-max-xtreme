import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  type ChangeEvent,
  type CSSProperties,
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

const FLIP_ANIMATION_MS = 1000;
const DEFAULT_COIN_SIZE = 88;
const MIN_COIN_SIZE = 40;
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
  const wiggle = Math.max(0, sliderWigglePurchases) * 5;
  return {
    min: clamp(50 - wiggle, 0, 100),
    max: clamp(50 + wiggle, 0, 100),
  };
}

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
  const [displayHeadsTotal, setDisplayHeadsTotal] = useState(0);
  const [displayTailsTotal, setDisplayTailsTotal] = useState(0);
  const [lastCurrencyGain, setLastCurrencyGain] =
    useState<LastCurrencyGain | null>(null);
  const [guestProgression, setGuestProgression] = useState<GuestProgression>(
    DEFAULT_GUEST_PROGRESSION,
  );
  const [username, setUsername] = useState<string | null>(null);
  const outcomeBubbleTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(
    null,
  );
  const centerPanelRef = useRef<HTMLElement | null>(null);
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
    const centerPanel = centerPanelRef.current;
    const hasCoinGrid = showFlipAnimation || lastFlipResults.length > 0;
    if (!centerPanel || !hasCoinGrid || coinVisualSize <= MIN_COIN_SIZE) {
      return;
    }

    const hasOverflow = centerPanel.scrollHeight > centerPanel.clientHeight;
    if (!hasOverflow) {
      return;
    }

    const shrinkRatio = centerPanel.clientHeight / centerPanel.scrollHeight;
    const nextSize = Math.max(
      MIN_COIN_SIZE,
      Math.floor(coinVisualSize * shrinkRatio) - 1,
    );
    if (nextSize < coinVisualSize) {
      setCoinVisualSize(nextSize);
    }
  }, [
    coinVisualSize,
    showFlipAnimation,
    lastFlipResults.length,
    lastCurrencyGain,
    activeFlipCount,
  ]);

  useEffect(() => {
    const handleResize = () => {
      setCoinVisualSize(DEFAULT_COIN_SIZE);
    };

    window.addEventListener("resize", handleResize);
    return () => {
      window.removeEventListener("resize", handleResize);
    };
  }, []);

  useEffect(() => {
    return () => {
      if (outcomeBubbleTimeoutRef.current) {
        clearTimeout(outcomeBubbleTimeoutRef.current);
      }
    };
  }, []);
  /** Displays outcome bubbles ("Heads!" / "Tails!"). */
  const triggerOutcomeBubbles = useCallback(() => {
    setShowOutcomeBubbles(true);
    if (outcomeBubbleTimeoutRef.current) {
      clearTimeout(outcomeBubbleTimeoutRef.current);
    }
    outcomeBubbleTimeoutRef.current = setTimeout(() => {
      setShowOutcomeBubbles(false);
      outcomeBubbleTimeoutRef.current = null;
    }, 1000);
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
  const tailsChance = 100 - headsChance;
  const maxSelectableFlips = Math.max(1, ownedCoins);
  const currentFlipMultiplier = isAuthed
    ? (progression?.flip_currency_multiplier ?? 1)
    : roundTo(1 + guestProgression.flipMultiplierPurchases * 0.1, 1);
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
  const canAffordProbabilityWiggle =
    headsCurrency >= probabilityWiggleCost.heads &&
    tailsCurrency >= probabilityWiggleCost.tails;
  const canAffordFlipMultiplier = tailsCurrency >= flipMultiplierCost.tails;
  const canAffordExtraCoin = headsCurrency >= extraCoinCost.heads;
  const coinGridStyle = {
    "--coin-size": `${coinVisualSize}px`,
  } as CSSProperties;
  /** Updates probability slider to new heads chance. */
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

    const animationDelay = new Promise((resolve) => {
      setTimeout(resolve, FLIP_ANIMATION_MS);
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
        const nextMultiplier = currentFlipMultiplier;
        const headsCurrencyGain = roundTo(headsCount * nextMultiplier, 2);
        const tailsCurrencyGain = roundTo(tailsCount * nextMultiplier, 2);

        await animationDelay;
        setLastFlipResults(guestResults);
        triggerOutcomeBubbles();
        setLastCurrencyGain({
          heads: headsCurrencyGain,
          tails: tailsCurrencyGain,
          multiplier: nextMultiplier,
        });
        setDisplayHeadsTotal((current) => current + headsCount);
        setDisplayTailsTotal((current) => current + tailsCount);
        setGuestProgression((current) => ({
          ...current,
          headsCurrency: roundTo(current.headsCurrency + headsCurrencyGain, 2),
          tailsCurrency: roundTo(current.tailsCurrency + tailsCurrencyGain, 2),
        }));
        return;
      }

      const data = await flipCoins(flipCount);
      await animationDelay;
      const nextMultiplier =
        data.progression?.flip_currency_multiplier ?? currentFlipMultiplier;
      setLastCurrencyGain({
        heads: roundTo(data.heads_count * nextMultiplier, 2),
        tails: roundTo(data.tails_count * nextMultiplier, 2),
        multiplier: nextMultiplier,
      });
      setLastFlipResults(
        data.results?.length ? data.results : data.result ? [data.result] : [],
      );
      triggerOutcomeBubbles();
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
    const purchaseCount = isAuthed
      ? (progression?.[
          item === "probability_wiggle"
            ? "slider_wiggle_purchases"
            : item === "flip_multiplier"
              ? "flip_multiplier_purchases"
              : "extra_coin_purchases"
        ] ?? 0)
      : item === "probability_wiggle"
        ? guestProgression.sliderWigglePurchases
        : item === "flip_multiplier"
          ? guestProgression.flipMultiplierPurchases
          : guestProgression.extraCoinPurchases;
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
    void commitProbabilityChange(Number(event.target.value));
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
          {!isAuthed && username && (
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
            Heads currency: {formatCurrency(headsCurrency)}
          </p>
          <p className="chance-text">
            Tails currency: {formatCurrency(tailsCurrency)}
          </p>
          <p className="chance-text">
            Flip multiplier: x{currentFlipMultiplier.toFixed(1)}
          </p>
          <p className="chance-text">
            Stored totals: Heads {displayHeadsTotal} | Tails {displayTailsTotal}
          </p>
          <p className="chance-text">Owned coins: {ownedCoins}</p>
          <div className="slider-panel">
            <p className="chance-text slider-title">Probability Slider</p>
            <p className="chance-text slider-value">
              Heads {headsChance}% / Tails {tailsChance}%
            </p>
            <p className="chance-text">
              Range: {sliderBounds.min}% to {sliderBounds.max}%
            </p>
            <input
              type="range"
              min={sliderBounds.min}
              max={sliderBounds.max}
              step={1}
              value={headsChance}
              disabled={!sliderUnlocked || isHydrating || isUpdatingChance}
              onChange={sliderHandleChange}
            />
            {!sliderUnlocked && (
              <p className="chance-text subtle-text">
                Buy the probability wiggle-room item to unlock this control.
              </p>
            )}
          </div>
        </section>

        <section ref={centerPanelRef} className="flip-controls center-panel">
          <div className="flip-visual-area">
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
                {lastFlipResults.map((coinResult, index) => (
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
                      >
                        {coinResult}!
                      </span>
                    )}
                  </div>
                ))}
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
            onClick={() => handlePurchase("probability_wiggle")}
            disabled={
              isPurchasing ||
              isFlipping ||
              isUpdatingChance ||
              !canAffordProbabilityWiggle
            }
          >
            {SHOP_ITEMS.probability_wiggle.label} ({probabilityWiggleCost.heads}{" "}
            Heads + {probabilityWiggleCost.tails} Tails)
          </button>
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
