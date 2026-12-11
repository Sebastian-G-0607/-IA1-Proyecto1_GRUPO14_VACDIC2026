:- encoding(utf8).
:- begin_tests(contradictions_explainer).

:- ensure_loaded(user:'../main.pl').

test(detecta_contradicciones_en_los_tres_casos) :-
    assertion(contradiccion_entre_declaraciones(caso_fiebre, decl_f1, decl_f2, _)),
    assertion(contradiccion_con_evidencia(caso_fiebre, decl_f3, rash_petequial, _)),
    assertion(contradiccion_entre_declaraciones(caso_digestivo, decl_d1, decl_d2, _)),
    assertion(contradiccion_con_evidencia(caso_digestivo, decl_d5, sangre_oculta_heces, _)),
    assertion(contradiccion_entre_declaraciones(caso_respiratorio, decl_r1, decl_r2, _)),
    assertion(contradiccion_con_evidencia(caso_respiratorio, decl_r1, presion_arterial_elevada, _)).

test(explicacion_e_informe_final_completos) :-
    findall(R, regla_activada_diagnostico(caso_fiebre, R, _, _), Reglas),
    assertion(Reglas \= []),
    assertion(regla_activada_tratamiento(caso_fiebre, paracetamol, recomendado, _)),
    informe_final_caso(caso_fiebre, Informe),
    assertion(functor(Informe, informe, 7)).

test(api_plana_y_crud_dinamico) :-
    api_diagnostico_final(caso_respiratorio, Enf, Score, Nivel),
    assertion(Enf == sinusitis),
    assertion(Score >= 70),
    assertion(Nivel == alta),
    assertion(api_evidencias_enfermedad(caso_fiebre, dengue, prueba_ns1_dengue)),
    api_agregar_paciente(caso_tmp_pac, 'Test', 30, 70, no, [], [], []),
    assertion(api_paciente(caso_tmp_pac, 'Test', 30, 70, no, [], [], [])),
    retractall(user:paciente(caso_tmp_pac, _, _, _, _, _, _, _)),
    api_agregar_medicamento(med_temp, 'Med Temporal', pa_temp, clase_temp, [sinusitis], [], [], '100 mg'),
    assertion(api_meds_seguros(caso_respiratorio, sinusitis, med_temp, 'Med Temporal', '100 mg')),
    api_eliminar_medicamento(med_temp),
    assertion(\+ medicamento(med_temp, _, _, _, _, _, _, _)).

test(contradicciones_progresivas_requieren_ambos_elementos) :-
    api_limpiar_sesion(cons_contra_1),
    assertion(\+ contradiccion_entre_declaraciones_sesion(cons_contra_1, caso_fiebre, _, _, _)),
    assertion(\+ contradiccion_con_evidencia_sesion(cons_contra_1, caso_fiebre, _, _, _)),
    api_registrar_descubrimiento(cons_contra_1, declaracion, decl_f1),
    api_registrar_descubrimiento(cons_contra_1, declaracion, decl_f3),
    assertion(\+ contradiccion_entre_declaraciones_sesion(cons_contra_1, caso_fiebre, _, _, _)),
    assertion(\+ contradiccion_con_evidencia_sesion(cons_contra_1, caso_fiebre, _, _, _)),
    api_registrar_descubrimiento(cons_contra_1, declaracion, decl_f2),
    assertion(contradiccion_entre_declaraciones_sesion(cons_contra_1, caso_fiebre, decl_f1, decl_f2, _)),
    api_registrar_descubrimiento(cons_contra_1, evidencia, rash_petequial),
    assertion(contradiccion_con_evidencia_sesion(cons_contra_1, caso_fiebre, decl_f3, rash_petequial, _)),
    api_limpiar_sesion(cons_contra_1).

:- end_tests(contradictions_explainer).
