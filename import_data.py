import csv
import os

from db_client import DEFAULT_DB_PATH, get_connection
from init_db import ensure_trip_uniqueness


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = DEFAULT_DB_PATH
DATA_DIR = os.path.join(BASE_DIR, "data")
OBSOLETE_RAIL_ROUTE_NUMBERS = ("MEMU-66302",)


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
    return {row["stop_code"] for row in rows}


def import_routes(cursor, rows, known_stop_codes):
    imported = 0
    for row in rows:
        route_number = row["route_number"]
        route_stop_codes = row["stop_sequence_list"].split("|")
        distances = row["distances_km_list"].split("|")
        minutes = row["mins_from_origin_list"].split("|")

        if not route_stop_codes or not (
            len(route_stop_codes) == len(distances) == len(minutes)
        ):
            raise ValueError(
                f"Route {route_number} must have equal non-empty stop, "
                "distance, and travel-time lists"
            )

        missing_stops = [
            code for code in route_stop_codes if code not in known_stop_codes
        ]
        if missing_stops:
            raise ValueError(
                f"Route {route_number} references unknown stop codes: "
                f"{', '.join(missing_stops)}"
            )

        route_values = (
            route_number,
            row["name_en"],
            row["name_ml"] or None,
            row["mode"],
            route_stop_codes[0],
            route_stop_codes[-1],
        )
        cursor.execute(
            """
            INSERT INTO transit_routes
                (route_number, name_en, name_ml, mode, origin_stop_id, dest_stop_id)
            VALUES (?, ?, ?, ?,
                    (SELECT stop_id FROM transit_stops WHERE stop_code = ?),
                    (SELECT stop_id FROM transit_stops WHERE stop_code = ?))
            ON CONFLICT(route_number) DO UPDATE SET
                name_en = excluded.name_en,
                name_ml = excluded.name_ml,
                mode = excluded.mode,
                origin_stop_id = excluded.origin_stop_id,
                dest_stop_id = excluded.dest_stop_id
            """,
            route_values,
        )

        cursor.execute(
            """
            DELETE FROM transit_route_stops
            WHERE route_id = (
                SELECT route_id FROM transit_routes WHERE route_number = ?
            )
            """,
            (route_number,),
        )
        cursor.executemany(
            """
            INSERT INTO transit_route_stops
                (route_id, stop_id, stop_sequence, distance_km, mins_from_origin)
            SELECT
                (SELECT route_id FROM transit_routes WHERE route_number = ?),
                (SELECT stop_id FROM transit_stops WHERE stop_code = ?),
                ?, ?, ?
            """,
            [
                (
                    route_number,
                    stop_code,
                    sequence,
                    float(distance),
                    int(minute),
                )
                for sequence, (stop_code, distance, minute) in enumerate(
                    zip(route_stop_codes, distances, minutes), start=1
                )
            ],
        )
        imported += 1
    return imported


def import_trips(cursor, rows, known_route_numbers, existing_trip_keys):
    imported = 0
    for row in rows:
        route_number = row["route_number"]
        if route_number not in known_route_numbers:
            raise ValueError(f"Trip references unknown route number: {route_number}")
        vehicle_reg = row["vehicle_reg"] or None
        days_active = row["days_active"] or "1111111"
        trip_key = (
            route_number,
            row["departure_time"],
            days_active,
            vehicle_reg,
        )
        if trip_key in existing_trip_keys:
            continue
        cursor.execute(
            """
            INSERT OR IGNORE INTO transit_trips
                (route_id, departure_time, days_active, vehicle_reg)
            SELECT route_id, ?, ?, ?
            FROM transit_routes
            WHERE route_number = ?
              AND NOT EXISTS (
                  SELECT 1
                  FROM transit_trips
                  WHERE route_id = transit_routes.route_id
                    AND departure_time = ?
                    AND COALESCE(days_active, '1111111') = ?
                    AND vehicle_reg IS ?
              )
            """,
            (
                row["departure_time"],
                days_active,
                vehicle_reg,
                route_number,
                row["departure_time"],
                days_active,
                vehicle_reg,
            ),
        )
        if cursor.rowcount > 0:
            imported += 1
        existing_trip_keys.add(trip_key)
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
        ensure_trip_uniqueness(connection)
        connection.execute("PRAGMA foreign_keys = ON")
        existing_stop_codes = {
            row[0]
            for row in connection.execute(
                "SELECT stop_code FROM transit_stops"
            ).fetchall()
        }
        existing_route_numbers = {
            row[0]
            for row in connection.execute(
                "SELECT route_number FROM transit_routes"
            ).fetchall()
        }
        known_stop_codes = existing_stop_codes | {
            row["stop_code"] for row in stops_rows
        }
        known_route_numbers = existing_route_numbers | {
            row["route_number"] for row in routes_rows
        }
        obsolete_placeholders = ", ".join(
            "?" for _ in OBSOLETE_RAIL_ROUTE_NUMBERS
        )
        existing_trip_keys = {
            (row[0], row[1], row[2], row[3])
            for row in connection.execute(
                f"""
                SELECT r.route_number, t.departure_time,
                       COALESCE(t.days_active, '1111111'), t.vehicle_reg
                FROM transit_trips AS t
                JOIN transit_routes AS r ON r.route_id = t.route_id
                WHERE r.route_number NOT IN ({obsolete_placeholders})
                """,
                OBSOLETE_RAIL_ROUTE_NUMBERS,
            ).fetchall()
        }
        trip_keys_before_import = existing_trip_keys.copy()
        connection.execute("BEGIN")
        connection.execute(
            """
            DELETE FROM transit_live_status
            WHERE trip_id IN (
                SELECT trip_id
                FROM transit_trips
                WHERE route_id IN (
                    SELECT route_id
                    FROM transit_routes
                    WHERE route_number IN (?)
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
                WHERE route_number IN (?)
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
                WHERE route_number IN (?)
            )
            """,
            OBSOLETE_RAIL_ROUTE_NUMBERS,
        )
        connection.execute(
            "DELETE FROM transit_routes WHERE route_number IN (?)",
            OBSOLETE_RAIL_ROUTE_NUMBERS,
        )
        cursor = connection.cursor()
        import_stops(cursor, stops_rows)
        routes_imported = import_routes(cursor, routes_rows, known_stop_codes)
        trips_imported = import_trips(
            cursor, trips_rows, known_route_numbers, existing_trip_keys
        )
        connection.commit()
        imported_trip_keys = {
            (row[0], row[1], row[2], row[3])
            for row in connection.execute(
                """
                SELECT r.route_number, t.departure_time,
                       COALESCE(t.days_active, '1111111'), t.vehicle_reg
                FROM transit_trips AS t
                JOIN transit_routes AS r ON r.route_id = t.route_id
                """
            ).fetchall()
        }
        trips_imported = len(imported_trip_keys - trip_keys_before_import)
        total_trips = connection.execute(
            "SELECT COUNT(*) FROM transit_trips"
        ).fetchone()[0]
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()

    return len(stops_rows), routes_imported, trips_imported, total_trips


if __name__ == "__main__":
    stops_count, routes_count, trips_count, total_trips = import_data()
    print(
        "Import complete: "
        f"{stops_count} stops upserted, "
        f"{routes_count} routes upserted, "
        f"{trips_count} new trips inserted, "
        f"{total_trips} total trips in database."
    )
