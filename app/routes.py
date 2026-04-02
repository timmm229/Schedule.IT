import uuid
from datetime import datetime, timedelta, timezone
from flask import Blueprint, render_template, request, jsonify, redirect, url_for, flash, current_app
from app import db, mail
from app.models import ScheduleLink, Availability, Booking, BlockedTime
from flask_mail import Message

main = Blueprint("main", __name__)

# ─── Admin / Dashboard ────────────────────────────────────────────────

@main.route("/")
def index():
    return render_template("index.html")


@main.route("/dashboard")
def dashboard():
    links = ScheduleLink.query.order_by(ScheduleLink.created_at.desc()).all()
    upcoming_bookings = (
        Booking.query
        .filter(Booking.start_time >= datetime.now(timezone.utc), Booking.is_cancelled == False)
        .order_by(Booking.start_time)
        .all()
    )
    availability = Availability.query.order_by(Availability.day_of_week, Availability.start_time).all()
    return render_template(
        "dashboard.html",
        links=links,
        bookings=upcoming_bookings,
        availability=availability,
        app_url=current_app.config["APP_URL"],
    )


# ─── Availability Management ──────────────────────────────────────────

@main.route("/api/availability", methods=["GET"])
def get_availability():
    avails = Availability.query.filter_by(is_active=True).order_by(Availability.day_of_week).all()
    return jsonify([{
        "id": a.id,
        "day_of_week": a.day_of_week,
        "start_time": a.start_time,
        "end_time": a.end_time,
    } for a in avails])


@main.route("/api/availability", methods=["POST"])
def set_availability():
    data = request.json
    # Clear existing and replace
    Availability.query.delete()
    for slot in data.get("slots", []):
        a = Availability(
            day_of_week=slot["day_of_week"],
            start_time=slot["start_time"],
            end_time=slot["end_time"],
            is_active=True,
        )
        db.session.add(a)
    db.session.commit()
    return jsonify({"status": "ok"})


# ─── Schedule Link Management ─────────────────────────────────────────

@main.route("/api/links", methods=["POST"])
def create_link():
    data = request.json
    link = ScheduleLink(
        token=str(uuid.uuid4())[:8],
        title=data.get("title", "Meeting"),
        description=data.get("description", ""),
        duration_minutes=int(data.get("duration_minutes", 30)),
    )
    db.session.add(link)
    db.session.commit()
    return jsonify({
        "token": link.token,
        "url": f"{current_app.config['APP_URL']}/book/{link.token}",
    })


@main.route("/api/links/<int:link_id>", methods=["DELETE"])
def delete_link(link_id):
    link = ScheduleLink.query.get_or_404(link_id)
    link.is_active = False
    db.session.commit()
    return jsonify({"status": "ok"})


# ─── Booking Flow (Guest-facing) ──────────────────────────────────────

@main.route("/book/<token>")
def book_page(token):
    link = ScheduleLink.query.filter_by(token=token, is_active=True).first_or_404()
    return render_template("book.html", link=link, owner_name=current_app.config["OWNER_NAME"])


@main.route("/api/book/<token>/slots", methods=["GET"])
def get_available_slots(token):
    link = ScheduleLink.query.filter_by(token=token, is_active=True).first_or_404()
    date_str = request.args.get("date")
    if not date_str:
        return jsonify({"error": "date parameter required (YYYY-MM-DD)"}), 400

    target_date = datetime.strptime(date_str, "%Y-%m-%d").date()
    day_of_week = target_date.weekday()  # 0=Mon

    # Get availability windows for this day
    avails = Availability.query.filter_by(day_of_week=day_of_week, is_active=True).all()
    if not avails:
        return jsonify({"slots": []})

    duration = link.duration_minutes
    slots = []

    for avail in avails:
        start_h, start_m = map(int, avail.start_time.split(":"))
        end_h, end_m = map(int, avail.end_time.split(":"))

        current = datetime(target_date.year, target_date.month, target_date.day, start_h, start_m, tzinfo=timezone.utc)
        window_end = datetime(target_date.year, target_date.month, target_date.day, end_h, end_m, tzinfo=timezone.utc)

        while current + timedelta(minutes=duration) <= window_end:
            slot_end = current + timedelta(minutes=duration)

            # Check if slot is already booked
            conflict = Booking.query.filter(
                Booking.schedule_link_id == link.id,
                Booking.is_cancelled == False,
                Booking.start_time < slot_end,
                Booking.end_time > current,
            ).first()

            # Check if slot is blocked
            blocked = BlockedTime.query.filter(
                BlockedTime.start_time < slot_end,
                BlockedTime.end_time > current,
            ).first()

            # Don't show past slots
            now = datetime.now(timezone.utc)

            if not conflict and not blocked and current > now:
                slots.append({
                    "start": current.isoformat(),
                    "end": slot_end.isoformat(),
                    "display": current.strftime("%I:%M %p").lstrip("0") + " - " + slot_end.strftime("%I:%M %p").lstrip("0"),
                })

            current += timedelta(minutes=30)  # Increment by 30 min for slot options

    return jsonify({"slots": slots, "duration": duration})


@main.route("/api/book/<token>", methods=["POST"])
def create_booking(token):
    link = ScheduleLink.query.filter_by(token=token, is_active=True).first_or_404()
    data = request.json

    start_time = datetime.fromisoformat(data["start_time"])
    end_time = start_time + timedelta(minutes=link.duration_minutes)

    # Double-check no conflict
    conflict = Booking.query.filter(
        Booking.schedule_link_id == link.id,
        Booking.is_cancelled == False,
        Booking.start_time < end_time,
        Booking.end_time > start_time,
    ).first()

    if conflict:
        return jsonify({"error": "This time slot is no longer available."}), 409

    booking = Booking(
        schedule_link_id=link.id,
        guest_name=data["guest_name"],
        guest_email=data["guest_email"],
        guest_note=data.get("guest_note", ""),
        start_time=start_time,
        end_time=end_time,
        duration_minutes=link.duration_minutes,
    )
    db.session.add(booking)
    db.session.commit()

    # Send email notification to owner
    send_booking_notification(booking, link)

    return jsonify({"status": "booked", "booking_id": booking.id})


@main.route("/booked/<int:booking_id>")
def booking_confirmed(booking_id):
    booking = Booking.query.get_or_404(booking_id)
    return render_template(
        "confirmed.html",
        booking=booking,
        owner_name=current_app.config["OWNER_NAME"],
    )


# ─── Bookings API ─────────────────────────────────────────────────────

@main.route("/api/bookings", methods=["GET"])
def get_bookings():
    bookings = (
        Booking.query
        .filter(Booking.is_cancelled == False)
        .order_by(Booking.start_time)
        .all()
    )
    return jsonify([{
        "id": b.id,
        "guest_name": b.guest_name,
        "guest_email": b.guest_email,
        "guest_note": b.guest_note,
        "start_time": b.start_time.isoformat(),
        "end_time": b.end_time.isoformat(),
        "duration_minutes": b.duration_minutes,
        "title": b.schedule_link.title if b.schedule_link else "",
        "created_at": b.created_at.isoformat(),
    } for b in bookings])


@main.route("/api/bookings/<int:booking_id>/cancel", methods=["POST"])
def cancel_booking(booking_id):
    booking = Booking.query.get_or_404(booking_id)
    booking.is_cancelled = True
    db.session.commit()
    return jsonify({"status": "cancelled"})


# ─── Email ─────────────────────────────────────────────────────────────

def send_booking_notification(booking, link):
    owner_email = current_app.config.get("OWNER_EMAIL")
    if not owner_email or not current_app.config.get("MAIL_USERNAME"):
        current_app.logger.warning("Email not configured — skipping notification")
        return

    try:
        date_str = booking.start_time.strftime("%A, %B %d, %Y")
        time_str = booking.start_time.strftime("%I:%M %p").lstrip("0") + " - " + booking.end_time.strftime("%I:%M %p").lstrip("0")

        msg = Message(
            subject=f"📅 New Booking: {link.title} with {booking.guest_name}",
            recipients=[owner_email],
            html=render_template(
                "email/booking_notification.html",
                booking=booking,
                link=link,
                date_str=date_str,
                time_str=time_str,
                app_url=current_app.config["APP_URL"],
            ),
        )
        mail.send(msg)
    except Exception as e:
        current_app.logger.error(f"Failed to send email: {e}")
