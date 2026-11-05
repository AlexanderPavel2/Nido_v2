
"use strict";

// ==========================================
// NIDO 2.0 - CONTROL DE MI AMBIENTE
// ==========================================

// ELEMENTOS

const mensajeAmbiente = document.getElementById(
    "mensaje-ambiente"
);

const usuarioAmbiente = document.getElementById(
    "usuario-ambiente"
);

const botonActualizar = document.getElementById(
    "btn-actualizar"
);

const botonSalir = document.getElementById(
    "btn-salir-ambiente"
);

const temperaturaObjetivo = document.getElementById(
    "temperatura-objetivo"
);

const botonesControl = document.querySelectorAll(
    "button[data-control]"
);


// ==========================================
// VARIABLES
// ==========================================

let estados = {};

let ocupado = false;

let conectado = false;

let numeroConsulta = 0;


// ==========================================
// MOSTRAR MENSAJES
// ==========================================

function mostrarMensaje(texto, tipo = "") {

    mensajeAmbiente.textContent = texto;

    mensajeAmbiente.dataset.tipo = tipo;

}


// ==========================================
// PETICIONES A FASTAPI
// ==========================================

async function solicitar(url, opciones = {}) {

    const respuesta = await fetch(url, {
        credentials: "same-origin",
        cache: "no-store",
        ...opciones
    });

    if (respuesta.status === 401) {

        window.location.replace("/login");

        throw new Error(
            "Tu sesión terminó. Inicia sesión nuevamente."
        );

    }

    const datos = await respuesta.json().catch(
        () => ({})
    );

    if (!respuesta.ok) {

        throw new Error(
            typeof datos.detail === "string"
                ? datos.detail
                : "La solicitud no pudo completarse."
        );

    }

    return datos;

}


// ==========================================
// ACTUALIZAR TEXTO DE ESTADO
// ==========================================

function mostrarEstadoDispositivo(clave, texto, activo) {

    const elemento = document.getElementById(
        "estado-" + clave
    );

    if (!elemento) {
        return;
    }

    elemento.textContent = texto;

    elemento.classList.toggle(
        "amb-encendido",
        activo
    );

}


// ==========================================
// ACTUALIZAR BOTONES
// ==========================================

function actualizarBotones() {

    botonesControl.forEach(boton => {

        const clave = boton.dataset.clave;

        const control = boton.dataset.control;

        const estado = estados[clave];

        let deshabilitado = (
            ocupado ||
            !conectado ||
            !estado
        );

        if (estado) {

            // Encender/apagar o abrir/cerrar
            if (control === "alternar") {

                if (clave === "puerta_principal") {

                    boton.textContent = estado.abierta
                        ? "Cerrar puerta"
                        : "Abrir puerta";

                } else {

                    boton.textContent = estado.encendido
                        ? "Apagar"
                        : "Encender";

                }

            }

            // Controles del aire acondicionado
            if (clave === "aire_acondicionado") {

                if (
                    ["aumentar", "disminuir", "establecer"]
                        .includes(control)
                ) {

                    if (!estado.encendido) {
                        deshabilitado = true;
                    }

                }

                if (
                    control === "aumentar" &&
                    estado.temperatura >= 30
                ) {
                    deshabilitado = true;
                }

                if (
                    control === "disminuir" &&
                    estado.temperatura <= 16
                ) {
                    deshabilitado = true;
                }

            }

            // Controles del ventilador
            if (clave === "ventilador") {

                if (
                    ["aumentar", "disminuir"]
                        .includes(control)
                ) {

                    if (!estado.encendido) {
                        deshabilitado = true;
                    }

                }

                if (
                    control === "aumentar" &&
                    estado.velocidad >= 3
                ) {
                    deshabilitado = true;
                }

                if (
                    control === "disminuir" &&
                    estado.velocidad <= 0
                ) {
                    deshabilitado = true;
                }

            }

        }

        boton.disabled = deshabilitado;

    });

    const aire = estados["aire_acondicionado"];

    temperaturaObjetivo.disabled = (
        ocupado ||
        !conectado ||
        !aire ||
        !aire.encendido
    );

    botonActualizar.disabled = ocupado;

}


// ==========================================
// DIBUJAR LOS ESTADOS
// ==========================================

function pintarDispositivos() {

    const luzSala = estados["luz_sala"];

    const luzHabitacion = estados["luz_habitacion"];

    const aire = estados["aire_acondicionado"];

    const ventilador = estados["ventilador"];

    const puerta = estados["puerta_principal"];


    // Luz de sala
    if (luzSala) {

        mostrarEstadoDispositivo(
            "luz_sala",
            luzSala.encendido ? "Encendida" : "Apagada",
            luzSala.encendido
        );

    }


    // Luz del dormitorio
    if (luzHabitacion) {

        mostrarEstadoDispositivo(
            "luz_habitacion",
            luzHabitacion.encendido
                ? "Encendida"
                : "Apagada",
            luzHabitacion.encendido
        );

    }


    // Aire acondicionado
    if (aire) {

        mostrarEstadoDispositivo(
            "aire_acondicionado",
            aire.encendido ? "Encendido" : "Apagado",
            aire.encendido
        );

        document.getElementById(
            "temperatura-actual"
        ).textContent = aire.temperatura + " °C";

    }


    // Ventilador
    if (ventilador) {

        mostrarEstadoDispositivo(
            "ventilador",
            ventilador.encendido
                ? "Encendido"
                : "Apagado",
            ventilador.encendido
        );

        document.getElementById(
            "velocidad-actual"
        ).textContent = ventilador.velocidad;

    }


    // Puerta virtual
    if (puerta) {

        mostrarEstadoDispositivo(
            "puerta_principal",
            puerta.abierta ? "Abierta" : "Cerrada",
            puerta.abierta
        );

    }

    actualizarBotones();

}


// ==========================================
// CONSULTAR ESTADOS EN SQLITE
// ==========================================

async function cargarDispositivos(
    mostrarConfirmacion = false
) {

    const consultaActual = ++numeroConsulta;

    const datos = await solicitar("/dispositivos");

    if (consultaActual !== numeroConsulta) {
        return;
    }

    if (!Array.isArray(datos.dispositivos)) {

        throw new Error(
            "FastAPI devolvió un formato incorrecto."
        );

    }

    estados = {};

    for (const dispositivo of datos.dispositivos) {

        estados[dispositivo.clave] = dispositivo.estado;

    }

    conectado = true;

    pintarDispositivos();

    if (mostrarConfirmacion) {

        mostrarMensaje(
            "Estados actualizados correctamente.",
            "ok"
        );

    }

}


// ==========================================
// PREPARAR UNA ACCIÓN
// ==========================================

function construirOrden(boton) {

    const clave = boton.dataset.clave;

    const control = boton.dataset.control;

    const estado = estados[clave];

    if (!estado) {

        throw new Error(
            "No se encontró el dispositivo."
        );

    }

    let accion = control;

    let valor = null;


    // Botón principal
    if (control === "alternar") {

        if (clave === "puerta_principal") {

            accion = estado.abierta
                ? "cerrar"
                : "abrir";

        } else {

            accion = estado.encendido
                ? "apagar"
                : "encender";

        }

    }


    // Aumentar o disminuir en una unidad
    if (
        control === "aumentar" ||
        control === "disminuir"
    ) {

        valor = 1;

    }


    // Establecer una temperatura exacta
    if (control === "establecer") {

        const numero = Number(
            temperaturaObjetivo.value
        );

        if (
            temperaturaObjetivo.value.trim() === "" ||
            !Number.isInteger(numero) ||
            numero < 16 ||
            numero > 30
        ) {

            throw new Error(
                "Ingresa una temperatura entera " +
                "entre 16 y 30 °C."
            );

        }

        valor = numero;

    }

    return {
        clave: clave,
        accion: accion,
        valor: valor
    };

}


// ==========================================
// EJECUTAR ACCIÓN
// ==========================================

async function ejecutarControl(boton) {

    if (ocupado || !conectado) {
        return;
    }

    let orden;

    try {

        orden = construirOrden(boton);

    } catch (error) {

        mostrarMensaje(
            error.message,
            "error"
        );

        return;

    }

    ocupado = true;

    actualizarBotones();

    mostrarMensaje(
        "Aplicando cambio al dispositivo..."
    );

    try {

        const resultado = await solicitar(
            "/control/manual",
            {
                method: "POST",

                headers: {
                    "Content-Type": "application/json",
                    "X-Nido-Request": "frontend"
                },

                body: JSON.stringify(orden)
            }
        );

        // Recuperar el estado real desde SQLite.
        await cargarDispositivos();

        mostrarMensaje(
            resultado.respuesta,
            resultado.estado === "ejecutado"
                ? "ok"
                : ""
        );

    } catch (error) {

        mostrarMensaje(
            error.message,
            "error"
        );

    } finally {

        ocupado = false;

        actualizarBotones();

    }

}


// ==========================================
// CERRAR SESIÓN
// ==========================================

async function cerrarSesion() {

    botonSalir.disabled = true;

    try {

        await solicitar("/auth/salir", {
            method: "POST"
        });

        window.location.replace("/login");

    } catch (error) {

        mostrarMensaje(error.message, "error");

        botonSalir.disabled = false;

    }

}


// ==========================================
// INICIAR MI AMBIENTE
// ==========================================

async function iniciarAmbiente() {

    try {

        const cuenta = await solicitar(
            "/auth/estado"
        );

        if (!cuenta.autenticado) {

            window.location.replace("/login");

            return;

        }

        usuarioAmbiente.textContent = (
            "Usuario: " +
            cuenta.usuario +
            " · Apartamento " +
            cuenta.id_apartamento
        );

        await cargarDispositivos();

        mostrarMensaje(
            "Dispositivos conectados a Nido.",
            "ok"
        );

    } catch (error) {

        mostrarMensaje(error.message, "error");

    }

}


// ==========================================
// EVENTOS
// ==========================================

botonesControl.forEach(boton => {

    boton.addEventListener(
        "click",
        () => ejecutarControl(boton)
    );

});

botonActualizar.addEventListener(
    "click",
    async () => {

        if (ocupado) {
            return;
        }

        try {

            await cargarDispositivos(true);

        } catch (error) {

            mostrarMensaje(error.message, "error");

        }

    }
);

botonSalir.addEventListener(
    "click",
    cerrarSesion
);


// Sincronización periódica con SQLite.
// Útil cuando el chat cambia algún dispositivo.

setInterval(
    async () => {

        if (ocupado || document.hidden) {
            return;
        }

        try {

            await cargarDispositivos();

        } catch (error) {

            conectado = false;

            actualizarBotones();

            mostrarMensaje(
                "No se pudieron actualizar los dispositivos.",
                "error"
            );

        }

    },
    15000
);


// INICIAR

actualizarBotones();

iniciarAmbiente();


// ==========================================
// NAVEGACIÓN ENTRE HABITACIONES
// ==========================================

const pestanasAmbiente = document.querySelectorAll(
    ".amb-pestana"
);

const zonasAmbiente = document.querySelectorAll(
    ".amb-zona[data-zona]"
);

function mostrarHabitacion(zonaSeleccionada) {

    zonasAmbiente.forEach(zona => {

        zona.hidden = (
            zona.dataset.zona !== zonaSeleccionada
        );

    });

    pestanasAmbiente.forEach(boton => {

        const activa = (
            boton.dataset.zona === zonaSeleccionada
        );

        boton.classList.toggle(
            "amb-pestana-activa",
            activa
        );

        boton.setAttribute(
            "aria-pressed",
            String(activa)
        );

    });

}

pestanasAmbiente.forEach(boton => {

    boton.addEventListener("click", () => {

        mostrarHabitacion(
            boton.dataset.zona
        );

    });

});

// Mostrar el salón inicialmente.
mostrarHabitacion("sala");
