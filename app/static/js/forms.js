/**
 * Informational live previews for delivery earnings and payment payable balances.
 * IMPORTANT: All displayed values are informational previews only.
 * The Python Flask backend always recalculates and validates authoritatively using Decimal.
 */

document.addEventListener("DOMContentLoaded", () => {
  // Delivery form rate lookup & informational earnings preview
  const delPartner = document.getElementById("deliveryPartnerSelect");
  const delDate = document.getElementById("deliveryDateInput");
  const delQty = document.getElementById("deliveryQtyInput");
  const ratePreview = document.getElementById("ratePreviewText");
  const earningsPreview = document.getElementById("earningsPreviewText");

  let activeRate = 0;

  async function refreshDeliveryPreview() {
    if (!delPartner || !delPartner.value) return;
    const dt = delDate && delDate.value ? delDate.value : "";
    try {
      const res = await fetch(`/api/partner/${encodeURIComponent(delPartner.value)}/rate?date=${encodeURIComponent(dt)}`);
      if (!res.ok) return;
      const data = await res.json();
      activeRate = Number(data.rate || 0);
      if (ratePreview) ratePreview.textContent = `₹${activeRate.toFixed(2)} per delivery`;
      updateEarningsEstimate();
    } catch (_e) {
      // Non-fatal informational preview error
    }
  }

  function updateEarningsEstimate() {
    if (!earningsPreview || !delQty) return;
    const qty = parseInt(delQty.value || "0", 10);
    if (isNaN(qty) || qty <= 0 || activeRate < 0) {
      earningsPreview.textContent = "₹0.00";
      return;
    }
    const est = qty * activeRate;
    earningsPreview.textContent = `₹${est.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })} (backend verifies)`;
  }

  if (delPartner) {
    delPartner.addEventListener("change", refreshDeliveryPreview);
    if (delDate) delDate.addEventListener("change", refreshDeliveryPreview);
    if (delQty) delQty.addEventListener("input", updateEarningsEstimate);
    if (delPartner.value) refreshDeliveryPreview();
  }

  // Payment form authoritative payable balance lookup
  const payPartner = document.getElementById("paymentPartnerSelect");
  const balanceBanner = document.getElementById("livePayableBalance");
  const payAmountInput = document.getElementById("paymentAmountInput");

  async function refreshPaymentBalance() {
    if (!payPartner || !payPartner.value || !balanceBanner) return;
    balanceBanner.textContent = "Checking authoritative ledger balance...";
    try {
      const res = await fetch(`/api/partner/${encodeURIComponent(payPartner.value)}/balance`);
      if (!res.ok) throw new Error();
      const data = await res.json();
      balanceBanner.textContent = `Available Payable Balance: ${data.payable_balance_formatted}`;
      if (payAmountInput) {
        payAmountInput.max = Number(data.payable_balance) > 0 ? data.payable_balance : "";
      }
    } catch (_e) {
      balanceBanner.textContent = "Could not load balance. Server still validates on submit.";
    }
  }

  if (payPartner) {
    payPartner.addEventListener("change", refreshPaymentBalance);
    if (payPartner.value) refreshPaymentBalance();
  }
});
