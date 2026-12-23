import unittest
from unittest.mock import Mock

from face_engine import FaceRecognitionEngine


class TestBurst(unittest.TestCase):
    def test_empty_camera_is_ready_for_next_student(self):
        engine = Mock()
        engine.recognize_base64.return_value = {"success": False, "face_count": 0}
        result = FaceRecognitionEngine.recognize_burst(engine, "a", "b", "c")
        self.assertEqual(result["code"], "NO_FACE")

    def test_consensus(self):
        match = {"success": True, "student_id": "303", "confidence": 70}
        other = {**match, "student_id": "111"}
        missed = {"success": False, "face_count": 0}
        multiple = {"success": False, "face_count": 2}
        for results, expected in [
            ([match, missed, match], True),
            ([missed, missed, match], False),
            ([match, other, match], False),
            ([match, match, multiple], False),
        ]:
            with self.subTest(results=results):
                engine = Mock()
                engine.recognize_base64.side_effect = results
                result = FaceRecognitionEngine.recognize_burst(engine, "a", "b", "c")
                self.assertEqual(result["success"], expected)


if __name__ == "__main__":
    unittest.main()
