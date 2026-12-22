from django.db import migrations

# 這幾張表在正式資料庫多了 source / synced_at 欄位（先前同步實驗遺留，程式碼與 migration 都沒有）。
# 欄位是 NOT NULL 且沒有預設值，會讓 seed_demo 新增車站／班次時失敗；這裡統一移除，讓 DB schema 與模型一致。
SYNC_TABLES = ["railway_station", "railway_traintype", "railway_train", "railway_trip", "railway_farerule"]


def drop_orphan_columns(apps, schema_editor):
    # 僅 PostgreSQL 正式資料庫有此殘留；SQLite 緊急模式直接略過
    if schema_editor.connection.vendor != "postgresql":
        return
    with schema_editor.connection.cursor() as cursor:
        for table in SYNC_TABLES:
            cursor.execute(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_schema = 'public' AND table_name = %s AND column_name IN ('source', 'synced_at')",
                [table],
            )
            existing = {row[0] for row in cursor.fetchall()}
            for column in ("source", "synced_at"):
                if column in existing:
                    cursor.execute(f'ALTER TABLE "{table}" DROP COLUMN "{column}"')


def restore_orphan_columns(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    with schema_editor.connection.cursor() as cursor:
        for table in SYNC_TABLES:
            cursor.execute(
                f'ALTER TABLE "{table}" ADD COLUMN IF NOT EXISTS "source" varchar(32) NOT NULL DEFAULT \'demo\''
            )
            cursor.execute(
                f'ALTER TABLE "{table}" ADD COLUMN IF NOT EXISTS "synced_at" timestamptz NULL'
            )


class Migration(migrations.Migration):
    dependencies = [
        ("railway", "0002_feedback_uievent"),
    ]

    operations = [
        migrations.RunPython(drop_orphan_columns, restore_orphan_columns),
    ]
