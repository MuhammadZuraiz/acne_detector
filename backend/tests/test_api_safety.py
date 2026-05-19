import asyncio
import io
import sys
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image


BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import main  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402


def make_png(width=16, height=16):
    image = Image.new("RGB", (width, height), color=(240, 220, 200))
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return buf.getvalue()


class FakeService:
    def __init__(self):
        self.run_calls = []
        self.pdf_calls = []
        self.run_result = {"lesion_count": 0, "severity": "Clear"}

    def run(self, *args, **kwargs):
        self.run_calls.append((args, kwargs))
        return self.run_result

    def generate_pdf(self, *args, **kwargs):
        self.pdf_calls.append((args, kwargs))
        return b"%PDF-1.4\n%fake\n"


class ApiSafetyTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(main.app)
        self.service = FakeService()
        self.previous_service = main.svc
        main.svc = self.service

    def tearDown(self):
        main.svc = self.previous_service

    def test_analyze_rejects_non_image_content_type(self):
        response = self.client.post(
            "/analyze",
            files={"image": ("note.txt", b"not an image", "text/plain")},
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("JPG or PNG", response.json()["detail"])
        self.assertEqual(self.service.run_calls, [])

    def test_analyze_rejects_empty_image_upload(self):
        response = self.client.post(
            "/analyze",
            files={"image": ("empty.png", b"", "image/png")},
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("empty", response.json()["detail"])
        self.assertEqual(self.service.run_calls, [])

    def test_analyze_rejects_upload_over_size_limit(self):
        with patch.object(main, "MAX_UPLOAD_BYTES", 4):
            response = self.client.post(
                "/analyze",
                files={"image": ("large.png", b"12345", "image/png")},
            )

        self.assertEqual(response.status_code, 413)
        self.assertEqual(self.service.run_calls, [])

    def test_analyze_rejects_image_over_pixel_limit(self):
        with patch.object(main, "MAX_IMAGE_PIXELS", 10):
            response = self.client.post(
                "/analyze",
                files={"image": ("large-pixels.png", make_png(4, 4), "image/png")},
            )

        self.assertEqual(response.status_code, 413)
        self.assertEqual(self.service.run_calls, [])

    def test_analyze_accepts_valid_image_and_calls_service(self):
        response = self.client.post(
            "/analyze",
            files={"image": ("face.png", make_png(), "image/png")},
            data={"conf": "0.55", "iou": "0.35"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["severity"], "Clear")
        self.assertEqual(len(self.service.run_calls), 1)
        _, kwargs = self.service.run_calls[0]
        self.assertEqual(kwargs["conf"], 0.55)
        self.assertEqual(kwargs["iou"], 0.35)

    def test_analyze_offloads_analysis_work(self):
        calls = []

        async def fake_run_in_threadpool(func, *args, **kwargs):
            calls.append(getattr(func, "__name__", repr(func)))
            return func(*args, **kwargs)

        with patch.object(main, "run_in_threadpool", new=fake_run_in_threadpool):
            response = self.client.post(
                "/analyze",
                files={"image": ("face.png", make_png(), "image/png")},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(calls, ["run"])

    def test_report_passes_conf_threshold_to_pdf_generator(self):
        response = self.client.post(
            "/report",
            files={"image": ("face.png", make_png(), "image/png")},
            data={"conf": "0.65", "iou": "0.45", "skin_type": "oily"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["content-type"], "application/pdf")
        self.assertEqual(len(self.service.pdf_calls), 1)
        _, kwargs = self.service.pdf_calls[0]
        self.assertEqual(kwargs["conf_threshold"], 0.65)

    def test_report_offloads_analysis_and_pdf_work(self):
        calls = []

        async def fake_run_in_threadpool(func, *args, **kwargs):
            calls.append(getattr(func, "__name__", repr(func)))
            return func(*args, **kwargs)

        with patch.object(main, "run_in_threadpool", new=fake_run_in_threadpool):
            response = self.client.post(
                "/report",
                files={"image": ("face.png", make_png(), "image/png")},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(calls, ["run", "generate_pdf"])

    def test_report_returns_validation_error_before_pdf_for_guard_error(self):
        self.service.run_result = {"error": "Image resolution too low."}

        response = self.client.post(
            "/report",
            files={"image": ("face.png", make_png(), "image/png")},
        )

        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["detail"], "Image resolution too low.")
        self.assertEqual(self.service.pdf_calls, [])

    def test_ingredients_analyse_requires_array_of_strings(self):
        response = self.client.post(
            "/ingredients/analyse",
            data={"ingredients": '"not a list"'},
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("JSON array of strings", response.json()["detail"])

    def test_inference_gate_limits_concurrent_work(self):
        async def exercise():
            previous_semaphore = main._inference_semaphore
            main._inference_semaphore = asyncio.Semaphore(1)
            active = 0
            max_active = 0
            lock = threading.Lock()

            def work():
                nonlocal active, max_active
                with lock:
                    active += 1
                    max_active = max(max_active, active)
                time.sleep(0.03)
                with lock:
                    active -= 1
                return "ok"

            try:
                results = await asyncio.gather(
                    main._run_with_inference_limit(work),
                    main._run_with_inference_limit(work),
                )
            finally:
                main._inference_semaphore = previous_semaphore

            return results, max_active

        results, max_active = asyncio.run(exercise())

        self.assertEqual(results, ["ok", "ok"])
        self.assertEqual(max_active, 1)


if __name__ == "__main__":
    unittest.main()
