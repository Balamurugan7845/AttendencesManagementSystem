// Toggle sidebar
document.getElementById('menu-toggle')?.addEventListener('click', function(e) {
    e.preventDefault();
    document.getElementById('wrapper').classList.toggle('toggled');
});

// Mark all as present
function markAllPresent() {
    document.querySelectorAll('input[value="Present"]').forEach(radio => {
        radio.checked = true;
    });
}

// Mark all as absent
function markAllAbsent() {
    document.querySelectorAll('input[value="Absent"]').forEach(radio => {
        radio.checked = true;
    });
}

// Smooth scroll
document.querySelectorAll('a[href^="#"]').forEach(anchor => {
    anchor.addEventListener('click', function (e) {
        e.preventDefault();
        const target = document.querySelector(this.getAttribute('href'));
        if(target) {
            target.scrollIntoView({
                behavior: 'smooth'
            });
        }
    });
});

// Smooth scroll
document.querySelectorAll('a[href^="#"]').forEach(anchor => {
    anchor.addEventListener('click', function (e) {
        e.preventDefault();
        const target = document.querySelector(this.getAttribute('href'));
        if(target) {
            target.scrollIntoView({
                behavior: 'smooth'
            });
        }
    });
});

// Auto-hide alerts after 5 seconds
document.addEventListener('DOMContentLoaded', function() {
    const alerts = document.querySelectorAll('.alert:not(.alert-permanent)');
    alerts.forEach(alert => {
        setTimeout(() => {
            const bsAlert = new bootstrap.Alert(alert);
            bsAlert.close();
        }, 5000);
    });
});

// Mark all as present
function markAllPresent() {
    document.querySelectorAll('input[value="Present"]').forEach(radio => {
        radio.checked = true;
    });
}

// Mark all as absent
function markAllAbsent() {
    document.querySelectorAll('input[value="Absent"]').forEach(radio => {
        radio.checked = true;
    });
}
