import subprocess
import time
import sys
import os
import test_gps_attendance
import test_face_enrollment_retrain
import unittest
import test_student_risk_system

def main():
    print(">>> Starting FastAPI backend server in background...")
    backend_proc = subprocess.Popen(
        [sys.executable, "main.py"],
        cwd=os.path.dirname(os.path.abspath(__file__)),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL
    )

    try:
        print(">>> Waiting for backend to become healthy...")
        time.sleep(2)
        test_face_enrollment_retrain.test_all()
        test_gps_attendance.test_gps_suite()
        print("\n>>> Running AI Student Performance Prediction & Early Warning Tests...")
        suite = unittest.defaultTestLoader.loadTestsFromModule(test_student_risk_system)
        runner = unittest.TextTestRunner(verbosity=2)
        result = runner.run(suite)
        if not result.wasSuccessful():
            raise RuntimeError('Student Risk System tests failed!')
        print("\n>>> All verification tests finished successfully!")
    finally:
        print(">>> Terminating test backend server...")
        backend_proc.terminate()
        try:
            backend_proc.wait(timeout=3)
        except Exception:
            backend_proc.kill()

if __name__ == "__main__":
    main()
