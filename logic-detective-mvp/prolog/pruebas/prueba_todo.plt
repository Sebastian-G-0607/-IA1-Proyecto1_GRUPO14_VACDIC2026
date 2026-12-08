:- encoding(utf8).
% prueba_todo.plt - Ejecutor unificado de todas las suites plunit

:- consult('../main.pl').

:- load_files([
    'prueba_caso1.plt',
    'prueba_caso2.plt',
    'prueba_caso3.plt',
    'prueba_farmacia.plt',
    'prueba_inferencia.plt',
    'prueba_contradicciones_explicador.plt'
], [if(not_loaded)]).
