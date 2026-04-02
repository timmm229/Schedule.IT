# Schedule.IT

A simple, shareable scheduling web app. Create a booking link, send it to someone, and they can pick a 30 or 60-minute time slot. You get an email notification when they book.

## Features

- **Shareable booking links** — send via email or text
- **30 or 60-minute slots** — configurable per link
- **Availability management** — set your weekly hours
- **Email notifications** — get notified instantly on new bookings
- **6-month calendar** — guests can book up to 6 months out
- **Double-booking prevention** — slots lock once booked
- **Cancel bookings** — from the dashboard
- **Mobile-friendly** — responsive design

## Quick Start

```bash
# Clone
git clone https://github.com/timmm229/Schedule.IT.git
cd Schedule.IT

# Setup
python -m venv venv
source venv/Scripts/activate  # Windows
# source venv/bin/activate    # Mac/Linux

pip install -r requirements.txt

# Configure
cp .env.example .env
# Edit .env with your email settings

# Run
python run.py
```

Open http://localhost:5000

## Configuration

Copy `.env.example` to `.env` and set:

| Variable | Description |
|----------|-------------|
| `SECRET_KEY` | Random string for session security |
| `OWNER_NAME` | Your name (shown to guests) |
| `OWNER_EMAIL` | Where booking notifications are sent |
| `MAIL_SERVER` | SMTP server (e.g. smtp.gmail.com) |
| `MAIL_PORT` | SMTP port (587 for TLS) |
| `MAIL_USERNAME` | SMTP login email |
| `MAIL_PASSWORD` | SMTP password or app password |

## Usage

1. Go to **Dashboard** > **Availability** tab and set your weekly hours
2. Go to **Links** tab and create a scheduling link
3. Copy the link and share it
4. Guests visit the link, pick a date and time, and fill in their details
5. You receive an email notification with the booking details

## Running Tests

```bash
python -m pytest tests/ -v
```

## Tech Stack

- Python / Flask
- SQLite
- Vanilla HTML/CSS/JS
- Flask-Mail for email notifications
