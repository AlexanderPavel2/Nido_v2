
"use strict";

// ==========================================
// NIDO 2.0 - MI AMBIENTE
// ==========================================

const $ = (id) => document.getElementById(id);


// ==========================================
// HABITACIONES
// ==========================================

const titulos = {
  salon: "Salón",
  dormitorio: "Dormitorio",
  entrada: "Entrada"
};

const clavesPorZona = {
  salon: [
    "luz_sala",
    "aire_acondicionado"
  ],

  dormitorio: [
    "luz_habitacion",
    "ventilador"
  ],

  entrada: [
    "puerta_principal"
  ]
};

const nombres = {
  luz_sala: "Iluminación de sala",

  luz_habitacion: "Iluminación de habitación",

  aire_acondicionado: "Temperatura",

  ventilador: "Ventilador",

  puerta_principal: "Puerta principal"
};


// ==========================================
// ESTADO DE LA INTERFAZ
// ==========================================

let cuenta = null;

let estados = {};

let ocupado = false;

let zona = (
  new URLSearchParams(
    location.search
  ).get("zona") || "salon"
);

if (!titulos[zona]) {
  zona = "salon";
}


// ==========================================
// MOSTRAR MENSAJES
// ==========================================

function mensaje(
  texto,
  error = false
) {

  $("mensaje-ambiente").textContent = texto;

  $("mensaje-ambiente").classList.toggle(
    "error",
    error
  );

}


// ==========================================
// CREAR ELEMENTOS HTML
// ==========================================

function elemento(
  etiqueta,
  clase = "",
  texto = ""
) {

  const el = document.createElement(
    etiqueta
  );

  if (clase) {
    el.className = clase;
  }

  if (texto) {
    el.textContent = texto;
  }

  return el;

}


// ==========================================
// CREAR BOTÓN
// ==========================================

function boton(
  texto,
  clave,
  control,
  valor = null,
  deshabilitado = false
) {

  const b = elemento(
    "button",
    "amb-boton",
    texto
  );

  b.type = "button";

  b.dataset.clave = clave;

  b.dataset.control = control;

  if (valor !== null) {

    b.dataset.valor = String(
      valor
    );

  }

  b.disabled = (
    ocupado ||
    deshabilitado
  );

  return b;

}


// ==========================================
// CREAR INTERRUPTOR
// ==========================================

function interruptor(
  clave,
  encendido
) {

  const b = boton(
    "",
    clave,
    "alternar"
  );

  b.className = (
    "amb-interruptor" +
    (encendido ? " encendido" : "")
  );

  b.setAttribute(
    "role",
    "switch"
  );

  b.setAttribute(
    "aria-checked",
    String(encendido)
  );

  b.setAttribute(
    "aria-label",
    `${nombres[clave]}: ${
      encendido ? "apagar" : "encender"
    }`
  );

  const punto = elemento(
    "span",
    "amb-interruptor-punto"
  );

  b.append(punto);

  return b;

}


// ==========================================
// ESTRUCTURA BÁSICA DE TARJETA
// ==========================================

function tarjetaBase(
  clave,
  descripcion,
  encendido
) {

  const tarjeta = elemento(
    "article",
    "amb-tarjeta"
  );

  const superior = elemento(
    "div",
    "amb-tarjeta-superior"
  );

  const titulo = elemento(
    "div"
  );

  titulo.append(
    elemento(
      "h3",
      "",
      nombres[clave]
    ),

    elemento(
      "p",
      "",
      descripcion
    )
  );

  superior.append(
    titulo,
    interruptor(
      clave,
      encendido
    )
  );

  tarjeta.append(superior);

  return tarjeta;

}


// ==========================================
// TARJETA DE LUZ
// ==========================================

function tarjetaLuz(
  clave,
  estado
) {

  const tarjeta = tarjetaBase(
    clave,
    "Iluminación virtual",
    estado.encendido
  );

  tarjeta.append(
    elemento(
      "div",
      "amb-lectura",

      estado.encendido
        ? "Encendida"
        : "Apagada"
    )
  );

  tarjeta.append(
    elemento(
      "p",
      "amb-ayuda",
      "El ajuste de intensidad estará "
      + "disponible después."
    )
  );

  return tarjeta;

}


// ==========================================
// TARJETA DEL AIRE ACONDICIONADO
// ==========================================

function tarjetaAire(
  clave,
  estado
) {

  const tarjeta = tarjetaBase(
    clave,
    "Climatización del salón · 16 a 30 °C",
    estado.encendido
  );

  const fila = elemento(
    "div",
    "amb-temperatura"
  );

  fila.append(
    boton(
      "−",
      clave,
      "disminuir",
      1,
      !estado.encendido ||
      estado.temperatura <= 16
    )
  );

  fila.append(
    elemento(
      "strong",
      "amb-numero",
      `${estado.temperatura} °C`
    )
  );

  fila.append(
    boton(
      "+",
      clave,
      "aumentar",
      1,
      !estado.encendido ||
      estado.temperatura >= 30
    )
  );

  tarjeta.append(fila);

  tarjeta.append(
    elemento(
      "p",
      "amb-ayuda",

      estado.encendido
        ? "Temperatura configurada"
        : "Enciende primero el aire acondicionado."
    )
  );

  // Temperatura objetivo
  const ajuste = elemento(
    "div",
    "amb-ajuste"
  );

  const input = document.createElement(
    "input"
  );

  input.type = "number";

  input.min = "16";

  input.max = "30";

  input.step = "1";

  input.value = String(
    estado.temperatura
  );

  input.id = "temperatura-objetivo";

  input.setAttribute(
    "aria-label",
    "Temperatura objetivo en grados Celsius"
  );

  input.disabled = (
    !estado.encendido ||
    ocupado
  );

  ajuste.append(
    input,

    boton(
      "Aplicar",
      clave,
      "establecer",
      null,
      !estado.encendido
    )
  );

  tarjeta.append(ajuste);

  return tarjeta;

}


// ==========================================
// TARJETA DEL VENTILADOR
// ==========================================

function tarjetaVentilador(
  clave,
  estado
) {

  const tarjeta = tarjetaBase(
    clave,
    "Ventilación del dormitorio · niveles 0 a 3",
    estado.encendido
  );

  tarjeta.append(
    elemento(
      "div",
      "amb-lectura",
      `Nivel ${estado.velocidad}`
    )
  );

  const fila = elemento(
    "div",
    "amb-controles"
  );

  fila.append(
    boton(
      "− Velocidad",
      clave,
      "disminuir",
      1,

      !estado.encendido ||
      estado.velocidad <= 0
    )
  );

  fila.append(
    boton(
      "+ Velocidad",
      clave,
      "aumentar",
      1,

      !estado.encendido ||
      estado.velocidad >= 3
    )
  );

  tarjeta.append(fila);

  return tarjeta;

}


// ==========================================
// TARJETA DE PUERTA
// ==========================================

function tarjetaPuerta(
  clave,
  estado
) {

  const tarjeta = elemento(
    "article",
    "amb-tarjeta"
  );

  tarjeta.append(
    elemento(
      "h3",
      "",
      "Puerta principal"
    )
  );

  tarjeta.append(
    elemento(
      "p",
      "amb-ayuda",
      "Control de acceso virtual"
    )
  );

  tarjeta.append(
    elemento(
      "div",
      "amb-lectura",

      estado.abierta
        ? "Abierta"
        : "Cerrada"
    )
  );

  tarjeta.append(
    boton(
      estado.abierta
        ? "Cerrar puerta"
        : "Abrir puerta",

      clave,
      "alternar"
    )
  );

  return tarjeta;

}


// ==========================================
// DIBUJAR DISPOSITIVOS
// ==========================================

function pintar() {

  $("zona-titulo").textContent = (
    titulos[zona]
  );

  document.querySelectorAll(
    "[data-zona]"
  ).forEach(boton => {

    const activa = (
      boton.dataset.zona === zona
    );

    boton.classList.toggle(
      "activo",
      activa
    );

    boton.setAttribute(
      "aria-pressed",
      String(activa)
    );

  });

  const contenedor = $(
    "tarjetas-dispositivos"
  );

  contenedor.replaceChildren();

  for (
    const clave
    of clavesPorZona[zona]
  ) {

    const estado = estados[clave];

    if (!estado) {

      contenedor.append(
        elemento(
          "p",
          "amb-ayuda",
          `${nombres[clave]} no disponible.`
        )
      );

      continue;
    }

    if (clave.startsWith("luz_")) {

      contenedor.append(
        tarjetaLuz(
          clave,
          estado
        )
      );

    } else if (
      clave === "aire_acondicionado"
    ) {

      contenedor.append(
        tarjetaAire(
          clave,
          estado
        )
      );

    } else if (
      clave === "ventilador"
    ) {

      contenedor.append(
        tarjetaVentilador(
          clave,
          estado
        )
      );

    } else {

      contenedor.append(
        tarjetaPuerta(
          clave,
          estado
        )
      );

    }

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
// CONSULTAR DISPOSITIVOS EN SQLITE
// ==========================================

async function cargarDispositivos() {

  const datos = await leerJson(
    "/dispositivos"
  );

  if (!Array.isArray(datos.dispositivos)) {

    throw new Error(
      "Formato de dispositivos inválido."
    );

  }

  const nuevos = Object.fromEntries(
    datos.dispositivos.map(
      dispositivo => [
        dispositivo.clave,
        dispositivo.estado
      ]
    )
  );

  // Solo redibujar cuando cambie algún estado.
  if (
    JSON.stringify(nuevos) !==
    JSON.stringify(estados)
  ) {

    estados = nuevos;

    pintar();

  }

}


// ==========================================
// CONSULTAR HISTORIAL DEL APARTAMENTO
// ==========================================

async function cargarHistorial() {

  const datos = await leerJson(
    "/historial?limite=20"
  );

  if (!Array.isArray(datos.historial)) {

    throw new Error(
      "Formato del historial inválido."
    );

  }

  const contenedor = $(
    "historial-lista"
  );

  contenedor.replaceChildren();

  // Si todavía no existen acciones.
  if (datos.historial.length === 0) {

    contenedor.append(
      elemento(
        "p",
        "amb-historial-vacio",
        "Todavía no hay acciones registradas."
      )
    );

    return;
  }

  const iconos = {
    luz_sala: "☀",
    luz_habitacion: "☀",
    aire_acondicionado: "◉",
    ventilador: "✺",
    puerta_principal: "⌂"
  };

  const acciones = {
    encender: "Encender",
    apagar: "Apagar",
    abrir: "Abrir",
    cerrar: "Cerrar",
    aumentar: "Aumentar",
    disminuir: "Disminuir",
    establecer: "Establecer"
  };

  // Crear un elemento por cada acción.
  for (const registro of datos.historial) {

    const fila = elemento(
      "article",
      "amb-historial-registro"
    );

    const icono = elemento(
      "span",
      "amb-historial-icono",
      iconos[registro.clave] || "⌂"
    );

    const informacion = elemento(
      "div",
      "amb-historial-informacion"
    );

    const titulo = elemento(
      "strong",
      "",
      nombres[registro.clave] || registro.clave
    );

    let descripcion = (
      acciones[registro.accion]
      || registro.accion
    );

    if (
      registro.valor !== null &&
      registro.valor !== undefined
    ) {

      let unidad = "";

      if (
        registro.clave ===
        "aire_acondicionado"
      ) {
        unidad = " °C";
      }

      if (
        registro.clave === "ventilador"
      ) {
        unidad = " nivel(es)";
      }

      descripcion += (
        " · " + registro.valor + unidad
      );

    }

    const detalle = elemento(
      "span",
      "amb-historial-detalle",
      descripcion
    );

    // Mostrar la fecha si SQLite la tiene.
    // No modificar el huso horario de la BD.
    const textoFecha = registro.fecha
      ? String(registro.fecha)
          .replace("T", " ")
          .slice(0, 19)
      : "Registro #" + registro.id;

    const fecha = elemento(
      "span",
      "amb-historial-fecha",
      textoFecha
    );

    informacion.append(
      titulo,
      detalle,
      fecha
    );

    const etiquetas = {
      ejecutado: "Ejecutada",
      sin_cambios: "Sin cambios",
      no_ejecutado: "No ejecutada"
    };

    const resultado = elemento(
      "span",
      "amb-historial-resultado",
      etiquetas[registro.resultado]
        || registro.resultado
    );

    if (registro.resultado === "ejecutado") {

      resultado.classList.add(
        "exito"
      );

    }

    if (
      registro.resultado ===
      "no_ejecutado"
    ) {

      resultado.classList.add(
        "error"
      );

    }

    fila.append(
      icono,
      informacion,
      resultado
    );

    contenedor.append(fila);

  }

}

// ==========================================
// EJECUTAR ACCIÓN MANUAL
// ==========================================

async function ejecutar(botonSeleccionado) {

  if (
    ocupado ||
    !cuenta
  ) {
    return;
  }

  const clave = (
    botonSeleccionado.dataset.clave
  );

  const estado = estados[clave];

  if (!estado) {
    return;
  }

  let accion = (
    botonSeleccionado.dataset.control
  );

  let valor = (
    botonSeleccionado.dataset.valor
      ? Number(
          botonSeleccionado.dataset.valor
        )
      : null
  );

  // Encender/apagar o abrir/cerrar.
  if (accion === "alternar") {

    if (
      clave === "puerta_principal"
    ) {

      accion = (
        estado.abierta
          ? "cerrar"
          : "abrir"
      );

    } else {

      accion = (
        estado.encendido
          ? "apagar"
          : "encender"
      );

    }

  }

  // Temperatura exacta
  if (accion === "establecer") {

    const campo = $(
      "temperatura-objetivo"
    );

    if (
      !campo ||
      campo.value.trim() === ""
    ) {

      return mensaje(
        "Ingresa la temperatura objetivo.",
        true
      );

    }

    valor = Number(
      campo.value
    );

    if (
      !Number.isInteger(valor) ||
      valor < 16 ||
      valor > 30
    ) {

      return mensaje(
        "La temperatura debe ser un número "
        + "entero entre 16 y 30 °C.",
        true
      );

    }

  }

  ocupado = true;

  pintar();

  mensaje(
    "Aplicando el cambio..."
  );

  try {

    const resultado = await leerJson(
      "/control/manual",
      {
        method: "POST",

        headers: {
          "Content-Type": "application/json",

          "X-Nido-Request": "frontend"
        },

        body: JSON.stringify({
          clave,
          accion,
          valor
        })
      }
    );

    await cargarDispositivos();

    // Actualizar historial sin invalidar
    // una acción que ya se ejecutó correctamente.
    try {

      await cargarHistorial();

    } catch (error) {

      console.warn(
        "No se pudo actualizar el historial:",
        error
      );

    }

    mensaje(
      resultado.respuesta ||
      "Acción aplicada."
    );

  } catch (error) {

    mensaje(
      error.message,
      true
    );

  } finally {

    ocupado = false;

    pintar();

  }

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
// INICIAR MI AMBIENTE
// ==========================================

async function comenzar() {

  try {

    cuenta = await leerJson(
      "/auth/estado"
    );

    $("usuario-ambiente").textContent = (
      `${cuenta.usuario} · ` +
      `Apartamento ${cuenta.id_apartamento}`
    );

    await cargarDispositivos();

    // Recuperar las últimas acciones.
    await cargarHistorial();

    mensaje(
      "Dispositivos e historial conectados a Nido."
    );

  } catch (error) {

    mensaje(
      error.message,
      true
    );

  }

}


// ==========================================
// EVENTOS DE HABITACIONES
// ==========================================

document.querySelectorAll(
  ".amb-pestanas button"
).forEach(boton => {

  boton.addEventListener(
    "click",
    () => {

      if (ocupado) {
        return;
      }

      zona = boton.dataset.zona;

      history.replaceState(
        null,
        "",
        `/ambiente?zona=${zona}`
      );

      pintar();

    }
  );

});


// ==========================================
// EVENTOS DE DISPOSITIVOS
// ==========================================

$("tarjetas-dispositivos").addEventListener(
  "click",
  evento => {

    const boton = evento.target.closest(
      "button[data-control]"
    );

    if (boton) {

      ejecutar(boton);

    }

  }
);


// ==========================================
// ACTUALIZAR MANUALMENTE
// ==========================================

$("btn-actualizar").addEventListener(
  "click",
  async () => {

    try {

      await cargarDispositivos();

      mensaje(
        "Estados actualizados."
      );

    } catch (error) {

      mensaje(
        error.message,
        true
      );

    }

  }
);


// ==========================================
// CERRAR SESIÓN
// ==========================================

$("btn-salir-ambiente").addEventListener(
  "click",
  salir
);



// ==========================================
// SINCRONIZACIÓN AUTOMÁTICA
// ==========================================

setInterval(
  async () => {

    if (
      ocupado ||
      document.hidden ||
      !cuenta
    ) {
      return;
    }

    // Consultar estados e historial.
    const resultados = await Promise.allSettled([
      cargarDispositivos(),
      cargarHistorial()
    ]);

    const huboError = resultados.some(
      resultado => resultado.status === "rejected"
    );

    if (huboError) {

      console.warn(
        "No se pudo completar la sincronización."
      );

    }

  },
  15000
);



// INICIAR

comenzar();
