:- encoding(utf8).
% inferencia.pl - Motor de inferencia diagnostica, exclusion y puntaje

evidencia_activa(CasoId, EvId) :-
    evidencia(CasoId, EvId, _, Val, _, _),
    (Val = presente ; Val = positivo),
    !.

sumar_pesos_rec([], 0).
sumar_pesos_rec([Peso|Resto], Total) :-
    sumar_pesos_rec(Resto, SubTotal),
    Total is Peso + SubTotal.

cumple_todas_evidencias_rec(_, []).
cumple_todas_evidencias_rec(CasoId, [EvId|Resto]) :-
    evidencia_activa(CasoId, EvId),
    cumple_todas_evidencias_rec(CasoId, Resto).

% Compatibilidad por sintomas, antecedentes, evolucion y criterios minimos
enfermedad_compatible_sintomas(CasoId, Enfermedad) :-
    enfermedad_candidata(CasoId, Enfermedad, _),
    criterio_sintoma(CasoId, Enfermedad, EvId, _),
    evidencia_activa(CasoId, EvId),
    !.

enfermedad_compatible_antecedentes(CasoId, Enfermedad) :-
    enfermedad_candidata(CasoId, Enfermedad, _),
    criterio_antecedente(CasoId, Enfermedad, AntId, _),
    antecedente(CasoId, AntId, _, _),
    !.

tiempo_max_caso(CasoId, MaxHoras) :-
    findall(T, (evidencia(CasoId, _, _, Val, T, _), (Val = presente ; Val = positivo)), Tiempos),
    Tiempos \= [],
    max_list(Tiempos, MaxHoras).

enfermedad_compatible_evolucion(CasoId, Enfermedad) :-
    enfermedad_candidata(CasoId, Enfermedad, _),
    criterio_evolucion(CasoId, Enfermedad, MinH, MaxH),
    tiempo_max_caso(CasoId, HorasCaso),
    HorasCaso >= MinH,
    HorasCaso =< MaxH.

cumple_criterios_minimos(CasoId, Enfermedad) :-
    enfermedad_candidata(CasoId, Enfermedad, _),
    criterio_minimo(CasoId, Enfermedad, ListaMinima),
    cumple_todas_evidencias_rec(CasoId, ListaMinima).

% Exclusion diagnostica segun el valor disparador exacto de la evidencia
diagnostico_descartado(CasoId, Enfermedad, Motivo) :-
    enfermedad_candidata(CasoId, Enfermedad, _),
    criterio_exclusion(CasoId, Enfermedad, EvId, ValorDisparador, Motivo),
    evidencia(CasoId, EvId, _, ValorDisparador, _, _).

diagnostico_no_descartable(CasoId, Enfermedad) :-
    enfermedad_candidata(CasoId, Enfermedad, _),
    \+ diagnostico_descartado(CasoId, Enfermedad, _).

% Alarmas, evidencias por enfermedad y complicaciones asociadas
sintoma_alarma_presente(CasoId, EvId, Motivo) :-
    sintoma_alarma(CasoId, EvId, Motivo),
    evidencia_activa(CasoId, EvId).

evidencias_de_enfermedad(CasoId, Enfermedad, EvidenciasActivas) :-
    findall(EvId,
            (   criterio_sintoma(CasoId, Enfermedad, EvId, _),
                evidencia_activa(CasoId, EvId)
            ),
            EvidenciasActivas).

enfermedades_asociadas_caso(CasoId, Enfermedad, Complicaciones) :-
    enfermedad_candidata(CasoId, Enfermedad, _),
    findall(Comp-Desc, enfermedad_asociada(Enfermedad, Comp, Desc), Complicaciones).

% Clasificacion determinista y calculo de probabilidades
clasificar_probabilidad(0, descartada) :- !.
clasificar_probabilidad(Score, alta) :- Score >= 70, !.
clasificar_probabilidad(Score, media) :- Score >= 40, !.
clasificar_probabilidad(_, baja).

puntaje_bruto_enfermedad(CasoId, Enfermedad, Puntaje) :-
    findall(P,
            (   criterio_sintoma(CasoId, Enfermedad, EvId, P),
                evidencia_activa(CasoId, EvId)
            ),
            PesosSint),
    sumar_pesos_rec(PesosSint, TotalSint),
    findall(PA,
            (   criterio_antecedente(CasoId, Enfermedad, AntId, PA),
                antecedente(CasoId, AntId, _, _)
            ),
            PesosAnt),
    sumar_pesos_rec(PesosAnt, TotalAnt),
    (enfermedad_compatible_evolucion(CasoId, Enfermedad) -> BonoEv = 10 ; BonoEv = 0),
    (cumple_criterios_minimos(CasoId, Enfermedad) -> BonoMin = 15 ; BonoMin = 0),
    Raw is TotalSint + TotalAnt + BonoEv + BonoMin,
    (Raw > 100 -> Puntaje = 100 ; Puntaje = Raw).

probabilidad_diagnostico(CasoId, Enfermedad, Score, Nivel) :-
    enfermedad_candidata(CasoId, Enfermedad, _),
    evaluar_probabilidad_enf(CasoId, Enfermedad, Score, Nivel).

% El corte vive aqui para no podar otras enfermedades en findall/3
evaluar_probabilidad_enf(CasoId, Enfermedad, 0, descartada) :-
    diagnostico_descartado(CasoId, Enfermedad, _),
    !.
evaluar_probabilidad_enf(CasoId, Enfermedad, Score, Nivel) :-
    puntaje_bruto_enfermedad(CasoId, Enfermedad, Score),
    clasificar_probabilidad(Score, Nivel).

mejor_diagnostico_rec([E-S-N], E, S, N) :- !.
mejor_diagnostico_rec([E1-S1-N1 | Resto], MejorE, MejorS, MejorN) :-
    mejor_diagnostico_rec(Resto, E2, S2, N2),
    (   S1 >= S2
    ->  MejorE = E1, MejorS = S1, MejorN = N1
    ;   MejorE = E2, MejorS = S2, MejorN = N2
    ).

diagnostico_mas_probable(CasoId, MejorEnf, MejorScore, MejorNivel) :-
    findall(Enf-Score-Nivel,
            probabilidad_diagnostico(CasoId, Enf, Score, Nivel),
            Lista),
    Lista \= [],
    mejor_diagnostico_rec(Lista, MejorEnf, MejorScore, MejorNivel).

linea_temporal_caso(CasoId, LineaOrdenada) :-
    findall(Horas-EvId-Tipo-Val-Desc,
            evidencia(CasoId, EvId, Tipo, Val, Horas, Desc),
            Pares),
    sort(1, @>=, Pares, LineaOrdenada).

evidencia_activa_sesion(ConsultaId, CasoId, EvId) :-
    descubierto(ConsultaId, evidencia, EvId),
    evidencia_activa(CasoId, EvId).

cumple_todas_evidencias_sesion_rec(_, _, []).
cumple_todas_evidencias_sesion_rec(ConsultaId, CasoId, [EvId|Resto]) :-
    evidencia_activa_sesion(ConsultaId, CasoId, EvId),
    cumple_todas_evidencias_sesion_rec(ConsultaId, CasoId, Resto).

enfermedad_compatible_sintomas_sesion(ConsultaId, CasoId, Enfermedad) :-
    enfermedad_candidata(CasoId, Enfermedad, _),
    criterio_sintoma(CasoId, Enfermedad, EvId, _),
    evidencia_activa_sesion(ConsultaId, CasoId, EvId),
    !.

enfermedad_compatible_antecedentes_sesion(ConsultaId, CasoId, Enfermedad) :-
    enfermedad_candidata(CasoId, Enfermedad, _),
    criterio_antecedente(CasoId, Enfermedad, AntId, _),
    descubierto(ConsultaId, antecedente, AntId),
    antecedente(CasoId, AntId, _, _),
    !.

tiempo_max_sesion(ConsultaId, CasoId, MaxHoras) :-
    findall(T,
            (   descubierto(ConsultaId, evidencia, EvId),
                evidencia(CasoId, EvId, _, Val, T, _),
                (Val = presente ; Val = positivo)
            ),
            Tiempos),
    Tiempos \= [],
    max_list(Tiempos, MaxHoras).

enfermedad_compatible_evolucion_sesion(ConsultaId, CasoId, Enfermedad) :-
    enfermedad_candidata(CasoId, Enfermedad, _),
    criterio_evolucion(CasoId, Enfermedad, MinH, MaxH),
    tiempo_max_sesion(ConsultaId, CasoId, HorasCaso),
    HorasCaso >= MinH,
    HorasCaso =< MaxH.

cumple_criterios_minimos_sesion(ConsultaId, CasoId, Enfermedad) :-
    enfermedad_candidata(CasoId, Enfermedad, _),
    criterio_minimo(CasoId, Enfermedad, ListaMinima),
    cumple_todas_evidencias_sesion_rec(ConsultaId, CasoId, ListaMinima).

diagnostico_descartado_sesion(ConsultaId, CasoId, Enfermedad, Motivo) :-
    enfermedad_candidata(CasoId, Enfermedad, _),
    criterio_exclusion(CasoId, Enfermedad, EvId, ValorDisparador, Motivo),
    descubierto(ConsultaId, evidencia, EvId),
    evidencia(CasoId, EvId, _, ValorDisparador, _, _).

diagnostico_no_descartable_sesion(ConsultaId, CasoId, Enfermedad) :-
    enfermedad_candidata(CasoId, Enfermedad, _),
    \+ diagnostico_descartado_sesion(ConsultaId, CasoId, Enfermedad, _).

sintoma_alarma_presente_sesion(ConsultaId, CasoId, EvId, Motivo) :-
    sintoma_alarma(CasoId, EvId, Motivo),
    evidencia_activa_sesion(ConsultaId, CasoId, EvId).

evidencias_de_enfermedad_sesion(ConsultaId, CasoId, Enfermedad, EvidenciasActivas) :-
    findall(EvId,
            (   criterio_sintoma(CasoId, Enfermedad, EvId, _),
                evidencia_activa_sesion(ConsultaId, CasoId, EvId)
            ),
            EvidenciasActivas).

puntaje_bruto_enfermedad_sesion(ConsultaId, CasoId, Enfermedad, Puntaje) :-
    findall(P,
            (   criterio_sintoma(CasoId, Enfermedad, EvId, P),
                evidencia_activa_sesion(ConsultaId, CasoId, EvId)
            ),
            PesosSint),
    sumar_pesos_rec(PesosSint, TotalSint),
    findall(PA,
            (   criterio_antecedente(CasoId, Enfermedad, AntId, PA),
                descubierto(ConsultaId, antecedente, AntId),
                antecedente(CasoId, AntId, _, _)
            ),
            PesosAnt),
    sumar_pesos_rec(PesosAnt, TotalAnt),
    (enfermedad_compatible_evolucion_sesion(ConsultaId, CasoId, Enfermedad) -> BonoEv = 10 ; BonoEv = 0),
    (cumple_criterios_minimos_sesion(ConsultaId, CasoId, Enfermedad) -> BonoMin = 15 ; BonoMin = 0),
    Raw is TotalSint + TotalAnt + BonoEv + BonoMin,
    (Raw > 100 -> Puntaje = 100 ; Puntaje = Raw).

probabilidad_diagnostico_sesion(ConsultaId, CasoId, Enfermedad, Score, Nivel) :-
    enfermedad_candidata(CasoId, Enfermedad, _),
    evaluar_probabilidad_enf_sesion(ConsultaId, CasoId, Enfermedad, Score, Nivel).

evaluar_probabilidad_enf_sesion(ConsultaId, CasoId, Enfermedad, 0, descartada) :-
    diagnostico_descartado_sesion(ConsultaId, CasoId, Enfermedad, _),
    !.
evaluar_probabilidad_enf_sesion(ConsultaId, CasoId, Enfermedad, 0, sin_evidencia) :-
    puntaje_bruto_enfermedad_sesion(ConsultaId, CasoId, Enfermedad, 0),
    !.
evaluar_probabilidad_enf_sesion(ConsultaId, CasoId, Enfermedad, Score, Nivel) :-
    puntaje_bruto_enfermedad_sesion(ConsultaId, CasoId, Enfermedad, Score),
    clasificar_probabilidad(Score, Nivel).

diagnostico_mas_probable_sesion(ConsultaId, CasoId, MejorEnf, MejorScore, MejorNivel) :-
    findall(Enf-Score-Nivel,
            probabilidad_diagnostico_sesion(ConsultaId, CasoId, Enf, Score, Nivel),
            Lista),
    Lista \= [],
    mejor_diagnostico_rec(Lista, MejorEnf, MejorScore, MejorNivel),
    MejorScore > 0.

linea_temporal_sesion(ConsultaId, CasoId, LineaOrdenada) :-
    findall(Horas-EvId-Tipo-Val-Desc,
            (   descubierto(ConsultaId, evidencia, EvId),
                evidencia(CasoId, EvId, Tipo, Val, Horas, Desc)
            ),
            Pares),
    sort(1, @>=, Pares, LineaOrdenada).
