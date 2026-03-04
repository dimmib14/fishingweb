from datetime import datetime

from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import func

app = Flask(__name__)
app.config["SECRET_KEY"] = "change-me-in-production"
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///fishing.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)


class Boat(db.Model):
    __tablename__ = "boats"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False, unique=True)
    registration_number = db.Column(db.String(120), nullable=True)
    capacity = db.Column(db.Integer, nullable=True)
    description = db.Column(db.Text, nullable=True)

    trips = db.relationship("Trip", back_populates="boat", cascade="all, delete-orphan")


class Bank(db.Model):
    __tablename__ = "banks"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False, unique=True)
    location = db.Column(db.String(255), nullable=True)
    depth = db.Column(db.String(120), nullable=True)
    description = db.Column(db.Text, nullable=True)

    catches = db.relationship("CatchEntry", back_populates="bank", cascade="all, delete-orphan")


class FishType(db.Model):
    __tablename__ = "fish_types"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False, unique=True)

    catches = db.relationship("CatchEntry", back_populates="fish_type", cascade="all, delete-orphan")


class Trip(db.Model):
    __tablename__ = "trips"

    id = db.Column(db.Integer, primary_key=True)
    boat_id = db.Column(db.Integer, db.ForeignKey("boats.id"), nullable=False)
    crew = db.Column(db.String(255), nullable=True)
    departure_date = db.Column(db.Date, nullable=False)
    return_date = db.Column(db.Date, nullable=True)
    notes = db.Column(db.Text, nullable=True)

    boat = db.relationship("Boat", back_populates="trips")
    catches = db.relationship("CatchEntry", back_populates="trip", cascade="all, delete-orphan")


class CatchEntry(db.Model):
    __tablename__ = "catches"

    id = db.Column(db.Integer, primary_key=True)
    trip_id = db.Column(db.Integer, db.ForeignKey("trips.id"), nullable=False)
    bank_id = db.Column(db.Integer, db.ForeignKey("banks.id"), nullable=False)
    fish_type_id = db.Column(db.Integer, db.ForeignKey("fish_types.id"), nullable=False)
    quantity = db.Column(db.Float, nullable=False)

    trip = db.relationship("Trip", back_populates="catches")
    bank = db.relationship("Bank", back_populates="catches")
    fish_type = db.relationship("FishType", back_populates="catches")


def parse_date(value: str | None):
    if not value:
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        return None


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/boats")
def boats_list():
    boats = Boat.query.order_by(Boat.name).all()

    trip_totals = (
        db.session.query(
            CatchEntry.trip_id,
            func.sum(CatchEntry.quantity).label("total_quantity"),
        )
        .group_by(CatchEntry.trip_id)
        .all()
    )
    totals_map = {row.trip_id: row.total_quantity for row in trip_totals}

    return render_template("boats_list.html", boats=boats, totals_map=totals_map)


@app.route("/boats/new", methods=["GET", "POST"])
def boat_create():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        registration_number = request.form.get("registration_number", "").strip()
        capacity_raw = request.form.get("capacity", "").strip()
        description = request.form.get("description", "").strip()

        if not name:
            flash("Название катера обязательно.", "danger")
            return redirect(request.url)

        capacity = None
        if capacity_raw:
            try:
                capacity = int(capacity_raw)
            except ValueError:
                flash("Вместимость должна быть числом.", "danger")
                return redirect(request.url)

        boat = Boat(
            name=name,
            registration_number=registration_number or None,
            capacity=capacity,
            description=description or None,
        )
        db.session.add(boat)
        db.session.commit()
        flash("Катер успешно добавлен.", "success")
        return redirect(url_for("boats_list"))

    return render_template("boat_form.html", boat=None)


@app.route("/boats/<int:boat_id>/edit", methods=["GET", "POST"])
def boat_edit(boat_id: int):
    boat = Boat.query.get_or_404(boat_id)

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        registration_number = request.form.get("registration_number", "").strip()
        capacity_raw = request.form.get("capacity", "").strip()
        description = request.form.get("description", "").strip()

        if not name:
            flash("Название катера обязательно.", "danger")
            return redirect(request.url)

        capacity = None
        if capacity_raw:
            try:
                capacity = int(capacity_raw)
            except ValueError:
                flash("Вместимость должна быть числом.", "danger")
                return redirect(request.url)

        boat.name = name
        boat.registration_number = registration_number or None
        boat.capacity = capacity
        boat.description = description or None

        db.session.commit()
        flash("Характеристики катера обновлены.", "success")
        return redirect(url_for("boats_list"))

    return render_template("boat_form.html", boat=boat)


@app.route("/trips/new", methods=["GET", "POST"])
def trip_create():
    boats = Boat.query.order_by(Boat.name).all()

    if not boats:
        flash("Сначала добавьте хотя бы один катер.", "warning")
        return redirect(url_for("boat_create"))

    if request.method == "POST":
        boat_id = request.form.get("boat_id")
        crew = request.form.get("crew", "").strip()
        departure_raw = request.form.get("departure_date", "").strip()
        return_raw = request.form.get("return_date", "").strip()
        notes = request.form.get("notes", "").strip()

        departure_date = parse_date(departure_raw)
        return_date = parse_date(return_raw)

        if not boat_id or not departure_date:
            flash("Катер и дата выхода обязательны.", "danger")
            return redirect(request.url)

        trip = Trip(
            boat_id=int(boat_id),
            crew=crew or None,
            departure_date=departure_date,
            return_date=return_date,
            notes=notes or None,
        )
        db.session.add(trip)
        db.session.commit()
        flash("Рейс успешно добавлен.", "success")
        return redirect(url_for("boats_list"))

    return render_template("trip_form.html", boats=boats)


@app.route("/banks")
def banks_list():
    banks = Bank.query.order_by(Bank.name).all()
    return render_template("banks_list.html", banks=banks)


@app.route("/banks/new", methods=["GET", "POST"])
def bank_create():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        location = request.form.get("location", "").strip()
        depth = request.form.get("depth", "").strip()
        description = request.form.get("description", "").strip()

        if not name:
            flash("Название банки обязательно.", "danger")
            return redirect(request.url)

        bank = Bank(
            name=name,
            location=location or None,
            depth=depth or None,
            description=description or None,
        )
        db.session.add(bank)
        db.session.commit()
        flash("Банка успешно добавлена.", "success")
        return redirect(url_for("banks_list"))

    return render_template("bank_form.html")


@app.route("/catches/new", methods=["GET", "POST"])
def catch_create():
    trips = Trip.query.order_by(Trip.departure_date.desc()).all()
    banks = Bank.query.order_by(Bank.name).all()
    fish_types = FishType.query.order_by(FishType.name).all()

    if not trips or not banks:
        flash("Нужны хотя бы один рейс и одна банка.", "warning")
        return redirect(url_for("trip_create"))

    if request.method == "POST":
        trip_id = request.form.get("trip_id")
        bank_id = request.form.get("bank_id")
        fish_type_id = request.form.get("fish_type_id")
        quantity_raw = request.form.get("quantity", "").strip()
        new_fish_type_name = request.form.get("new_fish_type", "").strip()

        if new_fish_type_name and not fish_type_id:
            existing = FishType.query.filter(func.lower(FishType.name) == new_fish_type_name.lower()).first()
            if existing:
                fish_type = existing
            else:
                fish_type = FishType(name=new_fish_type_name)
                db.session.add(fish_type)
                db.session.flush()
            fish_type_id = fish_type.id

        if not (trip_id and bank_id and fish_type_id and quantity_raw):
            flash("Все поля обязательны.", "danger")
            return redirect(request.url)

        try:
            quantity = float(quantity_raw)
        except ValueError:
            flash("Количество улова должно быть числом.", "danger")
            return redirect(request.url)

        entry = CatchEntry(
            trip_id=int(trip_id),
            bank_id=int(bank_id),
            fish_type_id=int(fish_type_id),
            quantity=quantity,
        )
        db.session.add(entry)
        db.session.commit()
        flash("Данные о вылове добавлены.", "success")
        return redirect(url_for("index"))

    return render_template(
        "catch_form.html",
        trips=trips,
        banks=banks,
        fish_types=fish_types,
    )


@app.route("/reports/fish_by_boat", methods=["GET", "POST"])
def report_fish_by_boat():
    start_date = end_date = None
    results = []

    if request.method == "POST":
        start_raw = request.form.get("start_date", "").strip()
        end_raw = request.form.get("end_date", "").strip()
        start_date = parse_date(start_raw)
        end_date = parse_date(end_raw)

        if not (start_date and end_date):
            flash("Обе даты обязательны.", "danger")
        else:
            base_query = (
                db.session.query(
                    FishType.id.label("fish_id"),
                    FishType.name.label("fish_name"),
                    Boat.id.label("boat_id"),
                    Boat.name.label("boat_name"),
                    func.sum(CatchEntry.quantity).label("total_quantity"),
                )
                .join(CatchEntry.fish_type)
                .join(CatchEntry.trip)
                .join(Trip.boat)
                .filter(Trip.departure_date >= start_date, Trip.departure_date <= end_date)
                .group_by(FishType.id, Boat.id)
            )

            rows = base_query.all()

            by_fish: dict[int, dict] = {}
            for row in rows:
                info = by_fish.setdefault(
                    row.fish_id,
                    {"fish_name": row.fish_name, "boats": [], "max_quantity": 0},
                )
                info["boats"].append(
                    {
                        "boat_id": row.boat_id,
                        "boat_name": row.boat_name,
                        "total_quantity": row.total_quantity,
                    }
                )
                if row.total_quantity > info["max_quantity"]:
                    info["max_quantity"] = row.total_quantity

            for fish_id, info in by_fish.items():
                max_q = info["max_quantity"]
                top_boats = [b for b in info["boats"] if b["total_quantity"] == max_q]
                results.append(
                    {
                        "fish_name": info["fish_name"],
                        "boats": top_boats,
                        "max_quantity": max_q,
                    }
                )

    return render_template(
        "report_fish_by_boat.html",
        start_date=start_date,
        end_date=end_date,
        results=results,
    )


@app.route("/reports/banks_average", methods=["GET", "POST"])
def report_banks_average():
    start_date = end_date = None
    results = []

    if request.method == "POST":
        start_raw = request.form.get("start_date", "").strip()
        end_raw = request.form.get("end_date", "").strip()
        start_date = parse_date(start_raw)
        end_date = parse_date(end_raw)

        if not (start_date and end_date):
            flash("Обе даты обязательны.", "danger")
        else:
            per_trip = (
                db.session.query(
                    CatchEntry.bank_id,
                    CatchEntry.trip_id,
                    func.sum(CatchEntry.quantity).label("trip_total"),
                )
                .join(CatchEntry.trip)
                .filter(Trip.departure_date >= start_date, Trip.departure_date <= end_date)
                .group_by(CatchEntry.bank_id, CatchEntry.trip_id)
                .subquery()
            )

            rows = (
                db.session.query(
                    Bank.name,
                    func.avg(per_trip.c.trip_total).label("avg_catch"),
                )
                .join(Bank, Bank.id == per_trip.c.bank_id)
                .group_by(Bank.id)
                .order_by(Bank.name)
                .all()
            )

            for row in rows:
                results.append({"bank_name": row.name, "avg_catch": row.avg_catch})

    return render_template(
        "report_banks_average.html",
        start_date=start_date,
        end_date=end_date,
        results=results,
    )


@app.route("/banks/<int:bank_id>/above_average_boats")
def bank_above_average_boats(bank_id: int):
    bank = Bank.query.get_or_404(bank_id)

    per_trip = (
        db.session.query(
            CatchEntry.bank_id,
            CatchEntry.trip_id,
            CatchEntry.trip.has(Trip.boat_id),
        )
    )

    per_trip = (
        db.session.query(
            CatchEntry.trip_id,
            Trip.boat_id,
            func.sum(CatchEntry.quantity).label("trip_total"),
        )
        .join(CatchEntry.trip)
        .filter(CatchEntry.bank_id == bank_id)
        .group_by(CatchEntry.trip_id, Trip.boat_id)
        .subquery()
    )

    overall_avg_row = (
        db.session.query(func.avg(per_trip.c.trip_total).label("avg_total")).one()
    )
    overall_avg = overall_avg_row.avg_total or 0

    boat_rows = (
        db.session.query(
            Boat.id,
            Boat.name,
            func.avg(per_trip.c.trip_total).label("boat_avg"),
        )
        .join(Boat, Boat.id == per_trip.c.boat_id)
        .group_by(Boat.id)
        .having(func.avg(per_trip.c.trip_total) > overall_avg)
        .order_by(Boat.name)
        .all()
    )

    boats = [{"id": row.id, "name": row.name, "avg_catch": row.boat_avg} for row in boat_rows]

    return render_template(
        "bank_above_average_boats.html",
        bank=bank,
        overall_avg=overall_avg,
        boats=boats,
    )


@app.route("/reports/fish_trips")
def report_fish_trips():
    rows = (
        db.session.query(
            FishType.name.label("fish_name"),
            Trip.id.label("trip_id"),
            Trip.departure_date,
            Trip.return_date,
            func.sum(CatchEntry.quantity).label("total_quantity"),
        )
        .join(CatchEntry.fish_type)
        .join(CatchEntry.trip)
        .group_by(FishType.id, Trip.id)
        .order_by(FishType.name, Trip.departure_date)
        .all()
    )

    by_fish: dict[str, list] = {}
    for row in rows:
        by_fish.setdefault(row.fish_name, []).append(row)

    return render_template("report_fish_trips.html", by_fish=by_fish)


@app.route("/reports/fish_bank_trips", methods=["GET", "POST"])
def report_fish_bank_trips():
    fish_types = FishType.query.order_by(FishType.name).all()
    banks = Bank.query.order_by(Bank.name).all()
    selected_fish_id = None
    selected_bank_id = None
    results = []

    if request.method == "POST":
        selected_fish_id = request.form.get("fish_type_id")
        selected_bank_id = request.form.get("bank_id")

        if not (selected_fish_id and selected_bank_id):
            flash("Выберите сорт рыбы и банку.", "danger")
        else:
            rows = (
                db.session.query(
                    Trip,
                    func.sum(CatchEntry.quantity).label("total_quantity"),
                )
                .join(CatchEntry.trip)
                .filter(
                    CatchEntry.fish_type_id == int(selected_fish_id),
                    CatchEntry.bank_id == int(selected_bank_id),
                )
                .group_by(Trip.id)
                .order_by(Trip.departure_date)
                .all()
            )

            for trip, total_quantity in rows:
                results.append({"trip": trip, "total_quantity": total_quantity})

    return render_template(
        "report_fish_bank_trips.html",
        fish_types=fish_types,
        banks=banks,
        selected_fish_id=selected_fish_id,
        selected_bank_id=selected_bank_id,
        results=results,
    )


@app.cli.command("init-db")
def init_db():
    """Initialize database tables."""
    db.create_all()
    print("Database initialized.")


if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    app.run(host='0.0.0.0',port=5000,debug=True)

