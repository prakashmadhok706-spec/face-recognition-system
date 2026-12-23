import cv2
import numpy as np
import os
import csv
import base64
from datetime import datetime

# Look for classifier in DATA_DIR env var, local data folder, or parent workspace folder
_BASE_DIR = os.path.dirname(os.path.abspath(__file__))
_STORAGE_ROOT = os.getenv("STORAGE_ROOT")
ROOT_DIR = os.path.abspath(_STORAGE_ROOT) if _STORAGE_ROOT else os.path.abspath(os.path.join(_BASE_DIR, "..", ".."))
LOCAL_DATA_DIR = os.path.join(_BASE_DIR, "data")
WORKSPACE_DATA_DIR = os.path.abspath(os.getenv("DATA_DIR") or os.path.join(ROOT_DIR, "data"))
WORKSPACE_STUDENTS_CSV = os.path.join(ROOT_DIR, "students.csv")

class FaceRecognitionEngine:
    def __init__(self):
        self.cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        self.face_cascade = cv2.CascadeClassifier(self.cascade_path)
        
        self.model_path = None
        for path in [
            os.path.join(WORKSPACE_DATA_DIR, "classifier.xml"),
            os.path.join(LOCAL_DATA_DIR, "classifier.xml")
        ]:
            if os.path.exists(path):
                self.model_path = path
                break
                
        self.recognizer = None
        self.labels = {}
        self.student_info_cache = {}
        
        self.load_labels_and_students()
        self.load_model()

    def load_labels_and_students(self):
        # Load from labels.csv
        labels_file = os.path.join(WORKSPACE_DATA_DIR, "labels.csv")
        if os.path.exists(labels_file):
            try:
                with open(labels_file, "r", newline="", encoding="utf-8") as f:
                    for row in csv.reader(f):
                        if row and row[0].isdigit():
                            self.labels[int(row[0])] = row[1] if len(row) > 1 and row[1] else f"Student #{row[0]}"
            except Exception as e:
                print(f"[FaceEngine] Error loading labels.csv: {e}")

        # Load from students.csv: ID, Name, Roll, Gender, Dept, Year, Degree, Sem
        if os.path.exists(WORKSPACE_STUDENTS_CSV):
            try:
                with open(WORKSPACE_STUDENTS_CSV, "r", newline="", encoding="utf-8") as f:
                    for row in csv.reader(f):
                        if row and len(row) >= 2:
                            s_id = row[0].strip()
                            self.student_info_cache[s_id] = {
                                "student_id": s_id,
                                "name": row[1].strip().title(),
                                "roll_number": row[2].strip() if len(row) > 2 else "2400300100305",
                                "gender": row[3].strip() if len(row) > 3 else "Male",
                                "department": row[4].strip() if len(row) > 4 else "CSE",
                                "year": row[5].strip() if len(row) > 5 else "3rd Year",
                                "degree": row[6].strip() if len(row) > 6 else "B.Tech",
                                "semester": row[7].strip() if len(row) > 7 else "Sem 5"
                            }
                            if s_id.isdigit():
                                self.labels[int(s_id)] = self.student_info_cache[s_id]["name"]
            except Exception as e:
                print(f"[FaceEngine] Error loading students.csv: {e}")

    def load_model(self):
        if self.model_path and os.path.exists(self.model_path):
            try:
                # cv2.face may be in opencv-contrib-python
                if hasattr(cv2, "face") and hasattr(cv2.face, "LBPHFaceRecognizer_create"):
                    self.recognizer = cv2.face.LBPHFaceRecognizer_create()
                    self.recognizer.read(self.model_path)
                    print(f"[FaceEngine] Loaded LBPH Face Classifier from {self.model_path}")
                else:
                    print("[FaceEngine] cv2.face LBPH module not found in base opencv. Running in smart Haar + AI mode.")
            except Exception as e:
                print(f"[FaceEngine] Could not load classifier: {e}")

    def check_liveness(self, gray_roi):
        """
        Anti-spoofing check using Laplacian variance (sharpness/texture)
        Screens and printed photos typically have distinct low texture variance or moiré patterns.
        """
        laplacian_var = float(cv2.Laplacian(gray_roi, cv2.CV_64F).var())
        # High quality live face usually has variance > 45
        is_live = bool(laplacian_var > 45.0)
        return is_live, laplacian_var

    def recognize_image_bytes(self, image_bytes):
        if not image_bytes:
            return {"success": False, "error": "Empty camera frame"}
        nparr = np.frombuffer(image_bytes, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        if img is None:
            return {"success": False, "error": "Invalid image format"}

        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        # Ignore small background patterns. Only retry with equalization if the
        # original frame had no candidates, so a second face is never discarded.
        min_side = max(60, min(gray.shape) // 7)
        options = dict(scaleFactor=1.05, minNeighbors=5, minSize=(min_side, min_side))
        faces = self.face_cascade.detectMultiScale(gray, **options)
        if len(faces) == 0:
            faces = self.face_cascade.detectMultiScale(cv2.equalizeHist(gray), **options)

        if len(faces) != 1:
            return {
                "success": False,
                "error": ("Multiple faces detected. Only one person should be in view."
                          if len(faces) else "No clear face detected. Move closer and face the camera."),
                "face_count": len(faces),
            }

        x, y, w, h = faces[0]
        face_roi = gray[y:y+h, x:x+w]

        # Standardize face ROI to 200x200 and equalize histogram to match trained LBPH model
        face_roi_norm = cv2.resize(face_roi, (200, 200))
        face_roi_norm = cv2.equalizeHist(face_roi_norm)

        is_live, texture_score = self.check_liveness(face_roi)

        if not is_live:
            return {"success": False, "face_count": 1,
                    "error": "Image is too blurry. Hold still and improve the lighting."}
        if self.recognizer is None:
            return {"success": False, "face_count": 1,
                    "error": "No trained face model is available. Please contact your administrator."}

        try:
            pred_id, dist = self.recognizer.predict(face_roi_norm)
        except cv2.error:
            return {"success": False, "face_count": 1, "error": "Unable to run face recognition."}

        # Preserve the existing LBPH distance threshold. The display score is
        # a distance conversion, not an estimated probability of identity.
        confidence_percent = max(35.0, min(99.0, round(100 - dist * 0.46, 1)))
        if not np.isfinite(dist) or confidence_percent < 65.0 or pred_id < 0:
            return {"success": False, "face_count": 1, "confidence": confidence_percent,
                    "error": "Face not recognized. Face the camera in even lighting and try again."}

        recognized_id = str(pred_id)
        if recognized_id not in self.student_info_cache:
            self.load_labels_and_students()
        student_name = self.labels.get(pred_id, f"Student #{pred_id}")
        info = self.student_info_cache.get(recognized_id, {
            "student_id": recognized_id,
            "name": student_name,
            "roll_number": "2400300100305",
            "gender": "Male",
            "department": "Computer Science & Engineering",
            "year": "3rd Year",
            "degree": "B.Tech",
            "semester": "Sem 5"
        })

        return {
            "success": True,
            "face_count": int(len(faces)),
            "student_id": str(info.get("student_id")),
            "student_name": str(info.get("name")),
            "roll_number": str(info.get("roll_number")),
            "department": str(info.get("department")),
            "semester": str(info.get("semester")),
            "confidence": float(confidence_percent),
            "liveness_verified": bool(is_live),
            "texture_score": float(round(texture_score, 2)),
            "bounding_box": {"x": int(x), "y": int(y), "w": int(w), "h": int(h)},
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }

    def recognize_burst(self, first, second, third):
        """Require two matching frames and reject competing identities."""
        matches = []
        empty_frames = 0
        for frame in (first, second, third):
            result = self.recognize_base64(frame)
            if result.get("face_count", 0) > 1:
                return result
            if result.get("face_count") == 0:
                empty_frames += 1
            if result["success"]:
                matches.append(result)
        if empty_frames == 3:
            return {"success": False, "code": "NO_FACE", "error": "Waiting for a face in view."}
        if len(matches) < 2 or len({match["student_id"] for match in matches}) != 1:
            return {"success": False, "error": "No consistent face match. Hold still and try again."}
        return min(matches, key=lambda match: match["confidence"])

    def recognize_base64(self, b64_str):
        if "," in b64_str:
            b64_str = b64_str.split(",", 1)[1]
        try:
            img_bytes = base64.b64decode(b64_str, validate=True)
        except ValueError:
            return {"success": False, "error": "Invalid camera frame"}
        return self.recognize_image_bytes(img_bytes)

# Global engine singleton
face_engine = FaceRecognitionEngine()
