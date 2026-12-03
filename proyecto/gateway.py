"""El gateway: la unica puerta de entrada.   python3 gateway.py [puerto]
  POST /solicitudes           (requiere el encabezado X-Clave)  -> reenvia a POST /sagas del orquestador
  GET  /solicitudes/<op>      (requiere X-Clave)                -> reenvia a GET  /sagas/<op>"""
import sys
import uuid

from cfg import CAMPO_OP, CAMPO_REC, CAMPO_SOL, CFG, URL_ORQUESTADOR
from mini import App, ServicioNoDisponible, error, llamar_servicio

PUERTO = int(sys.argv[1]) if len(sys.argv) > 1 else CFG['puertos']['gateway']
app = App('gateway:%d' % PUERTO)


def clave_valida(solicitud):
    return solicitud.encabezados.get('x-clave') == CFG['clave']


def cuerpo_valido(cuerpo):
    if not isinstance(cuerpo, dict):
        return False

    solicitante = cuerpo.get(CAMPO_SOL)
    recursos = cuerpo.get(CAMPO_REC)
    operacion = cuerpo.get(CAMPO_OP)

    return (
        isinstance(solicitante, str) and bool(solicitante)
        and isinstance(recursos, list) and len(recursos) == 3
        and all(isinstance(recurso, str) and recurso for recurso in recursos)
        and (operacion is None or (isinstance(operacion, str) and bool(operacion)))
    )


def reenviar(metodo, ruta, cuerpo=None):
    try:
        codigo, datos = llamar_servicio(URL_ORQUESTADOR + ruta, metodo, cuerpo)
    except ServicioNoDisponible:
        return error(502, 'orquestador_no_disponible', 'el orquestador no responde')

    if isinstance(datos, dict):
        datos = dict(datos)
        datos['instancia'] = PUERTO

    return codigo, datos


# ------------------------------------------------------------------ lo de abajo ya viene resuelto
@app.get('/salud')
def salud(s):
    return 200, {'servicio': 'gateway', 'instancia': PUERTO, 'ok': True}


@app.post('/solicitudes')
def crear(s):
    if not clave_valida(s):
        return error(401, 'clave_invalida', 'falta o es incorrecto el encabezado X-Clave')
    if not cuerpo_valido(s.cuerpo):
        return error(400, 'solicitud_invalida', 'se necesita %s y %s (lista de 3)' % (CAMPO_SOL, CAMPO_REC))
    cuerpo = dict(s.cuerpo)
    cuerpo.setdefault(CAMPO_OP, 'op-' + uuid.uuid4().hex[:10])
    return reenviar('POST', '/sagas', cuerpo)


@app.get('/solicitudes/<op>')
def ver(s):
    if not clave_valida(s):
        return error(401, 'clave_invalida', 'falta o es incorrecto el encabezado X-Clave')
    return reenviar('GET', '/sagas/' + s.parametros['op'])


if __name__ == '__main__':
    app.ejecutar(PUERTO)