"""Sincronizacion de relojes con el algoritmo de Cristian (Clase 10).
El orquestador le pregunta la hora a cada servicio (GET /hora), mide cuanto demoro la ida y vuelta (RTT) y
estima la diferencia entre el reloj del servicio y el suyo. De varias muestras se queda con la de MENOR RTT.
  offset estimado = hora_servidor + RTT/2 - t_recibido      (positivo = el servicio va adelantado)"""
import threading
import time

from cfg import CFG, url
from mini import ServicioNoDisponible, llamar_servicio

MUESTRAS = 5
_estado = {}                  # id del servicio -> {'offset', 'rtt', 'rtts', 'muestras'}
_m = threading.Lock()


def medir(i):
    """Una muestra: pide GET /hora al servicio i. Devuelve (rtt, offset) de ESA muestra."""
    t0 = time.time()
    codigo, datos = llamar_servicio(url(i, '/hora'), 'GET', None, 2)
    t1 = time.time()
    if codigo != 200 or datos is None or 'hora' not in datos:
        raise ServicioNoDisponible('respuesta invalida de /hora: %s' % codigo)
    rtt = t1 - t0
    hora = datos['hora']
    offset = hora + rtt / 2 - t1
    return (rtt, offset)

def estimar(muestras):
    """muestras: lista de (rtt, offset). Devuelve la (rtt, offset) de MENOR rtt (la mas confiable)."""
    mejor = muestras[0]
    for muestra in muestras:
        if muestra[0] < mejor[0]:
            mejor = muestra
    return mejor
    

def sincronizar():
    """Mide MUESTRAS veces a cada servicio y guarda en _estado[id] el resultado:
       {'offset': ..., 'rtt': ..., 'rtts': [todos los rtt], 'muestras': cantidad}.
       Los servicios pueden estar todavia arrancando: reintenta hasta tener las muestras."""
    for i in range(len(CFG['servicios'])):
        muestras = []
        limite = time.time() + 20
        while len(muestras) < MUESTRAS and time.time() < limite:
            try:
                muestras.append(medir(i))
            except ServicioNoDisponible:
                time.sleep(0.5)

        if len(muestras) == 0:
            continue

        rtt, offset = estimar(muestras)
        rtts = []
        for muestra in muestras:
            rtts.append(muestra[0])

        with _m:
            _estado[CFG['servicios'][i]['id']] = {
                'offset': offset,
                'rtt': rtt,
                'rtts': rtts,
                'muestras': len(muestras),
            }

def informe():
    with _m:
        return {'servicios': dict(_estado)}
