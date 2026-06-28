from sqlalchemy import text
from src.db.postgresql_driver import get_engine
from src.utils.logger import logger

def create_chat_tables():
    """
    Creates the necessary tables for storing chat history in PostgreSQL.
    """
    logger.info("Initializing chat memory tables...")
    
    # SQL to create the chat_messages table
    # We use UUID for message_id to match the python uuid4
    # session_id is indexed for fast retrieval of history
    create_table_query = """
    CREATE TABLE IF NOT EXISTS chat_messages (
        message_id UUID PRIMARY KEY,
        session_id TEXT NOT NULL,
        type TEXT NOT NULL CHECK (type IN ('human', 'ai', 'system')),
        content TEXT NOT NULL,
        created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT (NOW() AT TIME ZONE 'utc')
    );
    
    CREATE INDEX IF NOT EXISTS idx_chat_messages_session_id ON chat_messages(session_id);
    CREATE INDEX IF NOT EXISTS idx_chat_messages_created_at ON chat_messages(created_at);

    CREATE TABLE IF NOT EXISTS sessions (
        session_id UUID PRIMARY KEY,
        created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT (NOW() AT TIME ZONE 'utc'),
        last_active_at TIMESTAMP WITHOUT TIME ZONE DEFAULT (NOW() AT TIME ZONE 'utc')
    );
    """
    
    try:
        with get_engine().begin() as connection:
            connection.execute(text(create_table_query))
        logger.info("Chat memory tables created successfully.")
    except Exception as e:
        logger.error(f"Error creating chat memory tables: {e}")
        raise

if __name__ == "__main__":
    create_chat_tables()
