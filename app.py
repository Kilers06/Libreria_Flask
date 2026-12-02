from secrets import token_urlsafe, compare_digest
from flask import Flask, render_template, request, redirect, url_for, flash, session, abort
from redis.exceptions import RedisError
from kombu.exceptions import KombuError
from config import Config
from keydb_store import KeyDBStore
from celery_app import init_celery, mail
from tasks import enviar_correo


def create_app(config=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    if config:
        app.config.update(config)
    if not app.secret_key:
        raise RuntimeError('Crea .env y configura FLASK_SECRET_KEY.')
    mail.init_app(app)
    init_celery(app)
    app.extensions['store'] = KeyDBStore(app.config['KEYDB_URL'])

    def store():
        return app.extensions['store']

    @app.context_processor
    def csrf_context():
        if 'csrf_token' not in session:
            session['csrf_token'] = token_urlsafe(32)
        return {'csrf_token': session['csrf_token']}

    @app.before_request
    def verificar_csrf():
        if request.method == 'POST':
            esperado = session.get('csrf_token', '')
            recibido = request.form.get('csrf_token', '')
            if not esperado or not compare_digest(esperado.encode(), recibido.encode()):
                abort(400, description='Formulario inválido. Recarga la página.')

    def notificar_usuario(accion, libro):
        destinatario = app.config['MAIL_RECIPIENT']
        if not destinatario:
            flash('Operación realizada; falta configurar MAIL_RECIPIENT.', 'warning')
            return
        try:
            enviar_correo.delay(accion, libro['titulo'], libro['autor'], destinatario)
            flash('Notificación puesta en cola para su envío.', 'info')
        except (KombuError, RedisError, OSError):
            app.logger.exception('No se pudo publicar la tarea.')
            flash('Operación realizada, pero no se pudo poner el correo en cola.', 'warning')

    def datos_formulario():
        return {campo: request.form.get(campo, '').strip()
                for campo in ('titulo', 'autor', 'genero', 'anio')}

    def validar(datos, excluir=None):
        if not datos['titulo'] or not datos['autor']:
            return 'El título y el autor son obligatorios.'
        if any(len(valor) > 200 for valor in datos.values()):
            return 'Los campos no pueden superar 200 caracteres.'
        if datos['anio'] and (not datos['anio'].isascii() or not datos['anio'].isdigit() or len(datos['anio']) > 4 or not 1 <= int(datos['anio']) <= 9999):
            return 'Introduce un año válido.'
        if store().duplicado(datos['titulo'], datos['autor'], excluir):
            return 'Ya existe un libro con ese título y autor.'
        return None

    @app.get('/')
    def index():
        return render_template('index.html', libros=store().listar())

    @app.route('/agregar', methods=['GET', 'POST'])
    def agregar():
        libro = {}
        if request.method == 'POST':
            libro = datos_formulario()
            error = validar(libro)
            if not error:
                store().agregar(libro)
                flash('Libro agregado correctamente.', 'success')
                notificar_usuario('agregar', libro)
                return redirect(url_for('index'))
            flash(error, 'danger')
        return render_template('formulario.html', libro=libro, encabezado='Agregar libro')

    @app.route('/editar/<id>', methods=['GET', 'POST'])
    def editar(id):
        libro = store().obtener(id)
        if libro is None:
            abort(404)
        if request.method == 'POST':
            libro = datos_formulario()
            error = validar(libro, id)
            if not error:
                if not store().editar(id, libro):
                    abort(404)
                flash('Libro actualizado correctamente.', 'success')
                return redirect(url_for('index'))
            flash(error, 'danger')
        return render_template('formulario.html', libro=libro, encabezado='Editar libro')

    @app.post('/eliminar/<id>')
    def eliminar(id):
        libro = store().obtener(id)
        if libro is None or not store().eliminar(id):
            abort(404)
        flash('Libro eliminado correctamente.', 'success')
        notificar_usuario('eliminar', libro)
        return redirect(url_for('index'))

    @app.errorhandler(RedisError)
    def error_keydb(error):
        app.logger.error('Error de KeyDB: %s', type(error).__name__)
        return render_template('error.html', mensaje='No se pudo conectar con KeyDB. Revisa el servicio.'), 503

    return app


app = create_app()
celery = app.extensions['celery']

if __name__ == '__main__':
    app.run(host='127.0.0.1', port=5000)
