from typing import List
from sqlalchemy import text
from src.db.postgresql_driver import get_engine
from src.models.memory_DB import ChatMessage
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, SystemMessage
from src.utils.logger import logger

class ChatMemoryService:
    @staticmethod
    def get_chat_history(session_id: str) -> List[BaseMessage]:
        """
        Retrieves chat history for a given session_id from the database.
        Returns a list of LangChain message objects.
        """
        query = """
        SELECT session_id, message_id, type, content, created_at
        FROM chat_messages
        WHERE session_id = :session_id
        ORDER BY created_at ASC
        """
        
        messages = []
        try:
            with get_engine().connect() as connection:
                result = connection.execute(text(query), {"session_id": session_id})
                rows = result.fetchall()
                
                for row in rows:
                    # Using the Pydantic model to validation and conversion
                    chat_msg = ChatMessage(
                        session_id=row[0],
                        message_id=str(row[1]),
                        type=row[2],
                        content=row[3],
                        created_at=row[4]
                    )
                    messages.append(chat_msg.to_langchain_object())
                    
        except Exception as e:
            logger.error(f"Failed to retrieve chat history for session {session_id}: {e}")
            return []
            
        return messages

    @staticmethod
    def add_message(session_id: str, message: BaseMessage):
        """
        Persists a LangChain message object to the database.
        """
        try:
            # Convert LangChain message to our Pydantic model
            # This handles type detection and UUID generation
            chat_msg = ChatMessage.from_langchain_object(message, session_id)
            
            insert_query = """
            INSERT INTO chat_messages (message_id, session_id, type, content, created_at)
            VALUES (:message_id, :session_id, :type, :content, :created_at)
            """
            
            with get_engine().begin() as connection:
                connection.execute(text(insert_query), {
                    "message_id": chat_msg.message_id,
                    "session_id": chat_msg.session_id,
                    "type": chat_msg.type,
                    "content": chat_msg.content,
                    "created_at": chat_msg.created_at
                })
                
        except Exception as e:
            logger.error(f"Failed to save message for session {session_id}: {e}")
            raise
