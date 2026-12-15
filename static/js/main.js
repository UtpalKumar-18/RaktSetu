/* ==========================================================================
   RaktSetu — Blood Bank & Emergency Donor Network
   Custom Interactive JavaScript
   ========================================================================== */

document.addEventListener("DOMContentLoaded", () => {
    // 1. KPI Counter Animation
    initCounters();

    // 2. AJAX Notifications Polling (Polled every 15 seconds)
    // Only polls if a donor is logged in (i.e. we see notifications bell link on nav)
    initNotificationsPoll();
    
    // 3. Auto-dismiss Alert Notifications after 5 seconds
    initAutoDismissAlerts();
});

/**
 * Animates numbers ticking up on the metrics counters
 */
function initCounters() {
    const counters = document.querySelectorAll(".counter");
    
    counters.forEach(counter => {
        const target = +counter.getAttribute("data-target");
        
        // If target is 0, just leave it as 0
        if (target === 0) {
            counter.innerText = "0";
            return;
        }

        const duration = 1500; // 1.5 seconds animation
        const increment = target / (duration / 16); // ~60fps refresh rate
        let current = 0;

        const updateCount = () => {
            current += increment;
            if (current < target) {
                counter.innerText = Math.ceil(current);
                setTimeout(updateCount, 16);
            } else {
                counter.innerText = target;
            }
        };

        updateCount();
    });
}

/**
 * Polls the notifications count endpoint every 15 seconds
 */
function initNotificationsPoll() {
    const badge = document.getElementById("nav-notif-badge");
    
    // If navbar badge element isn't on the page, the user isn't logged in as donor, so skip polling.
    if (!badge) return;

    const checkCount = () => {
        fetch("/api/notifications/count")
            .then(res => {
                if (res.status === 401) {
                    // Unauthorized: session expired, stop polling
                    clearInterval(pollInterval);
                    return null;
                }
                return res.json();
            })
            .then(data => {
                if (data && data.status === "ok") {
                    const count = data.count;
                    if (count > 0) {
                        badge.innerText = count;
                        badge.classList.remove("d-none");
                    } else {
                        badge.classList.add("d-none");
                    }
                }
            })
            .catch(err => console.error("Error polling notifications count:", err));
    };

    // Run immediately on page load
    checkCount();

    // Run every 15 seconds
    const pollInterval = setInterval(checkCount, 15000);
}

/**
 * Dismisses Bootstrap alert notifications automatically
 */
function initAutoDismissAlerts() {
    const alerts = document.querySelectorAll(".alert-dismissible");
    alerts.forEach(alert => {
        setTimeout(() => {
            // Check if alert is still in the DOM
            if (alert && alert.parentNode) {
                // Use Bootstrap's alert dismiss mechanism
                const bsAlert = bootstrap.Alert.getOrCreateInstance(alert);
                if (bsAlert) {
                    bsAlert.close();
                }
            }
        }, 5000); // 5 seconds
    });
}
