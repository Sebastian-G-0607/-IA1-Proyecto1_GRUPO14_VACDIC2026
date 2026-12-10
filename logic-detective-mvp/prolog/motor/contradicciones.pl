:- encoding(utf8).
% contradicciones.pl - Deteccion de contradicciones entre declaraciones y evidencias

contradiccion_entre_declaraciones(CasoId, DeclId1, DeclId2, Explicacion) :-
    conflicto_declaraciones(CasoId, DeclId1, DeclId2, Explicacion),
    declaracion(CasoId, DeclId1, _, _, _),
    declaracion(CasoId, DeclId2, _, _, _).

contradiccion_con_evidencia(CasoId, DeclId, EvidenciaId, Explicacion) :-
    conflicto_evidencia(CasoId, DeclId, EvidenciaId, Explicacion),
    declaracion(CasoId, DeclId, _, _, _),
    evidencia(CasoId, EvidenciaId, _, _, _, _).

todas_contradicciones_caso(CasoId, Contradicciones) :-
    findall(declaracion_vs_declaracion(D1, D2, Exp),
            contradiccion_entre_declaraciones(CasoId, D1, D2, Exp),
            L1),
    findall(declaracion_vs_evidencia(D, Ev, Exp),
            contradiccion_con_evidencia(CasoId, D, Ev, Exp),
            L2),
    append(L1, L2, Contradicciones).

contradiccion_entre_declaraciones_sesion(ConsultaId, CasoId, DeclId1, DeclId2, Explicacion) :-
    descubierto(ConsultaId, declaracion, DeclId1),
    descubierto(ConsultaId, declaracion, DeclId2),
    contradiccion_entre_declaraciones(CasoId, DeclId1, DeclId2, Explicacion).

contradiccion_con_evidencia_sesion(ConsultaId, CasoId, DeclId, EvidenciaId, Explicacion) :-
    descubierto(ConsultaId, declaracion, DeclId),
    descubierto(ConsultaId, evidencia, EvidenciaId),
    contradiccion_con_evidencia(CasoId, DeclId, EvidenciaId, Explicacion).

todas_contradicciones_sesion(ConsultaId, CasoId, Contradicciones) :-
    findall(declaracion_vs_declaracion(D1, D2, Exp),
            contradiccion_entre_declaraciones_sesion(ConsultaId, CasoId, D1, D2, Exp),
            L1),
    findall(declaracion_vs_evidencia(D, Ev, Exp),
            contradiccion_con_evidencia_sesion(ConsultaId, CasoId, D, Ev, Exp),
            L2),
    append(L1, L2, Contradicciones).
