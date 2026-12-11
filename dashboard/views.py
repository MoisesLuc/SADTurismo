import base64
import csv
from io import BytesIO
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from django.conf import settings
from django.shortcuts import render

from apresentacao import (
    plot_forecast,
    plot_passengers_and_trips,
    plot_trips_and_average,
)
from dados_csv import find_csv_paths, read_yearly_data
from funcoes_gerais import (
    floor_value,
    forecast_next_three_months,
    get_monthly_average,
)


def home(request):
    return render(request, "dashboard/home.html")


def figure_data_uri(figure):
    buffer = BytesIO()
    figure.savefig(buffer, format="png", dpi=120, bbox_inches="tight")
    plt.close(figure)
    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


def build_analysis_context():
    csv_paths = find_csv_paths([], Path(settings.BASE_DIR))
    yearly_data = read_yearly_data(csv_paths)
    forecast = forecast_next_three_months(yearly_data)

    latest_year = forecast["last_observed_period"][0]
    if latest_year is None:
        available_years = [year for year in yearly_data if year is not None]
        latest_year = max(available_years) if available_years else None
    monthly = yearly_data[latest_year]

    forecast_rows = [
        {
            "year": year,
            "month": month,
            "average": floor_value(average),
        }
        for (year, month), average in forecast["months"].items()
    ]
    latest_period_year, latest_month = forecast["last_observed_period"]
    latest_month_label = latest_month
    if latest_period_year is not None:
        latest_month_label = f"{latest_month} de {latest_period_year}"

    charts = [
        {
            "title": "Passageiros e viagens por mês",
            "image": figure_data_uri(plot_passengers_and_trips(monthly)),
            "alt": "Gráfico mensal com passageiros em colunas e viagens em linha",
        },
        {
            "title": "Viagens e média de passageiros por viagem",
            "image": figure_data_uri(plot_trips_and_average(monthly)),
            "alt": "Gráfico mensal com viagens em colunas e média de passageiros por viagem em linha",
        },
        {
            "title": "Previsão dos próximos 3 meses",
            "image": figure_data_uri(plot_forecast(forecast)),
            "alt": "Gráfico da previsão da média de passageiros por viagem",
        },
    ]

    return {
        "latest_year": latest_year,
        "latest_month": latest_month_label,
        "forecast_rows": forecast_rows,
        "charts": charts,
        "skipped_periods": [
            f"{month} {year}" if year is not None else month
            for year, month in forecast["skipped_periods"]
        ],
        "has_limited_history": forecast["cycle_count"] < 2,
    }


def analysis(request):
    try:
        context = build_analysis_context()
    except (OSError, UnicodeError, csv.Error, ValueError) as error:
        context = {"data_error": str(error)}
    return render(request, "dashboard/analysis.html", context)
