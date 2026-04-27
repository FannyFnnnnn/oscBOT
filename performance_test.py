import asyncio
import time
import aiosqlite
import sqlite3

async def async_db_test():
    """测试异步数据库性能"""
    start_time = time.time()

    async with aiosqlite.connect('logs/bot.db') as db:
        db.row_factory = aiosqlite.Row

        # 执行多个并发查询
        tasks = []
        for i in range(10):
            tasks.append(db.execute('SELECT COUNT(*) FROM users'))

        results = await asyncio.gather(*tasks)
        counts = [await result.fetchone() for result in results]

    async_time = time.time() - start_time
    print(f"异步数据库测试完成，耗时: {async_time:.4f}秒")
    return async_time

def sync_db_test():
    """测试同步数据库性能"""
    start_time = time.time()

    for i in range(10):
        conn = sqlite3.connect('logs/bot.db')
        c = conn.cursor()
        c.execute('SELECT COUNT(*) FROM users')
        c.fetchone()
        conn.close()

    sync_time = time.time() - start_time
    print(f"同步数据库测试完成，耗时: {sync_time:.4f}秒")
    return sync_time

async def main():
    print("数据库性能对比测试")
    print("=" * 50)

    async_time = await async_db_test()
    sync_time = sync_db_test()

    print(f"\n性能提升: {sync_time/async_time:.2f}倍")
    print(f"异步比同步快: {sync_time - async_time:.4f}秒")

if __name__ == '__main__':
    asyncio.run(main())