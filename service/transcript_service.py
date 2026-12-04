from langchain_core.documents import Document

from youtube_transcript_api import (
    NoTranscriptFound,
    TranscriptsDisabled,
    YouTubeTranscriptApi,
    YouTubeTranscriptApiException,
)

MAX_CHUNK_WORDS = 40
TRANSCRIPT_CHUNK_VERSION = 2


class TranscriptService:
    
    def get_video_transcript(cls, video_id: str) -> list[dict]:
        api = YouTubeTranscriptApi()
        try:
            transcript_list = api.fetch(video_id, languages=["en"])
        except TranscriptsDisabled as error:
            raise ValueError(
                f"Captions are disabled for video {video_id}. "
                "Choose a video with captions enabled."
            ) from error
        except NoTranscriptFound as error:
            raise ValueError(
                f"No English transcript is available for video {video_id}."
            ) from error
        except YouTubeTranscriptApiException as error:
            raise ValueError(
                f"Could not retrieve a transcript for video {video_id}: {error}"
            ) from error

        transcript=[]
        for chunk in transcript_list:
            transcript.append({
                "text":chunk.text,
                "start": chunk.start,
                "duration": chunk.duration,
                "end": chunk.start + chunk.duration
            })
        return transcript


    def transcript_to_documents(cls, transcript: list[dict], video_id: str) -> list[Document]:
        documents = []

        current_text = ""
        start_time = None

        for segment in transcript:
            if start_time is None:
                start_time = segment["start"]

            current_text += " " + segment["text"]

            if len(current_text.split()) >= MAX_CHUNK_WORDS:
                documents.append(
                    Document(
                        page_content=f"passage: {current_text.strip()}",
                        metadata={
                            "video_id": video_id,
                            "start_time": start_time,
                            "end_time": segment["end"],
                            "chunk_version": TRANSCRIPT_CHUNK_VERSION,
                        }
                    )
                )
                current_text = ""
                start_time = None

        if current_text:
            documents.append(
                Document(
                    page_content=f"passage: {current_text.strip()}",
                    metadata={
                        "video_id": video_id,
                        "start_time": start_time,
                        "end_time": transcript[-1]["end"],
                        "chunk_version": TRANSCRIPT_CHUNK_VERSION,
                    }
                )
            )

        return documents

