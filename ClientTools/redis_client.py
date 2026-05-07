
import redis
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import AML_logger


class RedisClient:
    def __init__(self, host: str = "localhost", port: int = 6379, db: int = 0):
        """初始化 Redis 客户端"""
        self.client = redis.Redis(
            host=host,
            port=port,
            db=db,
            decode_responses=True
        )
        # 测试连接
        try:
            self.client.ping()
            AML_logger.info(f"Redis 连接成功: {host}:{port}")
        except Exception as e:
            AML_logger.error(f"Redis 连接失败: {e}")
            raise

    # ========== 列表操作（对话历史用）==========
    # 管道请求，减少io
    def pipeline(self):
        """获取 pipeline 对象"""
        return self.client.pipeline()
    def lpush(self, key: str, value: str):
        """左侧推入数据（最新消息在左边）"""
        return self.client.lpush(key, value)

    def lrange(self, key: str, start: int, end: int):
        """获取列表范围内的数据"""
        return self.client.lrange(key, start, end)

    def ltrim(self, key: str, start: int, end: int):
        """截断列表，只保留指定范围的数据"""
        return self.client.ltrim(key, start, end)

    def expire(self, key: str, ttl: int = 1800):
        """设置过期时间（秒）"""
        return self.client.expire(key, ttl)

    def delete(self, key: str):
        """删除键"""
        return self.client.delete(key)

    def keys(self, pattern: str = "*"):
        """获取匹配的键（测试用）"""
        return self.client.keys(pattern)

    def exists(self, key: str) -> bool:
        """检查键是否存在"""
        return self.client.exists(key) > 0

    # ========== 哈希表操作（FAQ 向量用）==========
    def hset(self, name: str, key: str = None, value: str = None, mapping: dict = None):
        """
        设置哈希表
        用法1: hset("key", "field", "value")
        用法2: hset("key", mapping={"field1": "val1", "field2": "val2"})
        """
        if mapping is not None:
            return self.client.hset(name, mapping=mapping)
        else:
            return self.client.hset(name, key, value)

    def hget(self, name: str, key: str):
        """获取哈希表某个字段的值"""
        return self.client.hget(name, key)

    def hgetall(self, name: str):
        """获取整个哈希表的所有字段"""
        return self.client.hgetall(name)

    def hdel(self, name: str, *keys):
        """删除哈希表的字段"""
        return self.client.hdel(name, *keys)

    # ========== 字符串操作（简单 KV）==========
    def set(self, key: str, value: str, ex: int = None, ttl: int = None):
        """设置字符串键值对"""
        # 兼容 ttl 参数
        expire = ex if ex is not None else ttl
        if expire:
            return self.client.set(key, value, ex=expire)
        else:
            return self.client.set(key, value)

    def get(self, key: str):
        """获取字符串值"""
        return self.client.get(key)

    def incr(self, key: str):
        """原子递增"""
        return self.client.incr(key)


redis_client = RedisClient()

