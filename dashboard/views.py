import base64
import csv
import os
import tempfile
from io import BytesIO
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_POST
from vercel.blob import BlobError

from apresentacao import (
    plot_forecast,
    plot_comparison_average_passengers,
    plot_comparison_passengers,
    plot_passengers_and_trips,
    plot_trips_and_average,
)
from dashboard.report_storage import (
    data_directory,
    list_blob_reports,
    load_yearly_data,
    save_blob_report,
    uses_vercel_blob,
)
from dados_csv import read_yearly_data
from funcoes_gerais import (
    MONTHS,
    floor_value,
    forecast_next_three_months,
    find_latest_period,
)


def home(request):
    return render(request, "dashboard/home.html")


def how_to_use(request):
    return render(request, "dashboard/how_to_use.html")


def about(request):
    return render(request, "dashboard/about.html")


def _find_csvs_for_year(folder, year):
    matching_paths = []
    for path in folder.glob("*.csv"):
        if not path.is_file():
            continue

        file_years = read_yearly_data([path])
        if None in file_years:
            raise ValueError(
                f"O arquivo {path.name} não informa o ano; "
                "não é possível verificar se há conflito."
            )
        if year in file_years:
            if len(file_years) != 1:
                raise ValueError(
                    f"O arquivo {path.name} contém mais de um ano e não pode "
                    "ser substituído como um único relatório anual."
                )
            matching_paths.append(path)

    return matching_paths


def _new_report_path(folder, year):
    path = folder / f"Análise {year}.csv"
    suffix = 2
    while path.exists():
        path = folder / f"Análise {year}_{suffix}.csv"
        suffix += 1
    return path


@require_POST
def upload_csv(request):
    uploaded_file = request.FILES.get("file")
    if uploaded_file is None:
        return JsonResponse(
            {"error": "Selecione um arquivo CSV para enviar."},
            status=400,
        )
    if Path(uploaded_file.name).suffix.casefold() != ".csv":
        return JsonResponse(
            {"error": "O arquivo precisa ter a extensão .csv."},
            status=400,
        )

    try:
        blob_storage = uses_vercel_blob()
    except ValueError as error:
        return JsonResponse({"error": str(error)}, status=500)

    folder = data_directory()
    if not blob_storage:
        folder.mkdir(parents=True, exist_ok=True)
    temp_parent = None if blob_storage else folder
    with tempfile.TemporaryDirectory(
        prefix=".upload-",
        dir=temp_parent,
    ) as temp_dir:
        temp_path = Path(temp_dir) / "relatorio.csv"
        with temp_path.open("wb") as temp_file:
            for chunk in uploaded_file.chunks():
                temp_file.write(chunk)

        try:
            uploaded_years = read_yearly_data([temp_path])
        except (UnicodeError, csv.Error, ValueError) as error:
            return JsonResponse({"error": str(error)}, status=400)

        if None in uploaded_years or len(uploaded_years) != 1:
            return JsonResponse(
                {
                    "error": (
                        "O arquivo precisa informar um único ano para que "
                        "o sistema possa cadastrá-lo."
                    )
                },
                status=400,
            )

        year = next(iter(uploaded_years))
        try:
            matching_paths = (
                _find_csvs_for_year(folder, year)
                if folder.is_dir()
                else []
            )
            blob_reports = list_blob_reports() if blob_storage else {}
        except BlobError as error:
            return JsonResponse(
                {"error": f"Não foi possível acessar o armazenamento Vercel Blob: {error}"},
                status=503,
            )
        except (OSError, UnicodeError, csv.Error, ValueError) as error:
            return JsonResponse(
                {"error": f"Não foi possível verificar os relatórios existentes: {error}"},
                status=409,
            )

        replace_existing = request.POST.get("replace") == "true"
        has_conflict = bool(matching_paths) or year in blob_reports
        if has_conflict and not replace_existing:
            return JsonResponse(
                {
                    "duplicate": True,
                    "year": year,
                },
                status=409,
            )

        try:
            if blob_storage:
                save_blob_report(temp_path, year, replace_existing)
            else:
                destination = (
                    matching_paths[0]
                    if matching_paths
                    else _new_report_path(folder, year)
                )
                os.replace(temp_path, destination)
                for duplicate_path in matching_paths[1:]:
                    duplicate_path.unlink()
        except BlobError as error:
            return JsonResponse(
                {"error": f"Não foi possível salvar o relatório no Vercel Blob: {error}"},
                status=503,
            )
        except OSError as error:
            return JsonResponse(
                {"error": f"Não foi possível salvar o relatório: {error}"},
                status=500,
            )

    return JsonResponse(
        {
            "success": True,
            "year": year,
            "replaced": has_conflict,
        }
    )


def figure_data_uri(figure):
    buffer = BytesIO()
    figure.savefig(buffer, format="png", dpi=120, bbox_inches="tight")
    plt.close(figure)
    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


def build_analysis_context(
    selected_year=None,
    comparison_mode="single",
    start_year=None,
    end_year=None,
    selected_month=None,
):
    yearly_data = load_yearly_data()
    available_years = sorted(
        (year for year in yearly_data if year is not None),
        reverse=True,
    )
    latest_period = find_latest_period(yearly_data)
    latest_year = latest_period[0]
    if latest_year is None and available_years:
        latest_year = max(available_years)
    if selected_year is None:
        selected_year = latest_year
    elif selected_year not in yearly_data:
        raise ValueError(f"O ano {selected_year} não foi encontrado nos relatórios.")

    if comparison_mode not in {"single", "annual", "monthly"}:
        raise ValueError("Tipo de comparação inválido.")

    ascending_years = sorted(available_years)
    if start_year is None:
        start_year = ascending_years[0]
    elif start_year not in yearly_data:
        raise ValueError(f"O ano inicial {start_year} não foi encontrado.")
    if end_year is None:
        end_year = ascending_years[-1]
    elif end_year not in yearly_data:
        raise ValueError(f"O ano final {end_year} não foi encontrado.")
    if start_year > end_year:
        raise ValueError("O ano inicial precisa ser menor ou igual ao ano final.")
    comparison_years = [
        year for year in ascending_years if start_year <= year <= end_year
    ]

    if selected_month is None:
        selected_month = MONTHS[0]
    elif selected_month not in MONTHS:
        raise ValueError(f"O mês {selected_month!r} não é válido.")

    show_forecast = (
        comparison_mode == "single" and selected_year == latest_year
    )
    forecast = forecast_next_three_months(yearly_data) if show_forecast else None
    forecast_rows = (
        [
            {
                "year": year,
                "month": month,
                "average": floor_value(average),
            }
            for (year, month), average in forecast["months"].items()
        ]
        if forecast is not None
        else []
    )
    latest_period_year, latest_month = latest_period
    latest_month_label = latest_month
    if latest_period_year is not None:
        latest_month_label = f"{latest_month} de {latest_period_year}"

    if comparison_mode == "single":
        monthly = yearly_data[selected_year]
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
        ]
        if forecast is not None:
            charts.append(
                {
                    "title": "Previsão dos próximos 3 meses",
                    "image": figure_data_uri(plot_forecast(forecast)),
                    "alt": "Gráfico da previsão da média de passageiros por viagem",
                }
            )
    else:
        comparison_months = (
            MONTHS if comparison_mode == "annual" else (selected_month,)
        )
        comparison_period = "por mês" if comparison_mode == "annual" else f"em {selected_month}"
        compared_years_label = f"{start_year}–{end_year}"
        charts = [
            {
                "title": f"Passageiros {comparison_period} ({compared_years_label})",
                "image": figure_data_uri(
                    plot_comparison_passengers(
                        yearly_data,
                        comparison_years,
                        comparison_months,
                    )
                ),
                "alt": (
                    "Gráfico comparativo de passageiros em colunas agrupadas por ano"
                ),
            },
            {
                "title": f"Média de passageiros por viagem {comparison_period} ({compared_years_label})",
                "image": figure_data_uri(
                    plot_comparison_average_passengers(
                        yearly_data,
                        comparison_years,
                        comparison_months,
                    )
                ),
                "alt": (
                    "Gráfico comparativo da média de passageiros por viagem em colunas agrupadas por ano"
                ),
            },
        ]

    return {
        "latest_year": latest_year,
        "selected_year": selected_year,
        "available_years": available_years,
        "comparison_mode": comparison_mode,
        "start_year": start_year,
        "end_year": end_year,
        "comparison_years": comparison_years,
        "selected_month": selected_month,
        "months": MONTHS,
        "show_forecast": show_forecast,
        "latest_month": latest_month_label,
        "forecast_rows": forecast_rows,
        "charts": charts,
        "skipped_periods": [
            f"{month} {year}" if year is not None else month
            for year, month in (forecast["skipped_periods"] if forecast else [])
        ],
        "has_limited_history": forecast["cycle_count"] < 2 if forecast else False,
    }


def analysis(request):
    try:
        def request_year(parameter):
            value = request.GET.get(parameter)
            return int(value) if value else None

        context = build_analysis_context(
            selected_year=request_year("ano"),
            comparison_mode=request.GET.get("comparacao", "single"),
            start_year=request_year(
                "ano_inicio_anual"
                if request.GET.get("comparacao") == "annual"
                else "ano_inicio_mensal"
            ),
            end_year=request_year(
                "ano_fim_anual"
                if request.GET.get("comparacao") == "annual"
                else "ano_fim_mensal"
            ),
            selected_month=request.GET.get("mes"),
        )
    except (BlobError, OSError, UnicodeError, csv.Error, ValueError) as error:
        context = {"data_error": str(error)}
    return render(request, "dashboard/analysis.html", context)
