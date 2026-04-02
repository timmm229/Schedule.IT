from datetime import datetime, timezone
from app import db


class ScheduleLink(db.Model):
    """A shareable scheduling link created by the owner."""
    id = db.Column(db.Integer, primary_key=True)
    token = db.Column(db.String(36), unique=True, nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False, default="Meeting")
    description = db.Column(db.Text, default="")
    duration_minutes = db.Column(db.Integer, nullable=False, default=30)  # 30 or 60
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    is_active = db.Column(db.Boolean, default=True)

    bookings = db.relationship("Booking", backref="schedule_link", lazy=True)

    def __repr__(self):
        return f"<ScheduleLink {self.token} - {self.title}>"


class Availability(db.Model):
    """Weekly recurring availability windows set by the owner."""
    id = db.Column(db.Integer, primary_key=True)
    day_of_week = db.Column(db.Integer, nullable=False)  # 0=Mon, 6=Sun
    start_time = db.Column(db.String(5), nullable=False)  # "09:00"
    end_time = db.Column(db.String(5), nullable=False)    # "17:00"
    is_active = db.Column(db.Boolean, default=True)

    def __repr__(self):
        days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        return f"<Availability {days[self.day_of_week]} {self.start_time}-{self.end_time}>"


class Booking(db.Model):
    """A booked time slot from a guest."""
    id = db.Column(db.Integer, primary_key=True)
    schedule_link_id = db.Column(db.Integer, db.ForeignKey("schedule_link.id"), nullable=False)
    guest_name = db.Column(db.String(200), nullable=False)
    guest_email = db.Column(db.String(200), nullable=False)
    guest_note = db.Column(db.Text, default="")
    start_time = db.Column(db.DateTime, nullable=False)
    end_time = db.Column(db.DateTime, nullable=False)
    duration_minutes = db.Column(db.Integer, nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    is_cancelled = db.Column(db.Boolean, default=False)

    def __repr__(self):
        return f"<Booking {self.guest_name} @ {self.start_time}>"


class BlockedTime(db.Model):
    """Specific date/time ranges blocked off by the owner."""
    id = db.Column(db.Integer, primary_key=True)
    start_time = db.Column(db.DateTime, nullable=False)
    end_time = db.Column(db.DateTime, nullable=False)
    reason = db.Column(db.String(200), default="Blocked")

    def __repr__(self):
        return f"<BlockedTime {self.start_time} - {self.end_time}>"
