:- encoding(utf8).
% caso3_respiratorio.pl - Caso 3: Problema respiratorio

:- discontiguous criterio_sintoma/4.
:- discontiguous criterio_antecedente/4.
:- discontiguous criterio_exclusion/5.

caso(caso_respiratorio,
     'Problema respiratorio',
     avanzado,
     'Paciente de 52 anos con congestion nasal purulenta de 12 dias, dolor facial maxilar y fiebre moderada; presenta alergia e interacciones medicamentosas relevantes.').

paciente(caso_respiratorio, 'Roberto Castillo', 52, 82, no, [penicilina], [hipertension_arterial], [losartan, warfarina]).

% Enfermedades candidatas
enfermedad_candidata(caso_respiratorio, resfriado_comun, 'Resfriado comun').
enfermedad_candidata(caso_respiratorio, rinitis_alergica, 'Rinitis alergica').
enfermedad_candidata(caso_respiratorio, sinusitis, 'Sinusitis bacteriana aguda').
enfermedad_candidata(caso_respiratorio, bronquitis, 'Bronquitis aguda').

% Evidencias clinicas
evidencia(caso_respiratorio, congestion_nasal_purulenta, signo, presente, 288,
          'Rinorrea mucopurulenta espesa y congestion nasal bilateral de 12 dias').
evidencia(caso_respiratorio, dolor_facial_maxilar, sintoma, presente, 240,
          'Dolor y presion en senos maxilares que empeora al inclinar la cabeza hacia adelante').
evidencia(caso_respiratorio, fiebre_moderada, signo, presente, 96,
          'Fiebre persistente de 38.4 C desde hace 4 dias').
evidencia(caso_respiratorio, hiposmia, sintoma, presente, 192,
          'Disminucion marcada del sentido del olfato').
evidencia(caso_respiratorio, cefalea_sinusal, sintoma, presente, 216,
          'Cefalea frontal opresiva acompanante').
evidencia(caso_respiratorio, sensibilidad_sinusal_palpacion, signo, presente, 12,
          'Dolor a la percusion sobre senos maxilares en examen fisico').
evidencia(caso_respiratorio, tos_productiva_profunda, sintoma, ausente, 288,
          'Sin tos profunda bronquial ni expectoracion traqueobronquial').
evidencia(caso_respiratorio, sibilancias_pulmonares, signo, ausente, 12,
          'Auscultacion pulmonar limpia, sin sibilancias ni estertores').
evidencia(caso_respiratorio, estornudos_salvas_prurito, sintoma, ausente, 288,
          'Sin prurito ocular/nasal ni estornudos en salvas tipicos de alergia').
evidencia(caso_respiratorio, panel_ige_alergia, prueba, negativo, 6,
          'IgE total y pruebas cutaneas para aeroalergenos negativas').
evidencia(caso_respiratorio, radiografia_senos, prueba, positivo, 4,
          'Proyeccion de Waters: velamiento y nivel hidroaereo en seno maxilar derecho').
evidencia(caso_respiratorio, presion_arterial_elevada, signo, presente, 12,
          'Presion arterial 142/88 mmHg en control de consulta').

% Antecedentes y factores de riesgo
antecedente(caso_respiratorio, cuadro_viral_previo, exposicion,
            'Infeccion respiratoria alta leve hace 2 semanas que empeoro tras el dia 10').
antecedente(caso_respiratorio, alergia_penicilina, cronica,
            'Alergia documentada a penicilina con broncoespasmo previo').
antecedente(caso_respiratorio, hipertension_cronica, cronica,
            'Hipertension arterial sistemica en control desde hace 6 anos').
antecedente(caso_respiratorio, tratamiento_losartan_warfarina, medicamento,
            'Toma diaria de losartan 50 mg y warfarina 5 mg por fibrilacion auricular controlada').
antecedente(caso_respiratorio, exposicion_aire_frio, habito,
            'Exposicion laboral frecuente a cambios bruscos de temperatura').

% Declaraciones
declaracion(caso_respiratorio, decl_r1, paciente, niega_medicamentos_diarios,
            'Paciente afirma: No tomo ninguna pastilla todos los dias, estoy sano.').
declaracion(caso_respiratorio, decl_r2, familiar, confirma_losartan_warfarina,
            'Hija indica: Mi papa toma losartan y warfarina todas las mananas sin falta.').
declaracion(caso_respiratorio, decl_r3, paciente, dice_dos_dias_sintomas,
            'Paciente afirma: Esto apenas me empezo hace 2 dias, es un resfriado simple.').
declaracion(caso_respiratorio, decl_r4, familiar, confirma_doce_dias_evolucion,
            'Hija indica: Lleva casi dos semanas con la nariz tapada y dolor en la cara.').
declaracion(caso_respiratorio, decl_r5, paciente, menciona_alergia_penicilina,
            'Paciente recuerda: Hace anos me dio una reaccion fea con una ampolla de penicilina.').

% Pistas
pista_caso(caso_respiratorio, 1, 'Contraste el tiempo de evolucion declarado por el paciente (2 dias) con el de su hija (12 dias).').
pista_caso(caso_respiratorio, 2, 'La radiografia de senos paranasales y el dolor maxilar orientan a sinusitis bacteriana aguda.').
pista_caso(caso_respiratorio, 3, 'Revise alergia a penicilina, hipertension y uso de warfarina antes de recetar antibioticos, AINEs o descongestivos.').

% Criterios clinicos
criterio_sintoma(caso_respiratorio, sinusitis, congestion_nasal_purulenta, 20).
criterio_sintoma(caso_respiratorio, sinusitis, dolor_facial_maxilar, 25).
criterio_sintoma(caso_respiratorio, sinusitis, fiebre_moderada, 15).
criterio_sintoma(caso_respiratorio, sinusitis, sensibilidad_sinusal_palpacion, 15).
criterio_sintoma(caso_respiratorio, sinusitis, radiografia_senos, 30).
criterio_antecedente(caso_respiratorio, sinusitis, cuadro_viral_previo, 15).
criterio_evolucion(caso_respiratorio, sinusitis, 240, 720).
criterio_minimo(caso_respiratorio, sinusitis, [congestion_nasal_purulenta, dolor_facial_maxilar, radiografia_senos]).

criterio_sintoma(caso_respiratorio, resfriado_comun, congestion_nasal_purulenta, 10).
criterio_sintoma(caso_respiratorio, resfriado_comun, hiposmia, 5).
criterio_evolucion(caso_respiratorio, resfriado_comun, 24, 168).
criterio_minimo(caso_respiratorio, resfriado_comun, [congestion_nasal_purulenta]).
criterio_exclusion(caso_respiratorio, resfriado_comun, radiografia_senos, positivo,
                   'Velamiento sinusal en radiografia y evolucion de 12 dias con fiebre descartan resfriado comun no complicado.').

criterio_sintoma(caso_respiratorio, rinitis_alergica, hiposmia, 10).
criterio_evolucion(caso_respiratorio, rinitis_alergica, 24, 2160).
criterio_minimo(caso_respiratorio, rinitis_alergica, [estornudos_salvas_prurito]).
criterio_exclusion(caso_respiratorio, rinitis_alergica, panel_ige_alergia, negativo,
                   'IgE negativa y ausencia de estornudos en salvas/prurito descartan rinitis alergica.').

criterio_sintoma(caso_respiratorio, bronquitis, fiebre_moderada, 10).
criterio_antecedente(caso_respiratorio, bronquitis, exposicion_aire_frio, 10).
criterio_evolucion(caso_respiratorio, bronquitis, 72, 504).
criterio_minimo(caso_respiratorio, bronquitis, [tos_productiva_profunda]).
criterio_exclusion(caso_respiratorio, bronquitis, sibilancias_pulmonares, ausente,
                   'Ausencia de tos bronquial productiva y auscultacion pulmonar limpia descartan bronquitis aguda.').

% Alarmas, asociaciones y contradicciones
sintoma_alarma(caso_respiratorio, presion_arterial_elevada,
               'Paciente hipertenso anticoagulado con warfarina requiere evitar AINEs y descongestivos simpaticomimeticos.').

enfermedad_asociada(sinusitis, celulitis_orbitaria,
                    'Extension infecciosa periorbitaria si una sinusitis bacteriana no se trata adecuadamente.').
enfermedad_asociada(bronquitis, neumonia_adquirida,
                    'Progresion parenquimatosa en cuadros bronquiales no resueltos.').

conflicto_declaraciones(caso_respiratorio, decl_r1, decl_r2,
                        'El paciente niega tomar medicamentos diarios, pero su hija confirma uso diario de losartan y warfarina.').
conflicto_declaraciones(caso_respiratorio, decl_r3, decl_r4,
                        'El paciente afirma 2 dias de evolucion, pero su hija reporta casi 12 dias continuos.').
conflicto_evidencia(caso_respiratorio, decl_r1, presion_arterial_elevada,
                    'El paciente afirma estar sano sin medicacion, pero presenta hipertension y registro de losartan/warfarina.').

% Regla especifica: filtrado por alergias e interacciones
descartar_med_caso3(CasoId, MedId, Motivo) :-
    paciente(CasoId, _, _, _, _, Alergias, _, _),
    member(penicilina, Alergias),
    member(MedId, [amoxicilina, amoxicilina_clavulanato]),
    Motivo = 'Descartado por alergia documentada a penicilina/betalactamicos.'.

descartar_med_caso3(CasoId, pseudoefedrina, Motivo) :-
    paciente(CasoId, _, _, _, _, _, Cronicas, _),
    member(hipertension_arterial, Cronicas),
    Motivo = 'Descartado por hipertension arterial (descongestivo simpaticomimetico eleva la presion arterial).'.

descartar_med_caso3(CasoId, MedId, Motivo) :-
    paciente(CasoId, _, _, _, _, _, _, Meds),
    member(warfarina, Meds),
    member(MedId, [ibuprofeno, aspirina, naproxeno]),
    Motivo = 'Descartado por interaccion grave con warfarina (riesgo elevado de hemorragia digestiva/sistemica).'.
