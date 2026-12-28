up:        ; docker compose up --build
down:      ; docker compose down
reset:     ; docker compose down -v          # efface base et CV : repart de zéro avec les données de démo
test:      ; cd backend && python -m pytest -q
evaluate:  ; cd backend && python -m evaluation.evaluate_extraction
dev-api:   ; cd backend && EMBEDDINGS_BACKEND=hash uvicorn app.main:app --reload
dev-web:   ; cd frontend && npm install && npm run dev
