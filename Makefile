up:
	docker compose up -d --build

down:
	docker compose down

reset:
	docker compose down -v

logs:
	docker compose logs -f --tail=100

ps:
	docker compose ps

seed:
	docker compose exec web python manage.py seed_demo

seed-force:
	docker compose exec web python manage.py seed_demo --force

metabase:
	python3 scripts/setup_metabase.py

test:
	USE_SQLITE=1 python3 manage.py test -v 2

psql:
	docker compose exec db psql -U deze -d deze

.PHONY: up down reset logs ps seed seed-force metabase test psql
