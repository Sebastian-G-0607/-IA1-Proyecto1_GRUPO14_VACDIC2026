:- encoding(utf8).
% caso2_digestivo.pl - Caso 2: Malestar digestivo

:- discontiguous criterio_sintoma/4.
:- discontiguous criterio_antecedente/4.
:- discontiguous criterio_exclusion/5.

caso(caso_digestivo,
     'Malestar digestivo',
     intermedio,
     'Paciente de 35 años con dolor abdominal cólico, diarrea con moco y estrías de sangre de 5 días de evolución tras consumir alimentos en la calle.').

paciente(caso_digestivo, 'Lucía Fernández', 35, 76, no, [sulfonamidas], [ninguna], [ninguno]).

% Enfermedades candidatas
enfermedad_candidata(caso_digestivo, gastroenteritis_viral, 'Gastroenteritis viral').
enfermedad_candidata(caso_digestivo, intoxicacion_alimentaria, 'Intoxicación alimentaria').
enfermedad_candidata(caso_digestivo, amebiasis, 'Amebiasis intestinal').
enfermedad_candidata(caso_digestivo, gastritis, 'Gastritis aguda').

% Evidencias clinicas
evidencia(caso_digestivo, dolor_abdominal_colico, sintoma, presente, 120,
          'Dolor abdominal tipo cólico en cuadrante inferior izquierdo desde hace 5 días').
evidencia(caso_digestivo, diarrea_moco_sangre, signo, presente, 120,
          'Deposiciones semilíquidas frecuentes con moco y estrías de sangre').
evidencia(caso_digestivo, tenesmo_rectal, sintoma, presente, 96,
          'Sensación persistente de evacuación incompleta (tenesmo)').
evidencia(caso_digestivo, febricula, signo, presente, 72,
          'Temperatura de 37.8 °C intermitente').
evidencia(caso_digestivo, deshidratacion_leve, signo, presente, 24,
          'Mucosas orales ligeramente secas, sin hipotensión').
evidencia(caso_digestivo, ardor_epigastrico, sintoma, ausente, 120,
          'Sin pirosis ni dolor urente en epigastrio relacionado con el ayuno').
evidencia(caso_digestivo, vomitos_incoercibles, sintoma, ausente, 120,
          'Sin vómitos agudos en las primeras horas del cuadro').
evidencia(caso_digestivo, evolucion_prolongada_120h, signo, presente, 120,
          'Evolución continua de 120 horas (5 días) sin resolución espontánea').
evidencia(caso_digestivo, copro_trofozoitos_ameba, prueba, positivo, 4,
          'Examen coprológico directo: presencia de trofozoítos de Entamoeba histolytica').
evidencia(caso_digestivo, coprocultivo_bacteriano, prueba, negativo, 4,
          'Coprocultivo negativo para Salmonella, Shigella y Campylobacter').
evidencia(caso_digestivo, prueba_rotavirus_heces, prueba, negativo, 4,
          'Panel viral en heces negativo').
evidencia(caso_digestivo, sangre_oculta_heces, prueba, positivo, 4,
          'Sangre oculta en heces positiva').

% Antecedentes y factores de riesgo
antecedente(caso_digestivo, consumo_ensalada_callejera, alimento,
            'Consumió ensalada fresca y agua sin hervir en puesto ambulante hace 7 días').
antecedente(caso_digestivo, agua_no_potable, exposicion,
            'Consumo ocasional de agua de chorro sin filtrar en su lugar de trabajo').
antecedente(caso_digestivo, alergia_sulfas, cronica,
            'Antecedente de urticaria severa tras uso de trimetoprim-sulfametoxazol').
antecedente(caso_digestivo, sin_aine_reciente, medicamento,
            'Niega consumo reciente de AINEs, corticoides o alcohol en exceso').
antecedente(caso_digestivo, familiar_sin_cuadro_agudo, contacto,
            'Ningún otro miembro del hogar presenta vómitos agudos tras la cena de ayer').

% Declaraciones
declaracion(caso_digestivo, decl_d1, paciente, inicio_anoche,
            'Paciente afirma: Esto me empezó apenas anoche después de cenar en casa.').
declaracion(caso_digestivo, decl_d2, familiar, evolucion_cinco_dias,
            'Esposo indica: Lleva 5 días con dolor de estómago y yendo al baño a cada rato.').
declaracion(caso_digestivo, decl_d3, paciente, niega_comida_calle,
            'Paciente afirma: Yo nunca como en la calle, siempre cocino en mi casa.').
declaracion(caso_digestivo, decl_d4, familiar, confirma_mercado,
            'Esposo comenta: El lunes almorzamos ensalada y fresco natural en el mercado.').
declaracion(caso_digestivo, decl_d5, paciente, niega_sangre_heces,
            'Paciente refiere: Solo he tenido diarrea normal, sin sangre ni moco.').

% Pistas
pista_caso(caso_digestivo, 1, 'Verifique la duración real del cuadro (120 horas) para descartar intoxicación alimentaria aguda.').
pista_caso(caso_digestivo, 2, 'El examen coprológico directo y la presencia de sangre oculta son decisivos.').
pista_caso(caso_digestivo, 3, 'Recuerde verificar alergias previas antes de elegir tratamiento antiparasitario o antibiótico.').

% Criterios clinicos
criterio_sintoma(caso_digestivo, amebiasis, dolor_abdominal_colico, 15).
criterio_sintoma(caso_digestivo, amebiasis, diarrea_moco_sangre, 25).
criterio_sintoma(caso_digestivo, amebiasis, tenesmo_rectal, 15).
criterio_sintoma(caso_digestivo, amebiasis, copro_trofozoitos_ameba, 35).
criterio_sintoma(caso_digestivo, amebiasis, sangre_oculta_heces, 15).
criterio_antecedente(caso_digestivo, amebiasis, consumo_ensalada_callejera, 15).
criterio_antecedente(caso_digestivo, amebiasis, agua_no_potable, 15).
criterio_evolucion(caso_digestivo, amebiasis, 48, 336).
criterio_minimo(caso_digestivo, amebiasis, [diarrea_moco_sangre, copro_trofozoitos_ameba]).

criterio_sintoma(caso_digestivo, gastroenteritis_viral, dolor_abdominal_colico, 10).
criterio_sintoma(caso_digestivo, gastroenteritis_viral, febricula, 10).
criterio_sintoma(caso_digestivo, gastroenteritis_viral, deshidratacion_leve, 10).
criterio_evolucion(caso_digestivo, gastroenteritis_viral, 12, 72).
criterio_minimo(caso_digestivo, gastroenteritis_viral, [dolor_abdominal_colico, deshidratacion_leve]).
criterio_exclusion(caso_digestivo, gastroenteritis_viral, prueba_rotavirus_heces, negativo,
                   'Panel viral negativo y evolución de 120 horas con disentería descartan gastroenteritis viral típica.').

criterio_sintoma(caso_digestivo, intoxicacion_alimentaria, dolor_abdominal_colico, 15).
criterio_antecedente(caso_digestivo, intoxicacion_alimentaria, consumo_ensalada_callejera, 10).
criterio_evolucion(caso_digestivo, intoxicacion_alimentaria, 1, 24).
criterio_minimo(caso_digestivo, intoxicacion_alimentaria, [dolor_abdominal_colico, vomitos_incoercibles]).
criterio_exclusion(caso_digestivo, intoxicacion_alimentaria, evolucion_prolongada_120h, presente,
                   'Evolución de 120 horas sin vómitos agudos descarta intoxicación alimentaria (cuadro < 24h).').

criterio_sintoma(caso_digestivo, gastritis, dolor_abdominal_colico, 5).
criterio_evolucion(caso_digestivo, gastritis, 24, 720).
criterio_minimo(caso_digestivo, gastritis, [ardor_epigastrico]).
criterio_exclusion(caso_digestivo, gastritis, ardor_epigastrico, ausente,
                   'Ausencia de ardor epigástrico y presencia de diarrea disentérica descartan gastritis aislada.').

% Alarmas, asociaciones y contradicciones
sintoma_alarma(caso_digestivo, diarrea_moco_sangre,
               'Diarrea con moco y sangre (disentería) por 5 días requiere seguimiento médico para descartar colitis amebiana invasiva.').

enfermedad_asociada(amebiasis, absceso_hepatico_amebiano,
                    'Complicación extraintestinal posible si la infección por Entamoeba histolytica no recibe tratamiento específico.').
enfermedad_asociada(gastroenteritis_viral, deshidratacion_moderada,
                    'Pérdida hidroelectrolítica en cuadros diarreicos sin reposición oral.').

conflicto_declaraciones(caso_digestivo, decl_d1, decl_d2,
                        'La paciente afirma que inició anoche, pero su esposo reporta 5 días continuos de síntomas.').
conflicto_declaraciones(caso_digestivo, decl_d3, decl_d4,
                        'La paciente niega comer en la calle, pero su esposo confirma consumo de ensalada y fresco en mercado.').
conflicto_evidencia(caso_digestivo, decl_d5, sangre_oculta_heces,
                    'La paciente niega sangre en heces, pero el examen clínico y sangre oculta confirman disentería.').

% Regla especifica: discriminacion por evolucion y laboratorio
discriminar_caso2_evolucion_lab(CasoId, amebiasis, Motivo) :-
    evidencia(CasoId, evolucion_prolongada_120h, _, presente, Horas, _),
    Horas > 72,
    evidencia(CasoId, copro_trofozoitos_ameba, prueba, positivo, _, _),
    Motivo = 'Evolución > 72h combinada con trofozoítos positivos en coprológico confirma amebiasis y descarta cuadros agudos < 24h.'.

discriminar_caso2_evolucion_lab(CasoId, intoxicacion_alimentaria, Motivo) :-
    evidencia(CasoId, evolucion_prolongada_120h, _, presente, Horas, _),
    Horas > 24,
    Motivo = 'Tiempo de evolución superior a 24 horas descarta intoxicación alimentaria aguda.'.
