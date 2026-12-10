"""Business question 1: growth, weekly and intraday seasonality, casual vs registered users."""
import numpy as np
import pandas as pd
from statsmodels.tsa.seasonal import STL

from . import config
from .plotting import finish, plt

USERS = ["casual", "registered", "cnt"]


def yearly(daily: pd.DataFrame) -> pd.DataFrame:
    g = daily.groupby("year").agg(days=("date", "size"), casual=("casual", "sum"),
                                  registered=("registered", "sum"), cnt=("cnt", "sum"))
    g["casual_share_pct"] = (100 * g["casual"] / g["cnt"]).round(2)
    g["mean_daily_rentals"] = (g["cnt"] / g["days"]).round(1)
    return g.reset_index()


def yoy(daily: pd.DataFrame) -> pd.DataFrame:
    y = daily.groupby("year")[USERS].sum()
    rows = [{"segment": "total" if u == "cnt" else u, "rentals_2011": int(y.loc[2011, u]),
             "rentals_2012": int(y.loc[2012, u]),
             "growth_pct": round(100 * (y.loc[2012, u] / y.loc[2011, u] - 1), 2)} for u in USERS]
    return pd.DataFrame(rows)


def monthly(daily: pd.DataFrame) -> pd.DataFrame:
    m = daily.pivot_table(index="month", columns="year", values=["cnt", "casual"], aggfunc="sum")
    out = pd.DataFrame({"month": m.index,
                        "cnt_2011": m[("cnt", 2011)].values, "cnt_2012": m[("cnt", 2012)].values})
    out["growth_pct"] = (100 * (out["cnt_2012"] / out["cnt_2011"] - 1)).round(1)
    out["casual_share_2011_pct"] = (100 * m[("casual", 2011)].values / out["cnt_2011"]).round(1)
    out["casual_share_2012_pct"] = (100 * m[("casual", 2012)].values / out["cnt_2012"]).round(1)
    return out


def half_year_growth(daily: pd.DataFrame) -> pd.DataFrame:
    d = daily.assign(half=np.where(daily["month"] <= 6, "Jan-Jun", "Jul-Dec"))
    p = d.pivot_table(index="half", columns="year", values="cnt", aggfunc="sum")
    p["growth_pct"] = (100 * (p[2012] / p[2011] - 1)).round(1)
    return p.reset_index().rename(columns={2011: "cnt_2011", 2012: "cnt_2012"})


def dow_profile(daily: pd.DataFrame) -> pd.DataFrame:
    g = daily.groupby(["year", "dow"]).agg(n_days=("date", "size"), casual=("casual", "mean"),
                                           registered=("registered", "mean"), cnt=("cnt", "mean")).round(1)
    g = g.reset_index()
    g["dow"] = pd.Categorical(g["dow"], config.DOW_ORDER, ordered=True)
    return g.sort_values(["year", "dow"])


def daytype_split(daily: pd.DataFrame) -> pd.DataFrame:
    d = daily.assign(day_class=np.where(daily["workingday"] == 1, "Working day", "Non-working day"))
    g = d.groupby(["year", "day_class"]).agg(n_days=("date", "size"), casual=("casual", "mean"),
                                             registered=("registered", "mean"), cnt=("cnt", "mean"),
                                             casual_sum=("casual", "sum"), cnt_sum=("cnt", "sum"))
    g["casual_share_pct"] = (100 * g["casual_sum"] / g["cnt_sum"]).round(1)
    return g.drop(columns=["casual_sum", "cnt_sum"]).round(1).reset_index()


def hourly_profile(hourly: pd.DataFrame) -> pd.DataFrame:
    h = hourly.assign(day_class=np.where(hourly["workingday"] == 1, "Working day", "Non-working day"))
    g = h.groupby(["year", "day_class", "hr"])[USERS].mean().round(1).reset_index()
    return g


def seasonal_strength(daily: pd.DataFrame) -> pd.DataFrame:
    """Weekly seasonal strength = max(0, 1 - Var(remainder) / Var(seasonal + remainder)) from STL."""
    rows = []
    for u in USERS:
        s = daily.set_index("date")[u].astype(float).asfreq("D")
        fit = STL(s, period=config.SEASONAL_PERIOD, robust=True).fit()
        fs = max(0.0, 1 - np.var(fit.resid) / np.var(fit.seasonal + fit.resid))
        ft = max(0.0, 1 - np.var(fit.resid) / np.var(fit.trend + fit.resid))
        rows.append({"series": "total" if u == "cnt" else u, "weekly_seasonal_strength": round(fs, 3),
                     "trend_strength": round(ft, 3)})
    return pd.DataFrame(rows)


def descriptive_stats(daily: pd.DataFrame) -> pd.DataFrame:
    """Phase 6 overview: distribution of daily rentals and daily weather, by year."""
    cols = {"cnt": "Rentals per day (total)", "casual": "Casual rentals per day",
            "registered": "Registered rentals per day", "temp_c": "Air temperature (C)",
            "hum_pct": "Relative humidity (%)", "wind": "Wind speed (dataset units)"}
    rows = []
    for period, d in (("2011", daily[daily["year"] == 2011]), ("2012", daily[daily["year"] == 2012]),
                      ("2011-2012", daily)):
        for c, label in cols.items():
            s = d[c]
            rows.append({"period": period, "variable": label, "n_days": len(s), "mean": s.mean(), "sd": s.std(),
                         "min": s.min(), "p25": s.quantile(0.25), "median": s.median(), "p75": s.quantile(0.75),
                         "max": s.max(), "cv": s.std() / s.mean()})
    return pd.DataFrame(rows).round(2)


def correlations(daily: pd.DataFrame) -> pd.DataFrame:
    """Spearman rank correlations of daily rentals with weather, within each year (removes the growth step)."""
    rows = []
    for year in (2011, 2012):
        d = daily[daily["year"] == year]
        for target in USERS:
            for x in ("temp_c", "hum_pct", "wind", "weathersit"):
                rows.append({"year": year, "series": "total" if target == "cnt" else target, "variable": x,
                             "spearman_rho": round(d[target].corr(d[x], method="spearman"), 3)})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- charts
def chart_distribution(daily, path):
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 5.0))
    bins = np.arange(0, 9001, 500)
    med = daily.groupby("year")["cnt"].median()
    for year, c in ((2011, config.GREY), (2012, config.NAVY)):
        d = daily[daily["year"] == year]
        style = ({"histtype": "stepfilled", "color": c, "alpha": 0.55} if year == 2011
                 else {"histtype": "step", "color": c, "lw": 2.0})
        a1.hist(d["cnt"], bins=bins, label=f"{year} (median {med[year]:,.0f})", **style)
        a2.scatter(d["temp_c"], d["cnt"], s=9, color=c, alpha=0.6, label=str(year))
    a1.set_xlabel("Rentals per day")
    a1.set_ylabel("Number of days")
    a1.legend(loc="upper left", fontsize=8.5)
    a1.set_title("Distribution of daily rentals", fontsize=11)
    a2.set_xlabel("Daily mean air temperature (C)")
    a2.set_ylabel("Rentals per day")
    a2.set_ylim(0, None)
    a2.legend(loc="upper left", fontsize=8.5)
    a2.set_title("Daily rentals vs temperature", fontsize=11)
    fig.suptitle(f"Median daily rentals rose from {med[2011]:,.0f} (2011) to {med[2012]:,.0f} (2012); in both years "
                 "rentals rise with temperature and flatten on the hottest days",
                 x=0.01, ha="left", fontsize=12.5, fontweight="bold")
    finish(fig, path)



def chart_trend(daily, growth, path):
    d = daily.set_index("date")
    roll = d[["casual", "registered", "cnt"]].rolling(28, center=True, min_periods=14).mean()
    g = growth.set_index("segment")["growth_pct"]
    fig, ax = plt.subplots()
    ax.plot(d.index, d["cnt"], color=config.GREY, lw=0.6, alpha=0.6, label="Daily total (all users)")
    ax.plot(roll.index, roll["cnt"], color=config.TEAL, lw=2.2, label="Total, 28-day centred average")
    ax.plot(roll.index, roll["registered"], color=config.NAVY, lw=1.8, label="Registered, 28-day average")
    ax.plot(roll.index, roll["casual"], color=config.ORANGE, lw=1.8, label="Casual, 28-day average")
    ax.set_title(f"Rentals grew {g['total']:.0f}% in 2012, on top of a strong summer peak in both years")
    ax.set_ylabel("Rentals per day")
    ax.set_xlabel("Date")
    ax.set_ylim(0, None)
    ax.legend(loc="upper left", ncol=2, fontsize=9)
    finish(fig, path)


def chart_monthly(mon, path):
    fig, ax = plt.subplots()
    x = np.arange(12)
    w = 0.38
    ax.bar(x - w / 2, mon["cnt_2011"] / 1000, w, color=config.GREY, label="2011")
    ax.bar(x + w / 2, mon["cnt_2012"] / 1000, w, color=config.NAVY, label="2012")
    for i, r in mon.iterrows():
        ax.text(i + w / 2, r["cnt_2012"] / 1000 + 3, f"+{r['growth_pct']:.0f}%", ha="center", fontsize=8,
                color=config.NAVY)
    ax.set_xticks(x, ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"])
    ax.set_ylabel("Rentals per month (thousands)")
    ax.set_xlabel("Month")
    lo, hi = mon["growth_pct"].min(), mon["growth_pct"].max()
    ax.set_title(f"Every month of 2012 beat 2011; growth ranged from +{lo:.0f}% to +{hi:.0f}%")
    ax.set_ylim(0, mon["cnt_2012"].max() / 1000 * 1.15)
    ax.legend(loc="upper left")
    finish(fig, path, extra_note="Labels: year-on-year growth of monthly rentals.")


def chart_weekly(dow, split, path):
    d = dow[dow["year"] == 2012].set_index("dow").reindex(config.DOW_ORDER)
    s = split[split["year"] == 2012].set_index("day_class")["casual_share_pct"]
    fig, ax = plt.subplots()
    x = np.arange(7)
    w = 0.38
    ax.bar(x - w / 2, d["registered"], w, color=config.NAVY, label="Registered")
    ax.bar(x + w / 2, d["casual"], w, color=config.ORANGE, label="Casual")
    ax.set_xticks(x, config.DOW_ORDER)
    ax.set_ylabel("Average rentals per day, 2012")
    ax.set_xlabel("Day of week")
    ax.set_title(f"Casual riders make {s['Non-working day']:.0f}% of rentals on non-working days "
                 f"but {s['Working day']:.0f}% on working days (2012)")
    ax.legend(loc="upper right", ncol=2)
    ax.set_ylim(0, d["registered"].max() * 1.15)
    finish(fig, path, extra_note="Non-working days = weekends and DC public holidays.")


def chart_hourly(prof, path):
    p = prof[prof["year"] == 2012]
    fig, axes = plt.subplots(1, 2, sharey=True, figsize=(10, 5.5))
    for ax, cls in zip(axes, ["Working day", "Non-working day"]):
        q = p[p["day_class"] == cls]
        ax.plot(q["hr"], q["registered"], color=config.NAVY, lw=2.2, marker="o", ms=3, label="Registered")
        ax.plot(q["hr"], q["casual"], color=config.ORANGE, lw=2.2, marker="o", ms=3, label="Casual")
        ax.set_title(cls, fontsize=11, loc="left")
        ax.set_xticks(range(0, 24, 3))
        ax.set_xlabel("Hour of day (start of hour)")
        ax.set_ylim(0, p[["registered", "casual"]].max().max() * 1.08)
    axes[0].set_ylabel("Average rentals per hour, 2012")
    axes[0].legend(loc="upper left")
    w = p[p["day_class"] == "Working day"].set_index("hr")["registered"]
    am, pm = int(w.loc[:11].idxmax()), int(w.loc[12:].idxmax())
    nw = p[p["day_class"] == "Non-working day"].set_index("hr")["casual"]
    fig.suptitle(f"Registered riders commute (peaks {am:02d}:00 and {pm:02d}:00 on working days); "
                 f"casual riders peak at {int(nw.idxmax()):02d}:00 on non-working days",
                 x=0.01, ha="left", fontsize=12.5, fontweight="bold")
    finish(fig, path, extra_note="Absent hours in hour.csv are counted as 0 rentals (see cleaning log).")


def run(daily: pd.DataFrame, hourly: pd.DataFrame) -> dict:
    out = config.RESULTS_DIR
    res = {
        "yearly": yearly(daily), "yoy": yoy(daily), "monthly": monthly(daily),
        "half": half_year_growth(daily), "dow": dow_profile(daily), "split": daytype_split(daily),
        "hourly": hourly_profile(hourly), "strength": seasonal_strength(daily),
        "describe": descriptive_stats(daily), "corr": correlations(daily),
    }
    res["yearly"].to_csv(out / "bq1_yearly_totals.csv", index=False)
    res["yoy"].to_csv(out / "bq1_yoy_growth.csv", index=False)
    res["monthly"].to_csv(out / "bq1_monthly.csv", index=False)
    res["half"].to_csv(out / "bq1_half_year_growth.csv", index=False)
    res["dow"].to_csv(out / "bq1_dow_profile.csv", index=False)
    res["split"].to_csv(out / "bq1_daytype_split.csv", index=False)
    res["hourly"].to_csv(out / "bq1_hourly_profile.csv", index=False)
    res["strength"].to_csv(out / "bq1_seasonal_strength.csv", index=False)
    res["describe"].to_csv(out / "eda_descriptive_stats.csv", index=False)
    res["corr"].to_csv(out / "eda_spearman_correlations.csv", index=False)
    v = config.VISUALS_DIR
    chart_trend(daily, res["yoy"], v / "bq1_daily_trend.png")
    chart_monthly(res["monthly"], v / "bq1_monthly_yoy.png")
    chart_weekly(res["dow"], res["split"], v / "bq1_weekly_profile.png")
    chart_hourly(res["hourly"], v / "bq1_hourly_profile.png")
    chart_distribution(daily, v / "eda_daily_distribution.png")
    return res
