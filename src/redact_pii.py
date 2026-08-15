import argparse
import os
import sys
import logging

# Ensure project root is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.detectors import PIIDetector
from src.replacements import PIIReplacer
from src.document_processor import DocumentProcessor

def setup_logging(verbose: bool):
    level = logging.DEBUG if verbose else logging.INFO
    # Format log to print timestamp, level and message.
    # CRITICAL: We ensure that actual PII values are never logged!
    # All logging in our modules only mentions the occurrence and category of PII.
    logging.basicConfig(
        level=level,
        format='%(asctime)s - %(levelname)s - %(message)s',
        handlers=[
            logging.StreamHandler(sys.stdout)
        ]
    )

def main():
    parser = argparse.ArgumentParser(
        description="PII Redaction Tool - Securely redact and replace PII in DOCX documents with synthetic data."
    )
    parser.add_argument(
        "--input", 
        default="input/original_document.docx", 
        help="Path to the input DOCX document containing sensitive PII."
    )
    parser.add_argument(
        "--output", 
        default="output/redacted_output.docx", 
        help="Path where the redacted DOCX document will be saved."
    )
    parser.add_argument(
        "--verbose", 
        action="store_true", 
        help="Enable verbose output (sets logging level to DEBUG)."
    )

    args = parser.parse_args()
    setup_logging(args.verbose)
    
    logger = logging.getLogger("PIIRedactionTool")
    logger.info("Initializing PII Redaction Tool...")

    # Validate input file
    input_path = os.path.abspath(args.input)
    output_path = os.path.abspath(args.output)

    if not os.path.exists(input_path):
        logger.error(f"Input file not found: {input_path}")
        sys.exit(1)

    if os.path.isdir(input_path):
        logger.error(f"Input path is a directory, not a file: {input_path}")
        sys.exit(1)

    # Ensure output directory exists
    output_dir = os.path.dirname(output_path)
    if output_dir and not os.path.exists(output_dir):
        logger.info(f"Creating output directory: {output_dir}")
        try:
            os.makedirs(output_dir, exist_ok=True)
        except Exception as e:
            logger.error(f"Could not create output directory {output_dir}: {e}")
            sys.exit(1)

    # Check if spaCy model is installed
    logger.info("Loading spaCy NLP model and compiling regular expressions...")
    try:
        detector = PIIDetector()
    except Exception as e:
        logger.critical(f"Failed to initialize PII detectors. Make sure en_core_web_sm is downloaded. Error: {e}")
        sys.exit(1)

    logger.info("Initializing synthetic replacement engine (Faker)...")
    replacer = PIIReplacer()
    
    processor = DocumentProcessor(detector, replacer)

    logger.info("Starting text extraction and PII detection...")
    try:
        stats = processor.process(input_path, output_path)
    except Exception as e:
        logger.critical(f"An error occurred during document redaction: {e}")
        sys.exit(1)

    logger.info("Document processing completed successfully.")
    
    # Print summary of redactions
    print("\n" + "="*40)
    print("           REDACTION SUMMARY")
    print("="*40)
    print(f"Paragraphs processed: {stats['paragraphs_processed']}")
    print(f"Tables processed:     {stats['tables_processed']}")
    print(f"Total PII Redacted:   {stats['redactions_count']}")
    print("-"*40)
    print("Redactions by Category:")
    
    categories = [
        "PERSON", "EMAIL", "PHONE", "COMPANY", "ADDRESS", 
        "SSN", "CREDIT_CARD", "DOB", "IP_ADDRESS"
    ]
    
    by_type = stats["redactions_by_type"]
    for cat in categories:
        count = by_type.get(cat, 0)
        print(f"  {cat:<15}: {count}")
    print("="*40 + "\n")
    
    logger.info(f"Redacted document successfully saved to: {output_path}")

if __name__ == "__main__":
    main()
