# Base de Conocimiento en SWI-Prolog

La lógica de razonamiento simbólico de **Logic Detective: Diagnóstico y Farmacia** se implementa íntegramente en SWI-Prolog dentro del directorio `logic-detective-mvp/prolog/`.

---

## 1. Organización de archivos `.pl` y convenciones de nombres

```text
logic-detective-mvp/prolog/
├── main.pl                      # Punto de entrada único (consulta todos los módulos en orden)
├── schema.pl                    # Declaración de predicados dynamic y multifile
├── api.pl                       # Fachada plana (predicados api_*) consumida por PySwip
├── casos/
│   ├── caso1_fiebre.pl          # Caso 1: Fiebre y dolor de cuerpo (caso_fiebre)
│   ├── caso2_digestivo.pl       # Caso 2: Malestar digestivo (caso_digestivo)
│   └── caso3_respiratorio.pl    # Caso 3: Problema respiratorio (caso_respiratorio)
├── farmacia/
│   ├── catalogo.pl              # 19 medicamentos y 7 interacciones farmacológicas
│   └── recomendador.pl          # Filtros de seguridad, alternativas y referencia médica
├── motor/
│   ├── inferencia.pl            # Compatibilidad, exclusiones, puntajes y diagnóstico final
│   ├── contradicciones.pl       # Detección de inconsistencias entre declaraciones y evidencias
│   └── explicador.pl            # Trazabilidad de reglas activadas e informe_final_caso/2
└── pruebas/
    ├── prueba_todo.plt          # Suite maestra plunit
    ├── prueba_caso1.plt
    ├── prueba_caso2.plt
    ├── prueba_caso3.plt
    ├── prueba_farmacia.plt
    ├── prueba_inferencia.plt
    └── prueba_contradicciones_explicador.plt
```

### Convenciones de nombres
- **Identificadores (átomos):** En minúsculas con guiones bajos (`snake_case`), validados desde Python con la expresión regular `^[a-z][a-z0-9_]*$` (ejemplo: `caso_fiebre`, `dolor_retroocular`, `amoxicilina_clavulanato`).
- **Variables Prolog:** En `CamelCase` iniciando en mayúscula (`CasoId`, `Enfermedad`, `Score`, `ConsultaId`).
- **Sufijo `_sesion`:** Distingue los predicados de investigación progresiva que filtran por `descubierto(ConsultaId, Tipo, ItemId)` frente a la evaluación global del caso completo.
- **Prefijo `api_`:** Reservado para la fachada en `api.pl`, que descompone estructuras compuestas en argumentos planos compatibles con PySwip.

---

## 2. Demostración de conceptos de Prolog en la base de conocimiento

| Concepto | Dónde se aplica | Ejemplo real del código |
|---|---|---|
| **Hechos** | `casos/*.pl`, `farmacia/catalogo.pl` | `caso(caso_fiebre, 'Fiebre y dolor de cuerpo', intermedio, '...').`, `medicamento(paracetamol, 'Paracetamol', acetaminofen, ...)`. |
| **Reglas** | `motor/*.pl`, `farmacia/recomendador.pl` | `diagnostico_descartado(CasoId, Enfermedad, Motivo) :- enfermedad_candidata(...), criterio_exclusion(...), evidencia(...).` |
| **Consultas** | `api.pl`, `prolog_engine.py`, `.plt` | `api_diagnostico_final(caso_fiebre, Enfermedad, Score, Nivel).` |
| **Variables** | Todas las reglas y consultas | `CasoId`, `Enf`, `Score`, `Nivel`, y variable anónima `_` para argumentos no requeridos. |
| **Predicados** | `schema.pl` y módulos lógicos | Predicados de aridad fija como `evidencia/6`, `paciente/8`, `medicamento/8`, `probabilidad_diagnostico/4`. |
| **Listas** | `criterio_minimo/3`, `paciente/8`, `medicamento/8`, `findall/3` | `criterio_minimo(caso_fiebre, dengue, [fiebre_alta, dolor_retroocular, trombocitopenia]).` |
| **Recursividad** | `inferencia.pl`, `recomendador.pl` | `sumar_pesos_rec/2`, `cumple_todas_evidencias_rec/2`, `mejor_diagnostico_rec/4`, `miembro_rec/2`, `tiene_interaccion_rec/4`, `filtrar_meds_seguros_rec/4`. |
| **Unificación** | Emparejamiento de patrones y estructuras `A-B` | `mejor_diagnostico_rec([E1-S1-N1 \| Resto], ...)` y `evidencia(CasoId, EvId, _, ValorDisparador, _, _)`. |
| **Negación (`\+`)** | Exclusión por falta de descarte o seguridad | `diagnostico_no_descartable(CasoId, Enf) :- ..., \+ diagnostico_descartado(CasoId, Enf, _).` y `\+ medicamento_descartado(...)`. |
| **Cortes (`!`)** | Determinismo y prevención de backtracking innecesario | `evaluar_probabilidad_enf/4` (corte al descartar), `clasificar_probabilidad/2`, `medicamento_descartado/5` (prioridad causal de descarte). |

---

## 3. Esquema de hechos principales (`schema.pl`)

Todos los hechos clínicos y farmacológicos se declaran `:- multifile` y `:- dynamic` para permitir carga modular y edición en caliente desde el módulo administrativo:

- `caso(CasoId, Titulo, Dificultad, MotivoConsulta)`
- `paciente(CasoId, Nombre, Edad, PesoKg, Embarazo, Alergias, Cronicas, MedsActuales)`
- `enfermedad_candidata(CasoId, EnfermedadId, NombreLegible)`
- `evidencia(CasoId, EvidenciaId, Tipo, Valor, TiempoHoras, Descripcion)` — `Tipo` $\in$ `{sintoma, signo, prueba}`; `Valor` $\in$ `{presente, ausente, positivo, negativo}`.
- `antecedente(CasoId, AntecedenteId, Categoria, Descripcion)`
- `declaracion(CasoId, DeclId, Emisor, AfirmacionClave, Texto)`
- `pista_caso(CasoId, Orden, TextoPista)`
- `criterio_sintoma(CasoId, Enfermedad, EvidenciaId, Peso)`
- `criterio_antecedente(CasoId, Enfermedad, AntecedenteId, Peso)`
- `criterio_evolucion(CasoId, Enfermedad, MinHoras, MaxHoras)`
- `criterio_minimo(CasoId, Enfermedad, ListaEvidencias)`
- `criterio_exclusion(CasoId, Enfermedad, EvidenciaId, ValorDisparador, Motivo)`
- `sintoma_alarma(CasoId, EvidenciaId, MotivoReferencia)`
- `enfermedad_asociada(Enfermedad, Complicacion, Descripcion)`
- `conflicto_declaraciones(CasoId, DeclId1, DeclId2, Explicacion)`
- `conflicto_evidencia(CasoId, DeclId, EvidenciaId, Explicacion)`
- `medicamento(MedId, Nombre, PrincipioActivo, Clase, Indicaciones, Contraindicaciones, Restricciones, DosisRef)`
- `interaccion_farmaco(PrincipioOClaseA, PrincipioOClaseB, Severidad, Motivo)`
- `descubierto(ConsultaId, Tipo, ItemId)` — registra lo revelado en cada sesión de investigación.

---

## 4. Descripción de predicados principales

### 4.1 Enfermedades compatibles, criterios de diagnóstico y exclusión (`motor/inferencia.pl`)

- **Evidencia activa (`evidencia_activa/2`):** Una evidencia se considera activa únicamente si su valor es `presente` o `positivo`, usando corte `!` para evitar soluciones repetidas.
- **Compatibilidad por síntomas (`enfermedad_compatible_sintomas/2`):** Verifica que al menos una evidencia asociada mediante `criterio_sintoma/4` esté activa.
- **Compatibilidad por antecedentes (`enfermedad_compatible_antecedentes/2`):** Comprueba si algún `criterio_antecedente/4` coincide con un `antecedente/4` del caso.
- **Compatibilidad por evolución (`enfermedad_compatible_evolucion/2`):** Calcula el tiempo máximo entre evidencias activas (`tiempo_max_caso/2`) y verifica que caiga dentro del rango `[MinH, MaxH]` definido en `criterio_evolucion/4`.
- **Criterios mínimos (`cumple_criterios_minimos/2`):** Usa recursividad (`cumple_todas_evidencias_rec/2`) para exigir que **todas** las evidencias cardinales listadas en `criterio_minimo/3` estén activas.
- **Criterios de exclusión (`diagnostico_descartado/3`):** Descarta una enfermedad cuando la evidencia registrada tiene exactamente el `ValorDisparador` indicado en `criterio_exclusion/5` (por ejemplo, `prueba_influenza = negativo` o `ardor_epigastrico = ausente`).
- **Diagnósticos no descartables (`diagnostico_no_descartable/2`):** Emplea negación por fallo (`\+ diagnostico_descartado/3`). Esto es crítico para reglas de seguridad como impedir AINEs si `dengue` aún no ha sido descartado.

### 4.2 Cálculo del nivel de probabilidad y diagnóstico más probable

El puntaje de cada enfermedad candidata (`probabilidad_diagnostico/4`) se determina en `evaluar_probabilidad_enf/4`:

1. Si `diagnostico_descartado(CasoId, Enfermedad, _)` tiene éxito, el corte `!` asigna inmediatamente `Score = 0` y `Nivel = descartada`.
2. De lo contrario, `puntaje_bruto_enfermedad/3` suma recursivamente (`sumar_pesos_rec/2`):
   - Pesos de todas las evidencias activas asociadas en `criterio_sintoma/4`.
   - Pesos de todos los antecedentes presentes en `criterio_antecedente/4`.
   - Bono de `+10` puntos si cumple `enfermedad_compatible_evolucion/2`.
   - Bono de `+15` puntos si cumple `cumple_criterios_minimos/2`.
   - El resultado se acota a un máximo de `100` puntos.
3. `clasificar_probabilidad/2` asigna el nivel con cortes deterministas:
   - `0` $\rightarrow$ `descartada`
   - `>= 70` $\rightarrow$ `alta`
   - `>= 40` $\rightarrow$ `media`
   - `< 40` $\rightarrow$ `baja`
   - (En modo sesión `evaluar_probabilidad_enf_sesion/5`, un puntaje `0` sin descarte se clasifica como `sin_evidencia`).
4. `diagnostico_mas_probable/4` recopila todas las candidatas con `findall/3` y selecciona recursivamente el máximo puntaje con `mejor_diagnostico_rec/4`.

### 4.3 Detección de contradicciones (`motor/contradicciones.pl`)

El sistema detecta dos categorías de inconsistencias:

1. **Contradicción entre declaraciones (`contradiccion_entre_declaraciones/4`):** Valida que existan ambas declaraciones (`declaracion/5`) y un hecho `conflicto_declaraciones/4` entre ellas (ej. paciente niega viajes vs. hermana confirma viaje a la costa).
2. **Contradicción con evidencia clínica (`contradiccion_con_evidencia/4`):** Cruza una `declaracion/5` con una `evidencia/6` registrada mediante `conflicto_evidencia/4` (ej. paciente niega lesiones en piel vs. examen físico registra `rash_petequial`).

En el modo progresivo (`*_sesion`), ambos elementos deben haber sido descubiertos (`descubierto/3`) para que la contradicción se reporte al investigador.

### 4.4 Selección de medicamentos seguros y alternativas (`farmacia/recomendador.pl`)

`medicamento_descartado/5` evalúa en orden jerárquico (mediante cortes `!`) siete causales de descarte:
1. `alergia`: Coincidencia de principio activo, clase o `MedId` en la lista de alergias del paciente.
2. `contraindicacion_diagnostico`: El diagnóstico final figura en `Contraindicaciones` del medicamento.
3. `riesgo_dengue_no_descartado`: Si el fármaco es clase `aine`, está contraindicado en dengue y `diagnostico_no_descartable(CasoId, dengue)` se cumple (incluso si el diagnóstico provisional es otro).
4. `contraindicacion_cronica`: Alguna enfermedad crónica del paciente aparece en `Contraindicaciones`.
5. `embarazo`: Paciente embarazada (`si`) y restricción `embarazo_prohibido`.
6. `edad`: `Edad < MinEdad` respecto a `edad_min(MinEdad)`.
7. `interaccion_medicamento`: Verificación recursiva simétrica (`tiene_interaccion_rec/4`) entre el principio activo o clase del fármaco y `MedsActuales` del paciente usando `interaccion_farmaco/4`.

Un medicamento es seguro (`medicamento_seguro/4`) si está indicado para el diagnóstico (`miembro_rec/2`) y **no** dispara `medicamento_descartado/5` (`\+`). Para todo fármaco descartado, `alternativa_segura/5` busca otro medicamento seguro con **distinto principio activo** (`PA1 \= PA2`). Finalmente, `requiere_referencia_medica_caso/4` retorna `si` cuando hay algún síntoma de alarma activo o cuando no queda ningún medicamento seguro disponible.

### 4.5 Explicación de reglas activadas (`motor/explicador.pl`)

`regla_activada_diagnostico/4` y `regla_activada_tratamiento/4` reconstruyen la justificación legible de cada conclusión:
- `evidencia_compatible` (puntos aportados por cada síntoma/signo/prueba activa).
- `antecedente_compatible` (puntos aportados por cada antecedente).
- `criterio_minimo` (confirmación de criterios cardinales).
- `exclusion_diagnostica` (enfermedades descartadas y motivo).
- `alarma_medica` (síntomas de alarma activos).
- `recomendado` / `descartado` (justificación farmacológica).

---

## 5. Ejemplos comentados de reglas y consultas Prolog

### Ejemplo de regla comentada (`motor/inferencia.pl`)
```prolog
% El corte vive aqui para no podar otras enfermedades en findall/3.
% Si la enfermedad cumple un criterio de exclusion, se fuerza Score = 0 y Nivel = descartada.
evaluar_probabilidad_enf(CasoId, Enfermedad, 0, descartada) :-
    diagnostico_descartado(CasoId, Enfermedad, _),
    !.
evaluar_probabilidad_enf(CasoId, Enfermedad, Score, Nivel) :-
    puntaje_bruto_enfermedad(CasoId, Enfermedad, Score),
    clasificar_probabilidad(Score, Nivel).
```

### Ejemplos de consultas desde `swipl`
```prolog
?- consult('logic-detective-mvp/prolog/main.pl').
true.

% 1. Consultar diagnóstico más probable del Caso 1
?- api_diagnostico_final(caso_fiebre, Enf, Score, Nivel).
Enf = dengue,
Score = 100,
Nivel = alta.

% 2. Verificar por qué se descarta ibuprofeno en Caso 1
?- api_meds_descartados(caso_fiebre, dengue, ibuprofeno, Tipo, Motivo).
Tipo = contraindicacion_diagnostico,
Motivo = 'Ibuprofeno está contraindicado en dengue.'.

% 3. Consultar medicamentos seguros y alternativa en Caso 3 (alergia a penicilina + warfarina + HTA)
?- api_meds_seguros(caso_respiratorio, sinusitis, MedId, Nombre, Dosis).
MedId = paracetamol, Nombre = 'Paracetamol', ... ;
MedId = azitromicina, Nombre = 'Azitromicina', ... ;
MedId = doxiciclina, Nombre = 'Doxiciclina', ... ;
MedId = solucion_salina_nasal, Nombre = 'Solución Salina Nasal 0.9%', ... .

% 4. Consultar contradicciones del Caso 2
?- api_contradiccion_evidencia(caso_digestivo, DeclId, EvId, Exp).
DeclId = decl_d5,
EvId = sangre_oculta_heces,
Exp = 'La paciente niega sangre en heces, pero el examen clínico y sangre oculta confirman disentería.'.
```

---

## 6. Evidencia de pruebas de consultas en Prolog

Las pruebas lógicas se encuentran en `logic-detective-mvp/prolog/pruebas/` y se ejecutan con:

```bash
swipl -g "consult('logic-detective-mvp/prolog/pruebas/prueba_todo.plt'), run_tests, halt" -t "halt(1)"
```

Suites cubiertas (`plunit`):
- `prueba_caso1.plt`: Verifica 4 candidatas, datos completos del paciente, >= 10 evidencias, >= 5 antecedentes, >= 5 declaraciones y descarte de `ibuprofeno`, `aspirina` y `naproxeno` en dengue.
- `prueba_caso2.plt`: Verifica requisitos mínimos del Caso 2 y discriminación temporal/laboratorio hacia `amebiasis`.
- `prueba_caso3.plt`: Verifica requisitos mínimos del Caso 3 y filtrado por alergia a penicilina, hipertensión (`pseudoefedrina`) e interacción con warfarina.
- `prueba_farmacia.plt`: Verifica mínimo de 15 medicamentos en catálogo, recomendación de `paracetamol` y `azitromicina`, descartes por embarazo/edad y bloqueo preventivo de AINEs si dengue no ha sido descartado.
- `prueba_inferencia.plt`: Verifica diagnósticos ganadores en los 3 casos, alarmas, asociaciones, exclusión por valor disparador y aislamiento entre sesiones (`_sesion`).
- `prueba_contradicciones_explicador.plt`: Verifica contradicciones en los 3 casos, generación de `informe_final_caso/2`, fachada `api_*`, CRUD dinámico y requisito de descubrimiento previo en contradicciones progresivas.
