"""Apify entrypoint and Channable feed mapper for MoreHuurwoningen."""

from __future__ import annotations

import asyncio
import html
import math
import re
import traceback
from pathlib import PurePosixPath
from typing import Any
from urllib.parse import unquote, urlsplit

from apify import Actor
from funda import Funda
from funda.exceptions import ListingNotFound


PAGE_SIZE = 15
MAX_ITEMS_LIMIT = 5000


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

    for input_key, filter_key in (
        ("constructionType", "construction_type"),
        ("status", "status"),
        ("sort", "sort"),
    ):
        value = actor_input.get(input_key)
        if value:
            filters[filter_key] = value

    return filters


def _normalise_text(value: Any) -> str:
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value)).strip()


def _characteristic_map(sections: Any) -> dict[str, Any]:
    """Flatten actual Funda characteristics by normalized Dutch/English label."""
    values: dict[str, Any] = {}

    def visit(items: Any) -> None:
        if not isinstance(items, (list, tuple)):
            return
        for item in items:
            if not isinstance(item, dict):
                continue
            label = _normalise_text(item.get("label")).casefold()
            if label and item.get("value") is not None:
                values[label] = item["value"]
            visit(item.get("children"))

    if isinstance(sections, (list, tuple)):
        for section in sections:
            if isinstance(section, dict):
                visit(section.get("items"))
    return values


def _find_characteristic(values: dict[str, Any], *labels: str) -> Any:
    for label in labels:
        value = values.get(label.casefold())
        if value not in (None, ""):
            return value
    return None


def _as_int(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return int(value)
    match = re.search(r"\d+", str(value).replace(".", "").replace(",", ""))
    return int(match.group()) if match else None


def _join_address(address: dict[str, Any]) -> str | None:
    street = _normalise_text(address.get("street_name"))
    number = _normalise_text(address.get("house_number"))
    suffix = _normalise_text(address.get("house_number_suffix"))
    value = " ".join(part for part in (street, number) if part)
    if suffix:
        value = f"{value}-{suffix}" if value else suffix
    return value or None


def _photo_data(media: dict[str, Any], title: str) -> dict[str, Any]:
    photos = (media.get("photos") or [])[:8]
    urls = [
        _normalise_text(photo.get("url"))
        for photo in photos
        if isinstance(photo, dict) and _normalise_text(photo.get("url"))
    ]
    names = [PurePosixPath(unquote(urlsplit(url).path)).name for url in urls]
    labels = [f"{title} – foto {index}" for index in range(1, len(urls) + 1)]
    captions = [f"Foto {index} van {title}" for index in range(1, len(urls) + 1)]

    result: dict[str, Any] = {
        "aantal_fotos": len(urls),
        "hoofdfoto": urls[0] if urls else None,
        "image_link": "||".join(urls) if urls else None,
        "additional_image_link": "||".join(urls[1:]) if len(urls) > 1 else None,
        "imagesalttext": "||".join(labels) if labels else None,
        "imagescaption": "||".join(captions) if captions else None,
        "imagesfilename": "||".join(names) if names else None,
        "imagesid": None,
        "imagespath": None,
        "imagestitle": "||".join(
            [PurePosixPath(name).stem for name in names]
        ) if names else None,
    }
    for index in range(1, 13):
        result[f"foto_{index}"] = urls[index - 1] if len(urls) >= index else None
    return result


def _serialize_listing(listing: Any) -> dict[str, Any]:
    """Keep the typed pyfunda structure and expose exact MoreHuurwoningen feed aliases."""
    record = listing.to_dict()
    address = record.get("address") or {}
    price = record.get("price") or {}
    areas = record.get("areas") or {}
    rooms = record.get("rooms") or {}
    details = record.get("property_details") or {}
    urls = record.get("urls") or {}
    media = record.get("media") or {}
    location = record.get("location") or {}

    street = _join_address(address)
    city = _normalise_text(address.get("city")) or None
    postcode_raw = _normalise_text(address.get("postcode"))
    postcode_short = re.sub(r"\s+", "", postcode_raw).upper() or None
    postcode = (
        f"{postcode_short[:4]} {postcode_short[4:]}"
        if postcode_short and len(postcode_short) >= 6
        else postcode_short
    )
    province = _normalise_text(address.get("province")) or None
    amount = price.get("amount")
    amount = _as_int(amount)
    description = _normalise_text(record.get("description")) or None
    listing_url = _normalise_text(urls.get("full")) or None
    characteristics = _characteristic_map(record.get("characteristics"))
    address_title = _normalise_text(record.get("title") or address.get("title") or street)
    title = ", ".join(part for part in (address_title, city) if part) or "Woning"
    photo_fields = _photo_data(media, title)

    bathroom_value = _find_characteristic(
        characteristics, "Aantal badkamers", "Badkamers", "Bathrooms"
    )
    bathroom_count = _as_int(bathroom_value)
    bedrooms = rooms.get("bedrooms") or _as_int(
        _find_characteristic(characteristics, "Aantal slaapkamers", "Slaapkamers", "Bedrooms")
    )
    room_count = rooms.get("total") or _as_int(
        _find_characteristic(characteristics, "Aantal kamers", "Kamers", "Rooms")
    )
    parking = _find_characteristic(
        characteristics, "Parkeren", "Parkeergelegenheid", "Parking"
    )
    insulation = _find_characteristic(
        characteristics, "Isolatie", "Isolation"
    )
    location_description = _find_characteristic(
        characteristics, "Ligging", "Location"
    )
    storage = _find_characteristic(
        characteristics, "Schuur", "Berging", "Storage"
    )

    publication_date = record.get("publication_date")
    broker = (record.get("brokers") or [{}])[0]
    offering_type = record.get("offering_type")
    formatted_price = _normalise_text(price.get("formatted")) or None
    property_type = details.get("object_type")
    house_type = details.get("house_type")
    construction_type = details.get("construction_type")
    energy_label = details.get("energy_label")
    status = details.get("status")
    photo_urls = [
        _normalise_text(photo.get("url"))
        for photo in (media.get("photos") or [])[:8]
        if isinstance(photo, dict) and _normalise_text(photo.get("url"))
    ]
    province_city = f"{province}>{city}" if province and city else city

    # Channable/WordPress attachment IDs and server filesystem paths do not exist
    # in Funda's source data and are intentionally not fabricated.
    feed: dict[str, Any] = {
        "id": str(record.get("global_id") or record.get("tiny_id") or record.get("listing_id") or ""),
        "title": title,
        "description": description,
        "excerpt": description,
        "content": (
            f"<p>{html.escape(description)}</p>" if description else None
        ),
        "link": listing_url,
        "slug": PurePosixPath(urlsplit(listing_url).path).name.strip("/") if listing_url else None,
        "date": publication_date,
        "postmodifieddate": None,
        "posttype": "woning",
        "category": None,
        "brand": None,
        "authorid": None,
        "algemeen_intro_tekst": None,
        "algemeen_intro_titel": None,
        "blog_intro": None,
        "cmplz_hide_cookiebanner": None,
        "commentstatus": None,
        "logo_link": None,
        "tbgroot_tekst": None,
        "tbgroot_titel": None,
        "template": None,
        "currency": "EUR" if amount is not None else None,
        "price": amount,
        "huurprijs": amount if offering_type == "rent" else None,
        "rental_price": amount if offering_type == "rent" else None,
        "woning_huurprijs": amount if offering_type == "rent" else None,
        "city": city,
        "plaats": province_city,
        "province": province,
        "region": None,
        "postcode": postcode,
        "postcode_kort": postcode_short,
        "street": street,
        "living_area": areas.get("living"),
        "volume": areas.get("volume"),
        "rooms": room_count,
        "bedrooms": bedrooms,
        "bathrooms": bathroom_count,
        "property_type": property_type,
        "energy_label": energy_label,
        "status": status,
        "location_type": None,
        "parking": parking,
        "woning_aangebodensinds": publication_date,
        "woning_aantal_badkamers": bathroom_count,
        "woning_aantal_kamers": room_count,
        "woning_aantal_slaapkamers": bedrooms,
        "woning_beschrijving_kort": description,
        "woning_beschrijving_lang": description,
        "woning_bouw": construction_type,
        "woning_energielabel": energy_label,
        "woning_inhoud": areas.get("volume"),
        "woning_isolatie": insulation,
        "woning_kamerofwoning": None,
        "woning_latitude": location.get("latitude"),
        "woning_longitude": location.get("longitude"),
        "woning_ligging": location_description,
        "woning_parkeren": parking,
        "woning_plaats": city,
        "woning_postcode": postcode,
        "woning_provincie": province,
        "woning_regio": None,
        "woning_schuur": storage,
        "woning_soort": property_type,
        "woning_status": status,
        "woning_straat": street,
        "woning_type": house_type or property_type,
        "woning_uitgelichteafbeelding": None,
        "woning_woonoppervlakte": areas.get("living"),
        "living_area": areas.get("living"),
        "description_title": record.get("description_title"),
        "price_formatted": formatted_price,
        "offering_type": offering_type,
        "construction_year": details.get("construction_year"),
        "construction_type": construction_type,
        "house_type": house_type,
        "broker_name": broker.get("name"),
        "broker_id": broker.get("id"),
        "broker_office_id": broker.get("office_id"),
        "photo_urls": photo_urls,
        "photos": (media.get("photos") or [])[:8],
        **photo_fields,
    }

    record.update(feed)
    return record


def _collect_listings(actor_input: dict[str, Any]) -> list[dict[str, Any]]:
    location_value = str(actor_input.get("location") or "").strip()
    # An empty location intentionally means a nationwide Funda search.
    location = location_value or None

    category = str(actor_input.get("category") or "rent").strip().lower()
    if category not in {"rent", "buy", "sold"}:
        raise ValueError("category moet rent, buy of sold zijn.")

    max_items = _integer(actor_input.get("maxItems", 30), "maxItems", minimum=1, maximum=MAX_ITEMS_LIMIT)
    max_retries = _integer(actor_input.get("maxRetries", 2), "maxRetries", minimum=0, maximum=3)
    interval = float(actor_input.get("requestIntervalSeconds", 1.0))
    if not 0.5 <= interval <= 5:
        raise ValueError("requestIntervalSeconds moet tussen 0.5 en 5 liggen.")

    fetch_details = bool(actor_input.get("fetchDetails", True))
    max_pages = math.ceil(max_items / PAGE_SIZE)
    filters = _build_filters(actor_input)
    records: list[dict[str, Any]] = []

    proxy_url = actor_input.get("_proxyUrl")

    with Funda(
        timeout=30,
        max_retries=max_retries,
        retry_backoff=1.0,
        min_request_interval=interval,
        proxy_url=proxy_url,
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
                    Actor.log.warning("Advertentie niet meer beschikbaar: %s", listing_identifier)
                    continue
            records.append(_serialize_listing(listing))

    return records


async def main() -> None:
    async with Actor:
        try:
            actor_input = await Actor.get_input() or {}
            if not isinstance(actor_input, dict):
                raise ValueError("De Actor-input moet een JSON-object zijn.")

            proxy_configuration = await Actor.create_proxy_configuration()
            if proxy_configuration is None:
                raise RuntimeError(
                    "Apify Proxy is niet beschikbaar voor deze Actor-run. "
                    "Activeer Apify Proxy of configureer een toegestane proxy."
                )
            actor_input["_proxyUrl"] = await proxy_configuration.new_url()

            Actor.log.info(
                "Funda-zoekopdracht gestart voor %s via Apify Proxy.",
                str(actor_input.get("location") or "").strip() or "heel Nederland",
            )
            records = await asyncio.to_thread(_collect_listings, actor_input)

            if not records:
                Actor.log.warning("De zoekopdracht heeft geen advertenties opgeleverd.")
                return

            for offset in range(0, len(records), 25):
                await Actor.push_data(records[offset : offset + 25])

            Actor.log.info("%s Funda-advertenties opgeslagen in de dataset.", len(records))
        except Exception as exc:
            error_details = traceback.format_exc()
            Actor.log.exception("Funda Scraper is onverwacht gestopt: %s", exc)
            try:
                await Actor.set_value("ERROR", error_details, content_type="text/plain")
            except Exception:
                Actor.log.exception("Kon de foutdetails niet opslaan in de Key-Value Store.")
            raise


if __name__ == "__main__":
    asyncio.run(main())
