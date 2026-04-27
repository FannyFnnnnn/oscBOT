#!/usr/bin/env python3
"""
简单的异步数据库性能测试
"""
import asyncio
import time
import aiosqlite
import os

async def simple_db_test():
    """简单的异步数据库测试"""
    print("🔄 初始化数据库...")

    # 确保日志目录存在
    os.makedirs('logs', exist_ok=True)

    # 创建数据库连接
    db = await aiosqlite.connect('logs/bot.db')
    db.row_factory = aiosqlite.Row

    # 启用优化设置
    await db.execute('PRAGMA journal_mode=WAL')
    await db.execute('PRAGMA synchronous=NORMAL')
    await db.execute('PRAGMA cache_size=-64000')

    # 创建测试表
    await db.execute('CREATE TABLE IF NOT EXISTS test_users (id INTEGER PRIMARY KEY, name TEXT)')
    await db.commit()

    print("⚡ 开始性能测试...")

    # 执行多个并发查询
    async def test_query(n):
        start = time.time()
        async with db.cursor() as cursor:
            await cursor.execute('SELECT COUNT(*) FROM test_users')
            result = await cursor.fetchone()
        end = time.time()
        return end - start

    # 并发执行10个查询
    tasks = [test_query(i) for i in range(10)]
    times = await asyncio.gather(*tasks)

    total_time = sum(times)
    avg_time = total_time / len(times)
    max_time = max(times)
    min_time = min(times)

    print("\n📊 异步数据库性能测试结果:")
    print(f"总时间: {total_time:.4f}秒")
    print(f"平均时间: {avg_time:.4f}秒")
    print(f"最长时间: {max_time:.4f}秒")
    print(f"最短时间: {min_time:.4f}秒")
    print("\n✅ 测试完成！")
    # 关闭连接
    await db.close()

if __name__ == '__main__':
    asyncio.run(simple_db_test())