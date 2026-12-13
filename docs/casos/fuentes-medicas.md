# Fuentes médicas y farmacológicas

Este documento consolida las fuentes bibliográficas descritas en `fuentes_medicamentos.md`, entregado como insumo para la documentación del catálogo de `logic-detective-mvp/prolog/farmacia/catalogo.pl`.

> **Aviso académico:** las fuentes y dosis se recopilan con fines académicos. No son una prescripción médica, y las decisiones clínicas o farmacológicas deben ser verificadas por un profesional de la salud.

## Fuentes de referencia

1. **Organización Panamericana de la Salud (OPS) / Organización Mundial de la Salud (OMS).** (2022). *Directrices para el diagnóstico clínico y el tratamiento del dengue, el chikunguña y el zika*.  
   https://www.paho.org/es/documentos/directrices-para-diagnostico-clinico-tratamiento-dengue-chikunguna-zika  
   **Uso documentado:** referencia para dengue, hidratación oral, paracetamol y precaución/evitación de AINEs debido al riesgo de hemorragia.

2. **Biblioteca Nacional de Medicina de los Estados Unidos (NIH/NLM).** (s. f.). *Medicinas, hierbas y suplementos*. MedlinePlus en español.  
   https://medlineplus.gov/spanish/druginformation.html  
   **Uso documentado:** información general de medicamentos, indicaciones, dosis de referencia y precauciones, entre ellas riesgos asociados a analgésicos y antibióticos.

3. **National Library of Medicine (NIH).** (s. f.). *DailyMed: Official Drug Labeling Database*.  
   https://dailymed.nlm.nih.gov/  
   **Uso documentado:** fichas oficiales de medicamentos, restricciones, advertencias e interacciones; el material de referencia identifica especialmente las interacciones con warfarina y la advertencia omeprazol-clopidogrel.

4. **Agencia Española de Medicamentos y Productos Sanitarios (AEMPS).** (s. f.). *Centro de Información online de Medicamentos (CIMA): fichas técnicas y prospectos*.  
   https://cima.aemps.es  
   **Uso documentado:** consulta de posología, contraindicaciones y advertencias, incluidas las restricciones de algunos antibióticos, tetraciclinas y descongestionantes.

5. **Organización Mundial de la Salud (OMS).** (2025). *WHO Model List of Essential Medicines*.  
   https://www.who.int/groups/expert-committee-on-selection-and-use-of-essential-medicines/essential-medicines-lists  
   **Uso documentado:** referencia general para selección de medicamentos esenciales que aparecen en el catálogo, como sales de rehidratación oral, antibióticos, metronidazol, omeprazol y loratadina.

## Mapeo al catálogo

| Medicamentos o grupo | Aspectos modelados en `catalogo.pl` | Fuentes relacionadas |
|---|---|---|
| Paracetamol | Uso antipirético/analgésico y precaución hepática | OPS/OMS, MedlinePlus, OMS |
| Ibuprofeno, aspirina y naproxeno | AINEs; riesgo en dengue y restricciones/precauciones | OPS/OMS, MedlinePlus, AEMPS |
| Oseltamivir | Antiviral para influenza, dosis y restricciones | DailyMed, AEMPS |
| Amoxicilina y amoxicilina/clavulanato | Indicaciones y contraindicaciones de betalactámicos | MedlinePlus, AEMPS, OMS |
| Azitromicina y claritromicina | Macrólidos, precauciones cardiacas e interacciones | DailyMed, AEMPS, OMS |
| Doxiciclina | Restricciones de edad, embarazo y precauciones | MedlinePlus, AEMPS, OMS |
| Sales de rehidratación oral | Rehidratación en cuadros diarreicos y dengue | OPS/OMS, OMS |
| Metronidazol, tinidazol y nitazoxanida | Tratamiento antiparasitario y restricciones | MedlinePlus, DailyMed, OMS |
| Omeprazol y famotidina | Tratamiento gástrico y consideración de interacción con clopidogrel | DailyMed, MedlinePlus, AEMPS |
| Loratadina, pseudoefedrina y solución salina nasal | Manejo sintomático y restricciones de descongestionantes | MedlinePlus, AEMPS, OMS |

## Interacciones descritas en el catálogo

El catálogo codifica siete interacciones en `interaccion_farmaco/4`. El archivo de fuentes identifica como respaldos:

- AINEs/aspirina con warfarina: riesgo hemorrágico.
- Metronidazol o claritromicina con warfarina: posible aumento del efecto anticoagulante y riesgo hemorrágico.
- Omeprazol con clopidogrel: posible reducción de activación de clopidogrel.
- AINEs con losartán: posible disminución del efecto antihipertensivo y aumento de riesgo renal.
- Pseudoefedrina con losartán: posible interferencia con el control de la presión arterial.

Fuentes asociadas: DailyMed, FDA y fichas técnicas de AEMPS/CIMA, según el mapeo del documento de referencia.

## Referencias en formato APA 7.ª edición

- Agencia Española de Medicamentos y Productos Sanitarios. (s. f.). *Centro de Información online de Medicamentos (CIMA)*. Ministerio de Sanidad de España. https://cima.aemps.es
- Biblioteca Nacional de Medicina de los Estados Unidos. (s. f.). *DailyMed*. National Institutes of Health. https://dailymed.nlm.nih.gov/
- Biblioteca Nacional de Medicina de los Estados Unidos. (s. f.). *Medicinas, hierbas y suplementos*. MedlinePlus. https://medlineplus.gov/spanish/druginformation.html
- Organización Mundial de la Salud. (2025). *WHO Model List of Essential Medicines*. https://www.who.int/groups/expert-committee-on-selection-and-use-of-essential-medicines/essential-medicines-lists
- Organización Panamericana de la Salud. (2022). *Directrices para el diagnóstico clínico y el tratamiento del dengue, el chikunguña y el zika*. https://www.paho.org/es/documentos/directrices-para-diagnostico-clinico-tratamiento-dengue-chikunguna-zika

## Alcance de las fuentes

Estas referencias documentan principalmente el **catálogo farmacológico**. Para afirmaciones específicas de diagnóstico, síntomas, pruebas, evolución y signos de alarma de cada caso, agregar también la guía clínica correspondiente y señalar qué regla o hecho Prolog respalda.
