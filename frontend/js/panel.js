
"use strict";

// ==========================================
// NIDO 2.0 - ASISTENTE IA WEB
// ==========================================

// ELEMENTOS DE LA INTERFAZ

const usuarioActual = document.getElementById(
    "usuario-actual"
);

const apartamentoActual = document.getElementById(
    "apartamento-actual"
);

const botonSalir = document.getElementById(
    "btn-salir"
);

const botonNueva = document.getElementById(
    "btn-nueva-conversacion"
);

const formulario = document.getElementById(
    "chat-formulario"
);

const entrada = document.getElementById(
    "chat-entrada"
);

const botonEnviar = document.getElementById(
    "chat-enviar"
);

const contenedorMensajes = document.getElementById(
    "chat-mensajes"
);

const bienvenida = document.getElementById(
    "nido-bienvenida"
);

const sugerencias = document.getElementById(
    "chat-sugerencias"
);

const cuerpoChat = document.querySelector(
    ".nido-chat-cuerpo"
);

const estadoChat = document.getElementById(
    "chat-estado"
);


// ==========================================
// ESTADO DE LA APLICACIÓN
// ==========================================

let cuentaActiva = null;

let sesionId = null;

let mensajes = [];

let enviando = false;

let clavesAlmacenamiento = null;


// ==========================================
// GENERAR IDENTIFICADOR DE CONVERSACIÓN
// ==========================================

function generarSesionId() {

    return crypto.randomUUID().replaceAll("-", "");

}


// ==========================================
// MOSTRAR ESTADO
// ==========================================

function mostrarEstado(mensaje = "", tipo = "") {

    estadoChat.textContent = mensaje;

    estadoChat.dataset.tipo = tipo;

}


// ==========================================
// ACTIVAR O DESACTIVAR EL FORMULARIO
// ==========================================

function actualizarFormulario() {

    const disponible = cuentaActiva !== null && !enviando;

    entrada.disabled = !disponible;

    botonEnviar.disabled = (
        !disponible ||
        entrada.value.trim().length === 0
    );

    document.querySelectorAll(
        ".nido-sugerencia"
    ).forEach(boton => {

        boton.disabled = !disponible;

    });

}


// ==========================================
// GUARDAR MENSAJES DE ESTA PESTAÑA
// ==========================================

function guardarMensajes() {

    if (!clavesAlmacenamiento) {
        return;
    }

    // Guardamos un máximo de 60 mensajes visibles.
    mensajes = mensajes.slice(-60);

    sessionStorage.setItem(
        clavesAlmacenamiento.mensajes,
        JSON.stringify(mensajes)
    );

}


// ==========================================
// DIBUJAR UN MENSAJE
// ==========================================

function dibujarMensaje(rol, texto) {

    const fila = document.createElement("div");

    fila.className = (
        rol === "usuario"
            ? "nido-fila-mensaje nido-fila-usuario"
            : "nido-fila-mensaje nido-fila-asistente"
    );

    const icono = document.createElement("span");

    icono.className = "nido-mensaje-icono";

    icono.textContent = (
        rol === "usuario" ? "●" : "✦"
    );

    const burbuja = document.createElement("div");

    burbuja.className = "nido-mensaje-burbuja";

    // textContent evita interpretar HTML del usuario.
    burbuja.textContent = texto;

    fila.appendChild(icono);

    fila.appendChild(burbuja);

    contenedorMensajes.appendChild(fila);

    requestAnimationFrame(() => {

        cuerpoChat.scrollTop = cuerpoChat.scrollHeight;

    });

}


// ==========================================
// AGREGAR UN MENSAJE
// ==========================================

function agregarMensaje(rol, texto) {

    mensajes.push({
        rol: rol,
        texto: texto
    });

    dibujarMensaje(rol, texto);

    guardarMensajes();

    actualizarBienvenida();

}


// ==========================================
// MOSTRAR U OCULTAR BIENVENIDA
// ==========================================

function actualizarBienvenida() {

    const chatVacio = mensajes.length === 0;

    bienvenida.hidden = !chatVacio;

    sugerencias.hidden = !chatVacio;

}


// ==========================================
// RECUPERAR CONVERSACIÓN DE ESTA PESTAÑA
// ==========================================

function recuperarConversacion() {

    const identificador = (
        cuentaActiva.id_apartamento +
        "_" +
        cuentaActiva.usuario
    );

    clavesAlmacenamiento = {
        sesion: "nido2_sesion_" + identificador,
        mensajes: "nido2_mensajes_" + identificador
    };

    sesionId = sessionStorage.getItem(
        clavesAlmacenamiento.sesion
    );

    if (
        !sesionId ||
        !/^[a-zA-Z0-9_-]{8,64}$/.test(sesionId)
    ) {

        sesionId = generarSesionId();

        sessionStorage.setItem(
            clavesAlmacenamiento.sesion,
            sesionId
        );

    }

    try {

        const guardados = JSON.parse(
            sessionStorage.getItem(
                clavesAlmacenamiento.mensajes
            ) || "[]"
        );

        mensajes = Array.isArray(guardados)
            ? guardados.filter(
                m => (
                    ["usuario", "asistente"].includes(m.rol) &&
                    typeof m.texto === "string"
                )
            ).slice(-60)
            : [];

    } catch {

        mensajes = [];

    }

    contenedorMensajes.replaceChildren();

    mensajes.forEach(m => {

        dibujarMensaje(m.rol, m.texto);

    });

    actualizarBienvenida();

}


// ==========================================
// VALIDAR SESIÓN DE FASTAPI
// ==========================================

async function cargarSesion() {

    mostrarEstado("Verificando sesión...");

    try {

        const respuesta = await fetch("/auth/estado", {
            credentials: "same-origin",
            cache: "no-store"
        });

        if (respuesta.status === 401) {

            window.location.replace("/login");

            return;

        }

        if (!respuesta.ok) {

            throw new Error(
                "No se pudo verificar la sesión."
            );

        }

        const datos = await respuesta.json();

        if (datos.autenticado !== true) {

            window.location.replace("/login");

            return;

        }

        cuentaActiva = datos;

        usuarioActual.textContent = datos.usuario;

        apartamentoActual.textContent = (
            "Apartamento " + datos.id_apartamento
        );

        recuperarConversacion();

        actualizarResumenHogar();

        mostrarEstado("");

        actualizarFormulario();

        entrada.focus();

    } catch (error) {

        mostrarEstado(error.message, "error");

    }

}


// ==========================================
// EXTRAER MENSAJE DE ERROR DE FASTAPI
// ==========================================

function obtenerDetalleError(datos, codigo) {

    if (
        datos &&
        typeof datos.detail === "string"
    ) {

        return datos.detail;

    }

    return (
        "No se pudo procesar la solicitud. " +
        "Error HTTP " + codigo + "."
    );

}


// ==========================================
// ENVIAR MENSAJE AL ASISTENTE
// ==========================================

async function enviarMensaje(mensajeManual = null) {

    if (!cuentaActiva || enviando) {
        return;
    }

    const texto = (
        mensajeManual === null
            ? entrada.value
            : mensajeManual
    ).trim();

    if (!texto || texto.length > 500) {
        return;
    }

    enviando = true;

    entrada.value = "";

    actualizarFormulario();

    agregarMensaje("usuario", texto);

    mostrarEstado("Nido está procesando tu instrucción...");

    try {

        const respuesta = await fetch(
            "/asistente/conversar",
            {
                method: "POST",

                credentials: "same-origin",

                cache: "no-store",

                headers: {
                    "Content-Type": "application/json",
                    "X-Nido-Request": "frontend"
                },

                body: JSON.stringify({
                    sesion_id: sesionId,
                    mensaje: texto
                })
            }
        );

        if (respuesta.status === 401) {

            window.location.replace("/login");

            return;

        }

        const datos = await respuesta.json();

        if (!respuesta.ok) {

            throw new Error(
                obtenerDetalleError(
                    datos,
                    respuesta.status
                )
            );

        }

        const mensajeRespuesta = (
            typeof datos.respuesta === "string"
                ? datos.respuesta
                : "He procesado tu solicitud."
        );

        agregarMensaje(
            "asistente",
            mensajeRespuesta
        );

        // Resultado de la operación
        if (datos.estado === "requiere_aclaracion") {

            mostrarEstado(
                "Nido necesita una aclaración.",
                "aviso"
            );

        } else if (datos.estado === "no_ejecutado") {

            mostrarEstado(
                "No se ejecutó la instrucción.",
                "aviso"
            );

        } else {

            mostrarEstado("");

        }

    } catch (error) {

        agregarMensaje(
            "asistente",
            "No pude completar la solicitud. " +
            error.message
        );

        mostrarEstado(
            "Se produjo un error al procesar la orden.",
            "error"
        );

    } finally {

        enviando = false;

        actualizarFormulario();

        entrada.focus();

    }

}


// ==========================================
// CREAR UNA NUEVA CONVERSACIÓN
// ==========================================

function nuevaConversacion() {

    if (enviando || !cuentaActiva) {
        return;
    }

    sesionId = generarSesionId();

    sessionStorage.setItem(
        clavesAlmacenamiento.sesion,
        sesionId
    );

    mensajes = [];

    guardarMensajes();

    contenedorMensajes.replaceChildren();

    actualizarBienvenida();

    entrada.value = "";

    mostrarEstado(
        "Nueva conversación creada."
    );

    actualizarFormulario();

    entrada.focus();

}


// ==========================================
// CERRAR SESIÓN
// ==========================================

async function cerrarSesion() {

    botonSalir.disabled = true;

    try {

        const respuesta = await fetch("/auth/salir", {
            method: "POST",
            credentials: "same-origin"
        });

        if (!respuesta.ok) {
            throw new Error(
                "No se pudo cerrar la sesión."
            );
        }

        if (clavesAlmacenamiento) {

            sessionStorage.removeItem(
                clavesAlmacenamiento.sesion
            );

            sessionStorage.removeItem(
                clavesAlmacenamiento.mensajes
            );

        }

        window.location.replace("/login");

    } catch (error) {

        mostrarEstado(error.message, "error");

        botonSalir.disabled = false;

    }

}


// ==========================================
// EVENTOS
// ==========================================

// Botón Enviar y tecla Enter
formulario.addEventListener(
    "submit",
    evento => {

        evento.preventDefault();

        enviarMensaje();

    }
);

// Enter envía; Shift + Enter crea una línea nueva.
entrada.addEventListener(
    "keydown",
    evento => {

        if (
            evento.key === "Enter" &&
            !evento.shiftKey &&
            !evento.isComposing
        ) {

            evento.preventDefault();

            enviarMensaje();

        }

    }
);

// Habilitar el botón al escribir
entrada.addEventListener(
    "input",
    actualizarFormulario
);

// Sugerencias rápidas
document.querySelectorAll(
    ".nido-sugerencia"
).forEach(boton => {

    boton.addEventListener(
        "click",
        () => {

            enviarMensaje(
                boton.dataset.mensaje
            );

        }
    );

});

// Conversación nueva
botonNueva.addEventListener(
    "click",
    nuevaConversacion
);

// Cerrar sesión
botonSalir.addEventListener(
    "click",
    cerrarSesion
);


// ==========================================
// INICIALIZAR PANEL
// ==========================================

actualizarFormulario();

cargarSesion();


// ==========================================
// RESUMEN DE DISPOSITIVOS DEL HOGAR
// ==========================================

async function actualizarResumenHogar() {

    const contenedor = document.getElementById(
        "nido-resumen-dispositivos"
    );

    if (!contenedor || !cuentaActiva) {
        return;
    }

    try {

        const respuesta = await fetch("/dispositivos", {
            credentials: "same-origin",
            cache: "no-store"
        });

        if (!respuesta.ok) {
            return;
        }

        const datos = await respuesta.json();

        const nombres = {
            luz_sala: "Luz de sala",
            luz_habitacion: "Luz de habitación",
            aire_acondicionado: "Aire acondicionado",
            ventilador: "Ventilador",
            puerta_principal: "Puerta principal"
        };

        contenedor.replaceChildren();

        for (const dispositivo of datos.dispositivos) {

            const fila = document.createElement("div");

            fila.className = "nido-hogar-dispositivo";

            const nombre = document.createElement("strong");

            nombre.textContent = (
                nombres[dispositivo.clave]
                || dispositivo.clave
            );

            const valor = document.createElement("span");

            const estado = dispositivo.estado;

            if (dispositivo.clave === "aire_acondicionado") {

                valor.textContent = estado.encendido
                    ? `${estado.temperatura} °C`
                    : "Apagado";

            } else if (dispositivo.clave === "ventilador") {

                valor.textContent = estado.encendido
                    ? `Velocidad ${estado.velocidad}`
                    : "Apagado";

            } else if (dispositivo.clave === "puerta_principal") {

                valor.textContent = estado.abierta
                    ? "Abierta"
                    : "Cerrada";

            } else {

                valor.textContent = estado.encendido
                    ? "Encendida"
                    : "Apagada";

            }

            fila.appendChild(nombre);
            fila.appendChild(valor);

            contenedor.appendChild(fila);

        }

    } catch (error) {

        console.warn(
            "No se pudo actualizar el resumen del hogar."
        );

    }

}


// Sincronizar el resumen después de usar el chat.
setInterval(() => {

    if (!document.hidden && cuentaActiva) {
        actualizarResumenHogar();
    }

}, 15000);

