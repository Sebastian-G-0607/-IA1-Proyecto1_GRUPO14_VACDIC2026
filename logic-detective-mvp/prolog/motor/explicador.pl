:- encoding(utf8).
% explicador.pl - Explicacion de reglas activadas e informe final del caso

regla_activada_diagnostico(CasoId, ReglaId, evidencia_compatible, Detalle) :-
    diagnostico_mas_probable(CasoId, Enf, Score, Nivel),
    criterio_sintoma(CasoId, Enf, EvId, Peso),
    evidencia_activa(CasoId, EvId),
    format(atom(ReglaId), 'criterio_sintoma(~w,~w)', [Enf, EvId]),
    format(atom(Detalle), 'Evidencia ~w activa aporta +~w pts a ~w (total ~w pts, nivel ~w).', [EvId, Peso, Enf, Score, Nivel]).

regla_activada_diagnostico(CasoId, ReglaId, antecedente_compatible, Detalle) :-
    diagnostico_mas_probable(CasoId, Enf, _, _),
    criterio_antecedente(CasoId, Enf, AntId, Peso),
    antecedente(CasoId, AntId, _, _),
    format(atom(ReglaId), 'criterio_antecedente(~w,~w)', [Enf, AntId]),
    format(atom(Detalle), 'Antecedente ~w aporta +~w pts a ~w.', [AntId, Peso, Enf]).

regla_activada_diagnostico(CasoId, ReglaId, criterio_minimo, Detalle) :-
    diagnostico_mas_probable(CasoId, Enf, _, _),
    cumple_criterios_minimos(CasoId, Enf),
    format(atom(ReglaId), 'criterio_minimo(~w)', [Enf]),
    format(atom(Detalle), 'Se cumplen todos los criterios mínimos cardinales para ~w.', [Enf]).

regla_activada_diagnostico(CasoId, ReglaId, exclusion_diagnostica, Detalle) :-
    diagnostico_descartado(CasoId, EnfDesc, Motivo),
    format(atom(ReglaId), 'criterio_exclusion(~w)', [EnfDesc]),
    format(atom(Detalle), 'Se descarta ~w: ~w', [EnfDesc, Motivo]).

regla_activada_diagnostico(CasoId, ReglaId, alarma_medica, Motivo) :-
    sintoma_alarma_presente(CasoId, EvId, Motivo),
    format(atom(ReglaId), 'sintoma_alarma(~w)', [EvId]).

regla_activada_tratamiento(CasoId, MedId, recomendado, Detalle) :-
    diagnostico_mas_probable(CasoId, Enf, _, _),
    medicamento_seguro(CasoId, Enf, MedId, Dosis),
    format(atom(Detalle), 'Recomendado ~w para ~w (dosis: ~w) al no presentar alergias, contraindicaciones ni interacciones.', [MedId, Enf, Dosis]).

regla_activada_tratamiento(CasoId, MedId, descartado, Detalle) :-
    diagnostico_mas_probable(CasoId, Enf, _, _),
    medicamentos_indicados(Enf, Indicados),
    miembro_rec(MedId, Indicados),
    medicamento_descartado(CasoId, Enf, MedId, Tipo, Motivo),
    format(atom(Detalle), 'Descartado ~w (~w): ~w', [MedId, Tipo, Motivo]).

informe_final_caso(CasoId, Informe) :-
    caso(CasoId, Titulo, Dificultad, MotivoConsulta),
    paciente(CasoId, NombrePac, Edad, Peso, Embarazo, Alergias, Cronicas, MedsActuales),
    diagnostico_mas_probable(CasoId, MejorEnf, MejorScore, MejorNivel),
    findall(E-S-N, probabilidad_diagnostico(CasoId, E, S, N), Ranking),
    tratamiento_recomendado(CasoId, MejorEnf, Seguros, Descartados, Referencia),
    todas_contradicciones_caso(CasoId, Contradicciones),
    findall(RId-Cat-Det, regla_activada_diagnostico(CasoId, RId, Cat, Det), ReglasDiag),
    Informe = informe(
        caso(CasoId, Titulo, Dificultad, MotivoConsulta),
        paciente(NombrePac, Edad, Peso, Embarazo, Alergias, Cronicas, MedsActuales),
        diagnostico_final(MejorEnf, MejorScore, MejorNivel),
        ranking(Ranking),
        tratamiento(Seguros, Descartados, Referencia),
        contradicciones(Contradicciones),
        reglas_activadas(ReglasDiag)
    ).

regla_activada_diagnostico_sesion(ConsultaId, CasoId, ReglaId, evidencia_compatible, Detalle) :-
    diagnostico_mas_probable_sesion(ConsultaId, CasoId, Enf, Score, Nivel),
    criterio_sintoma(CasoId, Enf, EvId, Peso),
    evidencia_activa_sesion(ConsultaId, CasoId, EvId),
    format(atom(ReglaId), 'criterio_sintoma(~w,~w)', [Enf, EvId]),
    format(atom(Detalle), 'Evidencia ~w activa aporta +~w pts a ~w (total ~w pts, nivel ~w).', [EvId, Peso, Enf, Score, Nivel]).

regla_activada_diagnostico_sesion(ConsultaId, CasoId, ReglaId, antecedente_compatible, Detalle) :-
    diagnostico_mas_probable_sesion(ConsultaId, CasoId, Enf, _, _),
    criterio_antecedente(CasoId, Enf, AntId, Peso),
    descubierto(ConsultaId, antecedente, AntId),
    antecedente(CasoId, AntId, _, _),
    format(atom(ReglaId), 'criterio_antecedente(~w,~w)', [Enf, AntId]),
    format(atom(Detalle), 'Antecedente ~w aporta +~w pts a ~w.', [AntId, Peso, Enf]).

regla_activada_diagnostico_sesion(ConsultaId, CasoId, ReglaId, criterio_minimo, Detalle) :-
    diagnostico_mas_probable_sesion(ConsultaId, CasoId, Enf, _, _),
    cumple_criterios_minimos_sesion(ConsultaId, CasoId, Enf),
    format(atom(ReglaId), 'criterio_minimo(~w)', [Enf]),
    format(atom(Detalle), 'Se cumplen todos los criterios mínimos cardinales para ~w.', [Enf]).

regla_activada_diagnostico_sesion(ConsultaId, CasoId, ReglaId, exclusion_diagnostica, Detalle) :-
    diagnostico_descartado_sesion(ConsultaId, CasoId, EnfDesc, Motivo),
    format(atom(ReglaId), 'criterio_exclusion(~w)', [EnfDesc]),
    format(atom(Detalle), 'Se descarta ~w: ~w', [EnfDesc, Motivo]).

regla_activada_diagnostico_sesion(ConsultaId, CasoId, ReglaId, alarma_medica, Motivo) :-
    sintoma_alarma_presente_sesion(ConsultaId, CasoId, EvId, Motivo),
    format(atom(ReglaId), 'sintoma_alarma(~w)', [EvId]).
