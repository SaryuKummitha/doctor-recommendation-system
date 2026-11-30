"""Turns appointment and slot data into the numbers and chart data for the analytics dashboard."""
import pandas as pd

WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri"]
HOURS = list(range(9, 17))


def build_analytics(appts, slots):
    appts = appts.copy()
    slots = slots.copy()
    appts["created_at"] = pd.to_datetime(appts["created_at"])
    appts["start_time"] = pd.to_datetime(appts["start_time"])
    slots["start_time"] = pd.to_datetime(slots["start_time"])
    slots["is_booked"] = slots["is_booked"].astype(int)
    appts["predicted_condition"] = appts["predicted_condition"].fillna("Not determined")

    # ---- KPI cards ----
    total = len(appts)
    lead_days = (appts["start_time"] - appts["created_at"]).dt.total_seconds() / 86400
    kpis = {
        "appointments": total,
        "urgent_share": round(float((appts["severity"] == "Urgent").mean() * 100), 1) if total else 0.0,
        "utilization": round(float(slots["is_booked"].mean() * 100), 1) if len(slots) else 0.0,
        "median_lead_days": round(float(lead_days.median()), 1) if total else 0.0,
    }

    # ---- Appointments by specialty, split by urgency ----
    by_spec = (appts.groupby(["specialty", "severity"]).size()
               .unstack(fill_value=0)
               .reindex(columns=["Urgent", "Routine"], fill_value=0))
    by_spec = by_spec.loc[by_spec.sum(axis=1).sort_values(ascending=False).index]

    # ---- Share of slots booked, per specialty ----
    util = (slots.groupby("specialty")["is_booked"].mean() * 100).round(1).sort_values(ascending=False)

    # ---- When appointments happen: weekday x hour ----
    appts["weekday"] = appts["start_time"].dt.dayofweek
    appts["hour"] = appts["start_time"].dt.hour
    grid = (appts.groupby(["weekday", "hour"]).size()
            .unstack(fill_value=0)
            .reindex(index=range(5), columns=HOURS, fill_value=0))
    peak = int(grid.values.max()) or 1
    heatmap = [
        {"day": WEEKDAYS[d],
         "cells": [{"count": int(c), "intensity": round(int(c) / peak, 2)} for c in grid.loc[d]]}
        for d in range(5)
    ]

    # ---- Most common predicted conditions ----
    conditions = appts["predicted_condition"].value_counts().head(10)

    # ---- Doctor level: does a higher rating mean a fuller schedule? ----
    doctors = (slots.groupby(["name", "specialty", "rating"])["is_booked"]
               .agg(booked="sum", total="count")
               .reset_index())
    doctors["utilization"] = (doctors["booked"] / doctors["total"] * 100).round(1)
    correlation = doctors["rating"].corr(doctors["utilization"])
    top_doctors = doctors.sort_values("utilization", ascending=False).head(10)

    # Chart data must be plain Python numbers so it can be sent to JavaScript
    charts = {
        "specialty": {
            "labels": by_spec.index.tolist(),
            "urgent": by_spec["Urgent"].tolist(),
            "routine": by_spec["Routine"].tolist(),
        },
        "utilization": {"labels": util.index.tolist(), "values": util.tolist()},
        "conditions": {"labels": conditions.index.tolist(), "values": conditions.tolist()},
        "scatter": [{"x": float(r), "y": float(u)}
                    for r, u in zip(doctors["rating"], doctors["utilization"])],
    }

    return {
        "kpis": kpis,
        "charts": charts,
        "heatmap": heatmap,
        "hours": HOURS,
        "correlation": round(float(correlation), 2) if pd.notna(correlation) else None,
        "top_doctors": top_doctors.to_dict("records"),
    }