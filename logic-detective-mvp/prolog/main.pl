:- encoding(utf8).
% main.pl - Punto de entrada unico de Logic Detective

:- consult('schema.pl').
:- consult('casos/caso1_fiebre.pl').
:- consult('casos/caso2_digestivo.pl').
:- consult('casos/caso3_respiratorio.pl').
:- consult('farmacia/catalogo.pl').
:- consult('farmacia/recomendador.pl').
:- consult('motor/inferencia.pl').
:- consult('motor/contradicciones.pl').
:- consult('motor/explicador.pl').
:- consult('api.pl').
