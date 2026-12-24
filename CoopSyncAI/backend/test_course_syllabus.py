"""Offline playlist import checks, isolated from the project database."""
import unittest
from unittest.mock import patch

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from database import Base, User, Course, CourseEnrollment, CourseModuleProgress
from app.services.course_syllabus import playlist_id, syllabus


class PlaylistTests(unittest.TestCase):
    def test_reject_foreign_host(self):
        with self.assertRaises(HTTPException):
            playlist_id("https://example.org/playlist?list=PL1234567890")

    @patch("yt_dlp.YoutubeDL")
    def test_import_and_reopen(self, client):
        engine = create_engine("sqlite://")
        Base.metadata.create_all(engine)
        extract = client.return_value.__enter__.return_value.extract_info
        extract.return_value = {"entries": [
            {"id": "abcdefghijk", "title": "First", "duration": 61},
            {"id": "private1234", "title": "[Private video]"},
            {"id": "zyxwvutsrqp", "title": "Last", "duration": 72},
        ]}
        with Session(engine) as db:
            course = Course(title="DSA", youtube_url="https://youtu.be/abcdefghijk?list=PL1234567890&si=unused")
            db.add(User(id=1, name="Student", email="student@example.test", student_id="T1",
                        role="student", password_hash="unused"))
            db.add(course)
            db.flush()
            enrollment = CourseEnrollment(course_id=course.id, student_id=1)
            db.add(enrollment)
            db.flush()
            db.add(CourseModuleProgress(enrollment_id=enrollment.id, module_id=1, module_title="Old"))
            db.commit()
            videos = syllabus(db, course)
            db.commit()
            self.assertEqual(syllabus(db, course), videos)
            extract.assert_called_once_with("https://www.youtube.com/playlist?list=PL1234567890", download=False)
            self.assertEqual([v["title"] for v in videos], ["First", "Last"])
            self.assertTrue(videos[1]["url"].endswith("&index=3"))
            self.assertEqual((course.modules_count, enrollment.total_modules), (2, 2))
            self.assertEqual(db.query(CourseModuleProgress).count(), 2)
