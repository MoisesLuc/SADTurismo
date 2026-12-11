import csv

from funcoes_gerais import (
    MONTHS,
    empty_year_data,
    normalize,
    parse_count,
)


def read_month_block_data(rows):
    month_by_label = {normalize(month): month for month in MONTHS}
    found_months = set()
    for row in rows:
        for cell in row:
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
        fields = {
            name: row[index].strip() if index < len(row) else ""
            for name, index in header_columns.items()
        }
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
                        (
                            candidate.strip()
                            for candidate in row[column_index + 1 :]
                            if candidate.strip()
                        ),
                        "",
                    )
                if not value:
                    raise ValueError(
                        "A primeira linha precisa informar o ano, por exemplo: Ano:,2026."
                    )
                try:
                    return int(value)
                except ValueError as error:
                    raise ValueError(f"Ano inválido: {value!r}.") from error

            if normalized == "ano":
                value = next(
                    (
                        candidate.strip()
                        for candidate in row[column_index + 1 :]
                        if candidate.strip()
                    ),
                    "",
                )
                if not value:
                    raise ValueError(
                        "A primeira linha precisa informar o ano, por exemplo: Ano:,2026."
                    )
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
