
import streamlit as st
import sqlite3
from datetime import date

from database import (
    create_trainer,
    get_trainers,
    get_trainer,
    update_trainer,
    count_owned_pokemon
)

REGIONS = [
    "Kanto",
    "Johto",
    "Hoenn",
    "Sinnoh",
    "Unova",
    "Kalos",
    "Alola",
    "Galar",
    "Hisui",
    "Paldea"
]


def trainer_page():

    st.title("Trainer Profiles")

    create_tab, view_tab = st.tabs([
        "Create Trainer",
        "View Trainers"
    ])

    # CREATE TRAINER

    with create_tab:

        st.subheader("Begin Your Pokemon Journey")

        with st.form("create_trainer_form"):

            username = st.text_input("Trainer Username")

            region = st.selectbox(
                "Home Region",
                REGIONS
            )

            start_date = st.date_input(
                "Journey Start Date",
                value=date.today()
            )

            submitted = st.form_submit_button(
                "Create Trainer"
            )

            if submitted:

                if not username.strip():
                    st.error("Please enter a username.")

                else:
                    try:
                        trainer_id = create_trainer(
                            username.strip(),
                            region,
                            start_date
                        )

                        st.session_state["trainer_id"] = (
                            trainer_id
                        )

                        st.success(
                            f"Trainer {username} created!"
                        )

                    except sqlite3.Error as error:
                        st.error(str(error))

    # VIEW TRAINERS

    with view_tab:

        trainers = get_trainers()

        if not trainers:
            st.info("No trainers have been registered.")
            return

        trainer_options = {
            trainer["trainer_id"]: trainer["username"]
            for trainer in trainers
        }

        selected_id = st.selectbox(
            "Select Trainer",
            list(trainer_options.keys()),
            format_func=lambda x: trainer_options[x]
        )

        trainer = get_trainer(selected_id)

        st.header(trainer["username"])

        st.write(
            f"Home Region: {trainer['home_region']}"
        )

        st.write(
            f"Journey Started: {trainer['start_date']}"
        )

        col1, col2, col3, col4 = st.columns(4)

        col1.metric(
            "Pokemon Owned",
            count_owned_pokemon(selected_id)
        )

        col2.metric(
            "Badges Earned",
            trainer["badges_earned"]
        )

        col3.metric(
            "Battle Wins",
            trainer["battle_wins"]
        )

        col4.metric(
            "Battle Losses",
            trainer["battle_losses"]
        )

        if st.button("Set as Active Trainer"):
            st.session_state["trainer_id"] = selected_id
            st.success("Active trainer updated.")

        st.divider()

        with st.expander("Edit Trainer Profile"):

            with st.form("edit_trainer_form"):

                new_name = st.text_input(
                    "Username",
                    value=trainer["username"]
                )

                current_region = trainer["home_region"]

                region_index = (
                    REGIONS.index(current_region)
                    if current_region in REGIONS
                    else 0
                )

                new_region = st.selectbox(
                    "Home Region",
                    REGIONS,
                    index=region_index
                )

                badges = st.number_input(
                    "Badges Earned",
                    min_value=0,
                    value=int(trainer["badges_earned"] or 0)
                )

                if st.form_submit_button("Save Changes"):

                    if not new_name.strip():
                        st.error("Username cannot be empty.")

                    else:
                        try:
                            update_trainer(
                                selected_id,
                                new_name.strip(),
                                new_region,
                                badges
                            )

                            st.rerun()

                        except sqlite3.Error as error:
                            st.error(str(error))
