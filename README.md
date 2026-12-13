# Subapka
App for managing subscriptions
Version 1.0

## Uruchomienie: dev i prod

```bash
cp .env.example .env
```

| Tryb | Komenda | Co się dzieje |
|---|---|---|
| dev (domyślny) | `docker compose up --build` | `docker-compose.yml` + automatycznie `docker-compose.override.yml`: kod podmontowany z dysku, backend z `--reload`, frontend na serwerze Vite (hot reload) |
| prod | `docker compose -f docker-compose.yml up --build` | tylko `docker-compose.yml`: kod wbudowany w obrazy, backend bez `--reload`, frontend zbudowany (`vite build`) i serwowany przez nginx |

W obu trybach aplikacja jest pod http://localhost:3000, a zapytania `/api/...` trafiają do backendu
(w dev przez proxy Vite, w prod przez nginx, `frontend/nginx.conf`). W prod `/api/metrics` jest z zewnątrz zablokowane (404),
Prometheus czyta metryki bezpośrednio z backendu w sieci `monitoring_net`.

## API

### Format wymiany danych

Wszystkie żądania i odpowiedzi używają formatu **JSON** (UTF-8).

- Żądania z treścią (POST, PUT, PATCH) wysyłają nagłówek `Content-Type: application/json`.
- Lista rekordów: `{"items": [ ... ]}`
- Pojedynczy rekord (GET, PUT, PATCH): `{"items": { ... }}`
- POST `/users` i `/subscriptions`: `{"ok": true, "id": 5}`, gdzie `id` to identyfikator nowego rekordu
- POST `/types`: utworzony typ, `{"items": {"name": "...", "label": "..."}}`
- **PUT** podmienia cały rekord wszystkie pola są wymagane.
- **PATCH** zmienia tylko przesłane pola, pozostałe zostają bez zmian.
- Dane wejściowe są walidowane ([Walidacja](#walidacja)). Niepoprawne dane zwracają 422.
- Daty: `"YYYY-MM-DD"`, zapis czasu: (`"2026-11-07T23:55:42"`).
- Kwoty (`price`) w żądaniu jako liczba lub tekst (`23.99` albo `"23.99"`), w odpowiedzi jako liczba.

Przykład:

```bash
curl -X PATCH http://localhost:3000/api/subscriptions/1 \
  -H "Content-Type: application/json" \
  -d '{"status": "cancelled"}'
```

```json
{
  "items": {
    "id": 1,
    "name": "Spotify",
    "price": 23.99,
    "currency": "PLN",
    "type": "monthly",
    "renewal_date": "2026-12-05",
    "user_id": 2,
    "status": "cancelled",
    "created_at": "2026-11-07T23:55:42"
  }
}
```

### Błędy

Błędy zwracają JSON z polem `detail`:

```json
{"detail": "Nie ma takiego uzytkownika"}
```

| Kod | Opis |
|---|---|
| 400 | Duplikat (np. email), nieznany typ lub użytkownik, pusty PATCH |
| 404 | Rekord o podanym id / nazwie nie istnieje |
| 422 | Dane nie przechodzą walidacji (brak wymaganego pola, zły typ danych, za krótki tekst, cena ≤ 0 itd.) |

### Walidacja

Dane wejściowe są sprawdzane przez modele Pydantic (`Field`) przed zapytaniem do bazy. Reguły dla każdego pola są opisane w tabelach przy poszczególnych zasobach.

- Te same reguły obowiązują w POST, PUT i PATCH. W PATCH sprawdzane są tylko przesłane pola.
- W PATCH pola z wartością `null` są pomijane. Jeśli nie zostaje żadne pole do zmiany, API zwraca 400 (`Brak pol do aktualizacji`).
- Nieznane pola w body są ignorowane.
- Przy 422 `detail` jest listą błędów: `loc` wskazuje pole, a `msg` opisuje problem.
- Unikalność (`name` i `email` użytkownika, `name` typu) oraz istnienie typu i użytkownika w subskrypcji sprawdza baza. Naruszenie zwraca 400, nie 422.

### Health

| Metoda | Ścieżka | Odpowiedź |
|---|---|---|
| GET | `/health` | `{"status": "up"}` |

### Użytkownicy: `/users`

Obiekt użytkownika:

```json
{"id": 1, "name": "ala", "email": "ala@example.com", "created_at": "2026-11-07T23:55:42"}
```

| Pole | Typ | Walidacja |
|---|---|---|
| `id` | int | nadawane przez bazę, tylko w odpowiedzi |
| `name` | string | 1–100 znaków, unikalne |
| `email` | string | format `nazwa@domena.pl` (bez spacji, z `@` i kropką w domenie), max 255 znaków, unikalny |
| `password` | string | 8–128 znaków, tylko w żądaniu |
| `created_at` | znacznik czasu | nadawany przez bazę, tylko w odpowiedzi |

| Metoda | Ścieżka | Body | Odpowiedź | Błędy |
|---|---|---|---|---|
| GET | `/users` | — | lista użytkowników | |
| GET | `/users/{id}` | — | użytkownik | 404 |
| POST | `/users` | `name`, `email`, `password` | `{"ok": true, "id": ...}` | 400, 422 |
| PUT | `/users/{id}` | `name`, `email`, `password` | zaktualizowany użytkownik | 400, 404, 422 |
| PATCH | `/users/{id}` | dowolne z: `name`, `email`, `password` | zaktualizowany użytkownik | 400, 404, 422 |
| GET | `/users/{id}/history` | — | historia zmian | 404 |

`name` i `email` muszą być unikalne (inaczej 400).

POST `/users`:

```json
{"name": "ala", "email": "ala@example.com", "password": "tajnehaslo"}
```

Odpowiedź:

```json
{"ok": true, "id": 1}
```

PATCH `/users/1`:

```json
{"email": "nowy@example.com"}
```

### Typy subskrypcji: `/types`

```json
{"name": "monthly", "label": "co miesiac"}
```

Domyślnie w bazie są typy `weekly`, `monthly` i `yearly`.

| Pole | Typ | Walidacja |
|---|---|---|
| `name` | string | 1–50 znaków, unikalna, identyfikator typu |
| `label` | string | 1–100 znaków, wymagany (nie może być pusty ani `null`) |

| Metoda | Ścieżka | Body | Odpowiedź | Błędy |
|---|---|---|---|---|
| GET | `/types` | — | lista typów | |
| GET | `/types/{name}` | — | typ | 404 |
| POST | `/types` | `name`, `label` | utworzony typ | 400, 422 |
| PUT | `/types/{name}` | `label` | zaktualizowany typ | 404, 422 |
| PATCH | `/types/{name}` | `label` (opcjonalnie) | zaktualizowany typ | 400, 404, 422 |
| GET | `/types/{name}/history` | — | historia zmian | 404 |

Nazwy typu nie da się zmienić: PUT i PATCH zmieniają tylko `label`.

PUT `/types/monthly`:

```json
{"label": "miesięcznie"}
```

### Subskrypcje: `/subscriptions`

| Pole | Typ | Walidacja |
|---|---|---|
| `id` | int | nadawane przez bazę, tylko w odpowiedzi |
| `name` | string | min. 1 znak |
| `price` | liczba | > 0, 2 miejsca po przecinku |
| `currency` | string | dokładnie 3 znaki, np. `PLN`, `EUR` |
| `type` | string | min. 1 znak, `name` istniejącego typu z `/types` (inaczej 400) |
| `renewal_date` | data | `YYYY-MM-DD` |
| `user_id` | int | id istniejącego użytkownika (inaczej 400) |
| `status` | string | `active` albo `cancelled` |
| `created_at` | znacznik czasu | nadawany przez bazę, tylko w odpowiedzi |

| Metoda | Ścieżka | Body | Odpowiedź | Błędy |
|---|---|---|---|---|
| GET | `/subscriptions` | — | lista subskrypcji | 422 |
| GET | `/subscriptions/{id}` | — | subskrypcja | 404 |
| POST | `/subscriptions` | wszystkie pola, `status` opcjonalny (domyślnie `active`) | `{"ok": true, "id": ...}` | 400, 422 |
| PUT | `/subscriptions/{id}` | wszystkie pola, łącznie ze `status` | zaktualizowana subskrypcja | 400, 404, 422 |
| PATCH | `/subscriptions/{id}` | dowolne z pól | zaktualizowana subskrypcja | 400, 404, 422 |
| DELETE | `/subscriptions/{id}` | — | usunięta subskrypcja | 400, 404 |
| GET | `/subscriptions/{id}/history` | — | historia zmian | 404 |

GET `/subscriptions` przyjmuje opcjonalne filtry w query stringu: `user_id` i `status`, np. `/subscriptions?user_id=2&status=active`. Niepoprawna wartość filtra (np. `status=paused`) zwraca 422. Wyniki są posortowane po `renewal_date`, a potem po `id`.

POST `/subscriptions`:

```json
{
  "name": "Netflix",
  "price": 43.00,
  "currency": "PLN",
  "type": "monthly",
  "renewal_date": "2026-12-01",
  "user_id": 2
}
```

GET `/subscriptions?user_id=2`:

```json
{
  "items": [
    {
      "id": 1,
      "name": "Netflix",
      "price": 43.0,
      "currency": "PLN",
      "type": "monthly",
      "renewal_date": "2026-12-01",
      "user_id": 2,
      "status": "active",
      "created_at": "2026-11-07T23:55:42"
    }
  ]
}
```

### Historia zmian: `/{zasób}/{id}/history`

Każdy POST, PUT, PATCH i DELETE na `/users`, `/types` i `/subscriptions` zapisuje wpis w tabeli `history`
w tej samej transakcji co zmiana. Historia nie ma klucza obcego do rekordu, więc **przetrwa usunięcie rekordu**:
`GET /subscriptions/{id}/history` działa także po DELETE i zawiera wpis `delete`.

**Kto zmienił** – nagłówek `X-User-Id` (id zalogowanego użytkownika). Jest opcjonalny; bez niego `changed_by` = `null`
(zmiana „z API”). Nieistniejące id w nagłówku zwraca 400. Przy rejestracji (POST `/users` bez nagłówka) autorem jest nowy użytkownik.

| Pole | Opis |
|---|---|
| `action` | `create`, `update` (PUT), `patch` (PATCH), `cancel`, `restore`, `delete` |
| `changes` | `{"pole": {"old": ..., "new": ...}}` – tylko pola, które faktycznie się zmieniły |
| `changed_by` / `changed_by_name` | id i nazwa autora zmiany albo `null` |
| `changed_at` | czas w UTC, np. `"2026-12-03T18:37:00Z"` |

- `cancel` / `restore`: zmiana, w której zmienił się **tylko** `status` (na `cancelled` / `active`). Jeśli PUT/PATCH zmienia też inne pola, akcja to `update` / `patch`.
- Hasła nigdy nie trafiają do historii – zmiana hasła to `{"old": "***", "new": "***"}`.
- Wpisy sortowane od najstarszego. 404 tylko gdy rekord nie istnieje i nie ma żadnej historii.

```bash
curl -X PATCH http://localhost:3000/api/subscriptions/2 \
  -H "Content-Type: application/json" -H "X-User-Id: 1" \
  -d '{"price": 25.99}'
curl http://localhost:3000/api/subscriptions/2/history
```

```json
{
  "items": [
    {"id": 6, "resource": "subscriptions", "record_id": "2", "action": "create",
     "changes": {"name": {"old": null, "new": "Spotify"}, "...": "..."},
     "changed_by": null, "changed_by_name": null, "changed_at": "2026-12-03T18:00:00Z"},
    {"id": 9, "resource": "subscriptions", "record_id": "2", "action": "patch",
     "changes": {"price": {"old": 23.99, "new": 25.99}},
     "changed_by": 1, "changed_by_name": "jan", "changed_at": "2026-12-03T18:37:00Z"}
  ]
}
```

Na frontendzie kliknięcie w wiersz subskrypcji rozwija jej historię. Historia użytkowników, typów
i wpisy po usunięciu subskrypcji są dostępne tylko przez API.

## Cache (Redis)

Odpowiedzi endpointów GET są trzymane w Redisie (serwis `redis` w `docker-compose.yml`, backend łączy się przez `REDIS_URL`). Pierwszy GET czyta z bazy i zapisuje wynik w Redisie, kolejne dostają go z Redisa. Wpis wygasa po 5 minutach (`CACHE_TTL` w `backend/cache.py`).

| Endpoint | Klucz w Redisie | Czyszczony przy |
|---|---|---|
| GET `/users` | `users:list` | POST, PUT, PATCH `/users` |
| GET `/users/{id}` | `users:item:{id}` | PUT, PATCH `/users/{id}` |
| GET `/types` | `types:list` | POST, PUT, PATCH `/types` |
| GET `/types/{name}` | `types:item:{name}` | PUT, PATCH `/types/{name}` |
| GET `/subscriptions` (z filtrami) | `subs:list:user={user_id}:status={status}` | POST, PUT, PATCH, DELETE `/subscriptions` |
| GET `/subscriptions/{id}` | `subs:item:{id}` | PUT, PATCH, DELETE `/subscriptions/{id}` |

- Cache jest czyszczony dopiero po udanym zapisie do bazy, więc kolejny GET pokazuje już nowe dane.
- Każda kombinacja filtrów `/subscriptions` ma osobny klucz. Zmiana dowolnej subskrypcji czyści wszystkie klucze `subs:list:*`.
- Odpowiedzi 404 i historia zmian (`/{zasób}/{id}/history`) nie są cache'owane. Hasła nie trafiają do Redisa.
- Gdy Redis nie działa, API dalej działa i czyta prosto z bazy. Błąd Redisa jest tylko wypisywany w logach backendu (`Redis niedostepny ...`).

Podgląd zawartości cache:

```bash
docker compose exec redis redis-cli KEYS "*"
docker compose exec redis redis-cli GET types:list
```

Po zmianie zależności trzeba przebudować obraz backendu: `docker compose up --build`.

## Kolejka zadań: ZeroMQ + worker

Po dodaniu albo usunięciu subskrypcji użytkownik dostaje maila z potwierdzeniem. Backend nie wysyła go sam, tylko zleca to workerowi przez kolejkę ZeroMQ:

1. Frontend wysyła `POST /api/subscriptions` albo `DELETE /api/subscriptions/{id}`.
2. Backend zapisuje zmianę w bazie, wrzuca zadanie do kolejki (gniazdo `PUSH`, `backend/events.py`) i **od razu** odpowiada, nie czekając na wysyłkę maila.
3. Worker (`worker/worker.py`, gniazdo `PULL` na `tcp://worker:5555`) odbiera zadania po kolei, gdy ma wolną chwilę, i „wysyła” maila, czyli wypisuje go w logach. Wysyłka trwa celowo 2 s, żeby było widać, że API na nią nie czeka.

Zadanie zawiera rodzaj (`subscription_created` / `subscription_deleted`), adres e-mail i imię właściciela oraz dane subskrypcji. PUT, PATCH i nieudane zmiany (400/404/422) nie wysyłają maila.

Gdy worker nie działa, API działa normalnie, a ZeroMQ trzyma zadania w pamięci backendu i dostarcza je, gdy worker wstanie. Restart backendu w tym czasie gubi niewysłane zadania, bo ZeroMQ nie zapisuje ich na dysku.


## Testy

Testy automatyczne endpointów backendu (pytest) są w `backend/tests/`. Nie potrzebują Dockera, MariaDB ani Redisa: każdy test dostaje czystą bazę SQLite w pamięci z domyślnymi typami i pusty Redis w pamięci (`fakeredis`).

Uruchomienie jedną komendą z katalogu głównego repozytorium:

```bash
cd backend && pip install -r requirements-dev.list && pytest
```

Testy uruchamiają się też automatycznie w GitHub Actions przy każdym pushu i pull requeście (`.github/workflows/tests.yml`).

| Plik | Zakres |
|---|---|
| `test_health.py` | `/health`: baza działa (200) i nie działa (503) |
| `test_users.py` | `/users` i `/users/login`: GET, POST, PUT, PATCH oraz błędy 400, 401, 404, 422 |
| `test_types.py` | `/types`: GET, POST, PUT, PATCH oraz błędy 400, 404, 422 |
| `test_subscriptions.py` | `/subscriptions`: GET z filtrami i sortowaniem, POST, PUT, PATCH, DELETE oraz błędy 400, 404, 422 |
| `test_history.py` | `/{zasób}/{id}/history`: wpis historii po zmianie od klienta (`X-User-Id`), akcje `create`/`patch`/`update`/`cancel`/`restore`/`delete`, historia po usunięciu, brak wpisu przy nieudanej zmianie, ukrywanie haseł, błędy 400 i 404 |

## Monitoring: Prometheus + Grafana

| Usługa | Adres | Opis |
|---|---|---|
| Backend `/metrics` | `http://backend:2137/metrics` (sieć `monitoring_net`) | metryki w formacie Prometheusa |
| Prometheus | http://localhost:9090 | zbiera metryki z backendu co 5 s (`Status → Targets`) |
| Grafana | http://localhost:3001 | login z `GRAFANA_USER` / `GRAFANA_PASSWORD` w `.env`, dashboard **Subapka** |

Porty Prometheusa i Grafany są wystawione tylko na `127.0.0.1`, więc są dostępne wyłącznie z tego komputera.

Metryki backendu:

| Metryka | Typ | Etykiety | Opis |
|---|---|---|---|
| `subapka_http_requests_total` | counter | `method`, `path`, `status` | liczba zapytań HTTP |
| `subapka_http_request_duration_seconds` | histogram | `method`, `path` | czas obsługi zapytania |
| `subapka_cache_requests_total` | counter | `result` (`hit` / `miss`) | odczyty z cache Redis |

`path` to szablon ścieżki (np. `/users/{id}`), a nie konkretny adres, żeby liczba serii nie rosła z każdym id.

Dashboard (konfiguracja w `monitoring/`, wczytywana automatycznie przy starcie Grafany):
- zapytania API na sekundę (według metody i ścieżki),
- czas odpowiedzi API p95,
- trafienia / chybienia cache Redis na sekundę,
- skuteczność cache (hit ratio z ostatnich 5 min).

## Wykorzystanie AI

Część kodu została wygenerowana przy pomocy AI , a następnie przejrzana i zintegrowana przez autorów.

| Funkcja | Pliki wygenerowane przez AI |
|---|---|
| Frontend | `frontend/` (React + Vite), w tym logowanie, lista subskrypcji, widok historii zmian i style |
| Baza danych | `INSERT`y w `db/init.sql` (dane startowe: typy, użytkownik, subskrypcje oraz wpisy historii)`|
| Testy | większość testów w `backend/tests/` |
| Dokumentacja | sekcje „Historia zmian”, „Monitoring” i „Kolejka zadań” |
| Kolejka zadań (ZeroMQ) |  |
