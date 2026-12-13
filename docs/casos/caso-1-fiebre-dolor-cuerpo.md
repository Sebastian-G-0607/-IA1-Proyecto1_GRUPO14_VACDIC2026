# Caso 1: Fiebre y dolor de cuerpo

**Archivo fuente:** [`caso1_fiebre.pl`](../../logic-detective-mvp/prolog/casos/caso1_fiebre.pl)

## Datos del caso

| Campo | Contenido |
|---|---|
| ID | `caso_fiebre` |
| Nombre | Fiebre y dolor de cuerpo |
| Nivel | Intermedio |
| Paciente | Mateo Morales, 24 años, 68 kg |
| Embarazo | No |
| Alergias | Ninguna |
| Condición crónica | Gastritis leve |
| Medicación actual | Omeprazol |

El motivo de consulta describe fiebre de 72 horas, dolor retroocular, mialgias y erupción leve.

## Diagnóstico diferencial

1. Dengue
2. Influenza estacional
3. COVID-19
4. Faringitis bacteriana

## Evidencias

El caso contiene 12 evidencias: fiebre alta, dolor retroocular, mialgias, cefalea, rash petequial, dolor abdominal, trombocitopenia, NS1 positivo, pruebas negativas de influenza y COVID-19, ausencia de exudado y ausencia de tos.

## Antecedentes

- Viaje a zona costera tropical.
- Picaduras de mosquitos.
- Sin vacuna reciente contra influenza.
- Contacto reciente con cuadro gripal.
- Antecedente de gastritis.

## Declaraciones y contradicciones

- El paciente niega viajes; la hermana confirma viaje a la costa.
- El paciente niega lesiones cutáneas; el examen registra petequias.
- Declara intención de automedicarse con ibuprofeno.
- Reitera dolor ocular constante.

## Criterios principales

- **Dengue:** fiebre, dolor retroocular, trombocitopenia, NS1 positivo y antecedentes endémicos.
- **Influenza:** fiebre/mialgias/cefalea, pero prueba rápida negativa.
- **COVID-19:** fiebre/mialgias/contacto, pero prueba negativa y criterio mínimo respiratorio incompleto.
- **Faringitis:** fiebre, pero no existe exudado amigdalino.

## Diagnóstico y tratamiento

El diagnóstico más probable documentado es **dengue**. El sistema aplica alarma por dolor abdominal y trombocitopenia.

Antes de tratar, se bloquean **ibuprofeno, aspirina y naproxeno** por sospecha/diagnóstico de dengue y por riesgo hemorrágico. El tratamiento seguro puede incluir opciones farmacológicas compatibles; la recomendación final debe validar las conclusiones del recomendador en tiempo de ejecución.

No sustituye atención médica: este caso incluye signos de alarma y requiere vigilancia clínica.
