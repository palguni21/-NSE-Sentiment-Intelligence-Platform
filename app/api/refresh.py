from fastapi import APIRouter, Depends, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.database import get_db, AsyncSessionLocal
from app.agents.youtube_agent import YouTubeDiscoveryAgent
from app.agents.transcript_agent import TranscriptAnalysisAgent
from app.agents.rag_agent import RAGIndexAgent
from app.models.video import Video, TranscriptChunk
from app.models.sentiment import SentimentRecord
import asyncio
import logging

logger = logging.getLogger(__name__)

router = APIRouter()

yt_agent = YouTubeDiscoveryAgent()
ts_agent = TranscriptAnalysisAgent()
rag_agent = RAGIndexAgent()

async def process_youtube_pipeline_background():
    async with AsyncSessionLocal() as db:
        try:
            # 1. Fetch videos
            videos_data = await yt_agent.fetch_recent_videos(hours_back=24)
            
            for v_data in videos_data:
                # Save video
                video = Video(
                    video_id=v_data["video_id"],
                    title=v_data["title"],
                    channel=v_data["channel"],
                    url=v_data["url"],
                    upload_time=v_data["upload_time"],
                    views=v_data["views"],
                    transcript=v_data["transcript"]
                )
                db.add(video)
                await db.commit()
                await db.refresh(video)
                
                # 2. RAG Indexing
                metadata = {
                    "channel": video.channel,
                    "url": video.url,
                    "title": video.title
                }
                chunks = await rag_agent.index_video(video.id, video.transcript, metadata)
                
                # 3. Transcript Analysis per chunk
                for chunk_data in chunks:
                    analysis = await ts_agent.analyze_chunk(chunk_data["text"])
                    
                    # Save chunk
                    db_chunk = TranscriptChunk(
                        video_id=video.id,
                        chunk_index=chunk_data["chunk_index"],
                        text=chunk_data["text"],
                        symbols=analysis["symbols"],
                        sentiment=analysis["sentiment"],
                        conviction_score=analysis["conviction_score"],
                        catalysts=analysis["catalysts"]
                    )
                    db.add(db_chunk)
                    
                    # Update chunk_data for RAG with analysis
                    chunk_data["symbols"] = analysis["symbols"]
                    chunk_data["sentiment"] = analysis["sentiment"]
                    
                    # Save Sentiment records
                    for sym in analysis["symbols"]:
                        sr = SentimentRecord(
                            video_id=video.id,
                            symbol=sym,
                            sentiment=analysis["sentiment"],
                            conviction_score=analysis["conviction_score"],
                            catalyst=",".join(analysis["catalysts"])
                        )
                        db.add(sr)
                        
                await db.commit()
                
                # Finally build RAG index
                await rag_agent.build_index(chunks)
                video.indexed = True
                await db.commit()
        except Exception as e:
            logger.error(f"Error in youtube pipeline: {e}")

async def process_deals_background():
    from app.api.deals import refresh_deals as internal_refresh_deals
    async with AsyncSessionLocal() as db:
        await internal_refresh_deals(db=db)

@router.post("/youtube")
async def refresh_youtube(background_tasks: BackgroundTasks):
    background_tasks.add_task(process_youtube_pipeline_background)
    return {"status": "started", "message": "YouTube refresh started in background."}

@router.post("/deals")
async def refresh_deals(background_tasks: BackgroundTasks):
    background_tasks.add_task(process_deals_background)
    return {"status": "started", "message": "Deals refresh started in background."}

@router.post("/all")
async def refresh_all(background_tasks: BackgroundTasks):
    background_tasks.add_task(process_youtube_pipeline_background)
    background_tasks.add_task(process_deals_background)
    return {"status": "started", "message": "All refresh tasks started."}
