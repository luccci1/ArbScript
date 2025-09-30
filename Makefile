# Arbitrage Platform Makefile

.PHONY: up down seed test clean logs

up:
	docker compose up -d --build

down:
	docker compose down -v

seed:
	docker compose exec api python scripts/seed_aliases.py
	docker compose exec api python scripts/seed_fx.py
	docker compose exec api python scripts/seed_events.py

test:
	docker compose exec api pytest tests/ -v

clean:
	docker compose down -v
	docker system prune -f

logs:
	docker compose logs -f

status:
	docker compose ps


