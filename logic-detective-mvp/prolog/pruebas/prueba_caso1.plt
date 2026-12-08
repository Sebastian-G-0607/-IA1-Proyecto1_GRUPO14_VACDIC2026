:- encoding(utf8).
:- begin_tests(case1_fiebre).

:- ensure_loaded(user:'../main.pl').

test(caso1_enfermedades_candidatas_minimas) :-
    findall(E, enfermedad_candidata(caso_fiebre, E, _), Enfs),
    length(Enfs, N),
    assertion(N >= 4),
    assertion(member(dengue, Enfs)),
    assertion(member(influenza, Enfs)),
    assertion(member(covid_19, Enfs)),
    assertion(member(faringitis_bacteriana, Enfs)).

test(caso1_paciente_completo) :-
    paciente(caso_fiebre, Nombre, Edad, Peso, Embarazo, Alergias, Cronicas, Meds),
    assertion(atom(Nombre)),
    assertion(integer(Edad)),
    assertion(number(Peso)),
    assertion(member(Embarazo, [si, no])),
    assertion(is_list(Alergias)),
    assertion(is_list(Cronicas)),
    assertion(is_list(Meds)).

test(caso1_evidencias_antecedentes_declaraciones_minimas) :-
    findall(Ev, evidencia(caso_fiebre, Ev, _, _, _, _), Evs),
    findall(Ant, antecedente(caso_fiebre, Ant, _, _), Ants),
    findall(Decl, declaracion(caso_fiebre, Decl, _, _, _), Decls),
    length(Evs, NEv),
    length(Ants, NAnt),
    length(Decls, NDecl),
    assertion(NEv >= 10),
    assertion(NAnt >= 5),
    assertion(NDecl >= 5).

test(caso1_descarta_ibuprofeno_y_aines_en_dengue) :-
    assertion(descartar_aine_por_dengue(caso_fiebre, ibuprofeno, _)),
    assertion(descartar_aine_por_dengue(caso_fiebre, aspirina, _)),
    assertion(descartar_aine_por_dengue(caso_fiebre, naproxeno, _)),
    assertion(\+ descartar_aine_por_dengue(caso_fiebre, paracetamol, _)).

:- end_tests(case1_fiebre).
