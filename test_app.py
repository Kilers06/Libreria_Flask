"""Pruebas aisladas: no requieren KeyDB ni SMTP reales."""
import os
import unittest
from unittest.mock import patch

os.environ.setdefault('FLASK_SECRET_KEY', 'clave-exclusiva-de-pruebas')
from app import create_app
from tasks import enviar_correo
from celery_app import mail


class StoreFalso:
    def __init__(self):
        self.libros = {}

    def listar(self):
        return list(self.libros.values())

    def obtener(self, id):
        return self.libros.get(id)

    def duplicado(self, titulo, autor, excluir=None):
        return any(id != excluir and libro['titulo'].casefold() == titulo.casefold()
                   and libro['autor'].casefold() == autor.casefold()
                   for id, libro in self.libros.items())

    def agregar(self, datos):
        self.libros['1'] = dict(datos, id='1')
        return '1'

    def editar(self, id, datos):
        self.libros[id] = dict(datos, id=id)
        return True

    def eliminar(self, id):
        return self.libros.pop(id, None) is not None


class BibliotecaTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app({'TESTING': True, 'SECRET_KEY': 'pruebas',
                               'MAIL_RECIPIENT': 'destino@example.com',
                               'MAIL_DEFAULT_SENDER': 'origen@example.com'})
        self.app.extensions['store'] = StoreFalso()
        self.client = self.app.test_client()
        self.client.get('/agregar')
        with self.client.session_transaction() as sesion:
            self.token = sesion['csrf_token']
        self.datos = {'titulo': 'Cien años de soledad', 'autor': 'Gabriel García Márquez',
                      'csrf_token': self.token}

    @patch('app.enviar_correo.delay')
    def test_crud_y_notificaciones(self, delay):
        self.assertEqual(self.client.post('/agregar', data=self.datos).status_code, 302)
        delay.assert_called_once_with('agregar', self.datos['titulo'], self.datos['autor'], 'destino@example.com')
        self.assertEqual(self.client.post('/editar/1', data=dict(self.datos, titulo='Otro título')).status_code, 302)
        self.assertEqual(delay.call_count, 1)
        self.assertEqual(self.client.post('/eliminar/1', data={'csrf_token': self.token}).status_code, 302)
        delay.assert_called_with('eliminar', 'Otro título', self.datos['autor'], 'destino@example.com')
        self.assertEqual(delay.call_count, 2)
        self.assertEqual(self.client.get('/eliminar/1').status_code, 405)

    @patch('app.enviar_correo.delay')
    def test_no_notificar_operaciones_invalidas(self, delay):
        self.client.post('/agregar', data=dict(self.datos, titulo=''))
        self.assertEqual(self.client.post('/eliminar/noexiste', data={'csrf_token': self.token}).status_code, 404)
        delay.assert_not_called()
        self.assertEqual(self.client.post('/agregar', data={'titulo': 'Sin token'}).status_code, 400)

    def test_contenido_dinamico(self):
        with self.app.app_context(), mail.record_messages() as correos:
            for accion in ('agregar', 'eliminar'):
                resultado = enviar_correo.apply(args=(accion, 'El libro de prueba', 'Autor de prueba', 'destino@example.com'), throw=True)
                self.assertTrue(resultado.successful())
            self.assertEqual(len(correos), 2)
            self.assertIn('El libro de prueba', correos[0].body)
            self.assertIn('eliminado', correos[1].subject)


if __name__ == '__main__':
    unittest.main()
