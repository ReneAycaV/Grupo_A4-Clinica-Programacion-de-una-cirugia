# Clínica: programación de una cirugía

Todo el contrato (rutas, campos, puertos, capacidades) vive en `config.json`: **no lo edites**.

## Cómo se corre

    python3 iniciar.py     # levanta todo y lo reinicia si algo se cae
    python3 prueba.py      # verificador automático; escribe salida.txt

## Archivos que debes completar (busca `TODO`)

- `bloqueo.py`, `servicio.py` (los 3 servicios son el mismo programa)
- `orquestador.py`, `gateway.py`
- `reloj_cristian.py` (módulo extra: Sincronización de relojes (Cristian))

Al terminar, **agrega al final de este README** los integrantes del grupo, el reparto de tareas y la comparación teórica pedida en el enunciado técnico.

Los demás archivos ya vienen resueltos y no se modifican (`mini.py`, `almacen.py`, `cfg.py`, `wscliente.py`, `pantalla.py`, `cliente.py`, `iniciar.py`, `prueba.py`).

## Servicios

| id | puerto | ruta base | BD | capacidad |
|---|---|---|---|---|
| pabellon | 4101 | /pabellones | sql | 3 |
| cirujano | 4102 | /cirujanos | kv | 4 |
| cama | 4103 | /camas | sql | 3 |

## Integrantes y reparto de tareas

| Integrante | Archivos a cargo |
|---|---|
| René Ayca Vargas | `reloj_cristian.py` |
| Gabriel Pailamilla Pérez | `gateway.py` |
| Yazuska Castillo Cuevas | `servicio.py`, `bloqueo.py` |
| Hernán Vazque Lorca | `orquestador.py` |

## Comparación teórica: saga, 2PC y CAP

Usamos una saga porque la programación de una cirugía cruza tres servicios que son dueños de sus propios datos: pabellón y cama usan SQLite, mientras que cirujano usa un almacén clave-valor. Una transacción con commit en dos fases (2PC) necesitaría que todos participaran en un mismo protocolo de preparación y confirmación, manteniendo recursos bloqueados mientras esperan la decisión del coordinador. Si este falla o la red se corta en ese momento, los participantes pueden quedar bloqueados. Además, nuestro paso de aviso a la familia es una acción externa que no se puede deshacer como una escritura de base de datos.

La saga permite que cada servicio confirme su operación local y que el orquestador registre el avance en una bitácora. Si falla alguna reserva antes del pivote, ejecuta compensaciones en orden inverso para devolver los cupos. Después de autorizar la cirugía, el pivote impide volver atrás; por eso el aviso se reintenta y, si no se logra, la operación queda `COMPLETADA_SIN_NOTIFICAR`. La idempotencia por `id_cirugia` permite repetir llamadas tras un timeout o un reinicio sin descontar cupos dos veces. Esto da recuperación y consistencia eventual, pero no la atomicidad inmediata de una transacción distribuida.

En términos de CAP, si se corta la red entre el orquestador y un servicio, no se puede garantizar a la vez disponibilidad de la operación completa y consistencia global. El orquestador deja de poder confirmar el resultado de ese paso: aplica el timeout, lo registra como `SIN_RESPUESTA` y trata de compensar cuando corresponde, en lugar de declarar la cirugía `COMPLETADA` sin saber si obtuvo todos los recursos. Una solicitud ya aceptada puede quedar temporalmente `EN_CURSO` o terminar sin completarse. Si el servicio alcanzó a reservar antes del corte, su estado local puede diferir transitoriamente del estado de los demás hasta que la compensación llegue. La bitácora y las operaciones idempotentes permiten retomar y reconciliar el proceso cuando vuelve la comunicación.
