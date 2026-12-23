import unittest

from game.engine import MafiaEngine
from game.roles import build_role_deck, detective_result
from game.state import Phase, Player, Room
from game.voting import public_vote_payload


def room_with_roles(roles):
    room = Room(code="TEST")
    for i, role in enumerate(roles):
        faction = {
            "godfather": "Mafia",
            "mafia": "Mafia",
            "original_vampire": "Vampire",
            "vampire": "Vampire",
            "jester": "Independent",
        }.get(role, "Town")
        room.players[str(i)] = Player(id=str(i), name=f"P{i}", sid=None, host=i == 0, role=role, faction=faction)
    room.night = 1
    room.phase = Phase.MAFIA_PHASE
    return room


class GameLogicTests(unittest.TestCase):
    def setUp(self):
        self.engine = MafiaEngine({})

    def test_role_assignment_fills_citizens(self):
        deck = build_role_deck(12)
        self.assertEqual(len(deck), 12)
        self.assertEqual(deck.count("godfather"), 1)
        self.assertEqual(deck.count("mafia"), 1)
        self.assertEqual(deck.count("doctor"), 2)
        self.assertEqual(deck.count("citizen"), 3)

    def test_godfather_false_identity(self):
        self.assertEqual(detective_result("godfather"), "Not Mafia")
        self.assertEqual(detective_result("mafia"), "Mafia")

    def test_blackout_and_mirror_investigation(self):
        self.assertEqual(detective_result("mafia", blackout=True), "No reliable result")
        self.assertEqual(detective_result("mafia", mirror=True), "Not Mafia")
        self.assertEqual(detective_result("doctor", mirror=True), "Mafia")

    def test_mafia_shared_kill_once(self):
        room = room_with_roles(["godfather", "mafia", "doctor", "detective", "tracker", "silencer", "citizen", "citizen", "original_vampire"])
        self.engine.submit_action(room, "0", "mafia_kill", "3")
        self.engine.submit_action(room, "1", "mafia_kill", "3")
        result = self.engine.resolve_night(room)
        self.assertEqual(result["deaths"], ["3"])
        self.assertFalse(room.players["3"].alive)

    def test_doctor_protection_blocks_mafia(self):
        room = room_with_roles(["godfather", "mafia", "doctor", "detective", "tracker", "silencer", "citizen", "citizen", "original_vampire"])
        self.engine.submit_action(room, "0", "mafia_kill", "3")
        self.engine.submit_action(room, "2", "protect", "3")
        result = self.engine.resolve_night(room)
        self.assertEqual(result["deaths"], [])
        self.assertTrue(room.players["3"].alive)

    def test_doctor_self_save_and_consecutive_restriction(self):
        room = room_with_roles(["godfather", "mafia", "doctor", "detective", "tracker", "silencer", "citizen", "citizen", "original_vampire"])
        self.engine.submit_action(room, "2", "protect", "2")
        self.assertTrue(room.players["2"].self_save_used)
        with self.assertRaises(ValueError):
            self.engine.submit_action(room, "2", "protect", "2")
        with self.assertRaises(ValueError):
            self.engine.submit_action(room, "2", "protect", "2")

    def test_fog_blocks_tracker_only(self):
        room = room_with_roles(["godfather", "mafia", "doctor", "detective", "tracker", "silencer", "citizen", "citizen", "original_vampire"])
        room.active_events.add("fog")
        self.engine.submit_action(room, "3", "investigate", "1")
        self.engine.submit_action(room, "4", "track", "0")
        self.engine.submit_action(room, "0", "mafia_kill", "6")
        self.engine.resolve_night(room)
        self.assertTrue(any("Investigation Result: P1 = Mafia" in e for e in room.players["3"].journal))
        self.assertTrue(any("No useful tracking information" in e for e in room.players["4"].journal))

    def test_safe_night_blocks_mafia(self):
        room = room_with_roles(["godfather", "mafia", "doctor", "detective", "tracker", "silencer", "citizen", "citizen", "original_vampire"])
        room.actions.setdefault("event", {})["safe_target"] = "3"
        self.engine.submit_action(room, "0", "mafia_kill", "3")
        result = self.engine.resolve_night(room)
        self.assertEqual(result["deaths"], [])

    def test_poison_death_next_night_and_doctor_cure(self):
        room = room_with_roles(["godfather", "mafia", "doctor", "detective", "tracker", "silencer", "citizen", "citizen", "original_vampire"])
        room.players["3"].poisoned_at_night = 1
        room.night = 2
        result = self.engine.resolve_night(room)
        self.assertIn("3", result["deaths"])
        room = room_with_roles(["godfather", "mafia", "doctor", "detective", "tracker", "silencer", "citizen", "citizen", "original_vampire"])
        room.players["3"].poisoned_at_night = 1
        room.night = 2
        self.engine.submit_action(room, "2", "protect", "3")
        result = self.engine.resolve_night(room)
        self.assertNotIn("3", result["deaths"])
        self.assertIsNone(room.players["3"].poisoned_at_night)

    def test_vampire_shared_single_conversion_and_death_conflict(self):
        room = room_with_roles(["godfather", "mafia", "doctor", "detective", "tracker", "silencer", "citizen", "vampire", "original_vampire"])
        self.engine.submit_action(room, "7", "convert", "6")
        self.engine.submit_action(room, "8", "convert", "6")
        result = self.engine.resolve_night(room)
        self.assertEqual(result["conversions"], ["6"])
        self.assertEqual(room.players["6"].faction, "Vampire")

        room = room_with_roles(["godfather", "mafia", "doctor", "detective", "tracker", "silencer", "citizen", "vampire", "original_vampire"])
        self.engine.submit_action(room, "0", "mafia_kill", "6")
        self.engine.submit_action(room, "8", "convert", "6")
        result = self.engine.resolve_night(room)
        self.assertIn("6", result["deaths"])
        self.assertEqual(room.players["6"].faction, "Town")

    def test_vampire_death_does_not_end_faction_if_original_dead(self):
        room = room_with_roles(["godfather", "mafia", "doctor", "detective", "tracker", "silencer", "citizen", "vampire", "original_vampire"])
        room.players["8"].alive = False
        self.assertIsNone(self.engine.check_win(room, "night"))

    def test_jester_win_by_vote(self):
        room = room_with_roles(["godfather", "mafia", "doctor", "detective", "tracker", "silencer", "citizen", "jester", "original_vampire"])
        room.phase = Phase.DISCUSSION
        for voter in ["0", "1", "2"]:
            self.engine.cast_vote(room, voter, "7")
        result = self.engine.resolve_votes(room)
        self.assertEqual(result["win"]["faction"], "Jester")

    def test_secret_and_public_voting_and_tie(self):
        room = room_with_roles(["godfather", "mafia", "doctor", "detective", "tracker", "silencer", "citizen", "citizen", "original_vampire"])
        room.phase = Phase.DISCUSSION
        room.settings["secret_voting"] = True
        self.engine.cast_vote(room, "0", "2")
        self.engine.cast_vote(room, "1", "3")
        result = self.engine.resolve_votes(room)
        self.assertTrue(result["tie"])
        self.assertNotIn("votes", result)

        room = room_with_roles(["godfather", "mafia", "doctor", "detective", "tracker", "silencer", "citizen", "citizen", "original_vampire"])
        room.phase = Phase.DISCUSSION
        room.settings["secret_voting"] = False
        self.engine.cast_vote(room, "0", "2")
        self.engine.cast_vote(room, "1", "2")
        payload = public_vote_payload(room, {"counts": {"2": 2}, "tie": False, "eliminated": "2"})
        self.assertIn("votes", payload)

    def test_role_reveal_and_last_will(self):
        room = room_with_roles(["godfather", "mafia", "doctor", "detective", "tracker", "silencer", "citizen", "citizen", "original_vampire"])
        room.players["3"].alive = False
        room.players["3"].last_will = "Trust nobody."
        room.deaths_this_cycle.append({"player_id": "3", "cause": "night", "role": "detective"})
        self.assertEqual(self.engine.public_state(room)["death_announcements"][0]["role"], "Detective")
        room.settings["role_reveal"] = False
        self.assertNotIn("role", self.engine.public_state(room)["death_announcements"][0])

    def test_silencer_and_hidden_objective(self):
        room = room_with_roles(["godfather", "mafia", "doctor", "detective", "tracker", "silencer", "citizen", "citizen", "original_vampire"])
        self.engine.submit_action(room, "5", "silence", "3")
        self.engine.resolve_night(room)
        self.assertTrue(room.players["3"].silenced)
        self.assertTrue(self.engine._objective_for("detective"))

    def test_win_conditions(self):
        town_room = room_with_roles(["godfather", "mafia", "doctor", "detective", "tracker", "silencer", "citizen", "citizen", "original_vampire"])
        town_room.players["0"].alive = False
        town_room.players["1"].alive = False
        town_room.players["8"].alive = False
        self.assertEqual(self.engine.check_win(town_room)["faction"], "Town")

        mafia_room = room_with_roles(["godfather", "mafia", "doctor", "citizen", "citizen", "citizen", "citizen", "citizen", "original_vampire"])
        for pid in ["4", "5", "6", "7", "8"]:
            mafia_room.players[pid].alive = False
        self.assertEqual(self.engine.check_win(mafia_room)["faction"], "Mafia")

        vamp_room = room_with_roles(["original_vampire", "vampire", "vampire"])
        self.assertEqual(self.engine.check_win(vamp_room)["faction"], "Vampire")


class LobbyLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.engine = MafiaEngine({})

    def test_join_rejects_duplicate_and_overlong_names_and_full_room(self):
        room, _ = self.engine.create_room("Host", None)
        self.engine.join_room(room.code, "Guest", None)
        with self.assertRaises(ValueError):
            self.engine.join_room(room.code, " guest ", None)
        with self.assertRaises(ValueError):
            self.engine.join_room(room.code, "X" * 25, None)
        room.settings["max_players"] = len(room.players)
        with self.assertRaises(ValueError):
            self.engine.join_room(room.code, "Third", None)
        with self.assertRaises(ValueError):
            self.engine.create_room("X" * 25, None)

    def test_lobby_host_leaves_and_next_player_becomes_host(self):
        room, host = self.engine.create_room("Host", None)
        _, guest = self.engine.join_room(room.code, "Guest", None)
        self.engine.leave_room(room.code, host.id)
        self.assertNotIn(host.id, room.players)
        self.assertTrue(guest.host)


if __name__ == "__main__":
    unittest.main()


class BotFlowTests(unittest.TestCase):
    def setUp(self):
        self.engine = MafiaEngine({})

    def test_full_bot_game_reaches_completion(self):
        import random
        rng = random.Random(7)
        engine = MafiaEngine({}, rng=rng)
        room, host = engine.create_room("Host", None)
        while len(room.players) < 5:
            engine.fill_with_bots(room, host.id)
        engine.start_game(room, host.id)
        self.assertEqual(room.phase.value, "MAFIA_PHASE")
        for _ in range(40):
            if room.phase.value == "GAME_OVER":
                break
            if room.phase.value in {"MAFIA_PHASE", "RANDOM_EVENT", "NIGHT_START"}:
                engine.resolve_night(room)
            elif room.phase.value in {"DISCUSSION", "VOTING"}:
                # Host (human) casts a vote too before resolution.
                if host.alive:
                    living = [p.id for p in room.living if p.id != host.id]
                    if living:
                        engine.cast_vote(room, host.id, rng.choice(living))
                engine.resolve_votes(room)
            else:
                break
        self.assertEqual(room.phase.value, "GAME_OVER")
        self.assertTrue(room.action_history, "bots should have submitted night actions")
        self.assertTrue(room.vote_history, "bots should have voted")
        self.assertTrue(room.winning_faction)

    def test_ghost_whisper_reveals_faction(self):
        room = room_with_roles(["godfather", "mafia", "doctor", "detective", "tracker", "silencer", "citizen", "citizen", "original_vampire"])
        room.players["0"].alive = False
        room.active_events.add("ghost_whisper")
        from game.events import apply_event_start
        import random
        apply_event_start(room, random.Random(1))
        whispers = [e for p in room.living for e in p.journal if "ghost whispers" in e]
        self.assertTrue(whispers)


class ResetTests(unittest.TestCase):
    def setUp(self):
        self.engine = MafiaEngine({})

    def _play_tiny_game(self):
        import random
        rng = random.Random(5)
        engine = MafiaEngine({}, rng=random.Random(5))
        room, host = engine.create_room("Host", None)
        while len(room.players) < 5:
            engine.fill_with_bots(room, host.id)
        engine.start_game(room, host.id)
        steps = 0
        while room.phase.value != "GAME_OVER" and steps < 500:
            steps += 1
            if room.phase.value in {"MAFIA_PHASE", "RANDOM_EVENT", "NIGHT_START"}:
                engine.resolve_night(room)
            elif room.phase.value in {"DISCUSSION", "VOTING"}:
                if host.alive:
                    others = [p.id for p in room.living if p.id != host.id]
                    if others:
                        engine.cast_vote(room, host.id, rng.choice(others))
                engine.resolve_votes(room)
        self.assertEqual(room.phase.value, "GAME_OVER")
        return room, host

    def test_reset_to_lobby_clears_state(self):
        room, host = self._play_tiny_game()
        room._persisted = True
        engine = MafiaEngine({})
        engine.reset_to_lobby(room, host.id)
        self.assertEqual(room.phase.value, "LOBBY")
        self.assertEqual(len(room.players), 5)
        for player in room.players.values():
            self.assertIsNone(player.role)
            self.assertTrue(player.alive)
            self.assertEqual(player.feed, [])
            self.assertEqual(player.journal, [])
        self.assertEqual(room.night, 0)
        self.assertEqual(room.day, 0)
        self.assertIsNone(room.winning_faction)
        self.assertEqual(room.action_history, [])
        self.assertEqual(room.vote_history, [])
        self.assertFalse(room._persisted)

    def test_reset_requires_host_and_finished_game(self):
        room, host = self._play_tiny_game()
        engine = MafiaEngine({})
        non_host = next(p for p in room.players.values() if not p.host)
        with self.assertRaises(ValueError):
            engine.reset_to_lobby(room, non_host.id)
        with self.assertRaises(ValueError):
            engine.reset_to_lobby(room, "missing")
        engine.reset_to_lobby(room, host.id)
        with self.assertRaises(ValueError):
            engine.reset_to_lobby(room, host.id)


class ReadyCheckTests(unittest.TestCase):
    def setUp(self):
        self.engine = MafiaEngine({})

    def test_ready_flags_and_all_humans_ready(self):
        room, host = self.engine.create_room("Host", None)
        self.engine.fill_with_bots(room, host.id)
        self.assertTrue(all(p.ready for p in room.players.values() if p.is_bot))
        # Humans (including the host) start unready after a reset; everyone must opt in.
        self.assertFalse(self.engine.all_humans_ready(room))
        self.engine.set_ready(room, host.id, True)
        self.assertTrue(self.engine.all_humans_ready(room))

    def test_reset_clears_human_ready_keeps_bots_ready(self):
        import random
        rng = random.Random(5)
        engine = MafiaEngine({}, rng=random.Random(5))
        room, host = engine.create_room("Host", None)
        while len(room.players) < 5:
            engine.fill_with_bots(room, host.id)
        engine.start_game(room, host.id)
        steps = 0
        while room.phase.value != "GAME_OVER" and steps < 500:
            steps += 1
            if room.phase.value in {"MAFIA_PHASE", "RANDOM_EVENT", "NIGHT_START"}:
                engine.resolve_night(room)
            elif room.phase.value in {"DISCUSSION", "VOTING"}:
                if host.alive:
                    others = [p.id for p in room.living if p.id != host.id]
                    if others:
                        engine.cast_vote(room, host.id, rng.choice(others))
                engine.resolve_votes(room)
        engine.reset_to_lobby(room, host.id)
        for player in room.players.values():
            self.assertEqual(player.ready, player.is_bot)

    def test_set_ready_rejected_outside_lobby(self):
        room, host = self.engine.create_room("Host", None)
        self.engine.fill_with_bots(room, host.id)
        self.engine.start_game(room, host.id)
        with self.assertRaises(ValueError):
            self.engine.set_ready(room, host.id, True)


class ChatTests(unittest.TestCase):
    def setUp(self):
        self.engine = MafiaEngine({})

    def _room(self, roles=None, phase=None):
        roles = roles or ["godfather", "mafia", "doctor", "detective", "tracker", "silencer", "citizen", "citizen", "original_vampire"]
        room = room_with_roles(roles)
        if phase:
            room.phase = phase
        return room

    def test_living_players_have_no_chat(self):
        room = self._room()
        with self.assertRaises(ValueError):
            self.engine.send_chat(room, "6", "hello town", "day")
        with self.assertRaises(ValueError):
            self.engine.send_chat(room, "1", "kill the detective", "mafia")
        with self.assertRaises(ValueError):
            self.engine.send_chat(room, "8", "convert the tracker", "vampire")

    def test_ghost_channel_works_for_dead_only(self):
        room = self._room()
        with self.assertRaises(ValueError):
            self.engine.send_chat(room, "5", "let me be a ghost")
        room.players["6"].alive = False
        entry = self.engine.send_chat(room, "6", "gg all")
        self.assertEqual(entry["channel"], "ghost")
        self.assertEqual(len(room.chat), 1)

    def test_whispers_visible_to_living_as_anonymous(self):
        room = self._room()
        room.active_events.add("ghost_whisper")
        room.players["6"].alive = False
        whisper = self.engine.send_ghost_whisper(room, "6", "watch the doctor")
        self.assertTrue(whisper["anonymous"])
        living_state = self.engine.private_state(room, "5")
        self.assertEqual([c["text"] for c in living_state["chat"]], ["watch the doctor"])
        dead_state = self.engine.private_state(room, "6")
        self.assertIn("watch the doctor", [c["text"] for c in dead_state["chat"]])

    def test_debug_state_requires_host_and_flag(self):
        room = self._room()
        engine = MafiaEngine({})
        with self.assertRaises(ValueError):
            engine.debug_state(room, "1")
        with self.assertRaises(ValueError):
            engine.debug_state(room, "0")
        room.settings["debug_mode"] = True
        payload = engine.debug_state(room, "0")
        self.assertIn("players", payload)
        self.assertIn("win_check", payload)

    def test_stolen_ability_allows_convert(self):
        room = self._room()
        room.phase = Phase.MAFIA_PHASE
        room.actions["temporary"] = {"6": "convert"}
        self.engine.submit_action(room, "6", "convert", "5")
        self.assertEqual(room.actions["vampire"]["6"], "5")
        room2 = self._room()
        with self.assertRaises(ValueError):
            self.engine.submit_action(room2, "6", "convert", "5")

    def test_phase_deadlines_armed_and_toggleable(self):
        import random
        engine = MafiaEngine({}, rng=random.Random(2))
        room, host = engine.create_room("Host", None)
        engine.fill_with_bots(room, host.id)
        engine.start_game(room, host.id)
        self.assertTrue(room.phase_deadline, "night should have a deadline")
        engine.resolve_night(room)
        self.assertTrue(room.phase_deadline, "discussion should have a deadline")
        engine.start_voting(room)
        self.assertEqual(room.phase.value, "VOTING")
        engine.resolve_votes(room)
        # A day-1 lynch of the lone Mafia can legitimately end a 5-player game.
        self.assertIn(room.phase.value, {"MAFIA_PHASE", "GAME_OVER"})
        if room.phase.value == "MAFIA_PHASE":
            self.assertTrue(room.phase_deadline)
            # Hosts can disable auto timers entirely.
            room.settings["timers_enabled"] = False
            engine.resolve_night(room)
            self.assertIsNone(room.phase_deadline, "timers off means no deadline")


class SpecComplianceTests(unittest.TestCase):
    def setUp(self):
        self.engine = MafiaEngine({})

    def test_ghost_mode_locks_dead_players_when_disabled(self):
        room = room_with_roles(["godfather", "mafia", "doctor", "detective", "tracker", "silencer", "citizen", "citizen", "original_vampire"])
        room.players["6"].alive = False
        room.settings["ghost_mode"] = False
        state = self.engine.private_state(room, "6")
        self.assertTrue(state["ghost_locked"])
        self.assertEqual(state["chat"], [])
        # With ghost mode enabled (default) dead players keep spectating.
        room.settings["ghost_mode"] = True
        state = self.engine.private_state(room, "6")
        self.assertNotIn("ghost_locked", state)

    def test_mirror_is_weighted_rare(self):
        from game.events import EVENT_WEIGHTS, _weighted_pick
        self.assertLess(EVENT_WEIGHTS.get("mirror", 1.0), 1.0)

        class FixedRng:
            def __init__(self, value):
                self.value = value

            def random(self):
                return self.value

        candidates = ["fog", "mirror"]
        # Low roll lands on the normal-weight event; a very high roll is needed for mirror.
        self.assertEqual(_weighted_pick(candidates, FixedRng(0.1)), "fog")
        self.assertEqual(_weighted_pick(candidates, FixedRng(0.95)), "mirror")
        self.assertEqual(_weighted_pick(candidates, FixedRng(0.7)), "fog")

    def test_role_assignment_phase_is_part_of_flow(self):
        import random
        engine = MafiaEngine({}, rng=random.Random(3))
        room, host = engine.create_room("Host", None)
        engine.fill_with_bots(room, host.id)
        engine.start_game(room, host.id)
        # start_game passes through ROLE_ASSIGNMENT and lands in the night.
        self.assertNotEqual(room.phase.value, "LOBBY")
        self.assertTrue(room.players[host.id].journal)


class SmallTableTests(unittest.TestCase):
    def setUp(self):
        self.engine = MafiaEngine({})

    def test_tiered_role_decks(self):
        from game.roles import build_role_deck
        with self.assertRaises(ValueError):
            build_role_deck(4)
        self.assertEqual(build_role_deck(5), ["mafia", "doctor", "detective", "tracker", "citizen"])
        self.assertEqual(build_role_deck(6), ["mafia", "doctor", "detective", "tracker", "silencer", "citizen"])
        self.assertEqual(build_role_deck(7), ["mafia", "doctor", "detective", "tracker", "silencer", "original_vampire", "citizen"])
        self.assertEqual(build_role_deck(8), ["mafia", "doctor", "detective", "tracker", "silencer", "original_vampire", "doctor", "citizen"])
        full = build_role_deck(9)
        self.assertIn("godfather", full)
        self.assertIn("jester", full)
        self.assertEqual(full.count("mafia"), 1)
        big = build_role_deck(12)
        self.assertEqual(big.count("citizen"), 3)

    def test_five_player_game_runs(self):
        import random
        rng = random.Random(21)
        engine = MafiaEngine({}, rng=rng)
        room, host = engine.create_room("Host", None)
        while len(room.players) < 5:
            engine.fill_with_bots(room, host.id)
        engine.start_game(room, host.id)
        roles = [p.role for p in room.players.values()]
        self.assertEqual(roles.count("mafia"), 1)
        self.assertEqual(roles.count("doctor"), 1)
        self.assertEqual(roles.count("citizen"), 1)
        self.assertEqual(roles.count("tracker"), 1)
        self.assertIn("detective", roles)
        steps = 0
        while room.phase.value != "GAME_OVER" and steps < 500:
            steps += 1
            if room.phase.value in {"MAFIA_PHASE", "RANDOM_EVENT", "NIGHT_START"}:
                engine.resolve_night(room)
            elif room.phase.value == "DISCUSSION":
                if host.alive:
                    others = [p.id for p in room.living if p.id != host.id]
                    if others:
                        engine.cast_vote(room, host.id, rng.choice(others))
                else:
                    engine.start_voting(room)
            elif room.phase.value == "VOTING":
                engine.resolve_votes(room)
        self.assertEqual(room.phase.value, "GAME_OVER")

    def test_active_game_cannot_be_started_again(self):
        room, host = self.engine.create_room("Host", None)
        self.engine.fill_with_bots(room, host.id)
        self.engine.start_game(room, host.id)
        phase = room.phase
        with self.assertRaises(ValueError):
            self.engine.start_game(room, host.id)
        self.assertEqual(room.phase, phase)

    def test_host_plays_off_makes_host_conductor(self):
        import random
        engine = MafiaEngine({}, rng=random.Random(4))
        room, host = engine.create_room("Host", None)
        while len(room.players) < 5:
            engine.fill_with_bots(room, host.id)
        room.settings["host_plays"] = False
        # 4 bots + conducting host = only 4 seats, which is not enough.
        with self.assertRaises(ValueError):
            engine.start_game(room, host.id)
        engine.fill_with_bots(room, host.id)
        self.assertEqual(len(room.players), 6)
        engine.start_game(room, host.id)
        # The host is not a seat: no role, not living, flagged as conductor.
        self.assertTrue(host.conductor)
        self.assertFalse(host.alive)
        self.assertIsNone(host.role)
        seat_roles = [p.role for p in room.players.values() if not p.conductor]
        self.assertEqual(len(seat_roles), 5)
        self.assertEqual(len(room.living), 5)
        # The conductor cannot take player actions.
        room.phase = Phase.DISCUSSION
        other = next(p.id for p in room.living if p.id != host.id)
        with self.assertRaises(ValueError):
            engine.cast_vote(room, host.id, other)
        with self.assertRaises(ValueError):
            engine.submit_action(room, host.id, "protect", other)
        # And they are never voted on or killed.
        for seat in room.living:
            self.assertIsNot(seat, host)

    def test_mafia_cannot_kill_own_faction(self):
        room = room_with_roles(["godfather", "mafia", "doctor", "detective", "tracker", "silencer", "citizen", "citizen", "original_vampire"])
        with self.assertRaises(ValueError):
            self.engine.submit_action(room, "0", "mafia_kill", "1")
        with self.assertRaises(ValueError):
            self.engine.submit_action(room, "1", "mafia_kill", "0")
        # A legitimate target still works.
        self.engine.submit_action(room, "0", "mafia_kill", "6")
        self.assertEqual(room.actions["mafia"]["0"], "6")

    def test_night_actions_and_resolution_reject_day_phase(self):
        room = room_with_roles(["godfather", "mafia", "doctor", "detective", "tracker", "silencer", "citizen", "citizen", "original_vampire"])
        room.phase = Phase.DISCUSSION
        with self.assertRaises(ValueError):
            self.engine.submit_action(room, "2", "protect", "2")
        with self.assertRaises(ValueError):
            self.engine.resolve_night(room)
        self.assertFalse(room.players["2"].self_save_used)
        self.assertIsNone(room.players["2"].last_protected)

    def test_vote_resolution_rejects_night_phase(self):
        room = room_with_roles(["godfather", "mafia", "doctor", "detective", "tracker", "silencer", "citizen", "citizen", "original_vampire"])
        with self.assertRaises(ValueError):
            self.engine.resolve_votes(room)


class UiPolicyTests(unittest.TestCase):
    def setUp(self):
        self.engine = MafiaEngine({})

    def test_dead_players_keep_seeing_chronicle(self):
        room = room_with_roles(["godfather", "mafia", "doctor", "detective", "tracker", "silencer", "citizen", "citizen", "original_vampire"])
        room.players["6"].alive = False
        room.players["6"].feed.append({"icon": "moon", "text": "Night 1 begins.", "night": 1, "day": 0, "phase": "MAFIA_PHASE", "kind": "public"})
        # Ghosts (Ghost Mode ON) keep their game history and events.
        state = self.engine.private_state(room, "6")
        self.assertEqual(len(state["feed"]), 1)
        # Ghost Mode OFF still locks them out completely.
        room.settings["ghost_mode"] = False
        state = self.engine.private_state(room, "6")
        self.assertEqual(state["feed"], [])

    def test_event_details_exposed_with_descriptions(self):
        from game.events import EVENT_DESCRIPTIONS

        class EagerRng:
            def random(self):
                return 0.1

        engine = MafiaEngine({}, rng=EagerRng())
        room, host = engine.create_room("Host", None)
        engine.fill_with_bots(room, host.id)
        room.settings["enabled_events"] = {"fog": True}
        room.settings["random_events"] = True
        engine.start_night(room)
        self.assertEqual(room.active_events, {"fog"})
        details = engine.public_state(room)["event_details"]
        self.assertEqual(len(details), 1)
        self.assertEqual(details[0]["name"], "Fog Night")
        self.assertEqual(details[0]["description"], EVENT_DESCRIPTIONS["fog"])

    def test_marked_player_status_is_private_and_expires_next_night(self):
        room = room_with_roles(["godfather", "mafia", "doctor", "detective", "tracker", "silencer", "citizen", "citizen", "original_vampire"])
        room.players["6"].marked = True

        public_player = next(p for p in self.engine.public_state(room)["players"] if p["id"] == "6")
        self.assertNotIn("marked", public_player)
        self.assertTrue(self.engine.private_state(room, "6")["marked"])
        self.assertFalse(self.engine.private_state(room, "7")["marked"])

        room.settings["random_events"] = False
        self.engine.start_night(room)
        self.assertFalse(room.players["6"].marked)


class RandomEventMechanicTests(unittest.TestCase):
    def setUp(self):
        self.engine = MafiaEngine({})

    def test_antidote_cures_a_player_poisoned_on_an_earlier_night(self):
        from game.events import apply_event_start

        class FirstChoice:
            def choice(self, values):
                return values[0]

        room = room_with_roles(["godfather", "mafia", "doctor", "detective", "tracker", "silencer", "citizen", "citizen", "original_vampire"])
        room.night = 2
        room.players["6"].poisoned_at_night = 1
        room.active_events = {"antidote"}
        apply_event_start(room, FirstChoice())
        self.assertIsNone(room.players["6"].poisoned_at_night)

    def test_blood_trail_gives_tracker_only_a_victim_clue(self):
        room = room_with_roles(["godfather", "mafia", "doctor", "detective", "tracker", "silencer", "citizen", "citizen", "original_vampire"])
        room.active_events = {"blood_trail"}
        self.engine.submit_action(room, "0", "mafia_kill", "6")
        self.engine.submit_action(room, "4", "track", "6")
        self.engine.resolve_night(room)
        self.assertTrue(any("Someone visited the victim" in entry for entry in room.players["4"].journal))

    def test_masked_night_hides_the_tracker_target_identity(self):
        room = room_with_roles(["godfather", "mafia", "doctor", "detective", "tracker", "silencer", "citizen", "citizen", "original_vampire"])
        room.active_events = {"masked"}
        self.engine.submit_action(room, "0", "mafia_kill", "6")
        self.engine.submit_action(room, "4", "track", "0")
        self.engine.resolve_night(room)
        self.assertTrue(any("Someone visited P6" in entry for entry in room.players["4"].journal))
        self.assertFalse(any("P0 visited P6" in entry for entry in room.players["4"].journal))

    def test_chaos_draws_two_compatible_minor_events(self):
        from game.events import choose_events

        class ChaosRng:
            def random(self):
                return 0.01

            def shuffle(self, values):
                values.reverse()

        room = room_with_roles(["godfather", "mafia", "doctor", "detective", "tracker"])
        room.settings["enabled_events"] = {
            "chaos": True,
            "fog": True,
            "safe": True,
            "blackout": True,
        }
        selected = choose_events(room, ChaosRng())
        self.assertEqual(len(selected), 2)
        self.assertNotIn("chaos", selected)
        self.assertFalse({"blackout", "fog"} <= selected)


class FactionNominationTests(unittest.TestCase):
    def setUp(self):
        self.engine = MafiaEngine({})

    def test_mafia_see_each_others_kill_nominations(self):
        room = room_with_roles(["godfather", "mafia", "doctor", "detective", "tracker", "silencer", "citizen", "citizen", "original_vampire"])
        room.phase = Phase.MAFIA_PHASE
        self.engine.submit_action(room, "1", "mafia_kill", "6")
        # Partner (the Godfather) sees the nomination live...
        state = self.engine.private_state(room, "0")
        self.assertEqual(state["faction_nominations"], [{"voter": "P1", "target": "P6"}])
        # ...and gets a personal chronicle entry about it.
        self.assertTrue(any("nominated P6" in e["text"] for e in room.players["0"].feed))
        # Outsiders see nothing.
        self.assertEqual(self.engine.private_state(room, "6")["faction_nominations"], [])
        # Changing the nomination updates the live list.
        self.engine.submit_action(room, "1", "mafia_kill", "7")
        self.assertEqual(self.engine.private_state(room, "0")["faction_nominations"][0]["target"], "P7")

    def test_vampires_see_each_others_conversion_nominations(self):
        room = room_with_roles(["godfather", "mafia", "doctor", "detective", "tracker", "silencer", "citizen", "vampire", "original_vampire"])
        room.phase = Phase.VAMPIRE_PHASE
        self.engine.submit_action(room, "8", "convert", "6")
        state = self.engine.private_state(room, "7")
        self.assertEqual(state["faction_nominations"], [{"voter": "P8", "target": "P6"}])
        self.assertTrue(any("nominated P6" in e["text"] for e in room.players["7"].feed))
        self.assertEqual(self.engine.private_state(room, "0")["faction_nominations"], [])
