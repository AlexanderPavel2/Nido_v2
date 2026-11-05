
"use strict";

// ==========================================
// ELEMENTOS DEL FORMULARIO
// ==========================================

const formulario = document.getElementById("form-login");

const campoUsuario = document.getElementById("usuario");

const campoContrasena = document.getElementById("contrasena");

const botonLogin = document.getElementById("btn-login");

const mensajeLogin = document.getElementById("mensaje-login");


// ==========================================
// MOSTRAR MENSAJES
// ==========================================

function mostrarMensaje(texto, tipo = "") {

    mensajeLogin.textContent = texto;

    mensajeLogin.dataset.tipo = tipo;
}


// ==========================================
// COMPROBAR SI YA EXISTE UNA SESIÓN
// ==========================================

async function comprobarSesion() {

    try {

        const respuesta = await fetch("/auth/estado", {
            method: "GET",
            credentials: "same-origin",
            cache: "no-store"
        });

        if (!respuesta.ok) {
            return;
        }

        const datos = await respuesta.json();

        if (datos.autenticado === true) {
            window.location.replace("/panel");
        }

    } catch (error) {

        console.warn(
            "No se pudo consultar la sesión."
        );
    }
}


// ==========================================
// INICIAR SESIÓN LOCAL
// ==========================================

async function iniciarSesion(evento) {

    evento.preventDefault();

    const usuario = campoUsuario.value.trim();

    const contrasena = campoContrasena.value;

    if (!usuario || !contrasena) {

        mostrarMensaje(
            "Ingresa tu usuario y contraseña.",
            "error"
        );

        return;
    }

    botonLogin.disabled = true;

    botonLogin.textContent = "Ingresando...";

    mostrarMensaje("Verificando credenciales...");

    try {

        const respuesta = await fetch("/auth/local", {

            method: "POST",

            credentials: "same-origin",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify({
                usuario: usuario,
                contrasena: contrasena
            })

        });

        const datos = await respuesta.json();

        if (!respuesta.ok) {

            mostrarMensaje(
                typeof datos.detail === "string"
                    ? datos.detail
                    : "No se pudo iniciar sesión.",
                "error"
            );

            return;
        }

        if (datos.estado !== "autenticado") {

            mostrarMensaje(
                "No se pudo verificar el acceso.",
                "error"
            );

            return;
        }

        // No conservar la contraseña en el formulario.
        campoContrasena.value = "";

        mostrarMensaje(
            "Inicio de sesión correcto.",
            "ok"
        );

        window.location.replace("/panel");

    } catch (error) {

        mostrarMensaje(
            "No se pudo conectar con FastAPI.",
            "error"
        );

    } finally {

        botonLogin.disabled = false;

        botonLogin.textContent = "Iniciar sesión";
    }
}


// ==========================================
// EVENTOS
// ==========================================

formulario.addEventListener(
    "submit",
    iniciarSesion
);

comprobarSesion();
