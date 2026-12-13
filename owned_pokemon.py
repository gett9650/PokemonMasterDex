
import streamlit as st
import requests
import sqlite3
import plotly.graph_objects as go

from database import (
    get_trainers,
    register_pokemon,
    get_owned_pokemon,
    get_owned_moves
)

from pokemon_api import (
    get_pokemon,
    get_pokemon_list,
    get_pokemon_species,
    get_pokemon_image,
    get_pokemon_types,
    get_pokemon_stats,
    get_move
)

NATURES = [
    "Hardy", "Lonely", "Brave", "Adamant", "Naughty",
    "Bold", "Docile", "Relaxed", "Impish", "Lax",
    "Timid", "Hasty", "Serious", "Jolly", "Naive",
    "Modest", "Mild", "Quiet", "Bashful", "Rash",
    "Calm", "Gentle", "Sassy", "Careful", "Quirky"
]

STAT_NAMES = {
    "hp": "HP",
    "attack": "Attack",
    "defense": "Defense",
    "special-attack": "Special Attack",
    "special-defense": "Special Defense",
    "speed": "Speed"
}


def display_name(name):
    return name.replace("-", " ").title()


def select_trainer(key):

    trainers = get_trainers()

    if not trainers:
        st.warning("Create a trainer profile first.")
        return None

    options = {
        t["trainer_id"]: t["username"]
        for t in trainers
    }

    ids = list(options.keys())

    active = st.session_state.get("trainer_id")

    index = ids.index(active) if active in ids else 0

    return st.selectbox(
        "Select Trainer",
        ids,
        index=index,
        format_func=lambda x: f"{options[x]} (ID: {x})",
        key=key
    )


@st.cache_data(ttl=86400)
def get_evolution_stage(chain_url, species_name):

    response = requests.get(chain_url, timeout=15)
    response.raise_for_status()

    def find_stage(node, stage):

        if node["species"]["name"] == species_name:
            return stage

        for child in node["evolves_to"]:
            result = find_stage(child, stage + 1)

            if result is not None:
                return result

        return None

    return find_stage(response.json()["chain"], 1)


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


# ADD POKEMON PAGE

def add_pokemon_page():

    st.title("Add Pokemon")
    st.caption("Register a Pokemon to your collection.")

    trainer_id = select_trainer("add_trainer")

    if trainer_id is None:
        return

    try:
        pokemon_list = get_pokemon_list()

        selected = st.selectbox(
            "Search Pokemon",
            pokemon_list,
            format_func=display_name
        )

        species = get_pokemon_species(selected)

        varieties = {
            entry["pokemon"]["name"]: entry["is_default"]
            for entry in species["varieties"]
        }

        selected_form = st.selectbox(
            "Pokemon Form",
            list(varieties.keys()),
            format_func=display_name
        )

        data = get_pokemon(selected_form)

        form_type = classify_form(
            selected_form,
            varieties[selected_form]
        )

        shiny = st.checkbox("Shiny Pokemon")

        col1, col2 = st.columns([1, 2])

        with col1:

            image = get_pokemon_image(data, shiny)

            if image:
                st.image(image, width=320)
            else:
                st.warning("Artwork unavailable.")

            st.subheader(display_name(selected_form))

            st.caption(
                f"National Pokedex #{species['id']:04d}"
            )

            st.write(
                " / ".join(get_pokemon_types(data))
            )

            st.write(f"Form: {form_type}")

        with col2:

            level = st.number_input(
                "Level",
                min_value=1,
                max_value=100,
                value=50
            )

            nature = st.selectbox("Nature", NATURES)

            gender = st.selectbox(
                "Gender",
                ["Male", "Female", "Genderless"]
            )

            badges = st.number_input(
                "Badges Earned",
                min_value=0,
                value=0
            )

        st.divider()

        st.subheader("Individual Stats")

        st.caption(
            "Enter the actual stats of your Pokemon. "
            "The initial values are species base stats, "
            "not calculated level-based stats."
        )

        base_stats = get_pokemon_stats(data)

        stat_columns = st.columns(3)

        stats = {}

        for i, (stat, label) in enumerate(
            STAT_NAMES.items()
        ):
            with stat_columns[i % 3]:

                stats[stat] = st.number_input(
                    label,
                    min_value=1,
                    max_value=9999,
                    value=max(1, base_stats[stat]),
                    key=f"stat_{selected_form}_{stat}"
                )

        st.divider()

        st.subheader("Moveset")

        available_moves = sorted({
            entry["move"]["name"]
            for entry in data["moves"]
        })

        selected_moves = st.multiselect(
            "Select up to four moves",
            available_moves,
            format_func=display_name,
            max_selections=4,
            key=f"moves_{selected_form}"
        )

        if selected_moves:

            move_columns = st.columns(2)

            for i, move_name in enumerate(selected_moves):

                move = get_move(move_name)

                with move_columns[i % 2]:

                    with st.container(border=True):

                        st.subheader(
                            display_name(move_name)
                        )

                        st.write(
                            f"Type: "
                            f"{move['type']['name'].title()}"
                        )

                        st.write(
                            f"Category: "
                            f"{move['damage_class']['name'].title()}"
                        )

                        power = move["power"]
                        accuracy = move["accuracy"]

                        st.write(
                            f"Power: "
                            f"{power if power is not None else 'N/A'}"
                        )

                        st.write(
                            f"Accuracy: "
                            f"{accuracy if accuracy is not None else 'N/A'}"
                        )

        st.divider()

        if st.button(
            "Save Pokemon to Collection",
            type="primary",
            use_container_width=True
        ):

            move_data = [
                get_move(name)
                for name in selected_moves
            ]

            stage = get_evolution_stage(
                species["evolution_chain"]["url"],
                species["name"]
            )

            pokemon_id = register_pokemon(
                trainer_id,
                species,
                data,
                form_type,
                level,
                nature,
                gender,
                shiny,
                stats,
                badges,
                move_data,
                stage
            )

            st.success(
                f"{display_name(selected_form)} "
                f"was added to your collection! "
                f"Pokemon ID: {pokemon_id}"
            )

            st.balloons()

    except requests.RequestException as error:
        st.error(f"Pokemon API error: {error}")

    except sqlite3.Error as error:
        st.error(f"Database error: {error}")


# MY POKEMON PAGE

def my_pokemon_page():

    st.title("My Pokemon")

    trainer_id = select_trainer("collection_trainer")

    if trainer_id is None:
        return

    pokemon = get_owned_pokemon(trainer_id)

    st.metric("Pokemon Owned", len(pokemon))

    if not pokemon:
        st.info("Your collection is empty.")
        return

    search = st.text_input("Search your collection")

    filtered = [
        p for p in pokemon
        if search.lower() in p["species_name"].lower()
    ]

    st.divider()

    columns = st.columns(3)

    for i, p in enumerate(filtered):

        with columns[i % 3]:

            with st.container(border=True):

                try:
                    data = get_pokemon(
                        p["form_name"] or p["pokedex_number"]
                    )

                    image = get_pokemon_image(
                        data,
                        bool(p["is_shiny"])
                    )

                    if image:
                        st.image(image, width=180)

                except requests.RequestException:
                    st.caption("Artwork unavailable.")

                name = display_name(
                    p["form_name"] or p["species_name"]
                )

                if p["is_shiny"]:
                    name = "✨ " + name

                st.subheader(name)

                st.write(f"Level: {p['level']}")
                st.write(f"Nature: {p['nature']}")

                types = [
                    p["primary_type"],
                    p["secondary_type"]
                ]

                st.write(
                    " / ".join(t for t in types if t)
                )

                st.caption(
                    f"Pokemon ID: {p['pokemon_id']}"
                )

    st.divider()

    st.subheader("Individual Pokemon Profile")

    options = {
        p["pokemon_id"]:
        f"{p['species_name']} - "
        f"Lv. {p['level']} - "
        f"ID {p['pokemon_id']}"
        for p in pokemon
    }

    selected_id = st.selectbox(
        "View Pokemon Details",
        list(options.keys()),
        format_func=lambda x: options[x]
    )

    p = next(
        p for p in pokemon
        if p["pokemon_id"] == selected_id
    )

    col1, col2 = st.columns([1, 2])

    with col1:

        try:
            data = get_pokemon(
                p["form_name"] or p["pokedex_number"]
            )

            image = get_pokemon_image(
                data,
                bool(p["is_shiny"])
            )

            if image:
                st.image(image, width=320)

        except requests.RequestException:
            st.caption("Artwork unavailable.")

        st.header(
            display_name(
                p["form_name"] or p["species_name"]
            )
        )

        st.write(f"Level: {p['level']}")
        st.write(f"Nature: {p['nature']}")
        st.write(f"Gender: {p['gender']}")
        st.write(f"Badges: {p['badges_earned']}")
        st.write(f"Shiny: {'Yes' if p['is_shiny'] else 'No'}")

    with col2:

        labels = [
            "HP", "Attack", "Defense",
            "Sp. Attack", "Sp. Defense", "Speed"
        ]

        values = [
            p["hp"],
            p["attack"],
            p["defense"],
            p["special_attack"],
            p["special_defense"],
            p["speed"]
        ]

        fig = go.Figure()

        fig.add_trace(go.Scatterpolar(
            r=values + [values[0]],
            theta=labels + [labels[0]],
            fill="toself",
            line_color="#E3350D",
            name="Stats"
        ))

        fig.update_layout(
            template="plotly_dark",
            polar=dict(
                radialaxis=dict(
                    visible=True,
                    range=[0, max(100, max(values) * 1.1)]
                )
            ),
            showlegend=False,
            height=400,
            margin=dict(l=40, r=40, t=40, b=40)
        )

        st.plotly_chart(
            fig,
            use_container_width=True
        )

    st.subheader("Individual Stats")

    stat_columns = st.columns(3)

    for i, (label, value) in enumerate(
        zip(labels, values)
    ):
        stat_columns[i % 3].metric(label, value)

    st.divider()

    st.subheader("Moveset")

    moves = get_owned_moves(selected_id)

    if not moves:
        st.info("No moves assigned.")

    else:

        move_columns = st.columns(2)

        for i, move in enumerate(moves):

            with move_columns[i % 2]:

                with st.container(border=True):

                    st.subheader(move["move_name"])

                    st.caption(
                        f"Move Slot {move['move_slot']}"
                    )

                    st.write(
                        f"Type: {move['move_type']}"
                    )

                    st.write(
                        f"Category: {move['move_category']}"
                    )

                    power = move["power"]
                    accuracy = move["accuracy"]

                    st.write(
                        f"Power: "
                        f"{power if power is not None else 'N/A'}"
                    )

                    st.write(
                        f"Accuracy: "
                        f"{accuracy if accuracy is not None else 'N/A'}"
                    )
