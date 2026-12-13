# Caso 2: Malestar digestivo

**Archivo fuente:** [`caso2_digestivo.pl`](../../logic-detective-mvp/prolog/casos/caso2_digestivo.pl)

## Datos del caso

| Campo | Contenido |
|---|---|
| ID | `caso_digestivo` |
| Nombre | Malestar digestivo |
| Nivel | Intermedio |
| Paciente | Lucía Fernández, 35 años, 76 kg |
| Embarazo | No |
| Alergias | Sulfonamidas |
| Condición crónica | Ninguna |
| Medicación actual | Ninguna |

## Diagnóstico diferencial

1. Gastroenteritis viral
2. Intoxicación alimentaria
3. Amebiasis intestinal
4. Gastritis aguda

## Evidencias

El caso contiene 12 evidencias: dolor cólico, diarrea con moco/sangre, tenesmo, febrícula, deshidratación leve, ausencia de ardor epigástrico y vómitos, evolución de 120 horas, trofozoítos positivos, coprocultivo negativo, panel viral negativo y sangre oculta positiva.

## Antecedentes

- Ensalada fresca y bebida sin hervir consumidas en la calle.
- Agua no potable.
- Alergia a sulfonamidas.
- Sin consumo reciente de AINEs.
- Otros familiares sin cuadro agudo.

## Declaraciones y contradicciones

- La paciente afirma inicio anoche; el esposo indica 5 días de evolución.
- Niega comida callejera; el esposo confirma ensalada comprada en el mercado.
- Niega sangre en las deposiciones; sangre oculta y signos clínicos son positivos.

## Criterios principales

- **Amebiasis:** evolución prolongada, disentería, trofozoítos y sangre oculta.
- **Gastroenteritis viral:** panel viral negativo y duración incompatible.
- **Intoxicación alimentaria:** evolución menor a 24 horas, pero el caso dura 120 horas.
- **Gastritis:** no existe ardor epigástrico.

## Diagnóstico y tratamiento

El diagnóstico ganador documentado es **amebiasis intestinal**. El sistema descarta la intoxicación por duración prolongada y la gastritis por ausencia de ardor.

La alergia a sulfonamidas limita antibióticos. La recomendación final debe provenir de las consultas Prolog y debe considerarse el riesgo de absceso hepático.
