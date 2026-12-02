import pytest


@pytest.mark.parametrize("path", ["/prices", "/prices/latest", "/prices/by-date"])
async def test_ticker_is_required(api_client, path):
    response = await api_client.get(path)

    assert response.status_code == 422


async def test_unknown_ticker_is_rejected(api_client):
    response = await api_client.get("/prices", params={"ticker": "doge_usd"})

    assert response.status_code == 422


async def test_get_all_prices(api_client):
    response = await api_client.get("/prices", params={"ticker": "eth_usd"})

    assert response.status_code == 200
    assert response.json() == [{"ticker": "eth_usd", "price": 3000.25, "timestamp": 1_700_000_000}]


async def test_get_latest_price(api_client):
    response = await api_client.get("/prices/latest", params={"ticker": "btc_usd"})

    assert response.status_code == 200
    assert response.json() == {"ticker": "btc_usd", "price": 92000.0, "timestamp": 1_700_086_400}


async def test_get_latest_price_not_found(api_client, repository):
    repository.prices.clear()

    response = await api_client.get("/prices/latest", params={"ticker": "btc_usd"})

    assert response.status_code == 404


async def test_get_prices_by_date_with_iso_dates(api_client):
    response = await api_client.get(
        "/prices/by-date",
        params={"ticker": "btc_usd", "date_from": "2023-11-14T22:13:20Z", "date_to": "2023-11-14T22:14:20Z"},
    )

    assert response.status_code == 200
    assert [item["timestamp"] for item in response.json()] == [1_700_000_000, 1_700_000_060]


async def test_get_prices_by_date_with_unix_timestamp(api_client):
    response = await api_client.get("/prices/by-date", params={"ticker": "btc_usd", "date_from": 1_700_086_400})

    assert response.status_code == 200
    assert [item["timestamp"] for item in response.json()] == [1_700_086_400]


async def test_get_prices_by_date_rejects_inverted_range(api_client):
    response = await api_client.get(
        "/prices/by-date",
        params={"ticker": "btc_usd", "date_from": "2024-01-02", "date_to": "2024-01-01"},
    )

    assert response.status_code == 400
