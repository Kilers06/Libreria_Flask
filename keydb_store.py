import json
from uuid import uuid4
from redis import Redis


class KeyDBStore:
    def __init__(self, url):
        self.redis = Redis.from_url(url, decode_responses=True,
                                    socket_connect_timeout=3, socket_timeout=3)

    def listar(self):
        libros = []
        for clave in self.redis.scan_iter(match='libro:*'):
            valor = self.redis.get(clave)
            if valor:
                libro = json.loads(valor)
                libro['id'] = clave.split(':', 1)[1]
                libros.append(libro)
        return sorted(libros, key=lambda libro: libro['titulo'].casefold())

    def obtener(self, id):
        valor = self.redis.get(f'libro:{id}')
        if valor is None:
            return None
        libro = json.loads(valor)
        libro['id'] = id
        return libro

    def duplicado(self, titulo, autor, excluir=None):
        return any(libro['id'] != excluir and
                   libro['titulo'].casefold() == titulo.casefold() and
                   libro['autor'].casefold() == autor.casefold()
                   for libro in self.listar())

    def agregar(self, datos):
        id = uuid4().hex
        self.redis.set(f'libro:{id}', json.dumps({'id': id, **datos}, ensure_ascii=False))
        return id

    def editar(self, id, datos):
        return bool(self.redis.set(f'libro:{id}', json.dumps({'id': id, **datos}, ensure_ascii=False), xx=True))

    def eliminar(self, id):
        return bool(self.redis.delete(f'libro:{id}'))
