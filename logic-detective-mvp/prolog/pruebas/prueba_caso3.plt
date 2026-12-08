:- encoding(utf8).
:- begin_tests(case3_respiratorio).

:- ensure_loaded(user:'../main.pl').

test(caso3_enfermedades_candidatas_minimas) :-
    findall(E, enfermedad_candidata(caso_respiratorio, E, _), Enfs),
    length(Enfs, N),
    assertion(N >= 4),
    assertion(member(resfriado_comun, Enfs)),
    assertion(member(rinitis_alergica, Enfs)),
    assertion(member(sinusitis, Enfs)),
    assertion(member(bronquitis, Enfs)).

test(caso3_evidencias_antecedentes_declaraciones_minimas) :-
    findall(Ev, evidencia(caso_respiratorio, Ev, _, _, _, _), Evs),
    findall(Ant, antecedente(caso_respiratorio, Ant, _, _), Ants),
    findall(Decl, declaracion(caso_respiratorio, Decl, _, _, _), Decls),
    length(Evs, NEv),
    length(Ants, NAnt),
    length(Decls, NDecl),
    assertion(NEv >= 10),
    assertion(NAnt >= 5),
    assertion(NDecl >= 5).

test(caso3_filtra_alergia_e_interacciones) :-
    assertion(descartar_med_caso3(caso_respiratorio, amoxicilina, _)),
    assertion(descartar_med_caso3(caso_respiratorio, pseudoefedrina, _)),
    assertion(descartar_med_caso3(caso_respiratorio, ibuprofeno, _)),
    assertion(\+ descartar_med_caso3(caso_respiratorio, azitromicina, _)).

:- end_tests(case3_respiratorio).
