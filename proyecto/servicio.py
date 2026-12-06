"""Un servicio del proyecto. Se arranca asi:   python3 servicio.py 0     (tambien 1 y 2)
Los tres servicios son el mismo programa: lo que cambia es config.json (nombre, puerto, cupos, tipo de BD).
Cada servicio guarda en SU almacen: cupos por recurso y el registro de cada operacion (por su id).

Estados de una operacion en un servicio:  RESERVADO -> LIBERADO | EMITIDO -> NOTIFICADO | RECHAZADO
Cada funcion devuelve (codigo_http, cuerpo_dict). Usa error(...) para los errores."""
import sys
import time

from almacen import Almacen
from bloqueo import con_bloqueos
from cfg import CAMPO_OP, CAMPO_REC, CFG, ruta
from mini import App, error

I = int(sys.argv[1]) if len(sys.argv) > 1 else 0
S = CFG['servicios'][I]
app = App(S['id'])
almacen = Almacen(S['bd'], S['id'])


def reservar(op, recursos):
    """Reserva 1 cupo de CADA recurso de la lista, todo o nada. recursos: lista de 1 o 2 nombres.
    Respuestas:  200 {'estado': 'RESERVADO'}  |  409 sin_cupo  |  409 op_liberada"""
    # Lee el registro de la operacion (almacen.leer_op). Si ya existe, responde lo mismo que antes
    # (idempotencia): RESERVADO/EMITIDO/NOTIFICADO -> 200 con ese estado; LIBERADO -> 409 op_liberada;
    # RECHAZADO -> 409 sin_cupo.  Una operacion se procesa UNA sola vez aunque llegue repetida.
    # Si no existe: lee el cupo de cada recurso (almacen.leer_cupo(recurso, S['capacidad'])).
    # Si alguno esta en 0 -> guarda la operacion como RECHAZADO y responde 409 sin_cupo.
    # Si todos tienen cupo -> baja 1 a cada uno (guardar_cupo), guarda RESERVADO con la lista
    # de recursos y responde 200.   TODO eso debe ocurrir dentro de con_bloqueos(...) con una clave
    # por recurso y una por operacion, para que dos peticiones no se pisen entre el leer y el guardar.
    def _hacer():
        reg = almacen.leer_op(op)
        if reg is not None:                      # ya procesada: misma respuesta (idempotencia)
            if reg['estado'] in ('RESERVADO', 'EMITIDO', 'NOTIFICADO'):
                return 200, {'estado': reg['estado']}
            if reg['estado'] == 'LIBERADO':
                return error(409, 'op_liberada', 'la operacion ya fue liberada')
            return error(409, 'sin_cupo', 'no hay cupo disponible')
        cupos = {r: almacen.leer_cupo(r, S['capacidad']) for r in recursos}
        if any(c <= 0 for c in cupos.values()):  # todo o nada
            almacen.guardar_op(op, {'estado': 'RECHAZADO', 'recursos': recursos})
            return error(409, 'sin_cupo', 'no hay cupo disponible')
        for r in recursos:
            almacen.guardar_cupo(r, cupos[r] - 1)
        almacen.guardar_op(op, {'estado': 'RESERVADO', 'recursos': recursos})
        return 200, {'estado': 'RESERVADO'}

    return con_bloqueos(_claves(op, recursos), _hacer)


def _claves(op, recursos):
    """Una clave por operacion y una por recurso (prefijos distintos para que no choquen)."""
    return ['op:' + op] + ['rec:' + r for r in recursos]


def liberar(op, recursos):
    """Compensacion de reservar: devuelve los cupos. Debe poder repetirse sin efecto extra.
    Respuestas:  200 {'estado': 'LIBERADO'}  |  409 no_compensable (si ya se emitio)"""
    # Si la operacion NO existe: guarda LIBERADO (asi un reservar tardio de esa misma operacion
    # se rechaza) y responde 200.  Si esta RESERVADO: suma 1 a cada recurso que reservo, guarda
    # LIBERADO y responde 200.  Si ya esta LIBERADO o RECHAZADO: responde 200 sin hacer nada mas.
    # Si esta EMITIDO o NOTIFICADO: responde 409 no_compensable.
    # Usa con_bloqueos con las mismas claves que reservar (la operacion y sus recursos).
    previo = almacen.leer_op(op)                 # para conocer los recursos que se reservaron
    guardados = previo['recursos'] if previo else []
    todos = list(recursos) + [r for r in guardados if r not in recursos]

    def _hacer():
        reg = almacen.leer_op(op)                # se relee dentro del bloqueo
        if reg is None:                          # liberar llego antes que reservar
            almacen.guardar_op(op, {'estado': 'LIBERADO', 'recursos': []})
            return 200, {'estado': 'LIBERADO'}
        if reg['estado'] == 'RESERVADO':
            for r in reg['recursos']:
                almacen.guardar_cupo(r, almacen.leer_cupo(r, S['capacidad']) + 1)
            almacen.guardar_op(op, {'estado': 'LIBERADO', 'recursos': reg['recursos']})
            return 200, {'estado': 'LIBERADO'}
        if reg['estado'] in ('LIBERADO', 'RECHAZADO'):   # repetida: no hace nada
            return 200, {'estado': 'LIBERADO'}
        return error(409, 'no_compensable', 'la operacion ya paso el pivote')

    return con_bloqueos(_claves(op, todos), _hacer)


def emitir(op, recursos):
    """Paso pivote: despues de esto NO hay vuelta atras. Idempotente.
    Respuestas:  200 {'estado': 'EMITIDO'}  |  409 op_liberada (si ya se habia liberado)"""
    # Dentro de con_bloqueos(['op:' + op], ...): si la operacion esta LIBERADA responde 409 op_liberada;
    # si ya esta EMITIDO o NOTIFICADO responde 200 {'estado': 'EMITIDO'} sin tocar nada;
    # en otro caso la guarda como EMITIDO y responde 200.
    def _hacer():
        reg = almacen.leer_op(op)
        if reg is not None and reg['estado'] == 'LIBERADO':
            return error(409, 'op_liberada', 'la operacion ya fue liberada')
        if reg is not None and reg['estado'] in ('EMITIDO', 'NOTIFICADO'):
            return 200, {'estado': 'EMITIDO'}
        guardados = reg['recursos'] if reg else recursos
        almacen.guardar_op(op, {'estado': 'EMITIDO', 'recursos': guardados})
        return 200, {'estado': 'EMITIDO'}

    return con_bloqueos(['op:' + op], _hacer)


def notificar(op, recursos):
    """Ultimo paso: avisar. Se puede reintentar todas las veces que haga falta (idempotente).
    Respuesta:  200 {'estado': 'NOTIFICADO'}"""
    # Dentro de con_bloqueos(['op:' + op], ...): guarda la operacion como NOTIFICADO (conserva sus
    # recursos) y responde 200 {'estado': 'NOTIFICADO'}. Si ya estaba NOTIFICADO no cambia nada.
    def _hacer():
        reg = almacen.leer_op(op)
        if reg is None or reg['estado'] != 'NOTIFICADO':
            guardados = reg['recursos'] if reg else recursos
            almacen.guardar_op(op, {'estado': 'NOTIFICADO', 'recursos': guardados})
        return 200, {'estado': 'NOTIFICADO'}

    return con_bloqueos(['op:' + op], _hacer)


# ------------------------------------------------------------------ lo de abajo ya viene resuelto
def _registrar(accion, funcion):
    @app.post(ruta(I, accion))
    def manejador(s):
        c = s.cuerpo or {}
        op, recursos = c.get(CAMPO_OP), c.get(CAMPO_REC)
        if not isinstance(op, str) or not op:
            return error(400, 'falta_' + CAMPO_OP, 'falta el campo ' + CAMPO_OP)
        if accion == 'reservar' and (not isinstance(recursos, list) or not 1 <= len(recursos) <= 2
                                     or len(set(recursos)) != len(recursos)
                                     or not all(isinstance(r, str) and r for r in recursos)):
            return error(400, 'recursos_invalidos', CAMPO_REC + ' debe ser una lista de 1 o 2 nombres distintos')
        if not isinstance(recursos, list):
            recursos = []
        codigo, cuerpo = funcion(op, recursos)
        return codigo, cuerpo


for _accion, _funcion in (('reservar', reservar), ('liberar', liberar), ('emitir', emitir), ('notificar', notificar)):
    _registrar(_accion, _funcion)


@app.get('/salud')
def salud(s):
    return 200, {'servicio': S['id'], 'ok': True}


@app.get('/estado')
def estado(s):
    return 200, dict(almacen.volcado(), servicio=S['id'], capacidad=S['capacidad'])


@app.get('/hora')
def hora(s):
    """Hora de ESTE servidor (su reloj va desfasado: asi son los relojes fisicos, Clase 10)."""
    return 200, {'hora': time.time() + CFG['desfase'][I]}


if __name__ == '__main__':
    app.ejecutar(S['puerto'])
