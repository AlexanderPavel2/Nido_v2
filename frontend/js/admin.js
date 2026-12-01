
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

            // Incluir el nuevo cliente en el listado.
            await cargarClientes();
            
            // Actualizar estadísticas del negocio.
            await cargarResumenAdmin();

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
// NIDO - GESTIÓN DE CLIENTES EXISTENTES
// ==========================================

let gestionOcupada = false;

// Relaciona cada cuenta con los datos del cliente
// para poder editarla desde su tarjeta.
const clientesPorCuenta = new Map();

// ==========================================
// MENSAJES DEL MÓDULO DE GESTIÓN
// ==========================================

function informarGestion(
    texto,
    error = false
) {

    const mensaje = $("admin-gestion-mensaje");

    mensaje.textContent = texto;

    mensaje.className = (
        error
            ? "admin-mensaje error"
            : "admin-mensaje"
    );

}


// ==========================================
// CREAR ELEMENTOS SEGUROS
// ==========================================

function crearElementoAdmin(
    etiqueta,
    clase = "",
    texto = ""
) {

    const nodo = document.createElement(
        etiqueta
    );

    if (clase) {
        nodo.className = clase;
    }

    nodo.textContent = String(texto);

    return nodo;

}


// ==========================================
// CREAR BOTÓN DE GESTIÓN
// ==========================================

function crearBotonGestion(
    texto,
    idCuenta,
    accion,
    clase = ""
) {

    const boton = crearElementoAdmin(
        "button",
        "admin-boton-secundario " + clase,
        texto
    );

    boton.type = "button";

    boton.dataset.idCuenta = String(
        idCuenta
    );

    boton.dataset.accion = accion;

    boton.disabled = gestionOcupada;

    return boton;

}


// ==========================================
// DIBUJAR LISTADO DE CLIENTES
// ==========================================

function pintarClientes(clientes) {

    const contenedor = $(
        "admin-clientes-listado"
    );

    contenedor.replaceChildren();

        clientesPorCuenta.clear();

    $("admin-total-clientes").textContent = (
        clientes.length + " resultados"
    );

    if (clientes.length === 0) {

        contenedor.append(
            crearElementoAdmin(
                "p",
                "admin-lista-vacia",
                "No se encontraron clientes "
                + "con esos filtros."
            )
        );

        return;
    }

    for (const cliente of clientes) {

        const tarjeta = crearElementoAdmin(
            "article",
            "admin-cliente-tarjeta"
        );

        const encabezado = crearElementoAdmin(
            "div",
            "admin-cliente-encabezado"
        );

        const informacion = crearElementoAdmin(
            "div",
            "admin-cliente-informacion"
        );

        informacion.append(
            crearElementoAdmin(
                "h3",
                "",
                cliente.nombre_cliente
            )
        );

        informacion.append(
            crearElementoAdmin(
                "p",
                "",
                "Cliente #" + cliente.id_cliente
            )
        );

        const activa = (
            cliente.cuenta_activa === true
        );

        const indicador = crearElementoAdmin(
            "span",
            activa
                ? "admin-cuenta-estado activa"
                : "admin-cuenta-estado inactiva",
            cliente.id_cuenta === null
                ? "Sin cuenta"
                : activa
                    ? "Cuenta activa"
                    : "Cuenta inactiva"
        );

        encabezado.append(
            informacion,
            indicador
        );

        const detalles = crearElementoAdmin(
            "div",
            "admin-cliente-detalles"
        );

        const datos = [
            [
                "Apartamento",
                cliente.nombre_apartamento || "Sin asignar"
            ],
            [
                "Código",
                cliente.codigo_apartamento || "—"
            ],
            [
                "Usuario",
                cliente.usuario || "—"
            ],
            [
                "Correo",
                cliente.correo || "No registrado"
            ],
            [
                "Teléfono",
                cliente.telefono || "No registrado"
            ]
        ];

        for (const [nombre, valor] of datos) {

            const fila = crearElementoAdmin(
                "div",
                "admin-cliente-dato"
            );

            fila.append(
                crearElementoAdmin(
                    "span",
                    "",
                    nombre
                ),
                crearElementoAdmin(
                    "strong",
                    "",
                    valor
                )
            );

            detalles.append(fila);

        }

        tarjeta.append(
            encabezado,
            detalles
        );

        if (cliente.id_cuenta !== null) {

            clientesPorCuenta.set(
                Number(cliente.id_cuenta),
                cliente
            );

            const acciones = crearElementoAdmin(
                "div",
                "admin-cliente-acciones"
            );

            acciones.append(
                crearBotonGestion(
                    activa
                        ? "Desactivar cuenta"
                        : "Activar cuenta",
                    cliente.id_cuenta,
                    activa
                        ? "desactivar"
                        : "activar",
                    activa ? "admin-boton-peligro" : ""
                )
            );

            acciones.append(
                crearBotonGestion(
                    "Restablecer contraseña",
                    cliente.id_cuenta,
                    "restablecer"
                )
            );

            acciones.append(
                crearBotonGestion(
                    "Editar datos",
                    cliente.id_cuenta,
                    "editar"
                )
            );

            tarjeta.append(acciones);

        }

        contenedor.append(tarjeta);

    }

}


// ==========================================
// CARGAR CLIENTES DESDE FASTAPI
// ==========================================

async function cargarClientes() {

    const parametros = new URLSearchParams({

        buscar: $("admin-busqueda").value.trim(),

        estado: $("admin-filtro-estado").value,

        limite: "100"

    });

    informarGestion(
        "Consultando clientes..."
    );

    try {

        const datos = await solicitar(
            "/admin/clientes?" + parametros.toString()
        );

        if (!Array.isArray(datos.clientes)) {

            throw new Error(
                "El servidor devolvió un listado inválido."
            );

        }

        pintarClientes(
            datos.clientes
        );

        informarGestion(
            "Listado actualizado."
        );

    } catch (error) {

        informarGestion(
            error.message,
            true
        );

    }

}


// ==========================================
// ACTIVAR O DESACTIVAR CUENTA
// ==========================================

async function cambiarEstadoCuenta(
    idCuenta,
    activar
) {

    if (gestionOcupada || ocupado) {
        return;
    }

    const accion = activar
        ? "activar"
        : "desactivar";

    const confirmado = window.confirm(
        "¿Deseas " + accion
        + " esta cuenta doméstica?"
    );

    if (!confirmado) {
        return;
    }

    gestionOcupada = true;

    informarGestion(
        "Actualizando cuenta..."
    );

    try {

        const datos = await solicitar(
            `/admin/cuentas/${idCuenta}/estado`,
            {
                method: "PATCH",

                headers: {
                    "Content-Type": "application/json",
                    "X-Nido-Request": "frontend"
                },

                body: JSON.stringify({
                    activa: activar
                })
            }
        );

        informarGestion(
            datos.cuenta.hubo_cambio
                ? "Estado de la cuenta actualizado."
                : "La cuenta ya tenía ese estado."
        );

    } catch (error) {

        informarGestion(
            error.message,
            true
        );

    } finally {

        gestionOcupada = false;

        await cargarClientes();

        await cargarResumenAdmin();

    }

}


// ==========================================
// ABRIR RESTABLECIMIENTO DE CONTRASEÑA
// ==========================================

function abrirDialogoClave(
    idCuenta,
    usuario
) {

    if (gestionOcupada || ocupado) {
        return;
    }

    $("admin-form-clave").reset();

    $("admin-cuenta-id").value = String(
        idCuenta
    );

    $("admin-cuenta-seleccionada").textContent = (
        usuario
    );

    $("admin-dialogo-mensaje").textContent = "";

    $("admin-dialogo-clave").showModal();

}


// ==========================================
// EVENTOS DEL LISTADO
// ==========================================

$("admin-clientes-listado").addEventListener(
    "click",
    async (evento) => {

        const boton = evento.target.closest(
            "button[data-accion]"
        );

        if (!boton) {
            return;
        }

        const idCuenta = Number(
            boton.dataset.idCuenta
        );

        if (
            !Number.isInteger(idCuenta)
            || idCuenta <= 0
        ) {
            return;
        }

        const accion = boton.dataset.accion;

        if (accion === "activar") {

            await cambiarEstadoCuenta(
                idCuenta,
                true
            );

        } else if (accion === "desactivar") {

            await cambiarEstadoCuenta(
                idCuenta,
                false
            );

        } else if (accion === "editar") {

            const cliente = clientesPorCuenta.get(
                idCuenta
            );

            if (cliente) {
                abrirDialogoEditar(cliente);
            }

        } else if (accion === "restablecer") {

            const tarjeta = boton.closest(
                ".admin-cliente-tarjeta"
            );

            const usuario = tarjeta.querySelectorAll(
                ".admin-cliente-dato strong"
            )[2].textContent;

            abrirDialogoClave(
                idCuenta,
                usuario
            );

        }

    }
);


// ==========================================
// EVENTO: BUSCAR CLIENTES
// ==========================================

$("admin-form-buscar").addEventListener(
    "submit",
    (evento) => {

        evento.preventDefault();

        cargarClientes();

    }
);


// ==========================================
// CANCELAR CAMBIO DE CONTRASEÑA
// ==========================================

$("admin-cancelar-clave").addEventListener(
    "click",
    () => {

        if (gestionOcupada) {
            return;
        }

        $("admin-dialogo-clave").close();

        $("admin-form-clave").reset();

    }
);


// ==========================================
// RESTABLECER CONTRASEÑA
// ==========================================

$("admin-form-clave").addEventListener(
    "submit",
    async (evento) => {

        evento.preventDefault();

        if (gestionOcupada || ocupado) {
            return;
        }

        const idCuenta = Number(
            $("admin-cuenta-id").value
        );

        const clave = $(
            "admin-clave-nueva"
        ).value;

        const confirmacion = $(
            "admin-clave-confirmar"
        ).value;

        const mensajeDialogo = $(
            "admin-dialogo-mensaje"
        );

        if (clave !== confirmacion) {

            mensajeDialogo.textContent = (
                "Las contraseñas no coinciden."
            );

            mensajeDialogo.className = (
                "admin-mensaje error"
            );

            return;
        }

        if (clave.length < 12) {

            mensajeDialogo.textContent = (
                "La contraseña debe tener "
                + "al menos 12 caracteres."
            );

            mensajeDialogo.className = (
                "admin-mensaje error"
            );

            return;
        }

        gestionOcupada = true;

        $("admin-guardar-clave").disabled = true;

        mensajeDialogo.textContent = (
            "Guardando contraseña..."
        );

        mensajeDialogo.className = "admin-mensaje";

        try {

            await solicitar(
                `/admin/cuentas/${idCuenta}/restablecer-clave`,
                {
                    method: "POST",

                    headers: {
                        "Content-Type": "application/json",
                        "X-Nido-Request": "frontend"
                    },

                    body: JSON.stringify({
                        nueva_contrasena: clave
                    })
                }
            );

            $("admin-form-clave").reset();

            $("admin-dialogo-clave").close();

            informarGestion(
                "Contraseña restablecida correctamente."
            );

        } catch (error) {

            mensajeDialogo.textContent = error.message;

            mensajeDialogo.className = (
                "admin-mensaje error"
            );

        } finally {

            gestionOcupada = false;

            $("admin-guardar-clave").disabled = false;

        }

    }
);

// Limpiar los campos al cerrar el diálogo.
$("admin-dialogo-clave").addEventListener(
    "close",
    () => {

        $("admin-form-clave").reset();

        $("admin-dialogo-mensaje").textContent = "";

    }
);

// Evitar cerrarlo durante una operación.
$("admin-dialogo-clave").addEventListener(
    "cancel",
    (evento) => {

        if (gestionOcupada) {
            evento.preventDefault();
        }

    }
);


// ==========================================
// FASE 5.7.4 - ESTADÍSTICAS
// ==========================================

async function cargarResumenAdmin() {

    const campos = {
        total_clientes: "estadistica-clientes",
        total_apartamentos: "estadistica-apartamentos",
        cuentas_activas: "estadistica-activas",
        cuentas_inactivas: "estadistica-inactivas"
    };

    try {

        const datos = await solicitar(
            "/admin/resumen"
        );

        for (const [clave, id] of Object.entries(campos)) {

            $(id).textContent = String(
                datos[clave] ?? "—"
            );

        }

        $("admin-dashboard-mensaje").textContent = "";

    } catch (error) {

        $("admin-dashboard-mensaje").textContent = (
            "No se pudieron cargar las estadísticas: "
            + error.message
        );

    }

}


// ==========================================
// ABRIR VENTANA DE EDICIÓN
// ==========================================

function abrirDialogoEditar(cliente) {

    if (gestionOcupada || ocupado) {
        return;
    }

    $("admin-form-editar").reset();

    $("admin-editar-id-cliente").value = (
        cliente.id_cliente
    );

    $("admin-editar-id-apartamento").value = (
        cliente.id_apartamento
    );

    $("admin-editar-codigo").textContent = (
        cliente.codigo_apartamento
    );

    $("admin-editar-nombre").value = (
        cliente.nombre_cliente || ""
    );

    $("admin-editar-correo").value = (
        cliente.correo || ""
    );

    $("admin-editar-telefono").value = (
        cliente.telefono || ""
    );

    $("admin-editar-apartamento").value = (
        cliente.nombre_apartamento || ""
    );

    $("admin-editar-mensaje").textContent = "";

    $("admin-dialogo-editar").showModal();

}


// ==========================================
// CANCELAR EDICIÓN
// ==========================================

$("admin-editar-cancelar").addEventListener(
    "click",
    () => {

        if (gestionOcupada) {
            return;
        }

        $("admin-dialogo-editar").close();

    }
);


// ==========================================
// GUARDAR EDICIÓN
// ==========================================

$("admin-form-editar").addEventListener(
    "submit",
    async (evento) => {

        evento.preventDefault();

        if (gestionOcupada || ocupado) {
            return;
        }

        const idCliente = Number(
            $("admin-editar-id-cliente").value
        );

        const idApartamento = Number(
            $("admin-editar-id-apartamento").value
        );

        const datosEditar = {

            nombre_cliente: $(
                "admin-editar-nombre"
            ).value.trim(),

            nombre_apartamento: $(
                "admin-editar-apartamento"
            ).value.trim(),

            correo: $(
                "admin-editar-correo"
            ).value.trim() || null,

            telefono: $(
                "admin-editar-telefono"
            ).value.trim() || null

        };

        gestionOcupada = true;

        $("admin-editar-guardar").disabled = true;

        const mensaje = $("admin-editar-mensaje");

        mensaje.textContent = "Guardando cambios...";

        mensaje.className = "admin-mensaje";

        try {

            const resultado = await solicitar(
                `/admin/clientes/${idCliente}`
                + `/apartamentos/${idApartamento}`,
                {
                    method: "PATCH",

                    headers: {
                        "Content-Type": "application/json",
                        "X-Nido-Request": "frontend"
                    },

                    body: JSON.stringify(
                        datosEditar
                    )
                }
            );

            $("admin-dialogo-editar").close();

            await cargarClientes();

            await cargarResumenAdmin();

            informarGestion(
                resultado.cliente.hubo_cambios
                    ? "Datos actualizados correctamente."
                    : "No había cambios que guardar."
            );

        } catch (error) {

            mensaje.textContent = error.message;

            mensaje.className = (
                "admin-mensaje error"
            );

        } finally {

            gestionOcupada = false;

            $("admin-editar-guardar").disabled = false;

        }

    }
);


// ==========================================
// EVITAR CIERRE DURANTE UNA EDICIÓN
// ==========================================

$("admin-dialogo-editar").addEventListener(
    "cancel",
    (evento) => {

        if (gestionOcupada) {
            evento.preventDefault();
        }

    }
);


// ==========================================
// FASE 5.7.4.2 - NAVEGACIÓN ADMINISTRATIVA
// ==========================================

function inicializarNavegacionAdmin() {

    const enlaces = Array.from(
        document.querySelectorAll(
            ".admin-navegacion-enlaces a[data-admin-seccion]"
        )
    );

    if (enlaces.length === 0) {
        return;
    }

    // Resaltar la sección seleccionada.
    function actualizarSeccionActiva() {

        const hashActual = window.location.hash;

        const enlaceExiste = enlaces.some(
            (enlace) => (
                enlace.getAttribute("href") === hashActual
            )
        );

        const destino = enlaceExiste
            ? hashActual
            : "#admin-resumen";

        for (const enlace of enlaces) {

            const seleccionado = (
                enlace.getAttribute("href") === destino
            );

            if (seleccionado) {

                enlace.setAttribute(
                    "aria-current",
                    "location"
                );

            } else {

                enlace.removeAttribute(
                    "aria-current"
                );

            }

        }

    }

    // Detectar cambios en el enlace de la página.
    window.addEventListener(
        "hashchange",
        actualizarSeccionActiva
    );

    actualizarSeccionActiva();

}

// ==========================================
// INICIAR PANEL
// ==========================================

// Preparar navegación del negocio.
inicializarNavegacionAdmin();

// Verificar sesión administrativa.
comprobarSesion();

// Cargar estadísticas del negocio.
cargarResumenAdmin();

// Cargar clientes y apartamentos.
cargarClientes();