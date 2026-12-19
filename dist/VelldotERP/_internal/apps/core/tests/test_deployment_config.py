from django.test import SimpleTestCase

from config.settings import database_from_url


class DatabaseUrlConfigurationTests(SimpleTestCase):
    def test_postgresql_url_preserves_tls_and_connection_options(self):
        database = database_from_url(
            "postgresql://sora:p%40ss@db.example:5432/velldot"
            "?sslmode=require&sslrootcert=%2Fhome%2Fsora%2Froot.crt"
            "&application_name=velldot"
        )

        self.assertEqual(database["PASSWORD"], "p@ss")
        self.assertEqual(database["OPTIONS"]["sslmode"], "require")
        self.assertEqual(
            database["OPTIONS"]["sslrootcert"],
            "/home/sora/root.crt",
        )
        self.assertEqual(database["OPTIONS"]["application_name"], "velldot")
        self.assertEqual(database["OPTIONS"]["connect_timeout"], 5)
