# PII Redaction Tool

A secure, hybrid Python application designed to detect and redact personally identifiable information (PII) from DOCX documents (e.g. Red Herring Prospectuses) and replace it consistently with realistic synthetic alternative data while preserving the original document structure and layout formatting.

## Overview
This tool combines regular expressions (for structured formats like email, phone numbers, SSNs, credit cards, and IP addresses) and spaCy Named Entity Recognition (NER) (for unstructured entities like person names, addresses, and organizations) to achieve high-accuracy detection. Synthetic replacement is driven by `Faker` to generate contextually relevant, consistent fake values.

## Supported PII Categories
1. **Full Names (PERSON)**: Detected via spaCy NER and sanitized to filter out lowercase tokens.
2. **Email Addresses (EMAIL)**: Detected using generalized RFC-compliant regex patterns.
3. **Phone Numbers (PHONE)**: Context-aware matching of Indian and international formats to avoid false positives on transaction or financial counts.
4. **Company Names (COMPANY)**: Detected via spaCy ORG NER combined with regex suffix boosters (e.g., Ltd, Private Limited, Inc, LLC).
5. **Physical/Mailing Addresses (ADDRESS)**: Hybrid logic mapping GPE/LOC entities combined with street, road, sector keywords, and PIN codes.
6. **Social Security Numbers (SSN)**: Identifies standard US SSNs (`XXX-XX-XXXX`) and bare 9-digit numbers with context confirmation.
7. **Credit Card Numbers (CREDIT_CARD)**: Regex-based extraction validated by the Luhn checksum algorithm.
8. **Dates of Birth (DOB)**: Extract dates that are accompanied by birth-related context (e.g., "date of birth", "born") to prevent redacting normal business/regulatory dates.
9. **IP Addresses (IP_ADDRESS)**: Matches IPv4 addresses (with octet range validation) and IPv6 addresses.

## Architecture

```text
       DOCX File Input
             │
             ▼
      Text Extraction
             │
             ▼
    Regex + spaCy NER
             │
             ▼
    Entity Normalization & Merge
             │
             ▼
   Synthetic Replacement (Faker)
             │
             ▼
   DOCX Document Generation (Preserving Runs)
             │
             ▼
    Evaluation (vs. Ground Truth)
```

## Technologies
- **Python 3**
- **python-docx** (DOCX structure reading/writing)
- **spaCy** (NER pipeline `en_core_web_sm`)
- **Faker** (synthetic data generation)
- **Re** (regular expression engine)

## Installation

Ensure you have Python 3 installed. Install dependencies and download the spaCy model using:

```bash
pip install -r requirements.txt
python -m spacy download en_core_web_sm
```

## Usage

Run the redaction tool by specifying the input and output document paths:

```bash
python src/redact_pii.py --input input/original_document.docx --output output/redacted_output.docx
```

Use the `--verbose` flag to enable debug logs:
```bash
python src/redact_pii.py --input input/original_document.docx --output output/redacted_output.docx --verbose
```

Help and CLI options can be viewed using:
```bash
python src/redact_pii.py --help
```

## Running Evaluation

Run the evaluation script to calculate the metrics (Precision, Recall, F1-score, Accuracy) against the manual ground truth dataset:

```bash
python evaluation/evaluate.py
```

This generates `evaluation/evaluation_report.md` containing the actual metrics.

## Running Tests

Run the test suite using `unittest`:

```bash
python -m unittest tests/test_detectors.py
```

## Technical Tradeoffs & Limitations

- **Regular Expressions vs. NER**: Regular expressions are highly reliable for structured strings (Emails, IP Addresses, Credit Cards), but fail on unstructured data like Names, Companies, and Addresses. For unstructured data, NER is necessary but less deterministic.
- **Address Fragmenting & Merging**: Addresses do not follow a strict grammar. While the tool uses GPE/LOC tags and PIN codes, it can sometimes fragment them. A custom merging function was implemented to group nearby address elements separated by small conjunctions/punctuation.
- **Context Validation**: By requiring birth-related context keywords for DOBs and phone-related keywords for bare numbers, the tool significantly reduces false positives (e.g. preventing the redaction of corporate report dates or transaction quantities). However, if birth keywords are missing in OCR text, a DOB might be missed (False Negative).
- **Run-Aware Preservation**: DOCX files store text in runs. If a PII entity crosses a run boundary, replacing it directly in the run text can be tricky. Our processor computes run offsets dynamically and distributes the replacement text across the start and end runs of the PII span, clearing intermediate runs, to preserve font styles (bolding/italics).

## Privacy & Security

- **Strict Logging Rule**: No raw PII is written to the command line, stdout logs, or evaluation reports. Only categorical info is logged (e.g. "Detected EMAIL entity" or "[PERSON_NAME]").
- **Test Card Ranges**: Credit cards are replaced with test numbers that pass Luhn validation but are completely safe for documentation.
- **IP Address Isolation**: Replaced IPs map strictly to safe, non-routable documentation ranges (RFC 5737 `192.0.2.x`).
