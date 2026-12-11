:- encoding(utf8).
:- begin_tests(inference_engine).

:- ensure_loaded(user:'../main.pl').

test(diagnostico_mas_probable_caso1_dengue) :-
    diagnostico_mas_probable(caso_fiebre, Enf, Score, Nivel),
    assertion(Enf == dengue),
    assertion(Score >= 70),
    assertion(Nivel == alta),
    assertion(diagnostico_no_descartable(caso_fiebre, dengue)),
    assertion(diagnostico_descartado(caso_fiebre, influenza, _)),
    assertion(diagnostico_descartado(caso_fiebre, covid_19, _)),
    assertion(diagnostico_descartado(caso_fiebre, faringitis_bacteriana, _)).

test(diagnostico_mas_probable_caso2_amebiasis) :-
    diagnostico_mas_probable(caso_digestivo, Enf, Score, Nivel),
    assertion(Enf == amebiasis),
    assertion(Score >= 70),
    assertion(Nivel == alta),
    assertion(diagnostico_descartado(caso_digestivo, intoxicacion_alimentaria, _)),
    assertion(diagnostico_descartado(caso_digestivo, gastritis, _)),
    assertion(diagnostico_descartado(caso_digestivo, gastroenteritis_viral, _)).

test(diagnostico_mas_probable_caso3_sinusitis) :-
    diagnostico_mas_probable(caso_respiratorio, Enf, Score, Nivel),
    assertion(Enf == sinusitis),
    assertion(Score >= 70),
    assertion(Nivel == alta),
    assertion(diagnostico_descartado(caso_respiratorio, resfriado_comun, _)),
    assertion(diagnostico_descartado(caso_respiratorio, rinitis_alergica, _)),
    assertion(diagnostico_descartado(caso_respiratorio, bronquitis, _)).

test(compatibilidad_alarmas_y_asociadas) :-
    assertion(enfermedad_compatible_sintomas(caso_fiebre, dengue)),
    assertion(enfermedad_compatible_antecedentes(caso_fiebre, dengue)),
    assertion(enfermedad_compatible_evolucion(caso_fiebre, dengue)),
    assertion(cumple_criterios_minimos(caso_fiebre, dengue)),
    assertion(sintoma_alarma_presente(caso_fiebre, dolor_abdominal_alarma, _)),
    enfermedades_asociadas_caso(caso_fiebre, dengue, Comps),
    assertion(Comps \= []).

test(exclusion_respeta_valor_disparador) :-
    assertz(user:caso(caso_excl_tmp, 'Tmp', basico, 'Prueba exclusion')),
    assertz(user:enfermedad_candidata(caso_excl_tmp, gripe, 'Gripe')),
    assertz(user:criterio_exclusion(caso_excl_tmp, gripe, test_gripe, negativo, 'Test negativo')),
    assertz(user:evidencia(caso_excl_tmp, test_gripe, prueba, positivo, 2, 'Positivo')),
    assertion(\+ diagnostico_descartado(caso_excl_tmp, gripe, _)),
    retractall(user:evidencia(caso_excl_tmp, _, _, _, _, _)),
    retractall(user:criterio_exclusion(caso_excl_tmp, _, _, _, _)),
    retractall(user:enfermedad_candidata(caso_excl_tmp, _, _)),
    retractall(user:caso(caso_excl_tmp, _, _, _)).

test(inferencia_progresiva_y_aislamiento_sesiones, [nondet]) :-
    api_limpiar_sesion(cons_test_a),
    api_limpiar_sesion(cons_test_b),
    probabilidad_diagnostico_sesion(cons_test_a, caso_fiebre, dengue, Score0, Nivel0),
    assertion(Score0 == 0),
    assertion(Nivel0 == sin_evidencia),
    assertion(\+ diagnostico_mas_probable_sesion(cons_test_a, caso_fiebre, _, _, _)),
    assertion(\+ diagnostico_descartado_sesion(cons_test_a, caso_fiebre, influenza, _)),
    linea_temporal_sesion(cons_test_a, caso_fiebre, Linea0),
    assertion(Linea0 == []),
    api_registrar_descubrimiento(cons_test_a, evidencia, fiebre_alta),
    api_registrar_descubrimiento(cons_test_a, evidencia, dolor_retroocular),
    api_registrar_descubrimiento(cons_test_a, evidencia, prueba_influenza),
    diagnostico_mas_probable_sesion(cons_test_a, caso_fiebre, EnfA, ScoreA, _),
    assertion(EnfA == dengue),
    assertion(ScoreA > 0),
    assertion(diagnostico_descartado_sesion(cons_test_a, caso_fiebre, influenza, _)),
    assertion(\+ diagnostico_mas_probable_sesion(cons_test_b, caso_fiebre, _, _, _)),
    assertion(\+ diagnostico_descartado_sesion(cons_test_b, caso_fiebre, influenza, _)),
    api_limpiar_sesion(cons_test_a),
    api_limpiar_sesion(cons_test_b).

:- end_tests(inference_engine).
