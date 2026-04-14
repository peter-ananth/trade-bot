/**
 * Trading Bot Dashboard – Application Logic
 * ==========================================
 * Handles API communication, DOM updates, and UI interactions.
 */

(() => {
    "use strict";

    // ── Config ───────────────────────────────────────────────────────
    const API = "";  // Same origin
    const REFRESH_MS = 5000;

    // ── State ────────────────────────────────────────────────────────
    let currentSide = "BUY";
    let currentType = "MARKET";
    let prevBalance = null;
    let refreshTimer = null;

    // ── DOM refs ─────────────────────────────────────────────────────
    const $ = (sel) => document.querySelector(sel);
    const $$ = (sel) => document.querySelectorAll(sel);

    const dom = {
        statusDot:    $("#status-dot"),
        statusText:   $("#status-text"),
        serverTime:   $("#server-time"),
        walletBal:    $("#wallet-balance"),
        availBal:     $("#available-balance"),
        pnl:          $("#unrealised-pnl"),
        margin:       $("#total-margin"),
        assetsBody:   $("#assets-body"),
        positionsBody:$("#positions-body"),
        ordersBody:   $("#orders-body"),
        orderForm:    $("#order-form"),
        btnBuy:       $("#btn-buy"),
        btnSell:      $("#btn-sell"),
        typeTabs:     $$("#type-tabs .type-tab"),
        inputSymbol:  $("#input-symbol"),
        inputQty:     $("#input-qty"),
        inputPrice:   $("#input-price"),
        inputStop:    $("#input-stop"),
        groupPrice:   $("#group-price"),
        groupStop:    $("#group-stop"),
        submitBtn:    $("#submit-btn"),
        submitText:   $("#submit-text"),
        refreshBtn:   $("#refresh-assets"),
        toastContainer: $("#toast-container"),
    };

    // ── Helpers ──────────────────────────────────────────────────────

    async function api(path, opts = {}) {
        const url = `${API}${path}`;
        try {
            const res = await fetch(url, {
                headers: { "Content-Type": "application/json" },
                ...opts,
            });
            if (!res.ok) {
                const err = await res.json().catch(() => ({ detail: res.statusText }));
                throw new Error(err.detail || `HTTP ${res.status}`);
            }
            return await res.json();
        } catch (e) {
            if (e.message.includes("Failed to fetch") || e.message.includes("NetworkError")) {
                setStatus("error", "Disconnected");
            }
            throw e;
        }
    }

    function setStatus(state, text) {
        dom.statusDot.className = `status-dot ${state}`;
        dom.statusText.textContent = text;
    }

    function toast(message, type = "success") {
        const el = document.createElement("div");
        el.className = `toast ${type}`;
        el.textContent = message;
        dom.toastContainer.appendChild(el);
        setTimeout(() => {
            el.classList.add("removing");
            setTimeout(() => el.remove(), 300);
        }, 4000);
    }

    function fmt(value, decimals = 2) {
        const n = parseFloat(value);
        if (isNaN(n)) return "—";
        return n.toLocaleString("en-US", {
            minimumFractionDigits: decimals,
            maximumFractionDigits: decimals,
        });
    }

    function animateValue(el, newVal) {
        const oldText = el.textContent;
        el.textContent = newVal;
        if (oldText !== "—" && oldText !== newVal) {
            const oldNum = parseFloat(oldText.replace(/,/g, ""));
            const newNum = parseFloat(newVal.replace(/,/g, ""));
            if (!isNaN(oldNum) && !isNaN(newNum)) {
                el.classList.remove("value-up", "value-down");
                void el.offsetWidth; // force reflow
                el.classList.add(newNum >= oldNum ? "value-up" : "value-down");
            }
        }
    }

    // ── Data fetching ────────────────────────────────────────────────

    async function fetchAccount() {
        try {
            const data = await api("/api/account");
            setStatus("connected", "Connected");

            animateValue(dom.walletBal, fmt(data.totalWalletBalance));
            animateValue(dom.availBal, fmt(data.availableBalance));
            animateValue(dom.pnl, fmt(data.totalUnrealizedProfit));
            animateValue(dom.margin, fmt(data.totalInitialMargin));

            // PnL colour
            const pnlVal = parseFloat(data.totalUnrealizedProfit);
            const pnlEl = $("#card-pnl .metric-card__value");
            pnlEl.style.color = pnlVal > 0 ? "var(--green)" : pnlVal < 0 ? "var(--red)" : "";

            // Assets table
            const assets = (data.assets || []).filter(a => parseFloat(a.walletBalance) > 0);
            if (assets.length === 0) {
                dom.assetsBody.innerHTML = `<tr><td colspan="3" class="empty-state">No assets</td></tr>`;
            } else {
                dom.assetsBody.innerHTML = assets.map(a => `
                    <tr>
                        <td style="color:var(--text-primary);font-weight:600">${a.asset}</td>
                        <td>${fmt(a.walletBalance, 4)}</td>
                        <td>${fmt(a.availableBalance, 4)}</td>
                    </tr>
                `).join("");
            }
        } catch (e) {
            console.error("Account fetch failed:", e);
        }
    }

    async function fetchPositions() {
        try {
            const positions = await api("/api/positions");
            if (positions.length === 0) {
                dom.positionsBody.innerHTML = `<tr><td colspan="6" class="empty-state">No open positions</td></tr>`;
                return;
            }
            dom.positionsBody.innerHTML = positions.map(p => {
                const amt = parseFloat(p.positionAmt);
                const side = amt > 0 ? "LONG" : "SHORT";
                const sideClass = amt > 0 ? "cell-buy" : "cell-sell";
                const pnl = parseFloat(p.unRealizedProfit);
                const pnlClass = pnl >= 0 ? "cell-pnl-pos" : "cell-pnl-neg";
                return `
                    <tr>
                        <td style="color:var(--text-primary);font-weight:600">${p.symbol}</td>
                        <td class="${sideClass}">${side}</td>
                        <td>${Math.abs(amt)}</td>
                        <td>${fmt(p.entryPrice, 2)}</td>
                        <td>${fmt(p.markPrice, 2)}</td>
                        <td class="${pnlClass}">${pnl >= 0 ? "+" : ""}${fmt(pnl, 4)}</td>
                    </tr>
                `;
            }).join("");
        } catch (e) {
            console.error("Positions fetch failed:", e);
        }
    }

    async function fetchOrders() {
        try {
            const orders = await api("/api/orders");
            if (orders.length === 0) {
                dom.ordersBody.innerHTML = `<tr><td colspan="8" class="empty-state">No open orders</td></tr>`;
                return;
            }
            dom.ordersBody.innerHTML = orders.map(o => {
                const sideClass = o.side === "BUY" ? "cell-buy" : "cell-sell";
                return `
                    <tr>
                        <td style="color:var(--text-primary)">${o.orderId}</td>
                        <td style="color:var(--text-primary);font-weight:600">${o.symbol}</td>
                        <td class="${sideClass}">${o.side}</td>
                        <td>${o.type}</td>
                        <td>${o.origQty}</td>
                        <td>${o.price !== "0" ? fmt(o.price, 2) : "—"}</td>
                        <td style="color:var(--amber)">${o.status}</td>
                        <td>
                            <button class="cancel-btn" data-symbol="${o.symbol}" data-id="${o.orderId}">
                                Cancel
                            </button>
                        </td>
                    </tr>
                `;
            }).join("");

            // Attach cancel handlers
            dom.ordersBody.querySelectorAll(".cancel-btn").forEach(btn => {
                btn.addEventListener("click", () => cancelOrder(btn.dataset.symbol, btn.dataset.id));
            });
        } catch (e) {
            console.error("Orders fetch failed:", e);
        }
    }

    async function fetchServerTime() {
        try {
            const data = await api("/api/server-time");
            const d = new Date(data.serverTime);
            dom.serverTime.textContent = d.toLocaleTimeString("en-GB");
        } catch (_) {}
    }

    async function refreshAll() {
        await Promise.all([fetchAccount(), fetchPositions(), fetchOrders(), fetchServerTime()]);
    }

    // ── Order placement ──────────────────────────────────────────────

    async function submitOrder(e) {
        e.preventDefault();

        const payload = {
            symbol: dom.inputSymbol.value.trim().toUpperCase(),
            side: currentSide,
            type: currentType,
            quantity: dom.inputQty.value.trim(),
        };

        if (currentType === "LIMIT") {
            payload.price = dom.inputPrice.value.trim();
            if (!payload.price) {
                toast("Price is required for LIMIT orders", "error");
                return;
            }
        }

        if (currentType === "STOP_MARKET") {
            payload.stop_price = dom.inputStop.value.trim();
            if (!payload.stop_price) {
                toast("Stop price is required for STOP_MARKET orders", "error");
                return;
            }
        }

        dom.submitBtn.classList.add("loading");
        dom.submitBtn.disabled = true;

        try {
            const res = await api("/api/order", {
                method: "POST",
                body: JSON.stringify(payload),
            });
            toast(`✓ Order placed – ${res.side} ${res.symbol} (ID: ${res.orderId})`, "success");
            await refreshAll();
        } catch (e) {
            toast(`✗ ${e.message}`, "error");
        } finally {
            dom.submitBtn.classList.remove("loading");
            dom.submitBtn.disabled = false;
        }
    }

    async function cancelOrder(symbol, orderId) {
        try {
            await api(`/api/order?symbol=${symbol}&order_id=${orderId}`, { method: "DELETE" });
            toast(`✓ Order ${orderId} cancelled`, "success");
            await fetchOrders();
        } catch (e) {
            toast(`✗ Cancel failed: ${e.message}`, "error");
        }
    }

    // ── UI interactions ──────────────────────────────────────────────

    function setSide(side) {
        currentSide = side;
        dom.btnBuy.classList.toggle("active", side === "BUY");
        dom.btnSell.classList.toggle("active", side === "SELL");
        updateSubmitBtn();
    }

    function setType(type) {
        currentType = type;
        dom.typeTabs.forEach(t => t.classList.toggle("active", t.dataset.type === type));
        dom.groupPrice.style.display = type === "LIMIT" ? "" : "none";
        dom.groupStop.style.display = type === "STOP_MARKET" ? "" : "none";
        updateSubmitBtn();
    }

    function updateSubmitBtn() {
        const isBuy = currentSide === "BUY";
        dom.submitBtn.className = `submit-btn ${isBuy ? "buy" : "sell"}`;
        dom.submitText.textContent = `Place ${isBuy ? "Buy" : "Sell"} Order`;
    }

    // ── Init ─────────────────────────────────────────────────────────

    function init() {
        // Side buttons
        dom.btnBuy.addEventListener("click", () => setSide("BUY"));
        dom.btnSell.addEventListener("click", () => setSide("SELL"));

        // Type tabs
        dom.typeTabs.forEach(tab => {
            tab.addEventListener("click", () => setType(tab.dataset.type));
        });

        // Form submit
        dom.orderForm.addEventListener("submit", submitOrder);

        // Manual refresh
        dom.refreshBtn.addEventListener("click", () => {
            dom.refreshBtn.classList.add("spinning");
            refreshAll().finally(() => {
                setTimeout(() => dom.refreshBtn.classList.remove("spinning"), 800);
            });
        });

        // Initial state
        updateSubmitBtn();

        // Initial fetch
        refreshAll();

        // Auto-refresh
        refreshTimer = setInterval(refreshAll, REFRESH_MS);
    }

    // Start when DOM is ready
    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", init);
    } else {
        init();
    }
})();
