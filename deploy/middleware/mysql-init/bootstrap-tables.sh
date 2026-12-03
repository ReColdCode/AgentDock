#!/usr/bin/env bash
# 一次性建表（DDL 用 root；应用账号 agentdock_app 仅 DML——权限分离原则）
# 之后 platform lifespan 的 create_all 因表已存在而空转，不再需要 DDL
set -euo pipefail
cd "$(dirname "$0")/../../platform"

ROOTPWD=$(grep -oP '(?<=MYSQL_ROOT_PASSWORD=).*' ../middleware/.env)
export ROOTPWD

.venv/bin/python - <<'PYEOF'
import asyncio
import os

from sqlalchemy.ext.asyncio import create_async_engine

from app.models import Base


async def main() -> None:
    url = f"mysql+aiomysql://root:{os.environ['ROOTPWD']}@192.168.6.97:13306/agentdock"
    eng = create_async_engine(url)
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)  # checkfirst：已存在即跳过
    await eng.dispose()
    print("TABLES_CREATED")


asyncio.run(main())
PYEOF
