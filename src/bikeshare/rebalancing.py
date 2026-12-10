"""Business question 4: peak hours by day type and season, and the share of daily demand they carry.

System-wide data only: the results describe *when* the fleet is under most pressure, not *where*.
"""
import numpy as np
import pandas as pd

from . import config
from .plotting import finish, plt

CLASSES = ["Working day", "Non-working day"]


def add_class(hourly: pd.DataFrame) -> pd.DataFrame:
    return hourly.assign(day_class=np.where(hourly["workingday"] == 1, "Working day", "Non-working day"))


def hourly_share(h: pd.DataFrame) -> pd.DataFrame:
    """Share of daily rentals in each hour = sum of rentals in that hour / sum of all rentals (ratio of sums)."""
    tot = h.groupby(["day_class", "hr"])[["cnt", "registered"]].sum()
    cls_tot = h.groupby("day_class")["cnt"].sum()
    out = tot.reset_index()
    out["share_pct"] = 100 * out["cnt"] / out["day_class"].map(cls_tot)
    out["registered_share_pct"] = 100 * out["registered"] / out["cnt"]
    h12 = h[h["year"] == 2012].groupby(["day_class", "hr"])[["cnt", "registered", "casual"]].mean()
    out = out.drop(columns=["cnt", "registered"]).join(h12.add_prefix("mean_2012_"), on=["day_class", "hr"])
    out["is_peak"] = out["share_pct"] >= 100 * config.PEAK_MULTIPLIER / 24
    return out


def _ranges(hours) -> str:
    hours = sorted(hours)
    groups, start, prev = [], hours[0], hours[0]
    for h in hours[1:] + [None]:
        if h is None or h != prev + 1:
            groups.append(f"{start:02d}:00-{prev:02d}:59")
            start = h
        prev = h if h is not None else prev
    return ", ".join(groups)


def peak_windows(h: pd.DataFrame, share: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for cls in CLASSES:
        s = share[share["day_class"] == cls]
        peak = s.loc[s["is_peak"], "hr"].tolist()
        busiest = s.loc[s["share_pct"].idxmax()]
        sub = h[h["day_class"] == cls]
        in_peak = sub["hr"].isin(peak)
        for label, mask in (("2011-2012", pd.Series(True, index=sub.index)), ("2012", sub["year"] == 2012)):
            q = sub[mask]
            rows.append({
                "day_class": cls, "period": label, "peak_hours": _ranges(peak), "n_peak_hours": len(peak),
                "flat_share_of_peak_hours_pct": round(100 * len(peak) / 24, 1),
                "share_of_daily_rentals_in_peak_pct": round(100 * q.loc[in_peak[mask], "cnt"].sum() / q["cnt"].sum(), 1),
                "registered_share_of_peak_rentals_pct": round(
                    100 * q.loc[in_peak[mask], "registered"].sum() / q.loc[in_peak[mask], "cnt"].sum(), 1),
                "busiest_hour": f"{int(busiest['hr']):02d}:00",
                "busiest_hour_share_pct": round(busiest["share_pct"], 2),
                "peak_to_average_hour_ratio": round(busiest["share_pct"] * 24 / 100, 2),
                "n_days": q["date"].nunique()})
    return pd.DataFrame(rows)


def peak_by_season(h: pd.DataFrame, share: pd.DataFrame) -> pd.DataFrame:
    """2012 peak-hour load by season and day class: the planning numbers for fleet availability."""
    h12 = h[h["year"] == 2012]
    daily_peak = h12.groupby(["date", "season", "season_name", "day_class"])["cnt"].agg(["max", "sum"]).reset_index()
    rows = []
    for (season, sname, cls), g in daily_peak.groupby(["season", "season_name", "day_class"]):
        sub = h12[(h12["season"] == season) & (h12["day_class"] == cls)]
        prof = sub.groupby("hr")["cnt"].mean()
        peak = share[(share["day_class"] == cls) & share["is_peak"]]["hr"]
        rows.append({"season": season, "season_name": sname, "day_class": cls, "n_days": len(g),
                     "mean_daily_rentals": round(g["sum"].mean(), 0),
                     "busiest_hour": f"{int(prof.idxmax()):02d}:00",
                     "mean_rentals_busiest_hour": round(prof.max(), 0),
                     "median_daily_peak_hour_rentals": round(g["max"].median(), 0),
                     "p90_daily_peak_hour_rentals": round(g["max"].quantile(0.9), 0),
                     "max_daily_peak_hour_rentals": int(g["max"].max()),
                     "share_in_peak_hours_pct": round(100 * sub.loc[sub["hr"].isin(peak), "cnt"].sum() / sub["cnt"].sum(), 1)})
    return pd.DataFrame(rows).sort_values(["day_class", "season"], ascending=[False, True])


def low_demand_windows(h: pd.DataFrame) -> pd.DataFrame:
    """Quietest windows for maintenance: share of rentals 00:00-05:59 by day class, and each 2012 month's
    share of the busiest 2012 month's rentals."""
    rows = []
    for cls in CLASSES:
        sub = h[h["day_class"] == cls]
        rows.append({"window": "00:00-05:59", "day_class": cls, "measure": "share of the day's rentals (%)",
                     "value": round(100 * sub.loc[sub["hr"] <= 5, "cnt"].sum() / sub["cnt"].sum(), 1)})
    m = h[h["year"] == 2012].groupby("month")["cnt"].sum()
    for month, v in m.items():
        rows.append({"window": f"2012-{month:02d}", "day_class": "All days",
                     "measure": "monthly rentals as % of busiest 2012 month", "value": round(100 * v / m.max(), 1)})
    return pd.DataFrame(rows)


def heatmap_table(h: pd.DataFrame) -> pd.DataFrame:
    h12 = h[h["year"] == 2012]
    t = h12.pivot_table(index="dow", columns="hr", values="cnt", aggfunc="mean").reindex(config.DOW_ORDER)
    return t.round(1)


def chart_share(share, windows, path):
    fig, ax = plt.subplots()
    colours = {"Working day": config.NAVY, "Non-working day": config.ORANGE}
    for cls, c in colours.items():
        s = share[share["day_class"] == cls]
        ax.plot(s["hr"], s["share_pct"], color=c, lw=2.2, marker="o", ms=3.5, label=cls)
        pk = s[s["is_peak"]]
        ax.scatter(pk["hr"], pk["share_pct"], s=60, facecolor="none", edgecolor=c, lw=1.4)
    thr = 100 * config.PEAK_MULTIPLIER / 24
    ax.axhline(100 / 24, color=config.GREY, ls=":", lw=1, label="Flat share (1/24 = 4.2%)")
    ax.axhline(thr, color=config.GREY, ls="--", lw=1, label=f"Peak threshold ({config.PEAK_MULTIPLIER}x flat = {thr:.2f}%)")
    w = windows[windows["period"] == "2011-2012"].set_index("day_class")
    ax.set_title(f"Working days: {w.loc['Working day', 'n_peak_hours']} peak hours carry "
                 f"{w.loc['Working day', 'share_of_daily_rentals_in_peak_pct']:.0f}% of rentals. "
                 f"Other days: {w.loc['Non-working day', 'n_peak_hours']} midday hours carry "
                 f"{w.loc['Non-working day', 'share_of_daily_rentals_in_peak_pct']:.0f}%")
    ax.set_xlabel("Hour of day (start of hour)")
    ax.set_ylabel("Share of the day's rentals (%)")
    ax.set_xticks(range(0, 24, 2))
    ax.set_ylim(0, None)
    ax.legend(loc="upper left", fontsize=8.5)
    finish(fig, path, extra_note="Circled points = peak hours (share >= 1.5x flat share). Shares are ratios of sums "
                                 "over 2011-2012; absent hours counted as 0 rentals.")


def chart_heatmap(t, path):
    fig, ax = plt.subplots(figsize=(10, 4.8))
    im = ax.imshow(t.values, aspect="auto", cmap="Blues")
    ax.set_yticks(range(7), t.index)
    ax.set_xticks(range(0, 24, 2), [f"{h:02d}" for h in range(0, 24, 2)])
    ax.set_xlabel("Hour of day (start of hour)")
    ax.grid(False)
    cb = fig.colorbar(im, ax=ax, pad=0.01)
    cb.set_label("Average rentals per hour, 2012")
    top = t.stack().idxmax()
    ax.set_title(f"Demand concentrates in weekday commute hours; busiest slot: {top[0]} "
                 f"{int(top[1]):02d}:00 ({t.stack().max():.0f} rentals/hour, 2012 average)")
    finish(fig, path)


def chart_season(ps, path):
    fig, ax = plt.subplots()
    seasons = ["Winter", "Spring", "Summer", "Fall"]
    x = np.arange(4)
    w = 0.38
    for off, cls, c in ((-w / 2, "Working day", config.NAVY), (w / 2, "Non-working day", config.ORANGE)):
        q = ps[ps["day_class"] == cls].set_index("season_name").reindex(seasons)
        ax.bar(x + off, q["p90_daily_peak_hour_rentals"], w, color=c, label=f"{cls}: 90th percentile")
        ax.scatter(x + off, q["median_daily_peak_hour_rentals"], color="white", edgecolor="#3e4c59", zorder=3, s=28,
                   label="Median (both day types)" if cls == "Working day" else None)
    ax.set_xticks(x, seasons)
    ax.set_ylabel("Rentals in the day's busiest hour, 2012")
    ax.set_xlabel("Season (astronomical; winter = 21 Dec - 20 Mar)")
    q = ps[ps["day_class"] == "Working day"].set_index("season_name")
    p90 = q["p90_daily_peak_hour_rentals"]
    ax.set_title(f"On 1 in 10 {p90.idxmax().lower()} working days of 2012 the busiest hour reached "
                 f"{p90.max():.0f}+ rentals; in winter that level is {100 * (1 - p90['Winter'] / p90.max()):.0f}% lower "
                 f"({p90['Winter']:.0f})")
    ax.legend(loc="upper left", fontsize=8.5)
    ax.set_ylim(0, ps["p90_daily_peak_hour_rentals"].max() * 1.2)
    finish(fig, path, extra_note="Bars: 90th percentile of each day's busiest-hour rentals; dots: median. "
                                 "Holiday and weekend days pooled as non-working days.")


def run(hourly: pd.DataFrame) -> dict:
    h = add_class(hourly)
    share = hourly_share(h)
    windows = peak_windows(h, share)
    seasons = peak_by_season(h, share)
    heat = heatmap_table(h)
    low = low_demand_windows(h)
    out = config.RESULTS_DIR
    share.round(3).to_csv(out / "bq4_hourly_share.csv", index=False)
    windows.to_csv(out / "bq4_peak_windows.csv", index=False)
    seasons.to_csv(out / "bq4_peak_by_season.csv", index=False)
    heat.to_csv(out / "bq4_hour_dow_heatmap_2012.csv")
    low.to_csv(out / "bq4_low_demand_windows.csv", index=False)
    v = config.VISUALS_DIR
    chart_share(share, windows, v / "bq4_peak_windows.png")
    chart_heatmap(heat, v / "bq4_hour_dow_heatmap.png")
    chart_season(seasons, v / "bq4_peak_hour_load_by_season.png")
    return {"share": share, "windows": windows, "seasons": seasons}
