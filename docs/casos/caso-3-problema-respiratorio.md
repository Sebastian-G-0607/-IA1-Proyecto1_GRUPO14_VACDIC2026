# Caso 3: Problema respiratorio

**Archivo fuente:** [`caso3_respiratorio.pl`](../../logic-detective-mvp/prolog/casos/caso3_respiratorio.pl)

## Datos del caso

| Campo | Contenido |
|---|---|
| ID | `caso_respiratorio` |
| Nombre | Problema respiratorio |
| Nivel | Avanzado |
| Paciente | Roberto Castillo, 52 años, 82 kg |
| Embarazo | No |
| Alergias | Penicilina |
| Condición crónica | Hipertensión arterial |
| Medicación actual | Losartán y warfarina |

## Diagnóstico diferencial

1. Resfriado común
2. Rinitis alérgica
3. Sinusitis bacteriana aguda
4. Bronquitis aguda

## Evidencias

El caso contiene 12 evidencias: congestión purulenta, dolor facial, fiebre moderada, hiposmia, cefalea sinusal, sensibilidad sinusal, ausencia de tos/sibilancias/estornudos, panel IgE negativo, radiografía positiva y presión arterial elevada.

## Antecedentes

- Infección respiratoria previa.
- Alergia a penicilina.
- Hipertensión crónica.
- Uso diario de losartán y warfarina.
- Exposición a cambios bruscos de temperatura.

## Declaraciones y contradicciones

- El paciente niega medicación diaria; su hija confirma losartán y warfarina.
- Declara 2 días de evolución; la familiar confirma casi 12 días.
- Recuerda una reacción previa a penicilina.

## Criterios principales

- **Sinusitis:** dolor facial, congestión purulenta, radiografía positiva y evolución mayor a 10 días.
- **Resfriado:** radiografía positiva y evolución prolongada permiten exclusión.
- **Rinitis alérgica:** IgE negativa y ausencia de prurito/estornudos permiten exclusión.
- **Bronquitis:** ausencia de tos productiva y sibilancias permite exclusión.

## Diagnóstico y tratamiento

El diagnóstico ganador documentado es **sinusitis bacteriana aguda**.

La selección farmacológica bloquea:

- Penicilinas por alergia.
- Pseudoefedrina por hipertensión.
- AINEs por interacción con warfarina.
- Los antibióticos deben seleccionarse considerando la alergia y el riesgo hemorrágico.
