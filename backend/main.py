def load_alberta_trips(db: Db) -> None:
    """Load the Alberta bus listings (Red Arrow, Ebus, The Canada Bus, Flix, Cold Shot, Rider Express), one operator each.
    These rows have no times: depart_time and arrive_time are stored as empty text and price 0 means "no fare shown"
    (the API turns both into null). A row is found by operator, origin and destination. Only Red Arrow rows carry a
    fare, and it is an estimate (see alberta_data.py), so only those rows are flagged fare_estimated."""
    for key, op in alberta_data.OPERATORS.items():
        op_id = get_operator_id(db, op["name"], op["mode"], op["is_partner"], op["booking_url"], op["notes"])
        checked = op.get("checked", alberta_data.CHECKED)      # newer carriers carry their own check date
        # a booking address changed in alberta_data.py must reach a database made earlier
        db.execute("UPDATE operators SET booking_url = ? WHERE id = ? AND booking_url <> ?",
                   (op["booking_url"], op_id, op["booking_url"]))
        existing = {}
        for r in db.execute("SELECT id, origin, destination, price, days_running, source_url, last_updated, "
                            "is_active, fare_estimated, booking_url FROM trips WHERE operator_id = ?", (op_id,)).fetchall():
            existing[(r["origin"], r["destination"])] = r
        wanted = set()
        for (origin, dest, days, price, src) in op["trips"]:
            wanted.add((origin, dest))
            price_db = price if price is not None else 0
            estimated = price is not None
            r = existing.get((origin, dest))
            if r is None:
                db.execute(
                    "INSERT INTO trips (operator_id, origin, destination, depart_time, arrive_time, price, "
                    "days_running, season_start, season_end, booking_url, source_url, last_updated, is_sample, "
                    "is_active, fare_estimated) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (op_id, origin, dest, "", "", price_db, days, None, None, op["booking_url"], src,
                     checked, False, True, estimated))
                continue
            same = (float(r["price"]) == float(price_db) and r["days_running"] == days and r["source_url"] == src
                    and str(r["last_updated"]) == checked and bool(r["is_active"])
                    and bool(r["fare_estimated"]) == estimated and r["booking_url"] == op["booking_url"])
            if not same:
                db.execute(
                    "UPDATE trips SET depart_time = ?, arrive_time = ?, price = ?, days_running = ?, season_start = ?, "
                    "season_end = ?, booking_url = ?, source_url = ?, last_updated = ?, is_sample = ?, "
                    "is_active = ?, fare_estimated = ? WHERE id = ?",
                    ("", "", price_db, days, None, None, op["booking_url"], src, checked, False, True,
                     estimated, r["id"]))
        for k, r in existing.items():
            if k not in wanted and r["is_active"]:
                db.execute("UPDATE trips SET is_active = ? WHERE id = ?", (False, r["id"]))
