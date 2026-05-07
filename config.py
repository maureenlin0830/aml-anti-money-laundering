from ClientTools.amlLogging import get_logger
import pymysql


# 通过环境变量控制日志级别
LOG_LEVEL = "WARNING"  # 目前调试，用INFO，实际工作可设为WARNING

AML_logger = get_logger(
    name="AML_logger",
    msglevel=LOG_LEVEL,
    filename="AML_logger.log"
)


class AMLConfig:
    #配置OPENAI_API_KEY /OPENAI_BASE_URL ，根据项目修改成自己的
    OPENAI_API_KEY = "OPENAI_API_KEY"#根据项目修改成自己的
    OPENAI_BASE_URL = "OPENAI_BASE_URL"#根据项目修改成自己的

    # Embedding模型配置
    EMBEDDING_MODEL = {
        "model": "ollama:quentinz/bge-large-zh-v1.5",
        "base_url": "http://localhost:11434/",
    }
    model_config={
        "VECTOR_DIM":"1024"
    }
    # LLM模型配置
    LLM_MODEL = {
        "model": "qwen2.5:7b-instruct",
        "model_provider": "ollama",
        "base_url": "http://localhost:11434/"
    }
    # GPT-4.1 Mini（速度快，成本低）
    GPT41_MINI = {
        "model": "gpt-4.1-mini",
        "model_provider": "openai",
        "api_key": OPENAI_API_KEY,
        "base_url": OPENAI_BASE_URL,
        "temperature": 0
    }
    # ========== MySQL ==========
    MYSQL_CONFIG = {
        "host": "host", #改为真实的host
        "user": "root",
        "password": "password",#改为真实的password
        "database": "database",#改为真实的database
        "port": 3306
    }
    # ========== Redis ==========
    REDIS_CONFIG = {
        "host": "localhost",
        "port": 6379,
        "password": None,  # 没有密码就填 None
        "db": 0
    }


def get_db_connection():
    cfg = AMLConfig.MYSQL_CONFIG

    return pymysql.connect(
        host=cfg["host"],
        user=cfg["user"],
        password=cfg["password"],
        database=cfg["database"],
        port=cfg["port"],
        charset='utf8mb4',
        cursorclass=pymysql.cursors.DictCursor
    )

