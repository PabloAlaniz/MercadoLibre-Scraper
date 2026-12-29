// Moneda de toda la página, estado de lectura y detalle de los puntos del gráfico.
(() => {
  const root = document.documentElement;
  const rows = document.querySelector("[data-rows]");

  function setCurrency(code) {
    root.dataset.currency = code;
    if (rows) {
      const key = "order" + code.charAt(0) + code.slice(1).toLowerCase();
      [...rows.children]
        .sort((a, b) => Number(a.dataset[key]) - Number(b.dataset[key]))
        .forEach((row) => rows.append(row));
    }
    document.querySelectorAll("[data-set-currency]").forEach((link) => {
      if (link.dataset.setCurrency === code) link.setAttribute("aria-current", "true");
      else link.removeAttribute("aria-current");
    });
    const here = new URL(location.href);
    here.searchParams.set("moneda", code);
    history.replaceState(null, "", here);
    // La búsqueda siguiente conserva la moneda elegida.
    document.querySelectorAll("[data-currency-field]").forEach((field) => {
      field.disabled = false;
      field.value = code;
    });
    document.querySelectorAll("[data-keeps-currency]").forEach((link) => {
      const target = new URL(link.href);
      target.searchParams.set("moneda", code);
      link.href = target;
    });
  }

  document.querySelectorAll("[data-set-currency]").forEach((link) => {
    link.addEventListener("click", (event) => {
      event.preventDefault();
      const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
      if (document.startViewTransition && !still) document.startViewTransition(() => setCurrency(link.dataset.setCurrency));
      else setCurrency(link.dataset.setCurrency);
    });
  });

  // Mientras se lee una búsqueda, la página lo dice en lugar de quedar quieta.
  const searching = document.querySelector("[data-searching]");
  const results = document.querySelector("[data-results]");
  const submit = document.querySelector("[data-submit]");

  function busy(on) {
    if (!searching || !results) return;
    searching.hidden = !on;
    results.hidden = on;
    if (submit) {
      submit.disabled = on;
      submit.textContent = on ? "Buscando" : "Buscar";
    }
  }

  const form = document.querySelector("[data-search]");
  if (form) form.addEventListener("submit", () => setTimeout(() => busy(true), 0));
  document.querySelectorAll("[data-busy]").forEach((link) => {
    link.addEventListener("click", (event) => {
      if (!event.metaKey && !event.ctrlKey && !event.shiftKey) busy(true);
    });
  });
  addEventListener("pageshow", () => busy(false));

  // Detalle de un punto del gráfico.
  const box = document.querySelector("[data-tip-box]");
  if (box) {
    const show = (event) => {
      const point = event.target.closest("[data-tip]");
      if (!point) return;
      box.textContent = point.dataset.tip;
      box.hidden = false;
      const width = box.offsetWidth;
      const left = Math.min(Math.max(8, event.clientX - width / 2), innerWidth - width - 8);
      box.style.left = left + "px";
      box.style.top = Math.max(8, event.clientY - box.offsetHeight - 14) + "px";
    };
    document.addEventListener("pointermove", (event) => {
      if (event.target.closest && event.target.closest("[data-tip]")) show(event);
      else box.hidden = true;
    });
    document.addEventListener("pointerdown", show);
    addEventListener("scroll", () => (box.hidden = true), { passive: true });
  }
})();
