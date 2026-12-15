import os
from datetime import datetime, date, time, timedelta

from bson import ObjectId
from bson.errors import InvalidId
from dotenv import load_dotenv
from flask import Flask, render_template, request, redirect, url_for, flash, abort
from pymongo import MongoClient, ASCENDING
from pymongo.errors import DuplicateKeyError

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "dev")

client = MongoClient(os.getenv("MONGO_URI", "mongodb://localhost:27017"))
db = client[os.getenv("MONGO_DB", "vetclinica")]
pets = db.pets
appointments = db.appointments

# Un mateix hora només es pot reservar una vegada (evita dobles reserves)
appointments.create_index([("slot", ASCENDING)], unique=True)
appointments.create_index([("pet_id", ASCENDING)])

# ---- Configuració de la clínica ----
DAYS_AHEAD = 30
SLOT_MINUTES = 30
OPENING_HOURS = [(time(9, 0), time(13, 0)), (time(16, 0), time(19, 0))]
WORKING_WEEKDAYS = {0, 1, 2, 3, 4}  # dilluns a divendres
SPECIES = ["Gos", "Gat", "Conill", "Ocell", "Fura", "Altres"]
REASONS = ["Revisió", "Vacunació", "Desparasitació", "Urgència lleu", "Altres"]


def get_oid(value):
    try:
        return ObjectId(value)
    except (InvalidId, TypeError):
        abort(404)


def booking_window():
    today = date.today()
    return today, today + timedelta(days=DAYS_AHEAD)


def day_slots(day):
    """Totes les hores possibles d'un dia (sense filtrar ocupades)."""
    if day.weekday() not in WORKING_WEEKDAYS:
        return []
    slots = []
    for start, end in OPENING_HOURS:
        current = datetime.combine(day, start)
        limit = datetime.combine(day, end)
        while current < limit:
            slots.append(current)
            current += timedelta(minutes=SLOT_MINUTES)
    return slots


def free_slots(day):
    first, last = booking_window()
    if not (first <= day <= last):
        return []
    slots = day_slots(day)
    if not slots:
        return []
    taken = {
        a["slot"]
        for a in appointments.find({"slot": {"$gte": slots[0], "$lte": slots[-1]}})
    }
    now = datetime.now()
    return [s for s in slots if s not in taken and s > now]


# ---- Rutes ----
@app.route("/")
def index():
    upcoming = list(appointments.find({"slot": {"$gte": datetime.now()}}).sort("slot", 1))
    pet_ids = [a["pet_id"] for a in upcoming]
    pets_by_id = {p["_id"]: p for p in pets.find({"_id": {"$in": pet_ids}})}
    for a in upcoming:
        a["pet"] = pets_by_id.get(a["pet_id"])
    all_pets = list(pets.find().sort("name", 1))
    return render_template("index.html", appointments=upcoming, pets=all_pets)


@app.route("/mascotes/nova", methods=["GET", "POST"])
def new_pet():
    if request.method == "POST":
        f = request.form
        errors = []
        name = f.get("name", "").strip()
        owner = f.get("owner_name", "").strip()
        phone = f.get("owner_phone", "").strip()
        if not name:
            errors.append("Cal indicar el nom de la mascota.")
        if not owner:
            errors.append("Cal indicar el nom del propietari.")
        if not phone:
            errors.append("Cal indicar un telèfon de contacte.")
        if f.get("species") not in SPECIES:
            errors.append("Selecciona una espècie.")

        birth = None
        if f.get("birth_date"):
            try:
                birth = datetime.strptime(f["birth_date"], "%Y-%m-%d")
                if birth.date() > date.today():
                    errors.append("La data de naixement no pot ser futura.")
            except ValueError:
                errors.append("La data de naixement no és vàlida.")

        if errors:
            for e in errors:
                flash(e, "error")
            return render_template("new_pet.html", species=SPECIES, form=f), 400

        result = pets.insert_one({
            "name": name,
            "species": f["species"],
            "breed": f.get("breed", "").strip(),
            "birth_date": birth,
            "owner_name": owner,
            "owner_phone": phone,
            "owner_email": f.get("owner_email", "").strip(),
            "created_at": datetime.now(),
        })
        flash(f"{name} s'ha inscrit correctament. Ara pots reservar cita.", "ok")
        return redirect(url_for("book", pet_id=result.inserted_id))

    return render_template("new_pet.html", species=SPECIES, form={})


@app.route("/cites/nova/<pet_id>", methods=["GET", "POST"])
def book(pet_id):
    pet = pets.find_one({"_id": get_oid(pet_id)})
    if not pet:
        abort(404)
    first, last = booking_window()

    if request.method == "POST":
        try:
            slot = datetime.strptime(request.form.get("slot", ""), "%Y-%m-%dT%H:%M")
        except ValueError:
            flash("Selecciona una hora vàlida.", "error")
            return redirect(url_for("book", pet_id=pet_id))

        if slot not in free_slots(slot.date()):
            flash("Aquesta hora ja no està disponible. Tria'n una altra.", "error")
            return redirect(url_for("book", pet_id=pet_id, day=slot.date().isoformat()))

        reason = request.form.get("reason")
        try:
            appointments.insert_one({
                "pet_id": pet["_id"],
                "slot": slot,
                "reason": reason if reason in REASONS else "Revisió",
                "created_at": datetime.now(),
            })
        except DuplicateKeyError:
            flash("Algú acaba de reservar aquesta hora. Tria'n una altra.", "error")
            return redirect(url_for("book", pet_id=pet_id, day=slot.date().isoformat()))

        flash(f"Cita confirmada per a {pet['name']}: {slot:%d/%m/%Y a les %H:%M}.", "ok")
        return redirect(url_for("index"))

    # GET: si no hi ha dia, busquem el primer dia amb hores lliures
    day_str = request.args.get("day")
    try:
        day = datetime.strptime(day_str, "%Y-%m-%d").date() if day_str else None
    except ValueError:
        day = None

    if day is None:
        d = first
        while d <= last:
            if free_slots(d):
                day = d
                break
            d += timedelta(days=1)
        day = day or first

    return render_template(
        "book.html", pet=pet, day=day, slots=free_slots(day),
        min_day=first, max_day=last, reasons=REASONS,
    )


@app.route("/cites/<appointment_id>/cancelar", methods=["POST"])
def cancel(appointment_id):
    appointments.delete_one({"_id": get_oid(appointment_id)})
    flash("La cita s'ha cancel·lat.", "ok")
    return redirect(url_for("index"))


@app.template_filter("data_llarga")
def data_llarga(dt):
    dies = ["dilluns", "dimarts", "dimecres", "dijous", "divendres", "dissabte", "diumenge"]
    mesos = ["gener", "febrer", "març", "abril", "maig", "juny", "juliol",
             "agost", "setembre", "octubre", "novembre", "desembre"]
    return f"{dies[dt.weekday()]} {dt.day} de {mesos[dt.month - 1]}"


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)

