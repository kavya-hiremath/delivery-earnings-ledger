/**
 * General interactive helpers:
 * - Mobile sidebar drawer toggle
 * - Show / hide password button
 * - Submit button double-click prevention on financial forms
 * - Confirmation prompts on state-changing buttons
 */

document.addEventListener("DOMContentLoaded", () => {
  // Mobile sidebar drawer
  const toggleBtn = document.getElementById("sidebarToggle");
  const sidebar = document.getElementById("appSidebar");
  const backdrop = document.getElementById("sidebarBackdrop");
  if (toggleBtn && sidebar && backdrop) {
    const closeSidebar = () => {
      sidebar.classList.remove("open");
      backdrop.classList.remove("open");
    };
    toggleBtn.addEventListener("click", () => {
      sidebar.classList.toggle("open");
      backdrop.classList.toggle("open");
    });
    backdrop.addEventListener("click", closeSidebar);
  }

  // Show/hide password toggles
  document.querySelectorAll("[data-toggle-password]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const targetId = btn.getAttribute("data-toggle-password");
      const input = document.getElementById(targetId);
      if (!input) return;
      const isHidden = input.type === "password";
      input.type = isHidden ? "text" : "password";
      btn.textContent = isHidden ? "Hide" : "Show";
      btn.setAttribute("aria-label", isHidden ? "Hide password" : "Show password");
    });
  });

  // Prevent accidental double submissions on POST forms
  document.querySelectorAll("form[data-lock-submit]").forEach((form) => {
    form.addEventListener("submit", () => {
      const submitBtn = form.querySelector('button[type="submit"]');
      if (submitBtn && !submitBtn.disabled) {
        submitBtn.dataset.originalText = submitBtn.textContent;
        submitBtn.disabled = true;
        submitBtn.textContent = "Processing...";
      }
    });
  });

  // Accessible confirmation dialogs for destructive / reversal actions
  document.querySelectorAll("[data-confirm]").forEach((el) => {
    const eventType = el.tagName === "FORM" ? "submit" : "click";
    el.addEventListener(eventType, (ev) => {
      const msg = el.getAttribute("data-confirm");
      if (msg && !window.confirm(msg)) {
        ev.preventDefault();
      }
    });
  });
});
