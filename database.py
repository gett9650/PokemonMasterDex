
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "PokemonMasterDex.db"


def get_connection():
    if not DB_PATH.exists():
        raise FileNotFoundError(
            f"Database not found: {DB_PATH}"
        )

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")

    return conn


def get_tables():
    conn = get_connection()

    try:
        tables = conn.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
            AND name NOT LIKE 'sqlite_%'
            ORDER BY name
        """).fetchall()

        return [table["name"] for table in tables]

    finally:
        conn.close()


# CREATE TRAINER

def create_trainer(username, home_region, start_date):
    conn = get_connection()

    try:
        cursor = conn.execute("""
            INSERT INTO TRAINERS (
                username,
                home_region,
                start_date,
                badges_earned,
                battle_wins,
                battle_losses
            )
            VALUES (?, ?, ?, 0, 0, 0)
        """, (username, home_region, str(start_date)))

        conn.commit()

        return cursor.lastrowid

    finally:
        conn.close()


# RETRIEVE ALL TRAINERS

def get_trainers():
    conn = get_connection()

    try:
        return conn.execute("""
            SELECT *
            FROM TRAINERS
            ORDER BY username
        """).fetchall()

    finally:
        conn.close()


# RETRIEVE INDIVIDUAL TRAINER

def get_trainer(trainer_id):
    conn = get_connection()

    try:
        return conn.execute("""
            SELECT *
            FROM TRAINERS
            WHERE trainer_id = ?
        """, (trainer_id,)).fetchone()

    finally:
        conn.close()


# UPDATE TRAINER

def update_trainer(trainer_id, username,
                   home_region, badges_earned):
    conn = get_connection()

    try:
        conn.execute("""
            UPDATE TRAINERS
            SET username = ?,
                home_region = ?,
                badges_earned = ?
            WHERE trainer_id = ?
        """, (
            username,
            home_region,
            badges_earned,
            trainer_id
        ))

        conn.commit()

    finally:
        conn.close()


# COUNT OWNED POKEMON

def count_owned_pokemon(trainer_id):
    conn = get_connection()

    try:
        result = conn.execute("""
            SELECT COUNT(*)
            FROM OWNED_POKEMON
            WHERE trainer_id = ?
        """, (trainer_id,)).fetchone()

        return result[0]

    finally:
        conn.close()



# REGISTER OWNED POKEMON

def register_pokemon(
    trainer_id, species, data, form_type,
    level, nature, gender, shiny,
    stats, badges, moves, evolution_stage
):
    conn = get_connection()

    try:
        pokedex_number = species["id"]

        types = [
            t["type"]["name"].title()
            for t in data["types"]
        ]

        primary_type = types[0]
        secondary_type = types[1] if len(types) > 1 else None

        abilities = ", ".join(
            a["ability"]["name"].replace("-", " ").title()
            for a in data["abilities"]
        )

        region = species["generation"]["name"]

        regions = {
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

        origin_region = regions.get(region, "Unknown")

        # Insert species reference information

        default_name = next(
            v["pokemon"]["name"]
            for v in species["varieties"]
            if v["is_default"]
        )

        from pokemon_api import get_pokemon

        base_data = get_pokemon(default_name)

        base_types = [
            t["type"]["name"].title()
            for t in base_data["types"]
        ]

        base_abilities = ", ".join(
            a["ability"]["name"].replace("-", " ").title()
            for a in base_data["abilities"]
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
            pokedex_number,
            species["name"].replace("-", " ").title(),
            base_types[0],
            base_types[1] if len(base_types) > 1 else None,
            base_abilities,
            evolution_stage,
            origin_region
        ))

        # Find or create Pokemon form

        form = conn.execute("""
            SELECT form_id
            FROM POKEMON_FORMS
            WHERE pokedex_number = ?
            AND form_name = ?
        """, (
            pokedex_number,
            data["name"]
        )).fetchone()

        if form:
            form_id = form["form_id"]

        else:
            cursor = conn.execute("""
                INSERT INTO POKEMON_FORMS (
                    pokedex_number,
                    form_name,
                    form_type,
                    primary_type,
                    secondary_type
                )
                VALUES (?, ?, ?, ?, ?)
            """, (
                pokedex_number,
                data["name"],
                form_type,
                primary_type,
                secondary_type
            ))

            form_id = cursor.lastrowid

        # Insert individually owned Pokemon

        cursor = conn.execute("""
            INSERT INTO OWNED_POKEMON (
                pokedex_number,
                trainer_id,
                form_id,
                level,
                nature,
                gender,
                is_shiny,
                hp,
                attack,
                defense,
                special_attack,
                special_defense,
                speed,
                badges_earned
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            pokedex_number,
            trainer_id,
            form_id,
            level,
            nature,
            gender,
            int(shiny),
            stats["hp"],
            stats["attack"],
            stats["defense"],
            stats["special-attack"],
            stats["special-defense"],
            stats["speed"],
            badges
        ))

        pokemon_id = cursor.lastrowid

        # Insert moves and assign move slots

        for slot, move in enumerate(moves, start=1):

            move_id = move["id"]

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
                move_id,
                move["name"].replace("-", " ").title(),
                move["type"]["name"].title(),
                move["power"],
                move["accuracy"],
                move["damage_class"]["name"].title()
            ))

            conn.execute("""
                INSERT INTO POKEMON_MOVES (
                    pokemon_id,
                    move_slot,
                    move_id
                )
                VALUES (?, ?, ?)
            """, (
                pokemon_id,
                slot,
                move_id
            ))

        conn.commit()

        return pokemon_id

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


# RETRIEVE OWNED POKEMON

def get_owned_pokemon(trainer_id):
    conn = get_connection()

    try:
        return conn.execute("""
            SELECT
                op.*,
                ps.species_name,
                pf.form_name,
                pf.form_type,
                pf.primary_type,
                pf.secondary_type
            FROM OWNED_POKEMON op
            JOIN POKEMON_SPECIES ps
                ON op.pokedex_number = ps.pokedex_number
            LEFT JOIN POKEMON_FORMS pf
                ON op.form_id = pf.form_id
            WHERE op.trainer_id = ?
            ORDER BY op.pokemon_id
        """, (trainer_id,)).fetchall()

    finally:
        conn.close()


# RETRIEVE INDIVIDUAL POKEMON MOVESET

def get_owned_moves(pokemon_id):
    conn = get_connection()

    try:
        return conn.execute("""
            SELECT
                pm.move_slot,
                m.*
            FROM POKEMON_MOVES pm
            JOIN MOVES m
                ON pm.move_id = m.move_id
            WHERE pm.pokemon_id = ?
            ORDER BY pm.move_slot
        """, (pokemon_id,)).fetchall()

    finally:
        conn.close()



# RECORD BATTLE

def record_battle(
    trainer1_id,
    trainer2_id,
    winner_id,
    battle_date,
    trainer1_pokemon,
    trainer2_pokemon
):

    if trainer1_id == trainer2_id:
        raise ValueError("Trainers must be different.")

    if winner_id not in [trainer1_id, trainer2_id]:
        raise ValueError("Invalid winning trainer.")

    loser_id = (
        trainer2_id
        if winner_id == trainer1_id
        else trainer1_id
    )

    conn = get_connection()

    try:

        # Validate participating Pokemon

        for trainer_id, team in [
            (trainer1_id, trainer1_pokemon),
            (trainer2_id, trainer2_pokemon)
        ]:

            if not 1 <= len(team) <= 6:
                raise ValueError(
                    "Each trainer must select 1-6 Pokemon."
                )

            if len(set(team)) != len(team):
                raise ValueError("Duplicate Pokemon selected.")

            for pokemon_id in team:

                owned = conn.execute("""
                    SELECT pokemon_id
                    FROM OWNED_POKEMON
                    WHERE pokemon_id = ?
                    AND trainer_id = ?
                """, (
                    pokemon_id,
                    trainer_id
                )).fetchone()

                if not owned:
                    raise ValueError(
                        "Pokemon does not belong to trainer."
                    )

        # Create battle record

        cursor = conn.execute("""
            INSERT INTO BATTLES (
                trainer1_id,
                trainer2_id,
                winner_id,
                loser_id,
                battle_date
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            trainer1_id,
            trainer2_id,
            winner_id,
            loser_id,
            str(battle_date)
        ))

        battle_id = cursor.lastrowid

        # Record participating Pokemon

        for pokemon_id in (
            trainer1_pokemon + trainer2_pokemon
        ):

            conn.execute("""
                INSERT INTO BATTLE_POKEMON (
                    battle_id,
                    pokemon_id
                )
                VALUES (?, ?)
            """, (
                battle_id,
                pokemon_id
            ))

        # Update winning trainer

        conn.execute("""
            UPDATE TRAINERS
            SET battle_wins = COALESCE(battle_wins, 0) + 1
            WHERE trainer_id = ?
        """, (winner_id,))

        # Update losing trainer

        conn.execute("""
            UPDATE TRAINERS
            SET battle_losses = COALESCE(battle_losses, 0) + 1
            WHERE trainer_id = ?
        """, (loser_id,))

        conn.commit()

        return battle_id

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


# RETRIEVE BATTLE HISTORY

def get_battles():

    conn = get_connection()

    try:

        return conn.execute("""
            SELECT
                b.*,
                t1.username AS trainer1_name,
                t2.username AS trainer2_name,
                w.username AS winner_name,
                l.username AS loser_name

            FROM BATTLES b

            JOIN TRAINERS t1
                ON b.trainer1_id = t1.trainer_id

            JOIN TRAINERS t2
                ON b.trainer2_id = t2.trainer_id

            JOIN TRAINERS w
                ON b.winner_id = w.trainer_id

            JOIN TRAINERS l
                ON b.loser_id = l.trainer_id

            ORDER BY
                b.battle_date DESC,
                b.battle_id DESC
        """).fetchall()

    finally:
        conn.close()


# RETRIEVE POKEMON USED IN BATTLE

def get_battle_pokemon(battle_id):

    conn = get_connection()

    try:

        return conn.execute("""
            SELECT
                op.*,
                ps.species_name,
                pf.form_name,
                t.username

            FROM BATTLE_POKEMON bp

            JOIN OWNED_POKEMON op
                ON bp.pokemon_id = op.pokemon_id

            JOIN POKEMON_SPECIES ps
                ON op.pokedex_number = ps.pokedex_number

            LEFT JOIN POKEMON_FORMS pf
                ON op.form_id = pf.form_id

            JOIN TRAINERS t
                ON op.trainer_id = t.trainer_id

            WHERE bp.battle_id = ?

            ORDER BY op.trainer_id, op.pokemon_id
        """, (battle_id,)).fetchall()

    finally:
        conn.close()


# RETRIEVE POKEMON EVOLUTIONS

def get_evolutions(pokedex_number):

    conn = get_connection()

    try:

        return conn.execute("""
            SELECT
                e.*,
                p1.species_name AS pre_evolution_name,
                p2.species_name AS evolved_name

            FROM EVOLUTIONS e

            JOIN POKEMON_SPECIES p1
                ON e.pre_evolution_pokedex_number
                = p1.pokedex_number

            JOIN POKEMON_SPECIES p2
                ON e.evolved_pokedex_number
                = p2.pokedex_number

            WHERE e.pre_evolution_pokedex_number = ?
               OR e.evolved_pokedex_number = ?

            ORDER BY e.evolved_pokedex_number

        """, (
            pokedex_number,
            pokedex_number
        )).fetchall()

    finally:

        conn.close()