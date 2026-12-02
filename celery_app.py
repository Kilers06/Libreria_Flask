from celery import Celery, Task
from flask_mail import Mail

mail = Mail()


def init_celery(app):
    class FlaskTask(Task):
        def __call__(self, *args, **kwargs):
            with app.app_context():
                return self.run(*args, **kwargs)

    celery = Celery(app.import_name, task_cls=FlaskTask,
                    broker=app.config['CELERY_BROKER_URL'], include=['tasks'])
    celery.conf.update(
        broker_connection_retry_on_startup=True,
        task_serializer='json', accept_content=['json'],
        task_ignore_result=True, task_publish_retry=False,
        broker_transport_options={'socket_connect_timeout': 3, 'socket_timeout': 3},
        broker_connection_timeout=3,
    )
    celery.set_default()
    app.extensions['celery'] = celery
    return celery
