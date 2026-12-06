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
