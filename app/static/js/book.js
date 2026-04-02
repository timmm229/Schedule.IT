// ─── State ─────────────────────────────────────────────────────────────
const TOKEN = window.SCHEDULE_TOKEN;
const DURATION = window.SCHEDULE_DURATION;
let currentYear, currentMonth;
let selectedDate = null;
let selectedSlot = null;

const calEl = document.getElementById('calendar');
const monthLabel = document.getElementById('cal-month-label');

// ─── Init ──────────────────────────────────────────────────────────────
const now = new Date();
currentYear = now.getFullYear();
currentMonth = now.getMonth();
renderCalendar();

document.getElementById('cal-prev').addEventListener('click', () => {
    currentMonth--;
    if (currentMonth < 0) { currentMonth = 11; currentYear--; }
    renderCalendar();
});

document.getElementById('cal-next').addEventListener('click', () => {
    currentMonth++;
    if (currentMonth > 11) { currentMonth = 0; currentYear++; }
    renderCalendar();
});

// ─── Calendar Render ───────────────────────────────────────────────────
function renderCalendar() {
    const months = ['January', 'February', 'March', 'April', 'May', 'June',
                    'July', 'August', 'September', 'October', 'November', 'December'];
    monthLabel.textContent = `${months[currentMonth]} ${currentYear}`;

    const firstDay = new Date(currentYear, currentMonth, 1).getDay();
    const daysInMonth = new Date(currentYear, currentMonth + 1, 0).getDate();
    const today = new Date();
    today.setHours(0, 0, 0, 0);

    // Max date: 6 months out
    const maxDate = new Date();
    maxDate.setMonth(maxDate.getMonth() + 6);

    calEl.innerHTML = '';

    // Day headers
    ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'].forEach(d => {
        const h = document.createElement('div');
        h.className = 'cal-header';
        h.textContent = d;
        calEl.appendChild(h);
    });

    // Offset for Monday start (JS getDay: 0=Sun)
    const offset = (firstDay + 6) % 7;
    for (let i = 0; i < offset; i++) {
        const empty = document.createElement('div');
        empty.className = 'cal-day cal-empty';
        calEl.appendChild(empty);
    }

    for (let d = 1; d <= daysInMonth; d++) {
        const btn = document.createElement('button');
        btn.className = 'cal-day';
        btn.textContent = d;

        const date = new Date(currentYear, currentMonth, d);
        date.setHours(0, 0, 0, 0);

        const isPast = date < today;
        const isBeyondMax = date > maxDate;

        if (isPast || isBeyondMax) {
            btn.classList.add('cal-disabled');
        } else {
            btn.addEventListener('click', () => selectDate(currentYear, currentMonth, d));
        }

        if (date.getTime() === today.getTime()) {
            btn.classList.add('cal-today');
        }

        calEl.appendChild(btn);
    }
}

// ─── Date Selection ────────────────────────────────────────────────────
function selectDate(year, month, day) {
    selectedDate = `${year}-${String(month + 1).padStart(2, '0')}-${String(day).padStart(2, '0')}`;

    // Highlight
    calEl.querySelectorAll('.cal-day').forEach(d => d.classList.remove('cal-selected'));
    event.target.classList.add('cal-selected');

    // Show time step
    document.getElementById('step-date').style.display = 'none';
    document.getElementById('step-time').style.display = 'block';

    const dateObj = new Date(year, month, day);
    const options = { weekday: 'long', month: 'long', day: 'numeric', year: 'numeric' };
    document.getElementById('selected-date-label').textContent = dateObj.toLocaleDateString('en-US', options);

    loadSlots();
}

// ─── Load Available Slots ──────────────────────────────────────────────
async function loadSlots() {
    const slotsEl = document.getElementById('time-slots');
    slotsEl.innerHTML = '<div class="loading">Loading available times...</div>';

    const res = await fetch(`/api/book/${TOKEN}/slots?date=${selectedDate}`);
    const data = await res.json();

    slotsEl.innerHTML = '';

    if (!data.slots || data.slots.length === 0) {
        slotsEl.innerHTML = '<div class="no-slots">No available times on this date. Please try another day.</div>';
        return;
    }

    data.slots.forEach(slot => {
        const btn = document.createElement('button');
        btn.className = 'time-slot-btn';

        // Format the time display nicely
        const start = new Date(slot.start);
        const end = new Date(slot.end);
        const fmt = (d) => d.toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit', hour12: true });
        btn.textContent = `${fmt(start)} — ${fmt(end)}`;

        btn.addEventListener('click', () => {
            selectedSlot = slot;
            showConfirmStep(start, end);
        });

        slotsEl.appendChild(btn);
    });
}

// ─── Confirm Step ──────────────────────────────────────────────────────
function showConfirmStep(start, end) {
    document.getElementById('step-time').style.display = 'none';
    document.getElementById('step-confirm').style.display = 'block';

    const dateStr = start.toLocaleDateString('en-US', { weekday: 'long', month: 'long', day: 'numeric', year: 'numeric' });
    const fmt = (d) => d.toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit', hour12: true });

    document.getElementById('confirm-summary').innerHTML = `
        <strong>${dateStr}</strong><br>
        ${fmt(start)} — ${fmt(end)} (${DURATION} min)
    `;
}

// ─── Navigation ────────────────────────────────────────────────────────
document.getElementById('back-to-date').addEventListener('click', () => {
    document.getElementById('step-time').style.display = 'none';
    document.getElementById('step-date').style.display = 'block';
});

document.getElementById('back-to-time').addEventListener('click', () => {
    document.getElementById('step-confirm').style.display = 'none';
    document.getElementById('step-time').style.display = 'block';
});

// ─── Submit Booking ────────────────────────────────────────────────────
document.getElementById('booking-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const btn = document.getElementById('confirm-btn');
    btn.disabled = true;
    btn.textContent = 'Booking...';

    try {
        const res = await fetch(`/api/book/${TOKEN}`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                start_time: selectedSlot.start,
                guest_name: document.getElementById('guest-name').value,
                guest_email: document.getElementById('guest-email').value,
                guest_note: document.getElementById('guest-note').value,
            }),
        });

        const data = await res.json();

        if (res.ok) {
            window.location.href = `/booked/${data.booking_id}`;
        } else {
            alert(data.error || 'Something went wrong. Please try again.');
            btn.disabled = false;
            btn.textContent = 'Confirm Booking';
        }
    } catch (err) {
        alert('Network error. Please try again.');
        btn.disabled = false;
        btn.textContent = 'Confirm Booking';
    }
});
