import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import headsImg from "../assets/heads.png";
import tailsImg from "../assets/tails.png";
import epicFlipAnimation from "../assets/flip_animation.gif";
import logoImg from "../assets/cfpmx_logo.png";
import {
  fetchProgression,
  flipCoins,
  purchaseShopItem,
  logout,
  SHOP_ITEMS,
  type Progression,
} from "../services/gameApi";

const FLIP_ANIMATION_MS = 1000;
const GUEST_TOTALS_KEY = "cfpmx_totals_guest";
const GUEST_PROGRESSION_KEY = "cfpmx_progress_guest";
const USER_TOTALS_PREFIX = "cfpmx_totals_user_";
const LAST_USER_ID_KEY = "cfpmx_last_user_id";

type StoredTotals = {
  heads: number;
  tails: number;
};

type GuestProgression = {
  headsBoost: number;
  ownedCoins: number;
  headsSpent: number;
};

function CoinFlipper() {
  const [result, setResult] = useState("");
  const [error, setError] = useState("");
  const [isFlipping, setIsFlipping] = useState(false);
  const [isHydrating, setIsHydrating] = useState(false);
  const [isPurchasing, setIsPurchasing] = useState(false);
  const [showFlipAnimation, setShowFlipAnimation] = useState(false);
  const [isAuthed, setIsAuthed] = useState(false);
  const [currentUserId, setCurrentUserId] = useState<number | null>(null);
  const [progression, setProgression] = useState<Progression | null>(null);
  const [activeFlipCount, setActiveFlipCount] = useState(1);
  const [lastFlipResults, setLastFlipResults] = useState<string[]>([]);
  const [displayHeadsTotal, setDisplayHeadsTotal] = useState(0);
  const [displayTailsTotal, setDisplayTailsTotal] = useState(0);
  const [guestHeadsBoost, setGuestHeadsBoost] = useState(0);
  const [guestOwnedCoins, setGuestOwnedCoins] = useState(1);
  const [guestHeadsSpent, setGuestHeadsSpent] = useState(0);
  const [username, setUsername] = useState<string | null>(null);
  const navigate = useNavigate();

  const getTotalsKey = useCallback(
    (userId: number | null) =>
      userId ? `${USER_TOTALS_PREFIX}${userId}` : GUEST_TOTALS_KEY,
    [],
  );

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

  const writeStoredTotals = useCallback(
    (userId: number | null, heads: number, tails: number) => {
      window.localStorage.setItem(
        getTotalsKey(userId),
        JSON.stringify({ heads, tails }),
      );
    },
    [getTotalsKey],
  );

  const readGuestProgression = useCallback((): GuestProgression => {
    try {
      const raw = window.localStorage.getItem(GUEST_PROGRESSION_KEY);
      if (!raw) {
        return { headsBoost: 0, ownedCoins: 1, headsSpent: 0 };
      }
      const parsed = JSON.parse(raw) as Partial<GuestProgression>;
      return {
        headsBoost: Math.max(0, Number(parsed.headsBoost ?? 0) || 0),
        ownedCoins: Math.max(1, Number(parsed.ownedCoins ?? 1) || 1),
        headsSpent: Math.max(0, Number(parsed.headsSpent ?? 0) || 0),
      };
    } catch {
      return { headsBoost: 0, ownedCoins: 1, headsSpent: 0 };
    }
  }, []);

  const writeGuestProgression = useCallback((next: GuestProgression) => {
    window.localStorage.setItem(GUEST_PROGRESSION_KEY, JSON.stringify(next));
  }, []);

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
      setActiveFlipCount((current) => {
        const nextMax = next.owned_coins;
        return Math.max(1, Math.min(current, nextMax));
      });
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
      const guestProgression = readGuestProgression();
      setCurrentUserId(null);
      setDisplayHeadsTotal(fallbackHeads);
      setDisplayTailsTotal(fallbackTails);
      setGuestHeadsBoost(guestProgression.headsBoost);
      setGuestOwnedCoins(guestProgression.ownedCoins);
      setGuestHeadsSpent(guestProgression.headsSpent);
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
      writeGuestProgression({
        headsBoost: guestHeadsBoost,
        ownedCoins: guestOwnedCoins,
        headsSpent: guestHeadsSpent,
      });
    }
  }, [
    isAuthed,
    guestHeadsBoost,
    guestOwnedCoins,
    guestHeadsSpent,
    writeGuestProgression,
  ]);

  const flipCoin = async () => {
    const flipCount = Math.max(1, ownedCoins);
    setError("");
    setResult("");
    setShowFlipAnimation(true);
    setActiveFlipCount(flipCount);
    setLastFlipResults([]);

    const animationDelay = new Promise((resolve) => {
      setTimeout(resolve, FLIP_ANIMATION_MS);
    });

    try {
      setIsFlipping(true);

      if (!isAuthed) {
        const effectiveGuestChance = Math.min(95, 50 + guestHeadsBoost);
        const headsProbability = effectiveGuestChance / 100;
        const guestResults = Array.from({ length: flipCount }, () =>
          Math.random() < headsProbability ? "Heads" : "Tails",
        );
        const headsCount = guestResults.filter(
          (value) => value === "Heads",
        ).length;
        const tailsCount = flipCount - headsCount;

        await animationDelay;
        setResult(`Heads ${headsCount} | Tails ${tailsCount}`);
        setLastFlipResults(guestResults);
        setDisplayHeadsTotal((current) => current + headsCount);
        setDisplayTailsTotal((current) => current + tailsCount);
        return;
      }

      const data = await flipCoins(flipCount);
      await animationDelay;
      setResult(`Heads ${data.heads_count} | Tails ${data.tails_count}`);
      setLastFlipResults(
        data.results?.length ? data.results : data.result ? [data.result] : [],
      );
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

  const handlePurchase = async (item: keyof typeof SHOP_ITEMS) => {
    const itemConfig = SHOP_ITEMS[item];

    if (!isAuthed) {
      setError("");
      const guestCurrency = Math.max(0, displayHeadsTotal - guestHeadsSpent);
      if (guestCurrency < itemConfig.cost) {
        setError("Insufficient heads currency");
        return;
      }

      setGuestHeadsSpent((current) => current + itemConfig.cost);
      if (item === "heads_boost") {
        setGuestHeadsBoost((current) => current + 2);
      }
      if (item === "extra_coin") {
        setGuestOwnedCoins((current) => current + 1);
      }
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
      const nextMax = next.owned_coins;
      setActiveFlipCount((current) => Math.max(1, Math.min(current, nextMax)));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Purchase failed");
    } finally {
      setIsPurchasing(false);
    }
  };

  const handleLogin = () => {
    navigate("/login");
  };

  const handleLogout = async () => {
    try {
      await logout();
      setIsAuthed(false);
      setUsername(null);
      setCurrentUserId(null);
      setProgression(null);
      setError("");
      setActiveFlipCount(1);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Logout failed");
    }
  };

  const effectiveChance = isAuthed
    ? (progression?.effective_heads_chance ?? 50)
    : Math.min(95, 50 + guestHeadsBoost);
  const headsCurrency = isAuthed
    ? (progression?.heads_currency ?? 0)
    : Math.max(0, displayHeadsTotal - guestHeadsSpent);
  const headsTotal = isAuthed
    ? (progression?.heads_total ?? 0)
    : displayHeadsTotal;
  const tailsTotal = isAuthed
    ? (progression?.tails_total ?? 0)
    : displayTailsTotal;
  const ownedCoins = isAuthed
    ? (progression?.owned_coins ?? 1)
    : guestOwnedCoins;
  const maxSelectableFlips = Math.max(1, ownedCoins);
  const canAffordBoost = headsCurrency >= SHOP_ITEMS.heads_boost.cost;
  const canAffordCoin = headsCurrency >= SHOP_ITEMS.extra_coin.cost;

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
            <span className= "welcome-text">Welcome, {username}!</span>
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
            Heads/Tails chance: {effectiveChance}% / {100 - effectiveChance}%
          </p>
          <p className="chance-text">Heads currency: {headsCurrency}</p>
          <p className="chance-text">
            Stored totals: Heads {headsTotal} | Tails {tailsTotal}
          </p>
          <p className="chance-text">Owned coins: {ownedCoins}</p>
        </section>

        <section className="flip-controls center-panel">
          {showFlipAnimation && (
            <div className="coin-grid">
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
            <div className="coin-grid">
              {lastFlipResults.map((coinResult, index) => (
                <img
                  key={`flip-result-${index}`}
                  src={coinResult === "Heads" ? headsImg : tailsImg}
                  alt={coinResult}
                  className="coin-visual"
                />
              ))}
            </div>
          )}
          {!showFlipAnimation && lastFlipResults.length === 0 && (
            <div className="coin-visual coin-placeholder">Ready</div>
          )}
          <p className="coin-result">{result}</p>
          <button
            onClick={flipCoin}
            disabled={isFlipping || isHydrating || isPurchasing}
            className="flip-option active"
          >
            {isFlipping
              ? "Flipping..."
              : `Flip ${maxSelectableFlips} coin${maxSelectableFlips === 1 ? "" : "s"}`}
          </button>
        </section>

        <section className="shop-panel">
          <h3>Shop</h3>
          <button
            onClick={() => handlePurchase("heads_boost")}
            disabled={isPurchasing || isFlipping || !canAffordBoost}
          >
            {SHOP_ITEMS.heads_boost.label} ({SHOP_ITEMS.heads_boost.cost} Heads)
          </button>
          <button
            onClick={() => handlePurchase("extra_coin")}
            disabled={isPurchasing || isFlipping || !canAffordCoin}
          >
            {SHOP_ITEMS.extra_coin.label} ({SHOP_ITEMS.extra_coin.cost} Heads)
          </button>
          {!isAuthed && (
            <p className="chance-text">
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
