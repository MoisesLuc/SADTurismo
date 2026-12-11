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
