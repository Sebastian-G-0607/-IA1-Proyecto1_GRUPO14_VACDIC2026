# Manual de Usuario

Este manual describe el uso de Logic Detective desde `/ui`.

## 1. Inicio

1. Abra [https://18-207-144-159.nip.io/ui/](https://18-207-144-159.nip.io/ui/)
2. Escriba el nombre del investigador si el sistema lo solicita.
3. Revise el propósito del sistema y los casos disponibles.

![](../images/mu1.png)

## 2. Seleccionar un caso

Seleccione una tarjeta de caso. El sistema muestra el nivel de dificultad, motivo de consulta y una identificación única.

Casos disponibles:

- Fiebre y dolor de cuerpo.
- Malestar digestivo.
- Problema respiratorio.

## 3. Iniciar una consulta

Al iniciar una consulta el sistema genera un `consulta_id`, muestra el paciente y las enfermedades candidatas, y mantiene ocultos hallazgos no descubiertos.
### Primera parte 
![](../images/mu2.png)
![](../images/mu3.png)

## 4. Investigación progresiva

Use las acciones disponibles para:

- Interrogar al paciente o familiar.
- Revisar antecedentes.
- Examinar síntomas y signos.
- Solicitar pruebas.
- Consultar la línea temporal.
- Solicitar pistas.
- Detectar contradicciones.
- Consultar el análisis lógico y probabilidades.

Cada acción se añade a la bitácora.

![](../images/mu4.png)
![](../images/mu5.png)
![](../images/mu6.png)

## 5. Diagnóstico final

1. Seleccione una enfermedad candidata.
2. Agregue observaciones.
3. Emita el diagnóstico.

El informe muestra:

- Diagnóstico emitido y acierto.
- Evidencia suficiente.
- Diagnóstico más probable.
- Enfermedades compatibles y descartadas.
- Alarmas médicas.
- Medicamentos seguros.
- Medicamentos descartados y motivo.
- Alternativas.
- Reglas activadas.

![](../images/mu4.png)
![](../images/mu5.png)
![](../images/mu6.png)


## 6. Descargar el informe

Desde la vista de informe use la opción de descarga HTML. También puede consultarse mediante `GET /api/consulta/{consulta_id}/informe`.

![](../images/mu7.png)


## 7. Administración

En `/ui/admin` puede gestionar casos, pacientes, enfermedades, evidencias, antecedentes, declaraciones, criterios, pistas y medicamentos.

Las modificaciones se sincronizan con hechos dinámicos de Prolog. Antes de crear identificadores, revise el formato de átomo:

![](../images/mu8.png)