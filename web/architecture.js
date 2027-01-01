async function mountArchitecture(id) {
  const root = $("#architecture");
  const active = () => epoch === id && root.isConnected;
  root.innerHTML = `<div class="card map-card">
    <div class="map-tools">
      <div class="map-tabs"><button aria-pressed="true">All services</button><button aria-pressed="false">Observability</button><button aria-pressed="false">Data stores</button></div>
      <select id="trace-choice" aria-label="Filter by recent trace"><option>Loading traces…</option></select>
      <div class="zoom"><button aria-label="Zoom out">−</button><button>Fit</button><button aria-label="Zoom in">+</button></div>
    </div>
    <div class="map-info"><span id="health-count">Checking services…</span><span id="traffic"></span><span id="updated"></span></div>
    <div id="data-health"></div>
    <div id="inspector" hidden></div>
    <div id="canvas">Loading diagram…</div>
    <div class="map-foot"><span class="key up">Online</span> <span class="key down-map">Unreachable</span> <span class="key unknown">Unknown</span> Moving dots replay recent Jaeger spans. Arrows show configured dependencies.</div>
    </div><h2 class="map-table-title">Backend API checks</h2>`;
  const canvas = $("#canvas"),
    inspector = $("#inspector"),
    choice = $("#trace-choice");
  let svg;
  try {
    const response = await fetch("/architecture.svg");
    const doc = new DOMParser().parseFromString(
      await response.text(),
      "image/svg+xml",
    );
    if (!active()) return;
    svg = doc.querySelector("svg");
    if (!response.ok || !svg?.querySelector("[data-edge]")) throw Error();
    canvas.replaceChildren(svg);
  } catch {
    if (active()) {
      canvas.textContent = "Diagram unavailable. Refresh to retry.";
      $("#refresh-map").onclick = load;
    }
    return;
  }
  const ns = svg.namespaceURI;
  svg.setAttribute("role", "group");
  svg.removeAttribute("height");
  svg.removeAttribute("width");
  const nodes = [...svg.querySelectorAll("[data-node]")];
  const edges = [...svg.querySelectorAll("[data-edge]")];
  const names = {
    browser: "Web client",
    web: "Nginx",
    gateway: "API gateway",
    catalog: "Product catalog",
    rabbitmq: "RabbitMQ",
    mongodb: "MongoDB",
    postgres: "PostgreSQL",
  };
  const title = (name) => names[name] || name[0].toUpperCase() + name.slice(1);
  let selected = "",
    layer = 0,
    scale = Math.min(1, canvas.clientWidth / 780),
    checks = {},
    traces = [],
    timer;
  const tabs = [...root.querySelectorAll(".map-tabs button")];
  const zoom = [...root.querySelectorAll(".zoom button")];
  const groups = [
    null,
    new Set(["traces", "logs", "index"]),
    new Set(["database", "cache"]),
  ];
  function resize() {
    svg.setAttribute("viewBox", "0 98 2000 1360");
    svg.style.width = scale * 100 + "%";
    svg.style.minWidth = scale * 780 + "px";
    zoom[0].disabled = scale <= Math.min(0.5, canvas.clientWidth / 780);
    zoom[2].disabled = scale >= 2.5;
  }
  zoom.forEach(
    (b, i) =>
      (b.onclick = () => {
        scale =
          i === 1
            ? Math.min(1, canvas.clientWidth / 780)
            : Math.min(
                2.5,
                Math.max(
                  Math.min(0.5, canvas.clientWidth / 780),
                  scale + (i - 1) * 0.25,
                ),
              );
        resize();
      }),
  );
  function switchLayer(n) {
    layer = n;
    tabs.forEach((b, i) => b.setAttribute("aria-pressed", String(i === n)));
    for (const node of nodes) node.setAttribute("tabindex", "0");
    canvas.scrollTo(0, 0);
    resize();
  }
  tabs.forEach(
    (b, i) =>
      (b.onclick = () => {
        selected = "";
        choice.value = "";
        switchLayer(i);
        paint();
      }),
  );
  function select(name) {
    selected = selected === name ? "" : name;
    choice.value = "";
    paint();
    const target = nodes.find(
      (n) => n.dataset.node === selected && n.tabIndex === 0,
    );
    if (target) {
      canvas.scrollLeft +=
        target.getBoundingClientRect().left -
        canvas.getBoundingClientRect().left +
        target.getBoundingClientRect().width / 2 -
        canvas.clientWidth / 2;
      if (canvas.scrollHeight > canvas.clientHeight) {
        canvas.scrollTop +=
          target.getBoundingClientRect().top -
          canvas.getBoundingClientRect().top +
          target.getBoundingClientRect().height / 2 -
          canvas.clientHeight / 2;
      }
    }
  }
  for (const node of nodes) {
    const name = node.dataset.node;
    node.setAttribute("role", "button");
    node.onclick = () => select(name);
    node.onkeydown = (e) => {
      if (["Enter", " "].includes(e.key)) {
        e.preventDefault();
        select(name);
      }
    };
    const box = node.getBBox();
    const dot = document.createElementNS(ns, "circle");
    dot.setAttribute("cx", box.x + box.width - 16);
    dot.setAttribute("cy", box.y + 16);
    dot.setAttribute("r", box.height > 100 ? 12 : 9);
    dot.setAttribute("class", "signal");
    node.append(dot, document.createElementNS(ns, "title"));
  }
  switchLayer(0);
  choice.onchange = () => {
    choice.blur();
    selected = "";
    switchLayer(0);
    paint();
  };
  function paint() {
    const trace = traces.find((t) => t.id === choice.value);
    const seen = new Set((trace ? [trace] : traces).flatMap((t) => t.edges));
    const related = new Set([selected]);
    const incoming = [],
      outgoing = [];
    for (const e of edges) {
      const key = e.dataset.edge;
      const [a, b] = key.split(" ");
      if (a === selected) outgoing.push(b);
      if (b === selected) incoming.push(a);
      const relevant = selected
        ? a === selected || b === selected
        : trace
          ? seen.has(key)
          : !layer || groups[layer].has(e.dataset.kind);
      if (relevant) {
        related.add(a);
        related.add(b);
      }
      e.classList.toggle("faded", !relevant);
      e.classList.toggle(
        "highlight",
        relevant && !!(trace || selected || layer),
      );
      const moving =
        relevant &&
        seen.has(key) &&
        !matchMedia("(prefers-reduced-motion: reduce)").matches;
      if (!moving) {
        e.pulse?.remove();
        e.pulse = null;
      } else if (!e.pulse) {
        const dot = document.createElementNS(ns, "circle");
        dot.setAttribute("r", 8);
        dot.setAttribute("fill", e.getAttribute("stroke"));
        dot.setAttribute("stroke", "white");
        dot.setAttribute("stroke-width", "2");
        const motion = document.createElementNS(ns, "animateMotion");
        motion.setAttribute("path", e.getAttribute("d"));
        motion.setAttribute("dur", "2.6s");
        motion.setAttribute("repeatCount", "indefinite");
        dot.append(motion);
        e.after(dot);
        e.pulse = dot;
      }
    }
    function status(name) {
      const c = checks[name];
      if (!c) return "Unknown";
      const result = c.ok
        ? c.check === "TCP"
          ? "Port reachable"
          : "Online"
        : "Unreachable";
      return result + (c.ms == null ? "" : " · " + c.ms + " ms");
    }
    for (const node of nodes) {
      const n = node.dataset.node;
      node.classList.toggle("faded", !related.has(n));
      node.setAttribute("aria-pressed", String(n === selected));
      const desc = title(n) + " · " + status(n);
      node.setAttribute("aria-label", desc);
      node.querySelector("title").textContent = desc;
      node
        .querySelector(".signal")
        .setAttribute(
          "fill",
          checks[n] ? (checks[n].ok ? "#07966b" : "#e04456") : "#94a3b8",
        );
    }
    inspector.hidden = !(selected || trace);
    if (inspector.hidden) return;
    const links = (list) =>
      list
        .map((n) => `<button class="dep" data-name="${n}">${title(n)}</button>`)
        .join("");
    inspector.innerHTML =
      '<button class="dismiss" aria-label="Clear selection">×</button>' +
      (trace
        ? `<strong>${trace.edges.length} observed connections</strong> · ${external(jaeger + "/trace/" + trace.id, "Open trace")}`
        : `<strong>${title(selected)} · ${status(selected)}</strong>${
            incoming.length ? "<div>Incoming " + links(incoming) + "</div>" : ""
          }${outgoing.length ? "<div>Outgoing " + links(outgoing) + "</div>" : ""}`);
    inspector.querySelector(".dismiss").onclick = () => {
      selected = "";
      choice.value = "";
      paint();
    };
    inspector
      .querySelectorAll(".dep")
      .forEach((b) => (b.onclick = () => select(b.dataset.name)));
  }
  async function refresh() {
    if (!active()) return;
    const started = performance.now();
    clearTimeout(timer);
    const button = $("#refresh-map");
    button.disabled = true;
    const [health, topology] = await Promise.allSettled([
      api("health"),
      api("topology"),
    ]);
    if (!active()) return;
    button.disabled = false;
    const backends = health.value || [];
    checks = Object.fromEntries(
      [...backends, ...(topology.value?.checks || [])].map((c) => [
        c.service,
        c,
      ]),
    );
    checks.browser = { ok: navigator.onLine };
    if (health.value || topology.value) {
      checks.web = { ok: true };
      checks.gateway = { ok: true };
    }
    const redis = checks.redis;
    const stores = $("#data-health");
    stores.innerHTML =
      ["postgres", "mongodb", "redis"]
        .map((name) => {
          const c = checks[name];
          const state = !c ? "unknown" : c.ok ? "up" : "down-map";
          return `<button class="key ${state}" data-store="${name}">${title(name)} <small>${!c ? "Unknown" : c.ok ? c.ms + " ms" : "Offline"}</small></button>`;
        })
        .join("") +
      (redis?.ok
        ? `<span>Redis · ${redis.keys} keys · ${redis.hits} hits · ${redis.misses} misses</span>`
        : "");
    stores.querySelectorAll("button").forEach(
      (b) =>
        (b.onclick = () => {
          switchLayer(0);
          select(b.dataset.store);
        }),
    );
    const online = backends.filter((c) => c.ok).length;
    data.health = backends;
    $(".results").innerHTML = health.value
      ? renderList()
      : '<div class="pad">Health checks unavailable</div>';
    $("#health").innerHTML = health.value
      ? `<i style="color:${online === 8 ? colors[2] : colors[3]}"></i>${online === 8 ? "All APIs online" : "Service disruption"}`
      : "Health unknown";
    $("#monitor-links").innerHTML =
      external(jaeger, "Jaeger traces") +
      external(kibana + "/app/discover", "Kibana logs");
    $("#health-count").textContent = health.value
      ? online + "/8 backend APIs online"
      : "API health unavailable";
    const previous = choice.value;
    traces = topology.value?.traces || [];
    const seen = new Set(traces.flatMap((t) => t.edges));
    $("#traffic").textContent = topology.value?.traces
      ? seen.size + " observed connections · 5 min"
      : "Jaeger data unavailable";
    $("#updated").textContent =
      "Checked " + new Date().toLocaleTimeString() + " · every 10s";
    if (
      document.activeElement !== choice ||
      choice.options.length === 1 ||
      (previous && !traces.some((t) => t.id === previous))
    ) {
      choice.replaceChildren(new Option("All dependencies", ""));
      for (const t of traces) {
        const route = t.operation.replace(
          "<service>",
          t.edges.find((e) => e.startsWith("gateway "))?.split(" ")[1] ||
            "service",
        );
        choice.add(
          new Option(
            new Date(t.start).toLocaleTimeString() + " · " + route,
            t.id,
          ),
        );
      }
      choice.value = traces.some((t) => t.id === previous) ? previous : "";
    }
    paint();
    timer = setTimeout(
      refresh,
      Math.max(1000, 10000 - (performance.now() - started)),
    );
  }
  $("#refresh-map").onclick = refresh;
  await refresh();
}
