import unittest

from backend.db_compat import validate_postgres_dsn


class SupabasePoolerDsnTests(unittest.TestCase):
    def test_rejects_plain_postgres_username_for_shared_pooler(self):
        dsn = "postgresql://postgres:dummy@aws-0-eu-west-2.pooler.supabase.com:5432/postgres"
        with self.assertRaisesRegex(ValueError, r"postgres\\.<project-ref>"):
            validate_postgres_dsn(dsn)

    def test_accepts_project_qualified_username_for_shared_pooler(self):
        dsn = "postgresql://postgres.hzeggvylikhxpktbznqf:dummy@aws-0-eu-west-2.pooler.supabase.com:5432/postgres"
        validate_postgres_dsn(dsn)

    def test_allows_plain_postgres_username_for_direct_connection(self):
        dsn = "postgresql://postgres:dummy@db.hzeggvylikhxpktbznqf.supabase.co:5432/postgres"
        validate_postgres_dsn(dsn)

    def test_empty_dsn_is_a_noop(self):
        validate_postgres_dsn("")


if __name__ == "__main__":
    unittest.main()
