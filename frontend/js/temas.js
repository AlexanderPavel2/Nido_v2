"use strict";
// Nido: apariencia persistente por cuenta, sin datos en localStorage.
(() => {
  const permitidos = new Set([
    "original",
    "salvia",
    "arena",
    "azul",
    "nocturno",
  ]);
  const nombres = {
    original: "Nido original",
    salvia: "Verde salvia",
    arena: "Arena cálida",
    azul: "Azul sereno",
    nocturno: "Modo nocturno",
  };
  const raiz = document.documentElement;
  const opciones = [...document.querySelectorAll("[data-cfg-tema]")];
  const guardar = document.getElementById("cfg-guardar-tema");
  const restaurar = document.getElementById("cfg-restaurar-tema");
  const estado = document.getElementById("cfg-tema-estado");
  let persistido = "original",
    seleccionado = "original",
    cargado = false,
    ocupado = false;
  function aplicar(tema) {
    if (!permitidos.has(tema)) return;
    seleccionado = tema;
    raiz.dataset.nidoTema = tema;
    opciones.forEach((b) =>
      b.setAttribute("aria-pressed", String(b.dataset.cfgTema === tema)),
    );
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta)
      meta.content = getComputedStyle(raiz).getPropertyValue("--bg").trim();
    controles();
  }
  function controles() {
    for (const b of opciones) b.disabled = !cargado || ocupado;
    if (guardar)
      guardar.disabled = !cargado || ocupado || seleccionado === persistido;
    if (restaurar)
      restaurar.disabled = !cargado || ocupado || seleccionado === "original";
  }
  function mensaje(texto) {
    if (estado) estado.textContent = texto;
  }
  async function api(opciones = {}) {
    const r = await fetch("/configuracion/apariencia", {
      credentials: "same-origin",
      cache: "no-store",
      ...opciones,
    });
    if (r.status === 401) {
      location.replace("/login");
      throw new Error("Sesión expirada.");
    }
    if (!r.ok)
      throw new Error(`No se pudo completar la solicitud (HTTP ${r.status}).`);
    const datos = await r.json();
    if (!permitidos.has(datos.tema)) throw new Error("Tema no reconocido.");
    return datos.tema;
  }
  function previsualizar(tema) {
    if (!cargado || ocupado) return;
    aplicar(tema);
    mensaje(
      tema === persistido
        ? `Tema guardado: ${nombres[persistido]}.`
        : `Vista previa: ${nombres[tema]}. Pulsa Guardar apariencia para conservarla.`,
    );
  }
  opciones.forEach((b) =>
    b.addEventListener("click", () => previsualizar(b.dataset.cfgTema)),
  );
  restaurar?.addEventListener("click", () => previsualizar("original"));
  guardar?.addEventListener("click", async () => {
    if (!cargado || ocupado || seleccionado === persistido) return;
    ocupado = true;
    controles();
    mensaje("Guardando apariencia…");
    try {
      persistido = await api({
        method: "PUT",
        headers: {
          "Content-Type": "application/json",
          "X-Nido-Request": "frontend",
        },
        body: JSON.stringify({ tema: seleccionado }),
      });
      aplicar(persistido);
      mensaje(`Apariencia guardada: ${nombres[persistido]}.`);
    } catch (e) {
      mensaje(
        `No se pudo guardar: ${e.message} La vista previa no se ha confirmado.`,
      );
    } finally {
      ocupado = false;
      controles();
    }
  });
  // Al abandonar Apariencia sin guardar, restaurar el tema persistido.
  function restaurarSiSale() {
    if (
      cargado &&
      !ocupado &&
      seleccionado !== persistido &&
      location.hash !== "#apariencia"
    ) {
      aplicar(persistido);
      mensaje(`Tema guardado: ${nombres[persistido]}.`);
    }
  }
  window.addEventListener("hashchange", restaurarSiSale);
  document.querySelectorAll("[data-seccion]").forEach((b) =>
    b.addEventListener("click", () => {
      if (
        b.dataset.seccion !== "apariencia" &&
        cargado &&
        !ocupado &&
        seleccionado !== persistido
      ) {
        aplicar(persistido);
        mensaje(`Tema guardado: ${nombres[persistido]}.`);
      }
    }),
  );
  (async () => {
    controles();
    try {
      const temaInicial = raiz.dataset.nidoTema;

      persistido = permitidos.has(temaInicial) ? temaInicial : await api();
      cargado = true;
      aplicar(persistido);
      mensaje(`Tema guardado: ${nombres[persistido]}.`);
    } catch (e) {
      aplicar("original");
      mensaje(`No se pudo cargar la apariencia: ${e.message}`);
      console.warn("Nido: apariencia no disponible", e);
    }
  })();
})();
