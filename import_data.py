import csv
import os

from db_client import DEFAULT_DB_PATH, get_connection


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = DEFAULT_DB_PATH
DATA_DIR = os.path.join(BASE_DIR, "data")
OBSOLETE_RAIL_ROUTE_NUMBERS = ("MEMU-66302", "RAIL-66302")


def read_csv(path, expected_headers):
    with open(path, "r", encoding="utf-8", newline="") as csv_file:
        reader = csv.DictReader(csv_file)
        if reader.fieldnames != expected_headers:
            raise ValueError(
                f"{os.path.basename(path)} must have headers: "
                f"{','.join(expected_headers)}"
            )
        return list(reader)


def import_stops(cursor, rows):
    for row in rows:
        cursor.execute(
            """
            INSERT INTO transit_stops
                (stop_code, name_en, name_ml, district, pincode, lat, lon, stop_type)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(stop_code) DO UPDATE SET
                name_en = excluded.name_en,
                name_ml = excluded.name_ml,
                district = excluded.district,
                pincode = excluded.pincode,
                lat = excluded.lat,
                lon = excluded.lon,
                stop_type = excluded.stop_type
            """,
            (
                row["stop_code"],
                row["name_en"],
                row["name_ml"] or None,
                row["district"],
                row["pincode"] or None,
                float(row["lat"]),
                float(row["lon"]),
                row["stop_type"],
            ),
        )
    return dict(
        cursor.execute("SELECT stop_code, stop_id FROM transit_stops").fetchall()
    )


def import_routes(cursor, rows, stop_map):
    imported = 0
    route_ids = {}
    for row in rows:
        route_number = row["route_number"]
        stop_codes = row["stop_sequence_list"].split("|")
        distances = row["distances_km_list"].split("|")
        minutes = row["mins_from_origin_list"].split("|")

        if not stop_codes or not (
            len(stop_codes) == len(distances) == len(minutes)
        ):
            raise ValueError(
                f"Route {route_number} must have equal non-empty stop, "
                "distance, and travel-time lists"
            )

        missing_stops = [code for code in stop_codes if code not in stop_map]
        if missing_stops:
            raise ValueError(
                f"Route {route_number} references unknown stop codes: "
                f"{', '.join(missing_stops)}"
            )

        cursor.execute(
            """
            INSERT INTO transit_routes
                (route_number, name_en, name_ml, mode, origin_stop_id, dest_stop_id)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(route_number) DO UPDATE SET
                name_en = excluded.name_en,
                name_ml = excluded.name_ml,
                mode = excluded.mode,
                origin_stop_id = excluded.origin_stop_id,
                dest_stop_id = excluded.dest_stop_id
            """,
            (
                route_number,
                row["name_en"],
                row["name_ml"] or None,
                row["mode"],
                stop_map[stop_codes[0]],
                stop_map[stop_codes[-1]],
            ),
        )
        route_id = cursor.execute(
            "SELECT route_id FROM transit_routes WHERE route_number = ?",
            (route_number,),
        ).fetchone()[0]
        route_ids[route_number] = route_id

        cursor.execute(
            "DELETE FROM transit_route_stops WHERE route_id = ?", (route_id,)
        )
        cursor.executemany(
            """
            INSERT INTO transit_route_stops
                (route_id, stop_id, stop_sequence, distance_km, mins_from_origin)
            VALUES (?, ?, ?, ?, ?)
            """,
            [
                (
                    route_id,
                    stop_map[stop_code],
                    sequence,
                    float(distance),
                    int(minute),
                )
                for sequence, (stop_code, distance, minute) in enumerate(
                    zip(stop_codes, distances, minutes), start=1
                )
            ],
        )
        imported += 1
    return imported, route_ids


def import_trips(cursor, rows, route_ids):
    imported = 0
    for row in rows:
        route_number = row["route_number"]
        route_id = route_ids.get(route_number)
        if route_id is None:
            route = cursor.execute(
                "SELECT route_id FROM transit_routes WHERE route_number = ?",
                (route_number,),
            ).fetchone()
            if route is None:
                raise ValueError(
                    f"Trip references unknown route number: {route_number}"
                )
            route_id = route[0]
        vehicle_reg = row["vehicle_reg"] or None
        if vehicle_reg is None:
            cursor.execute(
                """
                SELECT 1
                FROM transit_trips
                WHERE route_id = ? AND departure_time = ? AND vehicle_reg IS NULL
                """,
                (route_id, row["departure_time"]),
            )
            if cursor.fetchone() is not None:
                continue
        cursor.execute(
            """
            INSERT OR IGNORE INTO transit_trips
                (route_id, departure_time, days_active, vehicle_reg)
            VALUES (?, ?, ?, ?)
            """,
            (
                route_id,
                row["departure_time"],
                row["days_active"] or "1111111",
                vehicle_reg,
            ),
        )
        imported += cursor.rowcount
    return imported


def import_data(db_path=DB_PATH, data_dir=DATA_DIR):
    stops_rows = read_csv(
        os.path.join(data_dir, "stops.csv"),
        [
            "stop_code",
            "name_en",
            "name_ml",
            "district",
            "pincode",
            "lat",
            "lon",
            "stop_type",
        ],
    )
    routes_rows = read_csv(
        os.path.join(data_dir, "routes.csv"),
        [
            "route_number",
            "name_en",
            "name_ml",
            "mode",
            "stop_sequence_list",
            "distances_km_list",
            "mins_from_origin_list",
        ],
    )
    trips_rows = read_csv(
        os.path.join(data_dir, "trips.csv"),
        ["route_number", "departure_time", "days_active", "vehicle_reg"],
    )

    connection = get_connection(db_path)
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute(
            """
            DELETE FROM transit_live_status
            WHERE trip_id IN (
                SELECT trip_id
                FROM transit_trips
                WHERE route_id IN (
                    SELECT route_id
                    FROM transit_routes
                    WHERE route_number IN (?, ?)
                )
            )
            """,
            OBSOLETE_RAIL_ROUTE_NUMBERS,
        )
        connection.execute(
            """
            DELETE FROM transit_trips
            WHERE route_id IN (
                SELECT route_id
                FROM transit_routes
                WHERE route_number IN (?, ?)
            )
            """,
            OBSOLETE_RAIL_ROUTE_NUMBERS,
        )
        connection.execute(
            """
            DELETE FROM transit_route_stops
            WHERE route_id IN (
                SELECT route_id
                FROM transit_routes
                WHERE route_number IN (?, ?)
            )
            """,
            OBSOLETE_RAIL_ROUTE_NUMBERS,
        )
        connection.execute(
            "DELETE FROM transit_routes WHERE route_number IN (?, ?)",
            OBSOLETE_RAIL_ROUTE_NUMBERS,
        )
        cursor = connection.cursor()
        stop_map = import_stops(cursor, stops_rows)
        routes_imported, route_ids = import_routes(cursor, routes_rows, stop_map)
        trips_imported = import_trips(cursor, trips_rows, route_ids)
        connection.commit()
    finally:
        connection.close()

    return len(stops_rows), routes_imported, trips_imported


if __name__ == "__main__":
    stops_count, routes_count, trips_count = import_data()
    print(
        "Import complete: "
        f"{stops_count} stops upserted, "
        f"{routes_count} routes upserted, "
        f"{trips_count} new trips inserted."
    )
