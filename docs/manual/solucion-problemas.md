# Solución de problemas

## SWI-Prolog no encontrado

**Síntoma:** PySwip lanza `SwiPrologNotFoundError`.

**Solución:**

1. Instale SWI-Prolog.
2. En Docker, confirme que la imagen contiene `swi-prolog`.
3. Reinicie el proceso de Python.

## La aplicación no inicia

Ejecute desde `logic-detective-mvp/`:

```bash
python -m pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 4000
```

## Las pruebas no encuentran PySwip

Ejecute las pruebas dentro del entorno donde estén instaladas las dependencias y SWI-Prolog:

```bash
python -m pytest tests -v
```

## Docker Compose falla

Verifique:

```bash
docker compose config
docker compose pull
docker compose up -d
docker compose logs -f logic-detective
```

## El puerto 4000 está ocupado

Cambie `PORT`:

```bash
PORT=8080 docker compose up -d
```

El mapeo utiliza `${PORT:-4000}:${PORT:-4000}`.

## Un caso no carga

- Confirme que el identificador existe en `prolog/casos/`.
- Revise `prolog/main.pl`.
- Recargue la base desde `POST /api/admin/recargar`.
- Consulte `GET /api/admin/conocimiento`.

## Una consulta falla

- Revise el `consulta_id`.
- Confirme que la sesión no fue reiniciada.
- Use `GET /api/consulta/{consulta_id}`.
- Revise los logs de Uvicorn y el motor Prolog.
