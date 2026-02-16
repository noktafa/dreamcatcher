"""Test PostgreSQL: connectivity, schema, data integrity."""

import pytest


@pytest.mark.postgresql
class TestPostgreSQLConnectivity:
    def test_connection_established(self, pg_connection):
        assert pg_connection.closed == 0

    def test_database_exists(self, pg_connection):
        cur = pg_connection.cursor()
        cur.execute("SELECT current_database()")
        db_name = cur.fetchone()[0]
        assert db_name == "banking_poc"
        cur.close()


@pytest.mark.postgresql
class TestPostgreSQLSchema:
    def test_orders_table_exists(self, pg_connection):
        cur = pg_connection.cursor()
        cur.execute("""
            SELECT EXISTS (
                SELECT FROM information_schema.tables
                WHERE table_name = 'orders'
            )
        """)
        assert cur.fetchone()[0] is True
        cur.close()

    def test_dead_letters_table_exists(self, pg_connection):
        cur = pg_connection.cursor()
        cur.execute("""
            SELECT EXISTS (
                SELECT FROM information_schema.tables
                WHERE table_name = 'dead_letters'
            )
        """)
        assert cur.fetchone()[0] is True
        cur.close()

    def test_orders_table_columns(self, pg_connection):
        cur = pg_connection.cursor()
        cur.execute("""
            SELECT column_name FROM information_schema.columns
            WHERE table_name = 'orders'
            ORDER BY ordinal_position
        """)
        columns = [row[0] for row in cur.fetchall()]
        expected = ["id", "correlation_id", "customer_id", "amount", "currency", "status", "source_server", "created_at", "processed_at"]
        for col in expected:
            assert col in columns, f"Missing column: {col}"
        cur.close()

    def test_dead_letters_table_columns(self, pg_connection):
        cur = pg_connection.cursor()
        cur.execute("""
            SELECT column_name FROM information_schema.columns
            WHERE table_name = 'dead_letters'
            ORDER BY ordinal_position
        """)
        columns = [row[0] for row in cur.fetchall()]
        expected = ["id", "correlation_id", "payload", "error_message", "retry_count", "created_at"]
        for col in expected:
            assert col in columns, f"Missing column: {col}"
        cur.close()

    def test_orders_correlation_id_index_exists(self, pg_connection):
        cur = pg_connection.cursor()
        cur.execute("""
            SELECT indexname FROM pg_indexes
            WHERE tablename = 'orders' AND indexname = 'idx_orders_correlation_id'
        """)
        assert cur.fetchone() is not None, "Index idx_orders_correlation_id not found"
        cur.close()

    def test_orders_customer_id_index_exists(self, pg_connection):
        cur = pg_connection.cursor()
        cur.execute("""
            SELECT indexname FROM pg_indexes
            WHERE tablename = 'orders' AND indexname = 'idx_orders_customer_id'
        """)
        assert cur.fetchone() is not None, "Index idx_orders_customer_id not found"
        cur.close()

    def test_orders_created_at_index_exists(self, pg_connection):
        cur = pg_connection.cursor()
        cur.execute("""
            SELECT indexname FROM pg_indexes
            WHERE tablename = 'orders' AND indexname = 'idx_orders_created_at'
        """)
        assert cur.fetchone() is not None, "Index idx_orders_created_at not found"
        cur.close()


@pytest.mark.postgresql
class TestPostgreSQLConfig:
    def test_listen_addresses_is_all(self, infra):
        from utils.ssh_client import ssh_exec
        _, stdout, _ = ssh_exec(
            infra.POSTGRESQL_PUBLIC_IP,
            "sudo -u postgres psql -t -c \"SHOW listen_addresses;\""
        )
        assert "*" in stdout

    def test_vpc_access_allowed(self, infra):
        """Verify pg_hba.conf allows VPC connections."""
        from utils.ssh_client import ssh_exec
        _, stdout, _ = ssh_exec(
            infra.POSTGRESQL_PUBLIC_IP,
            "cat /etc/postgresql/16/main/pg_hba.conf"
        )
        assert "10.10.0.0/16" in stdout
