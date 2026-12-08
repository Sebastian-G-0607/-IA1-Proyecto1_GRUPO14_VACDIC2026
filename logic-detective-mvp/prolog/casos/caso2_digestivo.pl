:- encoding(utf8).
% caso2_digestivo.pl - Caso 2: Malestar digestivo

:- discontiguous criterio_sintoma/4.
:- discontiguous criterio_antecedente/4.
:- discontiguous criterio_exclusion/5.

caso(caso_digestivo,
     'Malestar digestivo',
     intermedio,
     'Paciente de 35 anos con dolor abdominal colico, diarrea con moco y estrias de sangre de 5 dias de evolucion tras consumir alimentos en la calle.').

paciente(caso_digestivo, 'Lucia Fernandez', 35, 76, no, [sulfonamidas], [ninguna], [ninguno]).

% Enfermedades candidatas
enfermedad_candidata(caso_digestivo, gastroenteritis_viral, 'Gastroenteritis viral').
enfermedad_candidata(caso_digestivo, intoxicacion_alimentaria, 'Intoxicacion alimentaria').
enfermedad_candidata(caso_digestivo, amebiasis, 'Amebiasis intestinal').
enfermedad_candidata(caso_digestivo, gastritis, 'Gastritis aguda').

% Evidencias clinicas
evidencia(caso_digestivo, dolor_abdominal_colico, sintoma, presente, 120,
          'Dolor abdominal tipo colico en cuadrante inferior izquierdo desde hace 5 dias').
evidencia(caso_digestivo, diarrea_moco_sangre, signo, presente, 120,
          'Deposiciones semiliquidas frecuentes con moco y estrias de sangre').
evidencia(caso_digestivo, tenesmo_rectal, sintoma, presente, 96,
          'Sensacion persistente de evacuacion incompleta (tenesmo)').
evidencia(caso_digestivo, febricula, signo, presente, 72,
          'Temperatura de 37.8 C intermitente').
evidencia(caso_digestivo, deshidratacion_leve, signo, presente, 24,
          'Mucosas orales ligeramente secas, sin hipotension').
evidencia(caso_digestivo, ardor_epigastrico, sintoma, ausente, 120,
          'Sin pirosis ni dolor urente en epigastrio relacionado con el ayuno').
evidencia(caso_digestivo, vomitos_incoercibles, sintoma, ausente, 120,
          'Sin vomitos agudos en las primeras horas del cuadro').
evidencia(caso_digestivo, evolucion_prolongada_120h, signo, presente, 120,
          'Evolucion continua de 120 horas (5 dias) sin resolucion espontanea').
evidencia(caso_digestivo, copro_trofozoitos_ameba, prueba, positivo, 4,
          'Examen coprologico directo: presencia de trofozoitos de Entamoeba histolytica').
evidencia(caso_digestivo, coprocultivo_bacteriano, prueba, negativo, 4,
          'Coprocultivo negativo para Salmonella, Shigella y Campylobacter').
evidencia(caso_digestivo, prueba_rotavirus_heces, prueba, negativo, 4,
          'Panel viral en heces negativo').
evidencia(caso_digestivo, sangre_oculta_heces, prueba, positivo, 4,
          'Sangre oculta en heces positiva').

% Antecedentes y factores de riesgo
antecedente(caso_digestivo, consumo_ensalada_callejera, alimento,
            'Consumio ensalada fresca y agua sin hervir en puesto ambulante hace 7 dias').
antecedente(caso_digestivo, agua_no_potable, exposicion,
            'Consumo ocasional de agua de chorro sin filtrar en su lugar de trabajo').
antecedente(caso_digestivo, alergia_sulfas, cronica,
            'Antecedente de urticaria severa tras uso de trimetoprim-sulfametoxazol').
antecedente(caso_digestivo, sin_aine_reciente, medicamento,
            'Niega consumo reciente de AINEs, corticoides o alcohol en exceso').
antecedente(caso_digestivo, familiar_sin_cuadro_agudo, contacto,
            'Ningun otro miembro del hogar presenta vomitos agudos tras la cena de ayer').

% Declaraciones
declaracion(caso_digestivo, decl_d1, paciente, inicio_anoche,
            'Paciente afirma: Esto me empezo apenas anoche despues de cenar en casa.').
declaracion(caso_digestivo, decl_d2, familiar, evolucion_cinco_dias,
            'Esposo indica: Lleva 5 dias con dolor de estomago y yendo al bano a cada rato.').
declaracion(caso_digestivo, decl_d3, paciente, niega_comida_calle,
            'Paciente afirma: Yo nunca como en la calle, siempre cocino en mi casa.').
declaracion(caso_digestivo, decl_d4, familiar, confirma_mercado,
            'Esposo comenta: El lunes almorzamos ensalada y fresco natural en el mercado.').
declaracion(caso_digestivo, decl_d5, paciente, niega_sangre_heces,
            'Paciente refiere: Solo he tenido diarrea normal, sin sangre ni moco.').

% Pistas
pista_caso(caso_digestivo, 1, 'Verifique la duracion real del cuadro (120 horas) para descartar intoxicacion alimentaria aguda.').
pista_caso(caso_digestivo, 2, 'El examen coprologico directo y la presencia de sangre oculta son decisivos.').
pista_caso(caso_digestivo, 3, 'Recuerde verificar alergias previas antes de elegir tratamiento antiparasitario o antibiotico.').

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
                   'Panel viral negativo y evolucion de 120 horas con disenteria descartan gastroenteritis viral tipica.').

criterio_sintoma(caso_digestivo, intoxicacion_alimentaria, dolor_abdominal_colico, 15).
criterio_antecedente(caso_digestivo, intoxicacion_alimentaria, consumo_ensalada_callejera, 10).
criterio_evolucion(caso_digestivo, intoxicacion_alimentaria, 1, 24).
criterio_minimo(caso_digestivo, intoxicacion_alimentaria, [dolor_abdominal_colico, vomitos_incoercibles]).
criterio_exclusion(caso_digestivo, intoxicacion_alimentaria, evolucion_prolongada_120h, presente,
                   'Evolucion de 120 horas sin vomitos agudos descarta intoxicacion alimentaria (cuadro < 24h).').

criterio_sintoma(caso_digestivo, gastritis, dolor_abdominal_colico, 5).
criterio_evolucion(caso_digestivo, gastritis, 24, 720).
criterio_minimo(caso_digestivo, gastritis, [ardor_epigastrico]).
criterio_exclusion(caso_digestivo, gastritis, ardor_epigastrico, ausente,
                   'Ausencia de ardor epigastrico y presencia de diarrea disenterica descartan gastritis aislada.').

% Alarmas, asociaciones y contradicciones
sintoma_alarma(caso_digestivo, diarrea_moco_sangre,
               'Diarrea con moco y sangre (disenteria) por 5 dias requiere seguimiento medico para descartar colitis amebiana invasiva.').

enfermedad_asociada(amebiasis, absceso_hepatico_amebiano,
                    'Complicacion extraintestinal posible si la infeccion por Entamoeba histolytica no recibe tratamiento especifico.').
enfermedad_asociada(gastroenteritis_viral, deshidratacion_moderada,
                    'Perdida hidroelectrolitica en cuadros diarreicos sin reposicion oral.').

conflicto_declaraciones(caso_digestivo, decl_d1, decl_d2,
                        'La paciente afirma que inicio anoche, pero su esposo reporta 5 dias continuos de sintomas.').
conflicto_declaraciones(caso_digestivo, decl_d3, decl_d4,
                        'La paciente niega comer en la calle, pero su esposo confirma consumo de ensalada y fresco en mercado.').
conflicto_evidencia(caso_digestivo, decl_d5, sangre_oculta_heces,
                    'La paciente niega sangre en heces, pero el examen clinico y sangre oculta confirman disenteria.').

% Regla especifica: discriminacion por evolucion y laboratorio
discriminar_caso2_evolucion_lab(CasoId, amebiasis, Motivo) :-
    evidencia(CasoId, evolucion_prolongada_120h, _, presente, Horas, _),
    Horas > 72,
    evidencia(CasoId, copro_trofozoitos_ameba, prueba, positivo, _, _),
    Motivo = 'Evolucion > 72h combinada con trofozoitos positivos en coprologico confirma amebiasis y descarta cuadros agudos < 24h.'.

discriminar_caso2_evolucion_lab(CasoId, intoxicacion_alimentaria, Motivo) :-
    evidencia(CasoId, evolucion_prolongada_120h, _, presente, Horas, _),
    Horas > 24,
    Motivo = 'Tiempo de evolucion superior a 24 horas descarta intoxicacion alimentaria aguda.'.
