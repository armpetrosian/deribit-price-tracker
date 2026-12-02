from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.dependencies import get_price_query_service
from app.api.schemas import ErrorResponse, PriceResponse
from app.core.tickers import Ticker
from app.services.price_query import InvalidDateRangeError, PriceNotFoundError, PriceQueryService

router = APIRouter(prefix="/prices", tags=["prices"])

TickerQuery = Annotated[Ticker, Query(description="Currency ticker, e.g. btc_usd")]


@router.get("", response_model=list[PriceResponse], summary="All stored prices of a currency")
async def get_all_prices(
    ticker: TickerQuery,
    service: PriceQueryService = Depends(get_price_query_service),
) -> list[PriceResponse]:
    prices = await service.get_all(ticker)
    return [PriceResponse.model_validate(price) for price in prices]


@router.get(
    "/latest",
    response_model=PriceResponse,
    responses={status.HTTP_404_NOT_FOUND: {"model": ErrorResponse}},
    summary="Latest stored price of a currency",
)
async def get_latest_price(
    ticker: TickerQuery,
    service: PriceQueryService = Depends(get_price_query_service),
) -> PriceResponse:
    try:
        price = await service.get_latest(ticker)
    except PriceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return PriceResponse.model_validate(price)


@router.get(
    "/by-date",
    response_model=list[PriceResponse],
    responses={status.HTTP_400_BAD_REQUEST: {"model": ErrorResponse}},
    summary="Prices of a currency filtered by date range",
)
async def get_prices_by_date(
    ticker: TickerQuery,
    date_from: datetime | None = Query(
        None, description="Range start (inclusive): ISO 8601 or UNIX timestamp. Naive values are UTC."
    ),
    date_to: datetime | None = Query(
        None, description="Range end (inclusive): ISO 8601 or UNIX timestamp. Naive values are UTC."
    ),
    service: PriceQueryService = Depends(get_price_query_service),
) -> list[PriceResponse]:
    try:
        prices = await service.get_by_date(ticker, date_from, date_to)
    except InvalidDateRangeError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return [PriceResponse.model_validate(price) for price in prices]
