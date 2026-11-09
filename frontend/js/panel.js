
"use strict";

// ==========================================
// NIDO 2.0 - ASISTENTE IA WEB
// ==========================================

const $ = (id) => document.getElementById(id);

const form = $("form-chat");

const entrada = $("chat-entrada");

const enviar = $("chat-enviar");

const mensajesEl = $("chat-mensajes");

const bienvenida = $("chat-bienvenida");

const estadoEl = $("chat-estado");

let cuenta = null;

let sesionId = "";

let mensajes = [];

let ocupado = false;

let claves = null;


// ==========================================
// MENSAJE INICIAL DE NIDO
// ==========================================

const SALUDO_INICIAL =
    "¡Hola! Soy Nido, tu asistente virtual. " +
    "Puedo ayudarte a controlar las luces, " +
    "la temperatura y otros dispositivos " +
    "de tu hogar. También podemos conversar. " +
    "¿Qué te gustaría hacer hoy?";


// ==========================================
// MOSTRAR ESTADO
// ==========================================

function informar(
    texto = "",
    error = false
) {

    estadoEl.textContent = texto;

    estadoEl.classList.toggle(
        "error",
        error
    );

}


// ==========================================
// DISPONIBILIDAD DE LOS CONTROLES
// ==========================================

function disponibilidad() {

    entrada.disabled = !cuenta || ocupado;

    enviar.disabled = (
        !cuenta ||
        ocupado ||
        !entrada.value.trim()
    );

    document.querySelectorAll(
        "[data-ejemplo]"
    ).forEach(boton => {

        boton.disabled = !cuenta || ocupado;

    });

}


// ==========================================
// MOSTRAR UN MENSAJE
// ==========================================

function agregarBurbuja(
    rol,
    texto
) {

    const fila = document.createElement(
        "div"
    );

    fila.className = (
        `fila-mensaje ${rol === "usuario"
            ? "fila-usuario"
            : "fila-nido"
        }`
    );

    const burbuja = document.createElement(
        "p"
    );

    burbuja.className = "burbuja";

    // Evitar interpretar HTML de la API.
    burbuja.textContent = texto;

    fila.append(burbuja);

    mensajesEl.append(fila);

    bienvenida.hidden = (
        mensajes.length > 0
    );

    const scroll = $("chat-scroll");

    scroll.scrollTop = scroll.scrollHeight;

}


// ==========================================
// AGREGAR UN MENSAJE AL HISTORIAL VISUAL
// ==========================================

function agregarMensaje(
    rol,
    texto
) {

    mensajes.push({
        rol,
        texto
    });

    // Máximo 60 mensajes en esta pestaña.
    mensajes = mensajes.slice(-60);

    agregarBurbuja(
        rol,
        texto
    );

    if (claves) {

        sessionStorage.setItem(
            claves.mensajes,
            JSON.stringify(mensajes)
        );

    }

}


// ==========================================
// RECUPERAR CONVERSACIÓN
// ==========================================

function iniciarConversacionLocal() {

    const cuentaId = (
        `${cuenta.id_apartamento}_` +
        cuenta.usuario
    );

    claves = {
        sesion: `nido2_sesion_${cuentaId}`,

        mensajes: `nido2_mensajes_${cuentaId}`
    };

    sesionId = (
        sessionStorage.getItem(
            claves.sesion
        ) || ""
    );

    if (
        !/^[a-zA-Z0-9_-]{8,64}$/.test(
            sesionId
        )
    ) {

        sesionId = crypto.randomUUID().replaceAll(
            "-",
            ""
        );

        sessionStorage.setItem(
            claves.sesion,
            sesionId
        );

    }

    try {

        const anterior = JSON.parse(
            sessionStorage.getItem(
                claves.mensajes
            ) || "[]"
        );

        mensajes = Array.isArray(anterior)
            ? anterior.filter(
                mensaje => (
                    ["usuario", "nido"].includes(
                        mensaje.rol
                    )
                    && typeof mensaje.texto === "string"
                )
            ).slice(-60)
            : [];

    } catch {

        mensajes = [];

    }

    mensajesEl.replaceChildren();

    bienvenida.hidden = (
        mensajes.length > 0
    );

    mensajes.forEach(mensaje => {

        agregarBurbuja(
            mensaje.rol,
            mensaje.texto
        );

    });

        // Saludar solamente cuando no existen mensajes.
    if (mensajes.length === 0) {

        agregarMensaje(
        "nido",
        SALUDO_INICIAL
        );

    }

}


// ==========================================
// PETICIONES A FASTAPI
// ==========================================

async function leerJson(
    url,
    opciones = {}
) {

    const respuesta = await fetch(
        url,
        {
            credentials: "same-origin",

            cache: "no-store",

            ...opciones
        }
    );

    if (respuesta.status === 401) {

        location.replace("/login");

        throw new Error(
            "La sesión ha expirado."
        );

    }

    const datos = await respuesta.json().catch(
        () => ({})
    );

    if (!respuesta.ok) {

        throw new Error(
            typeof datos.detail === "string"
                ? datos.detail
                : `Error HTTP ${respuesta.status}`
        );

    }

    return datos;

}


// ==========================================
// CONSULTAR RESUMEN DEL HOGAR
// ==========================================

async function cargarResumen() {

    if (!cuenta) {
        return;
    }

    try {

        const datos = await leerJson(
            "/dispositivos"
        );

        const contenedor = $(
            "resumen-dispositivos"
        );

        const nombres = {
            luz_sala: "Luz de sala",

            luz_habitacion: "Luz de habitación",

            aire_acondicionado: "Aire acondicionado",

            ventilador: "Ventilador",

            puerta_principal: "Puerta principal"
        };

        contenedor.replaceChildren();

        for (
            const dispositivo
            of datos.dispositivos
        ) {

            const fila = document.createElement(
                "div"
            );

            fila.className = "resumen-fila";

            const titulo = document.createElement(
                "strong"
            );

            titulo.textContent = (
                nombres[dispositivo.clave]
                || dispositivo.clave
            );

            const lectura = document.createElement(
                "span"
            );

            const estado = dispositivo.estado;

            if (
                dispositivo.clave ===
                "aire_acondicionado"
            ) {

                lectura.textContent = (
                    estado.encendido
                        ? `${estado.temperatura} °C`
                        : "Apagado"
                );

            } else if (
                dispositivo.clave === "ventilador"
            ) {

                lectura.textContent = (
                    estado.encendido
                        ? `Nivel ${estado.velocidad}`
                        : "Apagado"
                );

            } else if (
                dispositivo.clave ===
                "puerta_principal"
            ) {

                lectura.textContent = (
                    estado.abierta
                        ? "Abierta"
                        : "Cerrada"
                );

            } else {

                lectura.textContent = (
                    estado.encendido
                        ? "Encendida"
                        : "Apagada"
                );

            }

            fila.append(
                titulo,
                lectura
            );

            contenedor.append(fila);

        }

    } catch (error) {

        $("resumen-dispositivos").textContent = (
            "No se pudieron consultar ",
            "los dispositivos."
        );

    }

}


// ==========================================
// ENVIAR MENSAJE
// ==========================================

async function enviarMensaje(
    textoElegido = null
) {

    if (ocupado || !cuenta) {
        return;
    }

    const texto = (
        textoElegido ?? entrada.value
    ).trim();

    if (
        !texto ||
        texto.length > 500
    ) {
        return;
    }

    ocupado = true;

    entrada.value = "";

    disponibilidad();

    agregarMensaje(
        "usuario",
        texto
    );

    informar(
        "Nido está interpretando tu instrucción..."
    );

    try {

        const datos = await leerJson(
            "/asistente/conversar",
            {
                method: "POST",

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

        agregarMensaje(
            "nido",

            typeof datos.respuesta === "string"
                ? datos.respuesta
                : "Solicitud recibida."
        );

        informar(
            datos.estado === "requiere_aclaracion"
                ? "Espero tu aclaración."
                : ""
        );

        await cargarResumen();

    } catch (error) {

        agregarMensaje(
            "nido",
            "No pude procesar la solicitud: " +
            error.message
        );

        informar(
            "Revisa la conexión con FastAPI u Ollama.",
            true
        );

    } finally {

        ocupado = false;

        disponibilidad();

        entrada.focus();

    }

}


// ==========================================
// NUEVA CONVERSACIÓN
// ==========================================

function nuevaConversacion() {

    if (ocupado || !cuenta) {
        return;
    }

    sesionId = crypto.randomUUID().replaceAll(
        "-",
        ""
    );

    sessionStorage.setItem(
        claves.sesion,
        sesionId
    );

    mensajes = [];

    mensajesEl.replaceChildren();

    bienvenida.hidden = false;

    sessionStorage.removeItem(
        claves.mensajes
    );

        agregarMensaje(
        "nido",
        SALUDO_INICIAL
    );

    informar(
        "Nueva conversación iniciada."
    );

    entrada.focus();

}


// ==========================================
// CERRAR SESIÓN
// ==========================================


async function salir() {

    if (ocupado) {
        return;
    }

    try {

        await leerJson(
            "/auth/salir",
            {
                method: "POST"
            }
        );

        if (cuenta) {

            const id = (
                `${cuenta.id_apartamento}_` +
                cuenta.usuario
            );

            sessionStorage.removeItem(
                `nido2_sesion_${id}`
            );

            sessionStorage.removeItem(
                `nido2_mensajes_${id}`
            );

        }

        location.replace("/login");

    } catch (error) {

        mensaje(
            error.message,
            true
        );

    }

}

// ==========================================
// INICIAR PANEL
// ==========================================

async function comenzar() {

    try {

        cuenta = await leerJson(
            "/auth/estado"
        );

        $("usuario-actual").textContent = (
            cuenta.usuario
        );

        $("apartamento-actual").textContent = (
            `Apartamento ${cuenta.id_apartamento}`
        );

        iniciarConversacionLocal();

        disponibilidad();

        await cargarResumen();

    } catch (error) {

        informar(
            error.message,
            true
        );

    }

}


// ==========================================
// EVENTOS
// ==========================================

form.addEventListener(
    "submit",
    evento => {

        evento.preventDefault();

        enviarMensaje();

    }
);


entrada.addEventListener(
    "input",
    disponibilidad
);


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


$("btn-nueva").addEventListener(
    "click",
    nuevaConversacion
);


$("btn-salir").addEventListener(
    "click",
    salir
);


document.querySelectorAll(
    "[data-ejemplo]"
).forEach(boton => {

    boton.addEventListener(
        "click",
        () => enviarMensaje(
            boton.dataset.ejemplo
        )
    );

});


// Actualizar estados cada 15 segundos.
setInterval(
    () => {

        if (
            cuenta &&
            !document.hidden
        ) {

            cargarResumen();

        }

    },
    15000
);


// INICIO

disponibilidad();

comenzar();
