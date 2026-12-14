import csv
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from samoloty_najw_zysk.cli import OptimizationResult, write_results_csv
from samoloty_najw_zysk.data_loader import build_problem
from samoloty_najw_zysk.exact import solve_exact
from samoloty_najw_zysk.models import FlightSchedule, Parameters
from samoloty_najw_zysk.moves import repair, shift_flight
from samoloty_najw_zysk.validation import validate_route, validate_schedule
from sql.api_client import fetch_current_states


class OptimizationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary_directory.cleanup)
        self.directory = Path(self.temporary_directory.name)
        self.airports_csv = self.directory / "lotniska.csv"
        self._write_airports()
        self.aircraft_states = [
            ["abc001", "A", "Poland", 1, 1, 20.9733, 52.1709, 0, True],
            ["abc002", "B", "Poland", 1, 1, 19.7848, 50.0777, 0, True],
            ["abc003", "C", "UK", 1, 1, -0.4543, 51.47, 1000, False],
        ]

    def _write_airports(self) -> None:
        rows = [
            ("EPWA", "Warsaw", "large_airport", 52.1709, 20.9733),
            ("EPKK", "Krakow", "medium_airport", 50.0777, 19.7848),
            ("EGLL", "Heathrow", "large_airport", 51.47, -0.4543),
        ]
        with self.airports_csv.open("w", encoding="utf-8", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(
                ["icao_code", "airport_name", "type", "latitude", "longitude"]
            )
            writer.writerows(rows)

    def test_problem_uses_csv_and_builds_all_reachable_routes(self) -> None:
        problem = build_problem(
            self.airports_csv,
            parameters=Parameters(horizon_slots=50),
            aircraft_states=self.aircraft_states,
        )

        self.assertEqual(set(problem.airports), {"EPWA", "EPKK", "EGLL"})
        self.assertEqual(len(problem.routes), 6)
        self.assertEqual(problem.routes[("EPWA", "EPKK")].airport_activity, 2)
        self.assertEqual(problem.market[("EPWA", "EPKK")].demand[24], 151)
        self.assertEqual(
            validate_route(problem.routes[("EPWA", "EPKK")], problem),
            [],
        )
        self.assertEqual(problem.live_aircraft_states, 3)

    def test_problem_fetches_current_states_from_rest_api_by_default(self) -> None:
        with patch(
            "samoloty_najw_zysk.data_loader.fetch_current_states",
            return_value=self.aircraft_states,
        ) as fetch_states:
            problem = build_problem(
                self.airports_csv,
                parameters=Parameters(horizon_slots=50),
            )

        fetch_states.assert_called_once_with()
        self.assertEqual(problem.live_aircraft_states, 3)

    def test_exact_solver_returns_a_valid_closed_schedule(self) -> None:
        problem = build_problem(
            self.airports_csv,
            parameters=Parameters(horizon_slots=50),
            aircraft_states=self.aircraft_states,
        )

        result = solve_exact(problem)

        self.assertTrue(result.schedule.flights)
        self.assertEqual(validate_schedule(result.schedule, problem), [])
        self.assertGreater(result.operating_profit_grosz, 0)

    def test_repair_and_shift_keep_the_schedule_valid(self) -> None:
        problem = build_problem(
            self.airports_csv,
            parameters=Parameters(horizon_slots=50),
            aircraft_states=self.aircraft_states,
        )
        schedule = solve_exact(problem).schedule

        repaired = repair(problem, list(schedule.flights))
        shifted = shift_flight(problem, schedule, 0, -1)

        self.assertEqual(repaired, schedule)
        self.assertIsNotNone(shifted)
        self.assertEqual(
            shifted.flights[0].departure_slot,
            schedule.flights[0].departure_slot - 1,
        )
        self.assertEqual(validate_schedule(shifted, problem), [])

    def test_results_are_written_to_csv_with_summaries_and_flights(self) -> None:
        problem = build_problem(
            self.airports_csv,
            parameters=Parameters(horizon_slots=50),
            aircraft_states=self.aircraft_states,
        )
        exact = solve_exact(problem)
        output_path = self.directory / "wynik_harmonogramu.csv"

        write_results_csv(
            [
                OptimizationResult(
                    method="dp",
                    schedule=exact.schedule,
                    operating_profit_grosz=exact.operating_profit_grosz,
                ),
                OptimizationResult(
                    method="heuristic",
                    schedule=FlightSchedule(),
                    operating_profit_grosz=0,
                    heuristic_start="empty",
                ),
            ],
            problem,
            output_path,
        )

        with output_path.open(encoding="utf-8-sig", newline="") as csv_file:
            rows = list(csv.DictReader(csv_file))

        summaries = [row for row in rows if row["record_type"] == "summary"]
        flights = [row for row in rows if row["record_type"] == "flight"]
        self.assertEqual([row["method"] for row in summaries], ["dp", "heuristic"])
        self.assertEqual(len(flights), len(exact.schedule))
        self.assertEqual(summaries[0]["flight_count"], str(len(exact.schedule)))
        self.assertEqual(
            summaries[0]["operating_profit_pln"],
            f"{exact.operating_profit_grosz // 100}."
            f"{exact.operating_profit_grosz % 100:02d}",
        )
        self.assertEqual(summaries[1]["flight_count"], "0")
        self.assertEqual(summaries[1]["heuristic_start"], "empty")
        self.assertEqual(flights[0]["origin_icao"], exact.schedule.flights[0].origin)
        self.assertEqual(
            int(flights[0]["arrival_slot"]),
            exact.schedule.flights[0].departure_slot
            + problem.routes[
                (
                    exact.schedule.flights[0].origin,
                    exact.schedule.flights[0].destination,
                )
            ].duration_slots,
        )


class OpenSkyApiTests(unittest.TestCase):
    def test_state_request_is_anonymous(self) -> None:
        response = Mock()
        response.status_code = 200
        response.json.return_value = {"states": []}
        with patch("sql.api_client.requests.get", return_value=response) as get:
            self.assertEqual(fetch_current_states(), [])

        get.assert_called_once_with(
            "https://opensky-network.org/api/states/all",
            params={},
            timeout=20,
        )


if __name__ == "__main__":
    unittest.main()
