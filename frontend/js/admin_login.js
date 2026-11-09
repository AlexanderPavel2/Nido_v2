
"use strict";

// ==========================================
// NIDO - LOGIN ADMINISTRATIVO
// ==========================================

const formulario = document.getElementById(
    "form-admin-login"
);

const mensaje = document.getElementById(
    "admin-login-mensaje"
);

const boton = document.getElementById(
    "admin-btn-ingresar"
);


// ==========================================
// ENVIAR CREDENCIALES
// ==========================================

formulario.addEventListener(
    "submit",
    async (evento) => {

        evento.preventDefault();

        boton.disabled = true;
        boton.textContent = "Ingresando...";

        mensaje.textContent = "";
        mensaje.className = "admin-mensaje";

        const usuario = document.getElementById(
            "admin-usuario"
        ).value.trim();

        const contrasena = document.getElementById(
            "admin-contrasena"
        ).value;

        try {

            const respuesta = await fetch(
                "/admin/auth/login",
                {
                    method: "POST",

                    credentials: "same-origin",

                    headers: {
                        "Content-Type": "application/json",
                        "X-Nido-Request": "frontend"
                    },

                    body: JSON.stringify({
                        usuario,
                        contrasena
                    })
                }
            );

            const datos = await respuesta.json().catch(
                () => ({})
            );

            if (!respuesta.ok) {

                throw new Error(
                    typeof datos.detail === "string"
                        ? datos.detail
                        : "No se pudo iniciar sesión."
                );

            }

            window.location.replace(
                "/admin"
            );

        } catch (error) {

            mensaje.textContent = error.message;
            mensaje.classList.add("error");

            boton.disabled = false;
            boton.textContent = "Ingresar";

        }

    }
);
