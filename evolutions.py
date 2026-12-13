
import streamlit as st
import requests

from database import get_evolutions

from pokemon_api import (
    get_pokemon,
    get_pokemon_image
)


def display_evolutions(pokedex_number):

    st.divider()

    st.header("Evolution Information")

    st.caption(
        "Evolution records retrieved from SQLite."
    )

    evolutions = get_evolutions(pokedex_number)

    if not evolutions:

        st.info(
            "This Pokemon has no recorded evolutions."
        )

        return

    previous = [
        e for e in evolutions
        if e["evolved_pokedex_number"]
        == pokedex_number
    ]

    future = [
        e for e in evolutions
        if e["pre_evolution_pokedex_number"]
        == pokedex_number
    ]

    if previous:

        st.subheader("Previous Evolutions")

        display_evolution_cards(
            previous,
            previous=True
        )

    if future:

        st.subheader("Possible Evolutions")

        display_evolution_cards(
            future,
            previous=False
        )


def display_evolution_cards(records, previous):

    grouped = {}

    for record in records:

        number = (
            record["pre_evolution_pokedex_number"]
            if previous
            else record["evolved_pokedex_number"]
        )

        grouped.setdefault(number, []).append(record)

    columns = st.columns(3)

    for i, (number, requirements) in enumerate(
        grouped.items()
    ):

        record = requirements[0]

        name = (
            record["pre_evolution_name"]
            if previous
            else record["evolved_name"]
        )

        with columns[i % 3]:

            with st.container(border=True):

                try:

                    data = get_pokemon(number)

                    image = get_pokemon_image(data)

                    if image:
                        st.image(image, width=180)

                except requests.RequestException:

                    st.caption("Artwork unavailable.")

                st.subheader(name)

                st.caption(
                    f"National Pokedex #{number:04d}"
                )

                for j, requirement in enumerate(
                    requirements, start=1
                ):

                    if len(requirements) > 1:

                        st.write(f"**Method {j}**")

                    st.write(
                        requirement["evolution_method"]
                    )

                    if requirement["required_level"] is not None:

                        st.write(
                            "Required Level: "
                            f"{requirement['required_level']}"
                        )

                    if requirement["required_item"]:

                        st.write(
                            "Required Item: "
                            f"{requirement['required_item']}"
                        )

                    if j < len(requirements):

                        st.divider()
