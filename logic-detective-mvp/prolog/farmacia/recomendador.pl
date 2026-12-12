:- encoding(utf8).
% recomendador.pl - Seguridad farmaceutica, filtros y alternativas

miembro_rec(X, [X|_]) :- !.
miembro_rec(X, [_|T]) :-
    miembro_rec(X, T).

medicamentos_indicados(Diagnostico, Meds) :-
    findall(MedId,
            (   medicamento(MedId, _, _, _, Indicaciones, _, _, _),
                miembro_rec(Diagnostico, Indicaciones)
            ),
            Meds).

tiene_interaccion_rec(_, _, [], _) :- !, fail.
tiene_interaccion_rec(PA, Clase, [MedActual|Resto], Motivo) :-
    (   (   interaccion_farmaco(PA, MedActual, _, Motivo)
        ;   interaccion_farmaco(MedActual, PA, _, Motivo)
        ;   interaccion_farmaco(Clase, MedActual, _, Motivo)
        ;   interaccion_farmaco(MedActual, Clase, _, Motivo)
        )
    ->  !
    ;   tiene_interaccion_rec(PA, Clase, Resto, Motivo)
    ).

% Descarte determinista por causal clinica
medicamento_descartado(CasoId, _, MedId, alergia, Motivo) :-
    paciente(CasoId, _, _, _, _, Alergias, _, _),
    medicamento(MedId, Nombre, PA, Clase, _, _, _, _),
    (   miembro_rec(PA, Alergias)
    ;   miembro_rec(Clase, Alergias)
    ;   miembro_rec(MedId, Alergias)
    ),
    !,
    format(atom(Motivo), 'Descartado ~w por alergia registrada (~w / ~w).', [Nombre, PA, Clase]).

medicamento_descartado(_, Diagnostico, MedId, contraindicacion_diagnostico, Motivo) :-
    medicamento(MedId, Nombre, _, _, _, Contraindicaciones, _, _),
    miembro_rec(Diagnostico, Contraindicaciones),
    !,
    format(atom(Motivo), '~w está contraindicado en ~w.', [Nombre, Diagnostico]).

medicamento_descartado(CasoId, Diagnostico, MedId, riesgo_dengue_no_descartado, Motivo) :-
    Diagnostico \= dengue,
    medicamento(MedId, Nombre, _, aine, _, Contraindicaciones, _, _),
    miembro_rec(dengue, Contraindicaciones),
    diagnostico_no_descartable(CasoId, dengue),
    !,
    format(atom(Motivo), '~w (AINE) descartado porque dengue sigue como candidata no descartada en el caso.', [Nombre]).

medicamento_descartado(CasoId, _, MedId, contraindicacion_cronica, Motivo) :-
    paciente(CasoId, _, _, _, _, _, Cronicas, _),
    medicamento(MedId, Nombre, _, _, _, Contraindicaciones, _, _),
    miembro_rec(Cronica, Cronicas),
    Cronica \= ninguna,
    miembro_rec(Cronica, Contraindicaciones),
    !,
    format(atom(Motivo), '~w está contraindicado por antecedente crónico (~w).', [Nombre, Cronica]).

medicamento_descartado(CasoId, _, MedId, embarazo, Motivo) :-
    paciente(CasoId, _, _, _, si, _, _, _),
    medicamento(MedId, Nombre, _, _, _, _, Restricciones, _),
    miembro_rec(embarazo_prohibido, Restricciones),
    !,
    format(atom(Motivo), '~w está contraindicado durante el embarazo.', [Nombre]).

medicamento_descartado(CasoId, _, MedId, edad, Motivo) :-
    paciente(CasoId, _, Edad, _, _, _, _, _),
    medicamento(MedId, Nombre, _, _, _, _, Restricciones, _),
    miembro_rec(edad_min(MinEdad), Restricciones),
    Edad < MinEdad,
    !,
    format(atom(Motivo), '~w requiere edad mínima de ~w años (paciente tiene ~w).', [Nombre, MinEdad, Edad]).

medicamento_descartado(CasoId, _, MedId, interaccion_medicamento, Motivo) :-
    paciente(CasoId, _, _, _, _, _, _, MedsActuales),
    medicamento(MedId, _, PA, Clase, _, _, _, _),
    tiene_interaccion_rec(PA, Clase, MedsActuales, Motivo),
    !.

% Seguro cuando esta indicado y no dispara descarte
medicamento_seguro(CasoId, Diagnostico, MedId, DosisRef) :-
    medicamento(MedId, _, _, _, Indicaciones, _, _, DosisRef),
    miembro_rec(Diagnostico, Indicaciones),
    \+ medicamento_descartado(CasoId, Diagnostico, MedId, _, _).

filtrar_meds_seguros_rec(_, _, [], []).
filtrar_meds_seguros_rec(CasoId, Diag, [MedId|Resto], [MedId-Dosis|SegurosResto]) :-
    medicamento_seguro(CasoId, Diag, MedId, Dosis),
    !,
    filtrar_meds_seguros_rec(CasoId, Diag, Resto, SegurosResto).
filtrar_meds_seguros_rec(CasoId, Diag, [_|Resto], SegurosResto) :-
    filtrar_meds_seguros_rec(CasoId, Diag, Resto, SegurosResto).

% Alternativa segura con distinto principio activo
alternativa_segura(CasoId, Diagnostico, MedDescartado, AltMedId, AltDosis) :-
    medicamento(MedDescartado, _, PA1, _, _, _, _, _),
    medicamento(AltMedId, _, PA2, _, _, _, _, AltDosis),
    AltMedId \= MedDescartado,
    PA1 \= PA2,
    medicamento_seguro(CasoId, Diagnostico, AltMedId, AltDosis).

% Referencia medica si hay alarma activa o no quedan opciones seguras
requiere_referencia_medica_caso(CasoId, _, si, Motivo) :-
    sintoma_alarma(CasoId, EvId, Motivo),
    evidencia(CasoId, EvId, _, Val, _, _),
    (Val = presente ; Val = positivo),
    !.
requiere_referencia_medica_caso(CasoId, Diagnostico, si,
                               'No existen medicamentos seguros disponibles para este perfil clínico; referir a médico especialista.') :-
    medicamentos_indicados(Diagnostico, Indicados),
    filtrar_meds_seguros_rec(CasoId, Diagnostico, Indicados, []),
    !.
requiere_referencia_medica_caso(_, _, no, 'Tratamiento seguro disponible bajo seguimiento clínico.').

tratamiento_recomendado(CasoId, Diagnostico, MedsSeguros, MedsDescartados, Referencia) :-
    medicamentos_indicados(Diagnostico, Indicados),
    filtrar_meds_seguros_rec(CasoId, Diagnostico, Indicados, MedsSeguros),
    findall(MedId-Tipo-Motivo,
            (   miembro_rec(MedId, Indicados),
                medicamento_descartado(CasoId, Diagnostico, MedId, Tipo, Motivo)
            ),
            MedsDescartados),
    requiere_referencia_medica_caso(CasoId, Diagnostico, RefFlag, RefMotivo),
    Referencia = RefFlag-RefMotivo.

medicamento_relevante_diagnostico(CasoId, Diagnostico, MedId) :-
    medicamento(MedId, _, _, Clase, Indicaciones, Contraindicaciones, _, _),
    (   miembro_rec(Diagnostico, Indicaciones)
    ->  true
    ;   miembro_rec(Diagnostico, Contraindicaciones)
    ->  true
    ;   Diagnostico \= dengue,
        Clase == aine,
        miembro_rec(dengue, Contraindicaciones),
        diagnostico_no_descartable(CasoId, dengue)
    ).

medicamento_relevante_diagnostico_sesion(ConsultaId, CasoId, Diagnostico, MedId) :-
    medicamento(MedId, _, _, Clase, Indicaciones, Contraindicaciones, _, _),
    (   miembro_rec(Diagnostico, Indicaciones)
    ->  true
    ;   miembro_rec(Diagnostico, Contraindicaciones)
    ->  true
    ;   Diagnostico \= dengue,
        Clase == aine,
        miembro_rec(dengue, Contraindicaciones),
        diagnostico_no_descartable_sesion(ConsultaId, CasoId, dengue)
    ).

medicamento_descartado_sesion(ConsultaId, CasoId, Diagnostico, MedId, riesgo_dengue_no_descartado, Motivo) :-
    Diagnostico \= dengue,
    medicamento(MedId, Nombre, _, aine, _, Contraindicaciones, _, _),
    miembro_rec(dengue, Contraindicaciones),
    diagnostico_no_descartable_sesion(ConsultaId, CasoId, dengue),
    \+ medicamento_descartado(CasoId, Diagnostico, MedId, alergia, _),
    !,
    format(atom(Motivo), '~w (AINE) descartado porque dengue aún no ha sido descartado en la investigación.', [Nombre]).
medicamento_descartado_sesion(_, CasoId, Diagnostico, MedId, Tipo, Motivo) :-
    medicamento_descartado(CasoId, Diagnostico, MedId, Tipo, Motivo).

medicamento_seguro_sesion(ConsultaId, CasoId, Diagnostico, MedId, DosisRef) :-
    medicamento(MedId, _, _, _, Indicaciones, _, _, DosisRef),
    miembro_rec(Diagnostico, Indicaciones),
    \+ medicamento_descartado_sesion(ConsultaId, CasoId, Diagnostico, MedId, _, _).

alternativa_segura_sesion(ConsultaId, CasoId, Diagnostico, MedDescartado, AltMedId, AltDosis) :-
    medicamento(MedDescartado, _, PA1, _, _, _, _, _),
    medicamento(AltMedId, _, PA2, _, _, _, _, AltDosis),
    AltMedId \= MedDescartado,
    PA1 \= PA2,
    medicamento_seguro_sesion(ConsultaId, CasoId, Diagnostico, AltMedId, AltDosis).

requiere_referencia_medica_sesion(ConsultaId, CasoId, _, si, Motivo) :-
    sintoma_alarma_presente_sesion(ConsultaId, CasoId, _, Motivo),
    !.
requiere_referencia_medica_sesion(ConsultaId, CasoId, Diagnostico, si,
                                  'No existen medicamentos seguros disponibles para este perfil clínico; referir a médico especialista.') :-
    medicamentos_indicados(Diagnostico, Indicados),
    \+ (miembro_rec(MedId, Indicados), medicamento_seguro_sesion(ConsultaId, CasoId, Diagnostico, MedId, _)),
    !.
requiere_referencia_medica_sesion(_, _, _, no, 'Tratamiento seguro disponible bajo seguimiento clínico.').
