import os
import re
import tempfile
from pathlib import Path

from django.conf import settings
from vercel.blob import sync as blob

from dados_csv import find_csv_paths, read_yearly_data


BLOB_REPORT_PREFIX = "reports/"


def uses_vercel_blob():
    backend = os.environ.get("SAD_TURISMO_STORAGE")
    if backend is None:
        return os.environ.get("VERCEL") == "1"
    if backend not in {"filesystem", "vercel_blob"}:
        raise ValueError(f"Armazenamento não reconhecido: {backend}.")
    return backend == "vercel_blob"


def data_directory():
    return Path(settings.BASE_DIR) / "data"


def list_blob_reports():
    reports = {}
    for item in blob.query_blobs(prefix=BLOB_REPORT_PREFIX):
        match = re.fullmatch(r"reports/([0-9]+)\.csv", item.pathname)
        if match is None:
            raise ValueError(
                f"O caminho {item.pathname!r} não corresponde a um relatório anual."
            )

        year = int(match.group(1))
        if year in reports:
            raise ValueError(f"Há mais de um arquivo armazenado para o ano {year}.")
        reports[year] = item.pathname

    return reports


def save_blob_report(path, year, allow_overwrite):
    with path.open("rb") as file:
        return blob.put_blob(
            f"{BLOB_REPORT_PREFIX}{year}.csv",
            file,
            access="private",
            content_length=path.stat().st_size,
            content_type="text/csv",
            allow_overwrite=allow_overwrite,
        )


def load_yearly_data():
    folder = data_directory()
    if not uses_vercel_blob():
        return read_yearly_data(find_csv_paths([], folder))

    local_paths = sorted(folder.glob("*.csv")) if folder.is_dir() else []
    yearly_data = read_yearly_data(local_paths) if local_paths else {}

    with tempfile.TemporaryDirectory(prefix="sadturismo-reports-") as temp_dir:
        for year, pathname in list_blob_reports().items():
            path = Path(temp_dir) / f"report-{year}.csv"
            path.write_bytes(blob.get_blob(pathname, access="private").body)
            report_data = read_yearly_data([path])
            if set(report_data) != {year}:
                raise ValueError(
                    f"O relatório armazenado para {year} informa outro ano."
                )
            yearly_data[year] = report_data[year]

    if not yearly_data:
        raise ValueError("Não encontrei relatórios na pasta de dados nem no Blob.")
    return yearly_data
