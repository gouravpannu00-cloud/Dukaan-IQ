/* Interactive, user-scoped dashboard backed by /api/dashboard. */
(function () {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const state = { page: 1, sort: "date", direction: "desc", transactionQuery: "", timer: null };
  const chartColors = ["#3b82f6", "#34d399", "#fbbf24", "#a855f7", "#ef4444", "#06b6d4", "#ec4899", "#64748b"];
  const esc = (value) => String(value == null ? "" : value).replace(/[&<>"']/g, (char) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[char]));
  const amount = (value) => inr2(value);

  function dateString(value) {
    const year = value.getFullYear();
    const month = String(value.getMonth() + 1).padStart(2, "0");
    const day = String(value.getDate()).padStart(2, "0");
    return `${year}-${month}-${day}`;
  }

  function selectedDates() {
    const preset = $("rangePreset").value;
    const today = new Date();
    let start = "";
    let end = "";
    if (preset === "today") start = end = dateString(today);
    if (preset === "7" || preset === "30") {
      const firstDay = new Date(today);
      firstDay.setDate(today.getDate() - Number(preset) + 1);
      start = dateString(firstDay);
      end = dateString(today);
    }
    if (preset === "this-month") {
      start = dateString(new Date(today.getFullYear(), today.getMonth(), 1));
      end = dateString(today);
    }
    if (preset === "last-month") {
      start = dateString(new Date(today.getFullYear(), today.getMonth() - 1, 1));
      end = dateString(new Date(today.getFullYear(), today.getMonth(), 0));
    }
    if (preset === "this-year") {
      start = `${today.getFullYear()}-01-01`;
      end = dateString(today);
    }
    if (preset === "custom") {
      start = $("fStart").value;
      end = $("fEnd").value;
    }
    return { start, end, category: $("fCategory").value };
  }

  function filterQuery(extra) {
    return qs(Object.assign({}, selectedDates(), extra || {}));
  }

  function setError(message) {
    const box = $("dashError");
    box.textContent = message || "";
    box.className = message ? "alert error" : "";
  }

  function showChartEmpty(id, isEmpty) {
    const canvas = $(id);
    const frame = canvas.parentElement;
    let message = frame.querySelector(".chart-empty");
    if (!message) {
      message = document.createElement("p");
      message.className = "chart-empty";
      message.textContent = "No matching business data for this period.";
      frame.appendChild(message);
    }
    message.hidden = !isEmpty;
    canvas.hidden = isEmpty;
    if (isEmpty && window.charts[id]) {
      window.charts[id].destroy();
      delete window.charts[id];
    }
    return !isEmpty;
  }

  function drawChart(id, config, values) {
    const hasValues = values.some((value) => Number(value) !== 0);
    if (showChartEmpty(id, !hasValues)) makeChart(id, config);
  }

  function renderKpis(kpis) {
    const definitions = [
      ["↗", "Total revenue", amount(kpis.total_revenue), kpis.revenue_growth_pct],
      ["◈", "Total profit", amount(kpis.total_profit), kpis.profit_growth_pct],
      ["▤", "Total expenses", amount(kpis.total_expenses)],
      ["◆", "Net profit", amount(kpis.net_profit), kpis.net_profit_growth_pct],
      ["▣", "Total orders", Number(kpis.total_orders || 0).toLocaleString("en-IN")],
      ["◎", "Total customers", Number(kpis.total_customers || 0).toLocaleString("en-IN")],
      ["▦", "Total products", Number(kpis.total_products || 0).toLocaleString("en-IN")],
      ["◉", "Average order value", amount(kpis.avg_order_value)],
      ["％", "Net profit margin", `${Number(kpis.profit_margin || 0).toFixed(2)}%`],
    ];
    $("kpiGrid").innerHTML = definitions.map(([icon, label, value, growth]) => {
      const delta = growth == null ? "" : `<small class="delta ${growth > 0 ? "up" : growth < 0 ? "down" : "flat"}">${growth > 0 ? "▲" : growth < 0 ? "▼" : "●"} ${Math.abs(Number(growth)).toFixed(1)}% vs previous period</small>`;
      return `<article class="card kpi"><span class="kpi-icon" aria-hidden="true">${icon}</span><div class="label">${label}</div><div class="value">${value}</div>${delta}</article>`;
    }).join("");
  }

  function chartOptions(currency, legend) {
    return {
      responsive: true,
      maintainAspectRatio: false,
      interaction: { mode: "index", intersect: false },
      plugins: {
        legend: { display: legend !== false, position: "bottom", labels: { usePointStyle: true, padding: 18 } },
        tooltip: { callbacks: { label: (context) => {
          const parsed = context.parsed;
          const value = typeof parsed === "number"
            ? parsed
            : context.chart.options.indexAxis === "y" ? parsed.x : parsed.y;
          return ` ${context.dataset.label}: ${currency ? amount(value) : value}`;
        } } },
      },
      scales: { y: { beginAtZero: true, ticks: { callback: (value) => currency ? inr(value) : value } } },
    };
  }

  function mergeMonthly(primary, secondary, key) {
    const byMonth = new Map();
    primary.forEach((row) => byMonth.set(row.month, Object.assign({}, byMonth.get(row.month), row)));
    secondary.forEach((row) => byMonth.set(row.month, Object.assign({}, byMonth.get(row.month), row)));
    return Array.from(byMonth.values()).sort((a, b) => a.month.localeCompare(b.month))
      .map((row) => ({ month: row.month, value: Number(row[key] || 0) }));
  }

  function renderCharts(data) {
    const trend = data.monthly_trend || [];
    drawChart("revenueChart", {
      type: "line",
      data: { labels: trend.map((row) => row.month), datasets: [
        { label: "Revenue", data: trend.map((row) => row.revenue), borderColor: "#3b82f6", backgroundColor: "#3b82f633", fill: true, tension: 0.35 },
      ] },
      options: chartOptions(true, false),
    }, trend.map((row) => row.revenue));

    drawChart("profitChart", {
      type: "line",
      data: { labels: trend.map((row) => row.month), datasets: [
        { label: "Gross profit", data: trend.map((row) => row.profit), borderColor: "#34d399", backgroundColor: "#34d39922", fill: true, tension: 0.35 },
      ] },
      options: chartOptions(true, false),
    }, trend.map((row) => row.profit));

    const expenseMonths = mergeMonthly(trend, data.expenses_by_month || [], "expenses");
    drawChart("expenseChart", {
      type: "bar",
      data: { labels: expenseMonths.map((row) => row.month), datasets: [
        { label: "Revenue", data: expenseMonths.map((row) => Number((trend.find((item) => item.month === row.month) || {}).revenue || 0)), backgroundColor: "#3b82f6", borderRadius: 5 },
        { label: "Expenses", data: expenseMonths.map((row) => Number((data.expenses_by_month || []).find((item) => item.month === row.month)?.expenses || 0)), backgroundColor: "#f59e0b", borderRadius: 5 },
      ] },
      options: chartOptions(true),
    }, expenseMonths.flatMap((row) => [
      Number((trend.find((item) => item.month === row.month) || {}).revenue || 0),
      Number((data.expenses_by_month || []).find((item) => item.month === row.month)?.expenses || 0),
    ]));

    const categories = data.revenue_by_category || [];
    const doughnutOpts = chartOptions(true);
    delete doughnutOpts.scales;
    drawChart("categoryChart", {
      type: "doughnut",
      data: { labels: categories.map((row) => row.category), datasets: [
        { data: categories.map((row) => row.revenue), backgroundColor: chartColors, borderColor: "rgba(10,18,38,.85)", borderWidth: 3 },
      ] },
      options: doughnutOpts,
    }, categories.map((row) => row.revenue));

    const products = data.top_products || [];
    const productOpts = chartOptions(true, false);
    productOpts.indexAxis = "y";
    drawChart("productsChart", {
      type: "bar",
      data: { labels: products.map((row) => row.product), datasets: [
        { label: "Revenue", data: products.map((row) => row.revenue), backgroundColor: "#3b82f6", borderRadius: 5 },
      ] },
      options: productOpts,
    }, products.map((row) => row.revenue));

    const growth = data.customer_growth || [];
    drawChart("customerChart", {
      type: "line",
      data: { labels: growth.map((row) => row.month), datasets: [
        { label: "New customers", data: growth.map((row) => row.customers), borderColor: "#a855f7", backgroundColor: "#a855f733", fill: true, tension: 0.3 },
      ] },
      options: chartOptions(false, false),
    }, growth.map((row) => row.customers));

    const orders = data.order_performance || [];
    drawChart("orderChart", {
      type: "bar",
      data: { labels: orders.map((row) => row.month), datasets: [
        { label: "Completed", data: orders.map((row) => row.completed), backgroundColor: "#34d399", borderRadius: 4 },
        { label: "Other status", data: orders.map((row) => row.other), backgroundColor: "#64748b", borderRadius: 4 },
      ] },
      options: chartOptions(false),
    }, orders.map((row) => row.orders));

    const inventory = data.inventory_overview || [];
    const inventoryOptions = chartOptions(false);
    delete inventoryOptions.scales;
    drawChart("inventoryChart", {
      type: "doughnut",
      data: { labels: inventory.map((row) => row.status), datasets: [
        { data: inventory.map((row) => row.products), backgroundColor: ["#34d399", "#fbbf24", "#ef4444"], borderColor: "rgba(10,18,38,.85)", borderWidth: 3 },
      ] },
      options: inventoryOptions,
    }, inventory.map((row) => row.products));
  }

  function renderInsights(insights) {
    $("insightsList").innerHTML = insights.length
      ? insights.map((insight) => `<li><div class="ilabel">${esc(insight.label)}</div><div class="ivalue">${esc(insight.value)}</div></li>`).join("")
      : '<li class="empty-note">Add sales and products to see insights based on your business data.</li>';
  }

  async function loadDashboard() {
    $("dashLoading").hidden = false;
    setError("");
    try {
      const data = await api("/api/dashboard" + filterQuery());
      renderKpis(data.kpis);
      renderCharts(data);
      renderInsights(data.insights || []);
    } catch (error) {
      setError(error.message || "Dashboard data could not be loaded.");
    } finally {
      $("dashLoading").hidden = true;
    }
  }

  function renderTransactions(result) {
    $("transactionBody").innerHTML = result.rows.length ? result.rows.map((row) => `
      <tr>
        <td>#${esc(row.order_id)}</td><td>${esc(row.customer)}</td><td>${esc(row.product)}</td>
        <td class="num">${Number(row.quantity).toLocaleString("en-IN")}</td>
        <td class="num">${amount(row.amount)}</td><td>${esc(row.order_date)}</td>
        <td><span class="badge green">${esc(row.order_status)} · ${esc(row.payment_mode)}</span></td>
        <td><button class="btn ghost small view-order" type="button" data-order="${esc(row.order_id)}">View</button></td>
      </tr>`).join("") : '<tr><td colspan="8" class="empty-note">No transactions match these filters.</td></tr>';
    $("transactionSummary").textContent = `${result.total} order${result.total === 1 ? "" : "s"}`;
    $("pageNumber").textContent = `Page ${result.page} of ${Math.max(result.pages, 1)}`;
    $("previousPage").disabled = result.page <= 1;
    $("nextPage").disabled = result.page >= result.pages;
  }

  async function loadTransactions() {
    const params = Object.assign({}, selectedDates(), {
      page: state.page, per_page: 10, q: state.transactionQuery,
      sort: state.sort, direction: state.direction,
    });
    try {
      renderTransactions(await api("/api/dashboard/transactions" + qs(params)));
    } catch (error) {
      $("transactionBody").innerHTML = `<tr><td colspan="8" class="empty-note">${esc(error.message)}</td></tr>`;
    }
  }

  async function showOrder(orderId) {
    const dialog = $("orderDetailsDialog");
    const content = $("orderDetailsContent");
    content.textContent = "Loading order details…";
    dialog.showModal();
    try {
      const result = await api(`/api/dashboard/orders/${encodeURIComponent(orderId)}`);
      content.innerHTML = `<p><strong>Order #${esc(result.order.order_id)}</strong> · ${esc(result.order.customer)} · ${esc(result.order.order_date)}</p>
        <div class="table-wrap"><table><thead><tr><th>Product</th><th>Qty</th><th>Unit price</th><th>Line total</th></tr></thead>
        <tbody>${result.items.map((row) => `<tr><td>${esc(row.product)}</td><td>${esc(row.quantity)}</td><td>${amount(row.selling_price)}</td><td>${amount(row.amount)}</td></tr>`).join("")}</tbody></table></div>
        <p class="order-total">Order total: <strong>${amount(result.total)}</strong></p>`;
    } catch (error) {
      content.textContent = error.message || "Order details could not be loaded.";
    }
  }

  async function loadNotifications() {
    const list = $("notificationList");
    try {
      const result = await api("/api/inventory");
      const alerts = result.rows.filter((row) => row.status !== "In Stock");
      $("notificationCount").textContent = String(alerts.length);
      list.innerHTML = alerts.length
        ? alerts.slice(0, 8).map((row) => `<li><strong>${esc(row.product_name)}</strong><span>${esc(row.status)} · ${esc(row.stock_qty)} left</span></li>`).join("")
        : "<li>All tracked products are above their minimum stock levels.</li>";
    } catch (error) {
      list.textContent = error.message || "Inventory alerts could not be loaded.";
    }
  }

  async function searchBusiness(query) {
    const results = $("globalSearchResults");
    if (query.trim().length < 2) {
      results.hidden = true;
      return;
    }
    try {
      const data = await api("/api/dashboard/search" + qs({ q: query.trim() }));
      results.innerHTML = data.rows.length ? data.rows.map((row) => {
        const content = `<strong>${esc(row.title)}</strong><span>${esc(row.detail)}</span>`;
        if (row.kind === "order") {
          return `<button type="button" class="search-result" data-order="${esc(row.id)}">${content}</button>`;
        }
        const target = row.kind === "product" ? "/products" : "/customers";
        return `<a class="search-result" href="${target}">${content}</a>`;
      }).join("") : '<p class="empty-note">No matching products, customers or orders.</p>';
      results.hidden = false;
    } catch (error) {
      results.textContent = error.message || "Search failed.";
      results.hidden = false;
    }
  }

  async function initialize() {
    try {
      const meta = await api("/api/meta");
      meta.categories.forEach((category) => {
        const option = document.createElement("option");
        option.value = category.category_id;
        option.textContent = category.category_name;
        $("fCategory").appendChild(option);
      });
      $("fStart").value = meta.date_min || "";
      $("fEnd").value = meta.date_max || "";
      loadDashboard();
      loadTransactions();
      loadNotifications();
    } catch (error) {
      setError(error.message || "Dashboard could not be initialized.");
    }
  }

  $("rangePreset").addEventListener("change", () => {
    const isCustom = $("rangePreset").value === "custom";
    document.querySelectorAll(".custom-date-field").forEach((field) => { field.hidden = !isCustom; });
    if (!isCustom) {
      state.page = 1;
      loadDashboard();
      loadTransactions();
    }
  });
  $("applyFilters").addEventListener("click", () => {
    if ($("rangePreset").value === "custom" && $("fStart").value && $("fEnd").value
        && $("fStart").value > $("fEnd").value) {
      setError("The start date must be on or before the end date.");
      return;
    }
    state.page = 1;
    loadDashboard();
    loadTransactions();
  });
  $("fCategory").addEventListener("change", () => {
    state.page = 1;
    loadDashboard();
    loadTransactions();
  });
  $("transactionSearch").addEventListener("input", (event) => {
    state.transactionQuery = event.target.value.trim();
    state.page = 1;
    clearTimeout(state.timer);
    state.timer = setTimeout(loadTransactions, 250);
  });
  document.querySelectorAll(".sort-button").forEach((button) => button.addEventListener("click", () => {
    const nextSort = button.dataset.sort;
    state.direction = state.sort === nextSort && state.direction === "desc" ? "asc" : "desc";
    state.sort = nextSort;
    loadTransactions();
  }));
  $("previousPage").addEventListener("click", () => { state.page = Math.max(1, state.page - 1); loadTransactions(); });
  $("nextPage").addEventListener("click", () => { state.page += 1; loadTransactions(); });
  $("transactionBody").addEventListener("click", (event) => {
    const button = event.target.closest(".view-order");
    if (button) showOrder(button.dataset.order);
  });
  $("closeOrderDialog").addEventListener("click", () => $("orderDetailsDialog").close());

  $("profileToggle").addEventListener("click", () => {
    const dropdown = $("profileDropdown");
    dropdown.hidden = !dropdown.hidden;
    $("profileToggle").setAttribute("aria-expanded", String(!dropdown.hidden));
  });
  $("notificationToggle").addEventListener("click", () => {
    const panel = $("notificationPanel");
    panel.hidden = !panel.hidden;
    $("notificationToggle").setAttribute("aria-expanded", String(!panel.hidden));
  });
  $("globalSearch").addEventListener("input", (event) => {
    clearTimeout(state.timer);
    state.timer = setTimeout(() => searchBusiness(event.target.value), 250);
  });
  $("globalSearchResults").addEventListener("click", (event) => {
    const result = event.target.closest(".search-result");
    if (result) showOrder(result.dataset.order);
  });
  document.addEventListener("click", (event) => {
    if (!event.target.closest(".profile-menu")) {
      $("profileDropdown").hidden = true;
      $("profileToggle").setAttribute("aria-expanded", "false");
    }
    if (!event.target.closest(".notification-wrap")) {
      $("notificationPanel").hidden = true;
      $("notificationToggle").setAttribute("aria-expanded", "false");
    }
    if (!event.target.closest(".global-search-wrap")) $("globalSearchResults").hidden = true;
  });

  initialize();
})();
