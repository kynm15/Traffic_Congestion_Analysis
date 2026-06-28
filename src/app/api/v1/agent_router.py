import os 
from fastapi import APIRouter, HTTPException
from langchain_core.messages import AIMessage, HumanMessage
from uuid import uuid4
import traceback

import tempfile
from src.utils.heatmap_ready import heatmap_ui_data_formatter

from src.utils.context import session_id_ctx
from src.services.chat_memory import ChatMemoryService
from src.models.api_schema import SimpleChatRequest, SimpleChatResponse
from src.app.agent.executor import get_agent_executor 
from src.config.settings import settings
from src.utils.logger import logger

router = APIRouter()


@router.post("/chat", response_model=SimpleChatResponse)
async def chat_test(request: SimpleChatRequest):
    # 1. Manage Session ID & Context
    session_id = request.session_id or str(uuid4())
    token = session_id_ctx.set(session_id)
    heatmap_data = None
    
    try:
        history = ChatMemoryService.get_chat_history(session_id)
        user_message = request.message
        
        config = {"configurable": {"thread_id": str(uuid4())}} 
        messages_payload = history + [HumanMessage(content=user_message)]
        
        executor = get_agent_executor()
        
        logger.info(f"Invoking agent with {len(messages_payload)} messages.")
        for i, m in enumerate(messages_payload[-3:]):
            logger.info(f"Message {i}: {type(m)} - {m.content[:50]}...")

        result = await executor.ainvoke(
            {"messages": messages_payload},
            config=config
        )

        final_message = ""
        for msg in reversed(result["messages"]):
            if isinstance(msg, AIMessage):
                if isinstance(msg.content, list):
                    final_message = " ".join([p["text"] if isinstance(p, dict) else p for p in msg.content]).strip()
                else:
                    final_message = msg.content.strip()
                if final_message: break
        
        if not final_message:
            final_message = "Agent processed but returned no text."

        ChatMemoryService.add_message(session_id, HumanMessage(content=user_message))
        ChatMemoryService.add_message(session_id, AIMessage(content=final_message))

        # Check for generated heatmap data
       
        
        # Logic.py must serve this file
        temp_file_path = os.path.join(tempfile.gettempdir(), f"heatmap_{session_id}.csv")
        data_url = None
        csv_url = None
        
        if os.path.exists(temp_file_path):
            try:
                heatmap_data = heatmap_ui_data_formatter(temp_file_path)
                logger.info(f"Attached heatmap data: {len(heatmap_data)} records")
                
                # Generate Presigned URLs for S3 objects to avoid permission issues
                import boto3
                s3_client = boto3.client('s3')
                
                # JSON Presigned URL
                s3_key_json = f"traffic_data/heatmap_{session_id}.json"
                data_url = s3_client.generate_presigned_url(
                    'get_object',
                    Params={'Bucket': settings.S3_BUCKET_NAME, 'Key': s3_key_json},
                    ExpiresIn=3600  # 1 hour
                )
                
                # CSV Presigned URL
                s3_key_csv = f"traffic_data/final_aggregated_{session_id}.csv"
                csv_url = s3_client.generate_presigned_url(
                    'get_object',
                    Params={'Bucket': settings.S3_BUCKET_NAME, 'Key': s3_key_csv},
                    ExpiresIn=3600  # 1 hour
                )
                
                os.remove(temp_file_path) 
            except Exception as e:
                logger.error(f"Error processing heatmap data: {e}")

        return SimpleChatResponse(
            response=final_message, 
            session_id=session_id, 
            data=heatmap_data,
            data_url=data_url,
            csv_url=csv_url
        )

    except Exception as e:
        logger.error(f"Agent execution failed: {str(e)}")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))
    
    finally:
        session_id_ctx.reset(token)