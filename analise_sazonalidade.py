import argparse
import csv
from pathlib import Path

import matplotlib.pyplot as plt

from apresentacao import (
    format_forecast,
    format_summary,
    plot_forecast,
    plot_passengers_and_trips,
    plot_trips_and_average,
)
from dados_csv import find_csv_paths, read_yearly_data
from funcoes_gerais import forecast_next_three_months


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Analisa os CSVs anuais no template mensal e prevê a média de passageiros "
            "por viagem para os três meses após o último mês com dados."
        )
    )
    parser.add_argument(
        "csv_paths",
        nargs="*",
        type=Path,
        help=(
            "Um ou mais CSVs anuais, ou uma pasta contendo os CSVs "
            "(padrão: todos os CSVs na pasta data do projeto)."
        ),
    )
    args = parser.parse_args()

    try:
        data_folder = Path(__file__).resolve().parent / "data"
        csv_paths = find_csv_paths(args.csv_paths, data_folder)
        yearly_data = read_yearly_data(csv_paths)
        forecast = forecast_next_three_months(yearly_data)
        latest_year = forecast["last_observed_period"][0]
        available_years = [year for year in yearly_data if year is not None]
        if latest_year is None and available_years:
            latest_year = max(available_years)
        monthly = yearly_data[latest_year]
    except (OSError, UnicodeError, csv.Error, ValueError) as error:
        parser.error(str(error))

    print(format_summary(monthly, latest_year))
    print()
    print(format_forecast(forecast))
    plot_passengers_and_trips(monthly)
    plot_trips_and_average(monthly)
    plot_forecast(forecast)
    print(
        "Os gráficos estão abertos. Feche as janelas dos gráficos para encerrar o programa.",
        flush=True,
    )
    plt.show()


if __name__ == "__main__":
    main()
