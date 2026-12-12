:- encoding(utf8).
% caso1_fiebre.pl - Caso 1: Fiebre y dolor de cuerpo

:- discontiguous criterio_sintoma/4.
:- discontiguous criterio_antecedente/4.
:- discontiguous criterio_exclusion/5.

caso(caso_fiebre,
     'Fiebre y dolor de cuerpo',
     intermedio,
     'Paciente de 24 años con fiebre alta de 3 días, dolor detrás de los ojos, mialgias intensas y erupción cutánea leve.').

paciente(caso_fiebre, 'Mateo Morales', 24, 68, no, [ninguna], [gastritis_leve], [omeprazol]).

% Enfermedades candidatas
enfermedad_candidata(caso_fiebre, dengue, 'Dengue').
enfermedad_candidata(caso_fiebre, influenza, 'Influenza estacional').
enfermedad_candidata(caso_fiebre, covid_19, 'COVID-19').
enfermedad_candidata(caso_fiebre, faringitis_bacteriana, 'Faringitis bacteriana').

% Evidencias clinicas
evidencia(caso_fiebre, fiebre_alta, sintoma, presente, 72,
          'Fiebre súbita de 39.2 °C de 72 horas de evolución').
evidencia(caso_fiebre, dolor_retroocular, sintoma, presente, 60,
          'Dolor intenso detrás de los ojos al movilizar la mirada').
evidencia(caso_fiebre, mialgias_intensas, sintoma, presente, 68,
          'Dolor muscular y articular generalizado (fiebre quebrantahuesos)').
evidencia(caso_fiebre, cefalea_frontal, sintoma, presente, 66,
          'Cefalea frontal pulsátil desde el inicio del cuadro').
evidencia(caso_fiebre, rash_petequial, signo, presente, 24,
          'Exantema maculopapular y petequias discretas en antebrazos').
evidencia(caso_fiebre, dolor_abdominal_alarma, signo, presente, 8,
          'Dolor abdominal continuo moderado a la palpación en epigastrio').
evidencia(caso_fiebre, trombocitopenia, prueba, positivo, 6,
          'Hemograma: plaquetas en 92,000/uL (trombocitopenia)').
evidencia(caso_fiebre, prueba_ns1_dengue, prueba, positivo, 4,
          'Prueba rápida antígeno NS1 para dengue positiva').
evidencia(caso_fiebre, prueba_influenza, prueba, negativo, 4,
          'Prueba rápida de antígeno para Influenza A/B negativa').
evidencia(caso_fiebre, antigeno_covid, prueba, negativo, 4,
          'Prueba rápida de antígeno SARS-CoV-2 negativa').
evidencia(caso_fiebre, exudado_amigdalino, signo, ausente, 12,
          'Orofaringe sin placas purulentas ni exudado amigdalino').
evidencia(caso_fiebre, tos_seca, sintoma, ausente, 72,
          'Niega tos seca o dificultad respiratoria').

% Antecedentes y factores de riesgo
antecedente(caso_fiebre, viaje_zona_endemica, viaje,
            'Viaje hace 6 días a zona costera tropical con circulación activa de Aedes aegypti').
antecedente(caso_fiebre, picaduras_mosquito, exposicion,
            'Múltiples picaduras de zancudo durante estancia en zona costera').
antecedente(caso_fiebre, sin_vacuna_influenza, habito,
            'No cuenta con vacuna reciente contra influenza estacional').
antecedente(caso_fiebre, contacto_resfriado, contacto,
            'Compañero de oficina tuvo cuadro gripal leve hace 4 días (distractor)').
antecedente(caso_fiebre, antecedente_gastritis, cronica,
            'Gastritis crónica leve tratada con omeprazol 20 mg/día').

% Declaraciones
declaracion(caso_fiebre, decl_f1, paciente, niega_viajes,
            'Paciente afirma: No he salido de la ciudad en el último mes.').
declaracion(caso_fiebre, decl_f2, familiar, confirma_viaje_costa,
            'Hermana indica: Regresó hace 6 días de un viaje de trabajo a la costa sur.').
declaracion(caso_fiebre, decl_f3, paciente, niega_manchas_piel,
            'Paciente afirma: Solo tengo fiebre y dolor de cuerpo, no me ha salido nada en la piel.').
declaracion(caso_fiebre, decl_f4, paciente, automedicacion_ibuprofeno,
            'Paciente comenta: Pensaba tomar ibuprofeno de 400 mg porque me duele mucho el cuerpo.').
declaracion(caso_fiebre, decl_f5, paciente, dolor_ojos_constante,
            'Paciente refiere: Me duelen muchísimo los ojos cuando los muevo.').

% Pistas
pista_caso(caso_fiebre, 1, 'Compare las declaraciones del paciente sobre viajes recientes con lo que reporta su hermana.').
pista_caso(caso_fiebre, 2, 'Revise el hemograma (plaquetas) y el antígeno NS1 antes de considerar antiinflamatorios.').
pista_caso(caso_fiebre, 3, 'El dolor abdominal continuo y la trombocitopenia en dengue requieren vigilancia médica estrecha.').

% Criterios clinicos
criterio_sintoma(caso_fiebre, dengue, fiebre_alta, 20).
criterio_sintoma(caso_fiebre, dengue, dolor_retroocular, 25).
criterio_sintoma(caso_fiebre, dengue, mialgias_intensas, 15).
criterio_sintoma(caso_fiebre, dengue, rash_petequial, 15).
criterio_sintoma(caso_fiebre, dengue, trombocitopenia, 20).
criterio_sintoma(caso_fiebre, dengue, prueba_ns1_dengue, 30).
criterio_antecedente(caso_fiebre, dengue, viaje_zona_endemica, 15).
criterio_antecedente(caso_fiebre, dengue, picaduras_mosquito, 10).
criterio_evolucion(caso_fiebre, dengue, 24, 168).
criterio_minimo(caso_fiebre, dengue, [fiebre_alta, dolor_retroocular, trombocitopenia]).

criterio_sintoma(caso_fiebre, influenza, fiebre_alta, 20).
criterio_sintoma(caso_fiebre, influenza, mialgias_intensas, 15).
criterio_sintoma(caso_fiebre, influenza, cefalea_frontal, 10).
criterio_antecedente(caso_fiebre, influenza, sin_vacuna_influenza, 10).
criterio_antecedente(caso_fiebre, influenza, contacto_resfriado, 10).
criterio_evolucion(caso_fiebre, influenza, 12, 120).
criterio_minimo(caso_fiebre, influenza, [fiebre_alta, tos_seca]).
criterio_exclusion(caso_fiebre, influenza, prueba_influenza, negativo,
                   'Prueba rápida de Influenza A/B negativa descarta influenza aguda como causa primaria.').

criterio_sintoma(caso_fiebre, covid_19, fiebre_alta, 15).
criterio_sintoma(caso_fiebre, covid_19, mialgias_intensas, 10).
criterio_antecedente(caso_fiebre, covid_19, contacto_resfriado, 10).
criterio_evolucion(caso_fiebre, covid_19, 24, 240).
criterio_minimo(caso_fiebre, covid_19, [fiebre_alta, tos_seca]).
criterio_exclusion(caso_fiebre, covid_19, antigeno_covid, negativo,
                   'Antígeno SARS-CoV-2 negativo junto con ausencia de síntomas respiratorios descarta COVID-19.').

criterio_sintoma(caso_fiebre, faringitis_bacteriana, fiebre_alta, 15).
criterio_evolucion(caso_fiebre, faringitis_bacteriana, 12, 120).
criterio_minimo(caso_fiebre, faringitis_bacteriana, [fiebre_alta, exudado_amigdalino]).
criterio_exclusion(caso_fiebre, faringitis_bacteriana, exudado_amigdalino, ausente,
                   'Ausencia de exudado amigdalino y odinofagia descarta faringitis bacteriana.').

% Alarmas, asociaciones y contradicciones
sintoma_alarma(caso_fiebre, dolor_abdominal_alarma,
               'Dolor abdominal continuo en sospecha de dengue es signo de alarma; requiere evaluación médica urgente.').
sintoma_alarma(caso_fiebre, trombocitopenia,
               'Plaquetas por debajo de 100,000/uL implican riesgo hemorrágico; requiere monitoreo clínico.').

enfermedad_asociada(dengue, dengue_hemorragico,
                    'Riesgo de evolución a dengue grave con extravasación plasmática o sangrado si se usan AINEs.').
enfermedad_asociada(influenza, neumonia_viral,
                    'Sobreinfección respiratoria baja en cuadros gripales no tratados.').

conflicto_declaraciones(caso_fiebre, decl_f1, decl_f2,
                        'El paciente niega haber viajado, pero su hermana confirma viaje reciente a zona costera endémica.').
conflicto_evidencia(caso_fiebre, decl_f3, rash_petequial,
                    'El paciente declara no tener lesiones en piel, pero el examen físico registra exantema petequial en antebrazos.').

% Regla especifica: descartar AINEs ante sospecha de dengue
sospecha_dengue_caso1(CasoId) :-
    enfermedad_candidata(CasoId, dengue, _),
    evidencia(CasoId, fiebre_alta, _, presente, _, _),
    (   evidencia(CasoId, prueba_ns1_dengue, _, positivo, _, _)
    ;   evidencia(CasoId, trombocitopenia, _, positivo, _, _)
    ;   evidencia(CasoId, dolor_retroocular, _, presente, _, _)
    ).

descartar_aine_por_dengue(CasoId, MedId, Motivo) :-
    sospecha_dengue_caso1(CasoId),
    (   MedId = ibuprofeno
    ;   MedId = aspirina
    ;   MedId = naproxeno
    ;   catch(medicamento(MedId, _, _, aine, _, _, _, _), _, fail)
    ),
    Motivo = 'Contraindicado en sospecha o diagnóstico de dengue por riesgo de hemorragia y trombocitopenia (prohibidos los AINEs como ibuprofeno).'.
