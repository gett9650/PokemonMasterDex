
import streamlit as st
import sqlite3
import requests

from datetime import date

from database import (
    get_trainers,
    get_owned_pokemon,
    record_battle,
    get_battles,
    get_battle_pokemon
)

from pokemon_api import (
    get_pokemon,
    get_pokemon_image
)


def pokemon_name(p):

    name = (
        p["form_name"] or p["species_name"]
    ).replace("-", " ").title()

    if p["is_shiny"]:
        name = "✨ " + name

    return name


def display_team(team):

    if not team:
        st.caption("No Pokemon selected.")
        return

    columns = st.columns(3)

    for i, p in enumerate(team):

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
                        st.image(image, width=130)

                except requests.RequestException:
                    st.caption("Artwork unavailable.")

                st.write(pokemon_name(p))
                st.caption(f"Level {p['level']}")


# RECORD BATTLE PAGE

def record_battle_page():

    st.title("Record Battle")

    st.caption(
        "Select two trainers and their battle teams."
    )

    trainers = get_trainers()

    if len(trainers) < 2:

        st.warning(
            "At least two registered trainers are required."
        )

        return

    options = {
        t["trainer_id"]: t["username"]
        for t in trainers
    }

    trainer_ids = list(options.keys())

    battle_date = st.date_input(
        "Battle Date",
        value=date.today()
    )

    col1, col2 = st.columns(2)

    with col1:

        st.header("Trainer One")

        trainer1_id = st.selectbox(
            "Select Trainer One",
            trainer_ids,
            format_func=lambda x: options[x]
        )

        pokemon1 = get_owned_pokemon(trainer1_id)

        team1_options = {
            p["pokemon_id"]:
            f"{pokemon_name(p)} - "
            f"Lv. {p['level']} - "
            f"ID {p['pokemon_id']}"
            for p in pokemon1
        }

        team1 = st.multiselect(
            "Select Battle Pokemon",
            list(team1_options.keys()),
            format_func=lambda x: team1_options[x],
            max_selections=6,
            key=f"team1_{trainer1_id}"
        )

        st.caption(f"{len(team1)} / 6 Pokemon")

        display_team([
            p for p in pokemon1
            if p["pokemon_id"] in team1
        ])

    with col2:

        st.header("Trainer Two")

        trainer2_id = st.selectbox(
            "Select Trainer Two",
            [
                t for t in trainer_ids
                if t != trainer1_id
            ],
            format_func=lambda x: options[x]
        )

        pokemon2 = get_owned_pokemon(trainer2_id)

        team2_options = {
            p["pokemon_id"]:
            f"{pokemon_name(p)} - "
            f"Lv. {p['level']} - "
            f"ID {p['pokemon_id']}"
            for p in pokemon2
        }

        team2 = st.multiselect(
            "Select Battle Pokemon",
            list(team2_options.keys()),
            format_func=lambda x: team2_options[x],
            max_selections=6,
            key=f"team2_{trainer2_id}"
        )

        st.caption(f"{len(team2)} / 6 Pokemon")

        display_team([
            p for p in pokemon2
            if p["pokemon_id"] in team2
        ])

    st.divider()

    st.subheader("Battle Outcome")

    winner_id = st.radio(
        "Winning Trainer",
        [trainer1_id, trainer2_id],
        format_func=lambda x: options[x],
        horizontal=True
    )

    loser_id = (
        trainer2_id
        if winner_id == trainer1_id
        else trainer1_id
    )

    col1, col2 = st.columns(2)

    col1.success(f"Winner: {options[winner_id]}")
    col2.error(f"Loser: {options[loser_id]}")

    if st.button(
        "Save Battle",
        type="primary",
        use_container_width=True
    ):

        try:

            battle_id = record_battle(
                trainer1_id,
                trainer2_id,
                winner_id,
                battle_date,
                team1,
                team2
            )

            st.success(
                f"Battle #{battle_id} successfully recorded!"
            )

            st.balloons()

        except (sqlite3.Error, ValueError) as error:

            st.error(str(error))


# BATTLE HISTORY PAGE

def battle_history_page():

    st.title("Battle History")

    battles = get_battles()

    st.metric("Total Recorded Battles", len(battles))

    if not battles:

        st.info("No battles have been recorded.")

        return

    trainers = get_trainers()

    trainer_options = {
        t["trainer_id"]: t["username"]
        for t in trainers
    }

    selected = st.selectbox(
        "Filter by Trainer",
        [0] + list(trainer_options.keys()),
        format_func=lambda x:
        "All Trainers" if x == 0
        else trainer_options[x]
    )

    if selected != 0:

        battles = [
            b for b in battles
            if selected in [
                b["trainer1_id"],
                b["trainer2_id"]
            ]
        ]

        trainer = next(
            t for t in trainers
            if t["trainer_id"] == selected
        )

        wins = trainer["battle_wins"] or 0
        losses = trainer["battle_losses"] or 0

        total = wins + losses

        win_rate = (
            wins / total * 100
            if total > 0 else 0
        )

        col1, col2, col3 = st.columns(3)

        col1.metric("Wins", wins)
        col2.metric("Losses", losses)
        col3.metric("Win Rate", f"{win_rate:.1f}%")

    st.divider()

    if not battles:

        st.info("No matching battles.")

        return

    for battle in battles:

        with st.container(border=True):

            st.caption(
                f"Battle #{battle['battle_id']} | "
                f"{battle['battle_date']}"
            )

            st.subheader(
                f"{battle['trainer1_name']} VS "
                f"{battle['trainer2_name']}"
            )

            col1, col2 = st.columns(2)

            col1.success(
                f"Winner: {battle['winner_name']}"
            )

            col2.error(
                f"Loser: {battle['loser_name']}"
            )

            with st.expander("View Battle Teams"):

                pokemon = get_battle_pokemon(
                    battle["battle_id"]
                )

                team1 = [
                    p for p in pokemon
                    if p["trainer_id"]
                    == battle["trainer1_id"]
                ]

                team2 = [
                    p for p in pokemon
                    if p["trainer_id"]
                    == battle["trainer2_id"]
                ]

                left, right = st.columns(2)

                with left:

                    st.subheader(
                        battle["trainer1_name"]
                    )

                    display_team(team1)

                with right:

                    st.subheader(
                        battle["trainer2_name"]
                    )

                    display_team(team2)
