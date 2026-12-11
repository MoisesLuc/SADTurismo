import math
import unicodedata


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
SHORT_MONTHS = (
    "Jan",
    "Fev",
    "Mar",
    "Abr",
    "Mai",
    "Jun",
    "Jul",
    "Ago",
    "Set",
    "Out",
    "Nov",
    "Dez",
)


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
        raise ValueError(
            f"Valor inválido para {label}: {value!r}. Use um número inteiro."
        ) from error
    if count < 0:
        raise ValueError(f"O valor de {label} não pode ser negativo.")
    return count


def floor_value(value):
    return math.floor(value + 1e-9)


def format_average(value):
    return str(floor_value(value))


def get_monthly_average(month_data):
    if (
        month_data["trips_observed"]
        and month_data["trips"] > 0
        and month_data["passenger_entries"]
    ):
        return month_data["passengers"] / month_data["trips"]
    return None


def find_latest_period(yearly_data):
    observed_periods = []
    for year, monthly in yearly_data.items():
        for month, month_data in monthly.items():
            if month_data["trips_observed"] or month_data["passenger_entries"]:
                observed_periods.append((year, month))

    if not observed_periods:
        raise ValueError("Não há meses com dados observados para iniciar a previsão.")

    return max(
        observed_periods,
        key=lambda period: (
            period[0] if period[0] is not None else -1,
            MONTHS.index(period[1]),
        ),
    )


def next_periods(last_period, count=3):
    year, month = last_period
    month_index = MONTHS.index(month)
    periods = []

    for _ in range(count):
        month_index += 1
        if month_index == len(MONTHS):
            month_index = 0
            if year is not None:
                year += 1
        periods.append((year, MONTHS[month_index]))

    return periods


def has_recent_month_history(yearly_data, target_period):
    target_year, month = target_period
    if target_year is None:
        return any(
            get_monthly_average(monthly[month]) is not None
            for monthly in yearly_data.values()
        )

    reference_years = [
        year
        for year, monthly in yearly_data.items()
        if year is not None
        and year < target_year
        and any(get_monthly_average(data) is not None for data in monthly.values())
    ]
    if not reference_years:
        return False

    reference_year = max(reference_years)
    return get_monthly_average(yearly_data[reference_year][month]) is not None


def forecast_average_series(yearly_data, target_periods):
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
    if not indices:
        raise ValueError("Não há índices sazonais para estimar a média.")

    index_mean = sum(indices.values()) / len(indices)
    indices = {
        month: indices.get(month, index_mean) / index_mean
        for month in MONTHS
    }

    known_years = sorted(year for year in annual_levels if year is not None)
    if len(known_years) >= 2:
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
        method = "Índices sazonais multiplicativos com tendência log-linear"
    else:
        slope = 0
        latest_year = max(
            annual_levels,
            key=lambda year: -1 if year is None else year,
        )
        intercept = math.log(annual_levels[latest_year])
        method = "Índices sazonais multiplicativos, sem tendência (um ciclo)"

    predictions = {
        (year, month): math.exp(
            intercept
            + slope * (year - known_years[0])
        ) * indices[month]
        if len(known_years) >= 2 and year is not None
        else math.exp(intercept) * indices[month]
        for year, month in target_periods
    }
    return {
        "predictions": predictions,
        "method": method,
        "seasonal_observations": {
            month: len(seasonal_ratios[month])
            for _, month in target_periods
        },
    }


def forecast_next_three_months(yearly_data):
    latest_period = find_latest_period(yearly_data)
    candidate_periods = next_periods(latest_period, count=24)
    target_periods = []
    skipped_periods = []
    for period in candidate_periods:
        if has_recent_month_history(yearly_data, period):
            target_periods.append(period)
            if len(target_periods) == 3:
                break
        else:
            skipped_periods.append(period)

    if not target_periods:
        raise ValueError(
            "Não há meses futuros com média histórica no ano de referência "
            "para gerar uma previsão."
        )

    average_model = forecast_average_series(
        yearly_data, target_periods
    )
    observed_years = [
        year
        for year, monthly in yearly_data.items()
        if year is not None
        and any(get_monthly_average(data) is not None for data in monthly.values())
    ]

    return {
        "last_observed_period": latest_period,
        "periods": target_periods,
        "skipped_periods": skipped_periods,
        "months": average_model["predictions"],
        "model": average_model,
        "cycle_count": len(observed_years) if observed_years else 1,
        "requested_count": 3,
    }
