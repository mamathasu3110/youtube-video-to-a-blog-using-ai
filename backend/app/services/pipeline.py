"""Orchestrates the full YouTube-to-blog conversion pipeline."""

import asyncio

import logging



from app.agents.conclusion_agent import ConclusionAgent

from app.agents.description_agent import DescriptionAgent

from app.agents.editor_agent import EditorAgent

from app.agents.outline_agent import OutlineAgent

from app.agents.title_agent import TitleAgent

from app.agents.writer_agent import WriterAgent

from app.config import Settings

from app.db.database import JobStore

from app.models.schemas import BlogArtifacts, JobStatus

from app.services.job_manager import JobCancelledError, get_job_manager

from app.services.llm.factory import create_llm_client

from app.services.transcript_processor import TranscriptProcessor, needs_english_digest
from app.services.text_utils import build_markdown
from app.services.youtube import YouTubeService



logger = logging.getLogger(__name__)





class ConversionPipeline:

    """Runs ingest, agents, and persistence for one job."""



    def __init__(self, settings: Settings, store: JobStore) -> None:

        self.settings = settings

        self.store = store

        self.youtube = YouTubeService()

        self.llm = create_llm_client(settings)

        self.job_manager = get_job_manager()



    async def _ensure_not_cancelled(self, job_id: str) -> None:

        """Raise if user cancelled this job or it is marked cancelled in DB."""

        if self.job_manager.is_cancelled(job_id):

            raise JobCancelledError("Job cancelled by user")

        job = await self.store.get_job(job_id)

        if job and job.get("status") == JobStatus.CANCELLED.value:

            raise JobCancelledError("Job cancelled by user")



    async def run_job(self, job_id: str) -> None:

        """Execute pipeline for an existing job record."""

        job = await self.store.get_job(job_id)

        if not job:

            logger.error("Pipeline abort: job %s missing", job_id)

            return



        await self._ensure_not_cancelled(job_id)



        youtube_url = job["youtube_url"]

        video_id = job["video_id"]

        fast = self.llm.model_fast

        write = self.llm.model_write



        try:

            await self.store.update_job(job_id, status=JobStatus.FETCHING)

            await self._ensure_not_cancelled(job_id)



            video_title = await self.youtube.fetch_video_title(video_id)

            await self._ensure_not_cancelled(job_id)



            await self.store.update_job(job_id, status=JobStatus.TRANSCRIBING, video_title=video_title)

            transcript_data = await asyncio.to_thread(self.youtube.fetch_transcript, video_id)

            transcript = transcript_data.text

            await self._ensure_not_cancelled(job_id)



            if video_title is None:

                video_title = transcript_data.video_title



            await self.store.update_job(job_id, status=JobStatus.GENERATING)



            outline_agent = OutlineAgent(self.llm, self.settings)
            title_agent = TitleAgent(self.llm, self.settings)
            desc_agent = DescriptionAgent(self.llm, self.settings)
            writer_agent = WriterAgent(self.llm, self.settings)
            conclusion_agent = ConclusionAgent(self.llm, self.settings)
            editor_agent = EditorAgent(self.llm, self.settings)

            transcript_lang = transcript_data.language
            blog_source = transcript
            if needs_english_digest(transcript_lang):
                logger.info("Non-English transcript lang=%s — building English digest", transcript_lang)
                processor = TranscriptProcessor(self.llm, self.settings)
                blog_source = await processor.to_english_digest(
                    transcript,
                    video_title=video_title,
                    transcript_lang=transcript_lang,
                    model=fast,
                )
                await self._ensure_not_cancelled(job_id)

            logger.info(
                "Generating blog output_language=%s transcript_lang=%s source_chars=%d",
                self.settings.blog_output_language,
                transcript_lang,
                len(blog_source),
            )

            outline = await outline_agent.run(
                transcript=blog_source,
                video_title=video_title,
                transcript_lang=transcript_lang if blog_source == transcript else "en",
                model=fast,
            )

            await self._ensure_not_cancelled(job_id)



            title = await title_agent.run(outline=outline, video_title=video_title, model=fast)

            await self._ensure_not_cancelled(job_id)



            desc_result, body = await asyncio.gather(

                desc_agent.run(outline=outline, title=title, model=fast),

                writer_agent.run(
                    outline=outline,
                    transcript=blog_source,
                    transcript_lang=transcript_lang if blog_source == transcript else "en",
                    model=write,
                ),

            )

            await self._ensure_not_cancelled(job_id)



            body = await editor_agent.run(body=body, model=fast)

            conclusion = await conclusion_agent.run(

                title=title,

                body=body,

                outline=outline,

                model=fast,

            )

            await self._ensure_not_cancelled(job_id)



            meta_description = desc_result["meta_description"]

            intro_blurb = desc_result["intro_blurb"]



            markdown = build_markdown(

                title=title,

                meta_description=meta_description,

                description=intro_blurb,

                content=body,

                conclusion=conclusion,

                youtube_url=youtube_url,

                video_title=video_title,

            )



            artifacts = BlogArtifacts(

                title=title,

                meta_description=meta_description,

                transcript=transcript,

                description=intro_blurb,

                content=body,

                conclusion=conclusion,

                markdown=markdown,

            )



            await self.store.update_job(

                job_id,

                status=JobStatus.COMPLETED,

                artifacts=artifacts,

                error_message=None,

            )

            logger.info("Pipeline completed job_id=%s", job_id)



        except JobCancelledError:

            logger.info("Pipeline cancelled job_id=%s", job_id)

            await self.store.update_job(

                job_id,

                status=JobStatus.CANCELLED,

                error_message="Cancelled by user",

            )

        except asyncio.CancelledError:

            logger.info("Pipeline task interrupted job_id=%s", job_id)

            await self.store.update_job(

                job_id,

                status=JobStatus.CANCELLED,

                error_message="Cancelled by user",

            )

            raise

        except Exception as exc:

            current = await self.store.get_job(job_id)

            if current and current.get("status") == JobStatus.CANCELLED.value:

                logger.info("Pipeline error after cancel job_id=%s", job_id)

                return

            logger.exception("Pipeline failed job_id=%s: %s", job_id, exc)

            await self.store.update_job(

                job_id,

                status=JobStatus.FAILED,

                error_message=str(exc),

            )


