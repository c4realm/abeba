from django.db import migrations

TABLES = ("money_ledgerentry", "audit_auditevent", "audit_securityevent")


def install_triggers(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    schema_editor.execute(
        """
        CREATE OR REPLACE FUNCTION abeba_forbid_mutation() RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION 'append-only table: % on % is forbidden', TG_OP, TG_TABLE_NAME;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    for table in TABLES:
        schema_editor.execute(
            f"""
            DROP TRIGGER IF EXISTS {table}_append_only ON {table};
            CREATE TRIGGER {table}_append_only
                BEFORE UPDATE OR DELETE ON {table}
                FOR EACH ROW EXECUTE FUNCTION abeba_forbid_mutation();
            """
        )


def remove_triggers(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    for table in TABLES:
        schema_editor.execute(f"DROP TRIGGER IF EXISTS {table}_append_only ON {table};")
    schema_editor.execute("DROP FUNCTION IF EXISTS abeba_forbid_mutation();")


class Migration(migrations.Migration):
    dependencies = [
        ("audit", "0002_securityevent_and_more"),
        ("money", "0004_ledgerentry_money_ledge_group_i_374070_idx"),
    ]

    operations = [
        migrations.RunPython(install_triggers, reverse_code=remove_triggers),
    ]
