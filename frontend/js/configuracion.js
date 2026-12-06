"use strict";
// Nido: perfil, contraseña y preferencias energéticas.
(() => {
    const $ = id => document.getElementById(id);
    let cuenta = null;
    let guardandoPerfil = false;
    let energiaCargada = false;
    let energiaCargando = false;
    const moneda = n => n == null ? "—" : `S/ ${Number(n).toFixed(2)}`;
    async function leer(url, opciones = {}) {
        const r = await fetch(url, {credentials: "same-origin", cache: "no-store", ...opciones});
        if (r.status === 401) { location.replace("/login"); throw new Error("Sesión expirada."); }
        if (!r.ok) {
            const error = await r.json().catch(() => ({}));
            throw new Error(typeof error.detail === "string" ? error.detail : `No se pudo completar la solicitud (HTTP ${r.status}).`);
        }
        return r.json();
    }
    function mostrarPerfil(datos) {
        cuenta = datos;
        actualizarMenuHogar(cuenta);
        $("cfg-nombre").value = cuenta.nombre_visible || cuenta.nombre_cliente || cuenta.usuario || "";
        $("cfg-hogar").value = cuenta.apartamento || "";
        $("cfg-usuario").value = cuenta.usuario || "";
        $("cfg-codigo").value = cuenta.codigo_apartamento || "Sin código";
        bloquearPerfil(false);
        bloquearSeguridad(false);
    }
    function bloquearPerfil(bloqueado) {
        $("cfg-nombre").readOnly = bloqueado || !cuenta?.nombre_cliente;
        $("cfg-hogar").readOnly = bloqueado;
        $("cfg-guardar-perfil").disabled = bloqueado;
    }
    async function cargarPerfil() {
        try {
            mostrarPerfil(await leer("/auth/estado"));
            $("cfg-estado").textContent = "Configuración de tu cuenta.";
            $("cfg-perfil-estado").textContent = cuenta.nombre_cliente
                ? "Los cambios se aplican a todos los habitantes que comparten la cuenta."
                : "Esta cuenta no tiene cliente asociado. Puedes editar el nombre del hogar; solicita al administrador vincular un arrendador.";
        } catch (e) {
            $("cfg-estado").textContent = `No se pudo cargar la cuenta: ${e.message}`;
            $("cfg-perfil-estado").textContent = "No se habilitará la edición hasta cargar la cuenta.";
        }
    }
    $("cfg-form-perfil").addEventListener("submit", async evento => {
        evento.preventDefault();
        if (!cuenta || guardandoPerfil) return;
        const nombre = cuenta.nombre_cliente ? $("cfg-nombre").value.trim() : null;
        const hogar = $("cfg-hogar").value.trim();
        if ([nombre, hogar].some(v => v !== null && (v.length < 2 || v.length > 100))) {
            $("cfg-perfil-estado").textContent = "Los nombres deben tener entre 2 y 100 caracteres.";
            return;
        }
        guardandoPerfil = true;
        bloquearPerfil(true);
        $("cfg-perfil-estado").textContent = "Guardando cambios…";
        try {
            const datos = await leer("/configuracion/perfil", {
                method: "PUT",
                headers: {"Content-Type": "application/json", "X-Nido-Request": "frontend"},
                body: JSON.stringify({nombre_cliente: nombre, nombre_apartamento: hogar})
            });
            mostrarPerfil(datos);
            $("cfg-perfil-estado").textContent = "Perfil actualizado correctamente.";
        } catch (e) {
            $("cfg-perfil-estado").textContent = `No se pudo guardar: ${e.message}`;
        } finally {
            guardandoPerfil = false;
            bloquearPerfil(false);
        }
    });
    // Fase 5: cambio de contraseña.
    let guardandoContrasena = false;
    function bloquearSeguridad(bloqueado) {
        const disabled = bloqueado || !cuenta || guardandoContrasena;
        for (const id of ["cfg-clave-actual", "cfg-clave-nueva", "cfg-clave-confirmar", "cfg-guardar-clave", "cfg-ver-claves"]) {
            $(id).disabled = disabled;
        }
    }
    $("cfg-ver-claves").addEventListener("change", () => {
        const tipo = $("cfg-ver-claves").checked ? "text" : "password";
        for (const id of ["cfg-clave-actual", "cfg-clave-nueva", "cfg-clave-confirmar"]) $(id).type = tipo;
    });
    $("cfg-form-seguridad").addEventListener("submit", async evento => {
        evento.preventDefault();
        if (!cuenta || guardandoContrasena) return;
        const actual = $("cfg-clave-actual").value;
        const nueva = $("cfg-clave-nueva").value;
        const confirmacion = $("cfg-clave-confirmar").value;
        const estado = $("cfg-seguridad-estado");
        if (nueva.length < 12 || nueva.length > 128) { estado.textContent = "La nueva contraseña debe tener entre 12 y 128 caracteres."; return; }
        if (nueva !== confirmacion) { estado.textContent = "Las nuevas contraseñas no coinciden."; return; }
        if (nueva === actual) { estado.textContent = "La nueva contraseña debe ser diferente de la actual."; return; }
        guardandoContrasena = true;
        bloquearSeguridad(true);
        estado.textContent = "Actualizando contraseña…";
        try {
            await leer("/configuracion/contrasena", {
                method: "PUT",
                headers: {"Content-Type": "application/json", "X-Nido-Request": "frontend"},
                body: JSON.stringify({actual, nueva, confirmacion})
            });
            $("cfg-form-seguridad").reset();
            for (const id of ["cfg-clave-actual", "cfg-clave-nueva", "cfg-clave-confirmar"]) $(id).type = "password";
            const id = `${cuenta.id_apartamento}_${cuenta.usuario}`;
            try {
                sessionStorage.removeItem(`nido2_sesion_${id}`);
                sessionStorage.removeItem(`nido2_mensajes_${id}`);
            } catch (_) { /* La sesión del servidor ya se cerró. */ }
            cuenta = null;
            estado.textContent = "Contraseña actualizada. Inicia sesión nuevamente.";
            location.replace("/login");
        } catch (e) {
            estado.textContent = `No se pudo actualizar: ${e.message}`;
            $("cfg-clave-actual").value = "";
        } finally {
            guardandoContrasena = false;
            bloquearSeguridad(false);
        }
    });
    // Fase 7: reutilizar la API energética; los importes siempre los calcula el servidor.
    let tarifaActual = null;
    let presupuestoActual = null;
    let guardandoEnergia = false;
    const finito = n => typeof n === "number" && Number.isFinite(n);
    function bloquearEnergia() {
        const bloqueado = energiaCargando || guardandoEnergia || !energiaCargada;
        for (const id of ["cfg-tarifa", "cfg-presupuesto", "cfg-guardar-tarifa", "cfg-guardar-presupuesto"]) $(id).disabled = bloqueado;
        $("cfg-aplicar-inicio").disabled = bloqueado || tarifaActual?.configurada !== false;
        $("cfg-recargar-energia").disabled = energiaCargando || guardandoEnergia;
    }
    function mensajeEnergia(id, mensaje, error = false) {
        $(id).textContent = mensaje;
        $(id).classList.toggle("cfg-energy-error", error);
    }
    function mostrarEnergia(t, p, conservar = null) {
        tarifaActual = t;
        presupuestoActual = p;
        if (conservar !== "tarifa") $("cfg-tarifa").value = t.precio_kwh ?? "";
        $("cfg-tarifa-valor").textContent = finito(t.precio_kwh) ? `S/ ${t.precio_kwh.toLocaleString("es-PE", {minimumFractionDigits:2,maximumFractionDigits:8})} / kWh` : "Sin configurar";
        $("cfg-tarifa-vigencia").textContent = finito(t.vigente_desde_ms)
            ? `Vigente desde ${new Date(t.vigente_desde_ms).toLocaleString("es-PE", {timeZone:"America/Lima"})}` : "Todavía no hay tarifa vigente.";
        $("cfg-retroactiva").hidden = t.configurada !== false;
        if (t.configurada || conservar !== "tarifa") $("cfg-aplicar-inicio").checked = false;
        if (conservar !== "presupuesto") $("cfg-presupuesto").value = p.limite_soles ?? "";
        $("cfg-presupuesto-valor").textContent = finito(p.limite_soles) ? moneda(p.limite_soles) : "Sin configurar";
        $("cfg-presupuesto-periodo").textContent = `Mes de aplicación: ${p.periodo || "—"}`;
        $("cfg-gasto").textContent = `Gasto acumulado: ${moneda(p.gasto_soles)}`;
        $("cfg-presupuesto-restante").textContent = finito(p.restante_soles)
            ? `${p.restante_soles < 0 ? "Exceso" : "Disponible"}: ${moneda(Math.abs(p.restante_soles))}` : "Disponible: —";
        const pct = p.porcentaje_utilizado;
        const barra = $("cfg-progreso-barra"), progreso = $("cfg-progreso");
        const ancho = finito(pct) ? Math.min(100, Math.max(0,pct)) : 0;
        barra.style.width = `${ancho}%`;
        barra.style.background = finito(pct) && pct >= 100 ? "var(--danger)" : finito(pct) && pct >= 80 ? "var(--warn)" : "var(--green)";
        if (finito(pct)) progreso.setAttribute("aria-valuenow", String(ancho));
        else progreso.removeAttribute("aria-valuenow");
        progreso.setAttribute("aria-valuetext", finito(pct) ? `${pct.toFixed(1)} % utilizado` : "Sin datos suficientes");
        $("cfg-presupuesto-porcentaje").textContent = finito(pct) ? `${pct.toFixed(1)} % utilizado` : "Sin datos suficientes para calcular el avance.";
    }
    async function consultarEnergia(conservar = null) {
        const [t,p] = await Promise.all([leer("/energia/tarifa"), leer("/energia/presupuesto")]);
        mostrarEnergia(t,p,conservar);
        energiaCargada = true;
    }
    async function cargarEnergia() {
        if (energiaCargando || guardandoEnergia) return;
        energiaCargando = true;
        bloquearEnergia();
        mensajeEnergia("cfg-energia-estado", "Consultando preferencias energéticas…");
        try {
            await consultarEnergia();
            mensajeEnergia("cfg-energia-estado", "La tarifa y el presupuesto se aplican únicamente a tu apartamento.");
        } catch (e) {
            energiaCargada = false;
            mensajeEnergia("cfg-energia-estado", `No se pudieron consultar las preferencias: ${e.message}. Pulsa Actualizar datos.`, true);
        } finally { energiaCargando = false; bloquearEnergia(); }
    }
    async function guardarEnergia(tipo) {
        if (!energiaCargada || energiaCargando || guardandoEnergia) return;
        const esTarifa = tipo === "tarifa";
        const idEstado = esTarifa ? "cfg-tarifa-estado" : "cfg-presupuesto-estado";
        const campo = $(esTarifa ? "cfg-tarifa" : "cfg-presupuesto");
        const valor = campo.valueAsNumber;
        if (!finito(valor) || valor <= 0 || valor > (esTarifa ? 100 : 1000000)) {
            mensajeEnergia(idEstado, esTarifa ? "Ingresa una tarifa mayor que cero y de hasta S/ 100 por kWh." : "Ingresa un presupuesto mayor que cero y de hasta S/ 1,000,000.", true);
            return;
        }
        const payload = esTarifa
            ? {precio_kwh: valor, aplicar_desde_inicio: tarifaActual?.configurada === false && $("cfg-aplicar-inicio").checked}
            : {limite_soles: valor};
        guardandoEnergia = true;
        bloquearEnergia();
        mensajeEnergia(idEstado, "Guardando…");
        try {
            await leer(`/energia/${tipo}`, {method:"PUT", headers:{"Content-Type":"application/json", "X-Nido-Request":"frontend"}, body:JSON.stringify(payload)});
            mensajeEnergia(idEstado, esTarifa ? "Tarifa guardada correctamente." : "Presupuesto guardado correctamente.");
            // No borrar el valor que el usuario está preparando en el otro formulario.
            try {
                await consultarEnergia(esTarifa ? "presupuesto" : "tarifa");
                mensajeEnergia("cfg-energia-estado", "Preferencias actualizadas.");
            } catch (e) {
                energiaCargada = false;
                mensajeEnergia("cfg-energia-estado", `El cambio se guardó, pero no se pudo actualizar la información: ${e.message}. Pulsa Actualizar datos.`, true);
            }
        } catch (e) {
            mensajeEnergia(idEstado, `No se pudo confirmar el guardado: ${e.message}`, true);
        } finally { guardandoEnergia = false; bloquearEnergia(); }
    }
    $("cfg-form-tarifa").addEventListener("submit", e => {e.preventDefault(); guardarEnergia("tarifa");});
    $("cfg-form-presupuesto").addEventListener("submit", e => {e.preventDefault(); guardarEnergia("presupuesto");});
    $("cfg-recargar-energia").addEventListener("click", cargarEnergia);
    function mostrar(seccion) {
        if (!["perfil","seguridad","apariencia","energia"].includes(seccion)) seccion = "perfil";
        document.querySelectorAll("[data-panel]").forEach(el => {el.hidden = el.dataset.panel !== seccion;});
        document.querySelectorAll("[data-seccion]").forEach(el => el.setAttribute("aria-pressed", String(el.dataset.seccion === seccion)));
        if (seccion === "energia") cargarEnergia();
    }
    document.querySelectorAll("[data-seccion]").forEach(el => el.addEventListener("click", () => {
        history.replaceState(null, "", `#${el.dataset.seccion}`);
        mostrar(el.dataset.seccion);
    }));
    window.addEventListener("hashchange", () => mostrar(location.hash.slice(1)));
    $("btn-salir").addEventListener("click", async () => {
        $("btn-salir").disabled = true;
        try {
            await leer("/auth/salir", {method:"POST",headers:{"X-Nido-Request":"frontend"}});
            if (cuenta) {
                const id = `${cuenta.id_apartamento}_${cuenta.usuario}`;
                sessionStorage.removeItem(`nido2_sesion_${id}`);
                sessionStorage.removeItem(`nido2_mensajes_${id}`);
            }
            location.replace("/login");
        } catch (e) { $("cfg-estado").textContent = `No se pudo cerrar la sesión: ${e.message}`; $("btn-salir").disabled = false; }
    });
    mostrar(location.hash.slice(1));
    cargarPerfil();
})();
