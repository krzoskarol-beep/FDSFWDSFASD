"""Klucz konta usługi: czytelne błędy zamiast stack trace i brak wycieku klucza w wyjściu."""
import contextlib
import io
import json
import os
import tempfile
import unittest
from unittest import mock

import wyslij_push as wp

PRIVATE_KEY = "-----BEGIN PRIVATE KEY-----\nTO-JEST-TAJNE-NIE-WYPISYWAC\n-----END PRIVATE KEY-----\n"


class KontoUslugiTest(unittest.TestCase):

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.dir.cleanup()

    def write(self, name, content, mode=0o600):
        path = os.path.join(self.dir.name, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(content if isinstance(content, str) else json.dumps(content))
        os.chmod(path, mode)
        return path

    def sa(self, **extra):
        info = {"type": "service_account", "project_id": "projekt-x", "client_email": "bot@projekt-x.iam.gserviceaccount.com",
                "private_key": PRIVATE_KEY, "token_uri": "https://oauth2.googleapis.com/token"}
        info.update(extra)
        return self.write("firebase-sa.json", info)

    def run_main(self, argv, env=None):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ, env or {}, clear=False), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = wp.main(argv)
        text = out.getvalue() + err.getvalue()
        self.assertNotIn("Traceback", text)
        self.assertNotIn("TO-JEST-TAJNE", text)
        self.assertNotIn("klucz-aplikacji", text)
        return code, text

    def test_brak_sciezki(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("GOOGLE_APPLICATION_CREDENTIALS", None)
            code, text = self.run_main(["--secret", "klucz-aplikacji", "--token", "t"])
        self.assertEqual(wp.EXIT_CONFIG, code)
        self.assertIn("GOOGLE_APPLICATION_CREDENTIALS", text)
        self.assertIn("Konto serwisowe", text)

    def test_nie_ma_pliku(self):
        missing = os.path.join(self.dir.name, "nie-ma.json")
        code, text = self.run_main(["--sa", missing, "--secret", "klucz-aplikacji", "--token", "t"])
        self.assertEqual(wp.EXIT_CONFIG, code)
        self.assertIn(f"Nie ma pliku konta usługi: {missing}", text)

    def test_zly_json_i_zly_typ(self):
        bad = self.write("zly.json", "{to nie json")
        code, text = self.run_main(["--sa", bad, "--secret", "klucz-aplikacji", "--token", "t"])
        self.assertEqual(wp.EXIT_CONFIG, code)
        self.assertIn("nie jest poprawnym JSON-em", text)

        google_services = self.write("google-services.json", {"project_info": {"project_id": "x"}})
        code, text = self.run_main(["--sa", google_services, "--secret", "klucz-aplikacji", "--token", "t"])
        self.assertEqual(wp.EXIT_CONFIG, code)
        self.assertIn("To nie jest klucz konta usługi", text)

    def test_sciezka_ze_zmiennej_srodowiskowej_i_project_id_z_pliku(self):
        path = self.sa()
        self.assertEqual("projekt-x", wp.load_service_account(path)["project_id"])
        # Brak tokenu FCM kończy się na kolejnym kroku, więc plik z GOOGLE_APPLICATION_CREDENTIALS został przyjęty.
        no_token = os.path.join(self.dir.name, "fcm_token.json")
        code, text = self.run_main(["--secret", "klucz-aplikacji", "--token-file", no_token],
                                   env={"GOOGLE_APPLICATION_CREDENTIALS": path})
        self.assertEqual(wp.EXIT_CONFIG, code)
        self.assertIn("Brak tokenu FCM", text)

    def test_uszkodzony_klucz_bez_stack_trace(self):
        path = self.sa()
        code, text = self.run_main(["--sa", path, "--secret", "klucz-aplikacji", "--token", "t"])
        # bez google-auth: prośba o instalację; z google-auth: klucz nie do wczytania — zawsze kod 1, bez wycieku
        self.assertEqual(wp.EXIT_CONFIG, code)
        self.assertTrue("google-auth" in text or "Nie da się wczytać klucza" in text, text)

    def test_ostrzezenie_o_uprawnieniach(self):
        msgs = []
        wp.warn_if_too_open(self.write("a-sa.json", "{}", mode=0o644), msgs.append)
        self.assertEqual(1, len(msgs))
        self.assertIn("chmod 600", msgs[0])
        msgs.clear()
        wp.warn_if_too_open(self.write("b-sa.json", "{}", mode=0o600), msgs.append)
        self.assertEqual([], msgs)

    def test_brak_klucza_aplikacji(self):
        os.environ.pop("GPSNZ_SECRET", None)
        code, text = self.run_main(["--sa", self.sa(), "--token", "t"])
        self.assertEqual(wp.EXIT_CONFIG, code)
        self.assertIn("--secret", text)


if __name__ == "__main__":
    unittest.main()
