# Integración Python – SWI-Prolog mediante PySwip

La comunicación entre la aplicación web en Python (FastAPI / NiceGUI) y el motor simbólico en SWI-Prolog se centraliza en `logic-detective-mvp/app/prolog_engine.py` mediante la clase `PrologService` (instanciada como singleton `motor_prolog`).

---

## 1. Instalación y configuración de PySwip

PySwip requiere que la biblioteca compartida de SWI-Prolog (`libswipl`) esté instalada en el sistema operativo antes de importar `pyswip`.

### Dependencias requeridas
- **Sistema:** `swi-prolog` (instalado vía `apt-get install -y swi-prolog` en Linux/Docker).
- **Python (`logic-detective-mvp/requirements.txt`):** `pyswip>=0.3.2`.
- **Variable de entorno opcional:** `PROLOG_MAIN_PATH` permite indicar una ruta personalizada hacia `main.pl`. Por defecto utiliza `<BASE_DIR>/prolog/main.pl`.

---

## 2. Cómo se cargan los archivos Prolog

En `PrologService.__init__`:

1. Se resuelve la ruta absoluta de `prolog/main.pl`.
2. Se crea un `ThreadPoolExecutor(max_workers=1, thread_name_prefix="pyswip-engine")` protegido con `threading.RLock()`.
3. Dentro de ese hilo único (`_inicializar_prolog`), se instancia `Prolog()` y se ejecuta `_consultar_archivo(self.main_pl_path)`.
4. Para que las rutas relativas dentro de `main.pl` (`consult('schema.pl')`, `consult('casos/caso1_fiebre.pl')`, etc.) funcionen sin importar desde qué directorio se lance Uvicorn o `pytest`, `_consultar_archivo` cambia temporalmente el directorio de trabajo (`os.chdir(self.prolog_dir)`) y lo restaura en un bloque `finally`.

### Recarga en memoria (`recargar()`)
El método `motor_prolog.recargar()` limpia todos los predicados dinámicos listados en `PREDICADOS_DINAMICOS` (19 predicados `caso/4` .. `descubierto/3`) ejecutando `retractall(...)` y vuelve a consultar los archivos de datos (`ARCHIVOS_DATOS_RELATIVOS`).

---

## 3. Cómo se envían consultas desde Python

Todas las consultas pasan por dos métodos internos ejecutados en el hilo dedicado de PySwip (`_ejecutar_en_hilo`):

- `_query(consulta: str) -> list[dict[str, Any]]`: Ejecuta `list(self.prolog.query(consulta))` y normaliza cada diccionario de resultados.
- `_execute_bool(consulta: str) -> bool`: Ejecuta la consulta y devuelve `True` si produce al menos una solución (usado para `assertz`, `retractall`, `api_registrar_descubrimiento` y `api_limpiar_sesion`).

```python
# Ejemplo real en PrologService (app/prolog_engine.py)
def diagnostico_final(self, caso_id: str) -> dict[str, Any] | None:
    cid = self.validar_atomo(caso_id, "caso_id")
    filas = self._query(f"api_diagnostico_final({cid}, Enfermedad, Score, Nivel)")
    if not filas:
        return None
    f = filas[0]
    return {
        "enfermedad": f["Enfermedad"],
        "puntaje": f["Score"],
        "nivel": f["Nivel"],
    }
```

### Por qué se usa `api.pl` como fachada plana
PySwip retorna estructuras compuestas de Prolog como objetos `Functor` o `Atom`. Al exponer predicados planos en `prolog/api.pl` (donde cada salida es un átomo, número o lista simple), Python recibe diccionarios directos listos para serializar a JSON en FastAPI.

---

## 4. Cómo se interpretan las respuestas (`_normalizar_valor`)

El método de clase `_normalizar_valor` traduce recursivamente los objetos devueltos por PySwip a tipos nativos de Python compatibles con JSON:

| Tipo devuelto por PySwip | Conversión en `_normalizar_valor` |
|---|---|
| `bytes` | Decodifica a `str` UTF-8. |
| `pyswip.Atom` | Extrae `valor.value` y normaliza recursivamente. |
| `pyswip.Functor` | Si tiene argumentos, formatea `"nombre(arg1, arg2, ...)"` (útil para `edad_min(12)`); si no tiene, devuelve `str(nombre)`. |
| `pyswip.Variable` | Convierte variables sin instanciar en `None`. |
| `list` / `tuple` | Normaliza cada elemento en una `list` de Python. |
| `int`, `float`, `bool` | Se preservan sin modificación. |
| Cualquier otro objeto | `str(valor)`. |

Además, varios métodos en `PrologService` deduplican resultados preservando el orden (`list(dict.fromkeys(...))` o conjuntos `vistos`) cuando el backtracking de Prolog produce soluciones repetidas.

---

## 5. Manejo de errores, validación y seguridad

### Prevención de inyección en consultas Prolog
Construir consultas mediante f-strings conlleva riesgo de inyección de código Prolog si un identificador o texto proviene de un usuario. `PrologService` aplica dos barreras estrictas:

1. **Validación estricta de átomos (`validar_atomo`):** Todo identificador (`caso_id`, `evidencia_id`, `diagnostico`, `consulta_id`, etc.) debe cumplir `ATOM_PATTERN = re.compile(r"^[a-z][a-z0-9_]*$")`. Si no cumple, lanza `ValueError`, que los routers de FastAPI traducen a HTTP `422 Unprocessable Entity`.
2. **Escapado de cadenas (`_escapar_atomo_entrecomillado`):** Textos libres (títulos, descripciones, motivos, dosis) escapan `\` por `\\` y `'` por `\'` antes de envolverlos entre comillas simples `'...'`.
3. **Formateo de restricciones (`_formatear_lista_restricciones`):** Sólo permite átomos válidos o el functor `edad_min(N)` validado con `^edad_min\(\s*(\d+)\s*\)$`.

### Manejo de consultas fallidas o sin resultados
- En Prolog, una consulta sin soluciones retorna `[]` (lista vacía) en `self.prolog.query(...)`, no una excepción.
- `PrologService` interpreta `[]` según el dominio: `obtener_caso`, `obtener_paciente` o `diagnostico_final` devuelven `None` (lo que la API convierte en `404 Not Found` o `evidencia_suficiente: false`), mientras que los listados devuelven `[]`.

### Consideraciones de concurrencia y límites
- **Hilo único en SWI-Prolog:** El motor embebido de SWI-Prolog vía PySwip no es seguro para múltiples hilos de sistema ejecutando `query()` simultáneamente sobre la misma instancia sin vinculación de hilos. El uso de `ThreadPoolExecutor(max_workers=1)` combinado con `threading.RLock()` serializa todas las llamadas de FastAPI y evita corrupciones de memoria o fallos de segmentación bajo peticiones concurrentes.
- **Estado en memoria:** Las modificaciones realizadas desde `/api/admin` (`assertz`/`retractall`) y las sesiones `descubierto/3` viven en la memoria RAM del proceso Prolog; al reiniciar el contenedor o invocar `POST /api/admin/recargar`, se restauran los hechos base definidos en los archivos `.pl`.
