import streamlit as st
import requests

from database import (
    get_tables,
    get_trainer,
    get_trainers,
    count_owned_pokemon,
    get_owned_pokemon
)

from trainers import trainer_page
from owned_pokemon import add_pokemon_page, my_pokemon_page
from battles import record_battle_page, battle_history_page
from evolutions import display_evolutions

from pokemon_api import (
    get_pokemon,
    get_pokemon_image,
    get_pokemon_types,
    get_pokemon_stats,
    get_pokemon_abilities,
    get_pokemon_list,
    get_pokemon_species
)

st.set_page_config(
    page_title="Pokemon Master Dex",
    page_icon="🔴",
    layout="wide"
)

st.sidebar.title("Pokemon Master Dex")

page = st.sidebar.radio(
    "Navigation",
    [
        "Home",
        "Trainer Profiles",
        "National Pokedex",
        "My Pokemon",
        "Add Pokemon",
        "Record Battle",
        "Battle History"
    ]
)

st.sidebar.divider()

# DATABASE CONNECTION

try:
    tables = get_tables()

    if len(tables) == 9:
        st.sidebar.success("Database Connected")
    else:
        st.sidebar.warning(
            f"{len(tables)} database tables found"
        )

    with st.sidebar.expander("Database Tables"):
        for table in tables:
            st.write(table)

except Exception as error:
    st.sidebar.error(str(error))



# HOME PAGE

if page == "Home":

    st.title("Pokemon Master Dex")
    st.subheader("Your Pokemon. Your Journey.")

    trainers = get_trainers()

    if not trainers:

        st.info(
            "Create a trainer profile to begin your journey."
        )

    else:

        options = {
            t["trainer_id"]: t["username"]
            for t in trainers
        }

        ids = list(options.keys())

        active = st.session_state.get("trainer_id")

        index = ids.index(active) if active in ids else 0

        trainer_id = st.selectbox(
            "Active Trainer",
            ids,
            index=index,
            format_func=lambda x: options[x]
        )

        st.session_state["trainer_id"] = trainer_id

        trainer = get_trainer(trainer_id)

        st.header(f"Welcome, {trainer['username']}!")

        st.caption(
            f"Home Region: {trainer['home_region']} | "
            f"Journey Started: {trainer['start_date']}"
        )

        wins = trainer["battle_wins"] or 0
        losses = trainer["battle_losses"] or 0

        total_battles = wins + losses

        win_rate = (
            wins / total_battles * 100
            if total_battles > 0 else 0
        )

        col1, col2, col3, col4, col5 = st.columns(5)

        col1.metric(
            "Pokemon Owned",
            count_owned_pokemon(trainer_id)
        )

        col2.metric(
            "Badges Earned",
            trainer["badges_earned"] or 0
        )

        col3.metric("Battle Wins", wins)

        col4.metric("Battle Losses", losses)

        col5.metric("Win Rate", f"{win_rate:.1f}%")

        st.divider()

        st.subheader("Recently Added Pokemon")

        pokemon = get_owned_pokemon(trainer_id)

        if not pokemon:

            st.info(
                "You have not registered any Pokemon yet."
            )

        else:

            recent = pokemon[-6:][::-1]

            columns = st.columns(3)

            for i, p in enumerate(recent):

                with columns[i % 3]:

                    with st.container(border=True):

                        try:

                            data = get_pokemon(
                                p["form_name"]
                                or p["pokedex_number"]
                            )

                            image = get_pokemon_image(
                                data,
                                bool(p["is_shiny"])
                            )

                            if image:
                                st.image(image, width=200)

                        except requests.RequestException:
                            st.caption("Artwork unavailable.")

                        name = (
                            p["form_name"]
                            or p["species_name"]
                        ).replace("-", " ").title()

                        if p["is_shiny"]:
                            name = "✨ " + name

                        st.subheader(name)

                        st.write(f"Level: {p['level']}")

                        st.write(f"Nature: {p['nature']}")

                        types = [
                            p["primary_type"],
                            p["secondary_type"]
                        ]

                        st.caption(
                            " / ".join(t for t in types if t)
                        )

        st.divider()

        st.subheader("Trainer Battle Record")

        if total_battles > 0:

            st.progress(win_rate / 100)

            st.write(
                f"{wins} Wins | "
                f"{losses} Losses | "
                f"{total_battles} Total Battles"
            )

        else:

            st.info("No battles recorded yet.")



# NATIONAL POKEDEX

elif page == "National Pokedex":

    st.title("National Pokedex")

    try:
        pokemon_list = get_pokemon_list()

        st.caption(
            f"{len(pokemon_list)} Pokemon species available"
        )

        selected = st.selectbox(
            "Search for a Pokemon",
            pokemon_list,
            format_func=lambda x: x.replace(
                "-", " "
            ).title()
        )

        species = get_pokemon_species(selected)

        forms = [
            entry["pokemon"]["name"]
            for entry in species["varieties"]
        ]

        selected_form = st.selectbox(
            "Pokemon Form",
            forms,
            format_func=lambda x: x.replace(
                "-", " "
            ).title()
        )

        shiny = st.checkbox("Shiny Pokemon")

        data = get_pokemon(selected_form)

        col1, col2 = st.columns([1, 2])

        with col1:

            image = get_pokemon_image(data, shiny)

            if image:
                st.image(image, width=350)
            else:
                st.warning("Artwork unavailable.")

        with col2:

            st.header(
                data["name"].replace("-", " ").title()
            )

            st.write(
                f"National Pokedex #{species['id']:04d}"
            )

            st.write(
                "Type: " +
                " / ".join(get_pokemon_types(data))
            )

            st.write(
                "Abilities: " +
                ", ".join(get_pokemon_abilities(data))
            )

            st.subheader("Base Stats")

            stats = get_pokemon_stats(data)

            for name, value in stats.items():

                st.write(
                    f"{name.replace('-', ' ').title()}: "
                    f"{value}"
                )

                st.progress(min(value / 255, 1.0))

            st.metric("Base Stat Total", sum(stats.values()))

        st.divider()

        with st.expander("Available Moves"):

            moves = sorted([
                entry["move"]["name"]
                .replace("-", " ").title()
                for entry in data["moves"]
            ])

            st.write(", ".join(moves))

        display_evolutions(species["id"])

    except requests.RequestException as error:
        st.error(f"Unable to retrieve Pokemon: {error}")


# TRAINER PROFILES

elif page == "Trainer Profiles":

    trainer_page()


# ADD POKEMON

elif page == "Add Pokemon":

    add_pokemon_page()


# MY POKEMON

elif page == "My Pokemon":

    my_pokemon_page()


# RECORD BATTLE

elif page == "Record Battle":

    record_battle_page()


# BATTLE HISTORY

elif page == "Battle History":

    battle_history_page()
