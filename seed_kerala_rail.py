import csv
import os


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")

STOPS_HEADERS = [
    "stop_code",
    "name_en",
    "name_ml",
    "district",
    "pincode",
    "lat",
    "lon",
    "stop_type",
]
ROUTES_HEADERS = [
    "route_number",
    "name_en",
    "name_ml",
    "mode",
    "stop_sequence_list",
    "distances_km_list",
    "mins_from_origin_list",
]
TRIPS_HEADERS = [
    "route_number",
    "departure_time",
    "days_active",
    "vehicle_reg",
]

SCHEDULE_SOURCE = "Indian Railways NTES, schedules checked 2026-12-31"
OBSOLETE_ROUTE_NUMBERS = {"MEMU-66302"}

STATIONS = [
    ("TVC-RAIL", "Thiruvananthapuram Central", "തിരുവനന്തപുരം സെൻട്രൽ", "Thiruvananthapuram", "695014", "8.4875", "76.9525"),
    ("VAK-RAIL", "Varkala Sivagiri", "വർക്കല ശിവഗിരി", "Thiruvananthapuram", "695141", "8.7347", "76.7230"),
    ("QLN-RAIL", "Kollam Junction", "കൊല്ലം ജംഗ്ഷൻ", "Kollam", "691001", "8.8853", "76.5947"),
    ("KPY-RAIL", "Karunagappally", "കരുനാഗപ്പള്ളി", "Kollam", "690518", "9.0558", "76.5359"),
    ("KYJ-RAIL", "Kayamkulam Junction", "കായംകുളം ജംഗ്ഷൻ", "Alappuzha", "690502", "9.1749", "76.5065"),
    ("HAD-RAIL", "Haripad", "ഹരിപ്പാട്", "Alappuzha", "690514", "9.2775", "76.4561"),
    ("AMPA-RAIL", "Ambalapuzha", "അമ്പലപ്പുഴ", "Alappuzha", "688561", "9.3818", "76.3645"),
    ("ALLP-RAIL", "Alappuzha", "ആലപ്പുഴ", "Alappuzha", "688012", "9.4932", "76.3228"),
    ("SRTL-RAIL", "Cherthala", "ചേർത്തല", "Alappuzha", "688524", "9.6889", "76.3421"),
    ("TUVR-RAIL", "Turavur", "തുറവൂർ", "Alappuzha", "688532", "9.7764", "76.3067"),
    ("ERS-RAIL", "Ernakulam Junction", "എറണാകുളം ജംഗ്ഷൻ", "Ernakulam", "682016", "9.9699", "76.2913"),
    ("ERN-RAIL", "Ernakulam Town", "എറണാകുളം ടൗൺ", "Ernakulam", "682018", "9.9912", "76.2877"),
    ("MVLK-RAIL", "Mavelikara", "മാവേലിക്കര", "Alappuzha", "690101", "9.2478", "76.5444"),
    ("CNGR-RAIL", "Chengannur", "ചെങ്ങന്നൂർ", "Alappuzha", "689121", "9.3177", "76.6147"),
    ("TRVL-RAIL", "Thiruvalla", "തിരുവല്ല", "Pathanamthitta", "689101", "9.3834", "76.5740"),
    ("CGY-RAIL", "Changanassery", "ചങ്ങനാശ്ശേരി", "Kottayam", "686101", "9.4428", "76.5361"),
    ("KTYM-RAIL", "Kottayam", "കോട്ടയം", "Kottayam", "686001", "9.5948", "76.5317"),
    ("ETM-RAIL", "Ettumanoor", "ഏറ്റുമാനൂർ", "Kottayam", "686631", "9.6698", "76.5606"),
    ("PVRD-RAIL", "Piravom Road", "പിറവം റോഡ്", "Kottayam", "686613", "9.8211", "76.4383"),
    ("TRTR-RAIL", "Tripunithura", "തൃപ്പൂണിത്തുറ", "Ernakulam", "682301", "9.9482", "76.3508"),
    ("AWY-RAIL", "Aluva", "ആലുവ", "Ernakulam", "683101", "10.1076", "76.3570"),
    ("TCR-RAIL", "Thrissur", "തൃശ്ശൂർ", "Thrissur", "680001", "10.5142", "76.2081"),
    ("SRR-RAIL", "Shoranur Junction", "ഷൊർണൂർ ജംഗ്ഷൻ", "Palakkad", "679121", "10.7618", "76.2711"),
    ("TIR-RAIL", "Tirur", "തിരൂർ", "Malappuram", "676101", "10.9167", "75.9233"),
    ("CLT-RAIL", "Kozhikode", "കോഴിക്കോട്", "Kozhikode", "673001", "11.2468", "75.7804"),
    ("TLY-RAIL", "Thalassery", "തലശ്ശേരി", "Kannur", "670101", "11.7486", "75.4925"),
    ("CAN-RAIL", "Kannur", "കണ്ണൂർ", "Kannur", "670001", "11.8745", "75.3704"),
]

ROUTES = [
    (
        "RAIL-66302",
        "Kollam - Ernakulam Jn MEMU",
        "കൊല്ലം - എറണാകുളം ജംഗ്ഷൻ മെമു",
        "rail",
        "QLN-RAIL|KPY-RAIL|KYJ-RAIL|HAD-RAIL|AMPA-RAIL|ALLP-RAIL|SRTL-RAIL|TUVR-RAIL|ERS-RAIL",
        "0|27|41|49|67|84|108|118|141",
        "0|33|52|67|89|113|135|146|188",
        "08:50",
        "0111111",
    ),
    (
        "RAIL-66303",
        "Ernakulam Jn - Kollam MEMU",
        "എറണാകുളം ജംഗ്ഷൻ - കൊല്ലം മെമു",
        "rail",
        "ERS-RAIL|TUVR-RAIL|SRTL-RAIL|ALLP-RAIL|AMPA-RAIL|HAD-RAIL|KYJ-RAIL|KPY-RAIL|QLN-RAIL",
        "0|23.5|33.4|57.3|69.5|87.4|100.5|114.5|141.3",
        "0|28|42|73|87|104|123|139|169",
        "12:30",
        "1111101",
    ),
    (
        "RAIL-66308",
        "Kollam - Ernakulam Jn MEMU (Via Kottayam)",
        "കൊല്ലം - എറണാകുളം മെമു (കോട്ടയം വഴി)",
        "rail",
        "QLN-RAIL|KPY-RAIL|KYJ-RAIL|MVLK-RAIL|CNGR-RAIL|TRVL-RAIL|CGY-RAIL|KTYM-RAIL|ETM-RAIL|PVRD-RAIL|TRTR-RAIL|ERS-RAIL",
        "0|27|41|49|61|70|78|96|106|127|146|156",
        "0|36|54|63|76|86|95|116|131|163|194|230",
        "11:00",
        "1101111",
    ),
    (
        "RAIL-66307",
        "Ernakulam Jn - Kollam MEMU (Via Kottayam)",
        "എറണാകുളം - കൊല്ലം മെമു (കോട്ടയം വഴി)",
        "rail",
        "ERS-RAIL|TRTR-RAIL|PVRD-RAIL|ETM-RAIL|KTYM-RAIL|CGY-RAIL|TRVL-RAIL|CNGR-RAIL|MVLK-RAIL|KYJ-RAIL|KPY-RAIL|QLN-RAIL",
        "0|10|29|49|59|76|84|94|106|114|127|155",
        "0|12|38|64|79|99|109|119|132|141|162|225",
        "06:05",
        "1101111",
    ),
    (
        "RAIL-12076",
        "Thiruvananthapuram - Kozhikode Jan Shatabdi",
        "തിരുവനന്തപുരം - കോഴിക്കോട് ജനശതാബ്ദി",
        "rail",
        "TVC-RAIL|VAK-RAIL|QLN-RAIL|KYJ-RAIL|ALLP-RAIL|SRTL-RAIL|ERS-RAIL|AWY-RAIL|TCR-RAIL|SRR-RAIL|TIR-RAIL|CLT-RAIL",
        "0|41|64|105|149|172|206|225|280|313|358|399",
        "0|37|58|92|130|153|195|221|268|330|370|425",
        "05:55",
        "1111111",
    ),
    (
        "RAIL-12075",
        "Kozhikode - Thiruvananthapuram Jan Shatabdi",
        "കോഴിക്കോട് - തിരുവനന്തപുരം ജനശതാബ്ദി",
        "rail",
        "CLT-RAIL|TIR-RAIL|SRR-RAIL|TCR-RAIL|AWY-RAIL|ERS-RAIL|SRTL-RAIL|ALLP-RAIL|KYJ-RAIL|QLN-RAIL|VAK-RAIL|TVC-RAIL",
        "0|41|86|119|174|193|227|250|294|335|358|399",
        "0|34|72|113|174|215|252|288|328|365|388|460",
        "13:45",
        "1111111",
    ),
    (
        "RAIL-16302",
        "Venad Express (Thiruvananthapuram - Shoranur Via Kottayam)",
        "വേണാട് എക്സ്പ്രസ് (തിരുവനന്തപുരം - ഷൊർണൂർ)",
        "rail",
        "TVC-RAIL|VAK-RAIL|QLN-RAIL|KPY-RAIL|KYJ-RAIL|MVLK-RAIL|CNGR-RAIL|TRVL-RAIL|CGY-RAIL|KTYM-RAIL|ETM-RAIL|PVRD-RAIL|TRTR-RAIL|ERN-RAIL|AWY-RAIL|TCR-RAIL|SRR-RAIL",
        "0|41|64|92|105|113|126|135|143|160|171|191|210|220|237|291|326",
        "0|43|71|100|115|126|139|150|159|177|190|212|232|260|283|344|435",
        "05:20",
        "1111111",
    ),
    (
        "RAIL-16301",
        "Venad Express (Shoranur - Thiruvananthapuram Via Kottayam)",
        "വേണാട് എക്സ്പ്രസ് (ഷൊർണൂർ - തിരുവനന്തപുരം)",
        "rail",
        "SRR-RAIL|TCR-RAIL|AWY-RAIL|ERN-RAIL|TRTR-RAIL|PVRD-RAIL|ETM-RAIL|KTYM-RAIL|CGY-RAIL|TRVL-RAIL|CNGR-RAIL|MVLK-RAIL|KYJ-RAIL|KPY-RAIL|QLN-RAIL|VAK-RAIL|TVC-RAIL",
        "0|34|89|106|115|134|154|164|182|190|199|211|219|233|260|284|324",
        "0|36|103|160|182|201|221|232|251|260|270|283|293|310|340|367|445",
        "14:35",
        "1111111",
    ),
    (
        "RAIL-16305",
        "Ernakulam Jn - Kannur Intercity Express",
        "എറണാകുളം - കണ്ണൂർ ഇന്റർസിറ്റി എക്സ്പ്രസ്",
        "rail",
        "ERS-RAIL|AWY-RAIL|TCR-RAIL|SRR-RAIL|TIR-RAIL|CLT-RAIL|TLY-RAIL|CAN-RAIL",
        "0|19|74|109|154|195|263|284",
        "0|20|74|127|174|227|294|350",
        "06:00",
        "1111111",
    ),
    (
        "RAIL-16306",
        "Kannur - Ernakulam Jn Intercity Express",
        "കണ്ണൂർ - എറണാകുളം ഇന്റർസിറ്റി എക്സ്പ്രസ്",
        "rail",
        "CAN-RAIL|TLY-RAIL|CLT-RAIL|TIR-RAIL|SRR-RAIL|TCR-RAIL|AWY-RAIL|ERN-RAIL|ERS-RAIL",
        "0|21|89|131|176|210|264|281|284",
        "0|18|77|120|180|223|283|308|360",
        "14:50",
        "1111111",
    ),
    (
        "RAIL-16307",
        "Alappuzha - Kannur Executive Express",
        "ആലപ്പുഴ - കണ്ണൂർ എക്സിക്യൂട്ടീവ് എക്സ്പ്രസ്",
        "rail",
        "ALLP-RAIL|SRTL-RAIL|ERS-RAIL|AWY-RAIL|TCR-RAIL|SRR-RAIL|TIR-RAIL|CLT-RAIL|TLY-RAIL|CAN-RAIL",
        "0|24|57|76|131|164|209|250|319|340",
        "0|22|65|92|145|200|248|300|375|415",
        "15:50",
        "1111111",
    ),
    (
        "RAIL-16308",
        "Kannur - Alappuzha Executive Express",
        "കണ്ണൂർ - ആലപ്പുഴ എക്സിക്യൂട്ടീവ് എക്സ്പ്രസ്",
        "rail",
        "CAN-RAIL|TLY-RAIL|CLT-RAIL|TIR-RAIL|SRR-RAIL|TCR-RAIL|AWY-RAIL|ERS-RAIL|SRTL-RAIL|ALLP-RAIL",
        "0|21|90|131|176|209|264|283|316|340",
        "0|21|95|142|195|242|302|345|382|420",
        "05:10",
        "1111111",
    ),
    (
        "RAIL-16606",
        "Ernad Express (Nagercoil/TVC - Mangaluru via Alappuzha)",
        "ഏറനാട് എക്സ്പ്രസ്",
        "rail",
        "TVC-RAIL|VAK-RAIL|QLN-RAIL|KPY-RAIL|KYJ-RAIL|HAD-RAIL|AMPA-RAIL|ALLP-RAIL|SRTL-RAIL|ERS-RAIL|AWY-RAIL|TCR-RAIL|SRR-RAIL|TIR-RAIL|CLT-RAIL|CAN-RAIL",
        "0|41|65|92|106|119|137|149|173|206|225|280|313|358|399|488",
        "0|40|70|98|115|129|146|162|186|235|265|320|380|430|485|585",
        "03:35",
        "1111111",
    ),
    (
        "RAIL-16605",
        "Ernad Express (Mangaluru - TVC via Alappuzha)",
        "ഏറനാട് എക്സ്പ്രസ്",
        "rail",
        "CAN-RAIL|CLT-RAIL|TIR-RAIL|SRR-RAIL|TCR-RAIL|AWY-RAIL|ERS-RAIL|SRTL-RAIL|ALLP-RAIL|AMPA-RAIL|HAD-RAIL|KYJ-RAIL|KPY-RAIL|QLN-RAIL|VAK-RAIL|TVC-RAIL",
        "0|89|130|175|208|263|282|315|339|351|369|382|396|423|447|488",
        "0|95|145|200|250|310|345|385|412|426|443|462|478|508|535|590",
        "09:35",
        "1111111",
    ),
    (
        "RAIL-16342",
        "Thiruvananthapuram - Guruvayur Intercity Express (Via Alappuzha)",
        "തിരുവനന്തപുരം - ഗുരുവായൂർ ഇന്റർസിറ്റി",
        "rail",
        "TVC-RAIL|VAK-RAIL|QLN-RAIL|KPY-RAIL|KYJ-RAIL|HAD-RAIL|AMPA-RAIL|ALLP-RAIL|SRTL-RAIL|TUVR-RAIL|ERS-RAIL|AWY-RAIL|TCR-RAIL",
        "0|41|65|92|106|119|137|149|173|183|206|225|280",
        "0|38|68|94|110|124|141|157|182|193|235|268|325",
        "17:30",
        "1111111",
    ),
    (
        "RAIL-16341",
        "Guruvayur - Thiruvananthapuram Intercity Express (Via Alappuzha)",
        "ഗുരുവായൂർ - തിരുവനന്തപുരം ഇന്റർസിറ്റി",
        "rail",
        "TCR-RAIL|AWY-RAIL|ERS-RAIL|TUVR-RAIL|SRTL-RAIL|ALLP-RAIL|AMPA-RAIL|HAD-RAIL|KYJ-RAIL|KPY-RAIL|QLN-RAIL|VAK-RAIL|TVC-RAIL",
        "0|55|74|97|107|131|143|161|174|188|215|239|280",
        "0|52|95|125|137|162|176|193|212|228|258|285|345",
        "04:15",
        "1111111",
    ),
    (
        "RAIL-06441",
        "Ernakulam Jn - Kayamkulam MEMU Special (Via Alappuzha)",
        "എറണാകുളം - കായംകുളം മെമു",
        "rail",
        "ERS-RAIL|TUVR-RAIL|SRTL-RAIL|ALLP-RAIL|AMPA-RAIL|HAD-RAIL|KYJ-RAIL",
        "0|23.5|33.4|57.3|69.5|87.4|100.5",
        "0|28|42|75|89|108|135",
        "18:10",
        "1111111",
    ),
    (
        "RAIL-06442",
        "Kayamkulam - Ernakulam Jn MEMU Special (Via Alappuzha)",
        "കായംകുളം - എറണാകുളം മെമു",
        "rail",
        "KYJ-RAIL|HAD-RAIL|AMPA-RAIL|ALLP-RAIL|SRTL-RAIL|TUVR-RAIL|ERS-RAIL",
        "0|13.1|31.0|43.2|67.1|77.0|100.5",
        "0|16|35|52|82|94|140",
        "06:20",
        "1111111",
    ),
]


def read_rows(path, expected_headers):
    with open(path, "r", encoding="utf-8", newline="") as csv_file:
        reader = csv.DictReader(csv_file)
        if reader.fieldnames != expected_headers:
            raise ValueError(
                f"{os.path.basename(path)} has unexpected CSV headers"
            )
        return list(reader)


def stage_rows(path, headers, rows):
    suffix = 0
    while True:
        temporary_path = f"{path}.{os.getpid()}.{suffix}.tmp"
        try:
            file_descriptor = os.open(
                temporary_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY
            )
            break
        except FileExistsError:
            suffix += 1
    try:
        with os.fdopen(
            file_descriptor, "w", encoding="utf-8", newline=""
        ) as csv_file:
            writer = csv.DictWriter(
                csv_file, fieldnames=headers, lineterminator="\n"
            )
            writer.writeheader()
            writer.writerows(rows)
    except Exception:
        if os.path.exists(temporary_path):
            os.remove(temporary_path)
        raise
    return temporary_path


def restore_replaced_files(replaced_files, original_contents):
    for destination_path in reversed(replaced_files):
        suffix = 0
        while True:
            restore_path = f"{destination_path}.{os.getpid()}.{suffix}.restore"
            try:
                file_descriptor = os.open(
                    restore_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY
                )
                break
            except FileExistsError:
                suffix += 1
        try:
            with os.fdopen(file_descriptor, "wb") as backup_file:
                backup_file.write(original_contents[destination_path])
            os.replace(restore_path, destination_path)
        finally:
            if os.path.exists(restore_path):
                os.remove(restore_path)


def seed_rail_data(data_dir=DATA_DIR):
    stops_path = os.path.join(data_dir, "stops.csv")
    routes_path = os.path.join(data_dir, "routes.csv")
    trips_path = os.path.join(data_dir, "trips.csv")

    stops = read_rows(stops_path, STOPS_HEADERS)
    routes = read_rows(routes_path, ROUTES_HEADERS)
    trips = read_rows(trips_path, TRIPS_HEADERS)
    original_contents = {}
    for path in (stops_path, routes_path, trips_path):
        with open(path, "rb") as csv_file:
            original_contents[path] = csv_file.read()

    station_codes = {station[0] for station in STATIONS}
    stops = [row for row in stops if row["stop_code"] not in station_codes]
    stops.extend(
        {
            "stop_code": code,
            "name_en": name_en,
            "name_ml": name_ml,
            "district": district,
            "pincode": pincode,
            "lat": lat,
            "lon": lon,
            "stop_type": "rail_station",
        }
        for (
            code,
            name_en,
            name_ml,
            district,
            pincode,
            lat,
            lon,
        ) in STATIONS
    )

    route_numbers = {route[0] for route in ROUTES}
    remove_route_numbers = route_numbers | OBSOLETE_ROUTE_NUMBERS
    routes = [
        row for row in routes if row["route_number"] not in remove_route_numbers
    ]
    trips = [
        row for row in trips if row["route_number"] not in remove_route_numbers
    ]

    for (
        route_number,
        name_en,
        name_ml,
        mode,
        stop_sequence_list,
        distances_km_list,
        mins_from_origin_list,
        departure_time,
        days_active,
    ) in ROUTES:
        routes.append(
            {
                "route_number": route_number,
                "name_en": name_en,
                "name_ml": name_ml,
                "mode": mode,
                "stop_sequence_list": stop_sequence_list,
                "distances_km_list": distances_km_list,
                "mins_from_origin_list": mins_from_origin_list,
            }
        )
        trips.append(
            {
                "route_number": route_number,
                "departure_time": departure_time,
                "days_active": days_active,
                "vehicle_reg": "",
            }
        )

    staged_files = []
    replaced_files = []
    try:
        for path, headers, rows in (
            (stops_path, STOPS_HEADERS, stops),
            (routes_path, ROUTES_HEADERS, routes),
            (trips_path, TRIPS_HEADERS, trips),
        ):
            staged_files.append((stage_rows(path, headers, rows), path))
        for temporary_path, destination_path in staged_files:
            os.replace(temporary_path, destination_path)
            replaced_files.append(destination_path)
    except Exception:
        if replaced_files:
            try:
                restore_replaced_files(replaced_files, original_contents)
            except OSError as restore_error:
                raise RuntimeError(
                    "Could not restore all CSV files after a failed seed write"
                ) from restore_error
        raise
    finally:
        for temporary_path, _ in staged_files:
            if os.path.exists(temporary_path):
                os.remove(temporary_path)

    return len(STATIONS), len(ROUTES), len(ROUTES)


if __name__ == "__main__":
    stops_count, routes_count, trips_count = seed_rail_data()
    print(
        f"Rail seed complete ({SCHEDULE_SOURCE}): "
        f"{stops_count} stations upserted, "
        f"{routes_count} routes upserted, "
        f"{trips_count} trips upserted; "
        f"obsolete MEMU-66302 corridor sample removed."
    )
