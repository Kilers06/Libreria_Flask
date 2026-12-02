# Librería — Flask, KeyDB, Celery y Flask-Mail

Aplicación académica CRUD de libros con notificaciones asíncronas al agregar y eliminar. Las vistas utilizan Jinja2 y CSS propio. No requiere instalar Redis como servidor adicional.

## Opción recomendada: Docker Desktop (Windows)

1. Extrae el ZIP y abre la carpeta `Libreria_Celery` en VSCode.
2. Abre Docker Desktop y espera a que esté iniciado.
3. En PowerShell, crea tu configuración:

   ```powershell
   Copy-Item .env.example .env
   python -c "import secrets; print(secrets.token_hex(32))"
   ```

   Copia el valor generado a `FLASK_SECRET_KEY` en `.env`.
4. Configura Gmail u otro servidor SMTP en `.env`. Para Gmail, si tu cuenta lo permite, activa la verificación en dos pasos y genera una contraseña de aplicación en https://myaccount.google.com/apppasswords. No utilices tu contraseña habitual. Ejemplo:

   ```dotenv
   MAIL_SERVER=smtp.gmail.com
   MAIL_PORT=587
   MAIL_USERNAME=tu_correo@gmail.com
   MAIL_PASSWORD=tu_contrasena_de_aplicacion
   MAIL_USE_TLS=True
   MAIL_USE_SSL=False
   MAIL_DEFAULT_SENDER=tu_correo@gmail.com
   MAIL_RECIPIENT=correo_que_recibira_la_notificacion@gmail.com
   ```

   Para la demostración se utiliza un destinatario fijo, porque no hay usuarios autenticados. Si no configuras el destinatario, el CRUD seguirá funcionando y mostrará una advertencia.
5. Ejecuta:

   ```powershell
   docker compose up --build
   ```

6. Abre http://localhost:8080. Agrega un libro y después elimínalo. Comprueba los mensajes de Celery y la bandeja de entrada.

   ```powershell
   docker compose logs -f worker
   ```

   `docker compose down` detiene los servicios sin eliminar el volumen de datos. No utilices `down -v` si quieres conservar los libros.

Docker Compose ejecuta cuatro servicios: KeyDB, web (Gunicorn), worker (Celery) y Nginx. El worker se ejecuta en Linux dentro de Docker; no depende del soporte de Celery en Windows. Compose reemplaza las URLs de KeyDB de `.env` por direcciones internas de Docker. La base 0 contiene los libros y la 1 contiene la cola. El puerto web queda limitado a localhost:8080; KeyDB no publica puertos al host.

## Alternativa: Python local y KeyDB en Docker

Requiere Python 3.11 o 3.12, configurar `.env` como se indicó y dejar `KEYDB_URL` y `CELERY_BROKER_URL` con `localhost`. Si ya tienes un KeyDB local, reutilízalo y adapta las URLs si utiliza contraseña o puerto distinto. Las credenciales con caracteres especiales deben codificarse en la URL. No arranques esta opción y Compose simultáneamente si no lo necesitas.

```powershell
python -m pip install -r requirements.txt
docker run -d --name keydb-libreria -p 127.0.0.1:6379:6379 -v keydb_libreria_data:/data eqalpha/keydb:latest keydb-server /etc/keydb/keydb.conf --appendonly yes --protected-mode no
```

Terminal 1 (worker):

```powershell
python -m celery -A app:celery worker --loglevel=info --pool=solo
```

Terminal 2 (web):

```powershell
python app.py
```

Abre http://localhost:5000. Celery no ofrece soporte oficial para Windows; si la ejecución local falla, usa Docker Compose. Gunicorn funciona en Linux y se instala automáticamente allí.

## Archivos y responsabilidades

- `app.py`: rutas CRUD, validación, mensajes flash, protección CSRF y programación de tareas con `.delay()`.
- `keydb_store.py`: persistencia JSON en claves `libro:<id>` mediante redis-py.
- `config.py`: lectura de variables de entorno.
- `celery_app.py`: integración Celery y contexto de Flask.
- `tasks.py`: contenido dinámico del correo, Flask-Mail y hasta tres reintentos para los errores SMTP temporales contemplados.
- `templates/` y `static/`: interfaz HTML con herencia Jinja2 y CSS.
- `Dockerfile`, `compose.yaml`, `nginx.conf`: entorno local similar a producción.
- `tests/`: pruebas aisladas sin SMTP ni KeyDB reales.

## Pruebas

Con los servicios de Compose iniciados:

```powershell
docker compose exec web python -m unittest discover -s tests -v
```

O localmente con las dependencias instaladas:

```powershell
python -m unittest discover -s tests -v
```

Las pruebas sustituyen el almacenamiento y comprueban las llamadas a Celery; el correo se captura mediante Flask-Mail en modo de pruebas. Para verificar el flujo real, comprueba que el worker recibe `tasks.enviar_correo`, que termina con `succeeded` y que los correos llegan. Editar no debe enviar correo, ni tampoco las operaciones inválidas.

## Solución de problemas

- `Connection refused`: verifica que KeyDB está activo y que las URLs coinciden con el entorno de ejecución.
- La web indica que la notificación fue puesta en cola pero no llega: verifica `docker compose logs worker`, que el worker está activo y que la configuración SMTP es correcta. Revisa spam.
- SMTP 535: revisa usuario, contraseña de aplicación y autorización de tu cuenta.
- Después de cambiar `.env`, recrea los servicios con `docker compose up -d --force-recreate`.
- Puerto 8080 ocupado: cambia el puerto de host en `compose.yaml`, por ejemplo `127.0.0.1:8081:80`.

## Alcance y seguridad

Esta es una reconstrucción autónoma del proyecto, no un parche sobre tu repositorio previo. Usa título, autor, género y año; adapta los campos si tu esquema anterior es distinto. Compose crea su propio volumen de datos, no importa automáticamente libros de contenedores previos. La comprobación de duplicados es suficiente para uso académico secuencial, pero no es atómica ante escrituras simultáneas.

El envío SMTP se ejecuta fuera de Flask, aunque la publicación en el broker es una operación breve y puede fallar. Un fallo de publicación no deshace el cambio de datos; la interfaz lo advierte. Los reintentos no garantizan entrega exactamente una vez. Para producción pública añade autenticación, autorización, HTTPS, cookies seguras (`SESSION_COOKIE_SECURE=True` con HTTPS), protección de KeyDB, gestión de secretos, monitorización y, si se exige entrega fiable, un patrón outbox con idempotencia. La configuración Nginx incluida es local HTTP, no una instalación pública lista para producción.

Nunca publiques `.env` ni contraseñas reales. Sube `.env.example`, el código y las configuraciones sin secretos. El archivo `.gitignore` ya excluye `.env`.

## Documentación de referencia

- https://flask.palletsprojects.com/en/stable/patterns/celery/
- https://flask-mail.readthedocs.io/en/latest/
- https://docs.keydb.dev/docs/open-source-getting-started/
