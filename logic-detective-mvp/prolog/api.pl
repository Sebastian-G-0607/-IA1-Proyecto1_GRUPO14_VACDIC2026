:- encoding(utf8).
% api.pl - Fachada plana compatible con PySwip y CRUD administrativo

% Consultas de caso e investigacion
api_listar_casos(CasoId, Titulo, Dificultad, Motivo) :-
    caso(CasoId, Titulo, Dificultad, Motivo).

api_paciente(CasoId, Nombre, Edad, PesoKg, Embarazo, Alergias, Cronicas, MedsActuales) :-
    paciente(CasoId, Nombre, Edad, PesoKg, Embarazo, Alergias, Cronicas, MedsActuales).

api_enfermedades_candidatas(CasoId, EnfermedadId, NombreLegible) :-
    enfermedad_candidata(CasoId, EnfermedadId, NombreLegible).

api_evidencias_por_tipo(CasoId, Tipo, EvidenciaId, Valor, TiempoHoras, Descripcion) :-
    evidencia(CasoId, EvidenciaId, Tipo, Valor, TiempoHoras, Descripcion).

api_antecedentes(CasoId, AntecedenteId, Categoria, Descripcion) :-
    antecedente(CasoId, AntecedenteId, Categoria, Descripcion).

api_declaraciones(CasoId, DeclId, Emisor, AfirmacionClave, Texto) :-
    declaracion(CasoId, DeclId, Emisor, AfirmacionClave, Texto).

api_linea_temporal(CasoId, Horas, EvidenciaId, Tipo, Valor, Descripcion) :-
    linea_temporal_caso(CasoId, Linea),
    member(Horas-EvidenciaId-Tipo-Valor-Descripcion, Linea).

api_pista_caso(CasoId, Orden, TextoPista) :-
    pista_caso(CasoId, Orden, TextoPista).

% Consultas de inferencia diagnostica
api_compatibles_sintomas(CasoId, Enfermedad) :-
    enfermedad_compatible_sintomas(CasoId, Enfermedad).

api_compatibles_antecedentes(CasoId, Enfermedad) :-
    enfermedad_compatible_antecedentes(CasoId, Enfermedad).

api_compatibles_evolucion(CasoId, Enfermedad) :-
    enfermedad_compatible_evolucion(CasoId, Enfermedad).

api_criterios_minimos(CasoId, Enfermedad) :-
    cumple_criterios_minimos(CasoId, Enfermedad).

api_descartados(CasoId, Enfermedad, Motivo) :-
    diagnostico_descartado(CasoId, Enfermedad, Motivo).

api_no_descartables(CasoId, Enfermedad) :-
    diagnostico_no_descartable(CasoId, Enfermedad).

api_alarmas(CasoId, EvidenciaId, Motivo) :-
    sintoma_alarma_presente(CasoId, EvidenciaId, Motivo).

api_evidencias_enfermedad(CasoId, Enfermedad, EvidenciaId) :-
    evidencias_de_enfermedad(CasoId, Enfermedad, Lista),
    member(EvidenciaId, Lista).

api_asociadas(CasoId, Enfermedad, Complicacion, Descripcion) :-
    enfermedad_candidata(CasoId, Enfermedad, _),
    enfermedad_asociada(Enfermedad, Complicacion, Descripcion).

api_probabilidad(CasoId, Enfermedad, Score, Nivel) :-
    probabilidad_diagnostico(CasoId, Enfermedad, Score, Nivel).

api_diagnostico_final(CasoId, Enfermedad, Score, Nivel) :-
    diagnostico_mas_probable(CasoId, Enfermedad, Score, Nivel).

% Consultas farmaceuticas
api_meds_indicados(Diagnostico, MedId) :-
    medicamento(MedId, _, _, _, Indicaciones, _, _, _),
    miembro_rec(Diagnostico, Indicaciones).

api_meds_seguros(CasoId, Diagnostico, MedId, Nombre, DosisRef) :-
    medicamento_seguro(CasoId, Diagnostico, MedId, DosisRef),
    medicamento(MedId, Nombre, _, _, _, _, _, _).

api_meds_descartados(CasoId, Diagnostico, MedId, TipoMotivo, Motivo) :-
    medicamento_descartado(CasoId, Diagnostico, MedId, TipoMotivo, Motivo).

api_alternativa_segura(CasoId, Diagnostico, MedDescartado, AltMedId, AltDosis) :-
    alternativa_segura(CasoId, Diagnostico, MedDescartado, AltMedId, AltDosis).

api_requiere_referencia(CasoId, Diagnostico, Flag, Motivo) :-
    requiere_referencia_medica_caso(CasoId, Diagnostico, Flag, Motivo).

% Contradicciones y explicaciones
api_contradiccion_declaracion(CasoId, DeclId1, DeclId2, Explicacion) :-
    contradiccion_entre_declaraciones(CasoId, DeclId1, DeclId2, Explicacion).

api_contradiccion_evidencia(CasoId, DeclId, EvidenciaId, Explicacion) :-
    contradiccion_con_evidencia(CasoId, DeclId, EvidenciaId, Explicacion).

api_regla_activada(CasoId, ReglaId, Categoria, Detalle) :-
    regla_activada_diagnostico(CasoId, ReglaId, Categoria, Detalle).

api_explicacion_tratamiento(CasoId, MedId, Estado, Detalle) :-
    regla_activada_tratamiento(CasoId, MedId, Estado, Detalle).

% Helpers CRUD dinamicos para Modulo Administrativo
api_agregar_caso(CasoId, Titulo, Dificultad, Motivo) :-
    retractall(caso(CasoId, _, _, _)),
    assertz(caso(CasoId, Titulo, Dificultad, Motivo)).

api_agregar_paciente(CasoId, Nombre, Edad, PesoKg, Embarazo, Alergias, Cronicas, MedsActuales) :-
    retractall(paciente(CasoId, _, _, _, _, _, _, _)),
    assertz(paciente(CasoId, Nombre, Edad, PesoKg, Embarazo, Alergias, Cronicas, MedsActuales)).

api_agregar_evidencia(CasoId, EvidenciaId, Tipo, Valor, TiempoHoras, Descripcion) :-
    retractall(evidencia(CasoId, EvidenciaId, _, _, _, _)),
    assertz(evidencia(CasoId, EvidenciaId, Tipo, Valor, TiempoHoras, Descripcion)).

api_agregar_antecedente(CasoId, AntecedenteId, Categoria, Descripcion) :-
    retractall(antecedente(CasoId, AntecedenteId, _, _)),
    assertz(antecedente(CasoId, AntecedenteId, Categoria, Descripcion)).

api_agregar_declaracion(CasoId, DeclId, Emisor, AfirmacionClave, Texto) :-
    retractall(declaracion(CasoId, DeclId, _, _, _)),
    assertz(declaracion(CasoId, DeclId, Emisor, AfirmacionClave, Texto)).

api_agregar_medicamento(MedId, Nombre, PA, Clase, Indicaciones, Contraindicaciones, Restricciones, Dosis) :-
    retractall(medicamento(MedId, _, _, _, _, _, _, _)),
    assertz(medicamento(MedId, Nombre, PA, Clase, Indicaciones, Contraindicaciones, Restricciones, Dosis)).

api_eliminar_medicamento(MedId) :-
    retractall(medicamento(MedId, _, _, _, _, _, _, _)).

api_registrar_descubrimiento(ConsultaId, Tipo, ItemId) :-
    (   descubierto(ConsultaId, Tipo, ItemId)
    ->  true
    ;   assertz(descubierto(ConsultaId, Tipo, ItemId))
    ).

api_limpiar_sesion(ConsultaId) :-
    retractall(descubierto(ConsultaId, _, _)).

api_linea_temporal_sesion(ConsultaId, CasoId, Horas, EvidenciaId, Tipo, Valor, Descripcion) :-
    linea_temporal_sesion(ConsultaId, CasoId, Linea),
    member(Horas-EvidenciaId-Tipo-Valor-Descripcion, Linea).

api_compatibles_sintomas_sesion(ConsultaId, CasoId, Enfermedad) :-
    enfermedad_compatible_sintomas_sesion(ConsultaId, CasoId, Enfermedad).

api_compatibles_antecedentes_sesion(ConsultaId, CasoId, Enfermedad) :-
    enfermedad_compatible_antecedentes_sesion(ConsultaId, CasoId, Enfermedad).

api_compatibles_evolucion_sesion(ConsultaId, CasoId, Enfermedad) :-
    enfermedad_compatible_evolucion_sesion(ConsultaId, CasoId, Enfermedad).

api_criterios_minimos_sesion(ConsultaId, CasoId, Enfermedad) :-
    cumple_criterios_minimos_sesion(ConsultaId, CasoId, Enfermedad).

api_descartados_sesion(ConsultaId, CasoId, Enfermedad, Motivo) :-
    diagnostico_descartado_sesion(ConsultaId, CasoId, Enfermedad, Motivo).

api_no_descartables_sesion(ConsultaId, CasoId, Enfermedad) :-
    diagnostico_no_descartable_sesion(ConsultaId, CasoId, Enfermedad).

api_alarmas_sesion(ConsultaId, CasoId, EvidenciaId, Motivo) :-
    sintoma_alarma_presente_sesion(ConsultaId, CasoId, EvidenciaId, Motivo).

api_evidencias_enfermedad_sesion(ConsultaId, CasoId, Enfermedad, EvidenciaId) :-
    evidencias_de_enfermedad_sesion(ConsultaId, CasoId, Enfermedad, Lista),
    member(EvidenciaId, Lista).

api_probabilidad_sesion(ConsultaId, CasoId, Enfermedad, Score, Nivel) :-
    probabilidad_diagnostico_sesion(ConsultaId, CasoId, Enfermedad, Score, Nivel).

api_diagnostico_final_sesion(ConsultaId, CasoId, Enfermedad, Score, Nivel) :-
    diagnostico_mas_probable_sesion(ConsultaId, CasoId, Enfermedad, Score, Nivel).

api_contradiccion_declaracion_sesion(ConsultaId, CasoId, DeclId1, DeclId2, Explicacion) :-
    contradiccion_entre_declaraciones_sesion(ConsultaId, CasoId, DeclId1, DeclId2, Explicacion).

api_contradiccion_evidencia_sesion(ConsultaId, CasoId, DeclId, EvidenciaId, Explicacion) :-
    contradiccion_con_evidencia_sesion(ConsultaId, CasoId, DeclId, EvidenciaId, Explicacion).

api_regla_activada_sesion(ConsultaId, CasoId, ReglaId, Categoria, Detalle) :-
    regla_activada_diagnostico_sesion(ConsultaId, CasoId, ReglaId, Categoria, Detalle).

api_meds_descartados_relevantes(CasoId, Diagnostico, MedId, Nombre, TipoMotivo, Motivo) :-
    medicamento_relevante_diagnostico(CasoId, Diagnostico, MedId),
    medicamento(MedId, Nombre, _, _, _, _, _, _),
    medicamento_descartado(CasoId, Diagnostico, MedId, TipoMotivo, Motivo).

api_meds_seguros_sesion(ConsultaId, CasoId, Diagnostico, MedId, Nombre, DosisRef) :-
    medicamento_seguro_sesion(ConsultaId, CasoId, Diagnostico, MedId, DosisRef),
    medicamento(MedId, Nombre, _, _, _, _, _, _).

api_meds_descartados_sesion(ConsultaId, CasoId, Diagnostico, MedId, Nombre, TipoMotivo, Motivo) :-
    medicamento_relevante_diagnostico_sesion(ConsultaId, CasoId, Diagnostico, MedId),
    medicamento(MedId, Nombre, _, _, _, _, _, _),
    medicamento_descartado_sesion(ConsultaId, CasoId, Diagnostico, MedId, TipoMotivo, Motivo).

api_alternativa_segura_sesion(ConsultaId, CasoId, Diagnostico, MedDescartado, AltMedId, AltDosis) :-
    alternativa_segura_sesion(ConsultaId, CasoId, Diagnostico, MedDescartado, AltMedId, AltDosis).

api_requiere_referencia_sesion(ConsultaId, CasoId, Diagnostico, Flag, Motivo) :-
    requiere_referencia_medica_sesion(ConsultaId, CasoId, Diagnostico, Flag, Motivo).
