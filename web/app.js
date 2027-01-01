const $ = (s) => document.querySelector(s),
  content = $("#content"),
  modal = $("dialog");
const paths = {
  Overview: "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
  Orders: "M4 7h16l1 14H3z M9 10V6a3 3 0 0 1 6 0v4",
  Inventory: "M3 7l9-5 9 5v10l-9 5-9-5z M3 7l9 5 9-5 M12 12v10 M7.5 4.5l9 5",
  Customers:
    "M15 21v-2a6 5 0 0 0-12 0v2 M13 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0 M17 4q7 3 0 7 M18 15q4 1 4 6",
  Payments: "M3 5h18v14H3z M3 10h18 M7 15h3",
  Services: "M3 3h18v7H3z M3 14h18v7H3z M7 6h1 M7 17h1",
  Notifications: "M3 18q3-4 3-9a6 6 0 1 1 12 0q0 5 3 9z M10 21h4",
  plus: "M5 12h14 M12 5v14",
  cash: "M12 2v20 M17 6H10a3 3 0 0 0 0 6h4a3 3 0 0 1 0 6H7",
  arrow: "M4 12h16 M14 6l6 6-6 6",
  close: "M6 6l12 12M18 6L6 18",
};
const icon = (k) =>
  `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="${paths[k]}"/></svg>`;
const money = (n) =>
  (n / 100).toLocaleString("en-US", {
    style: "currency",
    currency: "USD",
    minimumFractionDigits: n % 100 ? 2 : 0,
  });
const date = (t) =>
  new Date(t * 1000).toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
  });
const colors = ["#6957e9", "#178bd4", "#0ba787", "#df8b32"];
let data = {},
  days = 14,
  page,
  query = "",
  epoch = 0;
const pages = Object.keys(paths).slice(0, 7);
$("nav").innerHTML = pages
  .map(
    (k, i) =>
      (i === 0
        ? "<small>COMMERCE</small>"
        : i === 5
          ? "<small>OPERATIONS</small>"
          : "") + `<button onclick="go('${k}')">${icon(k)}${k}</button>`,
  )
  .join("");
$("#menu").onclick = () => $("aside").classList.toggle("open");
$("#bell").innerHTML = icon("Notifications");
$("#bell").onclick = () => go("Notifications");
$("#health").onclick = () => go("Services");
function go(k) {
  $("aside").classList.remove("open");
  if (location.hash === "#" + k) load();
  else location.hash = k;
}
const monitorOrigin = (port) => `${location.protocol}//${location.hostname}:${port}`;
let jaeger = monitorOrigin(16686), kibana = monitorOrigin(5601);
const checkoutTraces = new Map();
function external(url, title) {
  return `<a class="link" target="_blank" rel="noopener" href="${url}">${title} ↗</a>`;
}
async function api(path, body) {
  const response = await fetch(
    "/api/" + path,
    body
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        }
      : {},
  );
  if (!response.headers.get("content-type")?.includes("json"))
    throw Error("Gateway unavailable");
  const result = await response.json();
  if (!response.ok) throw Error(result.error || "Request failed");
  if (path === "health") {
    jaeger = monitorOrigin(Number(response.headers.get("X-Jaeger-Port") || 16686));
    kibana = monitorOrigin(Number(response.headers.get("X-Kibana-Port") || 5601));
  }
  const tid = response.headers.get("X-Trace-ID");
  if (path === "orders" && body && /^[a-f0-9]{32}$/.test(tid))
    checkoutTraces.set(result.id, tid);
  return result;
}
async function load() {
  const id = ++epoch;
  page = pages.find((k) => k === location.hash.slice(1)) || "Overview";
  $("#page").textContent = page;
  document
    .querySelectorAll("nav button")
    .forEach((b) => b.classList.toggle("active", b.textContent === page));
  query = "";
  if (page === "Services") {
    data.health = [];
    render();
    await mountArchitecture(id);
    return;
  }
  try {
    const services = await api("health");
    if (epoch !== id) return;
    data.health = services;
    const ok = services.every((s) => s.ok);
    $("#health").innerHTML =
      `<i style="color:${ok ? colors[2] : colors[3]}"></i>${ok ? "All APIs online" : "Service disruption"}`;
    const names = [
      "orders",
      "customers",
      "catalog",
      "inventory",
      ...({
        Inventory: ["recommendations"],
        Payments: ["payments"],
        Notifications: ["notifications"],
      }[page] || []),
    ];
    const values = await Promise.all(names.map((name) => api(name)));
    if (epoch !== id) return;
    names.forEach((k, i) => (data[k] = values[i]));
    render();
  } catch (e) {
    if (id === epoch) {
      content.innerHTML =
        '<h2>Unable to load this page</h2><p class="error"></p><button onclick="load()">Retry</button>';
      $(".error").textContent = e.message;
    }
  }
}
const product = (id) => data.catalog.find((p) => p.id === id),
  customer = (id) => data.customers.find((c) => c.id === id);
const stock = (id) => data.inventory.find((s) => s.id === id).qty;
function person(c) {
  const color = colors[c.id % 4];
  return `<div class="person"><b style="color:${color};background:${color}18">${c.name
    .split(" ")
    .map((n) => n[0])
    .join("")}</b>${c.name}</div>`;
}
const badge = (s) => `<span class="badge ${s}"><i></i>${s}</span>`;
function table(head, lines) {
  return `<div class="table"><table><thead><tr>${head
    .split("|")
    .map((h) => "<th>" + h + "</th>")
    .join(
      "",
    )}</tr></thead><tbody>${lines.join("") || '<tr><td colspan="8">No results</td></tr>'}</tbody></table></div>`;
}
function row(cells, action = "") {
  return `<tr ${action ? 'class="click" onclick="' + action + '"' : ""}>${cells.map((c) => "<td>" + c + "</td>").join("")}</tr>`;
}
function orderTable(list) {
  return table(
    "Order ID|Customer|Product|Date|Status|Total",
    list.map((o) =>
      row(
        [
          `<button class="link">#${o.id}</button>`,
          person(customer(o.customer)),
          product(o.product).name,
          date(o.created),
          badge(o.status),
          "<strong>" + money(o.total) + "</strong>",
        ],
        `detail(${o.id})`,
      ),
    ),
  );
}
function curve(values, w, h, max) {
  let x = 0,
    y = h - (values[0] / max) * h,
    d = "M0 " + y;
  values.slice(1).forEach((v, i) => {
    const a = (w * (i + 1)) / (values.length - 1),
      b = h - (v / max) * h,
      m = (x + a) / 2;
    d += ` C${m} ${y} ${m} ${b} ${a} ${b}`;
    x = a;
    y = b;
  });
  return d;
}
function plot(values, w, h, max, color, id) {
  const d = curve(values, w, h, max);
  return `<defs><linearGradient id="g${id}" x2="0" y2="1"><stop stop-color="${color}" stop-opacity=".22"/><stop offset="1" stop-color="${color}" stop-opacity=".01"/></linearGradient></defs><path d="${d} L${w} ${h} H0Z" fill="url(#g${id})"/><path d="${d}" stroke="${color}" stroke-width="${id === 4 ? 3 : 2}" fill="none"/>`;
}
function overview() {
  const now = Date.now() / 1000,
    buckets = Array.from({ length: days * 2 }, () => []);
  data.orders.forEach((o) =>
    buckets[days * 2 - 1 - Math.floor((now - o.created) / 86400)]?.push(o),
  );
  const recent = buckets.slice(days).flat(),
    previous = buckets.slice(0, days).flat();
  function stats(list) {
    const revenue = list.reduce((n, o) => n + o.total, 0);
    return [
      revenue,
      list.length,
      Math.round(revenue / (list.length || 1)),
      list.reduce((n, o) => n + o.qty, 0),
    ];
  }
  const cards = [
    "Total revenue",
    "Total orders",
    "Avg. order value",
    "Units sold",
  ]
    .map((label, i) => {
      const v = stats(recent)[i],
        base = stats(previous)[i],
        change = base ? 100 * (v / base - 1) : 0,
        color = colors[i];
      const series = buckets.slice(-7).map((b) => stats(b)[i]);
      return `<div class="card metric"><div class="label"><span class="icon" style="background:${color}15;color:${color}">${icon(["cash", "Orders", "Payments", "Inventory"][i])}</span>${label}</div><div class="value">${i % 2 ? v : money(v)}</div><svg class="spark" viewBox="0 0 100 40">${plot(series, 100, 39, Math.max(...series, 1) * 1.15, color, i)}</svg><small><span class="badge ${change < 0 ? "down" : ""}">${base ? (change < 0 ? "↘ " : "↗ ") + Math.abs(change).toFixed(1) + "%" : "—"}</span> vs prior ${days} days</small></div>`;
    })
    .join("");
  const series = buckets.map((b) => stats(b)[0] / 100),
    max = Math.max(400, Math.ceil(Math.max(...series) / 400) * 400);
  const w = Math.max(
      220,
      Math.round(content.clientWidth * (innerWidth <= 720 ? 0.9 : 0.6)) - 92,
    ),
    h = 166;
  const graph = `<svg class="chart" viewBox="-51 -10 ${w + 63} 211" preserveAspectRatio="none">
 ${[0, 1, 2, 3, 4].map((i) => `<path d="M0 ${(i * h) / 4}h${w}" stroke="#e7eaf2" stroke-dasharray="4 4"/><text x="-10" y="${4 + (i * h) / 4}" text-anchor="end" fill="#78849a" font-size="11">$${max - (i * max) / 4}</text>`).join("")}
 <path d="${curve(series.slice(0, days), w, h, max)}" fill="none" stroke="#b8b4e9" stroke-width="2" stroke-dasharray="5 5"/>
 ${plot(series.slice(days), w, h, max, colors[0], 4)}
 ${series
   .slice(days)
   .map((v, i) => {
     const x = (w * i) / (days - 1),
       t = date(now - (days - i - 1) * 86400);
     return `<circle cx="${x}" cy="${h - (h * v) / max}" r="4" fill="white" stroke="${colors[0]}" stroke-width="2"><title>${t} · $${v}</title></circle>${i % Math.ceil(days / (w < 350 ? 4 : 7)) ? "" : `<text x="${x}" y="192" text-anchor="middle" fill="#78849a" font-size="11">${t}</text>`}`;
   })
   .join("")}</svg>`;
  let start = 0,
    arcs = [];
  const legend = ["Delivered", "Shipped", "Processing"]
    .map((s, i) => {
      const count = recent.filter((o) => o.status === s).length,
        pct = (100 * count) / (recent.length || 1),
        color = colors[[2, 0, 3][i]];
      if (count)
        arcs.push(
          `${color} ${start}% ${start + pct - 0.35}%,white ${start + pct - 0.35}% ${start + pct}%`,
        );
      start += pct;
      return `<div class="row status"><i style="color:${color}"></i>${s}<div class="spacer"></div><strong>${count}</strong><span>${Math.round(pct)}%</span></div>`;
    })
    .join("");
  return `<div class="grid">${cards}</div><div class="split"><div class="card pad"><h2>Revenue overview</h2><div class="legend"><i style="color:${colors[0]}"></i>Current period　<i style="color:#b8b4e9"></i>Previous period</div>${graph}</div><div class="card pad"><h2>Order status</h2><div class="ring" style="background:conic-gradient(${arcs.join(",") || "#eee,#eee"})"><div>${recent.length}<small>Total orders</small></div></div>${legend}</div></div><div class="card"><div class="row pad"><h2>Recent orders</h2><button class="link" onclick="go('Orders')">View all ${icon("arrow")}</button></div>${orderTable(data.orders.slice(0, 6))}</div>`;
}
function renderList() {
  switch (page) {
    case "Orders":
      return orderTable(
        data.orders.filter((o) =>
          [o.id, customer(o.customer).name, product(o.product).name, o.status]
            .join(" ")
            .toLowerCase()
            .includes(query),
        ),
      );
    case "Inventory":
      return table(
        "Product|Category|Price|Available|Action",
        data.catalog.map((p) =>
          row([
            p.name +
              (data.recommendations.includes(p.id)
                ? "<small>Top seller</small>"
                : ""),
            p.category,
            money(p.price),
            badge(stock(p.id) < 10 ? "Processing" : "Delivered").replace(
              stock(p.id) < 10 ? "Processing</" : "Delivered</",
              stock(p.id) + " in stock</",
            ),
            `<button class="link" onclick="create(${p.id})">New order</button>`,
          ]),
        ),
      );
    case "Customers":
      return table(
        "Customer|Email|Orders|Total spent",
        data.customers.map((c) => {
          const orders = data.orders.filter((o) => o.customer === c.id);
          return row([
            person(c),
            c.email,
            orders.length,
            money(orders.reduce((sum, o) => sum + o.total, 0)),
          ]);
        }),
      );
    case "Services":
      return table(
        "Service|Consul instance|Transport|Response time|Status",
        data.health.map((s) =>
          row([
            s.service,
            s.instance || "—",
            "HTTP" +
              (["orders", "shipping", "notifications"].includes(s.service)
                ? " + RabbitMQ"
                : ""),
            s.ok ? s.ms + " ms" : "—",
            badge(s.ok ? "Online" : "Offline"),
          ]),
        ),
      );
    case "Payments":
      return table(
        "Order|Payment method|Amount|Status",
        data.payments.map((p) =>
          row([
            "#" + (data.orders.find((o) => o.ref === p.ref)?.id || "Pending"),
            "Simulated card",
            money(p.total),
            badge("Paid"),
          ]),
        ),
      );
    case "Notifications":
      return table(
        "Order|Message|Channel",
        data.notifications.map((e) =>
          row(["#" + e.id, e.message, "In-app"], `detail(${e.id})`),
        ),
      );
  }
}
function render() {
  let tools =
    page === "Overview"
      ? `<select aria-label="Reporting period" onchange="days=Number(this.value);render()">${[7, 14, 30].map((n) => `<option value="${n}" ${n === days ? "selected" : ""}>Last ${n} days</option>`).join("")}</select>`
      : page === "Orders"
        ? '<input type="search" aria-label="Search orders" placeholder="Search orders…" oninput="query=this.value.toLowerCase();document.querySelector(\'.results\').innerHTML=renderList()">'
        : "";
  tools += ["Overview", "Orders", "Inventory"].includes(page)
    ? `<button class="primary" onclick="create()">${icon("plus")}New order</button>`
    : '<button onclick="load()">Refresh</button>';
  if (page === "Services")
    tools =
      '<span id="monitor-links"></span><button id="refresh-map">Refresh</button>';
  const subtitle = {
    Overview: "Monitor sales, orders and fulfillment across your store.",
    Payments: "Simulated transactions for orders placed in this workspace.",
    Notifications: "Payment confirmations from the order queue.",
    Services:
      "Select a service to explore its dependencies and recent traffic.",
    Inventory: "Stock levels and top sellers by units sold.",
  };
  content.innerHTML =
    `<div class="heading"><div><h1>${page}</h1><p>${subtitle[page] || ""}</p></div><div class="actions">${tools}</div></div>` +
    (page === "Overview"
      ? overview()
      : (page === "Services" ? '<div id="architecture"></div>' : "") +
        `<div class="card results">${renderList()}</div>`);
}
function openModal(title, body) {
  modal.innerHTML = `<div class="row"><h2>${title}</h2><button class="link" aria-label="Close" onclick="modal.close()">${icon("close")}</button></div>${body}<div class="error" role="alert"></div>`;
  modal.showModal();
}
function create(id = 1) {
  // HTTP on a remote IP does not provide crypto.randomUUID.
  const ref = Array.from(crypto.getRandomValues(new Uint8Array(16)),
    byte => byte.toString(16).padStart(2, "0")).join("");
  openModal(
    "New order",
    `<form>
 <label>Customer<select name="customer">${data.customers.map((c) => `<option value="${c.id}">${c.name}</option>`).join("")}</select></label>
 <label>Product<select name="product">${data.catalog.map((p) => `<option value="${p.id}" ${p.id === id ? "selected" : ""}>${p.name} · ${money(p.price)}</option>`).join("")}</select></label>
 <label>Quantity<input type="number" name="qty" required min="1" value="1"></label>
 <div class="row"><small id="available"></small><strong id="price"></strong></div>
 <small>Simulated payment · No real charge</small><button class="primary">Place order</button></form>`,
  );
  const form = $("form");
  form.oninput = () => {
    const p = product(+form.product.value),
      n = stock(p.id);
    form.qty.max = n;
    $("#available").textContent = n + " available";
    $("#price").textContent =
      "Total " + money(p.price * Number(form.qty.value));
    $("form button").disabled = !n;
  };
  form.oninput();
  form.onsubmit = async (e) => {
    e.preventDefault();
    const button = $("form button");
    button.disabled = true;
    try {
      const o = await api("orders", {
        ref,
        customer: +form.customer.value,
        product: +form.product.value,
        qty: +form.qty.value,
      });
      modal.close();
      await load();
      detail(o.id);
    } catch (e) {
      $(".error").textContent = e.message;
      button.disabled = false;
    }
  };
}
async function detail(id) {
  const o = data.orders.find((x) => x.id === id);
  if (!o) return;
  const next = { Processing: "Shipped", Shipped: "Delivered" }[o.status];
  openModal(
    "Order #" + id,
    `<div class="row">${person(customer(o.customer))}${badge(o.status)}</div>
 <div class="row">${o.qty} × ${product(o.product).name}<strong>${money(o.total)}</strong></div>
 <div class="row">Payment ${badge("Paid")}</div><div class="row">Shipping <small id="tracking">Loading…</small></div>
 ${next ? `<button class="primary" id="advance">Mark as ${next.toLowerCase()}</button>` : ""}`,
  );
  const tid = checkoutTraces.get(id);
  if (tid) {
    const trace = external(jaeger + "/trace/" + tid, "View trace");
    const logs = external(
      kibana +
        "/app/discover#/?_a=(index:parcel-logs,query:(language:kuery,query:'trace.id%20%3A%20%22" +
        tid +
        "%22'))",
      "View logs",
    );
    $("#tracking").parentElement.insertAdjacentHTML(
      "afterend",
      `<div class="row">${trace}${logs}</div>`,
    );
  }
  if (next)
    $("#advance").onclick = async (e) => {
      e.target.disabled = true;
      try {
        await api("orders/" + id + "/advance", {});
        modal.close();
        await load();
        detail(id);
      } catch (err) {
        $(".error").textContent = err.message;
        e.target.disabled = false;
      }
    };
  const el = $("#tracking");
  if (o.ref.startsWith("demo-")) {
    el.textContent = "Historical sample";
    return;
  }
  for (let i = 0; i < 6 && modal.open && el.isConnected; i++) {
    try {
      const event = (await api("shipping")).find((s) => s.id === id);
      if (event) {
        el.textContent = event.message;
        return;
      }
      el.textContent = "Queued";
    } catch {
      el.textContent = "Unavailable";
    }
    await new Promise((r) => setTimeout(r, 800));
  }
}
window.onhashchange = load;
load();
