:- encoding(utf8).
:- begin_tests(pharmacy_catalog).

:- ensure_loaded(user:'../main.pl').

test(catalogo_minimo_15_medicamentos) :-
    findall(M, medicamento(M, _, _, _, _, _, _, _), Meds),
    length(Meds, N),
    assertion(N >= 15).

test(descarta_aine_en_dengue_y_propone_paracetamol) :-
    assertion(medicamento_descartado(caso_fiebre, dengue, ibuprofeno, contraindicacion_diagnostico, _)),
    assertion(medicamento_seguro(caso_fiebre, dengue, paracetamol, _)),
    assertion(alternativa_segura(caso_fiebre, influenza, ibuprofeno, paracetamol, _)).

test(descarta_amoxicilina_por_alergia_y_propone_azitromicina) :-
    assertion(medicamento_descartado(caso_respiratorio, sinusitis, amoxicilina, alergia, _)),
    assertion(medicamento_descartado(caso_respiratorio, sinusitis, pseudoefedrina, contraindicacion_cronica, _)),
    assertion(medicamento_descartado(caso_respiratorio, sinusitis, ibuprofeno, interaccion_medicamento, _)),
    assertion(alternativa_segura(caso_respiratorio, sinusitis, amoxicilina, azitromicina, _)).

test(descarta_por_embarazo_y_edad) :-
    assertz(user:paciente(caso_prueba_emb, 'Ana', 28, 60, si, [], [], [])),
    assertz(user:paciente(caso_prueba_nino, 'Luis', 5, 19, no, [], [], [])),
    assertion(medicamento_descartado(caso_prueba_emb, sinusitis, doxiciclina, embarazo, _)),
    assertion(medicamento_descartado(caso_prueba_nino, sinusitis, doxiciclina, edad, _)),
    retractall(user:paciente(caso_prueba_emb, _, _, _, _, _, _, _)),
    retractall(user:paciente(caso_prueba_nino, _, _, _, _, _, _, _)).

test(bloquea_aine_si_dengue_no_descartado_y_filtra_relevantes) :-
    assertz(user:caso(caso_dengue_abierto, 'Caso Dengue Abierto', basico, 'Fiebre')),
    assertz(user:paciente(caso_dengue_abierto, 'Pedro', 25, 70, no, [ninguna], [ninguna], [ninguno])),
    assertz(user:enfermedad_candidata(caso_dengue_abierto, dengue, 'Dengue')),
    assertz(user:enfermedad_candidata(caso_dengue_abierto, influenza, 'Influenza')),
    assertion(medicamento_descartado(caso_dengue_abierto, influenza, ibuprofeno, riesgo_dengue_no_descartado, _)),
    assertion(\+ medicamento_seguro(caso_dengue_abierto, influenza, ibuprofeno, _)),
    assertion(medicamento_seguro(caso_dengue_abierto, influenza, paracetamol, _)),
    assertion(\+ api_meds_descartados_relevantes(caso_fiebre, dengue, pseudoefedrina, _, _, _)),
    retractall(user:enfermedad_candidata(caso_dengue_abierto, _, _)),
    retractall(user:paciente(caso_dengue_abierto, _, _, _, _, _, _, _)),
    retractall(user:caso(caso_dengue_abierto, _, _, _)).

:- end_tests(pharmacy_catalog).
