from django.test import SimpleTestCase, override_settings

from password_manager.crypto import DecryptionError, decrypt, encrypt


class CryptoTests(SimpleTestCase):
    @override_settings(PASSWORD_MANAGER_KEY="")
    def test_round_trip_with_derived_key(self):
        token = encrypt("s3cret")
        self.assertNotIn("s3cret", token)
        self.assertEqual(decrypt(token), "s3cret")

    def test_old_values_survive_new_dedicated_key(self):
        with override_settings(PASSWORD_MANAGER_KEY=""):
            old = encrypt("before")
        with override_settings(PASSWORD_MANAGER_KEY="dedicated"):
            new = encrypt("after")
            self.assertTrue(new.startswith("pm1:"))
            self.assertEqual(decrypt(old), "before")
            self.assertEqual(decrypt(new), "after")

    def test_wrong_key_fails(self):
        with override_settings(PASSWORD_MANAGER_KEY="one"):
            token = encrypt("value")
        with override_settings(PASSWORD_MANAGER_KEY="two"):
            with self.assertRaises(DecryptionError):
                decrypt(token)
