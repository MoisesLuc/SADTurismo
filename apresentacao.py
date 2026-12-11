import math

import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator

from funcoes_gerais import (
    MONTHS,
    SHORT_MONTHS,
    floor_value,
    format_average,
    get_monthly_average,
)


LABEL_BBOX = {"facecolor": "white", "edgecolor": "none", "alpha": 0.9, "pad": 1}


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
        label = "s/d" if not data["passenger_entries"] else str(data["passengers"])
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

    add_axis_legend(ax, secondary_ax)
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

    add_axis_legend(ax, secondary_ax)
    fig.tight_layout(rect=(0, 0.05, 1, 0.92))
    return fig


def _plot_comparison_legend(ax, series_count):
    ax.legend(
        loc="upper center",
        bbox_to_anchor=(0.5, 1.14),
        ncol=min(4, series_count),
        frameon=False,
    )


def _comparison_axes(years, months, y_label):
    positions = list(range(len(months)))
    width = 0.8 / len(years)
    colors = plt.get_cmap("tab10").colors
    fig, ax = plt.subplots(figsize=(12, 6))
    ax.set_xticks(positions, [SHORT_MONTHS[MONTHS.index(month)] for month in months])
    ax.set_ylabel(y_label)
    ax.grid(axis="y", alpha=0.3)
    ax.set_axisbelow(True)
    return fig, ax, positions, width, colors


def plot_comparison_passengers(yearly_data, years, months):
    fig, ax, positions, width, colors = _comparison_axes(
        years, months, "Passageiros"
    )
    passenger_values = []

    for year_index, year in enumerate(years):
        offset = (year_index - (len(years) - 1) / 2) * width
        monthly = yearly_data[year]
        passengers = [
            monthly[month]["passengers"]
            if monthly[month]["passenger_entries"]
            else math.nan
            for month in months
        ]
        color = colors[year_index % len(colors)]
        bars = ax.bar(
            [position + offset for position in positions],
            passengers,
            width=width * 0.9,
            color=color,
            label=str(year),
        )
        passenger_values.extend(passengers)

        for bar, value in zip(bars, passengers):
            if math.isfinite(value):
                ax.annotate(
                    str(floor_value(value)),
                    (bar.get_x() + bar.get_width() / 2, value),
                    xytext=(0, 3),
                    textcoords="offset points",
                    ha="center",
                    fontsize=8,
                    bbox=LABEL_BBOX,
                )

    set_padded_integer_axis(ax, passenger_values)
    _plot_comparison_legend(ax, len(years))
    fig.tight_layout(rect=(0, 0.05, 1, 0.88))
    return fig


def plot_comparison_average_passengers(yearly_data, years, months):
    fig, ax, positions, width, colors = _comparison_axes(
        years, months, "Passageiros por viagem (média)"
    )
    average_values = []

    for year_index, year in enumerate(years):
        offset = (year_index - (len(years) - 1) / 2) * width
        monthly = yearly_data[year]
        averages = []
        for month in months:
            average = get_monthly_average(monthly[month])
            averages.append(average if average is not None else math.nan)

        color = colors[year_index % len(colors)]
        bars = ax.bar(
            [position + offset for position in positions],
            averages,
            width=width * 0.9,
            color=color,
            label=str(year),
        )
        average_values.extend(averages)

        for bar, value in zip(bars, averages):
            if math.isfinite(value):
                ax.annotate(
                    format_average(value),
                    (bar.get_x() + bar.get_width() / 2, value),
                    xytext=(0, 3),
                    textcoords="offset points",
                    ha="center",
                    fontsize=8,
                    bbox=LABEL_BBOX,
                )

    set_padded_integer_axis(ax, average_values)
    _plot_comparison_legend(ax, len(years))
    fig.tight_layout(rect=(0, 0.05, 1, 0.88))
    return fig


def plot_forecast(forecast):
    labels = [
        f"{SHORT_MONTHS[MONTHS.index(month)]}\n{year or 'após dados'}"
        for year, month in forecast["periods"]
    ]
    positions = list(range(len(forecast["periods"])))
    averages = [forecast["months"][period] for period in forecast["periods"]]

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

    ax.legend(loc="upper left", frameon=False)
    fig.tight_layout(rect=(0, 0.05, 1, 0.92))
    return fig


def format_forecast(forecast):
    lines = []
    last_year, last_month = forecast["last_observed_period"]
    last_label = SHORT_MONTHS[MONTHS.index(last_month)]
    if last_year is not None:
        last_label = f"{last_label} de {last_year}"
    lines.append(
        f"Último mês com dados: {last_label}. Previsões para os próximos meses válidos:"
    )

    lines.append(f"{'Mês':<18} {'Média prevista (passageiros/viagem)':>36}")
    for (year, month), average in forecast["months"].items():
        label = SHORT_MONTHS[MONTHS.index(month)]
        if year is not None:
            label = f"{label} {year}"
        lines.append(f"{label:<18} {floor_value(average):>36}")

    if forecast["skipped_periods"]:
        skipped_labels = []
        for year, month in forecast["skipped_periods"]:
            label = SHORT_MONTHS[MONTHS.index(month)]
            if year is not None:
                label = f"{label} {year}"
            skipped_labels.append(label)
        lines.append(
            "Meses sem média histórica no ano de referência foram tratados como "
            "sem viagens e pulados: "
            + ", ".join(skipped_labels)
            + "."
        )
    if len(forecast["periods"]) < forecast["requested_count"]:
        lines.append(
            f"Foram encontrados apenas {len(forecast['periods'])} mês(es) válidos "
            f"de {forecast['requested_count']} solicitados."
        )

    lines.append(f"Modelo: {forecast['model']['method']}.")
    if forecast["cycle_count"] < 2:
        lines.append(
            "Atenção: há apenas um ano de histórico. A previsão não estima crescimento "
            "ou tendência anual."
        )
    elif any(
        forecast["model"]["seasonal_observations"][month] < 2
        for _, month in forecast["periods"]
    ):
        lines.append(
            "Atenção: alguns índices sazonais têm menos de dois anos de observações."
        )
    lines.append("Valores fracionários são arredondados para baixo na tabela e nos gráficos.")
    return "\n".join(lines)


def format_summary(monthly, year=None):
    total_trips = sum(
        data["trips"] for data in monthly.values() if data["trips_observed"]
    )
    total_passengers = sum(data["passengers"] for data in monthly.values())
    blank_passenger_fields = sum(
        data["blank_passenger_fields"] for data in monthly.values()
    )
    missing_months = sum(not data["trips_observed"] for data in monthly.values())
    missing_passenger_totals = sum(
        data["trips_observed"] and not data["passenger_entries"]
        for data in monthly.values()
    )

    year_label = f" — {year}" if year is not None else ""
    lines = [
        f"Resumo mensal{year_label} (passageiros é o total informado para o mês):",
        f"{'Mês':<12} {'Viagens':>8} {'Passageiros':>13} {'Campos vazios':>15}",
    ]
    for month in MONTHS:
        data = monthly[month]
        trip_count = str(data["trips"]) if data["trips_observed"] else "s/d"
        passenger_total = str(data["passengers"]) if data["passenger_entries"] else "s/d"
        lines.append(
            f"{month:<12} {trip_count:>8} {passenger_total:>13} "
            f"{data['blank_passenger_fields']:>15}"
        )

    apparent_average = total_passengers / total_trips if total_trips else math.nan
    lines.extend(
        (
            f"\nTotal dos meses observados: {total_trips} viagens e {total_passengers} "
            "passageiros somados dos valores informados.",
        )
    )
    if total_trips:
        lines.append(
            f"Média dos dados observados (passageiros ÷ viagens): "
            f"{apparent_average:.2f}."
        )
    if missing_months:
        lines.append(
            f"Atenção: {missing_months} mês(es) sem registros foram tratados como "
            "dados ausentes, não como zero."
        )
    if missing_passenger_totals:
        lines.append(
            f"Atenção: {missing_passenger_totals} mês(es) com viagens não têm total "
            "de passageiros informado."
        )
    lines.append(
        f"Campos de passageiros vazios registrados: {blank_passenger_fields}; "
        "não foram tratados como zero."
    )
    lines.append(
        "Se passar a registrar passageiros por viagem, substitua o total mensal atual "
        "pelas quantidades individuais para evitar somar o total duas vezes."
    )
    return "\n".join(lines)
