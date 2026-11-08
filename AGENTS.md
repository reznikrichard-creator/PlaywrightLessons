# PlaywrightLessons

Python test framework for **Sauce Demo UI** (`https://www.saucedemo.com/`) and **Restful Booker API** (`https://restful-booker.herokuapp.com`).

Stack: **pytest** + **pytest-playwright** (sync) for UI, **requests** for API, **Allure** + **pytest-html** for reports.

## Layout

```
conftest.py                 # UI fixtures, env, Allure plugin registration
pytest.ini                  # pytest + Playwright defaults
requirements.txt
.env                        # SAUCE_USERNAME, SAUCE_PASSWORD (gitignored)

pages/                      # UI page objects (no assertions)
  LoginPage.py
  InventoryPage.py
  CartPage.py
  CheckoutPage.py

API/                        # HTTP client + payload builders (no assertions)
  booking_client.py
  builders.py

tests/
  UI/                       # browser tests
  api/
    conftest.py             # api_session, auth_token, booking_client, created_booking

support/
  allure_hooks.py           # failure attachments, environment.properties, attach_exchange

.github/workflows/tests.yml # UI job, API job, Allure Pages publish
```

`pythonpath = .` in `pytest.ini` so imports like `from pages.LoginPage import LoginPage` work without extra packaging.

## Architecture

### UI: Page Object Model

Each screen is a class. The constructor holds locators. Methods perform actions. Getters return locators or parsed values. **Page objects never assert.**

Navigation methods return the next page object so tests can chain:

```text
LoginPage.login_*()  -> InventoryPage
InventoryPage.open_cart() -> CartPage
CartPage.start_checkout() -> CheckoutPage
CheckoutPage.cancel() / back_home() -> InventoryPage
```

Stay-on-page methods (`add_item_to_cart`, `form_fill_out`, `finish`, `remove_item`) return `self`.

If a method would import a page that already imports this one, import inside the method (see `CartPage.continue_shopping`, `CheckoutPage.cancel`).

Prefer `[data-test="..."]` locators, matching Sauce Demo.

### UI: Fixtures (`conftest.py`)

| Fixture | Scope | Role |
|---|---|---|
| `auth_state` | session | Logs in once, writes `playwright/.auth/state.json`. Waits for `**/inventory.html` before saving. |
| `logged_in_page` | function | New context + page from `storage_state`. |
| `login_page` | function | Opens `/` on a logged-out `page`. |
| `inventory_page` | function | Logs in as standard user via `LoginPage.login_standard_user()`. |
| `checkout_started` | function | Adds backpack, opens cart, starts checkout. |
| `completed_order` | function | Fills checkout form and finishes. |

Credentials: `SAUCE_USERNAME` / `SAUCE_PASSWORD` from `.env` (`load_dotenv()`). `BASE_URL` defaults to Sauce Demo.

Playwright’s `page`, `browser`, `new_context` come from pytest-playwright. Root `pytest.ini` sets `base_url`, so `page.goto("/")` is enough.

### API: Client + session (`tests/api/conftest.py`)

`APISession` is a `requests.Session` that prefixes `https://restful-booker.herokuapp.com` and sets `timeout=10`.

| Fixture | Scope | Role |
|---|---|---|
| `api_session` | session | Shared session, `Accept: application/json`. |
| `auth_token` | session | POST `/auth` as `admin` / `password123`. |
| `booking_client` | function | `BookingAPIClient(session, token)`. |
| `created_booking` | function | Creates a booking, yields `(booking_id, payload)`, deletes after the test. |

`BookingAPIClient` returns `requests.Response`. It does not assert. Cookie auth: `Cookie: token=...`.

Payloads: `API.builders.make_booking(**overrides)` — unique names via uuid, then `dict.update`.

Do **not** use Playwright `APIRequestContext`, `page.request`, or pytest-playwright’s `request` fixture for HTTP.

## How to write tests

### Assertions

- Tests use **pytest `assert`** (and `pytest.raises` when needed).
- **Do not use Playwright `expect()`** in new tests.
- Never put `assert` / `expect()` / `pytest.raises` in `pages/` or `API/`.
- Never `time.sleep()`. UI: rely on locator auto-wait (`click`, `fill`, `wait_for`) then assert. API: assert on the response.
- Never weaken or delete an assertion to make a test pass. Fix the selector, wait, data, or app.

```python
# Page object acts; test asserts
def test_standard_user_login(login_page: LoginPage):
    inventory = login_page.login_standard_user()
    title = inventory.get_title()
    title.wait_for(state="visible")
    assert title.text_content() == "Products"
```

```python
# API: client returns Response; test asserts
def test_create_booking(booking_client: BookingAPIClient):
    payload = make_booking()
    response = booking_client.create_booking(payload)
    assert response.status_code == 200
    assert response.json()["bookingid"]
    assert response.json()["booking"] == payload
```

### New UI coverage

1. Add or extend a page object in `pages/` (locators + actions + getters).
2. Put the test in `tests/UI/`. Prefer existing fixtures (`inventory_page`, `checkout_started`) over repeating login/cart setup.
3. Use `@pytest.mark.parametrize` for the same flow with different data (see `tests/UI/test_login_page.py`, `tests/UI/test_checkout_page.py`).
4. Mark with `@pytest.mark.ui` when adding markers; `pytest.ini` has `--strict-markers`.

Do not copy codegen-style tests (`page.locator(...).click()` throughout, `expect()`). Those exist in older files (`test_login.py`, `test_e2e_swag_labs.py`) as lessons, not as the pattern to extend.

### New API coverage

1. Add methods on `BookingAPIClient` that return `Response`.
2. Build bodies with `make_booking(...)`, not one-off dicts copied into every test.
3. Put tests in `tests/api/`. Use `created_booking` when the test needs an existing booking; it cleans up.
4. For unauthenticated cases, construct `BookingAPIClient(api_session)` with no token.
5. Mark with `@pytest.mark.api` (see `tests/api/test_auth.py`).
6. Optional: wrap the response with `attach_exchange()` from `support.allure_hooks` so Allure shows request/response bodies.

### Reporting

`pytest_plugins = ["support.allure_hooks"]` in root `conftest.py`. On UI failure the plugin attaches screenshot, HTML, and URL. Session writes `allure-results/environment.properties`.

`pytest.ini` also writes a self-contained `report.html`. Artifacts are gitignored.

## Running tests

```bash
pip install -r requirements.txt
playwright install chromium
```

Copy `.env` with `SAUCE_USERNAME` and `SAUCE_PASSWORD` for UI.

```bash
# all tests (pytest.ini: chromium, headed, screenshots, html + allure)
pytest

# UI only / API only
pytest tests/UI
pytest tests/api

# markers
pytest -m ui
pytest -m api
```

Local `pytest.ini` uses `--headed`. CI UI job uses `xvfb-run python -m pytest --ignore=tests/api`. CI API job: `python -m pytest tests/api`.

View Allure locally: `allure serve allure-results` (needs Allure CLI).

## CI

`.github/workflows/tests.yml` on push:

1. **ui-tests** — install Playwright Chromium, run UI, upload `report.html` and `test-results/`. Needs GitHub secrets `SAUCE_USERNAME` / `SAUCE_PASSWORD`.
2. **api-tests** — no browser.
3. **report** — always runs after both; generates Allure and publishes to `gh-pages` only from `master`.

## Do not

- Mix Playwright HTTP with the API suite.
- Assert inside page objects or `BookingAPIClient`.
- Hardcode full Sauce Demo URLs in new tests; use `base_url` / `goto("/")`.
- Commit `.env`, `allure-results/`, `report.html`, or `test-results/`.
- Change pytest defaults in `pytest.ini` just to make one test pass (headed, browser, report flags are shared).
