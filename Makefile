COMPOSE = docker compose -f docker-compose.yml
COMPOSE_TEST = docker compose -f docker-compose.test.yml

.PHONY: build up down logs test shell clean

## Сборка образов
build:
	$(COMPOSE) build

## Запуск всех сервисов
up:
	$(COMPOSE) up -d
	$(COMPOSE) ps

## Остановка сервисов
down:
	$(COMPOSE) down

## Логи сервисов в реальном времени
logs:
	$(COMPOSE) logs -f

## Полный прогон тестов в Docker
test:
	$(COMPOSE_TEST) run --rm --build test
	$(COMPOSE_TEST) down

## Открыть shell внутри запущенного api-контейнера
shell:
	$(COMPOSE) exec api sh

## Удаление и очистка сервисов
clean:
	$(COMPOSE) down -v
	$(COMPOSE_TEST) down -v
