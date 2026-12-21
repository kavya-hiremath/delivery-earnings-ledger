/**
 * Chart.js loader pulling real aggregated metrics from protected Flask API routes.
 * Zero hardcoded dataset numbers are used anywhere.
 */

document.addEventListener("DOMContentLoaded", async () => {
  if (typeof Chart === "undefined") return;

  const dailyCanvas = document.getElementById("dailyDeliveriesChart");
  const monthlyCanvas = document.getElementById("monthlyOverviewChart");
  const scope = document.body.getAttribute("data-scope") || "all";

  if (dailyCanvas) {
    try {
      const res = await fetch(`/api/charts/daily-deliveries?days=14&scope=${encodeURIComponent(scope)}`);
      if (!res.ok) throw new Error("Chart data unavailable");
      const data = await res.json();
      new Chart(dailyCanvas, {
        type: "bar",
        data: {
          labels: data.labels,
          datasets: [{
            label: "Approved Deliveries",
            data: data.values,
            backgroundColor: "#1D4ED8",
            borderRadius: 4,
            maxBarThickness: 28,
          }],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { display: false } },
          scales: {
            y: { beginAtZero: true, ticks: { precision: 0 }, grid: { color: "#EEF2F6" } },
            x: { grid: { display: false } },
          },
        },
      });
    } catch (_err) {
      dailyCanvas.parentElement.innerHTML =
        '<p class="text-muted small mb-0 py-4 text-center">Daily chart could not be loaded right now.</p>';
    }
  }

  if (monthlyCanvas) {
    try {
      const res = await fetch(`/api/charts/monthly-overview?scope=${encodeURIComponent(scope)}`);
      if (!res.ok) throw new Error("Monthly chart data unavailable");
      const data = await res.json();
      new Chart(monthlyCanvas, {
        type: "bar",
        data: {
          labels: data.labels,
          datasets: [
            {
              label: "Delivery Earnings (₹)",
              data: data.earnings,
              backgroundColor: "#0F1F3D",
              borderRadius: 4,
              maxBarThickness: 28,
            },
            {
              label: "Payments Recorded (₹)",
              data: data.payments,
              backgroundColor: "#1D4ED8",
              borderRadius: 4,
              maxBarThickness: 28,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { position: "bottom" } },
          scales: {
            y: {
              beginAtZero: true,
              grid: { color: "#EEF2F6" },
              ticks: { callback: (v) => "₹" + Number(v).toLocaleString("en-IN") },
            },
            x: { grid: { display: false } },
          },
        },
      });
    } catch (_err) {
      monthlyCanvas.parentElement.innerHTML =
        '<p class="text-muted small mb-0 py-4 text-center">Monthly overview chart could not be loaded right now.</p>';
    }
  }
});
