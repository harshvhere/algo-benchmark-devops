.PHONY: up down build logs backend frontend test

up:
	docker-compose up -d

down:
	docker-compose down

build:
	docker-compose build

logs:
	docker-compose logs -f

backend:
	cd backend && python -m uvicorn main:app --reload --port 8001

frontend:
	cd frontend && npm run dev

test:
	pytest
