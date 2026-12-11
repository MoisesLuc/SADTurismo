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


def empty_month_data():
    return {
        "trips": 0,
        "trips_observed": False,
        "passengers": 0,
        "passenger_entries": 0,
        "blank_passenger_fields": 0,
    }


def empty_year_data():
    return {month: empty_month_data() for month in MONTHS}


def parse_count(value, label):
    try:
        count = int(value)
    except ValueError as error:
        raise ValueError(f"Valor inválido para {label}: {value!r}. Use um número inteiro.") from error
    if count < 0:
        raise ValueError(f"O valor de {label} não pode ser negativo.")
    return count


def read_month_block_data(rows):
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

    monthly = empty_year_data()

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
            month_data["trips_observed"] = True
            passenger_value = fields[3].strip()
            if not passenger_value:
                month_data["blank_passenger_fields"] += 1
                continue

            month_data["passengers"] += parse_count(
                passenger_value, f"passageiros em {month}"
            )
            month_data["passenger_entries"] += 1

    return monthly


def read_year_table_data(rows):
    required_headers = {"ano", "mes", "passageiros", "viagens"}
    header_row_index = None
    header_columns = {}
    for row_index, row in enumerate(rows):
        columns = {normalize(value): index for index, value in enumerate(row)}
        if required_headers.issubset(columns):
            header_row_index = row_index
            header_columns = columns
            break

    if header_row_index is None:
        return None

    month_by_label = {normalize(month): month for month in MONTHS}
    yearly_data = {}
    seen_periods = set()
    for row in rows[header_row_index + 1 :]:
        fields = {name: row[index].strip() if index < len(row) else "" for name, index in header_columns.items()}
        if not any(fields[name] for name in required_headers):
            continue
        if not fields["ano"] or not fields["mes"]:
            raise ValueError("Cada linha mensal precisa informar Ano e Mês.")

        try:
            year = int(fields["ano"])
        except ValueError as error:
            raise ValueError(f"Ano inválido: {fields['ano']!r}.") from error

        month = month_by_label.get(normalize(fields["mes"]))
        if month is None:
            raise ValueError(f"Mês inválido: {fields['mes']!r}.")
        period = (year, month)
        if period in seen_periods:
            raise ValueError(f"Há mais de uma linha para {month} de {year}.")
        seen_periods.add(period)

        monthly = yearly_data.setdefault(year, empty_year_data())
        month_data = monthly[month]
        trips_value = fields["viagens"]
        passenger_value = fields["passageiros"]
        if trips_value:
            month_data["trips"] = parse_count(trips_value, f"viagens em {month} de {year}")
            month_data["trips_observed"] = True
        if passenger_value:
            month_data["passengers"] = parse_count(
                passenger_value, f"passageiros em {month} de {year}"
            )
            month_data["passenger_entries"] = 1
        if trips_value and not passenger_value:
            month_data["blank_passenger_fields"] = 1

    if not yearly_data:
        raise ValueError("O CSV com colunas Ano, Mês, Passageiros e Viagens não contém dados.")
    return yearly_data


def read_year_label(rows):
    for row in rows:
        for column_index, cell in enumerate(row):
            normalized = normalize(cell)
            if normalized.startswith("ano:"):
                value = cell.split(":", 1)[1].strip()
                if not value:
                    value = next(
                        (candidate.strip() for candidate in row[column_index + 1 :] if candidate.strip()),
                        "",
                    )
                if not value:
                    raise ValueError("A primeira linha precisa informar o ano, por exemplo: Ano:,2026.")
                try:
                    return int(value)
                except ValueError as error:
                    raise ValueError(f"Ano inválido: {value!r}.") from error

            if normalized == "ano":
                value = next(
                    (candidate.strip() for candidate in row[column_index + 1 :] if candidate.strip()),
                    "",
                )
                if not value:
                    raise ValueError("A primeira linha precisa informar o ano, por exemplo: Ano:,2026.")
                try:
                    return int(value)
                except ValueError as error:
                    raise ValueError(f"Ano inválido: {value!r}.") from error
    return None


def read_yearly_data(csv_paths):
    yearly_data = {}
    multiple_files = len(csv_paths) > 1

    for csv_path in csv_paths:
        try:
            with csv_path.open(encoding="utf-8-sig", newline="") as file:
                rows = list(csv.reader(file))

            file_data = read_year_table_data(rows)
            if file_data is None:
                year = read_year_label(rows)
                if multiple_files and year is None:
                    raise ValueError(
                        "Para combinar vários arquivos no formato mensal, cada CSV "
                        "precisa informar o ano na primeira linha (Ano:,2026)."
                    )
                file_data = {year: read_month_block_data(rows)}
        except (OSError, UnicodeError, csv.Error, ValueError) as error:
            raise ValueError(f"{csv_path.name}: {error}") from error

        for year, monthly in file_data.items():
            if year in yearly_data:
                raise ValueError(
                    f"O ano {year} aparece em mais de um arquivo. "
                    "Use apenas um CSV completo por ano."
                )
            yearly_data[year] = monthly

    if not yearly_data:
        raise ValueError("Nenhum CSV anual foi selecionado.")
    return yearly_data


def find_csv_paths(requested_paths, default_folder):
    paths = []
    sources = requested_paths or [default_folder]
    for source in sources:
        if source.is_dir():
            paths.extend(sorted(source.glob("*.csv")))
        elif source.is_file():
            paths.append(source)
        else:
            raise FileNotFoundError(f"Arquivo ou pasta não encontrado: {source}")

    unique_paths = []
    seen = set()
    for path in paths:
        resolved = path.resolve()
        if resolved not in seen:
            unique_paths.append(resolved)
            seen.add(resolved)

    if not unique_paths:
        raise ValueError("Não encontrei arquivos CSV na pasta informada.")
    return unique_paths


def floor_value(value):
    return math.floor(value + 1e-9)


def format_average(value):
    return str(floor_value(value))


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
    trips = [
        monthly[month]["trips"] if monthly[month]["trips_observed"] else math.nan
        for month in MONTHS
    ]
    passengers = [
        monthly[month]["passengers"] if monthly[month]["passenger_entries"]
        else math.nan
        for month in MONTHS
    ]

    fig, ax = plt.subplots(figsize=(12, 6))
    bars = ax.bar(positions, passengers, color="#4285F4", label="Passageiros")
    ax.set_ylabel("Passageiros")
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
        if not math.isfinite(value):
            continue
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
            if not data["passenger_entries"]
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
        "'s/d' = mês sem dado; meses vazios não são tratados como zero.",
        ha="center",
        fontsize=9,
    )
    fig.tight_layout(rect=(0, 0.05, 1, 0.92))
    return fig


def plot_trips_and_average(monthly):
    positions = list(range(len(MONTHS)))
    trips = [
        monthly[month]["trips"] if monthly[month]["trips_observed"] else math.nan
        for month in MONTHS
    ]
    averages = [
        monthly[month]["passengers"] / monthly[month]["trips"]
        if monthly[month]["trips_observed"]
        and monthly[month]["trips"] > 0
        and monthly[month]["passenger_entries"]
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

    for bar, month, value in zip(bars, MONTHS, trips):
        label = str(monthly[month]["trips"]) if math.isfinite(value) else "s/d"
        height = bar.get_height()
        if not math.isfinite(height):
            height = 0
        secondary_ax.annotate(
            label,
            (bar.get_x() + bar.get_width() / 2, height),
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
        "Meses vazios são tratados como dados ausentes, não como zero; sem dado não há média.",
        ha="center",
        fontsize=9,
    )
    fig.tight_layout(rect=(0, 0.05, 1, 0.92))
    return fig


def get_monthly_average(month_data):
    if (
        month_data["trips_observed"]
        and month_data["trips"] > 0
        and month_data["passenger_entries"]
    ):
        return month_data["passengers"] / month_data["trips"]
    return None


def forecast_average_series(yearly_data, forecast_year, target_months):
    annual_levels = {}
    seasonal_ratios = {month: [] for month in MONTHS}

    for year, monthly in yearly_data.items():
        observations = {
            month: get_monthly_average(monthly[month])
            for month in MONTHS
        }
        known_values = [value for value in observations.values() if value is not None]
        if not known_values:
            continue
        if any(value == 0 for value in known_values):
            raise ValueError(
                "O modelo multiplicativo não pode ajustar médias iguais a zero. "
                "Deixe meses sem dados vazios; para zeros reais, é preciso outro modelo."
            )

        level = sum(known_values) / len(known_values)
        annual_levels[year] = level
        for month, value in observations.items():
            if value is not None:
                seasonal_ratios[month].append(value / level)

    if not annual_levels:
        raise ValueError("Não há médias mensais observadas para fazer a previsão.")

    indices = {
        month: sum(ratios) / len(ratios)
        for month, ratios in seasonal_ratios.items()
        if ratios
    }
    if any(month not in indices for month in target_months):
        missing = [month for month in target_months if month not in indices]
        raise ValueError(
            f"Não há dados históricos para estimar a média em: {', '.join(missing)}."
        )

    index_mean = sum(indices.values()) / len(indices)
    indices = {month: index / index_mean for month, index in indices.items()}

    known_years = sorted(year for year in annual_levels if year is not None)
    if len(known_years) >= 2 and forecast_year is not None:
        x_values = [year - known_years[0] for year in known_years]
        log_levels = [math.log(annual_levels[year]) for year in known_years]
        x_mean = sum(x_values) / len(x_values)
        y_mean = sum(log_levels) / len(log_levels)
        denominator = sum((x - x_mean) ** 2 for x in x_values)
        slope = (
            sum((x - x_mean) * (y - y_mean) for x, y in zip(x_values, log_levels))
            / denominator
            if denominator
            else 0
        )
        intercept = y_mean - slope * x_mean
        future_level = math.exp(intercept + slope * (forecast_year - known_years[0]))
        method = "Índices sazonais multiplicativos com tendência log-linear"
    else:
        latest_year = max(annual_levels, key=lambda year: -1 if year is None else year)
        future_level = annual_levels[latest_year]
        method = "Índices sazonais multiplicativos, sem tendência (um ciclo)"

    predictions = {
        month: future_level * indices[month]
        for month in target_months
    }
    return {
        "predictions": predictions,
        "method": method,
        "seasonal_observations": {
            month: len(seasonal_ratios[month]) for month in target_months
        },
    }


def forecast_next_three_months(yearly_data):
    numbered_years = [year for year in yearly_data if year is not None]
    forecast_year = max(numbered_years) + 1 if numbered_years else None
    target_months = MONTHS[:3]
    average_model = forecast_average_series(
        yearly_data, forecast_year, target_months
    )

    return {
        "year": forecast_year,
        "months": average_model["predictions"],
        "model": average_model,
        "cycle_count": len(numbered_years) if numbered_years else len(yearly_data),
    }


def print_forecast(forecast):
    if forecast["year"] is None:
        print("\nPrevisão para os três primeiros meses do próximo ciclo anual:")
    else:
        print(f"\nPrevisão para os três primeiros meses de {forecast['year']}:")

    print(f"{'Mês':<18} {'Média prevista (passageiros/viagem)':>36}")
    for month, average in forecast["months"].items():
        label = f"{SHORT_MONTHS[MONTHS.index(month)]} {forecast['year'] or '(próx. ano)'}"
        print(
            f"{label:<18} {floor_value(average):>36}"
        )

    print(f"Modelo: {forecast['model']['method']}.")
    if forecast["cycle_count"] < 2:
        print(
            "Atenção: há apenas um ciclo anual. A previsão repete o perfil observado "
            "nos mesmos meses e não estima crescimento ou tendência."
        )
    elif any(forecast["model"]["seasonal_observations"][month] < 2 for month in forecast["months"]):
        print(
            "Atenção: alguns índices sazonais têm menos de dois anos de observações."
        )
    print("Valores fracionários são arredondados para baixo na tabela e nos gráficos.")


def plot_forecast(forecast):
    months = list(forecast["months"])
    labels = [
        f"{SHORT_MONTHS[MONTHS.index(month)]}\n{forecast['year'] or 'próx. ano'}"
        for month in months
    ]
    positions = list(range(len(months)))
    averages = [forecast["months"][month] for month in months]

    fig, ax = plt.subplots(figsize=(9, 5))
    ax.plot(
        positions,
        averages,
        color="#EA4335",
        marker="o",
        linewidth=2,
        label="Média prevista por viagem",
    )
    ax.fill_between(positions, averages, color="#EA4335", alpha=0.12)
    ax.set_ylabel("Passageiros por viagem")
    set_padded_integer_axis(ax, averages)
    ax.set_xticks(positions, labels)
    ax.grid(axis="y", alpha=0.3)
    ax.set_axisbelow(True)

    for position, value in zip(positions, averages):
        ax.annotate(
            str(floor_value(value)),
            (position, value),
            xytext=(0, 7),
            textcoords="offset points",
            ha="center",
            color="#D93025",
            fontsize=9,
            bbox=LABEL_BBOX,
        )

    ax.set_title("Previsão multiplicativa da média de passageiros por viagem")
    ax.legend(loc="upper left", frameon=False)
    fig.text(
        0.5,
        0.015,
        "Estimativa exploratória; meses sem registros são tratados como dados ausentes.",
        ha="center",
        fontsize=9,
    )
    fig.tight_layout(rect=(0, 0.05, 1, 0.92))
    return fig


def print_summary(monthly, year=None):
    total_trips = sum(
        data["trips"] for data in monthly.values() if data["trips_observed"]
    )
    total_passengers = sum(data["passengers"] for data in monthly.values())
    blank_passenger_fields = sum(data["blank_passenger_fields"] for data in monthly.values())
    missing_months = sum(not data["trips_observed"] for data in monthly.values())
    missing_passenger_totals = sum(
        data["trips_observed"] and not data["passenger_entries"]
        for data in monthly.values()
    )

    year_label = f" — {year}" if year is not None else ""
    print(f"Resumo mensal{year_label} (passageiros é o total informado para o mês):")
    print(f"{'Mês':<12} {'Viagens':>8} {'Passageiros':>13} {'Campos vazios':>15}")
    for month in MONTHS:
        data = monthly[month]
        trip_count = str(data["trips"]) if data["trips_observed"] else "s/d"
        passenger_total = str(data["passengers"]) if data["passenger_entries"] else "s/d"
        print(
            f"{month:<12} {trip_count:>8} {passenger_total:>13} "
            f"{data['blank_passenger_fields']:>15}"
        )

    apparent_average = total_passengers / total_trips if total_trips else math.nan
    print(
        f"\nTotal dos meses observados: {total_trips} viagens e {total_passengers} "
        "passageiros somados dos valores informados."
    )
    if total_trips:
        print(
            f"Média dos dados observados (passageiros ÷ viagens): "
            f"{apparent_average:.2f}."
        )
    if missing_months:
        print(
            f"Atenção: {missing_months} mês(es) sem registros foram tratados como "
            "dados ausentes, não como zero."
        )
    if missing_passenger_totals:
        print(
            f"Atenção: {missing_passenger_totals} mês(es) com viagens não têm total "
            "de passageiros informado."
        )
    print(
        f"Campos de passageiros vazios registrados: {blank_passenger_fields}; "
        "não foram tratados como zero."
    )
    print(
        "Se passar a registrar passageiros por viagem, substitua o total mensal atual "
        "pelas quantidades individuais para evitar somar o total duas vezes."
    )


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Analisa os CSVs anuais no template mensal e prevê a média de passageiros "
            "por viagem para os próximos três meses."
        )
    )
    parser.add_argument(
        "csv_paths",
        nargs="*",
        type=Path,
        help=(
            "Um ou mais CSVs anuais, ou uma pasta contendo os CSVs "
            "(padrão: todos os CSVs na pasta do projeto)."
        ),
    )
    args = parser.parse_args()

    try:
        project_folder = Path(__file__).resolve().parent
        csv_paths = find_csv_paths(args.csv_paths, project_folder)
        yearly_data = read_yearly_data(csv_paths)
        available_years = [year for year in yearly_data if year is not None]
        latest_year = max(available_years) if available_years else None
        monthly = yearly_data[latest_year]
        forecast = forecast_next_three_months(yearly_data)
    except (OSError, UnicodeError, csv.Error, ValueError) as error:
        parser.error(str(error))

    print_summary(monthly, latest_year)
    print_forecast(forecast)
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
