
import unittest

from services.evidence_service import (
    detect_requested_attributes,
    is_missing_named_entity,
    find_missing_attributes,
)


class TestEvidenceValidation(unittest.TestCase):

    def test_detect_rental(self):

        result = detect_requested_attributes(
            "What is the monthly rental?"
        )

        self.assertIn("monthly_rental", result)

    def test_detect_warranty(self):

        result = detect_requested_attributes(
            "What is the router warranty?"
        )

        self.assertIn("router_warranty", result)

    def test_detect_speed(self):

        result = detect_requested_attributes(
            "What is the maximum download speed?"
        )

        self.assertIn("download_speed", result)

    def test_unknown_package(self):

        result = is_missing_named_entity(
            "What is the monthly rental for Galaxy Ultra 2099?",
            {"matched_entities": []}
        )

        self.assertTrue(result)

    def test_unknown_package_speed(self):

        result = is_missing_named_entity(
            "What is the maximum download speed of SuperNet Ultra 2099?",
            {"matched_entities": []}
        )

        self.assertTrue(result)

    def test_known_package(self):

        result = is_missing_named_entity(
            "What is the monthly rental for Alpha Connect 2026?",
            {
                "matched_entities": [
                    "Alpha Connect 2026"
                ]
            }
        )

        self.assertFalse(result)

    def test_general_website_question(self):

        result = is_missing_named_entity(
            "What does the Python website say about Python?",
            {"matched_entities": []}
        )

        self.assertFalse(result)

    def test_missing_warranty(self):

        chunks = [
            {
                "text": (
                    "The package includes a free router. "
                    "Minimum contract period: 12 months."
                )
            }
        ]

        result = find_missing_attributes(
            "What is the router warranty?",
            chunks
        )

        self.assertIn("router_warranty", result)

    def test_available_warranty(self):

        chunks = [
            {"text": "Router Warranty: 18 months"}
        ]

        result = find_missing_attributes(
            "What is the router warranty?",
            chunks
        )

        self.assertEqual(result, [])

    def test_available_speed(self):

        chunks = [
            {"text": "Maximum Download Speed: 75 Mbps"}
        ]

        result = find_missing_attributes(
            "What is the maximum download speed?",
            chunks
        )

        self.assertEqual(result, [])

    def test_available_support_code(self):

        chunks = [
            {
                "text": (
                    "Customer Support Reference Code: "
                    "ZIM-RAG-7821"
                )
            }
        ]

        result = find_missing_attributes(
            "What is the support code?",
            chunks
        )

        self.assertEqual(result, [])

    def test_unstructured_question(self):

        result = find_missing_attributes(
            "Explain what Python is.",
            [{"text": "Python is a programming language."}]
        )

        self.assertEqual(result, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
