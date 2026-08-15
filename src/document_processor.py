import docx
import logging
from src.detectors import PIIDetector
from src.replacements import PIIReplacer

logger = logging.getLogger("PIIRedactionTool")

class DocumentProcessor:
    def __init__(self, detector: PIIDetector, replacer: PIIReplacer):
        self.detector = detector
        self.replacer = replacer
        self.redactions_by_type = {}

    def redact_paragraph(self, p) -> int:
        text = p.text
        if not text.strip():
            return 0
            
        entities = self.detector.detect(text)
        if not entities:
            return 0

        # Sort entities in reverse order of start offset to avoid index shifts during replacement
        entities = sorted(entities, key=lambda e: e.start, reverse=True)

        for ent in entities:
            self.redactions_by_type[ent.pii_type] = self.redactions_by_type.get(ent.pii_type, 0) + 1
            replacement = self.replacer.get_replacement(ent.pii_type, ent.original)
            
            # Map character offsets of the paragraph text to its constituent runs.
            # We rebuild the map before each replacement since run lengths change.
            run_offsets = []
            current_offset = 0
            for run in p.runs:
                run_offsets.append((current_offset, current_offset + len(run.text), run))
                current_offset += len(run.text)

            start = ent.start
            end = ent.end

            # Find run indices that contain start and end offsets
            r_start = None
            r_end = None
            for idx, (r_s, r_e, run) in enumerate(run_offsets):
                if r_s <= start < r_e:
                    r_start = idx
                if r_s < end <= r_e:
                    r_end = idx

            # Fallback if boundaries are exactly on run edges
            if r_start is None:
                for idx, (r_s, r_e, run) in enumerate(run_offsets):
                    if r_e > start:
                        r_start = idx
                        break
            if r_end is None:
                for idx, (r_s, r_e, run) in enumerate(run_offsets):
                    if r_e >= end:
                        r_end = idx
                        break

            if r_start is None or r_end is None:
                # If we cannot map to runs, perform a raw replacement on paragraph text.
                # Note: this drops styling within the paragraph, but guarantees safety.
                logger.warning("Could not map character offsets to runs. Falling back to paragraph-level replacement.")
                p.text = p.text[:start] + replacement + p.text[end:]
                continue

            # Update the runs to substitute PII text
            if r_start == r_end:
                # PII lies entirely within a single run
                run = p.runs[r_start]
                r_s, _, _ = run_offsets[r_start]
                start_in_run = start - r_s
                end_in_run = end - r_s
                run.text = run.text[:start_in_run] + replacement + run.text[end_in_run:]
            else:
                # PII spans across multiple runs
                # Update the first run to keep original text before PII and insert the replacement
                run_first = p.runs[r_start]
                r_s_first, _, _ = run_offsets[r_start]
                start_in_run = start - r_s_first
                run_first.text = run_first.text[:start_in_run] + replacement

                # Clear intermediate runs
                for idx in range(r_start + 1, r_end):
                    p.runs[idx].text = ""

                # Update the last run to keep original text after the PII end offset
                run_last = p.runs[r_end]
                r_s_last, _, _ = run_offsets[r_end]
                end_in_run = end - r_s_last
                run_last.text = run_last.text[end_in_run:]

        return len(entities)

    def redact_table(self, table) -> int:
        count = 0
        for row in table.rows:
            for cell in row.cells:
                # Process paragraphs inside the cell
                for p in cell.paragraphs:
                    count += self.redact_paragraph(p)
                # Recursively process nested tables inside the cell
                for nested_table in cell.tables:
                    count += self.redact_table(nested_table)
        return count

    def process(self, input_path: str, output_path: str) -> dict:
        logger.info(f"Loading document from {input_path}")
        try:
            doc = docx.Document(input_path)
        except Exception as e:
            logger.error(f"Failed to load document: {e}")
            raise

        self.redactions_by_type = {}
        stats = {
            "paragraphs_processed": 0,
            "tables_processed": 0,
            "redactions_count": 0
        }

        # 1. Process standard body paragraphs
        for p in doc.paragraphs:
            redacted = self.redact_paragraph(p)
            stats["paragraphs_processed"] += 1
            if redacted > 0:
                stats["redactions_count"] += redacted

        # 2. Process body tables
        for t in doc.tables:
            redacted = self.redact_table(t)
            stats["tables_processed"] += 1
            if redacted > 0:
                stats["redactions_count"] += redacted

        # 3. Process headers and footers across all sections
        for section in doc.sections:
            if section.header:
                for p in section.header.paragraphs:
                    redacted = self.redact_paragraph(p)
                    if redacted > 0:
                        stats["redactions_count"] += redacted
                for t in section.header.tables:
                    redacted = self.redact_table(t)
                    if redacted > 0:
                        stats["redactions_count"] += redacted

            if section.footer:
                for p in section.footer.paragraphs:
                    redacted = self.redact_paragraph(p)
                    if redacted > 0:
                        stats["redactions_count"] += redacted
                for t in section.footer.tables:
                    redacted = self.redact_table(t)
                    if redacted > 0:
                        stats["redactions_count"] += redacted

        logger.info(f"Saving redacted document to {output_path}")
        try:
            doc.save(output_path)
        except Exception as e:
            logger.error(f"Failed to save document: {e}")
            raise

        stats["redactions_by_type"] = self.redactions_by_type
        return stats
