"""Apify entrypoint for the MoreHuurwoningen Funda Actor."""

from __future__ import annotations

import asyncio
import math
from typing import Any

from apify import Actor
from funda import Funda
from funda.exceptions import ListingNotFound


PAGE_SIZE = 15
MAX_ITEMS_LIMIT = 300


def _integer(value: Any, name: str, *, minimum: int, maximum: int) -> int:
    try:
        result = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} moet een geheel getal zijn.") from exc
    if not minimum <= result <= maximum:
        raise ValueError(f"{name} moet tussen {minimum} en {maximum} liggen.")
    return result


def _build_filters(actor_input: dict[str, Any]) -> dict[str, Any]:
    filters: dict[str, Any] = {}

    for input_key, filter_key in (
        ("minPrice", "min_price"),
        ("maxPrice", "max_price"),
        ("minArea", "min_area"),
        ("maxArea", "max_area"),
        ("minRooms", "min_rooms"),
        ("maxRooms", "max_rooms"),
        ("minBedrooms", "min_bedrooms"),
        ("maxBedrooms", "max_bedrooms"),
    ):
        value = actor_input.get(input_key)
        if value is not None:
            filters[filter_key] = _integer(value, input_key, minimum=0, maximum=10_000_000)

    for input_key, filter_key in (
        ("objectType", "object_type"),
        ("energyLabel", "energy_label"),
    ):
        value = actor_input.get(input_key)
        if value:
            filters[filter_key] = value

    construction_type = actor_input.get("constructionType")
    if construction_type:
        filters["construction_type"] = construction_type

    status = actor_input.get("status")
    if status:
        filters["status"] = status

    sort = actor_input.get("sort")
    if sort:
        filters["sort"] = sort

    return filters


def _serialize_listing(listing: Any) -> dict[str, Any]:
    """Serialize a typed pyfunda Listing without exposing the raw API payload."""
    record = listing.to_dict()
    address = record.get("address") or {}
    price = record.get("price") or {}
    areas = record.get("areas") or {}
    rooms = record.get("rooms") or {}
    details = record.get("property_details") or {}
    urls = record.get("urls") or {}
    media = record.get("media") or {}

    photos = (media.get("photos") or [])[:8]
    media["photos"] = photos
    record["media"] = media

    record.update(
        {
            "listing_url": urls.get("full"),
            "street_name": address.get("street_name"),
            "house_number": address.get("house_number"),
            "house_number_suffix": address.get("house_number_suffix"),
            "postcode": address.get("postcode"),
            "city": address.get("city"),
            "municipality": address.get("municipality"),
            "neighbourhood": address.get("neighbourhood"),
            "province": address.get("province"),
            "country": address.get("country"),
            "rent_price": price.get("amount") if record.get("offering_type") == "rent" else None,
            "price_formatted": price.get("formatted"),
            "living_area": areas.get("living"),
            "volume": areas.get("volume"),
            "plot_area": areas.get("plot"),
            "rooms_count": rooms.get("total"),
            "bedrooms": rooms.get("bedrooms"),
            "bathrooms_description": rooms.get("bathrooms_description"),
            "construction_year": details.get("construction_year"),
            "energy_label": details.get("energy_label"),
            "property_type": details.get("object_type"),
            "house_type": details.get("house_type"),
            "construction_type": details.get("construction_type"),
            "status": details.get("status"),
            "photos": photos,
            "photo_urls": [photo.get("url") for photo in photos if photo.get("url")],
        }
    )
    return record


def _collect_listings(actor_input: dict[str, Any]) -> list[dict[str, Any]]:
    location = str(actor_input.get("location") or "").strip()
    if not location:
        raise ValueError("Vul een Funda-locatie in, bijvoorbeeld 'amsterdam'.")

    category = str(actor_input.get("category") or "rent").strip().lower()
    if category not in {"rent", "buy", "sold"}:
        raise ValueError("category moet rent, buy of sold zijn.")

    max_items = _integer(
        actor_input.get("maxItems", 30),
        "maxItems",
        minimum=1,
        maximum=MAX_ITEMS_LIMIT,
    )
    max_retries = _integer(
        actor_input.get("maxRetries", 2),
        "maxRetries",
        minimum=0,
        maximum=3,
    )
    interval = float(actor_input.get("requestIntervalSeconds", 1.0))
    if not 0.5 <= interval <= 5:
        raise ValueError("requestIntervalSeconds moet tussen 0.5 en 5 liggen.")

    fetch_details = bool(actor_input.get("fetchDetails", True))
    max_pages = math.ceil(max_items / PAGE_SIZE)
    filters = _build_filters(actor_input)

    records: list[dict[str, Any]] = []
    with Funda(
        timeout=30,
        max_retries=max_retries,
        retry_backoff=1.0,
        min_request_interval=interval,
    ) as client:
        summaries = list(
            client.iter_search(
                location=location,
                category=category,
                max_pages=max_pages,
                workers=1,
                **filters,
            )
        )

        for summary in summaries[:max_items]:
            listing = summary
            if fetch_details:
                listing_identifier = summary.global_id or summary.id
                if not listing_identifier:
                    Actor.log.warning("Advertentie zonder bruikbaar Funda-ID overgeslagen.")
                    continue
                try:
                    listing = client.listing(listing_identifier)
                except ListingNotFound:
                    Actor.log.warning("Niet meer beschikbare advertentie overgeslagen: %s", listing_identifier)
                    continue

            records.append(_serialize_listing(listing))

    return records


async def main() -> None:
    async with Actor:
        actor_input = await Actor.get_input() or {}
        if not isinstance(actor_input, dict):
            raise ValueError("De Actor-input moet een JSON-object zijn.")

        Actor.log.info(
            "Funda-zoekopdracht gestart voor locatie '%s'.",
            actor_input.get("location", ""),
        )
        records = await asyncio.to_thread(_collect_listings, actor_input)

        if not records:
            Actor.log.warning("De zoekopdracht heeft geen advertenties opgeleverd.")
            return

        # Batch writes reduce storage overhead while keeping memory use bounded.
        for offset in range(0, len(records), 25):
            await Actor.push_data(records[offset : offset + 25])

        Actor.log.info("%s Funda-advertenties opgeslagen in de dataset.", len(records))


if __name__ == "__main__":
    asyncio.run(main())
