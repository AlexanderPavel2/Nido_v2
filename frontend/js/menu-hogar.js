"use strict";

// ==========================================
// NIDO - MENÚ DEL HOGAR
// ==========================================

function actualizarMenuHogar(cuenta) {
  if (!cuenta) {
    return;
  }

  const nombre =
    String(cuenta.nombre_visible || "").trim() ||
    String(cuenta.nombre_cliente || "").trim() ||
    String(cuenta.usuario || "").trim() ||
    "Mi hogar";

  const inicial = (Array.from(nombre)[0] || "?").toUpperCase();

  const codigo =
    cuenta.codigo_apartamento || `Apartamento ${cuenta.id_apartamento}`;

  // Actualizar el nombre del arrendador.

  document.querySelectorAll("[data-hogar-nombre]").forEach((elemento) => {
    elemento.textContent = nombre;
  });

  // Actualizar la inicial de los avatares.

  document.querySelectorAll("[data-hogar-inicial]").forEach((elemento) => {
    elemento.textContent = inicial;
    elemento.setAttribute("data-hogar-cargado", "true");
  });

  // Actualizar el código del apartamento.

  document.querySelectorAll("[data-hogar-codigo]").forEach((elemento) => {
    elemento.textContent = codigo;
  });
}

// ==========================================
// CARGAR INFORMACIÓN DEL HOGAR
// ==========================================

async function cargarMenuHogar() {
  try {
    const respuesta = await fetch("/auth/estado", {
      method: "GET",
      credentials: "same-origin",
      cache: "no-store",
    });

    if (!respuesta.ok) {
      throw new Error("No se pudo obtener la cuenta");
    }

    const cuenta = await respuesta.json();

    actualizarMenuHogar(cuenta);
  } catch (error) {
    console.error("Error al cargar el menú del hogar:", error);
  }
}

// ==========================================
// INICIALIZAR EL MENÚ EN TODAS LAS PÁGINAS
// ==========================================

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", cargarMenuHogar);
} else {
  cargarMenuHogar();
}

// ==========================================
// CERRAR EL MENÚ AL PULSAR FUERA
// ==========================================

document.addEventListener("click", (evento) => {
  const menu = document.getElementById("menu-hogar");

  if (menu && menu.open && !menu.contains(evento.target)) {
    menu.open = false;
  }
});

// ==========================================
// CERRAR EL MENÚ CON ESCAPE
// ==========================================

document.addEventListener("keydown", (evento) => {
  if (evento.key !== "Escape") {
    return;
  }

  const menu = document.getElementById("menu-hogar");

  if (menu && menu.open) {
    menu.open = false;

    menu.querySelector("summary")?.focus();
  }
});
