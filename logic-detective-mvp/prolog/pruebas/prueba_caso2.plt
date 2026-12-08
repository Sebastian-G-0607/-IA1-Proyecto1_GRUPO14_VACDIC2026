:- encoding(utf8).
:- begin_tests(case2_digestivo).

:- ensure_loaded(user:'../main.pl').

test(caso2_enfermedades_candidatas_minimas) :-
    findall(E, enfermedad_candidata(caso_digestivo, E, _), Enfs),
    length(Enfs, N),
    assertion(N >= 4),
    assertion(member(gastroenteritis_viral, Enfs)),
    assertion(member(intoxicacion_alimentaria, Enfs)),
    assertion(member(amebiasis, Enfs)),
    assertion(member(gastritis, Enfs)).

test(caso2_evidencias_antecedentes_declaraciones_minimas) :-
    findall(Ev, evidencia(caso_digestivo, Ev, _, _, _, _), Evs),
    findall(Ant, antecedente(caso_digestivo, Ant, _, _), Ants),
    findall(Decl, declaracion(caso_digestivo, Decl, _, _, _), Decls),
    length(Evs, NEv),
    length(Ants, NAnt),
    length(Decls, NDecl),
    assertion(NEv >= 10),
    assertion(NAnt >= 5),
    assertion(NDecl >= 5).

test(caso2_discrimina_por_evolucion_y_laboratorio) :-
    assertion(discriminar_caso2_evolucion_lab(caso_digestivo, amebiasis, _)),
    assertion(discriminar_caso2_evolucion_lab(caso_digestivo, intoxicacion_alimentaria, _)).

:- end_tests(case2_digestivo).
