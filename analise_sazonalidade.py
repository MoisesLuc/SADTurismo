import argparse
import csv
import math
import unicodedata
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator


MONTHS = (
    "Janeiro",
    "Fevereiro",
    "Março",
    "Abril",
    "Maio",
    "Junho",
    "Julho",
    "Agosto",
    "Setembro",
    "Outubro",
    "Novembro",
    "Dezembro",
)
SHORT_MONTHS = ("Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez")


def normalize(value):

    return (
        unicodedata.normalize("NFKD", value.strip())
        .encode("ascii", "ignore")
        .decode("ascii")
        .casefold()
    )


def read_monthly_data(csv_path):
    with csv_path.open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.reader(file))

    month_by_label = {normalize(month): month for month in MONTHS}
    found_months = set()
    for row in rows:
        for column_index, cell in enumerate(row):
            month = month_by_label.get(normalize(cell))
            if month is not None:
                found_months.add(month)

    missing_headers = [month for month in MONTHS if month not in found_months]
    if missing_headers:
        raise ValueError(
            "Não encontrei os cabeçalhos dos 12 meses no CSV. "
            f"Meses ausentes: {', '.join(missing_headers)}."
        )

    monthly = {
        month: {
            "trips": 0,
            "passengers": 0,
            "passenger_entries": 0,
            "blank_passenger_fields": 0,
        }
        for month in MONTHS
    }

    active_month_columns = {}
    for row in rows:
        row_months = {}
        for column_index, cell in enumerate(row):
            month = month_by_label.get(normalize(cell))
            if month is not None:
                row_months[month] = column_index

        if row_months:
            active_month_columns = row_months
            continue

        for month, start_column in active_month_columns.items():
            fields = row[start_column + 1 : start_column + 5]
            fields += [""] * (4 - len(fields))
            if not any(value.strip() for value in fields):
                continue

            month_data = monthly[month]
            month_data["trips"] += 1
            passenger_value = fields[3].strip()
            if not passenger_value:
                month_data["blank_passenger_fields"] += 1
                continue

            try:
                passengers = int(passenger_value)
            except ValueError as error:
                raise ValueError(
                    f"Contagem de passageiros inválida em {month}: "
                    f"{passenger_value!r}. Use um número inteiro."
                ) from error

            if passengers < 0:
                raise ValueError(f"A contagem de passageiros em {month} não pode ser negativa.")

            month_data["passengers"] += passengers
            month_data["passenger_entries"] += 1

    return monthly


def format_average(value):
    return str(math.floor(value))


def set_padded_integer_axis(ax, values):
    finite_values = [value for value in values if math.isfinite(value)]
    maximum = max(finite_values, default=0)
    if maximum <= 0:
        upper_limit = 1
    else:
        raw_step = maximum / 6
        magnitude = 10 ** math.floor(math.log10(raw_step))
        step = next(
            candidate * magnitude
            for candidate in (1, 2, 2.5, 5, 10)
            if candidate * magnitude >= raw_step
        )
        step = max(1, math.ceil(step))
        upper_limit = math.ceil(maximum / step) * step
        if upper_limit <= maximum:
            upper_limit += step

    ax.set_ylim(0, upper_limit)
    ax.yaxis.set_major_locator(MaxNLocator(integer=True))


LABEL_BBOX = {"facecolor": "white", "edgecolor": "none", "alpha": 0.9, "pad": 1}


def add_axis_legend(ax, secondary_ax):
    handles, labels = ax.get_legend_handles_labels()
    secondary_handles, secondary_labels = secondary_ax.get_legend_handles_labels()
    ax.legend(
        handles + secondary_handles,
        labels + secondary_labels,
        loc="upper center",
        bbox_to_anchor=(0.5, 1.16),
        ncol=2,
        frameon=False,
    )


def plot_passengers_and_trips(monthly):
    positions = list(range(len(MONTHS)))
    trips = [monthly[month]["trips"] for month in MONTHS]
    passengers = [
        monthly[month]["passengers"]
        if monthly[month]["passenger_entries"] or not monthly[month]["trips"]
        else math.nan
        for month in MONTHS
    ]

    fig, ax = plt.subplots(figsize=(12, 6))
    bars = ax.bar(positions, passengers, color="#4285F4", label="Passageiros informados")
    ax.set_ylabel("Passageiros informados")
    set_padded_integer_axis(ax, passengers)
    ax.set_xticks(positions, SHORT_MONTHS)
    ax.grid(axis="y", alpha=0.3)
    ax.set_axisbelow(True)

    secondary_ax = ax.twinx()
    secondary_ax.set_zorder(ax.get_zorder() + 1)
    secondary_ax.patch.set_visible(False)
    secondary_ax.plot(
        positions,
        trips,
        color="#EA4335",
        marker="o",
        linewidth=2,
        label="Viagens",
    )
    secondary_ax.set_ylabel("Número de viagens")
    set_padded_integer_axis(secondary_ax, trips)

    for position, value in zip(positions, trips):
        secondary_ax.annotate(
            str(value),
            (position, value),
            xytext=(0, 7),
            textcoords="offset points",
            ha="center",
            color="#D93025",
            fontsize=9,
            bbox=LABEL_BBOX,
        )

    for bar, month in zip(bars, MONTHS):
        data = monthly[month]
        label = (
            "s/d"
            if data["trips"] and not data["passenger_entries"]
            else str(data["passengers"])
        )
        height = bar.get_height()
        if not math.isfinite(height):
            height = 0
        inside_bar = height > 0 and label != "s/d"
        secondary_ax.annotate(
            label,
            (bar.get_x() + bar.get_width() / 2, height),
            xycoords=ax.transData,
            xytext=(0, -12 if inside_bar else 3),
            textcoords="offset points",
            ha="center",
            va="top" if inside_bar else "bottom",
            fontsize=9,
            color="white" if inside_bar else "black",
            bbox=(
                {"facecolor": "#4285F4", "edgecolor": "none", "pad": 1}
                if inside_bar
                else LABEL_BBOX
            ),
        )

    ax.set_title("Análise sazonal por mês")
    add_axis_legend(ax, secondary_ax)
    fig.text(
        0.5,
        0.015,
        "Passageiros: total mensal informado. Viagens: linhas com dados no bloco do mês. "
        "'s/d' = mês com viagens, mas sem total de passageiros.",
        ha="center",
        fontsize=9,
    )
    fig.tight_layout(rect=(0, 0.05, 1, 0.92))
    return fig


def plot_trips_and_average(monthly):
    positions = list(range(len(MONTHS)))
    trips = [monthly[month]["trips"] for month in MONTHS]
    averages = [
        monthly[month]["passengers"] / monthly[month]["trips"]
        if monthly[month]["trips"] and monthly[month]["passenger_entries"]
        else math.nan
        for month in MONTHS
    ]

    fig, ax = plt.subplots(figsize=(12, 6))
    bars = ax.bar(positions, trips, color="#4285F4", label="Número de viagens")
    ax.set_ylabel("Número de viagens")
    set_padded_integer_axis(ax, trips)
    ax.set_xticks(positions, SHORT_MONTHS)
    ax.grid(axis="y", alpha=0.3)
    ax.set_axisbelow(True)

    secondary_ax = ax.twinx()
    secondary_ax.set_zorder(ax.get_zorder() + 1)
    secondary_ax.patch.set_visible(False)
    secondary_ax.plot(
        positions,
        averages,
        color="#EA4335",
        marker="o",
        linewidth=2,
        label="Passageiros por viagem (média)",
    )
    secondary_ax.fill_between(positions, averages, color="#EA4335", alpha=0.12)
    secondary_ax.set_ylabel("Passageiros por viagem")
    set_padded_integer_axis(secondary_ax, averages)

    for bar, value in zip(bars, trips):
        secondary_ax.annotate(
            str(value),
            (bar.get_x() + bar.get_width() / 2, bar.get_height()),
            xycoords=ax.transData,
            xytext=(0, 3),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=9,
            bbox=LABEL_BBOX,
        )

    for position, value in zip(positions, averages):
        if not math.isnan(value):
            secondary_ax.annotate(
                format_average(value),
                (position, value),
                xytext=(0, 7),
                textcoords="offset points",
                ha="center",
                color="#D93025",
                fontsize=9,
                bbox=LABEL_BBOX,
            )

    ax.set_title("Viagens e média de passageiros por viagem")
    add_axis_legend(ax, secondary_ax)
    fig.text(
        0.5,
        0.015,
        "Média = total mensal de passageiros informado ÷ viagens realizadas. "
        "Campos vazios não são tratados como zero; meses sem dados não têm média.",
        ha="center",
        fontsize=9,
    )
    fig.tight_layout(rect=(0, 0.05, 1, 0.92))
    return fig


def print_summary(monthly):
    total_trips = sum(data["trips"] for data in monthly.values())
    total_passengers = sum(data["passengers"] for data in monthly.values())
    blank_passenger_fields = sum(data["blank_passenger_fields"] for data in monthly.values())
    months_without_passenger_total = sum(
        data["trips"] > 0 and data["passenger_entries"] == 0
        for data in monthly.values()
    )

    print("Resumo mensal (passageiros é o total informado para o mês):")
    print(f"{'Mês':<12} {'Viagens':>8} {'Passageiros':>13} {'Campos vazios':>15}")
    for month in MONTHS:
        data = monthly[month]
        passenger_total = (
            str(data["passengers"])
            if data["passenger_entries"] or not data["trips"]
            else "s/d"
        )
        print(
            f"{month:<12} {data['trips']:>8} {passenger_total:>13} "
            f"{data['blank_passenger_fields']:>15}"
        )

    apparent_average = total_passengers / total_trips if total_trips else math.nan
    print(
        f"\nTotal do período: {total_trips} viagens e {total_passengers} passageiros "
        f"somados dos valores informados."
    )
    if total_trips:
        average_label = (
            "Média do período"
            if months_without_passenger_total == 0
            else "Média parcial do período"
        )
        print(
            f"{average_label} (passageiros informados ÷ viagens): {apparent_average:.2f}."
        )
    if months_without_passenger_total:
        print(
            f"Atenção: {months_without_passenger_total} mês(es) com viagens não têm total "
            "de passageiros informado."
        )
    print(
        f"Campos de passageiros vazios em linhas de viagem: {blank_passenger_fields}; "
        "essas linhas continuam contando como viagens."
    )
    print(
        "Se passar a registrar passageiros por viagem, substitua o total mensal atual "
        "pelas quantidades individuais para evitar somar o total duas vezes."
    )


def main():
    parser = argparse.ArgumentParser(
        description="Analisa sazonalidade mensal de viagens e passageiros."
    )
    default_csv_path = Path(__file__).resolve().parent / "Análise SAD - Tabela Viagens.csv"
    parser.add_argument(
        "csv_path",
        nargs="?",
        type=Path,
        default=default_csv_path,
        help="Caminho para o CSV (padrão: arquivo na pasta do projeto).",
    )
    args = parser.parse_args()

    if not args.csv_path.is_file():
        parser.error(f"arquivo CSV não encontrado: {args.csv_path}")

    try:
        monthly = read_monthly_data(args.csv_path)
    except (OSError, UnicodeError, csv.Error, ValueError) as error:
        parser.error(str(error))

    print_summary(monthly)
    plot_passengers_and_trips(monthly)
    plot_trips_and_average(monthly)
    print(
        "Os gráficos estão abertos. Feche as janelas dos gráficos para encerrar o programa.",
        flush=True,
    )
    plt.show()


if __name__ == "__main__":
    main()
