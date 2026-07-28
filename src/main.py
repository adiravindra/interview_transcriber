"""Run the local interview-transcription workflow from the command line."""

import argparse
import sys

from pipeline import run_pipeline
from transcriber import WhisperTranscriber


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
    parser.add_argument("--model", default="small.en", help="faster-whisper model name.")
    parser.add_argument("--device", default="cpu", help="Whisper inference device.")
    parser.add_argument(
        "--compute-type", default="int8", help="Whisper compute type."
    )
    return parser


def main(argv=None, pipeline_runner=run_pipeline) -> int:
    """Run the pipeline and turn supported user/runtime errors into exit code 2."""
    args = build_parser().parse_args(argv)
    transcriber = WhisperTranscriber(args.model, args.device, args.compute_type)
    try:
        processed_ids = pipeline_runner(
            input_path=args.input,
            workbook_path=args.workbook,
            template_path=args.template,
            transcript_dir=args.transcript_dir,
            transcribe=transcriber.transcribe,
        )
    except (FileNotFoundError, ValueError, OSError, RuntimeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    for interview_id in processed_ids:
        print(f"Processed interview ID {interview_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
