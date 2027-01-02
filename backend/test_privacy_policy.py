import os
import unittest
from datetime import datetime
from unittest.mock import patch

from backend import app as backend_app


class PrivacyPolicyTests(unittest.TestCase):
    def setUp(self):
        self.client = backend_app.app.test_client()
        self.cleanup_patch = patch.object(
            backend_app,
            "purger_auth_temporaire_periodiquement",
            return_value=None,
        )
        self.cleanup_patch.start()

    def tearDown(self):
        self.cleanup_patch.stop()

    def test_policy_uses_verified_retention_defaults_and_stays_noindex(self):
        with patch.dict(
            os.environ,
            {
                "LIFTELY_DATA_CONTROLLER": "Test Controller",
                "LIFTELY_DATA_CONTROLLER_ADDRESS": "Test address",
                "LIFTELY_PRIVACY_CONTACT": "privacy@example.invalid",
                "LIFTELY_HOSTING_REGION": "Oregon, USA",
                "LIFTELY_HOSTING_PROVIDER": "Render",
                "LIFTELY_EMAIL_PROVIDER": "Brevo",
                "LIFTELY_LOG_RETENTION": "",
                "LIFTELY_BACKUP_RETENTION": "",
                "LIFTELY_PRIVACY_APPROVED": "",
            },
            clear=True,
        ):
            response = self.client.get("/privacy")

        self.assertEqual(response.status_code, 200)
        page = response.get_data(as_text=True)
        self.assertIn('content="noindex,nofollow"', page)
        self.assertIn("Render Hobby : 7 jours", page)
        self.assertIn("Supabase Free : 1 jour", page)
        self.assertIn("Archives PostgreSQL chiffrées GitHub Actions : 7 jours", page)
        self.assertIn("validation finale du responsable", page)

    def test_policy_only_becomes_indexable_after_explicit_approval(self):
        with patch.dict(
            os.environ,
            {
                "LIFTELY_DATA_CONTROLLER": "Test Controller",
                "LIFTELY_DATA_CONTROLLER_ADDRESS": "Test address",
                "LIFTELY_PRIVACY_CONTACT": "privacy@example.invalid",
                "LIFTELY_HOSTING_REGION": "Oregon, USA",
                "LIFTELY_HOSTING_PROVIDER": "Render",
                "LIFTELY_EMAIL_PROVIDER": "Brevo",
                "LIFTELY_PRIVACY_APPROVED": "true",
            },
            clear=True,
        ):
            response = self.client.get("/privacy")

        self.assertEqual(response.status_code, 200)
        page = response.get_data(as_text=True)
        self.assertIn('content="index,follow"', page)
        self.assertNotIn("Configuration requise avant le lancement", page)


if __name__ == "__main__":
    unittest.main()
