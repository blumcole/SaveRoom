"""Looks up the genre, publisher, developer and country of origin of a game.

Three public sources are used, none of which needs an account:
- Steam and GOG know the genre, publisher and developer.
- Wikidata, the database behind Wikipedia, knows the country.
"""

import requests

HEADERS = {"User-Agent": "SaveRoom/0.1 (hobby game launcher)"}

# A SPARQL query for Wikidata: P495 = country of origin, P178 = developer, P17 =
# country. PROPERTY and VALUE are filled in later to find the game.
COUNTRY_QUERY = """
SELECT DISTINCT ?country ?dev_country WHERE {
  ?game wdt:PROPERTY "VALUE".
  OPTIONAL { ?game wdt:P495/rdfs:label ?country. FILTER(LANG(?country) = "en") }
  OPTIONAL { ?game wdt:P178/wdt:P17/rdfs:label ?dev_country. FILTER(LANG(?dev_country) = "en") }
}
"""


def fetch(url, query=None):
    """Fetch a URL."""
    response = requests.get(url, params=query, headers=HEADERS, timeout=20)
    response.raise_for_status()
    return response


def fetch_json(url, query=None):
    """Fetch JSON data."""
    return fetch(url, query).json()


def find_country(property_id, value):
    """Ask Wikidata which country a game is from."""
    query = COUNTRY_QUERY.replace("PROPERTY", property_id).replace("VALUE", value)
    content = fetch_json(
        "https://query.wikidata.org/sparql", {"query": query, "format": "json"}
    )
    rows = content["results"]["bindings"]

    # Prefer the country of the game itself. If it is unknown, use the country of the
    # developer.
    for kind in ("country", "dev_country"):
        countries = {row[kind]["value"] for row in rows if kind in row}
        if countries:
            return ", ".join(sorted(countries))
    return ""


def details_from_steam(app_id):
    """Get the details of a Steam game."""
    content = fetch_json(
        "https://store.steampowered.com/api/appdetails",
        {"appids": app_id, "l": "english"},
    )
    if not content:
        # Steam sometimes returns an empty response after too many requests.
        raise requests.RequestException("Empty response from Steam")

    # Games that are no longer sold have no "data".
    game = content[app_id].get("data", {})
    return {
        "genre": ", ".join(genre["description"] for genre in game.get("genres", [])),
        "publisher": ", ".join(game.get("publishers", [])),
        "developer": ", ".join(game.get("developers", [])),
        # P1733 is the Steam id of a game on Wikidata.
        "country": find_country("P1733", app_id),
    }


def details_from_gog(gog_id):
    """Get the details of a GOG game."""
    content = fetch_json(f"https://api.gog.com/v2/games/{gog_id}", {"locale": "en-US"})
    game = content["_embedded"]

    # P2725 is the GOG name of a game on Wikidata. It is the last part of the store
    # URL, such as "deus_ex".
    store_link = content["_links"].get("store", {}).get("href", "")
    name = store_link.split("/")[-1]
    return {
        "genre": ", ".join(tag["name"] for tag in game.get("tags", [])),
        "publisher": (game.get("publisher") or {}).get("name", ""),
        "developer": ", ".join(maker["name"] for maker in game.get("developers", [])),
        "country": find_country("P2725", f"game/{name}") if name else "",
    }


def simplify(title):
    """Keep only letters and digits, so titles can be compared."""
    # Both "Diablo® IV" and "Diablo IV" become "diabloiv".
    return "".join(char for char in title.lower() if char.isalnum())


def details_by_title(title):
    """Search the Steam store for a game by title."""
    content = fetch_json(
        "https://store.steampowered.com/api/storesearch/",
        {"term": title, "cc": "US", "l": "english"},
    )
    for found in content.get("items", []):
        # Only an identical title is certain to be the right game.
        if simplify(found["name"]) == simplify(title):
            return details_from_steam(str(found["id"]))
    return {"genre": "", "publisher": "", "developer": "", "country": ""}


def find_details(game):
    """Choose the right source for this game."""
    if game["store"] == "steam":
        return details_from_steam(game["store_id"])
    if game["store"] == "gog":
        return details_from_gog(game["store_id"])
    return details_by_title(game["title"])


if __name__ == "__main__":
    print(find_details({"store": "steam", "store_id": "1091500"}))
    print(find_details({"store": "gog", "store_id": "1207658995"}))
    print(find_details({"store": "other", "title": "Diablo IV"}))
