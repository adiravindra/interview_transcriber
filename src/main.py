"""Run the local interview-transcription workflow from the command line."""

import argparse
import os
import sys

from excel_exporter import load_profile_headers
from groq_extractor import DEFAULT_MODEL, GroqInterviewExtractor
from pipeline import run_pipeline
from transcriber import WhisperTranscriber
from transcript_chunker import DEFAULT_CHUNK_CHARACTERS


def load_local_environment() -> None:
    """Load repository-local secrets without overriding explicit environment values."""
    try:
        from dotenv import load_dotenv
    except ImportError as error:
        raise RuntimeError(
            "python-dotenv is required to load GROQ_API_KEY from .env"
        ) from error
    load_dotenv(override=False)


def _positive_int(value: str) -> int:
    result = int(value)
    if result <= 0:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return result


def _nonnegative_int(value: str) -> int:
    result = int(value)
    if result < 0:
        raise argparse.ArgumentTypeError("must be a nonnegative integer")
    return result


def build_parser() -> argparse.ArgumentParser:
    """Build the stable command-line interface for local processing."""
    parser = argparse.ArgumentParser(description="Transcribe interviews into a workbook.")
    parser.add_argument("input", help="An audio file or directory of audio files.")
    parser.add_argument("workbook", help="Workbook to create or update.")
    parser.add_argument(
        "--template",
        default="excels/interview_profiles_template.xlsx",
        help="Workbook template used when the output does not exist.",
    )
    parser.add_argument(
        "--transcript-dir",
        default="audio_transcripts",
        help="Directory for generated timestamped transcripts.",
    )
    parser.add_argument(
        "--model",
        default="distil-large-v3",
        help="faster-whisper model name.",
    )
    parser.add_argument("--device", default="cuda", help="Whisper inference device.")
    parser.add_argument(
        "--compute-type",
        default="int8_float16",
        help="Whisper compute type.",
    )
    parser.add_argument(
        "--groq-model",
        default=os.environ.get("GROQ_MODEL", DEFAULT_MODEL),
        help="Groq chat model used for extraction.",
    )
    parser.add_argument(
        "--chunk-characters",
        type=_positive_int,
        default=DEFAULT_CHUNK_CHARACTERS,
        help="Maximum rendered characters per transcript chunk.",
    )
    parser.add_argument(
        "--chunk-overlap",
        type=_nonnegative_int,
        default=2,
        help="Complete transcript segments repeated between chunks.",
    )
    parser.add_argument(
        "--groq-retries",
        type=_positive_int,
        default=3,
        help="Maximum Groq attempts for one structured response.",
    )
    return parser


def main(
    argv=None,
    pipeline_runner=run_pipeline,
    transcriber_factory=WhisperTranscriber,
    extractor_factory=GroqInterviewExtractor,
    profile_headers_loader=load_profile_headers,
    dotenv_loader=load_local_environment,
) -> int:
    """Run the pipeline and turn supported user/runtime errors into exit code 2."""
    try:
        dotenv_loader()
        args = build_parser().parse_args(argv)
        transcriber = transcriber_factory(args.model, args.device, args.compute_type)
        profile_headers = profile_headers_loader(args.template)
        extractor = extractor_factory(
            profile_headers,
            model_name=args.groq_model,
            max_retries=args.groq_retries,
        )
        processed_ids = pipeline_runner(
            input_path=args.input,
            workbook_path=args.workbook,
            template_path=args.template,
            transcript_dir=args.transcript_dir,
            transcribe=transcriber.transcribe,
            extractor=extractor,
            chunk_characters=args.chunk_characters,
            chunk_overlap=args.chunk_overlap,
        )
    except (FileNotFoundError, ValueError, OSError, RuntimeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    for interview_id in processed_ids:
        print(f"Processed interview ID {interview_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
