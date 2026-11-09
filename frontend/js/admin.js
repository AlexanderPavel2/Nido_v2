
"use strict";

// ==========================================
// NIDO - PANEL ADMINISTRATIVO
// ==========================================

const $ = (id) => document.getElementById(id);

let ocupado = false;


// ==========================================
// CONSULTAS A FASTAPI
// ==========================================

async function solicitar(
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

        window.location.replace(
            "/admin/login"
        );

        throw new Error(
            "La sesión administrativa terminó."
        );

    }

    const datos = await respuesta.json().catch(
        () => ({})
    );

    if (!respuesta.ok) {

        throw new Error(
            typeof datos.detail === "string"
                ? datos.detail
                : "Error HTTP " + respuesta.status
        );

    }

    return datos;

}


// ==========================================
// MOSTRAR MENSAJES
// ==========================================

function mostrarMensaje(
    texto,
    error = false
) {

    const elemento = $(
        "admin-registro-mensaje"
    );

    elemento.textContent = texto;

    elemento.className = (
        error
            ? "admin-mensaje error"
            : "admin-mensaje ok"
    );

}


// ==========================================
// CONSULTAR SESIÓN
// ==========================================

async function comprobarSesion() {

    try {

        const datos = await solicitar(
            "/admin/estado"
        );

        $("admin-nombre").textContent = (
            "Administrador: " + datos.usuario
        );

    } catch (error) {

        $("admin-nombre").textContent = (
            "Sesión no disponible"
        );

    }

}


// ==========================================
// MOSTRAR RESULTADO DEL REGISTRO
// ==========================================

function mostrarClienteCreado(cliente) {

    const contenedor = $(
        "admin-datos-creados"
    );

    contenedor.replaceChildren();

    const campos = [
        ["Cliente", cliente.nombre_cliente],
        ["ID cliente", cliente.id_cliente],
        [
            "Código de apartamento",
            cliente.codigo_apartamento
        ],
        [
            "ID apartamento",
            cliente.id_apartamento
        ],
        ["Usuario", cliente.usuario],
        [
            "Dispositivos creados",
            cliente.dispositivos_creados
        ]
    ];

    for (const [nombre, valor] of campos) {

        const fila = document.createElement(
            "div"
        );

        fila.className = "admin-resumen-fila";

        const etiqueta = document.createElement(
            "span"
        );

        etiqueta.textContent = nombre;

        const contenido = document.createElement(
            "strong"
        );

        contenido.textContent = String(
            valor
        );

        fila.append(
            etiqueta,
            contenido
        );

        contenedor.append(fila);

    }

    $("admin-resultado").hidden = false;

}


// ==========================================
// REGISTRAR CLIENTE
// ==========================================

$("form-registrar-cliente").addEventListener(
    "submit",
    async (evento) => {

        evento.preventDefault();

        if (ocupado) {
            return;
        }

        const contrasena = $(
            "cuenta-contrasena"
        ).value;

        const confirmacion = $(
            "cuenta-confirmacion"
        ).value;

        if (contrasena !== confirmacion) {

            mostrarMensaje(
                "Las contraseñas no coinciden.",
                true
            );

            return;
        }

        if (contrasena.length < 12) {

            mostrarMensaje(
                "La contraseña debe tener "
                + "al menos 12 caracteres.",
                true
            );

            return;
        }

        const registro = {

            nombre_cliente: $(
                "cliente-nombre"
            ).value.trim(),

            correo: $(
                "cliente-correo"
            ).value.trim() || null,

            telefono: $(
                "cliente-telefono"
            ).value.trim() || null,

            codigo_apartamento: $(
                "apartamento-codigo"
            ).value.trim().toUpperCase(),

            nombre_apartamento: $(
                "apartamento-nombre"
            ).value.trim(),

            usuario: $(
                "cuenta-usuario"
            ).value.trim(),

            contrasena_inicial: contrasena
        };

        ocupado = true;

        $("admin-btn-registrar").disabled = true;

        mostrarMensaje(
            "Registrando cliente y apartamento..."
        );

        try {

            const datos = await solicitar(
                "/admin/clientes/registrar",
                {
                    method: "POST",

                    headers: {
                        "Content-Type": "application/json",
                        "X-Nido-Request": "frontend"
                    },

                    body: JSON.stringify(
                        registro
                    )
                }
            );

            mostrarClienteCreado(
                datos.cliente
            );

            mostrarMensaje(
                "Cliente registrado correctamente."
            );

            // Limpiar los campos, especialmente
            // los de contraseña.
            $("form-registrar-cliente").reset();

        } catch (error) {

            mostrarMensaje(
                error.message,
                true
            );

        } finally {

            ocupado = false;

            $("admin-btn-registrar").disabled = false;

        }

    }
);


// ==========================================
// CERRAR SESIÓN
// ==========================================

$("admin-btn-salir").addEventListener(
    "click",
    async () => {

        if (ocupado) {
            return;
        }

        try {

            await solicitar(
                "/admin/auth/salir",
                {
                    method: "POST",

                    headers: {
                        "X-Nido-Request": "frontend"
                    }
                }
            );

            window.location.replace(
                "/admin/login"
            );

        } catch (error) {

            mostrarMensaje(
                error.message,
                true
            );

        }

    }
);


// ==========================================
// INICIAR PANEL
// ==========================================

comprobarSesion();
