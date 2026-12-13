import requests
import streamlit as st

BASE_URL = "https://pokeapi.co/api/v2/"


@st.cache_data(ttl=86400)
def get_pokemon(pokemon):
    pokemon = str(pokemon).lower().strip().replace(" ", "-")

    response = requests.get(
        f"{BASE_URL}pokemon/{pokemon}",
        timeout=15
    )

    response.raise_for_status()
    return response.json()


def get_pokemon_image(data, shiny=False):
    sprites = data["sprites"]
    artwork = sprites["other"]["official-artwork"]

    key = "front_shiny" if shiny else "front_default"

    return artwork.get(key) or sprites.get(key)


def get_pokemon_types(data):
    return [
        entry["type"]["name"].title()
        for entry in data["types"]
    ]


def get_pokemon_stats(data):
    return {
        entry["stat"]["name"]: entry["base_stat"]
        for entry in data["stats"]
    }


def get_pokemon_abilities(data):
    return [
        entry["ability"]["name"].replace("-", " ").title()
        for entry in data["abilities"]
    ]


@st.cache_data(ttl=86400)
def get_pokemon_list():
    response = requests.get(
        f"{BASE_URL}pokemon-species?limit=10000",
        timeout=30
    )

    response.raise_for_status()

    return [
        entry["name"]
        for entry in response.json()["results"]
    ]


@st.cache_data(ttl=86400)
def get_pokemon_species(pokemon):
    response = requests.get(
        f"{BASE_URL}pokemon-species/{pokemon}",
        timeout=15
    )

    response.raise_for_status()
    return response.json()


@st.cache_data(ttl=86400)
def get_move(move):
    response = requests.get(
        f"{BASE_URL}move/{move}",
        timeout=15
    )

    response.raise_for_status()
    return response.json()
