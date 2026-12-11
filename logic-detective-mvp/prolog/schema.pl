:- encoding(utf8).
% schema.pl - Esquema compartido de hechos dinamicos y multifile

% Casos clinicos y pacientes
:- multifile caso/4.           % caso(CasoId, Titulo, Dificultad, MotivoConsulta)
:- dynamic   caso/4.
:- multifile paciente/8.       % paciente(CasoId, Nombre, Edad, PesoKg, Embarazo, Alergias, Cronicas, MedsActuales)
:- dynamic   paciente/8.
:- multifile enfermedad_candidata/3. % enfermedad_candidata(CasoId, EnfermedadId, NombreLegible)
:- dynamic   enfermedad_candidata/3.
:- multifile evidencia/6.      % evidencia(CasoId, EvidenciaId, Tipo, Valor, TiempoHoras, Descripcion)
:- dynamic   evidencia/6.
:- multifile antecedente/4.    % antecedente(CasoId, AntecedenteId, Categoria, Descripcion)
:- dynamic   antecedente/4.
:- multifile declaracion/5.    % declaracion(CasoId, DeclId, Emisor, AfirmacionClave, Texto)
:- dynamic   declaracion/5.
:- multifile pista_caso/3.     % pista_caso(CasoId, Orden, TextoPista)
:- dynamic   pista_caso/3.

% Criterios clinicos
:- multifile criterio_sintoma/4.     % criterio_sintoma(CasoId, Enfermedad, EvidenciaId, Peso)
:- dynamic   criterio_sintoma/4.
:- multifile criterio_antecedente/4. % criterio_antecedente(CasoId, Enfermedad, AntecedenteId, Peso)
:- dynamic   criterio_antecedente/4.
:- multifile criterio_evolucion/4.   % criterio_evolucion(CasoId, Enfermedad, MinHoras, MaxHoras)
:- dynamic   criterio_evolucion/4.
:- multifile criterio_minimo/3.      % criterio_minimo(CasoId, Enfermedad, ListaEvidencias)
:- dynamic   criterio_minimo/3.
:- multifile criterio_exclusion/5.   % criterio_exclusion(CasoId, Enfermedad, EvidenciaId, ValorDisparador, Motivo)
:- dynamic   criterio_exclusion/5.
:- multifile sintoma_alarma/3.       % sintoma_alarma(CasoId, EvidenciaId, MotivoReferencia)
:- dynamic   sintoma_alarma/3.
:- multifile enfermedad_asociada/3.  % enfermedad_asociada(Enfermedad, Complicacion, Descripcion)
:- dynamic   enfermedad_asociada/3.

% Contradicciones
:- multifile conflicto_declaraciones/4. % conflicto_declaraciones(CasoId, DeclId1, DeclId2, Explicacion)
:- dynamic   conflicto_declaraciones/4.
:- multifile conflicto_evidencia/4.     % conflicto_evidencia(CasoId, DeclId, EvidenciaId, Explicacion)
:- dynamic   conflicto_evidencia/4.

% Farmacia
:- multifile medicamento/8.         % medicamento(MedId, Nombre, PA, Clase, Indicaciones, Contraindicaciones, Restricciones, DosisRef)
:- dynamic   medicamento/8.
:- multifile interaccion_farmaco/4. % interaccion_farmaco(PrincipioOClaseA, PrincipioOClaseB, Severidad, Motivo)
:- dynamic   interaccion_farmaco/4.

:- multifile descubierto/3.
:- dynamic   descubierto/3.
