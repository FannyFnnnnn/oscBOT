#!/usr/bin/env python3
"""
数据库性能测试脚本
测试异步数据库操作的性能
"""
import asyncio
import time
import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from bot import init_db, db_pool

async def test_db_performance():
    """测试数据库并发性能"""
    print("🔄 初始化数据库...")
    await init_db()

    print("⚡ 开始数据库性能测试...")

    # 测试并发查询性能
    async def concurrent_query(query_id):
        start = time.time()
        try:
            async with db_pool.cursor() as cursor:
                await cursor.execute('SELECT COUNT(*) FROM users')
                result = await cursor.fetchone()
            end = time.time()
            return end - start, result[0] if result else 0
        except Exception as e:
            end = time.time()
            return end - start, f"Error: {e}"

    # 执行10个并发查询
    tasks = [concurrent_query(i) for i in range(10)]
    results = await asyncio.gather(*tasks)

    total_time = sum(r[0] for r in results)
    avg_time = total_time / len(results)
    max_time = max(r[0] for r in results)
    min_time = min(r[0] for r in results)

    print("\n📊 性能测试结果:")
    print(f"总时间: {total_time:.4f}秒")
    print(f"平均时间: {avg_time:.4f}秒")
    print(f"最长时间: {max_time:.4f}秒")
    print(f"最短时间: {min_time:.4f}秒")

    success = all(not isinstance(r[1], str) or not r[1].startswith("Error") for r in results)
    print(f"\n✅ 所有查询成功！" if success else "❌ 部分查询失败")
    # 关闭数据库连接
    if db_pool:
        await db_pool.close()

if __name__ == '__main__':
    asyncio.run(test_db_performance())