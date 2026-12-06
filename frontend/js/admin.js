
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
            datos.usuario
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
// FASE 5.8.6.3.3 - ESTADO DE PAGINACIÓN
// ==========================================

let paginaClientes = 1;

let limiteClientes = Number(
    $("admin-limite-clientes").value
);

let totalPaginasClientes = 0;

let filtrosClientes = {

    buscar: $("admin-busqueda").value.trim(),

    estado: $("admin-filtro-estado").value

};

// Identificar la consulta más reciente.
let consultaClientesActual = 0;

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
// DIBUJAR FICHAS DESPLEGABLES DE CLIENTES
// ==========================================

function pintarClientes(clientes) {

    const contenedor = $(
        "admin-clientes-listado"
    );

    contenedor.replaceChildren();

    clientesPorCuenta.clear();


    // ======================================
    // LISTADO VACÍO
    // ======================================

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


    // ======================================
    // CREAR FICHAS DE CLIENTES
    // ======================================

    for (const cliente of clientes) {

        const tieneCuenta = (
            cliente.id_cuenta != null
        );

        const activa = (
            cliente.cuenta_activa === true
        );


        // ==================================
        // CONTENEDOR DESPLEGABLE
        // ==================================

        const tarjeta = crearElementoAdmin(

            "details",

            "admin-cliente-tarjeta admin-cliente-ficha"

        );


        // ==================================
        // CABECERA COMPACTA
        // ==================================

        const encabezado = crearElementoAdmin(

            "summary",

            "admin-cliente-encabezado"

        );


        // Icono del cliente.

        const avatar = crearElementoAdmin(

            "span",

            "admin-cliente-avatar"

        );

        const svg = document.createElementNS(

            "http://www.w3.org/2000/svg",

            "svg"

        );

        svg.setAttribute("class", "icon");

        svg.setAttribute("aria-hidden", "true");

        const use = document.createElementNS(

            "http://www.w3.org/2000/svg",

            "use"

        );

        use.setAttribute(

            "href",

            "/static/assets/nido-icons.svg#i-user"

        );

        svg.append(use);

        avatar.append(svg);


        // Información principal.

        const informacion = crearElementoAdmin(

            "span",

            "admin-cliente-informacion"

        );

        informacion.append(

            crearElementoAdmin(

                "strong",

                "admin-cliente-nombre",

                cliente.nombre_cliente

            ),

            crearElementoAdmin(

                "span",

                "admin-cliente-subtitulo",

                (cliente.codigo_apartamento || "Sin apartamento")

                + " · "

                + (cliente.usuario || "Sin usuario")

            )

        );


        // Estado de la cuenta.

        const claseEstado = !tieneCuenta

            ? "sin-cuenta"

            : activa

                ? "activa"

                : "inactiva";


        const textoEstado = !tieneCuenta

            ? "Sin cuenta"

            : activa

                ? "Activa"

                : "Inactiva";


        const indicador = crearElementoAdmin(

            "span",

            "admin-cuenta-estado " + claseEstado,

            textoEstado

        );


        // Flecha de despliegue.

        const flecha = crearElementoAdmin(

            "span",

            "admin-cliente-flecha"

        );

        flecha.setAttribute(

            "aria-hidden",

            "true"

        );


        encabezado.append(

            avatar,

            informacion,

            indicador,

            flecha

        );


        // ==================================
        // CONTENIDO DESPLEGABLE
        // ==================================

        const contenido = crearElementoAdmin(

            "div",

            "admin-cliente-contenido"

        );

        const cabeceraDetalles = crearElementoAdmin(

            "div",

            "admin-cliente-contenido-cabecera"

        );

        cabeceraDetalles.append(

            crearElementoAdmin(

                "h3",

                "admin-cliente-contenido-titulo",

                "Información del cliente"

            )

        );


        // ==================================
        // MENÚ DE TRES PUNTOS
        // ==================================

        if (tieneCuenta) {

            clientesPorCuenta.set(

                Number(cliente.id_cuenta),

                cliente

            );


            const menu = crearElementoAdmin(

                "details",

                "admin-cliente-menu"

            );


            const botonMenu = crearElementoAdmin(

                "summary",

                "admin-cliente-menu-boton",

                "⋯"

            );

            botonMenu.setAttribute(

                "aria-label",

                "Acciones de " + cliente.nombre_cliente

            );

            botonMenu.title = "Acciones de la cuenta";


            const opciones = crearElementoAdmin(

                "div",

                "admin-cliente-menu-opciones"

            );


            // Editar datos.

            opciones.append(

                crearBotonGestion(

                    "Editar datos",

                    cliente.id_cuenta,

                    "editar"

                )

            );


            // Restablecer contraseña.

            opciones.append(

                crearBotonGestion(

                    "Restablecer contraseña",

                    cliente.id_cuenta,

                    "restablecer"

                )

            );


            // Activar o desactivar cuenta.

            opciones.append(

                crearBotonGestion(

                    activa

                        ? "Desactivar cuenta"

                        : "Activar cuenta",

                    cliente.id_cuenta,

                    activa

                        ? "desactivar"

                        : "activar",

                    activa

                        ? "admin-boton-peligro"

                        : "admin-boton-activar"

                )

            );


            menu.append(

                botonMenu,

                opciones

            );


            // Cerrar otros menús al abrir uno.

            menu.addEventListener(

                "toggle",

                () => {

                    if (menu.open) {

                        cerrarMenusClientes(menu);

                    }

                }

            );


            // Cerrar el menú al contraer la ficha.

            tarjeta.addEventListener(

                "toggle",

                () => {

                    if (!tarjeta.open) {

                        menu.open = false;

                    }

                }

            );


            cabeceraDetalles.append(menu);

        }


        // ==================================
        // INFORMACIÓN COMPLETA DEL CLIENTE
        // ==================================

        const detalles = crearElementoAdmin(

            "div",

            "admin-cliente-detalles"

        );


        const datos = [

            [
                "ID del cliente",
                cliente.id_cliente
            ],

            [
                "Apartamento",
                cliente.nombre_apartamento || "Sin asignar"
            ],

            [
                "Código del apartamento",
                cliente.codigo_apartamento || "—"
            ],

            [
                "Usuario de Nido",
                cliente.usuario || "—"
            ],

            [
                "Correo electrónico",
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


        // ==================================
        // CONSTRUIR FICHA COMPLETA
        // ==================================

        contenido.append(

            cabeceraDetalles,

            detalles

        );

        tarjeta.append(

            encabezado,

            contenido

        );

        contenedor.append(tarjeta);

    }

}


// ==========================================
// GENERAR NÚMEROS DE PÁGINA
// ==========================================

function obtenerNumerosPaginas(actual, total) {

    const numeros = new Set();


    // Primera y última página.

    if (total > 0) {

        numeros.add(1);

        numeros.add(total);

    }


    // Páginas cercanas a la página actual.

    for (

        let numero = Math.max(1, actual - 2);

        numero <= Math.min(total, actual + 2);

        numero++

    ) {

        numeros.add(numero);

    }


    return Array.from(numeros).sort(

        (a, b) => a - b

    );

}


// ==========================================
// DIBUJAR CONTROLES DE PAGINACIÓN
// ==========================================

function pintarPaginacionClientes(datos) {

    const total = datos.total_resultados;

    const mostrados = datos.clientes.length;

    paginaClientes = datos.pagina;

    limiteClientes = datos.limite;

    totalPaginasClientes = datos.total_paginas;


    // ======================================
    // ACTUALIZAR RANGO DE RESULTADOS
    // ======================================

    const inicio = mostrados === 0

        ? 0

        : (paginaClientes - 1) * limiteClientes + 1;


    const fin = mostrados === 0

        ? 0

        : inicio + mostrados - 1;


    $("admin-rango-clientes").textContent = (

        `Mostrando ${inicio}–${fin} de ${total} registros`

    );


    $("admin-total-clientes").textContent = (

        `${total} resultados`

    );


    // ======================================
    // INFORMACIÓN DE PÁGINA
    // ======================================

    $("admin-pagina-info").textContent = (

        totalPaginasClientes === 0

            ? "Sin resultados"

            : `Página ${paginaClientes} de ${totalPaginasClientes}`

    );


    // ======================================
    // VISIBILIDAD DE LA PAGINACIÓN
    // ======================================

    $("admin-paginacion").hidden = (

        totalPaginasClientes <= 1

    );


    $("admin-pagina-anterior").disabled = (

        paginaClientes <= 1

    );


    $("admin-pagina-siguiente").disabled = (

        paginaClientes >= totalPaginasClientes

    );


    // ======================================
    // GENERAR BOTONES NUMERADOS
    // ======================================

    const contenedor = $("admin-paginas");

    contenedor.replaceChildren();


    const numeros = obtenerNumerosPaginas(

        paginaClientes,

        totalPaginasClientes

    );


    let anterior = 0;


    for (const numero of numeros) {


        // Agregar puntos suspensivos
        // cuando existan páginas omitidas.

        if (

            anterior !== 0

            && numero - anterior > 1

        ) {

            const puntos = crearElementoAdmin(

                "span",

                "admin-pagina-puntos",

                "…"

            );

            puntos.setAttribute(

                "aria-hidden",

                "true"

            );

            contenedor.append(puntos);

        }


        const boton = crearElementoAdmin(

            "button",

            "admin-pagina-boton",

            numero

        );


        boton.type = "button";


        boton.setAttribute(

            "aria-label",

            "Ir a página " + numero

        );


        // Identificar página seleccionada.

        if (numero === paginaClientes) {

            boton.classList.add("activa");

            boton.setAttribute(

                "aria-current",

                "page"

            );

        }


        boton.addEventListener(

            "click",

            () => {

                if (

                    numero !== paginaClientes

                    && !ocupado

                    && !gestionOcupada

                ) {

                    cargarClientes(numero);

                }

            }

        );


        contenedor.append(boton);

        anterior = numero;

    }

}


// ==========================================
// CARGAR CLIENTES DESDE FASTAPI
// ==========================================

async function cargarClientes(

    paginaSolicitada = paginaClientes

) {

    const idConsulta = ++consultaClientesActual;


    // ======================================
    // CONSTRUIR PARÁMETROS
    // ======================================

    const parametros = new URLSearchParams({

        buscar: filtrosClientes.buscar,

        estado: filtrosClientes.estado,

        limite: String(limiteClientes),

        pagina: String(paginaSolicitada)

    });


    // ======================================
    // ESTADO DE CARGA
    // ======================================

    informarGestion(

        "Consultando clientes..."

    );

    $("admin-rango-clientes").textContent = (

        "Cargando resultados..."

    );

    $("admin-paginacion").hidden = true;


    $("admin-clientes-listado").replaceChildren();

    clientesPorCuenta.clear();


    try {

        // Consultar la página solicitada.

        const datos = await solicitar(

            "/admin/clientes?" + parametros.toString()

        );


        // Ignorar respuestas de consultas antiguas.

        if (idConsulta !== consultaClientesActual) {

            return;

        }


        // ==================================
        // VALIDAR RESPUESTA
        // ==================================

        if (

            !Array.isArray(datos.clientes)

            || !Number.isInteger(datos.total_resultados)

            || datos.total_resultados < 0

            || !Number.isInteger(datos.total_paginas)

            || datos.total_paginas < 0

            || !Number.isInteger(datos.pagina)

            || datos.pagina < 1

            || ![5, 10].includes(datos.limite)

        ) {

            throw new Error(

                "El servidor devolvió "

                + "una paginación inválida."

            );

        }


        // ==================================
        // ACTUALIZAR INTERFAZ
        // ==================================

        pintarClientes(

            datos.clientes

        );

        pintarPaginacionClientes(datos);


        informarGestion(

            "Listado actualizado."

        );


    } catch (error) {

        if (idConsulta !== consultaClientesActual) {

            return;

        }


        $("admin-clientes-listado").replaceChildren();

        clientesPorCuenta.clear();

        $("admin-paginacion").hidden = true;

        $("admin-total-clientes").textContent = "—";

        $("admin-rango-clientes").textContent = (

            "No se pudieron cargar los resultados."

        );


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
// CERRAR MENÚS DE CLIENTES
// ==========================================

function cerrarMenusClientes(excepto = null) {

    const menus = document.querySelectorAll(

        ".admin-cliente-menu[open]"

    );


    for (const menu of menus) {

        if (menu !== excepto) {

            menu.open = false;

        }

    }

}


// ==========================================
// CERRAR MENÚ AL PULSAR FUERA
// ==========================================

document.addEventListener(

    "click",

    (evento) => {

        const menu = evento.target.closest(

            ".admin-cliente-menu"

        );

        cerrarMenusClientes(menu);

    }

);


// ==========================================
// CERRAR MENÚ CON ESCAPE
// ==========================================

document.addEventListener(

    "keydown",

    (evento) => {

        if (evento.key !== "Escape") {

            return;

        }

        const menu = evento.target.closest(

            ".admin-cliente-menu[open]"

        );

        if (menu) {

            evento.preventDefault();

            menu.open = false;

            menu.querySelector("summary").focus();

        }

    }

);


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


        if (gestionOcupada || ocupado) {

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


        const cliente = clientesPorCuenta.get(

            idCuenta

        );


        if (!cliente) {

            return;

        }


        const accion = boton.dataset.accion;


        // Cerrar menú de acciones.

        const menu = boton.closest(

            ".admin-cliente-menu"

        );

        cerrarMenusClientes();

        if (menu) {

            menu.querySelector("summary").focus();

        }


        // ==================================
        // ACTIVAR CUENTA
        // ==================================

        if (accion === "activar") {

            await cambiarEstadoCuenta(

                idCuenta,

                true

            );

        }


        // ==================================
        // DESACTIVAR CUENTA
        // ==================================

        else if (accion === "desactivar") {

            await cambiarEstadoCuenta(

                idCuenta,

                false

            );

        }


        // ==================================
        // EDITAR DATOS
        // ==================================

        else if (accion === "editar") {

            abrirDialogoEditar(cliente);

        }


        // ==================================
        // RESTABLECER CONTRASEÑA
        // ==================================

        else if (accion === "restablecer") {

            abrirDialogoClave(

                idCuenta,

                cliente.usuario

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


        if (ocupado || gestionOcupada) {

            return;

        }


        filtrosClientes = {

            buscar: $("admin-busqueda").value.trim(),

            estado: $("admin-filtro-estado").value

        };


        // Una nueva búsqueda empieza
        // siempre en la primera página.

        paginaClientes = 1;

        cargarClientes(1);

    }

);


// ==========================================
// CAMBIAR CANTIDAD DE REGISTROS
// ==========================================

$("admin-limite-clientes").addEventListener(

    "change",

    (evento) => {

        if (ocupado || gestionOcupada) {

            evento.target.value = String(limiteClientes);

            return;

        }


        const nuevoLimite = Number(

            evento.target.value

        );


        if (![5, 10].includes(nuevoLimite)) {

            return;

        }


        limiteClientes = nuevoLimite;

        paginaClientes = 1;

        cargarClientes(1);

    }

);


// ==========================================
// RETROCEDER UNA PÁGINA
// ==========================================

$("admin-pagina-anterior").addEventListener(

    "click",

    () => {

        if (

            paginaClientes > 1

            && !ocupado

            && !gestionOcupada

        ) {

            cargarClientes(

                paginaClientes - 1

            );

        }

    }

);


// ==========================================
// AVANZAR UNA PÁGINA
// ==========================================

$("admin-pagina-siguiente").addEventListener(

    "click",

    () => {

        if (

            paginaClientes < totalPaginasClientes

            && !ocupado

            && !gestionOcupada

        ) {

            cargarClientes(

                paginaClientes + 1

            );

        }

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
        mostrarEstadoCuentasAnalitico(datos);
        void cargarRecientesAnalitico();
        void cargarEnergiaResumen();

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
// FASE 5.8.6.2 - NAVEGACIÓN POR VISTAS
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


    // ======================================
    // CONFIGURACIÓN DE LAS VISTAS
    // ======================================

    const vistas = {

        resumen: {

            id: "admin-resumen",

            titulo: "Resumen del negocio",

            descripcion:
                "Consulta el estado general de Nido."

        },

        registro: {

            id: "admin-registro",

            titulo: "Registrar cliente",

            descripcion:
                "Crea un cliente, su apartamento "
                + "y su cuenta doméstica."

        },

        energia: {
            id: "admin-energia",
            titulo: "Supervisión energética",
            descripcion: "Consulta el consumo estimado de los hogares registrados."
        },

        clientes: {

            id: "admin-clientes",

            titulo: "Clientes y cuentas",

            descripcion:
                "Administra los datos y accesos "
                + "de tus clientes."

        }

    };


    // ======================================
    // ELEMENTOS DE LA CABECERA
    // ======================================

    const titulo = document.getElementById(
        "admin-vista-titulo"
    );

    const descripcion = document.getElementById(
        "admin-vista-descripcion"
    );

    const mensajeResumen = document.getElementById(
        "admin-dashboard-mensaje"
    );


    // ======================================
    // MOSTRAR UNA VISTA
    // ======================================

    function mostrarVista(nombreVista) {

        const vistaActiva = vistas[nombreVista];

        if (!vistaActiva) {
            return;
        }


        // Mostrar únicamente la sección elegida.

        for (const [nombre, vista] of Object.entries(vistas)) {

            const elemento = document.getElementById(
                vista.id
            );

            if (elemento) {

                elemento.hidden = (
                    nombre !== nombreVista
                );

            }

        }


        if (nombreVista === "energia") {
            void cargarEnergiaAdmin();
        }

        // Actualizar título.

        titulo.textContent = vistaActiva.titulo;


        // Actualizar descripción.

        descripcion.textContent = (
            vistaActiva.descripcion
        );


        // Mostrar los mensajes del resumen
        // únicamente en su vista correspondiente.

        mensajeResumen.hidden = (
            nombreVista !== "resumen"
        );


        // Actualizar opción seleccionada.

        for (const enlace of enlaces) {

            const seleccionado = (
                enlace.dataset.adminSeccion
                === nombreVista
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


    // ======================================
    // OBTENER VISTA DESDE LA URL
    // ======================================

    function actualizarDesdeURL() {

        const hashActual = window.location.hash;

        const enlaceActual = enlaces.find(
            (enlace) => (
                enlace.getAttribute("href")
                === hashActual
            )
        );

        const nombreVista = enlaceActual
            ? enlaceActual.dataset.adminSeccion
            : "resumen";

        mostrarVista(nombreVista);

    }


    // ======================================
    // EVENTOS DE NAVEGACIÓN
    // ======================================

    for (const enlace of enlaces) {

        const nombreVista = enlace.dataset.adminSeccion;

        enlace.setAttribute(
            "aria-controls",
            vistas[nombreVista].id
        );

        enlace.addEventListener(
            "click",
            (evento) => {

                // Conservar los atajos habituales
                // para abrir enlaces en otra pestaña.

                if (
                    evento.ctrlKey ||
                    evento.metaKey ||
                    evento.shiftKey ||
                    evento.altKey
                ) {
                    return;
                }

                // Evitar desplazamiento hacia anclas.

                evento.preventDefault();

                const destino = enlace.getAttribute(
                    "href"
                );


                // Actualizar URL sin recargar la página.

                if (window.location.hash !== destino) {

                    window.history.pushState(
                        null,
                        "",
                        destino
                    );

                }


                // Cambiar el contenido visible.

                mostrarVista(nombreVista);


                // Regresar al inicio del contenido
                // sin desplazarse hacia la sección.

                window.scrollTo({
                    top: 0,
                    behavior: "instant"
                });

            }
        );

    }


    // ======================================
    // NAVEGACIÓN DEL NAVEGADOR
    // ======================================

    window.addEventListener(
        "popstate",
        actualizarDesdeURL
    );

    window.addEventListener(
        "hashchange",
        actualizarDesdeURL
    );


    // ======================================
    // MOSTRAR VISTA INICIAL
    // ======================================

    actualizarDesdeURL();

}

// Propuesta 02 · Resumen analítico y supervisión de solo lectura.
let anaPeriodo = "mes";
let anaConsulta = 0;
let anaMesConsulta = 0;
let anaRecientesConsulta = 0;
const anaNumero = (n, d = 2) => Number.isFinite(n) ? n.toLocaleString("es-PE", {minimumFractionDigits:d, maximumFractionDigits:d}) : "—";
const anaUnidad = (n, u, d=2) => Number.isFinite(n) ? `${anaNumero(n,d)} ${u}` : "—";
const anaTexto = (id, v) => { $(id).textContent = v; };
function anaElemento(tag, clase, texto) {
    const el = document.createElement(tag);
    if (clase) el.className = clase;
    if (texto !== undefined) el.textContent = texto;
    return el;
}
function mostrarEstadoCuentasAnalitico(d) {
    const a = d.cuentas_activas, i = d.cuentas_inactivas;
    if (!Number.isFinite(a) || !Number.isFinite(i)) return;
    const total = a+i, pct = total ? 100*a/total : 0;
    anaTexto("ana-accounts", `${total} cuentas`);
    anaTexto("ana-active", `${a} de ${total}`);
    $("ana-account-progress").value = pct;
    anaTexto("ana-active-pct", `${anaNumero(pct,1)} % habilitadas`);
    anaTexto("ana-inactive", `${i} inactivas`);
}
async function cargarRecientesAnalitico() {
    const id = ++anaRecientesConsulta;
    const cont = $("ana-recent");
    try {
        const d = await solicitar("/admin/clientes?estado=todos&limite=5&pagina=1");
        if(id !== anaRecientesConsulta) return;
        cont.replaceChildren();
        for(const c of d.clientes.slice(0,3)) {
            const row = anaElemento("div","ana-recent-row");
            const avatar = anaElemento("span","ana-avatar",(c.nombre_cliente || "?").charAt(0).toUpperCase());
            const desc = anaElemento("div");
            desc.append(anaElemento("strong",null,c.nombre_cliente),anaElemento("small",null,`${c.codigo_apartamento || "—"} · ${c.nombre_apartamento || "—"}`));
            const state = anaElemento("span",`ana-state ${c.cuenta_activa === true ? "" : c.cuenta_activa === false ? "off" : "unknown"}`);
            state.append(anaElemento("i"),document.createTextNode(c.cuenta_activa === true ? "Activa" : c.cuenta_activa === false ? "Inactiva" : "Sin cuenta"));
            row.append(avatar,desc,state);cont.append(row);
        }
        if (!cont.children.length) cont.append(anaElemento("p","ana-muted","Todavía no hay clientes registrados."));
    } catch(e) { if(id===anaRecientesConsulta) cont.textContent = `No se pudieron consultar los clientes: ${e.message}`; }
}
async function cargarEnergiaResumen() {
    const id = ++anaMesConsulta;
    anaTexto("ana-month-status","Consultando energía…");
    try {
        const d = await solicitar("/admin/energia?periodo=mes");
        if(id!==anaMesConsulta) return;
        anaTexto("ana-month-kwh",anaUnidad(d.consumo_kwh,"kWh"));
        anaTexto("ana-month-w",anaUnidad(d.potencia_actual_w,"W",0));
        anaTexto("ana-month-coverage",`${d.apartamentos_con_datos} de ${d.apartamentos_total}`);
        anaTexto("ana-month-status",d.apartamentos_con_datos ? "" : "Sin registros energéticos en este mes.");
    } catch(e) {
        if(id!==anaMesConsulta) return;
        for(const k of ["kwh","w","coverage"]) anaTexto(`ana-month-${k}`,"—");
        anaTexto("ana-month-status",`Energía no disponible: ${e.message}`);
    }
}
function renderEnergiaAdmin(d) {
    const total = d.apartamentos_total;
    anaTexto("ana-energy-total",anaUnidad(d.consumo_kwh,"kWh"));
    anaTexto("ana-energy-power",anaUnidad(d.potencia_actual_w,"W",0));
    anaTexto("ana-energy-coverage",`${d.apartamentos_con_datos} / ${total}`);
    anaTexto("ana-energy-mean",anaUnidad(d.consumo_medio_kwh,"kWh"));
    anaTexto("ana-chart-total",anaUnidad(d.consumo_kwh,"kWh"));
    anaTexto("ana-chart-sub",d.periodo === "hoy" ? "Consumo por hora" : "Consumo por día");
    const chart=$("ana-chart"); chart.replaceChildren();
    const max = Math.max(0.000001,...d.historial.map(x=>x.consumo_kwh ?? 0));
    for(const x of d.historial) {
        const col=anaElemento("div","ana-chart-col");
        const track=anaElemento("div","ana-chart-track");
        if(Number.isFinite(x.consumo_kwh)) {
            const bar=anaElemento("span"); bar.style.height=`${x.consumo_kwh/max*100}%`; bar.title=anaUnidad(x.consumo_kwh,"kWh",4);track.append(bar);
        }
        col.append(anaElemento("span",null,anaNumero(x.consumo_kwh,2)),track,anaElemento("span",null,x.etiqueta)); chart.append(col);
    }
    if(!d.historial.some(x=>Number.isFinite(x.consumo_kwh))) chart.replaceChildren(anaElemento("p","ana-muted","Sin registros en este periodo."));
    const colors=["#76604A","#68745C","#C9B79E","#A49A8E","#B2B9A7"];
    let offset=0; const slices=[]; const legend=$("ana-legend"); legend.replaceChildren();
    for(const [i,x] of d.distribucion.entries()) {
        const c=colors[i%colors.length], end=Math.min(100,offset+x.participacion_pct);
        if(end>offset) slices.push(`${c} ${offset}% ${end}%`); offset=end;
        const row=anaElemento("div"), dot=anaElemento("i");dot.style.color=c;
        row.append(dot,anaElemento("span",null,x.grupo),anaElemento("strong",null,x.consumo_kwh===null?"—":`${anaNumero(x.participacion_pct,1)} %`));legend.append(row);
    }
    if(offset<100) slices.push(`#E8E0D3 ${offset}% 100%`);
    $("ana-donut").style.background=`conic-gradient(${slices.join(",")})`;
    anaTexto("ana-donut-total",anaNumero(d.consumo_kwh));
    const rows=$("ana-energy-rows");rows.replaceChildren();
    for(const h of d.apartamentos) {
        const tr=anaElemento("tr");
        for(const value of [h.codigo,anaNumero(h.consumo_kwh),anaNumero(h.potencia_actual_w,0),h.tarifa?"Configurada":"Sin tarifa"]) tr.append(anaElemento("td",null,value));
        rows.append(tr);
    }
    if(!d.apartamentos.length){const tr=anaElemento("tr");const td=anaElemento("td",null,"No hay apartamentos registrados.");td.colSpan=4;tr.append(td);rows.append(tr);}
    anaTexto("ana-tariffs",`${d.con_tarifa} / ${total}`);
    anaTexto("ana-budgets",`${d.con_presupuesto} / ${total}`);
    anaTexto("ana-no-tariff",`${total-d.con_tarifa} hogares`);
    anaTexto("ana-energy-date",`Actualizado: ${new Date(d.fin_ms).toLocaleString("es-PE",{timeZone:"America/Lima"})}`);
    anaTexto("ana-energy-status",d.apartamentos_con_potencia < total ? `Potencia disponible para ${d.apartamentos_con_potencia} de ${total} hogares.` : "Consumo estimado · Consulta de solo lectura");
}
async function cargarEnergiaAdmin() {
    const id=++anaConsulta;
    const period=anaPeriodo;
    $("ana-energy-content").hidden=true;
    anaTexto("ana-energy-status","Consultando registros energéticos…");
    try {
        const d=await solicitar(`/admin/energia?periodo=${period}`);
        if(id!==anaConsulta) return;
        renderEnergiaAdmin(d);$("ana-energy-content").hidden=false;
    } catch(e) { if(id===anaConsulta) anaTexto("ana-energy-status",`No se pudo cargar la energía: ${e.message}`); }
}
for(const b of document.querySelectorAll("[data-ana-period]")) b.addEventListener("click",()=>{
    anaPeriodo=b.dataset.anaPeriod;
    for(const x of document.querySelectorAll("[data-ana-period]")) x.setAttribute("aria-pressed",String(x===b));
    void cargarEnergiaAdmin();
});
$("ana-refresh").addEventListener("click",cargarEnergiaAdmin);
for(const a of document.querySelectorAll("[data-ana-go]")) a.addEventListener("click",e=>{
    if(e.ctrlKey||e.metaKey||e.shiftKey||e.altKey) return;
    e.preventDefault();document.querySelector(`[data-admin-seccion="${a.dataset.anaGo}"]`).click();
});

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