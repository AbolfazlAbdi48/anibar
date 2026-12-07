import csv
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from sea_freight.models import SeaPolList, SeaPodList


class Command(BaseCommand):
    help = "Import sea ports from official UNECE UN/LOCODE CSV files."

    EXPECTED_COLUMNS = 12

    def add_arguments(self, parser):
        parser.add_argument(
            "--files",
            nargs="+",
            required=True,
            help="Paths to UN/LOCODE CodeListPart CSV files.",
        )

    def read_file(self, file_path):
        path = Path(file_path)

        if not path.is_file():
            raise CommandError(f"File not found: {path}")

        try:
            with path.open(
                    mode="r",
                    encoding="utf-8-sig",
                    newline="",
            ) as file:
                rows = list(csv.reader(file))

        except (OSError, UnicodeDecodeError, csv.Error) as exc:
            raise CommandError(
                f"Could not read CSV file {path}: {exc}"
            ) from exc

        if not rows:
            raise CommandError(f"CSV file is empty: {path}")

        # Official UN/LOCODE column order:
        # Change, Country, Location, Name, NameWoDiacritics,
        # SubDiv, Function, Status, Date, IATA,
        # Coordinates, Remarks.

        first_row = [
            value.strip().lower()
            for value in rows[0]
        ]

        # Support an optional header row.
        if "country" in first_row and "function" in first_row:
            rows = rows[1:]
            first_data_line = 2
        else:
            first_data_line = 1

        return rows, first_data_line

    def load_ports(self, file_paths):
        country_names = {}
        ports = []

        for file_path in file_paths:
            rows, first_data_line = self.read_file(file_path)

            self.stdout.write(
                f"Reading: {Path(file_path).name}"
            )

            for line_number, row in enumerate(
                    rows,
                    start=first_data_line,
            ):
                if len(row) != self.EXPECTED_COLUMNS:
                    continue

                (
                    change,
                    country_code,
                    location_code,
                    name,
                    name_ascii,
                    subdivision,
                    function,
                    status,
                    date,
                    iata,
                    coordinates,
                    remarks,
                ) = [value.strip() for value in row]

                country_code = country_code.upper()
                location_code = location_code.upper()

                # Country heading rows have no location code.
                if (
                        country_code
                        and not location_code
                        and name.startswith(".")
                ):
                    country_names[country_code] = (
                        name.lstrip(".").strip()
                    )
                    continue

                # Ignore empty rows and non-location rows.
                if not country_code or not location_code:
                    continue

                # Ignore aliases and deleted locations.
                if change == "=" or change.upper() == "X":
                    continue

                # Function is an 8-character positional field.
                # Position 1 represents a port.
                if not function.startswith("1"):
                    continue

                if len(country_code) != 2 or len(location_code) != 3:
                    continue

                if not name:
                    continue

                ports.append({
                    "port_code": country_code + location_code,
                    "data": name,
                    "country_abbr": country_code,

                    # Diagnostic information
                    "_source": Path(file_path).name,
                    "_line": line_number,
                    "_change": change,
                    "_function": function,
                    "_status": status,
                })

        if not ports:
            raise CommandError(
                "No sea ports were found in the supplied files."
            )

        # ----------------------------------------------------
        # Resolve duplicate port codes
        # ----------------------------------------------------

        grouped_ports = {}

        for port in ports:
            grouped_ports.setdefault(
                port["port_code"], []
            ).append(port)

        unique_ports = []

        for code, records in grouped_ports.items():

            # No duplicate: keep the record.
            if len(records) == 1:
                unique_ports.append(records[0])
                continue

            # Prefer the record marked as a location-name change.
            preferred_records = [
                record
                for record in records
                if record["_change"] == "#"
            ]

            # Do not guess if the preferred record is ambiguous.
            if len(preferred_records) != 1:
                self.stdout.write(
                    self.style.ERROR(
                        f"\nCould not resolve duplicate: {code}"
                    )
                )

                for record in records:
                    self.stdout.write(
                        f"  Name: {record['data']}, "
                        f"Change: {record['_change']}, "
                        f"Status: {record['_status']}, "
                        f"File: {record['_source']}, "
                        f"Line: {record['_line']}"
                    )

                raise CommandError(
                    f"Could not determine the preferred name for {code}."
                )

            unique_ports.append(preferred_records[0])

        self.stdout.write(
            f"Duplicate codes resolved: {len(ports) - len(unique_ports)}"
        )

        self.stdout.write(
            f"Unique sea ports: {len(unique_ports)}"
        )

        ports = unique_ports

        # ----------------------------------------------------
        # Resolve country names
        # ----------------------------------------------------

        missing_countries = sorted({
            port["country_abbr"]
            for port in ports
            if port["country_abbr"] not in country_names
        })

        if missing_countries:
            raise CommandError(
                "Country names could not be resolved for: "
                + ", ".join(missing_countries)
                + ". Make sure all three Part files are supplied."
            )

        for port in ports:
            port["country_name"] = country_names[
                port["country_abbr"]
            ]

        return ports

    def import_into_model(self, model, ports):
        created_count = 0
        updated_count = 0

        for port in ports:
            _, created = model.objects.update_or_create(
                port_code=port["port_code"],
                defaults={
                    "data": port["data"],
                    "country_name": port["country_name"],
                    "country_abbr": port["country_abbr"],
                },
            )

            if created:
                created_count += 1
            else:
                updated_count += 1

        return created_count, updated_count

    def handle(self, *args, **options):
        # Validate source data before touching the database.
        ports = self.load_ports(options["files"])

        self.stdout.write("")
        self.stdout.write(
            f"Sea ports identified: {len(ports)}"
        )

        try:
            with transaction.atomic():
                pol_stats = self.import_into_model(
                    SeaPolList,
                    ports,
                )

                pod_stats = self.import_into_model(
                    SeaPodList,
                    ports,
                )

        except Exception as exc:
            raise CommandError(
                "Import failed. Database changes were rolled back: "
                f"{exc}"
            ) from exc

        self.stdout.write("")
        self.stdout.write(
            self.style.SUCCESS(
                "UN/LOCODE sea ports imported successfully."
            )
        )

        self.stdout.write(
            f"POL: {pol_stats[0]} created, "
            f"{pol_stats[1]} updated"
        )

        self.stdout.write(
            f"POD: {pod_stats[0]} created, "
            f"{pod_stats[1]} updated"
        )
