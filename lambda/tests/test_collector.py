import io
import json
import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import (
    append_reading,
    build_boat_page_url,
    parse_boat_numbers,
    parse_boat_page,
    store_reading,
    validate_boat_number,
)


BOAT_PAGE = """
<html><body>
  <table>
    <tr>
      <td class="plaintext">
        Sailmode: all manual<br/>
        Last used: 2026-11-27 13:05 UTC<br/>
        Last position update: 2026-11-29 16:24 UTC<br/>
      </td>
    </tr>
    <tr>
      <td>Position</td><td>N8&deg; 47.63' W79&deg; 33.07'</td>
    </tr>
    <tr>
      <td>Heading (magnetic)/speed</td><td>348&deg;, 0.0 kn</td>
    </tr>
    <tr>
      <td>Heading (true)</td><td>343&deg;</td>
    </tr>
  </table>
</body></html>
"""


class ParseBoatPageTests(unittest.TestCase):
    def test_extracts_source_position_time_magnetic_course_and_speed(self):
        reading = parse_boat_page(BOAT_PAGE, "29996")

        self.assertEqual(reading["boat_number"], "29996")
        self.assertEqual(
            reading["position_time_utc"], "2026-11-29T16:24:00Z"
        )
        self.assertEqual(reading["magnetic_course_deg"], 348.0)
        self.assertEqual(reading["speed_knots"], 0.0)

    def test_uses_nr_parameter_and_empty_nr2(self):
        self.assertEqual(
            build_boat_page_url("29996"),
            "https://sailaway.world/cgi-bin/sailaway3/page.pl"
            "?p=boat&nr=29996&nr2=",
        )

    def test_accepts_a_full_circle_heading(self):
        html = BOAT_PAGE.replace("348&deg;", "360&deg;")
        reading = parse_boat_page(html, "29996")
        self.assertEqual(reading["magnetic_course_deg"], 360.0)

    def test_rejects_missing_required_source_fields(self):
        with self.assertRaisesRegex(ValueError, "UTC last-position time"):
            parse_boat_page(
                "<tr><td>Heading (magnetic)/speed</td><td>10°, 2 kn</td></tr>",
                "29996",
            )

        with self.assertRaisesRegex(ValueError, "magnetic heading and speed"):
            parse_boat_page(
                "<p>Last position update: 2026-11-29 16:24 UTC</p>",
                "29996",
            )


class BoatConfigurationTests(unittest.TestCase):
    def test_parses_multiple_numbers_and_removes_duplicates(self):
        self.assertEqual(parse_boat_numbers("29996, 123,29996"), [
            "29996",
            "123",
        ])

    def test_rejects_non_numeric_boat_numbers(self):
        with self.assertRaisesRegex(ValueError, "1 to 10 digits"):
            validate_boat_number("../private")


class ReadingHistoryTests(unittest.TestCase):
    def test_history_is_bounded_and_identical_scans_are_idempotent(self):
        history = {"readings": []}
        reading = {
            "boat_number": "29996",
            "source_url": "https://example.test/?nr=29996",
            "position_time_utc": "2026-11-29T16:24:00Z",
            "magnetic_course_deg": 348.0,
            "speed_knots": 0.0,
        }

        append_reading(history, reading, 2, "2026-11-29T16:25:00Z")
        append_reading(history, reading, 2, "2026-11-29T16:35:00Z")
        self.assertEqual(len(history["readings"]), 1)

        for minute, course in ((45, 349.0), (55, 350.0)):
            changed = dict(reading)
            changed["position_time_utc"] = (
                "2026-11-29T16:{:02d}:00Z".format(minute)
            )
            changed["magnetic_course_deg"] = course
            append_reading(
                history,
                changed,
                2,
                "2026-11-29T17:{:02d}:00Z".format(minute),
            )

        self.assertEqual(len(history["readings"]), 2)
        self.assertEqual(history["readings"][-1]["magnetic_course_deg"], 350.0)

    def test_persists_position_time_course_and_speed_per_boat(self):
        class MemoryS3:
            def __init__(self):
                self.objects = {}

            def list_objects_v2(self, Bucket, Prefix, MaxKeys):
                if Prefix in self.objects:
                    return {"Contents": [{"Key": Prefix}]}
                return {}

            def get_object(self, Bucket, Key):
                return {"Body": io.BytesIO(self.objects[Key])}

            def put_object(self, Bucket, Key, Body, **kwargs):
                self.objects[Key] = Body

        s3 = MemoryS3()
        reading = {
            "boat_number": "29996",
            "source_url": "https://example.test/?nr=29996",
            "position_time_utc": "2026-11-29T16:24:00Z",
            "magnetic_course_deg": 348.0,
            "speed_knots": 5.8,
        }

        key = store_reading(s3, "logger-bucket", "29996", reading, 1000)
        document = json.loads(s3.objects[key])
        stored = document["readings"][0]

        self.assertEqual(key, "data/29996.json")
        self.assertEqual(stored["position_time_utc"], "2026-11-29T16:24:00Z")
        self.assertEqual(stored["magnetic_course_deg"], 348.0)
        self.assertEqual(stored["speed_knots"], 5.8)
        self.assertTrue(stored["captured_at_utc"].endswith("Z"))


if __name__ == "__main__":
    unittest.main()
