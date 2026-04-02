// ─── Tab Navigation ───────────────────────────────────────────────────
document.querySelectorAll('.nav-item').forEach(btn => {
    btn.addEventListener('click', () => {
        document.querySelectorAll('.nav-item').forEach(b => b.classList.remove('active'));
        document.querySelectorAll('.tab-content').forEach(t => t.classList.remove('active'));
        btn.classList.add('active');
        document.getElementById('tab-' + btn.dataset.tab).classList.add('active');
    });
});

// ─── Toast ────────────────────────────────────────────────────────────
function toast(msg, type = '') {
    const t = document.createElement('div');
    t.className = 'toast ' + (type ? 'toast-' + type : '');
    t.textContent = msg;
    document.body.appendChild(t);
    setTimeout(() => t.remove(), 3000);
}

// ─── Create Link Modal ───────────────────────────────────────────────
const modal = document.getElementById('create-link-modal');
document.getElementById('create-link-btn').addEventListener('click', () => modal.style.display = 'flex');
document.getElementById('close-modal').addEventListener('click', () => modal.style.display = 'none');
modal.addEventListener('click', e => { if (e.target === modal) modal.style.display = 'none'; });

// Duration picker
let selectedDuration = 30;
document.querySelectorAll('.duration-option').forEach(btn => {
    btn.addEventListener('click', () => {
        document.querySelectorAll('.duration-option').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        selectedDuration = parseInt(btn.dataset.duration);
    });
});

// Create link form
document.getElementById('create-link-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const res = await fetch('/api/links', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            title: document.getElementById('link-title').value,
            description: document.getElementById('link-description').value,
            duration_minutes: selectedDuration,
        }),
    });
    const data = await res.json();
    toast('Link created! URL: ' + data.url, 'success');
    modal.style.display = 'none';
    setTimeout(() => location.reload(), 800);
});

// Copy link
document.querySelectorAll('.copy-link').forEach(btn => {
    btn.addEventListener('click', () => {
        navigator.clipboard.writeText(btn.dataset.url);
        btn.textContent = 'Copied!';
        toast('Link copied to clipboard', 'success');
        setTimeout(() => btn.textContent = 'Copy', 2000);
    });
});

// Delete link
document.querySelectorAll('.delete-link').forEach(btn => {
    btn.addEventListener('click', async () => {
        if (!confirm('Deactivate this scheduling link?')) return;
        await fetch('/api/links/' + btn.dataset.id, { method: 'DELETE' });
        toast('Link deactivated', 'success');
        setTimeout(() => location.reload(), 500);
    });
});

// Cancel booking
document.querySelectorAll('.cancel-booking').forEach(btn => {
    btn.addEventListener('click', async () => {
        if (!confirm('Cancel this booking?')) return;
        await fetch('/api/bookings/' + btn.dataset.id + '/cancel', { method: 'POST' });
        toast('Booking cancelled', 'success');
        btn.closest('.booking-card').style.opacity = '0.3';
        setTimeout(() => location.reload(), 800);
    });
});

// ─── Availability Grid ───────────────────────────────────────────────
const DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];
const grid = document.getElementById('availability-grid');

function timeOptions() {
    const opts = [];
    for (let h = 0; h < 24; h++) {
        for (let m = 0; m < 60; m += 30) {
            const hh = String(h).padStart(2, '0');
            const mm = String(m).padStart(2, '0');
            const ampm = h < 12 ? 'AM' : 'PM';
            const h12 = h === 0 ? 12 : h > 12 ? h - 12 : h;
            opts.push({ value: `${hh}:${mm}`, label: `${h12}:${mm} ${ampm}` });
        }
    }
    return opts;
}

function buildAvailabilityGrid(existing) {
    grid.innerHTML = '';
    const existingMap = {};
    existing.forEach(a => { existingMap[a.day_of_week] = a; });

    DAYS.forEach((day, i) => {
        const has = existingMap[i];
        const div = document.createElement('div');
        div.className = 'avail-day';

        const startVal = has ? has.start_time : '09:00';
        const endVal = has ? has.end_time : '17:00';
        const opts = timeOptions();
        const startOpts = opts.map(o => `<option value="${o.value}" ${o.value === startVal ? 'selected' : ''}>${o.label}</option>`).join('');
        const endOpts = opts.map(o => `<option value="${o.value}" ${o.value === endVal ? 'selected' : ''}>${o.label}</option>`).join('');

        div.innerHTML = `
            <label class="avail-toggle">
                <input type="checkbox" data-day="${i}" ${has ? 'checked' : ''}>
                <span class="toggle-track"></span>
            </label>
            <span class="avail-day-name">${day}</span>
            <div class="avail-times">
                <select data-day="${i}" data-type="start">${startOpts}</select>
                <span>to</span>
                <select data-day="${i}" data-type="end">${endOpts}</select>
            </div>
        `;
        grid.appendChild(div);
    });
}

// Load existing availability
fetch('/api/availability').then(r => r.json()).then(data => buildAvailabilityGrid(data));

// Save availability
document.getElementById('save-availability').addEventListener('click', async () => {
    const slots = [];
    grid.querySelectorAll('.avail-day').forEach(row => {
        const cb = row.querySelector('input[type=checkbox]');
        if (cb.checked) {
            const day = parseInt(cb.dataset.day);
            const start = row.querySelector('select[data-type=start]').value;
            const end = row.querySelector('select[data-type=end]').value;
            slots.push({ day_of_week: day, start_time: start, end_time: end });
        }
    });
    await fetch('/api/availability', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ slots }),
    });
    toast('Availability saved!', 'success');
});
