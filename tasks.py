import smtplib
from celery import shared_task
from flask import current_app
from flask_mail import Message
from celery_app import mail


@shared_task(bind=True, max_retries=3, name='tasks.enviar_correo')
def enviar_correo(self, accion, titulo, autor, destinatario):
    acciones = {'agregar': ('agregado', 'Se ha agregado un libro'),
                'eliminar': ('eliminado', 'Se ha eliminado un libro')}
    if accion not in acciones or not destinatario:
        raise ValueError('Acción o destinatario no válido.')
    if not current_app.config['MAIL_DEFAULT_SENDER']:
        raise ValueError('Configura MAIL_DEFAULT_SENDER o MAIL_USERNAME.')
    estado, texto = acciones[accion]
    mensaje = Message(
        subject=f'Libro {estado} correctamente', recipients=[destinatario],
        body=f'Hola,\n\n{texto} en tu biblioteca.\n\nTítulo: {titulo}\nAutor: {autor}\n\nSaludos,\nSistema de Biblioteca'
    )
    try:
        mail.send(mensaje)
        current_app.logger.info('Correo de %s enviado correctamente.', accion)
    except smtplib.SMTPResponseException as error:
        current_app.logger.error('Error SMTP: %s', error.smtp_code)
        if 400 <= error.smtp_code < 500:
            raise self.retry(exc=error, countdown=15)
        raise
    except smtplib.SMTPServerDisconnected as error:
        raise self.retry(exc=error, countdown=15)
    except smtplib.SMTPException:
        current_app.logger.exception('Error SMTP no recuperable.')
        raise
    except OSError as error:
        current_app.logger.warning('Error de conexión SMTP; reintentando.')
        raise self.retry(exc=error, countdown=15)
