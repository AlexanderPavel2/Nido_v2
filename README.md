
# 🏠 Nido 2.0 — Agente Inteligente de Domótica

Sistema de gestión domótica virtual basado en inteligencia artificial, desarrollado con **Python, FastAPI, Ollama, SQLite y tecnologías web**.

Nido permite controlar dispositivos virtuales mediante lenguaje natural y administrar diferentes clientes y apartamentos desde un panel independiente.

> **Estado:** Proyecto en desarrollo académico. No está preparado para desplegarse públicamente en producción.

---

## 1. Características principales

### Agente inteligente

- Interpretación de instrucciones mediante Ollama.
- Control de dispositivos mediante lenguaje natural.
- Ejecución de órdenes individuales y múltiples.
- Memoria conversacional por apartamento y sesión.
- Aclaración de instrucciones ambiguas.
- Conversaciones generales con el asistente.
- Validación de acciones antes de su ejecución.

### Gestión domótica

El sistema incluye cinco dispositivos virtuales:

| Dispositivo | Funciones |
|---|---|
| Luz de la sala | Encender y apagar |
| Luz de la habitación | Encender y apagar |
| Aire acondicionado | Encender, apagar y modificar temperatura |
| Ventilador | Encender, apagar y cambiar velocidad |
| Puerta principal | Abrir y cerrar |

### Administración del negocio

- Inicio de sesión administrativo independiente.
- Registro de clientes.
- Creación automática de apartamentos.
- Creación de cuentas domésticas.
- Asignación automática de habitaciones y dispositivos.
- Consulta y búsqueda de clientes.
- Activación y desactivación de cuentas.
- Restablecimiento de contraseñas.
- Auditoría de operaciones administrativas.

---

## 2. Tecnologías utilizadas

| Tecnología | Función |
|---|---|
| Python 3.13 | Lenguaje del backend |
| FastAPI | API REST y servidor web |
| Uvicorn | Ejecución del servidor |
| SQLite | Base de datos |
| Ollama | Ejecución local del modelo de IA |
| Qwen 2.5 3B | Interpretación y conversación |
| Argon2 | Protección de contraseñas |
| HTML5 | Estructura de interfaces |
| CSS3 | Diseño visual |
| JavaScript | Interacción con FastAPI |

---

## 3. Requisitos previos

Antes de ejecutar el proyecto, instalar:

1. **Python 3.13**
2. **Git**
3. **Visual Studio Code**
4. **Ollama**

También se recomienda:

- Windows 10 u 11.
- Una conexión a Internet para la instalación inicial.
- Espacio disponible para descargar el modelo de Ollama.
- Memoria RAM suficiente para ejecutar el modelo local.

### Comprobar instalaciones

Abre PowerShell o la terminal de VS Code.

```powershell
python --version
```

También puedes utilizar:

```powershell
py -3.13 --version
```

Verificar Git:

```powershell
git --version
```

Verificar Ollama:

```powershell
ollama --version
```

Si alguno de estos comandos no funciona, verifica su instalación y que esté disponible en el PATH de Windows.

---

## 4. Descargar el proyecto

Abrir Visual Studio Code y una terminal.

Ejecutar:

```powershell
git clone URL_DEL_REPOSITORIO Nido_2
```

**Importante:** reemplazar `URL_DEL_REPOSITORIO` por la dirección real del repositorio GitHub del equipo.

Ingresar a la carpeta:

```powershell
cd Nido_2
```

Abrir en VS Code:

```powershell
code .
```

Si el proyecto fue entregado como archivo ZIP, descomprimirlo y abrir su carpeta principal en VS Code.

---

## 5. Crear el entorno virtual

Desde la carpeta principal `Nido_2`, ejecutar:

```powershell
py -3.13 -m venv .venv
```

Si `py` no está disponible, pero `python` corresponde a Python 3.13:

```powershell
python -m venv .venv
```

Esto creará la carpeta `.venv`.

**No es necesario activar el entorno virtual**, porque utilizaremos directamente su ejecutable de Python.

Comprobar:

```powershell
.\.venv\Scripts\python.exe --version
```

---

## 6. Instalar las dependencias

Actualizar pip:

```powershell
.\.venv\Scripts\python.exe -m pip install --upgrade pip
```

Instalar las dependencias del proyecto:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

El archivo `requirements.txt` debe estar incluido en el repositorio y contener las dependencias de la versión compartida del proyecto.

Si no existe, solicitarlo al responsable del repositorio antes de continuar. No es recomendable instalar librerías al azar porque podrían utilizarse versiones incompatibles.

---

## 7. Configurar las variables de entorno

En la carpeta principal `Nido_2`, crear un archivo llamado:

```text
.env
```

Agregar:

```dotenv
NIDO_SESSION_SECRET=COLOCA_AQUI_UNA_CLAVE_ALEATORIA_SEGURA
```

La clave debe contener al menos 32 caracteres.

### Generar una clave segura

En PowerShell:

```powershell
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
```

Copiar el resultado y colocarlo como valor de `NIDO_SESSION_SECRET`.

Ejemplo de formato:

```dotenv
NIDO_SESSION_SECRET=PEGAR_AQUI_LA_CLAVE_GENERADA
```

Cada instalación local debe generar su propia clave.

**Nunca subir `.env` a GitHub ni compartir su contenido.**

---

## 8. Instalar y configurar Ollama

Nido utiliza Ollama para ejecutar el modelo de inteligencia artificial de manera local.

### 8.1. Comprobar Ollama

```powershell
ollama --version
```

### 8.2. Descargar el modelo

```powershell
ollama pull qwen2.5:3b
```

La descarga se realiza una sola vez por instalación.

### 8.3. Verificar el modelo

```powershell
ollama list
```

Debe aparecer:

```text
qwen2.5:3b
```

### 8.4. Probar el modelo

```powershell
ollama run qwen2.5:3b
```

Escribir una pregunta sencilla y verificar que el modelo responda.

Para salir de la conversación de prueba, utilizar:

```text
/bye
```

### 8.5. Mantener Ollama disponible

En Windows, Ollama normalmente puede funcionar como servicio o aplicación en segundo plano.

Si el servicio no está iniciado, se puede ejecutar:

```powershell
ollama serve
```

Si aparece un mensaje indicando que el puerto `11434` ya está ocupado por Ollama, es posible que el servicio ya esté funcionando. No es necesario iniciar otra instancia.

Nido se comunica con el servicio local de Ollama mediante:

```text
http://localhost:11434
```

---

## 9. Base de datos SQLite

Nido utiliza SQLite para almacenar:

- Administradores del negocio.
- Clientes.
- Apartamentos.
- Cuentas domésticas.
- Habitaciones.
- Dispositivos virtuales.
- Estados de los dispositivos.
- Historial de acciones.
- Memoria conversacional.
- Auditoría administrativa.

La base de datos se inicializa automáticamente mediante los módulos del backend.

**No es necesario instalar SQL Server ni crear las tablas manualmente.**

La ruta de la base de datos está definida en:

```text
backend/app/db.py
```

En nuestra estructura de desarrollo se utiliza el directorio:

```text
backend/data/
```

Si el repositorio incluye una base de datos existente, no eliminarla ni reemplazarla sin realizar una copia de seguridad.

---

## 10. Crear el primer administrador

Este paso es importante para utilizar el panel del negocio.

El administrador es quien podrá:

- Registrar nuevos clientes.
- Crear apartamentos.
- Asignar cuentas domésticas.
- Consultar clientes.
- Administrar el estado de las cuentas.
- Restablecer contraseñas.

### 10.1. Crear el administrador inicial

Desde la carpeta principal `Nido_2`, ejecutar:

```powershell
.\.venv\Scripts\python.exe -m backend.app.crear_admin
```

El programa solicitará:

```text
=== ADMINISTRADOR DE NIDO ===

Usuario administrador:
Contraseña (mínimo 12 caracteres):
Confirmar contraseña:
```

Ingresar un nombre de usuario y una contraseña segura.

**La contraseña no se mostrará mientras se escribe. Esto es normal.**

Si todo está correcto, aparecerá un mensaje similar a:

```text
Administrador creado correctamente. ID: 1
```

La contraseña se almacena protegida mediante Argon2.

### 10.2. ¿Cada compañero puede crear un administrador?

**Sí, si cada compañero ejecuta su propia instalación local con una base de datos nueva.**

Cada instalación tendrá sus propios datos, administrador y apartamentos.

**Importante:** el comando `crear_admin` está diseñado para crear únicamente el primer administrador de una base de datos.

Si esa base ya tiene un administrador, el programa rechazará crear otro.

Esto significa:

- Base de datos nueva: permite crear el primer administrador.
- Base de datos con administrador: no permite repetir la inicialización.
- Varios administradores diferentes en una misma base de datos: todavía no está implementada esa funcionalidad.

No es necesario borrar la base de datos para solucionar un problema de credenciales. En una fase posterior se puede incorporar la gestión segura de administradores adicionales.

---

## 11. Iniciar el servidor FastAPI

Desde la carpeta raíz del proyecto, ejecutar:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload
```

Si el servidor inicia correctamente, aparecerá un mensaje similar a:

```text
Uvicorn running on http://127.0.0.1:8000
```

Mantener abierta esa terminal mientras se utiliza Nido.

### Verificar el servidor

Abrir Chrome y entrar a:

```text
http://127.0.0.1:8000/health
```

Si el endpoint responde correctamente, el backend está funcionando.

### Documentación interactiva

FastAPI también ofrece documentación en:

```text
http://127.0.0.1:8000/docs
```

Sin embargo, para las pruebas habituales del proyecto utilizaremos directamente las interfaces web.

---

## 12. Ingresar como administrador

Abrir Chrome:

```text
http://127.0.0.1:8000/admin/login
```

Ingresar:

- El usuario administrador creado en el Paso 10.
- Su contraseña correspondiente.

Después del inicio de sesión se abrirá:

```text
http://127.0.0.1:8000/admin
```

Desde el panel administrativo se pueden registrar nuevos clientes.

---

## 13. Registrar un cliente y su apartamento

En el panel administrativo, completar:

### Datos del cliente

- Nombre del cliente.
- Correo electrónico (opcional).
- Teléfono (opcional).

### Datos del apartamento

- Código único del apartamento.
- Nombre del apartamento.

### Cuenta doméstica

- Usuario del cliente.
- Contraseña inicial.
- Confirmación de contraseña.

Ejemplo de registro:

| Campo | Ejemplo |
|---|---|
| Cliente | Cliente de prueba |
| Código del apartamento | NIDO-002 |
| Nombre del apartamento | Apartamento de prueba |
| Usuario | cliente02 |
| Contraseña | Una contraseña nueva y segura |

Presionar:

**Registrar cliente y apartamento**

El sistema creará automáticamente:

- 1 cliente.
- 1 apartamento.
- 1 cuenta doméstica.
- 3 habitaciones.
- 5 dispositivos virtuales.

Si alguna parte del proceso falla, el registro debe revertirse mediante la transacción SQLite.

### Importante

Cada código de apartamento y cada usuario doméstico deben ser únicos.

No se deben usar contraseñas reales en capturas de pantalla, informes o mensajes del equipo.

---

## 14. Ingresar como cliente

Abrir:

```text
http://127.0.0.1:8000/login
```

Ingresar el usuario doméstico y la contraseña asignados durante el registro.

Al iniciar sesión, el cliente tendrá acceso a:

### Asistente inteligente

```text
http://127.0.0.1:8000/panel
```

Permite conversar con Nido y controlar dispositivos mediante instrucciones.

Ejemplos:

```text
Enciende la luz de la sala.
```

```text
Apaga todas las luces.
```

```text
Enciende el aire acondicionado y ponlo a 24 grados.
```

```text
Ahora bájalo dos grados.
```

```text
¿A cuánto quedó?
```

### Mi ambiente

```text
http://127.0.0.1:8000/ambiente
```

Permite visualizar los dispositivos y controlar sus estados manualmente.

### Consultar dispositivos

```text
http://127.0.0.1:8000/dispositivos
```

Muestra los dispositivos asociados al apartamento de la cuenta autenticada.

### Consultar historial

```text
http://127.0.0.1:8000/historial
```

Muestra las acciones registradas correspondientes al apartamento.

---

## 15. Administrar clientes existentes

Esta funcionalidad corresponde a la Fase 5.7.3.

Desde:

```text
http://127.0.0.1:8000/admin
```

El administrador podrá utilizar la sección:

**Clientes y apartamentos**

Funciones implementadas:

- Mostrar clientes registrados.
- Buscar por nombre, usuario o apartamento.
- Filtrar cuentas activas e inactivas.
- Activar y desactivar cuentas domésticas.
- Restablecer la contraseña de un cliente.

### Consulta directa del listado

```text
http://127.0.0.1:8000/admin/clientes
```

### Buscar un apartamento

```text
http://127.0.0.1:8000/admin/clientes?buscar=NIDO-002
```

### Filtrar cuentas activas

```text
http://127.0.0.1:8000/admin/clientes?estado=activos
```

Estas rutas requieren una sesión administrativa.

**Estado:** la Fase 5.7.3 tiene el código incorporado, pero sus pruebas funcionales todavía deben completarse y documentarse.

---

## 16. Estructura principal del proyecto

```text
Nido_2/
│
├── .env
├── .venv/
├── requirements.txt
├── README.md
│
├── backend/
│   │
│   ├── app/
│   │   ├── main.py
│   │   ├── db.py
│   │   ├── auth.py
│   │   ├── domotica.py
│   │   ├── ia.py
│   │   ├── conversacion.py
│   │   ├── memoria_contextual.py
│   │   ├── ordenes_multiples.py
│   │   │
│   │   ├── admin_db.py
│   │   ├── admin_auth.py
│   │   ├── admin_provision.py
│   │   ├── admin_clientes.py
│   │   └── crear_admin.py
│   │
│   └── data/
│
└── frontend/
    │
    ├── login.html
    ├── panel.html
    ├── ambiente.html
    ├── admin_login.html
    ├── admin.html
    │
    ├── css/
    │   ├── estilos.css
    │   ├── ambiente.css
    │   └── admin.css
    │
    ├── js/
    │   ├── login.js
    │   ├── panel.js
    │   ├── ambiente.js
    │   ├── admin_login.js
    │   └── admin.js
    │
    └── assets/
```

La carpeta `.venv` se crea localmente y no debe subirse al repositorio.

El archivo `.env` tampoco debe publicarse.

---

## 17. Comprobar que Nido funciona

Realizar estas pruebas básicas:

| N.º | Prueba | Resultado esperado |
|---|---|---|
| 1 | Iniciar FastAPI | Servidor disponible |
| 2 | Consultar `/health` | Respuesta del backend |
| 3 | Ingresar como administrador | Acceso permitido |
| 4 | Registrar un cliente | Registro correcto |
| 5 | Ingresar como cliente | Acceso al apartamento |
| 6 | Consultar dispositivos | Aparecen 5 dispositivos |
| 7 | Encender una luz | Estado actualizado |
| 8 | Apagar todas las luces | Ambas luces apagadas |
| 9 | Consultar historial | Se muestran las acciones |
| 10 | Cerrar sesión | Acceso protegido rechazado |

---

## 18. Problemas frecuentes y soluciones

### Error: `python` no se reconoce

Comprobar que Python esté instalado y disponible en el PATH.

También se puede probar:

```powershell
py -3.13 --version
```

### Error: `No module named fastapi`

El entorno virtual no tiene instaladas las dependencias.

Ejecutar:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### Error: falta `NIDO_SESSION_SECRET`

Verificar que exista `.env` en la carpeta principal y que incluya una clave de al menos 32 caracteres.

### Error: no se puede conectar con Ollama

Comprobar que Ollama esté funcionando:

```powershell
ollama list
```

Verificar también que el modelo esté descargado:

```powershell
ollama pull qwen2.5:3b
```

### Error: el puerto 8000 está ocupado

Es posible que FastAPI ya esté ejecutándose en otra terminal.

Detener la instancia anterior con:

```text
Ctrl + C
```

Después iniciar nuevamente el servidor.

### Error: el usuario administrador ya existe

Es normal cuando la base de datos ya contiene un administrador.

El script de inicialización solamente permite crear el primero.

No eliminar la base de datos como solución.

### Error: usuario o apartamento duplicado

El código del apartamento y el usuario deben ser únicos.

Utilizar identificadores diferentes.

### Error: no aparecen los cambios de JavaScript

Actualizar Chrome:

```text
Ctrl + Shift + R
```

Revisar que el archivo haya sido guardado y que FastAPI esté ejecutándose.

### Error: acceso administrativo no autorizado

Verificar que se haya iniciado sesión desde:

```text
/admin/login
```

La cuenta doméstica no puede acceder al panel del negocio.

### Error: `no such table`

Verificar que FastAPI haya inicializado correctamente la base de datos y que se esté utilizando la ruta SQLite configurada en `backend/app/db.py`.

No crear tablas manualmente ni borrar la base de datos sin revisar primero el error.

---

## 19. Recomendaciones para trabajar en equipo

Cada compañero debe:

1. Clonar el repositorio.
2. Crear su entorno virtual.
3. Instalar las dependencias.
4. Crear su archivo `.env`.
5. Instalar y configurar Ollama.
6. Crear el primer administrador de su base local.
7. Iniciar FastAPI.
8. Registrar un cliente de prueba.
9. Comprobar el funcionamiento del asistente.

### Importante: bases de datos independientes

Si cada integrante ejecuta Nido localmente, tendrá su propia base de datos.

Por ejemplo:

- Compañero A: sus clientes y apartamentos.
- Compañero B: sus clientes y apartamentos.
- Compañero C: sus clientes y apartamentos.

Los registros **no se sincronizan automáticamente entre computadoras**.

Para compartir los mismos datos, todo el equipo necesitará conectarse a una instalación central del backend, una arquitectura que todavía está prevista para una fase posterior.

### Archivos que no deben subirse a GitHub

```gitignore
.venv/
.env
__pycache__/
*.pyc
.pytest_cache/
*.sqlite3
*.sqlite3-shm
*.sqlite3-wal
```

Este contenido debe incorporarse al archivo `.gitignore` del repositorio, comprobando previamente que no se excluyan archivos de ejemplo que el equipo necesite.

### Antes de enviar cambios

Ejecutar las pruebas necesarias y verificar que el proyecto inicia correctamente.

No subir contraseñas, claves de sesión ni datos personales reales de los clientes.

---

## 20. Estado del desarrollo

| Fase | Descripción | Estado |
|---|---|---|
| 0 | Configuración del proyecto | Completada |
| 1 | Base de datos | Completada |
| 2 | Motor domótico | Completada |
| 3 | Autenticación doméstica | Completada |
| 4 | Integración con Ollama | Implementada |
| 5.1–5.3 | Interfaces web y órdenes | Implementadas |
| 5.4 | Historial y sincronización | Validada |
| 5.5 | Memoria conversacional | Validada |
| 5.6 | Pruebas integrales del agente | Validada |
| 5.7.1 | Estructura administrativa | Implementada |
| 5.7.2 | Registro de clientes y apartamentos | Validada |
| 5.7.3 | Gestión de clientes y cuentas | Pendiente de validación |
| 5.7.4 | Mejoras del panel administrativo | Pendiente |
| 5.7.5 | Pruebas administrativas finales | Pendiente |
| 5.8 | Diseño web final | Pendiente |
| 6 | Aplicación Android | Pendiente |
| 7 | Despliegue y seguridad de producción | Pendiente |

---

## 21. Limitaciones actuales

- Los dispositivos son virtuales; no se controla hardware físico.
- Ollama se ejecuta localmente.
- SQLite se utiliza como base de datos inicial.
- La aplicación Android todavía no está implementada.
- El sistema no está preparado para exposición pública en Internet.
- El registro de administradores adicionales todavía no está implementado.
- La revocación inmediata de todas las sesiones después de cambiar una contraseña sigue pendiente de mejora.

---

## 22. Comandos rápidos para volver a iniciar Nido

Si el proyecto ya fue instalado anteriormente, basta con:

### 1. Abrir la carpeta Nido_2 en VS Code.

### 2. Verificar que Ollama esté ejecutándose.

```powershell
ollama list
```

### 3. Iniciar FastAPI.

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload
```

### 4. Abrir las interfaces.

**Administrador:**

```text
http://127.0.0.1:8000/admin/login
```

**Cliente:**

```text
http://127.0.0.1:8000/login
```

**Asistente inteligente:**

```text
http://127.0.0.1:8000/panel
```

**Mi ambiente:**

```text
http://127.0.0.1:8000/ambiente
```

---

## 23. Equipo de desarrollo

Proyecto académico **Nido 2.0 — Agente Inteligente de Domótica**.

**Área:** Ingeniería de Sistemas.

**Objetivo:** desarrollar un agente inteligente capaz de interpretar instrucciones en lenguaje natural, controlar dispositivos virtuales y gestionar apartamentos independientes mediante una arquitectura web.

El proyecto continuará evolucionando con mejoras administrativas, una aplicación Android y pruebas para su futuro despliegue.
