
import requests
import time

from functools import lru_cache
from database import get_connection

BASE_URL = "https://pokeapi.co/api/v2/"
POKEMON_LIMIT = 1025

session = requests.Session()

REGIONS = {
    "generation-i": "Kanto",
    "generation-ii": "Johto",
    "generation-iii": "Hoenn",
    "generation-iv": "Sinnoh",
    "generation-v": "Unova",
    "generation-vi": "Kalos",
    "generation-vii": "Alola",
    "generation-viii": "Galar",
    "generation-ix": "Paldea"
}


@lru_cache(maxsize=None)
def fetch(endpoint):

    url = (
        endpoint
        if endpoint.startswith("https://")
        else BASE_URL + endpoint
    )

    for attempt in range(3):

        try:
            response = session.get(url, timeout=30)
            response.raise_for_status()
            return response.json()

        except requests.RequestException:

            if attempt == 2:
                raise

            time.sleep(2 ** attempt)


def display_name(name):

    return name.replace("-", " ").title()


def get_types(data):

    types = [
        t["type"]["name"].title()
        for t in data["types"]
    ]

    return (
        types[0],
        types[1] if len(types) > 1 else None
    )


def classify_form(name, is_default):

    if is_default:
        return "Standard"

    if "mega" in name:
        return "Mega Evolution"

    if any(region in name for region in [
        "-alola", "-galar", "-hisui", "-paldea"
    ]):
        return "Regional"

    if "-gmax" in name:
        return "Gigantamax"

    if "-primal" in name:
        return "Primal"

    return "Alternative"


def get_species_id(node):

    return int(
        node["species"]["url"].rstrip("/").split("/")[-1]
    )


def find_stage(node, species_id, stage=1):

    if get_species_id(node) == species_id:
        return stage

    for child in node["evolves_to"]:

        result = find_stage(
            child, species_id, stage + 1
        )

        if result is not None:
            return result

    return None


# IMPORT POKEMON SPECIES AND FORMS

def populate_species(conn):

    print("\nIMPORTING POKEMON SPECIES AND FORMS\n")

    chains = set()

    for number in range(1, POKEMON_LIMIT + 1):

        species = fetch(f"pokemon-species/{number}")

        chain_url = species["evolution_chain"]["url"]

        chains.add(chain_url)

        chain = fetch(chain_url)["chain"]

        stage = find_stage(chain, number)

        default_form = next(
            v for v in species["varieties"]
            if v["is_default"]
        )

        data = fetch(default_form["pokemon"]["url"])

        primary, secondary = get_types(data)

        abilities = ", ".join(
            display_name(a["ability"]["name"])
            for a in data["abilities"]
        )

        region = REGIONS.get(
            species["generation"]["name"],
            "Unknown"
        )

        conn.execute("""
            INSERT INTO POKEMON_SPECIES (
                pokedex_number,
                species_name,
                primary_type,
                secondary_type,
                abilities,
                evolution_stage,
                origin_region
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(pokedex_number) DO NOTHING
        """, (
            number,
            display_name(species["name"]),
            primary,
            secondary,
            abilities,
            stage,
            region
        ))

        # Import all available forms

        for variety in species["varieties"]:

            form_data = fetch(
                variety["pokemon"]["url"]
            )

            form_name = form_data["name"]

            primary, secondary = get_types(form_data)

            form_type = classify_form(
                form_name,
                variety["is_default"]
            )

            existing = conn.execute("""
                SELECT form_id
                FROM POKEMON_FORMS
                WHERE pokedex_number = ?
                AND form_name = ?
            """, (
                number,
                form_name
            )).fetchone()

            if not existing:

                conn.execute("""
                    INSERT INTO POKEMON_FORMS (
                        pokedex_number,
                        form_name,
                        form_type,
                        primary_type,
                        secondary_type
                    )
                    VALUES (?, ?, ?, ?, ?)
                """, (
                    number,
                    form_name,
                    form_type,
                    primary,
                    secondary
                ))

        conn.commit()

        print(
            f"[{number}/{POKEMON_LIMIT}] "
            f"{display_name(species['name'])}",
            flush=True
        )

    return chains


# IMPORT MOVES

def populate_moves(conn):

    print("\nIMPORTING POKEMON MOVES\n")

    moves = fetch("move?limit=10000")["results"]

    for index, entry in enumerate(moves, start=1):

        move = fetch(entry["url"])

        conn.execute("""
            INSERT INTO MOVES (
                move_id,
                move_name,
                move_type,
                power,
                accuracy,
                move_category
            )
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(move_id) DO NOTHING
        """, (
            move["id"],
            display_name(move["name"]),
            move["type"]["name"].title(),
            move["power"],
            move["accuracy"],
            move["damage_class"]["name"].title()
        ))

        conn.commit()

        print(
            f"[{index}/{len(moves)}] "
            f"{display_name(move['name'])}",
            flush=True
        )


# IMPORT EVOLUTION RELATIONSHIPS

def populate_evolutions(conn, chains):

    print("\nIMPORTING EVOLUTION RELATIONSHIPS\n")

    def process_node(node):

        current_id = get_species_id(node)

        for child in node["evolves_to"]:

            evolved_id = get_species_id(child)

            if (
                current_id <= POKEMON_LIMIT
                and evolved_id <= POKEMON_LIMIT
            ):

                details = child["evolution_details"]

                for detail in details or [{}]:

                    trigger = detail.get("trigger")

                    method = (
                        display_name(trigger["name"])
                        if trigger else "Unknown"
                    )

                    required_level = detail.get(
                        "min_level"
                    )

                    item = (
                        detail.get("item")
                        or detail.get("held_item")
                    )

                    required_item = (
                        display_name(item["name"])
                        if item else None
                    )

                    # Preserve additional requirements

                    conditions = []

                    for key, value in detail.items():

                        if key in [
                            "trigger",
                            "min_level",
                            "item",
                            "held_item"
                        ]:
                            continue

                        if value is None or value is False:
                            continue

                        if value == "":
                            continue

                        label = key.replace(
                            "_", " "
                        ).title()

                        if isinstance(value, dict):
                            value = display_name(
                                value.get("name", "")
                            )

                        conditions.append(
                            f"{label}: {value}"
                        )

                    if detail.get("held_item"):
                        conditions.append(
                            "Item must be held"
                        )

                    if conditions:

                        method += (
                            " | " + "; ".join(conditions)
                        )

                    existing = conn.execute("""
                        SELECT evolution_id
                        FROM EVOLUTIONS
                        WHERE pokedex_number = ?
                        AND pre_evolution_pokedex_number = ?
                        AND evolved_pokedex_number = ?
                        AND evolution_method = ?
                        AND required_level IS ?
                        AND required_item IS ?
                    """, (
                        current_id,
                        current_id,
                        evolved_id,
                        method,
                        required_level,
                        required_item
                    )).fetchone()

                    if not existing:

                        conn.execute("""
                            INSERT INTO EVOLUTIONS (
                                pokedex_number,
                                pre_evolution_pokedex_number,
                                evolved_pokedex_number,
                                evolution_method,
                                required_level,
                                required_item
                            )
                            VALUES (?, ?, ?, ?, ?, ?)
                        """, (
                            current_id,
                            current_id,
                            evolved_id,
                            method,
                            required_level,
                            required_item
                        ))

            process_node(child)

    for index, url in enumerate(
        sorted(chains), start=1
    ):

        chain = fetch(url)["chain"]

        process_node(chain)

        conn.commit()

        print(
            f"Evolution chain {index}/{len(chains)}",
            flush=True
        )


# DISPLAY FINAL DATABASE TOTALS

def show_totals(conn):

    print("\nFINAL DATABASE TOTALS\n")

    tables = [
        "TRAINERS",
        "POKEMON_SPECIES",
        "POKEMON_FORMS",
        "OWNED_POKEMON",
        "MOVES",
        "POKEMON_MOVES",
        "EVOLUTIONS",
        "BATTLES",
        "BATTLE_POKEMON"
    ]

    for table in tables:

        total = conn.execute(
            f"SELECT COUNT(*) FROM {table}"
        ).fetchone()[0]

        print(f"{table}: {total}")


# RUN IMPORT


def main():

    conn = get_connection()

    try:

        print("\nRETRIEVING EVOLUTION CHAIN LIST\n")

        chains = set()

        chain_list = fetch(
            "evolution-chain?limit=10000"
        )["results"]

        for entry in chain_list:
            chains.add(entry["url"])

        print(f"Found {len(chains)} evolution chains.")

        print("\nSkipping completed Pokemon species import.")

        populate_moves(conn)

        populate_evolutions(conn, chains)

        show_totals(conn)

        print("\nDATABASE POPULATION COMPLETE!")

    except Exception:

        conn.rollback()

        print(
            "\nImport interrupted. "
            "Previously committed records are preserved."
        )

        raise

    finally:

        conn.close()


if __name__ == "__main__":

    main()

